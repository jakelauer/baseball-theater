"""C11 build adversary, part 6 (development seasons only): (a) and (b) intervals clustered by UMPIRE-season instead of game
(games of one umpire share his leave-out season means and his prior), and a duplicate-key check on the take tables.
Run from the worktree root: taskset -c 0 python3 poc/analytics-team/verify/C11/attack6.py"""
import json, sys
sys.path.insert(0, "poc/analytics-team/pocs/C11")
sys.path.insert(0, "poc/analytics-team/verify/C11")
import numpy as np, pandas as pd
import zone
from attack import season_frames
from attack3 import boot_cl
tks, allG = season_frames("base")
R = {}
for s in (2023, 2024, 2025):
    G = allG[allG.season == s].reset_index(drop=True)
    tk = tks[s][0]
    dup = int(tk.duplicated(["game_pk", "pid"]).sum())
    d = zone.cov_pairs(G, "th").merge(G[["game_pk", "ump"]], on="game_pk")
    ci_a = boot_cl(d.assign(cl=d.ump), 1000)
    t = zone.late_calls(tk, G, "th")
    alt = zone.ALT["th"]
    t["l_alt"], t["l_full"] = zone.crossfit_ll(t, alt), zone.crossfit_ll(t, alt + ["early"])
    g = t.groupby("game_pk")[["l_alt", "l_full"]].sum()
    g["n"] = t.groupby("game_pk").size()
    g = g.reset_index().merge(G[["game_pk", "ump"]], on="game_pk")
    rng = np.random.default_rng(11)
    u = g.ump.unique()
    rows = {x: np.where(g.ump.to_numpy() == x)[0] for x in u}
    vals = []
    for _ in range(1000):
        z = g.iloc[np.concatenate([rows[x] for x in rng.choice(u, len(u))])]
        vals.append((z.l_alt - z.l_full).sum() / z.n.sum() * 1e4)
    R[s] = {"dup_take_keys": dup, "a_cross": zone.cross_cov(d), "a_ci_ump_cluster": ci_a, "b_gain_e4": float((g.l_alt - g.l_full).sum() / g.n.sum() * 1e4),
            "b_ci_ump_cluster_e4": list(np.percentile(vals, [2.5, 97.5])), "umpires": int(len(u))}
    print(s, json.dumps(R[s], default=float), flush=True)
json.dump(R, open("poc/analytics-team/verify/C11/scratch/attack6.json", "w"), indent=1, default=float)
