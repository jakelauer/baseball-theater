"""Alternative readings of ambiguous PREREG sentences, on the saved rebuild triggers (2023-2024 only)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd  # noqa: E402

from rebuild import WIN, design, estimate, fmt, kept_cells  # noqa: E402

BOOT = int(sys.argv[1]) if len(sys.argv) > 1 else 200
A = pd.read_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../scratch/triggers.parquet"))
ns = kept_cells(A, "cell")
sp = kept_cells(A, "cell_sp")
P = A[A["npost"] > 0]


def run(name, T, ycol, ncol, cellcol="cell", keep=None, **kw):
    T = T.reset_index(drop=True)
    if keep is not None:
        parks = sorted(T["home_team"].unique())
        X = design(T, parks)[:, keep]
        print(fmt(name, estimate(T, cellcol, ycol, ncol, X=X, boot=BOOT)), flush=True)
    else:
        print(fmt(name, estimate(T, cellcol, ycol, ncol, boot=BOOT, **kw)), flush=True)


ncols = design(A.head(50).reset_index(drop=True), sorted(A["home_team"].unique())).shape[1]
hr_grp = [0] + list(range(ncols - 3, ncols))          # HR + group FE only
no_pc_m = [0, 1, 2] + list(range(11, ncols))          # drop margin and pitch-count bins

for lab, s in (("2023", 2023), ("2024", 2024), ("pooled", None)):
    sub = A if s is None else A[A.season == s]
    base = sub[sub["cell"].isin(ns)]
    # P1 alternatives
    run(f"P1 HR+group FE only {lab}", base[base.npre > 0], "pre_dev", "npre", keep=hr_grp)
    run(f"P1 no margin/pcount {lab}", base[base.npre > 0], "pre_dev", "npre", keep=[0] + list(range(11, ncols)))
    # P2 alternatives
    run(f"P2 drop pre covariates {lab}", base[base.nother > 0], "other_dev", "nother", drop_pre=True)
    run(f"P2 HR+group FE only {lab}", base[base.nother > 0], "other_dev", "nother", keep=hr_grp)
    run(f"P2 full 15 other window {lab}", base[base.nother == WIN], "other_dev", "nother")
    # primary alternatives
    pb = P if s is None else P[P.season == s]
    run(f"A unweighted-by-npost {lab}", pb[pb["cell"].isin(ns)].assign(one=1.0), "post_dev", "one")
    run(f"A drop margin/pcount {lab}", pb[pb["cell"].isin(ns)], "post_dev", "npost", keep=no_pc_m)
