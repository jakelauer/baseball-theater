"""Team-level accounting check for the non-player lines (ideas 1 and 4).
Run after ondeck.py and coach.py:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/team_check.py
Per-stint full-season team totals of the lab's WAR v2 (outliers/scratch/teams.parquet: `pred`) against neutral expected wins N2x, N0 and actual wins.
Question: does a team's miss line up with its third-base send line or its intentional-walk line? (A redistribution inside a team cannot change these totals;
a non-player line can, because it leaves the players' sum.)"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/r3-test-choices")
from lib import *
t = pd.read_parquet("poc/value-discovery/agents/outliers/scratch/teams.parquet")[["season", "team", "g", "real", "N0", "N2x", "pred"]]
c = pd.read_parquet(f"{SCR}/coach_team.parquet")[["season", "team", "eff_send", "val_total", "val_rate"]]
i = pd.read_parquet(f"{SCR}/ibb_team.parquet")[["season", "team", "decision", "table_cost", "ordered"]]
t = t.merge(c, on=["season", "team"]).merge(i, on=["season", "team"])
out = {}
for nm, m in [("fit 1998-2014", t.season <= 2014), ("test 2015-2025 ex 2020", (t.season >= 2015) & (t.season != 2020))]:
	g = t[m]; out[nm] = {"team-seasons": int(len(g))}
	for tg in ("N2x", "N0", "real"):
		miss = (g[tg] - g.pred).to_numpy()   # wins the players' total does not explain
		for col, lab in [("eff_send", "send effect (runner removed)"), ("val_total", "runs on send chances vs league"), ("decision", "value of intentional walks ordered"), ("ordered", "intentional walks ordered")]:
			x = g[col].to_numpy()
			out[nm][f"r of miss vs {tg} with {lab}"] = boot_stat(lambda k: corr(miss[k], x[k]), len(g), 1000)
print(pd.DataFrame(out).to_string())
dump("team_check", out)
