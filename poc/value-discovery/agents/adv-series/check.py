"""adv-series: independent re-checks of series-pitchers' headline numbers.

Run from the worktree root (after build.py):
    nice -n 19 python3 poc/value-discovery/agents/adv-series/check.py > poc/value-discovery/agents/adv-series/check.log

Own series definition: in a team's own schedule ordered by date and game number, a new series starts
when the opponent or the park changes, or when more than 3 days pass (theirs: 4 days).
Own controls, own fixed-effect sweep, own clustering (matchup-season: every game between the two clubs
that season, both rows, one cluster), analytic cluster-robust standard errors.
"""
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("poc/value-discovery/agents/adv-series/scratch")
RNG = np.random.default_rng(7)
ERAS = {"all-no2020": lambda s: s != 2020, "fit98-14": lambda s: s <= 2014, "test15-25": lambda s: (s >= 2015) & (s != 2020), "23-25": lambda s: s >= 2023}

tg = pd.read_parquet(D / "tg.parquet")
pg = pd.read_parquet(D / "pg.parquet")
# final score from the other row of the game
o = tg[["gid", "batteam", "rs"]].rename(columns={"batteam": "pitteam", "rs": "ra"})
tg = tg.merge(o, on=["gid", "pitteam"])
tg["win"] = np.where(tg.rs > tg.ra, 1.0, np.where(tg.rs < tg.ra, 0.0, np.nan))
tg["home"] = (tg.gid.str[:3] == tg.batteam).astype(float)
tg["gnum"] = tg.gid.str[-1].astype(int)
tg["day"] = pd.to_datetime(tg.date.astype(str).str[:8], format="%Y%m%d")
tg = tg.sort_values(["batteam", "season", "day", "gnum"]).reset_index(drop=True)
gb = tg.groupby(["batteam", "season"], sort=False)
gap = (tg.day - gb.day.shift()).dt.days
new = (tg.pitteam != gb.pitteam.shift()) | (tg.site != gb.site.shift()) | (gap > 3) | gap.isna()
tg["sid"] = new.cumsum()
tg["k"] = tg.groupby("sid").cumcount() + 1
print("team-games", len(tg), "series", tg.sid.nunique(), "ties/no result", int(tg.win.isna().sum()))

# ------------------------------------------------------------------ part 1: raw correlations
pgm = pg.merge(tg[["gid", "pitteam", "sid"]], on=["gid", "pitteam"])  # the BATTING team's series id: pitchers it faced
dist = pgm.groupby("sid").pitcher.nunique().rename("distinct")
S = tg.groupby("sid").agg(season=("season", "first"), g=("gid", "size"), w=("win", "sum"), gd=("win", "count"), apps=("o_apps", "sum"), np=("np_seen", "sum")).join(dist)
S = S[S.gd > 0]
S["wp"] = S.w / S.gd
S["apps_g"], S["dist_g"], S["np_g"] = S.apps / S.g, S.distinct / S.g, S.np / S.g


def boot_r(x, y, B=300):
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = np.corrcoef(x, y)[0, 1]
    n = len(x)
    rs = []
    for _ in range(B):
        i = RNG.integers(0, n, n)
        rs.append(np.corrcoef(x[i], y[i])[0, 1])
    return r, *np.percentile(rs, [2.5, 97.5])


print("\nPART 1 series level: r with series win%  (theirs: appearances/g +0.048, distinct/g +0.140; fit .066/.162 test .025/.132 23-25 -.013/.111)")
for era, f in {**ERAS, "2020": lambda s: s == 2020}.items():
    s = S[f(S.season)]
    a = boot_r(s.apps_g, s.wp)
    b = boot_r(s.dist_g, s.wp)
    c = boot_r(s.np_g, s.wp)
    print(f"  {era:11s} n={len(s):6d}  apps/g r={a[0]:+.3f} ({a[1]:+.3f},{a[2]:+.3f})  distinct/g r={b[0]:+.3f} ({b[1]:+.3f},{b[2]:+.3f})  pitches/g r={c[0]:+.3f}")

TS = tg.groupby(["batteam", "season"]).agg(apps=("o_apps", "mean"), w=("win", "mean")).reset_index()
TS = TS[TS.season != 2020]
TS["apps_c"] = TS.apps - TS.groupby("season").apps.transform("mean")
TS["w_c"] = TS.w - TS.groupby("season").w.transform("mean")
print("\nPART 1 season level (league-season mean removed; theirs +0.203 (0.134, 0.268); fit .159 test .291 23-25 .395)")
for era, f in ERAS.items():
    s = TS[f(TS.season)]
    a = boot_r(s.apps_c, s.w_c)
    print(f"  {era:11s} n={len(s)} r={a[0]:+.3f} ({a[1]:+.3f},{a[2]:+.3f})")

