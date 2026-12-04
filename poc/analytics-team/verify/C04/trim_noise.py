"""C04 attack: test A frozen (cells 2-98%) vs trimmed (10-90%) on emulated Stats API folders with label noise
(development season 2024 only). Shows how much a few relabelled heavy-weight loud outs move each version."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "poc/analytics-team/pocs/C04")
import numpy as np, pandas as pd
import retreat as R
TERMS = ("pre", "margin", "pc", "park")
cd = pd.read_csv(os.path.join(R.FROZEN, "cells_nospray.csv"))
trim = cd[(cd.hr_rate > 0.10) & (cd.hr_rate < 0.90)].cell.astype(str)
for tag in sys.argv[1:]:
    T, d, _ = R.season_triggers(2024, None, statsapi_dir=f"poc/analytics-team/verify/C04/scratch/emul_{tag}")
    row = [tag]
    for cells in (cd.cell.astype(str), trim):
        S = R.restrict(T, False, cells); X = R.design(S, TERMS)
        e, lo, hi, dr = R.game_boot(S, lambda m: R.retreat_coef(S, X, m), B=300, seed=4)
        row.append(f"{e:+.2f} [{lo:+.2f}, {hi:+.2f}]")
    print(f"{row[0]:6s} frozen {row[1]}   trimmed 10-90% {row[2]}", flush=True)
