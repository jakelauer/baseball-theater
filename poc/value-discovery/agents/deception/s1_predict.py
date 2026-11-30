"""Test 1: predictability. Per pitcher, context forecast of pitch type vs his own base mix, cross-fitted by game-date parity."""
import sys; sys.path.insert(0, "poc/value-discovery/agents/deception")
from common import *
import json
d = load(2025)
X = design(d); d["ctrl"] = control_rv(d, X); d["res"] = d.rv - d.ctrl
T = TYPES + ["OT"]; d["tc"] = d.pt.map({t: i for i, t in enumerate(T)}).astype(int)
prev = d.groupby(["game_pk", "at_bat_number"]).tc.shift(1); d["prev"] = prev.fillna(9).astype(int)     # 9 = first pitch of PA
d["pc"], pu = pd.factorize(d.pitcher); d["cnt"] = (d.balls * 3 + d.strikes).astype(int); d["side"] = (d.stand == "R").astype(int)
d["kA"] = d.pc * 24 + d.cnt * 2 + d.side; d["kB"] = d.kA * 10 + d.prev
NP = d.pc.max() + 1
def counts(keys, tc, ukeys):
    M = np.zeros((len(ukeys), 9)); idx = np.searchsorted(ukeys, keys); np.add.at(M, (idx, tc), 1); return M
def forecast(tr, te, kA=10.0, kB=10.0, level="B"):
    """returns arrays p0, pA, pB (probability of the pitch type actually thrown) for rows te, trained on rows tr."""
    trd, ted = d[tr], d[te]
    P0 = np.zeros((NP, 9)); np.add.at(P0, (trd.pc.values, trd.tc.values), 1); n0 = P0.sum(1)
    base = (P0 + 0.5) / (n0[:, None] + 4.5)
    uA = np.unique(trd.kA.values); MA = counts(trd.kA.values, trd.tc.values, uA)
    uB = np.unique(trd.kB.values); MB = counts(trd.kB.values, trd.tc.values, uB)
    def lookup(u, M, keys):
        i = np.clip(np.searchsorted(u, keys), 0, len(u) - 1); ok = u[i] == keys
        return np.where(ok[:, None], M[i], 0.0)
    b = base[ted.pc.values]; a = lookup(uA, MA, ted.kA.values); bb = lookup(uB, MB, ted.kB.values)
    pA = (a + kA * b) / (a.sum(1, keepdims=True) + kA); pB = (bb + kB * pA) / (bb.sum(1, keepdims=True) + kB)
    t = ted.tc.values; r = np.arange(len(t))
    return b[r, t], pA[r, t], pB[r, t], n0
out = {}
rows = {}
for kk in (5, 10, 20, 40):
    G = {}
    for f in (0, 1):                      # evaluate on fold f, trained on the other fold
        te = (d.fold == f).values; tr = ~te
        p0, pA, pB, n0 = forecast(tr, te, kk, kk)
        g = pd.DataFrame({"pitcher": d.pitcher.values[te], "g0": np.log(pA / p0), "gB": np.log(pB / p0)}).groupby("pitcher").agg(gA=("g0", "mean"), gB=("gB", "mean"), n=("gB", "size"))
        G[f] = g
        if kk == 10:
            d.loc[te, "lpB"] = np.log(pB); d.loc[te, "lp0"] = np.log(p0); d.loc[te, "lpA"] = np.log(pA)
    j = G[0].join(G[1], lsuffix="0", rsuffix="1", how="inner"); j = j[(j.n0 >= 300) & (j.n1 >= 300)]
    rows[kk] = dict(n_pitchers=len(j), mean_gain_B=float((G[0].gB * G[0].n).sum() / G[0].n.sum()), mean_gain_A=float((G[0].gA * G[0].n).sum() / G[0].n.sum()),
                    r_gainB_halves=float(np.corrcoef(j.gB0, j.gB1)[0, 1]), r_gainA_halves=float(np.corrcoef(j.gA0, j.gA1)[0, 1]))
    if kk == 10: G10 = G; J10 = j
    print(kk, rows[kk], flush=True)
# ---- pitch-level payoff: surprisal within pitcher, beyond stuff/location/type/count (fold-crossfit control already in res)
d["surp"] = -d.lpB; d["surp0"] = -d.lp0; d["ctx"] = d.lp0 - d.lpB     # ctx>0 means context made the pitch MORE expected
def within_ols(df, ycol, xcols, B=400, seed=3, min_n=300):
    cnt = df.groupby("pitcher").size(); df = df[df.pitcher.isin(cnt[cnt >= min_n].index)]
    Z = df[xcols + [ycol]].astype(float); Z = Z - Z.groupby(df.pitcher.values).transform("mean")
    Zv = Z.values; k = len(xcols); g = df.pitcher.values
    ug, inv = np.unique(g, return_inverse=True)
    S = np.zeros((len(ug), k + 1, k + 1)); 
    order = np.argsort(inv); bounds = np.searchsorted(inv[order], np.arange(len(ug) + 1))
    Zo = Zv[order]
    for i in range(len(ug)): z = Zo[bounds[i]:bounds[i + 1]]; S[i] = z.T @ z
    def beta(ix):
        s = S[ix].sum(0); return np.linalg.solve(s[:k, :k] + 1e-9 * np.eye(k), s[:k, k])
    rng = np.random.default_rng(seed); est = beta(np.arange(len(ug))); bs = np.array([beta(rng.integers(0, len(ug), len(ug))) for _ in range(B)])
    return est, np.percentile(bs, 2.5, axis=0), np.percentile(bs, 97.5, axis=0), len(df), len(ug)