G = tg[tg.win.notna()].copy()
print("\nPART 1 game level: r(apps, win); partial r holding own runs fixed (theirs +0.058, -0.188)")
for era, f in ERAS.items():
    g = G[f(G.season)]
    r0 = np.corrcoef(g.o_apps, g.win)[0, 1]
    # hold own runs fixed exactly: demean both within each own-runs value (and season)
    key = [g.rs.clip(upper=20), g.season]
    xa = g.o_apps - g.groupby(key).o_apps.transform("mean")
    wa = g.win - g.groupby(key).win.transform("mean")
    r1 = np.corrcoef(xa, wa)[0, 1]
    # linear control version
    X = np.column_stack([np.ones(len(g)), g.rs])
    rx = g.o_apps - X @ np.linalg.lstsq(X, g.o_apps, rcond=None)[0]
    rw = g.win - X @ np.linalg.lstsq(X, g.win, rcond=None)[0]
    r2 = np.corrcoef(rx, rw)[0, 1]
    print(f"  {era:11s} raw r={r0:+.3f}  partial (runs as categories) r={r1:+.3f}  partial (linear runs) r={r2:+.3f}")


# ------------------------------------------------------------------ part 3: cross-game
def sweep(M, a, b, iters=40):
    M = M.astype(float).copy()
    for _ in range(iters):
        for f in (a, b):
            s = np.zeros((f.max() + 1, M.shape[1]))
            np.add.at(s, f, M)
            M -= (s / np.bincount(f)[:, None])[f]
    return M


def ols(df, y, xs, ctrl, cl="mcl", fe=True):
    cols = [y] + xs + ctrl
    M = df[cols].to_numpy(float)
    if fe:
        M = sweep(M, pd.factorize(df.ts)[0], pd.factorize(df.os)[0])
    else:
        M = np.column_stack([M - M.mean(0)])
    Y, X = M[:, 0], M[:, 1:]
    XtXi = np.linalg.pinv(X.T @ X)
    b = XtXi @ X.T @ Y
    e = Y - X @ b
    c = pd.factorize(df[cl])[0]
    sc = np.zeros((c.max() + 1, X.shape[1]))
    np.add.at(sc, c, X * e[:, None])
    V = XtXi @ (sc.T @ sc) @ XtXi
    se = np.sqrt(np.diag(V))
    return {x: (b[i], se[i]) for i, x in enumerate(xs)}


def pr(tag, res, x, s=1.0):
    b, se = res[x]
    print(f"    {tag:58s} {b * s:+.4f} ({(b - 1.96 * se) * s:+.4f}, {(b + 1.96 * se) * s:+.4f})  se {se * s:.4f}  MDE80 {2.8 * se * s:.4f}")


# previous game of the same series, for each row: O's pen line vs T (O's row = pitching side of T's row)
tg["prev_gap"] = (tg.day - tg.groupby("sid").day.shift()).dt.days
for c in ["o_pen_np", "o_rel", "rs", "ra", "inn", "ost_bf", "ost_r", "win"]:
    tg["p_" + c] = tg.groupby("sid")[c].shift()
# T's own pen in the previous game = the opponent row's o_pen_np of the previous game
own = tg[["gid", "batteam", "o_pen_np", "o_rel"]].rename(columns={"batteam": "pitteam", "o_pen_np": "own_pen_np_g", "o_rel": "own_rel_g"})
tg = tg.merge(own, on=["gid", "pitteam"], how="left")
tg["p_own_pen_np"] = tg.groupby("sid").own_pen_np_g.shift()
# cumulative over earlier games in the series
for c in ["o_pen_np", "o_rel"]:
    tg["cum_" + c] = tg.groupby("sid")[c].cumsum() - tg[c]
