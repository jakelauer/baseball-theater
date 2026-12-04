"""Probe P1 sample/weight readings and spray-boundary readings (2023-2024 saved triggers only)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rebuild import design, estimate, fmt, kept_cells
A = pd.read_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../scratch/triggers.parquet"))
ns = kept_cells(A, "cell")
nc = design(A.head(50).reset_index(drop=True), sorted(A.home_team.unique())).shape[1]
hg = [0] + list(range(nc - 3, nc))
for lab, s in (("2023", 2023), ("2024", 2024), ("pooled", None)):
    sub = A if s is None else A[A.season == s]
    b = sub[sub.cell.isin(ns) & (sub.npre > 0) & (sub.npost > 0)].reset_index(drop=True)
    X = design(b, sorted(b.home_team.unique()))
    print(fmt(f"P1 primary sample, HR+grp, w=cw*npre {lab}", estimate(b, "cell", "pre_dev", "npre", X=X[:, hg], boot=100)))
    print(fmt(f"P1 primary sample, HR+grp, w=cw*npost {lab}", estimate(b, "cell", "pre_dev", "npost", X=X[:, hg], boot=100)))
    print(fmt(f"P1 primary sample, full-pre, w=cw*npre {lab}", estimate(b, "cell", "pre_dev", "npre", X=np.delete(X, [1, 2], 1), boot=100)))
# spray boundary readings
a = np.degrees(np.arctan2(A.hc_x - 125.42, 198.27 - A.hc_y))
L = A.side == 1
for name, pull, cen in (("strict pull, centre<=15", np.where(L, a > 15, a < -15), np.abs(a) <= 15),
                         ("pull>=15, centre<15", np.where(L, a >= 15, a <= -15), np.abs(a) < 15)):
    sb = np.where(pull, 0, np.where(cen, 1, 2))
    c = np.where(A.hc_x.isna(), -1, A.cell * 10 + sb)
    B = A.assign(cs=c)
    print(name, len(kept_cells(B, "cs")), "| incl. empty-window and all:", len(kept_cells(B[B.cs >= 0], "cs")))
# HR rate boundaries: how many spray cells sit exactly at a boundary?
r = A[A.cell_sp >= 0].groupby("cell_sp").hr.agg(["mean", "size"])
print("spray cells with rate in [0.015,0.025] or [0.975,0.985]:", r[((r["mean"] >= .015) & (r["mean"] <= .025)) | ((r["mean"] >= .975) & (r["mean"] <= .985))].to_string())
