"""Bullpen leverage alignment: reliability, link to the same-season actual-minus-BaseRuns gap, 2025 board. Writes out/bullpen_*.csv"""
import numpy as np
import pandas as pd
from common import *
rng = np.random.default_rng(5)
A = pd.read_parquet(SCR / "bullpen_apps.parquet")
R = pd.read_csv(SCR / "bullpen_team_seasons.csv")
TEST = [y for y in range(2015, 2026) if y != 2020]
TRAIN = list(range(1999, 2015))


def bc(a, b, n=500):
    m = np.isfinite(a) & np.isfinite(b)
    a, b = a[m], b[m]
    r = np.corrcoef(a, b)[0, 1]
    bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (rng.integers(0, len(a), len(a)) for _ in range(n))]
    return r, np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(a)


# alignment covariance per BF, by half: sum (li-1)(qbar-q) bf / sum bf, qbar the team-season mean (so halves share a reference)
A["qbar"] = A.groupby(["season", "pitteam"]).apply(lambda g: np.average(g.q, weights=g.bf), include_groups=False).reindex(pd.MultiIndex.from_arrays([A.season, A.pitteam])).to_numpy()
A["term"] = (A.li - 1) * A.bf * (A.qbar - A.q)
A["par"] = A.g_idx % 2
H = A.groupby(["season", "pitteam", "par"]).agg(t=("term", "sum"), bf=("bf", "sum")).unstack("par")
H["a0"], H["a1"] = H[("t", 0)] / H[("bf", 0)], H[("t", 1)] / H[("bf", 1)]
H = H.reset_index()
H.columns = [c if isinstance(c, str) else c[0] + (str(c[1]) if c[1] != "" else "") for c in H.columns]
rows = []
for lab, yrs in (("train 1999-2014", TRAIN), ("test 2015-2025 ex 2020", TEST)):
    h = H[H.season.isin(yrs)]
    r, lo, hi, n = bc(h.a0.to_numpy(), h.a1.to_numpy())
    f = R[R.season.isin(yrs)].copy()
    f["a"] = f.net_runs / f.bf
    nx = f[["season", "team", "a"]].copy()
    nx["season"] -= 1
    mm = f[["season", "team", "a"]].merge(nx, on=["season", "team"], suffixes=("", "_n"))
    r2, lo2, hi2, n2 = bc(mm.a.to_numpy(), mm.a_n.to_numpy())
    rows.append({"period": lab, "split_half_r": r, "lo": lo, "hi": hi, "n": n, "spearman_brown": 2 * r / (1 + r), "yty_r": r2, "yty_lo": lo2, "yty_hi": hi2, "n_pairs": n2})
RR = pd.DataFrame(rows).round(4)
RR.to_csv(OUT / "bullpen_reliability.csv", index=False)
print(RR.to_string())

# relation to the same-season actual-minus-neutral gap (full seasons; same games)
tt = pd.read_parquet(WARDATA / "team_targets.parquet")
tt["gap_bsr"] = tt.w - tt.w_bsr
tt["gap_pyth"] = tt.w - tt.w_pyth
X = R.merge(tt[["season", "team", "gap_bsr", "gap_pyth", "w", "g"]], on=["season", "team"], how="inner")
X = X[X.season != 2020]
rows = []
for lab, yrs in (("train 1999-2014", TRAIN), ("test 2015-2025 ex 2020", TEST), ("all", TRAIN + TEST)):
    h = X[X.season.isin(yrs)]
    for tgt in ("gap_bsr", "gap_pyth"):
        r, lo, hi, n = bc(h.net_wins.to_numpy(), h[tgt].to_numpy())
        slope = np.polyfit(h.net_wins, h[tgt], 1)[0]
        rows.append({"period": lab, "target": tgt, "r": r, "lo": lo, "hi": hi, "n": n, "wins_per_alignment_win": slope, "sd_alignment_wins": h.net_wins.std(), "sd_gap_wins": h[tgt].std()})
RG = pd.DataFrame(rows).round(4)
RG.to_csv(OUT / "bullpen_vs_gap.csv", index=False)
print(RG.to_string())
print("net_wins quantiles", R.net_wins.quantile([.05, .25, .5, .75, .95]).round(3).to_dict(), "share of team-seasons with shuffle pct >0.95:", round(float((R.pct > .95).mean()), 3), "<0.5:", round(float((R.pct < .5).mean()), 3))
b = R[R.season == 2025][["team", "net_wins", "pct", "n_app"]].sort_values("net_wins")
pd.concat([b.head(10), b.tail(10)]).round(3).to_csv(OUT / "bullpen_board_2025.csv", index=False)
print(b.head(5).round(3).to_string()); print(b.tail(5).round(3).to_string())
by = R.groupby("season").net_wins.mean().round(3)
print("mean net wins by season:", by.to_dict())

# control for bullpen quality and size: does alignment still relate to the gap?
qb = A.groupby(["season", "pitteam"]).agg(qbar=("qbar", "first"), bfp=("bf", "sum")).reset_index().rename(columns={"pitteam": "team"})
Xc = X.merge(qb, on=["season", "team"])
rows = []
for tgt in ("gap_bsr", "gap_pyth"):
    M = np.column_stack([np.ones(len(Xc)), Xc.net_wins, Xc.qbar, Xc.bfp / 1000])
    y = Xc[tgt].to_numpy()
    beta = np.linalg.lstsq(M, y, rcond=None)[0]
    bs = []
    for _ in range(500):
        i = rng.integers(0, len(Xc), len(Xc))
        bs.append(np.linalg.lstsq(M[i], y[i], rcond=None)[0][1])
    rows.append({"target": tgt, "alignment_slope_with_controls": beta[1], "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5), "n": len(Xc)})
RC = pd.DataFrame(rows).round(3)
RC.to_csv(OUT / "bullpen_vs_gap_controlled.csv", index=False)
print(RC.to_string())
