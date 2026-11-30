"""Coding-error checks on the prior study's derived tables ($WARDATA/events, $WARDATA/credit).

1. state coding: rows with outs_pre >= 3 (their s_pre collides with a real state)
2. batted-ball type unknown ('U') and hits with no first fielder, by season (fielding input quality)
3. walk-off plays: run value left on the table by re_post of a game-ending, non-third-out play
4. a conservation identity re-derived independently from credit/ tables:
   per team-season, offence credit (batter bat_exp + runner br) = sum of play dre for that batting team;
   defence credit (pitcher nonbip + bipexp + np + pot, plus catcher cat_np) = -(sum of dre against)
5. K/BB-with-steal rows: PA rows that also carry a steal or caught stealing (credit then shared by all runners)
Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/coding_checks.py
"""
import json
import pathlib
import numpy as np
import pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "results"
cols = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "pa", "bip", "bbt", "firstf", "single", "double", "triple", "outs_pre", "s_pre", "s_post", "dre", "runs", "re_pre", "nreg",
	"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "score_v", "score_h", "extra", "br2_pre"]
res = {"by_season": {}}
off_tot, def_tot = [], []
for y in range(1998, 2026):
	d = pd.read_parquet(W / "events" / f"{y}.parquet", columns=cols)
	bip = d[(d.pa == 1) & (d.bip == 1)]
	hit = bip[(bip.single + bip.double + bip.triple) > 0]
	last = d.groupby("gid").tail(1)
	walkoff = last[(last.top_bot == 1) & (last.s_post != 24)]
	pa_steal = d[(d.pa == 1) & ((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh) > 0)]
	res["by_season"][y] = {
		"rows outs_pre>=3": int((d.outs_pre >= 3).sum()),
		"share of balls in play with unknown type": round(float((bip.bbt == "U").mean()), 3),
		"share of BIP hits with no first fielder": round(float((hit.firstf.fillna(0) == 0).mean()), 3),
		"walk-off plays not ending on 3rd out": int(len(walkoff)),
		"RE left in the state after walk-off plays (runs, league)": round(float((walkoff.dre - walkoff.runs + walkoff.re_pre).sum()), 1),
		"PA rows that also carry a steal/caught stealing": int(len(pa_steal)),
	}
	off_tot.append(d.groupby(["season", "batteam"]).dre.sum().rename("dre_off"))
	def_tot.append(d.groupby(["season", "pitteam"]).dre.sum().rename("dre_def"))
off = pd.concat(off_tot); off.index.names = ["season", "team"]
dfn = pd.concat(def_tot); dfn.index.names = ["season", "team"]
bat = pd.read_parquet(W / "credit" / "bat.parquet", columns=["season", "team", "bat_exp", "br"])
pit = pd.read_parquet(W / "credit" / "pit.parquet", columns=["season", "team", "pit_nonbip", "pit_bipexp", "pit_np", "pot"])
fld = pd.read_parquet(W / "credit" / "fld.parquet", columns=["season", "team", "pos", "cat_np"])
o = bat.groupby(["season", "team"])[["bat_exp", "br"]].sum().sum(axis=1)
p = pit.groupby(["season", "team"])[["pit_nonbip", "pit_bipexp", "pit_np", "pot"]].sum().sum(axis=1) + fld[fld.pos == 2].groupby(["season", "team"]).cat_np.sum()
res["identity: offence credit minus team dre, max abs over team-seasons (runs)"] = float((o - off.reindex(o.index)).abs().max())
res["identity: defence credit plus dre against, max abs over team-seasons (runs)"] = float((p + dfn.reindex(p.index)).abs().max())
res["team-seasons checked"] = int(len(o))
(OUT / "coding_checks.json").write_text(json.dumps(res, indent="\t") + "\n")
s = pd.DataFrame(res["by_season"]).T
print(s.to_string())
print({k: v for k, v in res.items() if k != "by_season"})
