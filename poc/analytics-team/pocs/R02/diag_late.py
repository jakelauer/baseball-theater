"""R02 development diagnostic (dev seasons only): why are pitches 11-20 still slow after a long sit under the primary
in-game baseline? Compares baselines (previous inning, earlier innings only) and matching cells (full vs simple), the
baseline gap itself, and the share of innings reaching pitch 11. Run from the worktree root:
python3 poc/analytics-team/pocs/R02/diag_late.py"""
import sys
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R
for yr in (2023, 2024):
    d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
    S = R.build(d); P = S["pin"]; F = S["F"]
    L, Sh = R.arms(P.sit.values); cf, cs = R.cells(P, True), R.cells(P, False)
    print("==", yr)
    for c in ("prv_late", "prv_d610", "prv_d45", "mid_late"):
        print("  %-10s full %s" % (c, R.fmt(R.matched_diff(P, c, L, Sh, cf))))
        print("  %-10s simp %s" % (c, R.fmt(R.matched_diff(P, c, L, Sh, cs))))
    # raw speed (no baseline) of late pitches, and the baselines themselves, per pitcher-inning
    bm = R.baseline_mid(F); bp = R.baseline_prev(F)
    x = F[R.KEY + ["k"]].copy(); x["spd"] = F.speed.values; x["bm"] = bm; x["bp"] = bp
    x["ok"] = np.isfinite(bm)
    late = x[x.k.between(10, 19) & x.ok].groupby(R.KEY)[["bm", "bp"]].mean()
    late["bm_minus_bp"] = late.bm - late.bp
    Q = P.merge(late.reset_index(), on=R.KEY, how="left")
    print("  baseline gap (b_mid - b_prev) on late pitches, long - short:", R.fmt(R.matched_diff(Q, "bm_minus_bp", L, Sh, cf)))
    # does a long sit slow the innings AFTER it (later innings feed b_mid)? next inning's pitch 6+ vs his game
    # use: has a later inning; and the reach to pitch 11: share of innings reaching k>=10
    P["reach11"] = (P.npit >= 11).astype(float)
    print("  share reaching pitch 11, long - short:", R.fmt(R.matched_diff(P, "reach11", L, Sh, cf), 100, " pts"))
    # late with the in-game baseline restricted to pitchers' earlier innings only
    be = R.baseline_mid(F, earlier_only=True)
    v = R.inning_values(F, F.speed.values - be, "ear_")
    Q = P.merge(v, on=R.KEY, how="left")
    print("  ear_late full", R.fmt(R.matched_diff(Q, "ear_late", L, Sh, cf)))
