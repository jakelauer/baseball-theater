"""Per-game and per-team-game tables from the prior study's play-by-play events (run from anywhere).

Writes scratch/game_drama.parquet (one row per game: win-probability swings, lead changes, shape facts)
and scratch/wasted_we.parquet (per team-game: runs scored/allowed while the batting team's win probability was
outside [0.05, 0.95], the 'garbage zone' variant of wasted runs).
Row order inside a file is the order events happened (checked: home win-probability chains through dwe).
"""
import pathlib
import numpy as np, pandas as pd

WD = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "scratch"
cols = ["gid", "inning", "top_bot", "batteam", "pitteam", "runs", "score_v", "score_h", "we_pre_bat", "dwe", "outs_pre"]
G, W = [], []
for y in range(1998, 2026):
	e = pd.read_parquet(WD / "events" / f"{y}.parquet", columns=cols)
	bot = e.top_bot.to_numpy() == 1
	e["wh"] = np.where(bot, e.we_pre_bat, 1 - e.we_pre_bat)          # home win probability before the event
	e["dwh"] = np.where(bot, e.dwe, -e.dwe)                              # its change over the event
	e["garb"] = (e.we_pre_bat >= 0.95) | (e.we_pre_bat <= 0.05)
	e["sgn"] = np.sign(e.score_h - e.score_v)
	w = pd.concat([
		pd.DataFrame({"gid": e.gid, "team": e.batteam, "wr_for": e.runs * e.garb, "wr_against": 0}),
		pd.DataFrame({"gid": e.gid, "team": e.pitteam, "wr_for": 0, "wr_against": e.runs * e.garb})]).groupby(["gid", "team"], as_index=False).sum()
	W.append(w)
	grp = e.groupby("gid", sort=False)
	g = grp.agg(tv=("dwh", lambda s: s.abs().sum()), wh_min=("wh", "min"), wh_max=("wh", "max"), n_ev=("wh", "size"), last_inn=("inning", "max"))
	# lead changes: the sign of (home - away) over events (pre-event scores), ties skipped, plus the final score
	ne = e[e.sgn != 0][["gid", "sgn"]]
	chg = ne.groupby("gid", sort=False).sgn.apply(lambda s: int((s.to_numpy()[1:] != s.to_numpy()[:-1]).sum()))
	g["lead_changes_pre"] = chg.reindex(g.index).fillna(0)
	last = grp.tail(1).set_index("gid")
	g["fin_v"] = last.score_v + np.where(last.top_bot == 0, last.runs, 0)
	g["fin_h"] = last.score_h + np.where(last.top_bot == 1, last.runs, 0)
	g["last_half_bot"] = last.top_bot == 1
	g["last_pre_diff"] = last.score_h - last.score_v   # home minus away just before the final event
	g["last_runs"] = last.runs
	g["last_wh"] = last.wh
	g["home"] = last.pitteam.where(last.top_bot == 0, last.batteam)
	g["season"] = y
	G.append(g.reset_index())
	print(y, end=" ", flush=True)
pd.concat(G).to_parquet(OUT / "game_drama.parquet")
pd.concat(W).to_parquet(OUT / "wasted_we.parquet")
