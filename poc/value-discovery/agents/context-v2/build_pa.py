"""Step 1: one compact plate-appearance table for 1998-2025, from the prior study's events.

Run from the worktree root:  python3 -I poc/value-discovery/agents/context-v2/build_pa.py

Reads the read-only events parquet (Retrosheet plays with run expectancy) and gameinfo,
keeps only plate appearances, and writes scratch/pa.parquet with:
  season, gid, date, site, home (home team), batteam, pitteam, batter, pitcher,
  bh / ph (the side the batter actually hit from / pitcher's hand; switch hitters are
  given the side opposite the pitcher), isp (pitcher batting), ev (event class code),
  dre (run value of the play), starter (the pitcher was his team's first pitcher of the game),
  lw (the season's average run value of that event class, the "linear weight").
Event classes: 0 out in play or other out, 1 single, 2 double, 3 triple, 4 home run,
5 unintentional walk, 6 hit by pitch, 7 strikeout, 8 reached on error, 9 intentional walk.
"""
from __future__ import annotations

import pathlib
import zipfile

import numpy as np
import pandas as pd

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
COLS = ["season", "gid", "date", "site", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand", "bat_f", "pa",
	"single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "dre", "inning", "top_bot", "outs_pre", "s_pre", "lp"]
EV_NAMES = ["out", "1B", "2B", "3B", "HR", "BB", "HBP", "K", "ROE", "IBB"]


def one_season(year: int) -> pd.DataFrame:
	e = pd.read_parquet(WARDATA / "events" / f"{year}.parquet", columns=COLS)
	# the first pitcher each team used in each game is its starter (row order is play order)
	first = e.drop_duplicates(["gid", "pitteam"])[["gid", "pitteam", "pitcher"]].rename(columns={"pitcher": "sp"})
	e = e[e.pa == 1].merge(first, on=["gid", "pitteam"], how="left")
	ev = np.zeros(len(e), dtype=np.int8)
	for code, col in ((1, "single"), (2, "double"), (3, "triple"), (4, "hr"), (5, "walk"), (6, "hbp"), (7, "k"), (8, "roe")):
		ev[e[col].to_numpy() == 1] = code
	ev[e.iw.to_numpy() == 1] = 9
	bh = np.where(e.bathand == "B", np.where(e.pithand == "R", "L", "R"), e.bathand)
	out = pd.DataFrame({
		"season": e.season.astype(np.int16), "gid": e.gid, "date": e.date.astype(np.int32), "site": e.site,
		"home": e.gid.str[:3], "batteam": e.batteam, "pitteam": e.pitteam, "batter": e.batter, "pitcher": e.pitcher,
		"bh": bh, "ph": e.pithand.to_numpy(), "switch": (e.bathand == "B").to_numpy(), "isp": (e.bat_f == 1).to_numpy(),
		"ev": ev, "dre": e.dre.astype(np.float32), "starter": (e.pitcher == e.sp).to_numpy(),
		"inning": e.inning.fillna(0).astype(np.int8), "top_bot": e.top_bot.fillna(0).astype(np.int8), "lp": e.lp.fillna(0).astype(np.int8),
	})
	lw = out.groupby("ev").dre.mean()
	out["lw"] = out.ev.map(lw).astype(np.float32)
	return out


def main() -> None:
	SCRATCH.mkdir(exist_ok=True)
	with zipfile.ZipFile(WARDATA / "retrosheet" / "gameinfo.zip") as z:
		g = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "gametype", "season", "daynight", "date", "number", "site", "visteam", "hometeam", "vruns", "hruns", "starttime"], low_memory=False, encoding="latin-1")
	g = g[(g.season >= 1998) & (g.gametype == "regular") & g.vruns.notna()]
	g.to_parquet(SCRATCH / "games.parquet", index=False)
	keep = set(g.gid)
	frames = []
	for y in range(1998, 2026):
		d = one_season(y)
		d = d[d.gid.isin(keep)]
		frames.append(d)
		print(y, len(d), flush=True)
	pa = pd.concat(frames, ignore_index=True)
	for c in ("gid", "site", "home", "batteam", "pitteam", "batter", "pitcher", "bh", "ph"):
		pa[c] = pa[c].astype("category")
	pa.to_parquet(SCRATCH / "pa.parquet", index=False)
	lw = pa.groupby(["season", "ev"]).dre.mean().unstack().rename(columns=dict(enumerate(EV_NAMES)))
	lw.round(3).to_csv(HERE / "linear_weights.csv")
	print(lw.round(3).tail(3).to_string())


if __name__ == "__main__":
	main()