dd = d[d.lpB.notna()].copy()
dummy = pd.concat([pd.get_dummies(dd.pt, prefix="t", dtype=float).iloc[:, 1:], pd.get_dummies(dd.cnt, prefix="c", dtype=float).iloc[:, 1:]], axis=1)
dd = pd.concat([dd, dummy], axis=1); dc = list(dummy.columns)
res_tab = {}
dd["res100"] = dd.res * 100
# (a) surprisal of the choice relative to the pitcher's context forecast
for name, xs in [("surprisal_full_model", ["surp"] + dc), ("surprisal_vs_basemix_only", ["surp0"] + dc), ("context_expectedness_only", ["ctx"] + dc)]:
    e, lo, hi, n, ng = within_ols(dd, "res100", xs)
    res_tab[name] = dict(coef_runs_per_100_pitches_per_nat=float(e[0]), lo=float(lo[0]), hi=float(hi[0]), pitches=int(n), pitchers=int(ng)); print(name, res_tab[name], flush=True)
# (b) the same split by fold, as a falsification (two independent halves)
for f in (0, 1):
    e, lo, hi, n, ng = within_ols(dd[dd.fold == f], "res100", ["surp"] + dc, min_n=150)
    res_tab[f"surprisal_fold{f}"] = dict(coef=float(e[0]), lo=float(lo[0]), hi=float(hi[0]), pitches=int(n))
    print(f, res_tab[f"surprisal_fold{f}"], flush=True)
# (c) whiff per swing, same design
sw = dd[dd.swing].copy()
sw["whiff"] = sw.whiff.astype(float); sw["wctrl"] = control_rv(sw.reset_index(drop=True), X.loc[sw.index].reset_index(drop=True), target="whiff"); sw["whiff100"] = (sw.whiff - sw.wctrl) * 100
e, lo, hi, n, ng = within_ols(sw, "whiff100", ["surp"] + dc)
res_tab["surprisal_whiff_pct_per_nat"] = dict(coef=float(e[0]), lo=float(lo[0]), hi=float(hi[0]), swings=int(n)); print(res_tab["surprisal_whiff_pct_per_nat"], flush=True)
# (d) pitcher-level: trait measured on fold f (model from fold 1-f), result measured on fold 1-f residuals. Out-of-sample both ways.
ent = None
resf = d.groupby(["pitcher", "fold"]).res.agg(["mean", "size"]).unstack("fold")
pl = []
for f in (0, 1):
    g = G10[f][["gB", "n"]].rename(columns={"gB": "gain", "n": "n_trait"})
    r = resf["mean"][1 - f].rename("res_other"); rn = resf["size"][1 - f].rename("n_res")
    pl.append(g.join(r).join(rn).dropna().assign(dirn=f))
P = pd.concat(pl); P = P[(P.n_trait >= 300) & (P.n_res >= 300)]
def corr_w(a, b): return float(np.corrcoef(a, b)[0, 1])
pp = P.reset_index()
def stat(ids):
    s = pp[pp.pitcher.isin(ids)]
    # duplicate pitchers (appear in both directions) -> resample by pitcher with multiplicity via merge
    return corr_w(s.gain, s.res_other)
PI = pp.set_index("pitcher")
est, lo, hi = cluster_boot(pp.pitcher.values, lambda ids: np.corrcoef(PI.loc[ids][["gain", "res_other"]].values.T)[0, 1], B=300)
res_tab["pitcher_level_corr_gain_vs_other_fold_resid"] = dict(r=est, lo=float(lo), hi=float(hi), rows=len(pp), pitchers=int(pp.pitcher.nunique()))
print(res_tab["pitcher_level_corr_gain_vs_other_fold_resid"], flush=True)
# reliability of residual itself (is "beats his stuff+location" a repeatable trait here?)
rr = resf["mean"].join(resf["size"], rsuffix="_n", lsuffix=""); rr = rr.dropna()
rr = resf.dropna(); rr = rr[(rr["size"][0] >= 300) & (rr["size"][1] >= 300)]
res_tab["resid_split_half_r"] = corr_w(rr["mean"][0], rr["mean"][1]); res_tab["resid_pitchers"] = int(len(rr))
# top / bottom 10 leaderboard on predictability gain (kk=10, both folds averaged), names from the register
reg = pd.read_csv(f"{WARDATA}/register/people.csv", usecols=["key_mlbam", "name_first", "name_last"], low_memory=False) if os.path.exists(f"{WARDATA}/register/people.csv") else None
lead = J10[["gB0", "gB1", "n0", "n1"]].copy(); lead["gain"] = (lead.gB0 * lead.n0 + lead.gB1 * lead.n1) / (lead.n0 + lead.n1)
nm = d.drop_duplicates("pitcher").set_index("pitcher")
names = pd.read_parquet(f"{ROOT}/data/savant_pitch/2025.parquet", columns=["pitcher", "player_name"]).drop_duplicates("pitcher").set_index("pitcher").player_name
lead["name"] = names.reindex(lead.index).values; lead["pitches"] = lead.n0 + lead.n1
lead = lead.sort_values("gain"); lead[["name", "gain", "pitches"]].round(4).head(10).to_csv(f"{OUT}/results/predictability_least_context_dependent_top10.csv")
lead[["name", "gain", "pitches"]].round(4).tail(10).to_csv(f"{OUT}/results/predictability_most_context_dependent_top10.csv")
json.dump({"variants": rows, "payoff": res_tab}, open(f"{OUT}/results/s1_predict.json", "w"), indent=1, default=float)
print(lead[["name", "gain", "pitches"]].round(4).tail(10)); print(lead[["name", "gain", "pitches"]].round(4).head(10))
