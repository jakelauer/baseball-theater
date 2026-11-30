"""Manager-decision ledger: team-season totals, odd/even and year-to-year reliability, 2025 team board and worst decisions. Writes out/decisions_*.csv."""
import numpy as np
import pandas as pd
from common import *
rng = np.random.default_rng(7)
R = pd.read_parquet(SCR / "decisions.parquet")
# correct the leave-in level: the table builder subtracted an unweighted mean of the tto effects; the right centring uses starters' PA mix (weights from 2015)
from priors import load_frame
f = load_frame(2015)
w = f[(f.pa == 1) & f.starter].tto.clip(upper=4).value_counts(normalize=True)
import pickle
t = pickle.load(open(SCR / "tables.pkl", "rb"))
wbar = float((t["e_tto"] * w.reindex(t["e_tto"].index).fillna(0)).sum())
ubar = float(t["e_tto"].mean())
print("tto mix", w.round(3).to_dict(), "weighted centring", round(wbar, 4), "used", round(ubar, 4))
R.loc[R.kind == "leave_in", "gain"] -= (ubar - wbar)  # gain = -(stay - alt), stay used -ubar; correct to -wbar
R["odd"] = R.g_idx % 2
R["win"] = R.gain / RUNS_PER_WIN
TEST = [y for y in range(2015, 2026) if y != 2020]
TRAIN = [y for y in range(1999, 2015)]


def corr_ci(a, b, n=500):
    m = np.isfinite(a) & np.isfinite(b)
    a, b = a[m], b[m]
    if len(a) < 20:
        return np.nan, np.nan, np.nan, len(a)
    r = np.corrcoef(a, b)[0, 1]
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(a), len(a))
        bs.append(np.corrcoef(a[i], b[i])[0, 1])
    return r, np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(a)


out = []
for kind, g in R.groupby("kind"):
    ts = g.groupby(["season", "team"]).gain.agg(["mean", "sum", "count"]).reset_index()
    for label, yrs in (("train 1999-2014", TRAIN), ("test 2015-2025 ex 2020", TEST)):
        h = g[g.season.isin(yrs)]
        h2 = h.groupby(["season", "team", "odd"]).gain.agg(["mean", "count"]).unstack("odd")
        min_n = 8 if kind not in ("leave_in", "steal") else 30
        ok = (h2[("count", 0)] >= min_n) & (h2[("count", 1)] >= min_n)
        r, lo, hi, n = corr_ci(h2.loc[ok, ("mean", 0)].to_numpy(), h2.loc[ok, ("mean", 1)].to_numpy())
        sb = 2 * r / (1 + r) if r == r else np.nan
        # year-to-year, same team
        tt = ts[ts.season.isin(yrs) & (ts["count"] >= (15 if kind not in ("leave_in", "steal") else 60))]
        nxt = tt.copy()
        nxt["season"] = nxt.season - 1
        mm = tt.merge(nxt, on=["season", "team"], suffixes=("", "_n"))
        r2, lo2, hi2, n2 = corr_ci(mm["mean"].to_numpy(), mm["mean_n"].to_numpy())
        out.append({"kind": kind, "period": label, "decisions": len(h), "mean_gain_per_decision_runs": h.gain.mean(), "sd_team_season_total_runs": h.groupby(["season", "team"]).gain.sum().std(),
                    "split_half_r": r, "r_lo": lo, "r_hi": hi, "n_team_seasons_half": n, "spearman_brown": sb, "yty_r": r2, "yty_lo": lo2, "yty_hi": hi2, "n_pairs": n2})
O = pd.DataFrame(out).round(4)
O.to_csv(OUT / "decisions_reliability.csv", index=False)
print(O.to_string())

# per-team 2025 board in runs
b25 = R[R.season == 2025].pivot_table(index="team", columns="kind", values="gain", aggfunc="sum").fillna(0)
b25["total"] = b25.sum(axis=1)
cnt = R[R.season == 2025].pivot_table(index="team", columns="kind", values="gain", aggfunc="count").fillna(0)
b25 = b25.round(1)
b25.sort_values("total").to_csv(OUT / "decisions_team_2025_runs.csv")
print(b25.sort_values("total").head(5).to_string()); print(b25.sort_values("total").tail(5).to_string())
print("leaguewide 2025 by kind (runs):", R[R.season == 2025].groupby("kind").gain.sum().round(1).to_dict())
# worst decisions of 2025 per kind (excluding leave-in which is per PA)
w = R[(R.season == 2025) & (R.kind.isin(["bunt", "steal", "ibb"]))].sort_values("gain").groupby("kind").head(3)
w[["kind", "gid", "team", "inning", "who", "gain"]].round(3).to_csv(OUT / "worst_decisions_2025.csv", index=False)
print(w[["kind", "gid", "team", "inning", "who", "gain"]].round(3).to_string())
# run cost of the three headline sizes: league-wide per season
sz = R[R.season.isin(TEST)].groupby(["kind", "season"]).gain.sum().groupby("kind").mean().round(1)
print("mean league-season total gain (runs), test seasons:", sz.to_dict())
