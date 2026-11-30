"""Re-derive the prior study's Baseball-Reference conservation gap and test innocent explanations.

Reads $WARDATA/bbref/war_daily_{bat,pitch}.txt (read-only). Prints only aggregate statistics
over team-seasons (no per-player or per-team WAR values).
Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/bbref_gap.py
"""
import json
import pathlib
import numpy as np
import pandas as pd

D = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/bbref")
OUT = pathlib.Path(__file__).resolve().parent / "results"
bat = pd.read_csv(D / "war_daily_bat.txt", na_values="NULL", encoding="latin-1", low_memory=False)
pit = pd.read_csv(D / "war_daily_pitch.txt", na_values="NULL", encoding="latin-1", low_memory=False)
yrs = [y for y in range(2003, 2026) if y != 2020]
bat = bat[bat.year_ID.isin(yrs) & bat.lg_ID.isin(["AL", "NL"])]
pit = pit[pit.year_ID.isin(yrs) & pit.lg_ID.isin(["AL", "NL"])]
k = ["year_ID", "team_ID"]
res = {}
# column identities inside the batting file
s = bat[["runs_field", "runs_infield", "runs_outfield", "runs_catcher", "runs_good_plays", "runs_defense", "runs_position"]].fillna(0)
res["row identity: runs_field - (infield+outfield+catcher+good_plays), max abs"] = float((s.runs_field - s.runs_infield - s.runs_outfield - s.runs_catcher - s.runs_good_plays).abs().max())
res["row identity: runs_defense - (runs_field + runs_position), max abs"] = float((s.runs_defense - s.runs_field - s.runs_position).abs().max())
isp = bat.pitcher == "Y"
tb = bat.groupby(k).agg(field=("runs_field", "sum"), defense=("runs_defense", "sum"), catcher=("runs_catcher", "sum"), good=("runs_good_plays", "sum"))
tb["field_nonpitchers"] = bat[~isp].groupby(k).runs_field.sum()
tb["field_pitchers"] = bat[isp].groupby(k).runs_field.sum()
tb["catcher_nonp"] = bat[~isp].groupby(k).runs_catcher.sum()
tp = pit.groupby(k).agg(removed=("xRA_def_pitcher", "sum"), bip=("BIP", "sum"), ipouts=("IPouts", "sum"), nrows=("player_ID", "size"))
both = tb.join(tp, how="inner").fillna(0.0)
res["team_seasons"] = int(len(both))
def st(x):
	return {"mean": round(float(x.mean()), 2), "sd": round(float(x.std()), 2), "mean_abs": round(float(x.abs().mean()), 2)}
res["sd of removed (xRA_def_pitcher summed)"] = round(float(both.removed.std()), 2)
res["sd of given (runs_field summed)"] = round(float(both.field.std()), 2)
for name, g in (("runs_field all rows", both.field), ("runs_field non-pitchers", both.field_nonpitchers), ("runs_field non-pitchers minus catcher", both.field_nonpitchers - both.catcher_nonp),
		("runs_field minus good_plays", both.field - both.good), ("runs_defense", both.defense)):
	res[f"given={name}: corr(given, removed)"] = round(float(np.corrcoef(g, both.removed)[0, 1]), 3)
	res[f"given={name}: given - removed"] = st(g - both.removed)
	res[f"given={name}: given + removed"] = st(g + both.removed)
	sl, ic = np.polyfit(g, both.removed, 1)
	res[f"given={name}: removed = a + b*given, b"] = round(float(sl), 3)
	res[f"given={name}: residual sd after best linear fit"] = round(float((both.removed - (ic + sl * g)).std()), 2)
# by era
both["era"] = np.where(both.index.get_level_values("year_ID") >= 2013, "2013+", "2003-2012")
for era, x in both.groupby("era"):
	res[f"{era}: given(all runs_field) - removed"] = st(x.field - x.removed)
	res[f"{era}: corr"] = round(float(np.corrcoef(x.field, x.removed)[0, 1]), 3)
# multi-team stints: are team totals touched by traded players more off?
(OUT / "bbref_gap.json").write_text(json.dumps(res, indent="\t") + "\n")
print(json.dumps(res, indent=1))
