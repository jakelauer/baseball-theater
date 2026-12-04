"""C11 build adversary, part 4 (development seasons 2023-2025 only): can catcher framing fake the cross-half covariance?
Run from the worktree root on one core: taskset -c 0 python3 poc/analytics-team/verify/C11/attack4.py

Each half's catcher (the catcher with the most takes in that half's innings 1-9) gets a season framing level: his surplus over
his OTHER games this season. Reports the cross-game correlation of the two catchers' levels, and the primary cross- and
same-half covariances after subtracting each half's catcher level from that half's early and late deviations.
Writes scratch/attack4.json."""
import json
import sys

sys.path.insert(0, "poc/analytics-team/pocs/C11")
sys.path.insert(0, "poc/analytics-team/verify/C11")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import zone  # noqa: E402
from attack import season_frames  # noqa: E402

R = {}
tks, allG = season_frames("base")
for s in (2023, 2024, 2025):
    G = allG[allG.season == s].reset_index(drop=True)
    tk = tks[s][0]
    t = tk[tk.inning <= 9]
    main = t.groupby(["game_pk", "half", "catcher"]).size().reset_index(name="n").sort_values("n").drop_duplicates(["game_pk", "half"], keep="last")
    cg = t.groupby(["game_pk", "catcher"])[["r", "w"]].sum().reset_index()
    tot = cg.groupby("catcher")[["r", "w"]].transform("sum")
    cg["lvl"] = (tot.r - cg.r) / (tot.w - cg.w)
    main = main.merge(cg[["game_pk", "catcher", "lvl"]], on=["game_pk", "catcher"])
    lv = main.pivot(index="game_pk", columns="half", values="lvl")
    d = zone.cov_pairs(G, "th", "loo").set_index("game_pk").join(lv, how="inner").dropna().reset_index()
    adj = d.assign(eT=d.eT - d["T"], lT=d.lT - d["T"], eB=d.eB - d["B"], lB=d.lB - d["B"])
    ci, _ = zone.boot_games(adj, zone.cross_cov, 1000)
    R[s] = {"games": len(d), "corr_home_vs_visiting_catcher_level": float(np.corrcoef(d["T"], d["B"])[0, 1]),
            "cross_raw": zone.cross_cov(d), "same_raw": zone.same_cov(d), "cross_catcher_adj": zone.cross_cov(adj), "ci_adj": list(ci),
            "same_catcher_adj": zone.same_cov(adj)}
    print(s, json.dumps(R[s], default=float), flush=True)
json.dump(R, open("poc/analytics-team/verify/C11/scratch/attack4.json", "w"), indent=1, default=float)
