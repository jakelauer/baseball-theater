"""Blind rebuild of R01 from PREREG prose only. Usage: python3 rebuild.py 2023|2024"""
import sys, numpy as np, pandas as pd
P = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/%d.parquet"
GROUP = {**{k: 0 for k in ("FF", "SI", "FC", "FA")}, **{k: 1 for k in ("SL", "ST", "SV", "CU", "KC", "CS")}, **{k: 2 for k in ("CH", "FS", "FO", "SC", "KN", "EP")}}
OUTS = {"field_out", "sac_fly", "double_play", "sac_fly_double_play", "triple_play", "force_out", "grounded_into_double_play"}
COLS = ["pitch_type", "game_date", "game_type", "batter", "pitcher", "stand", "events", "balls", "strikes", "on_1b", "on_2b", "on_3b", "outs_when_up",
        "game_pk", "at_bat_number", "pitch_number", "launch_speed", "launch_angle"]
season = int(sys.argv[1]); NB = 300
frames = []
for y in (season - 1, season):
    try: d = pd.read_parquet(P % y, columns=COLS)
    except Exception: continue
    d = d[d.game_type == "R"].copy(); frames.append(d)
d = pd.concat(frames, ignore_index=True)
d["day"] = (pd.to_datetime(d.game_date) - pd.Timestamp("2000-01-01")).dt.days.astype(np.int32)
d["g"] = d.pitch_type.map(GROUP)
d = d.sort_values(["game_date", "game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
d["last"] = ~d.duplicated(["game_pk", "at_bat_number"], keep="last")
d["side"] = (d.stand == "R").astype(np.int8)
d["cell"] = d.balls.astype(int) * 3 + d.strikes.astype(int)
d["bases"] = d.on_1b.notna().astype(int) + 2 * d.on_2b.notna().astype(int) + 4 * d.on_3b.notna().astype(int)
d["state"] = d.outs_when_up.astype(int) * 8 + d.bases
has = d.g.notna().values
oh = np.zeros((len(d), 3), np.float32); oh[has, d.g[has].astype(int).values] = 1
HL = 32.0

def prior_decay(keys, day, oh, hl):
    """for each row: decayed sum of oh over strictly earlier days in same key group (rows already date-sorted)."""
    df = pd.DataFrame({"k": keys, "day": day}); 
    for j in range(3): df["c%d" % j] = oh[:, j]
    agg = df.groupby(["k", "day"], sort=True).sum().reset_index()
    out = np.zeros((len(agg), 3)); k = agg.k.values; dy = agg.day.values; c = agg[["c0", "c1", "c2"]].values
    s = np.zeros(3)
    for i in range(len(agg)):
        if i == 0 or k[i] != k[i - 1]: s = np.zeros(3)
        else: s = (s + c[i - 1]) * 0.5 ** ((dy[i] - dy[i - 1]) / hl)
        out[i] = s
    agg[["s0", "s1", "s2"]] = out
    m = df[["k", "day"]].merge(agg[["k", "day", "s0", "s1", "s2"]], on=["k", "day"], how="left")
    return m[["s0", "s1", "s2"]].values

def prior_cum(keys, day, oh):
    df = pd.DataFrame({"k": keys, "day": day})
    for j in range(3): df["c%d" % j] = oh[:, j]
    agg = df.groupby(["k", "day"], sort=True).sum().reset_index()
    cs = agg.groupby("k")[["c0", "c1", "c2"]].cumsum().values - agg[["c0", "c1", "c2"]].values
    agg[["s0", "s1", "s2"]] = cs
    m = df[["k", "day"]].merge(agg[["k", "day", "s0", "s1", "s2"]], on=["k", "day"], how="left")
    return m[["s0", "s1", "s2"]].values

# pitcher cell key: pitcher, side, count
pk = (d.pitcher.astype(np.int64) * 100 + d.side * 20 + d.cell).values
S = prior_decay(pk, d.day.values, oh, HL)
L = prior_cum((d.side * 20 + d.cell).values, d.day.values, oh)            # league share for count x side
Lall = prior_cum(np.zeros(len(d), int), d.day.values, oh)
Lst = prior_cum(d.state.values, d.day.values, oh)
def shr(a): return a / np.maximum(a.sum(1, keepdims=True), 1e-9)
league = shr(L); shift = shr(Lst) - shr(Lall)
norm = (S + 50 * league) / (S.sum(1, keepdims=True) + 50) + shift
norm = np.clip(norm, 0, 1)
resid = oh - norm
resid[~has] = np.nan
d["r0"], d["r1"], d["r2"] = resid[:, 0], resid[:, 1], resid[:, 2]
d = d[d.game_date.astype(str).str[:4] == str(season)].reset_index(drop=True)
d = d[d.g.notna() | d["last"]]  # keep PA-ending pitch even if untyped (its group NaN)

# PA table
d["firstp"] = d.pitch_number == 1
d["ab_key"] = d.game_pk.astype(np.int64) * 1000 + d.at_bat_number
R = d[["r0", "r1", "r2"]].values
R0 = np.nan_to_num(R); V = (~np.isnan(R)).astype(float)
pa = d.groupby("ab_key", sort=False).agg(game=("game_pk", "first"), ab=("at_bat_number", "first"), batter=("batter", "first"), pitcher=("pitcher", "first"),
                                          date=("game_date", "first"))
for j in range(3):
    d["s%d" % j] = R0[:, j]; d["n%d" % j] = V[:, j]
sums = d.groupby("ab_key", sort=False)[["s0", "s1", "s2", "n0", "n1", "n2"]].sum()
fp = d[d.firstp].groupby("ab_key")[["r0", "r1", "r2"]].first()
fp.columns = ["f0", "f1", "f2"]
lastrows = d[d["last"]].set_index("ab_key")
pa = pa.join(sums).join(fp).join(lastrows[["g", "events", "launch_speed", "launch_angle"]])
pa = pa.sort_values(["game", "ab"]).reset_index()
pa["pidx"] = pa.groupby(["game", "pitcher"]).cumcount()
# rematch: batter's next PA vs same pitcher same game
pa["nxt"] = pa.groupby(["game", "pitcher", "batter"]).cumcount()
key = pa.set_index(["game", "pitcher", "batter", "nxt"]).index
pa["rem_i"] = pd.Series(np.arange(len(pa)), index=key).reindex(pd.MultiIndex.from_arrays([pa.game, pa.pitcher, pa.batter, pa.nxt + 1])).values
pa["gp"] = pa.groupby(["game", "pitcher"]).ngroup()
gp = pa.gp.values; pidx = pa.pidx.values; bat = pa.batter.values
starts = {}
# index arrays per gp
order = np.argsort(gp * 1000 + pidx, kind="stable")
pos = {}
for i in order: pos.setdefault(gp[i], []).append(i)
S6 = pa[["s0", "s1", "s2"]].values; N6 = pa[["n0", "n1", "n2"]].values; F6 = pa[["f0", "f1", "f2"]].values

def others(ri, excl_trigger=True, window=2, trig=None):
    lst = pos[gp[ri]]; k = pidx[ri]
    sel = [lst[j] for j in range(max(0, k - window), min(len(lst), k + window + 1)) if j != k and bat[lst[j]] != bat[ri]]
    return sel

rows = []
for t in np.where(~np.isnan(pa.rem_i.values) & pa.g.notna().values)[0]:
    ri = int(pa.rem_i.values[t]); g = int(pa.g.values[t])
    n = N6[ri, g]
    if n == 0: continue
    own = S6[ri, g] / n
    sel = others(ri)
    if not sel: continue
    ss = S6[sel, g].sum(); nn = N6[sel, g].sum()
    if nn == 0: continue
    d_ = 100 * (own - ss / nn)
    f_own = F6[ri, g]
    fo = F6[sel, g]; fo = fo[~np.isnan(fo)]
    d1 = 100 * (f_own - fo.mean()) if (not np.isnan(f_own) and len(fo)) else np.nan
    rows.append((t, g, d_, d1))
T = pd.DataFrame(rows, columns=["t", "g", "d", "d1"])
T = T.join(pa.loc[T.t, ["game", "events", "launch_speed", "launch_angle"]].reset_index(drop=True))
ls, la, ev = T.launch_speed, T.launch_angle, T.events
T["arm"] = ""
air = ev.isin(OUTS) & (la >= 10) & (la < 45)
bins = {"air<80": air & (ls < 80), "air80-90": air & (ls >= 80) & (ls < 90), "air90-100": air & (ls >= 90) & (ls < 100), "air100+": air & (ls >= 100),
        "single": ev == "single", "loudout": ev.isin(OUTS) & (ls >= 100) & (la >= 15) & (la <= 45),
        "hr_loud": (ev == "home_run") & (ls >= 100) & (la >= 15) & (la <= 45), "walk": ev == "walk", "hbp": ev == "hit_by_pitch"}
print("season", season, "triggers w/ rematch", len(T), {k: int(v.sum()) for k, v in bins.items()})

games = T.game.values; ug, gi = np.unique(games, return_inverse=True); G = len(ug)
def cellsums(mask, col):
    """per game, per group: sum of col and count"""
    m = mask.values & ~np.isnan(T[col].values)
    s = np.zeros((G, 3)); c = np.zeros((G, 3))
    np.add.at(s, (gi[m], T.g.values[m]), T[col].values[m]); np.add.at(c, (gi[m], T.g.values[m]), 1)
    return s, c
def contrast(a, b, w):
    sa, ca = a; sb, cb = b
    A = (w @ sa).sum() / (w @ ca).sum()
    sh = (w @ ca) / (w @ ca).sum()
    mb = (w @ sb) / np.maximum(w @ cb, 1e-9)
    return A - (sh * mb).sum()
rng = np.random.default_rng(7)
W = [np.ones(G)] + [np.bincount(rng.integers(0, G, G), minlength=G).astype(float)[None, :] for _ in range(NB)]
def report(name, A, B, col):
    a = cellsums(bins[A], col); b = cellsums(bins[B], col)
    est = contrast(a, b, np.ones((1, G)))
    bs = [contrast(a, b, w) for w in W[1:]]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print(f"{name:34s} {est:+7.2f} [{lo:+6.2f}, {hi:+6.2f}]  nA={int((bins[A] & T[col].notna()).sum())}")
    return est
for col, nm in (("d", "whole"), ("d1", "first")):
    print("--", nm)
    report("T1 air100+ minus air<80", "air100+", "air<80", col)
    for b in ("air80-90", "air90-100"): report(b + " minus air<80", b, "air<80", col)
    for a in ("single", "loudout", "hr_loud", "hbp"): report(a + " minus walk", a, "walk", col)
    for g in ("walk",):
        x = T[bins[g] & T[col].notna()][col]; print("walk alone", round(x.mean(), 2))
for nm in ("air<80", "air80-90", "air90-100", "air100+"):
    print(nm, "raw mean d", round(T[bins[nm]].d.mean(), 2))