tg["cum_mar"] = tg.groupby("sid").rs.cumsum() - tg.rs - (tg.groupby("sid").ra.cumsum() - tg.ra)
tg["ts"] = tg.batteam + tg.season.astype(str)
tg["os"] = tg.pitteam + tg.season.astype(str)
pair = np.where(tg.batteam < tg.pitteam, tg.batteam + tg.pitteam, tg.pitteam + tg.batteam)
tg["mcl"] = pd.Series(pair) + tg.season.astype(str)
tg["hcl"] = tg.gid.str[:3] + tg.season.astype(str)
tg["p_mar"] = tg.p_rs - tg.p_ra
tg["p_tot"] = tg.p_rs + tg.p_ra
tg["p_ext"] = (tg.p_inn > 9).astype(float)
tg["p_dh"] = (tg.prev_gap == 0).astype(float)
tg["r_early"] = tg.rs - tg.r_late
# short opposing start yesterday: O's starter faced <= 9 batters and <= 1 run scored while he was in
tg["p_short"] = ((tg.p_ost_bf <= 9) & (tg.p_ost_r <= 1)).astype(float)
for kk in (3, 4):
    tg[f"k{kk}"] = (tg.k >= kk).astype(float) if kk == 4 else (tg.k == kk).astype(float)

Y1 = tg[(tg.k >= 2) & (tg.prev_gap <= 1) & tg.win.notna() & (tg.season != 2020)].copy()
print(f"\nPART 3 rows: games 2+ whose previous series game was yesterday or earlier today: {len(Y1)}  "
      f"O pen pitches prev game mean {Y1.p_o_pen_np.mean():.1f} sd {Y1.p_o_pen_np.std():.1f}")
base = ["home", "k3", "k4", "p_own_pen_np", "p_dh"]
margin = ["p_mar", "p_tot", "p_ext"]
for era, f in ERAS.items():
    d = Y1[f(Y1.season)]
    print(f"\n  == {era}  n={len(d)}")
    for spec, ctrl in [("FE only (no earlier-game outcome controls)", base), ("FE + prev margin, total runs, extras", base + margin)]:
        for y in ["win", "rs", "r_late", "r_early"]:
            r = ols(d, y, ["p_o_pen_np"], ctrl)
            pr(f"{y:7s} per 10 O-pen pitches yesterday | {spec}", r, "p_o_pen_np", 10)
    r = ols(d, "win", ["p_o_pen_np"], base + margin, cl="hcl")
    pr("win, same, clustered by home team-season", r, "p_o_pen_np", 10)
    r = ols(d, "win", ["p_o_pen_np"], base + margin + ["p_ost_bf"], fe=True)
    pr("win, + O starter's batters faced yesterday", r, "p_o_pen_np", 10)
    # no fixed effects at all, only home/k: the over-control question from the other side
    r = ols(d, "win", ["p_o_pen_np"], base, fe=False)
    pr("win, NO fixed effects, no outcome controls", r, "p_o_pen_np", 10)

# ---- cleaner variation 1: O's starter left early yesterday with few runs (injury/ejection/rain-like)
print("\nSHOCK A: O's starter yesterday faced <=9 batters and allowed <=1 run (pen forced to cover; not a knockout)")
for era, f in ERAS.items():
    d = Y1[f(Y1.season)]
    n1 = int(d.p_short.sum())
    fs = ols(d, "p_o_pen_np", ["p_short"], base + margin)
    rw = ols(d, "win", ["p_short"], base + margin)
    rr = ols(d, "rs", ["p_short"], base + margin)
    rl = ols(d, "r_late", ["p_short"], base + margin)
    b0 = fs["p_short"][0]
    print(f"  {era:11s} shocked rows {n1}: first stage +{b0:.1f} O-pen pitches yesterday")
    pr("   reduced form win", rw, "p_short")
    pr("   reduced form runs", rr, "p_short")
    pr("   reduced form runs inn 7+", rl, "p_short")
    print(f"     implied per 10 pitches: win {10 * rw['p_short'][0] / b0:+.4f} (se {10 * rw['p_short'][1] / b0:.4f}); runs {10 * rr['p_short'][0] / b0:+.4f} (se {10 * rr['p_short'][1] / b0:.4f})")

# ---- cleaner variation 2: extra innings yesterday (both pens drained); runs today (total, and T's)
print("\nSHOCK B: previous game in the series went extra innings (both pens drained); vs other games, controlling prev |margin|")
Y1["p_absm"] = Y1.p_mar.abs()
Y1["p_close"] = (Y1.p_absm <= 1).astype(float)
for era, f in ERAS.items():
    d = Y1[f(Y1.season)]
    c = ["home", "k3", "k4", "p_dh", "p_close", "p_tot"]
    fs = ols(d, "p_o_pen_np", ["p_ext"], c)
    rr = ols(d, "rs", ["p_ext"], c)
    rl = ols(d, "r_late", ["p_ext"], c)
    b0 = fs["p_ext"][0]
    print(f"  {era:11s} extras rows {int(d.p_ext.sum())}: first stage +{b0:.1f} O-pen pitches")
    pr("   T runs today", rr, "p_ext")
    pr("   T runs inn 7+ today", rl, "p_ext")
    print(f"     implied runs per 10 O-pen pitches {10 * rr['p_ext'][0] / b0:+.4f} (se {10 * rr['p_ext'][1] / b0:.4f})")

