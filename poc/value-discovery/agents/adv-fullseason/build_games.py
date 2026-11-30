"""Adversarial re-check, stage 1: my own team-game table from the prior study's event files.

Written independently of agents/full-season and agents/target-principles (no code shared).
One row per (season, gid, team): runs scored and allowed, a win flag, and the batting-line
counts that basic BaseRuns and BaseRuns+ need, for the team's offence and (prefixed a_)
for the line it allowed. Regular season only (the event files hold only that).
Writes scratch/team_game.parquet. Run from the worktree root:
  python3 -I poc/value-discovery/agents/adv-fullseason/build_games.py
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
COLS = ["gid", "date", "batteam", "pitteam", "ev0", "single", "double", "triple", "hr", "walk", "hbp", "roe", "gdp", "wp", "pb", "bk",
	"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "runs", "outs_pre", "outs_post"]
CNT = ["pa", "ab", "h", "tb", "hr", "bb", "roe", "sb", "cs", "gdp", "wpx", "outs", "runs"]


def season(y: int) -> pd.DataFrame:
	d = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=COLS)
	ispa = (d.ev0 != "").astype(int)
	nonab = d.ev0.isin(["BB", "IBB", "HBP", "SH", "SF", "XI"]).astype(int)
	x = pd.DataFrame({"gid": d.gid, "date": d.date, "team": d.batteam, "opp": d.pitteam})
	x["pa"] = ispa
	x["ab"] = ispa * (1 - nonab)
	x["h"] = d.single + d.double + d.triple + d.hr
	x["tb"] = d.single + 2 * d.double + 3 * d.triple + 4 * d.hr
	x["hr"] = d.hr
	x["bb"] = d.walk + d.hbp  # walk flag includes intentional walks in these files
	x["roe"] = d.roe
	x["sb"] = d.sb2 + d.sb3 + d.sbh
	x["cs"] = d.cs2 + d.cs3 + d.csh
	x["gdp"] = d.gdp
	x["wpx"] = d.wp + d.pb + d.bk
	x["outs"] = d.outs_post - d.outs_pre
	x["runs"] = d.runs
	g = x.groupby(["gid", "team", "opp"], sort=False).agg({**{c: "sum" for c in CNT}, "date": "first"}).reset_index()
	a = g[["gid", "team"] + CNT].rename(columns={"team": "opp", **{c: "a_" + c for c in CNT}})
	g = g.merge(a, on=["gid", "opp"])
	g["season"] = y
	g["win"] = (g.runs > g.a_runs).astype(float) + 0.5 * (g.runs == g.a_runs)
	return g


def main() -> None:
	parts = [season(y) for y in range(1998, 2026)]
	tg = pd.concat(parts, ignore_index=True)
	(HERE / "scratch").mkdir(exist_ok=True)
	tg.to_parquet(HERE / "scratch" / "team_game.parquet", index=False)
	ts = tg.groupby(["season", "team"]).agg(g=("gid", "size"), w=("win", "sum"), rs=("runs", "sum"), ra=("a_runs", "sum"))
	tt = pd.read_parquet(WAR / "team_targets.parquet").set_index(["season", "team"])
	j = ts.join(tt[["w", "rs", "ra", "g"]], rsuffix="_file", how="outer")
	print("team-seasons:", len(ts), "| ties:", int((tg.win == 0.5).sum()), "| max |w - file|:", float((j.w - j.w_file).abs().max()),
		"| max |rs - file|:", float((j.rs - j.rs_file).abs().max()), "| max |g - file|:", float((j.g - j.g_file).abs().max()), "| unmatched:", int(j.isna().any(axis=1).sum()))


if __name__ == "__main__":
	main()
