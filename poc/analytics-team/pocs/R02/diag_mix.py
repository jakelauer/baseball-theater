"""R02 development diagnostic (dev seasons only): does a long sit change WHICH innings open with a fastball (the primary
measures only those)? Pitch-1 fastball share and the share measured, long - short, full cell; and in scoreless sits.
Run from the worktree root: python3 poc/analytics-team/pocs/R02/diag_mix.py"""
import sys
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R
for yr in (2023, 2024):
    d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
    S = R.build(d); P, t = S["pin"], S["t"]
    x = t.merge(P[R.KEY + ["first"]], on=R.KEY)
    f1 = x[x.pidx == x["first"]].assign(fb=lambda q: q.pitch_type.isin(R.FB).astype(float))[R.KEY + ["fb"]]
    Q = P.merge(f1, on=R.KEY, how="left")
    Q["has_p1"] = Q.mid_p1.notna().astype(float)
    L, Sh = R.arms(Q.sit.values); cf = R.cells(Q, True)
    print(yr, "pitch-1 fastball share, long-short:", R.fmt(R.matched_diff(Q, "fb", L, Sh, cf), 100, " pts"))
    print(yr, "pitch-1 measured (fastball + baseline), long-short:", R.fmt(R.matched_diff(Q, "has_p1", L, Sh, cf), 100, " pts"))
    z = (Q.sit_runs == 0).values
    print(yr, "fastball share, scoreless sits:", R.fmt(R.matched_diff(Q, "fb", L & z, Sh & z, cf), 100, " pts"))
