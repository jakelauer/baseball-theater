"""by-quality, stage 4a: v1 and v2 WAR per team-game (sum of every player's WAR in that game for
that team; replacement wins are shared per game in v2, so a game's credited wins are well defined).
Season sums reproduce the per-stint team totals in scratch/teams.parquet exactly.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/by-quality/games.py
Writes scratch/team_game_war.parquet.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "war-v2"))
import v2  # noqa: E402


def main() -> None:
	R = v2.Rows()
	out = None
	for name, cfg in (("v2", v2.v2cfg()), ("v1", v2.ladder()[0][1])):
		tab = v2.build(R, cfg, by=("season", "team", "gid"))
		x = tab[["season", "team", "gid", "war", "waa", "rep"]].rename(columns={"war": f"war_{name}", "waa": f"waa_{name}", "rep": f"rep_{name}"})
		out = x if out is None else out.merge(x, on=["season", "team", "gid"], how="outer")
		del tab
	tg = pd.read_parquet(AG / "r2-drift" / "scratch" / "team_game.parquet", columns=["gid", "team", "date", "rs", "ra", "win", "home", "rs_dec", "ra_dec", "extras"])
	out = out.merge(tg, on=["gid", "team"], how="left")
	assert out.win.notna().all()
	out.to_parquet(HERE / "scratch" / "team_game_war.parquet", index=False)
	t = pd.read_parquet(HERE / "scratch" / "teams.parquet").set_index(["season", "team"])
	s = out.groupby(["season", "team"]).agg(w=("war_v2", "sum"), w1=("war_v1", "sum"), g=("win", "size"))
	p2 = (0.5 - v2.REP_WINPCT) * 162 + s.w * 162 / t.g.reindex(s.index)
	p1 = (0.5 - v2.REP_WINPCT) * 162 + s.w1 * 162 / t.g.reindex(s.index)
	print(len(out), "team-games; max |season sum - team table|: v2", float(np.abs(p2 - t.v2.reindex(s.index)).max()), "v1", float(np.abs(p1 - t.v1.reindex(s.index)).max()))


if __name__ == "__main__":
	main()
