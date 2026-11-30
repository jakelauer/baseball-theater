"""Adversarial re-check, stage 4: re-derive two conservation identities from the stored player credits.
(1) defence: fielders' + pitchers' + catchers' sequencing-neutral credit = the team's defensive event value;
(2) every team's summed WAR over a season (per stint) adds to about 1,000 for each system (published scale).
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-fullseason/identity.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
ps = pd.read_parquet(WAR / "player_season.parquet", columns=["season", "team", "fld_seq", "pit_seq", "lw_def_raa", "cat_raa", "fld_full", "pit_fip", "war_seq", "war_ctx"])
t = ps.groupby(["season", "team"]).sum()
d1 = t.fld_seq + t.pit_seq - t.lw_def_raa - t.cat_raa
d2 = t.fld_full + t.pit_fip - t.lw_def_raa - t.cat_raa
yr = t.groupby(level=0)[["war_seq", "war_ctx"]].sum()
out = {"ours seq-neutral defence identity, runs per team-season: max abs": float(d1.abs().max()),
	"FanGraphs-design replica (FIP + full fielding) minus team defence value, runs: sd": round(float(d2[t.index.get_level_values(0) != 2020].std()), 1),
	"season WAR sums, ours seq / RE24 (min, max over 30-team seasons, 2020 excluded)": [round(float(yr.war_seq.drop(2020).min()), 1), round(float(yr.war_seq.drop(2020).max()), 1), round(float(yr.war_ctx.drop(2020).min()), 1), round(float(yr.war_ctx.drop(2020).max()), 1)]}
(HERE / "results" / "identity.json").write_text(json.dumps(out, indent="\t") + "\n")
print(out)
