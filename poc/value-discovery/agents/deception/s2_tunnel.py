"""Test 2: tunnelling. Pair = consecutive pitches in one PA. Decision point = 23.8 ft from the plate (Statcast y axis, plate at y=0)."""
import sys; sys.path.insert(0, "poc/value-discovery/agents/deception")
from common import *
import json
d = load(2025); X = design(d)
YD = 23.8
def pos(d, y):
    a, b, c = 0.5 * d.ay.values, d.vy0.values, d.release_pos_y.values - y
    t = (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a)
    x = d.release_pos_x.values + d.vx0.values * t + 0.5 * d.ax.values * t * t
    z = d.release_pos_z.values + d.vz0.values * t + 0.5 * d.az.values * t * t
    return x, z, t
d["xd"], d["zd"], d["td"] = pos(d, YD)
d["xp"], d["zp"], _ = pos(d, 17 / 12)      # kinematic plate-front position (used for the plate gap so that BOTH gaps come from the same fit)
g = d.groupby(["game_pk", "at_bat_number"])
for c in ["xd", "zd", "xp", "zp", "release_pos_x", "release_pos_z", "release_speed", "pitch_number", "pt", "pitcher"]: d["p_" + c] = g[c].shift(1)
pr = d[(d.p_pitch_number == d.pitch_number - 1) & d.xd.notna() & d.p_xd.notna()].copy()
pr["d_rel"] = np.hypot(pr.release_pos_x - pr.p_release_pos_x, pr.release_pos_z - pr.p_release_pos_z)
pr["d_dec"] = np.hypot(pr.xd - pr.p_xd, pr.zd - pr.p_zd); pr["d_plate"] = np.hypot(pr.xp - pr.p_xp, pr.zp - pr.p_zp)
pr["dspeed"] = (pr.release_speed - pr.p_release_speed).abs()
pr = pr[(pr.d_dec > 0.02) & (pr.d_plate > 0.02)]
pr["l_dec"] = np.log(pr.d_dec); pr["l_plate"] = np.log(pr.d_plate); pr["l_rel"] = np.log(pr.d_rel + 0.02); pr["tun"] = pr.l_plate - pr.l_dec   # divergence ratio, big = tunnel
pr["ptype"] = pr.p_pt + ">" + pr.pt
big = pr.ptype.value_counts(); pr["ptype"] = np.where(pr.ptype.isin(big[big >= 3000].index), pr.ptype, "other")
print("pairs", len(pr), "pitchers", pr.pitcher.nunique(), "median d_dec,d_plate (ft)", pr.d_dec.median().round(3), pr.d_plate.median().round(3), "same-type share", (pr.pt == pr.p_pt).mean().round(3))
# own-pitch quality controls: cross-fitted control for each outcome, using all pitches (swings for whiff, takes for called strike)
sw = d.swing.values; take = (~d.swing).values & d.description.isin(["called_strike", "ball", "blocked_ball"]).values
d["cs"] = (d.description == "called_strike").astype(float); d["whiff"] = d.whiff.astype(float)
d["c_rv"] = control_target(d, X, np.ones(len(d), bool), "rv"); d["c_whiff"] = control_target(d, X, sw, "whiff"); d["c_cs"] = control_target(d, X, take, "cs")
d["rv_res"] = (d.rv - d.c_rv) * 100; d["whiff_res"] = (d.whiff - d.c_whiff) * 100; d["cs_res"] = (d.cs - d.c_cs) * 100
for c in ["rv_res", "whiff_res", "cs_res"]: pr[c] = d.loc[pr.index, c]
pr["is_fb_to_off"] = pr.p_pt.isin(["FF", "SI", "FC"]) & pr.pt.isin(["CH", "SL", "ST", "CU", "FS"])
pr["diff_type"] = pr.pt != pr.p_pt
pr["cnt"] = (pr.balls * 3 + pr.strikes).astype(int)
dm = pd.concat([pd.get_dummies(pr.ptype, prefix="pt", dtype=float).iloc[:, 1:], pd.get_dummies(pr.cnt, prefix="c", dtype=float).iloc[:, 1:]], axis=1)
pr = pd.concat([pr, dm], axis=1); dc = list(dm.columns)
out = {"pairs": int(len(pr))}
variants = 0
def run(name, df, y, xs, **kw):
    global variants; variants += 1
    e, lo, hi, n, ng = within_ols(df, y, xs, B=300, **kw)
    out[name] = {x: dict(coef=float(e[i]), lo=float(lo[i]), hi=float(hi[i])) for i, x in enumerate(xs[:3])}; out[name]["rows"] = int(n); out[name]["pitchers"] = int(ng)
    print(name, {x: tuple(round(float(v), 3) for v in (e[i], lo[i], hi[i])) for i, x in enumerate(xs[:3])}, n, flush=True)
