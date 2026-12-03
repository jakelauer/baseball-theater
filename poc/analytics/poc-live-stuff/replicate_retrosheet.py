"""Replication of "results so far today" on Retrosheet, 1999-2025.
Pre-registration: prereg/poc-live-stuff-replication.md.
Needs data/retro_pa_residuals.parquet (written by poc-callout-truth/part_a.py).
Run: python3 -I poc-live-stuff/replicate_retrosheet.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from harness import prior_cum, ols, decile_gap, slope_boot

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_parquet(os.path.join(HERE, "..", "data", "retro_pa_residuals.parquet"))
df = df[df.season >= 1999].reset_index(drop=True)          # rows are in game order within a game
fit = (df.season <= 2014).to_numpy(); held = ((df.season >= 2015) & (df.season != 2020)).to_numpy()
days = df.date.to_numpy()
bf = df.groupby(["gid", "pitcher"], observed=True).cumcount().to_numpy()
first_p = df.groupby(["gid", "home"], observed=True).pitcher.transform("first").to_numpy()
sp = (df.pitcher.to_numpy() == first_p).astype(float)
look = df.look.to_numpy()
out = {}
for tag in ("registered", "tough"):
    r = df["r_" + tag].to_numpy(); df["_r"] = r
    gp = df.groupby(["gid", "pitcher"], observed=True)._r
    cs = gp.cumsum().to_numpy() - r
    side_cs = df.groupby(["gid", "home"], observed=True)._r.cumsum().to_numpy() - r
    side_n = df.groupby(["gid", "home"], observed=True).cumcount().to_numpy()
    all_cs = df.groupby("gid", observed=True)._r.cumsum().to_numpy() - r; all_n = df.groupby("gid", observed=True).cumcount().to_numpy()
    feat = cs / (bf + 10); raw = cs / np.maximum(bf, 1)
    placebo = (all_cs - side_cs) / ((all_n - side_n) + 10)
    ms, mn = prior_cum(df, ["pitcher"], "_r"); mem = ms / (mn + 300)
    # first-time-through-only version: residuals from look-1 PAs today, outcome on look >= 2
    df["_r1"] = np.where(look == 1, r, 0.0); df["_n1"] = (look == 1).astype(float)
    cs1 = df.groupby(["gid", "pitcher"], observed=True)._r1.cumsum().to_numpy() - df._r1.to_numpy()
    n1 = df.groupby(["gid", "pitcher"], observed=True)._n1.cumsum().to_numpy() - df._n1.to_numpy()
    feat1 = np.where((look >= 2) & (n1 >= 9), cs1 / (n1 + 10), np.nan)
    ok = bf >= 9
    C0 = np.column_stack([np.ones(len(df)), bf, look == 2, look >= 3, sp]).astype(float)
    f, h = fit & ok, held & ok
    b0 = ols(C0[f], r[f]); e0 = r - C0 @ b0                      # outcome after the competitor
    X1 = np.column_stack([C0, feat]); b1 = ols(X1[f], r[f])
    X2 = np.column_stack([C0, feat, placebo, mem]); b2 = ols(X2[f], r[f])
    res = dict(n_fit=int(f.sum()), n_held=int(h.sum()), coef_feature=float(b1[-1]),
               coef_with_controls=dict(feature=float(b2[-3]), other_side_placebo=float(b2[-2]), pitcher_memory=float(b2[-1])),
               held_mse_m0=float(np.mean(e0[h] ** 2)), held_mse_m1=float(np.mean((r[h] - X1[h] @ b1) ** 2)))
    def gap(x, m): g = decile_gap(np.where(m, x, np.nan)[held], e0[held], days[held]); return dict(gap_pts=1000 * g[0], lo=1000 * g[1], hi=1000 * g[2], p=g[3], n=g[4])
    res["headline_gap"] = gap(feat, ok); res["placebo_gap"] = gap(placebo, ok)
    sl = slope_boot(np.where(ok, raw, np.nan)[held], e0[held], days[held]); res["carry_rate"] = dict(slope=sl[0], lo=sl[1], hi=sl[2], n=sl[3])
    res["by_batters_faced"] = {k: gap(feat, m) for k, m in (("9-13", (bf >= 9) & (bf <= 13)), ("14-18", (bf >= 14) & (bf <= 18)), ("19+", bf >= 19))}
    res["first_time_through_predicts_later"] = gap(feat1, np.isfinite(feat1))
    res["starters_only"] = gap(feat, ok & (sp == 1)); res["relievers_only"] = gap(feat, ok & (sp == 0))
    # what the gap looks like in plain terms: mean raw wOBA-vs-expected so far today in each tenth
    q = np.nanquantile(np.where(h, feat, np.nan), [.1, .9]); res["raw_so_far_in_bottom_and_top_tenth_pts"] = [
        1000 * float(np.mean(raw[h & (feat <= q[0])])), 1000 * float(np.mean(raw[h & (feat >= q[1])]))]
    out[tag] = res
json.dump(out, open(os.path.join(HERE, "results", "replication_retrosheet.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
