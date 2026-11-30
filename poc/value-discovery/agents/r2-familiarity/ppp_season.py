"""N4, the full "pitchers-batting" style fix with a per-season baseline, and its team-level test.

Run from the worktree root after build.py and ppp.py:
    python3 poc/value-discovery/agents/r2-familiarity/ppp_season.py
Three league baselines per season, each summing to zero over its own PAs:
  - PAs against a PPP: judged against the season's mean run value against PPPs (hitter and
    PPP alike), so the PPP's debit is zero on average and the hitter keeps only what he did
    above other hitters facing PPPs;
  - every other PA: judged against the mean of real pitchers' PAs (which is a little lower,
    so real pitchers lose the small cushion PPPs gave them).
Every PA is still booked once on each side with opposite signs. Team change = what its hitters
lose on PAs against PPPs - what its PPPs no longer owe + the real-pitcher recentring for both
sides. Scored on full seasons per stint, 2015-2025 without 2020 (nothing is fitted here: the
baseline is a same-season mean, like the league mean of pitchers batting). Prints and writes
results/ppp_season_team.csv.
"""
import numpy as np
import pandas as pd
from pathlib import Path

HERE = Path("poc/value-discovery/agents/r2-familiarity")
WD = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
rng = np.random.default_rng(13)
P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=["season", "batteam", "pitteam", "dre", "ppp"])
P["batteam"] = P["batteam"].astype(str)
P["pitteam"] = P["pitteam"].astype(str)
lg = P.groupby("season")["dre"].mean()
m_ppp = P[P["ppp"] == 1].groupby("season")["dre"].mean()
m_real = P[P["ppp"] == 0].groupby("season")["dre"].mean()
# change in each PA's hitter credit relative to judging it against the all-PA league mean
base_new = np.where(P["ppp"] == 1, P["season"].map(m_ppp), P["season"].map(m_real))
P["d_bat"] = -(base_new - P["season"].map(lg).to_numpy())  # hitter's credit change (runs)
# the pitcher's credit is the mirror image on each PA: +(base_new - lg)
bat = P.groupby(["season", "batteam"])["d_bat"].sum()
pit = (-P["d_bat"]).groupby([P["season"], P["pitteam"]]).sum()
bat.index.names = pit.index.names = ["season", "team"]
net = (bat + pit).rename("net")
tt = pd.read_parquet(WD / "team_targets.parquet")
tg = tt.groupby("season")[["rs", "g"]].sum()
rpg = 2 * tg["rs"] / tg["g"]
rpw = 2 * rpg / rpg ** 0.287
ps = pd.read_parquet(WD / "player_season.parquet", columns=["season", "team", "war_seq"])
X = tt.set_index(["season", "team"]).join(ps.groupby(["season", "team"])["war_seq"].sum().rename("war")).join(net)
X = X[(X.index.get_level_values(0) >= 2015) & (X.index.get_level_values(0) != 2020)].copy()
X["dw"] = X["net"].fillna(0) / rpw.reindex(X.index.get_level_values(0)).to_numpy()
X["wins_sys"] = X["g"] / 2 - X.groupby(level=0)["war"].transform("mean") + X["war"]
X["wins_fix"] = X["wins_sys"] + X["dw"]
print("team change in wins: SD", round(float(X["dw"].std()), 3), "max abs", round(float(X["dw"].abs().max()), 3))
print("by season, hitters' total runs removed on PAs vs PPP:", (P[P["ppp"] == 1].groupby("season")["d_bat"].sum()).loc[2015:].round(1).to_dict())
rows = []
for tgt in ["w_bsr", "w_pyth", "w_third", "w"]:
	y, a, f = X[tgt].to_numpy(), X["wins_sys"].to_numpy(), X["wins_fix"].to_numpy()
	d = []
	for _ in range(2000):
		i = rng.integers(0, len(y), len(y))
		d.append(np.sqrt(np.mean((f[i] - y[i]) ** 2)) - np.sqrt(np.mean((a[i] - y[i]) ** 2)))
	rows.append(dict(target=tgt, rmse_before=np.sqrt(np.mean((a - y) ** 2)), rmse_after=np.sqrt(np.mean((f - y) ** 2)), diff_lo=np.percentile(d, 2.5), diff_hi=np.percentile(d, 97.5)))
T = pd.DataFrame(rows)
print(T.round(4).to_string(index=False))
T.round(5).to_csv(HERE / "results/ppp_season_team.csv", index=False)
