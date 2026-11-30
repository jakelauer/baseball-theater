"""Outliers step 1: per-stint v2 team totals, the targets, the two gaps, and the four lists.

Gap A = actual wins - (replacement wins + team WAR)   (all per 162 games)
Gap E = neutral expected wins N2x - (replacement wins + team WAR)
Team WAR = the sum of v2 WAR earned in that team's games (stint rows only; nothing a traded
player earned elsewhere). Built with war-v2's library and target-principles' target code,
both imported, never edited.

Also writes the layer decomposition of Gap A that the targets already carry:
  Gap A = (real - P0)   one-run / Pythagorean luck  [L1]
        + (P0 - P2x)    sequencing: runs vs BaseRuns+ on both sides [L2o + L2d]
        + (P2x - N2x)   park and schedule (actual wins are not neutral; WAR is)  [Lctx]
        + Gap E         the accounting gap between WAR and neutral expected wins

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s1_teams.py
Writes scratch/teams.parquet, scratch/stints.parquet, scratch/team_game_war.parquet, results/lists.csv
"""
from __future__ import annotations

import pathlib
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "war-v2"))
sys.path.insert(0, str(AG / "target-principles"))
import v2  # noqa: E402
import ladder as tp  # noqa: E402

KEY = ["season", "team"]
SCR = HERE / "scratch"
RES = HERE / "results"


def main() -> None:
	SCR.mkdir(exist_ok=True)
	RES.mkdir(exist_ok=True)
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)
	del tg
	R = v2.Rows()
	cfg = v2.ladder()[-1][1]
	st = v2.build(R, cfg)
	st.to_parquet(SCR / "stints.parquet")
	gw = v2.build(R, cfg, by=("season", "team", "gid"))
	gw[["season", "team", "gid", "war", "waa", "rep", "off", "pit", "fld", "posadj"]].to_parquet(SCR / "team_game_war.parquet")
	pred = v2.team_pred(st, T.g).reindex(T.index)
	tot = st.groupby(KEY)[["war", "waa", "rep", "off", "pit", "fld", "posadj"]].sum().reindex(T.index)
	out = T[["g", "real", "P0", "P2x", "P2", "N0", "N2x", "N2", "rs", "ra", "pen_saved"]].copy()
	out["pred"] = pred
	for c in tot.columns:
		out["t_" + c] = tot[c]
	out["gapA"] = out.real - out.pred
	out["gapE"] = out.N2x - out.pred
	out["gapE_N0"] = out.N0 - out.pred
	out["L_luck"] = out.real - out.P0
	out["L_seq"] = out.P0 - out.P2x
	out["L_ctx"] = out.P2x - out.N2x
	out = out.reset_index()
	out["wins"] = (out.real * out.g / 162).round().astype(int)
	out.to_parquet(SCR / "teams.parquet")
	rows = []
	main_ = out[out.season != 2020]
	for gap in ("gapA", "gapE"):
		srt = main_.sort_values(gap)
		for side, d in (("top", srt.tail(12).iloc[::-1]), ("bottom", srt.head(12))):
			for r, (_, x) in enumerate(d.iterrows(), 1):
				rows.append({"list": f"{gap}_{side}", "rank": r, "season": x.season, "team": x.team, "g": x.g, "wins": x.wins, "pred": round(x.pred, 1), "real162": round(x.real, 1),
					"N2x": round(x.N2x, 1), "gap": round(x[gap], 1), "L_luck": round(x.L_luck, 1), "L_seq": round(x.L_seq, 1), "L_ctx": round(x.L_ctx, 1), "gapE": round(x.gapE, 1)})
	L = pd.DataFrame(rows)
	L.to_csv(RES / "lists.csv", index=False)
	print(L.to_string(index=False))
	print(out[out.season == 2020].sort_values("gapA")[["season", "team", "pred", "real", "N2x", "gapA", "gapE"]].round(1).to_string(index=False))
	print(out[["gapA", "gapE", "L_luck", "L_seq", "L_ctx"]].describe().round(2))


if __name__ == "__main__":
	main()
