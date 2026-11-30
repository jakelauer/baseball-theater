"""Build the win-curve lab's tables from the prior study's processed plays (read-only).

Run from the worktree root:  python3 -I poc/value-discovery/agents/win-curve/build.py

Outputs (git-ignored scratch/):
  team_game.parquet    one row per team per game: runs for/against, win, half innings
                       batted and pitched, plate appearances, runs scored/allowed in
                       "decided" states (win expectancy of the batting side >= .95 or
                       <= .05 before the play), game parity (odd/even team game number).
  wpr.parquet          per season: win-expectancy wins per run (see wins_per_run).
  batter_season.parquet  one row per batter per team stint per season: PA, PA in decided
                       states, and his linear-weight runs split into decided / live states.
                       Used for the player-level (mover vs stayer) test of "wasted runs".

Linear weight of a play = the season's mean run-expectancy change (dre) for that event
code `ev`, plate appearances only. This is the same idea as the prior study's `lw`
(poc/war/credit.py) and is only used here for the player-level wasted-runs share.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "scratch"
OUT.mkdir(exist_ok=True)
DECIDED = 0.95  # pre-declared threshold, the only one used for the state-based version
COLS = ["season", "gid", "date", "inning", "top_bot", "batteam", "pitteam", "batter", "pa", "runs", "we_pre_bat", "dre", "ev"]


def season_tables(y: int) -> tuple[pd.DataFrame, pd.DataFrame]:
	e = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=COLS)
	e["dec"] = (e.we_pre_bat >= DECIDED) | (e.we_pre_bat <= 1 - DECIDED)
	e["rdec"] = e.runs.where(e.dec, 0)
	hi = e.drop_duplicates(["gid", "inning", "top_bot"])
	off = e.groupby(["gid", "batteam"]).agg(rs=("runs", "sum"), pa=("pa", "sum"), rs_dec=("rdec", "sum"), date=("date", "first"))
	off["hi_bat"] = hi.groupby(["gid", "batteam"]).size()
	off["home"] = e.groupby(["gid", "batteam"]).top_bot.first() == 1
	dfn = e.groupby(["gid", "pitteam"]).agg(ra=("runs", "sum"), bf=("pa", "sum"), ra_dec=("rdec", "sum"))
	dfn["hi_pit"] = hi.groupby(["gid", "pitteam"]).size()
	off.index.names = dfn.index.names = ["gid", "team"]
	t = off.join(dfn, how="inner").reset_index()
	t["season"] = y
	t["win"] = (t.rs > t.ra).astype(int)
	t["tie"] = (t.rs == t.ra).astype(int)
	t["sched9"] = e.groupby("gid").inning.max().reindex(t.gid).to_numpy()
	t = t.sort_values(["team", "date", "gid"])
	t["gno"] = t.groupby("team").cumcount()
	t["odd"] = (t.gno % 2).astype(int)
	# batter-season: linear weights and decided-state share
	pa = e[e.pa == 1].copy()
	pa["lw"] = pa.groupby("ev").dre.transform("mean")
	pa["lw"] = pa.lw - pa.lw.mean()  # runs above the average plate appearance
	pa["lw_dec"] = pa.lw.where(pa.dec, 0.0)
	pa["odd"] = pa.set_index(["gid", "batteam"]).index.map(t.set_index(["gid", "team"]).odd).to_numpy()
	b = pa.groupby(["batter", "batteam"]).agg(pa=("pa", "sum"), pa_dec=("dec", "sum"), lw=("lw", "sum"), lw_dec=("lw_dec", "sum"))
	bo = pa.groupby(["batter", "batteam", "odd"]).agg(pa=("pa", "sum"), pa_dec=("dec", "sum")).unstack("odd").fillna(0)
	bo.columns = [f"{a}_{'odd' if o else 'even'}" for a, o in bo.columns]
	b = b.join(bo).reset_index().rename(columns={"batteam": "team"})
	b["season"] = y
	return t, b


def wins_per_run(y: int) -> float:
	"""Season's win-expectancy wins per run: through-origin slope, over team-games, of the
	team's win probability added (sum of dwe batting minus pitching) on its RE24 run value.
	`dwe` comes from the prior study's Markov model built on that season's runs-to-end-of-
	inning distribution (poc/war/events.py). The model itself uses no results, but a game's
	summed dwe equals its actual result minus the starting win expectancy, so this slope DOES
	use that season's game outcomes, pooled league-wide into one number (no team record)."""
	e = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=["gid", "batteam", "pitteam", "dre", "dwe"])
	o = e.groupby(["gid", "batteam"])[["dre", "dwe"]].sum()
	d = e.groupby(["gid", "pitteam"])[["dre", "dwe"]].sum()
	o.index.names = d.index.names = ["gid", "team"]
	t = o.sub(d, fill_value=0)
	return float((t.dre * t.dwe).sum() / (t.dre ** 2).sum())


def main() -> None:
	pd.DataFrame({"season": range(1998, 2026), "wpr_game": [wins_per_run(y) for y in range(1998, 2026)]}).set_index("season").to_parquet(OUT / "wpr.parquet")
	tg, bs = [], []
	for y in range(1998, 2026):
		t, b = season_tables(y)
		tg.append(t)
		bs.append(b)
		print(y, len(t), flush=True)
	pd.concat(tg, ignore_index=True).to_parquet(OUT / "team_game.parquet", index=False)
	pd.concat(bs, ignore_index=True).to_parquet(OUT / "batter_season.parquet", index=False)


if __name__ == "__main__":
	main()