# ---- manager offset and the late-inning lead
print("\nOFFSET: O's starter batters faced today per 10 O-pen pitches yesterday (theirs +0.117 (0.104, 0.130))")
for era, f in ERAS.items():
    d = Y1[f(Y1.season)]
    r = ols(d, "ost_bf", ["p_o_pen_np"], base + margin)
    pr(f"{era} starter BF", r, "p_o_pen_np", 10)
    r = ols(d, "ost_r", ["p_o_pen_np"], base + margin)
    pr(f"{era} runs while O starter in", r, "p_o_pen_np", 10)
    r = ols(d, "r_pen", ["p_o_pen_np"], base + margin)
    pr(f"{era} runs while O pen in", r, "p_o_pen_np", 10)
# placebo for the offset: O's pen load against ANOTHER club yesterday is not available in this script;
# instead: O's pen load two games ago in the same series, holding yesterday's
Y2 = tg[(tg.k >= 2) & tg.win.notna() & (tg.season != 2020)].copy()
print("\nLATE LEAD: runs in innings 7+ per O relief appearance in earlier games of the series (theirs +0.011 (0.003, 0.020)); placebo innings 1-6")
for era, f in ERAS.items():
    d = Y2[f(Y2.season)]
    c = ["home", "k3", "k4", "cum_mar"]
    for y in ["r_late", "r_early", "rs", "win"]:
        r = ols(d, y, ["cum_o_rel", "cum_o_pen_np"], c)
        pr(f"{era} {y:7s} per relief appearance (pitches held)", r, "cum_o_rel")
        r = ols(d, y, ["cum_o_rel"], c)
        pr(f"{era} {y:7s} per relief appearance (pitches not held)", r, "cum_o_rel")

# ---- conversion: the most patient hitter, from raw
print("\nCONVERSION inputs")
sh = len(Y1) / len(tg[(tg.win.notna()) & (tg.season != 2020)])
print(f"  share of team-games with an in-series game yesterday: {sh:.3f}")

# ---- over-control check: no fixed effects; team quality from games OUTSIDE this series only
print("\nOVER-CONTROL: no FE, both clubs' season run rates and win% with this series left out")
tq = tg[tg.win.notna()]
for side, key, sidc, rs, ra in [("t", "ts", "sid", "rs", "ra")]:
    pass
agg = tq.groupby("ts").agg(n=("rs", "size"), rs=("rs", "sum"), ra=("ra", "sum"), w=("win", "sum"))
sagg = tq.groupby(["ts", "sid"]).agg(n=("rs", "size"), rs=("rs", "sum"), ra=("ra", "sum"), w=("win", "sum"))
lo = (agg.reindex(sagg.index.get_level_values(0)).to_numpy() - sagg.to_numpy())
lo = pd.DataFrame(lo, index=sagg.index, columns=["n", "rs", "ra", "w"])
lo["q_rs"], lo["q_ra"], lo["q_w"] = lo.rs / lo.n, lo.ra / lo.n, lo.w / lo.n
lo = lo[["q_rs", "q_ra", "q_w"]].reset_index()
Y1 = Y1.merge(lo, on=["ts", "sid"], how="left")
# opponent's quality outside this series: the opponent's own series id for the same games
opp_sid = tg[["gid", "batteam", "sid"]].rename(columns={"batteam": "pitteam", "sid": "osid"})
Y1 = Y1.merge(opp_sid, on=["gid", "pitteam"], how="left")
lo2 = lo.rename(columns={"ts": "os", "sid": "osid", "q_rs": "o_rs", "q_ra": "o_ra", "q_w": "o_w"})
Y1 = Y1.merge(lo2, on=["os", "osid"], how="left")
Y1 = Y1.dropna(subset=["q_rs", "o_rs"])
for era, f in ERAS.items():
    d = Y1[f(Y1.season)]
    qc = ["q_rs", "q_ra", "q_w", "o_rs", "o_ra", "o_w"]
    r = ols(d, "win", ["p_o_pen_np"], base + qc, fe=False)
    pr(f"{era} win, no FE, leave-series-out quality", r, "p_o_pen_np", 10)
    r = ols(d, "win", ["p_o_pen_np"], base + qc + margin, fe=False)
    pr(f"{era} win, same + prev margin/total/extras", r, "p_o_pen_np", 10)
