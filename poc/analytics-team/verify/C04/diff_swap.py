"""C04 attack: why does relabelling 0.6% of pitches move test A by 0.6 points? Diff the trigger tables of two
emulated Stats API folders (development season 2024 only)."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "poc/analytics-team/pocs/C04")
import numpy as np, pandas as pd
import retreat as R
A, B = sys.argv[1], sys.argv[2]
cells = pd.read_csv(os.path.join(R.FROZEN, "cells_nospray.csv")).cell.astype(str)
TERMS = ("pre", "margin", "pc", "park")
def get(tag):
    T, d, _ = R.season_triggers(2024, None, statsapi_dir=f"poc/analytics-team/verify/C04/scratch/emul_{tag}")
    return R.restrict(T, False, cells)
Ta, Tb = get(A), get(B)
for n, S in ((A, Ta), (B, Tb)):
    print(n, "coef", round(R.retreat_coef(S, R.design(S, TERMS)), 3), "wdiff", round(R.wdiff(S, "post_dev", "n_post"), 3), "n", len(S))
m = Ta.merge(Tb, on=["game_pk", "at_bat"], suffixes=("_a", "_b"))
print("matched triggers", len(m))
fl = m.g_a != m.g_b
print("trigger group flipped:", int(fl.sum()))
dd = (m.post_dev_b - m.post_dev_a)
print("post_dev change, non-flipped triggers: mean by arm (x100):", (dd[~fl].groupby(m.hr_a[~fl]).mean() * 100).round(3).to_dict(),
      "sd", round(dd[~fl].std() * 100, 3))
print("post_dev change, flipped triggers: mean by arm (x100):", (dd[fl].groupby(m.hr_a[fl]).mean() * 100).round(2).to_dict())
# counterfactual: B's tables but with A's values on the flipped triggers only
Tc = Tb.merge(Ta[["game_pk", "at_bat", "g", "grp", "post_dev", "pre_dev", "n_pre", "n_post"]], on=["game_pk", "at_bat"], how="left", suffixes=("", "_a"))
f = Tc.g != Tc.g_a
for c in ("g", "grp", "post_dev", "pre_dev", "n_pre", "n_post"): Tc.loc[f, c] = Tc.loc[f, c + "_a"]
Tc["g"] = Tc.g.astype(int)
print("B with flipped triggers restored to A:", round(R.retreat_coef(Tc, R.design(Tc, TERMS)), 3))
# norm shift: the mean norm of group g in the window