# primary: given the plate gap, does a SMALLER gap at the decision point help? (tunnel prediction: negative coef on l_dec for pitcher-good outcomes)
prs = pr[pr.swing]; prt = pr[(~pr.swing) & pr.description.isin(["called_strike", "ball", "blocked_ball"])]
for scope, sel in [("all_pairs", lambda x: x), ("diff_type_pairs", lambda x: x[x.diff_type]), ("fastball_to_offspeed", lambda x: x[x.is_fb_to_off])]:
    run(f"{scope}|whiff_per_swing_res", sel(prs), "whiff_res", ["l_dec", "l_plate", "dspeed"] + dc, min_n=50)
    run(f"{scope}|rv_res", sel(pr), "rv_res", ["l_dec", "l_plate", "dspeed"] + dc, min_n=100)
    run(f"{scope}|called_strike_per_take_res", sel(prt), "cs_res", ["l_dec", "l_plate", "dspeed"] + dc, min_n=50)
# variant: the single ratio instead of two gaps; and release-point similarity
run("diff_type_pairs|whiff|ratio_only", prs[prs.diff_type], "whiff_res", ["tun"] + dc, min_n=50)
run("diff_type_pairs|rv|ratio_only", pr[pr.diff_type], "rv_res", ["tun"] + dc, min_n=100)
run("diff_type_pairs|whiff|release_gap", prs[prs.diff_type], "whiff_res", ["l_rel", "l_plate", "dspeed"] + dc, min_n=50)
# pooled (no pitcher fixed effect): between-pitcher + within
run("diff_type_pairs|whiff|no_pitcher_FE", prs[prs.diff_type].assign(one=1), "whiff_res", ["l_dec", "l_plate", "dspeed"] + dc, min_n=50, demean=False)
# is it a repeatable pitcher trait? pitcher mean of tun, demeaned by pair type (league mean of the pair type), odd/even dates
dt = pr[pr.diff_type].copy(); dt["tun_dm"] = dt.tun - dt.groupby("ptype").tun.transform("mean"); dt["dec_dm"] = dt.l_dec - dt.groupby("ptype").l_dec.transform("mean")
hh = dt.groupby(["pitcher", "fold"]).agg(tun=("tun_dm", "mean"), dec=("dec_dm", "mean"), n=("tun", "size")).unstack("fold").dropna()
hh = hh[(hh.n[0] >= 150) & (hh.n[1] >= 150)]
out["trait_split_half_r_tun"] = float(np.corrcoef(hh.tun[0], hh.tun[1])[0, 1]); out["trait_split_half_r_ldec"] = float(np.corrcoef(hh.dec[0], hh.dec[1])[0, 1]); out["trait_pitchers"] = int(len(hh))
# trait on one fold vs whiff residual on the other fold (out of sample), pitcher level, and the pitch-level residual means
wr = prs[prs.diff_type].groupby(["pitcher", "fold"]).agg(w=("whiff_res", "mean"), nw=("whiff_res", "size")).unstack("fold").dropna()
rr = dt.groupby(["pitcher", "fold"]).rv_res.mean().unstack("fold")
x = hh.join(wr, how="inner"); x = x[(x.nw[0] >= 100) & (x.nw[1] >= 100)]
def cx(a, b): return float(np.corrcoef(a, b)[0, 1])
pairs_ = [(x.tun[0], x.w[1]), (x.tun[1], x.w[0])]
A = np.concatenate([p[0].values for p in pairs_]); Bv = np.concatenate([p[1].values for p in pairs_]); pid = np.concatenate([x.index.values] * 2)
S = pd.DataFrame({"a": A, "b": Bv}, index=pid)
est, lo, hi = cluster_boot(pid, lambda ids: np.corrcoef(S.loc[ids].values.T)[0, 1], B=300)
out["pitcher_trait_tun_vs_other_fold_whiff_res"] = dict(r=float(est), lo=float(lo), hi=float(hi), pitchers=int(len(x)))
S2 = pd.DataFrame({"a": np.concatenate([x.dec[0].values, x.dec[1].values]), "b": Bv}, index=pid)
est, lo, hi = cluster_boot(pid, lambda ids: np.corrcoef(S2.loc[ids].values.T)[0, 1], B=300)
out["pitcher_trait_ldec_vs_other_fold_whiff_res"] = dict(r=float(est), lo=float(lo), hi=float(hi), pitchers=int(len(x)))
out["variants_run"] = variants; print({k: v for k, v in out.items() if "trait" in k})
# leaderboard: pitchers' mean tunnel residual (both folds), different-type pairs, >=300 pairs
nm = pd.read_parquet(f"{ROOT}/data/savant_pitch/2025.parquet", columns=["pitcher", "player_name"]).drop_duplicates("pitcher").set_index("pitcher").player_name
lb = dt.groupby("pitcher").agg(tun=("tun_dm", "mean"), n=("tun", "size")); lb = lb[lb.n >= 300].sort_values("tun"); lb["name"] = nm.reindex(lb.index).values
lb[["name", "tun", "n"]].round(3).head(10).to_csv(f"{OUT}/results/tunnel_lowest10.csv"); lb[["name", "tun", "n"]].round(3).tail(10).to_csv(f"{OUT}/results/tunnel_highest10.csv")
print(lb[["name", "tun", "n"]].round(3).tail(10)); print(lb[["name", "tun", "n"]].round(3).head(5))
json.dump(out, open(f"{OUT}/results/s2_tunnel.json", "w"), indent=1)
