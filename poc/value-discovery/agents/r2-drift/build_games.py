"""Build one row per team-game, 1998-2025, from the prior study's events tables (read-only).

Run from the worktree root:  python3 -I poc/value-discovery/agents/r2-drift/build_games.py
Writes scratch/team_game.parquet: season, gid, date, team, opp, home, rs, ra (final),
rs9, ra9 (runs through the scheduled innings), extras flag, own and opposing starter,
runs through six innings, runs scoring on home runs, site, runs scored/allowed while the game was "decided" (batting side's win expectancy
>= .95 or <= .05 before the play), and runs scored off position players pitching.
"""
import pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
COLS = ["gid", "date", "inning", "top_bot", "batteam", "pitteam", "pitcher", "batter", "bat_f", "runs", "pa", "we_pre_bat", "site", "hr"]
out = []
for y in range(1998, 2026):
	e = pd.read_parquet(W / "events" / f"{y}.parquet", columns=COLS)
	# scheduled innings: 7 for 2020-21 doubleheaders (gid suffix 1/2), else 9
	suf = e.gid.str[-1]
	e["sched"] = np.where((y in (2020, 2021)) & suf.isin(["1", "2"]), 7, 9)
	e["r9"] = e.runs * (e.inning <= e.sched)
	e["r6"] = e.runs * (e.inning <= 6)
	e["rhr"] = e.runs * (e.hr == 1)
	e["rdec"] = e.runs * ((e.we_pre_bat >= 0.95) | (e.we_pre_bat <= 0.05))
	# position players pitching: pitcher-season under 60 batters faced and >= 30 PA batting at a non-pitcher position
	bf = e[e.pa == 1].groupby("pitcher").size()
	hp = e[(e.pa == 1) & (e.bat_f != 1)].groupby("batter").size()
	ppp = set(bf[bf < 60].index) & set(hp[hp >= 30].index)
	e["rppp"] = e.runs * e.pitcher.isin(ppp)
	e["pappp"] = (e.pa == 1) & e.pitcher.isin(ppp)
	g = e.groupby(["gid", "batteam"], sort=False).agg(
		date=("date", "first"), opp=("pitteam", "first"), top=("top_bot", "first"), rs=("runs", "sum"), rs9=("r9", "sum"), rs6=("r6", "sum"), rs_hr=("rhr", "sum"), site=("site", "first"),
		rs_dec=("rdec", "sum"), rs_ppp=("rppp", "sum"), pa_ppp=("pappp", "sum"), maxinn=("inning", "max"), sched=("sched", "first"), opp_sp=("pitcher", "first"),
	).reset_index().rename(columns={"batteam": "team"})
	g["home"] = g.top == 1
	g["season"] = y
	m = g[["gid", "team", "rs", "rs6", "rs9", "rs_dec", "rs_ppp", "opp_sp", "maxinn"]].rename(
		columns={"team": "opp", "rs": "ra", "rs9": "ra9", "rs6": "ra6", "rs_dec": "ra_dec", "rs_ppp": "ra_ppp", "opp_sp": "sp", "maxinn": "maxinn_o"})
	g = g.merge(m, on=["gid", "opp"])
	g["extras"] = np.maximum(g.maxinn, g.maxinn_o) > g.sched
	out.append(g.drop(columns=["top", "maxinn", "maxinn_o"]))
	print(y, len(g), int(g.extras.sum()) // 2, flush=True)
d = pd.concat(out, ignore_index=True)
d["win"] = (d.rs > d.ra).astype(float) + 0.5 * (d.rs == d.ra)
d.to_parquet(HERE / "scratch" / "team_game.parquet")
print(d.groupby("season")[["rs", "rs_dec", "rs_ppp", "extras"]].mean())
