"""r3-test-shape, step 0: cache the inputs every test here shares.

Reads (read-only, imported, not copied): war-v2's player-game rows and its `build` (agents/war-v2/v2.py),
target-principles' team targets (agents/target-principles/ladder.py). Writes to scratch/:
  pg.parquet       v2 credit per player-game: season, gid, team, player, off, fld, pit (runs above average),
                   posadj, rep (wins), war, pa, bf, outs, starter flag
  team.parquet     per team-season (stints are rows of the team's own games, so nothing earned elsewhere):
                   g, real, N0, N2x, v2 predicted wins per 162, v2 wins per run for the season
  games.parquet    per team-game: gid, season, team, runs scored, runs allowed, win
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/base.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
SCR.mkdir(exist_ok=True)
sys.path.insert(0, str(AG / "war-v2"))
sys.path.insert(0, str(AG / "target-principles"))
import v2  # noqa: E402
import ladder as tp  # noqa: E402

KEY = ["season", "team"]


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "N0", "N2x"]]
	del tg
	R = v2.Rows()
	cfg = v2.v2cfg()
	tab = v2.build(R, cfg, by=("season", "gid", "team", "player"))
	st = R.pit[["gid", "team", "player", "starter"]]
	tab = tab.merge(st, on=["gid", "team", "player"], how="left")
	tab["starter"] = tab.starter.fillna(0).astype("int8")
	keep = ["season", "gid", "team", "player", "off", "fld", "pit", "posadj", "rep", "waa", "war", "pa", "bf", "outs", "starter"]
	tab[keep].to_parquet(SCR / "pg.parquet", index=False)
	T["v2"] = v2.team_pred(tab, T.g).reindex(T.index)
	T["wpr"] = T.index.get_level_values("season").map(pd.Series(v2.conv(R, cfg, pd.Series(R.c.index)), index=R.c.index)).to_numpy()
	T.reset_index().to_parquet(SCR / "team.parquet", index=False)
	g = pd.read_parquet(v2.SCR / "games.parquet")
	h = pd.DataFrame({"gid": g.gid, "season": g.season, "team": g.hometeam, "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"gid": g.gid, "season": g.season, "team": g.visteam, "rs": g.vruns, "ra": g.hruns})
	tgm = pd.concat([h, v], ignore_index=True)
	tgm["win"] = (tgm.rs > tgm.ra).astype(float) + 0.5 * (tgm.rs == tgm.ra)
	tgm.to_parquet(SCR / "games.parquet", index=False)
	# sanity: player-game credit sums to v2's team-season totals
	chk = tab.groupby(KEY).war.sum()
	print("player-games", len(tab), "team-seasons", len(T), "war sum", round(float(chk.sum()), 2))
	print(T.describe().round(3).to_string())


if __name__ == "__main__":
	main()
