"""leverage-weight, stage 7: the repeatable piece of W2 on its own: the ROLE part of leverage.

W2 (k = 1) minus W6-per-player is, row by row, the credit a player gains from his own mean leverage (his
role: closer, mop-up man, cleanup hitter in close games), with the timing inside his games taken out.
"W2 role" = v2.1 + that difference (k = 1), and "W2 role k=0.5" = v2.1 + half of it (the sites' reliever
rule is (1 + LI) / 2 [memory]). Graded like everything else (grade.py), plus the odd/even other-games test
(timing.py). Derived from stint and parity tables; an approximation, since W2 and W6-per-player were each
re-centred per role separately.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/role.py
Writes results/role.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402
import grade as G  # noqa: E402

BASE = 0.5 - G.v2.REP_WINPCT


def main() -> None:
	tg = pd.read_parquet(C.AG / "target-principles" / "scratch" / "team_game.parquet")
	T = G.tp.targets(tg, G.tp.League(tg), ["season", "team"])
	del tg
	st = pd.read_parquet(C.SCR / "stint.parquet")
	st["W2 role"] = st["v2.1"] + st["W2 k=1.0"] - st["W6 player"]
	st["W2 role k=0.5"] = st["v2.1"] + 0.5 * (st["W2 k=1.0"] - st["W6 player"])
	tw = st.groupby(["season", "team"])[["v2.1", "W2 role", "W2 role k=0.5"]].sum()
	pred = {n: (BASE * 162 + tw[n] * 162 / T.g.reindex(tw.index)).reindex(T.index) for n in tw.columns}
	s = T.index.get_level_values("season")
	test = np.flatnonzero((s >= 2015) & (s != 2020))
	fit = np.flatnonzero(s <= C.FIT_END)
	res = {}
	for n in ("W2 role", "W2 role k=0.5"):
		r = {}
		for lab, idx in (("2015-2025 ex 2020", test), ("1998-2014", fit)):
			sc = G.score(pred[n].to_numpy(), T, idx)
			r[lab] = {k: round(v, 3) for k, v in sc.items() if k in ("rmse_N2x", "rmse_N0", "rmse_real", "slope", "top_tenth_over", "bottom_tenth_over")}
			r[lab]["paired vs v2.1"] = {t: G.g21.paired(pred[n], pred["v2.1"], T, idx, t) for t in G.TARGETS}
		res[n] = r
	# odd / even: does the team change predict the residual in the other games?
	par = pd.read_parquet(C.SCR / "parity.parquet")
	par["W2 role"] = par["v2.1"] + par["W2 k=1.0"] - par["W6 player"]
	pw = par.groupby(["season", "team", "odd"])[["v2.1", "W2 role"]].sum()
	r2 = pd.read_parquet(C.AG / "r2-drift" / "scratch" / "team_game.parquet", columns=["gid", "team", "season", "win"])
	r2["o"] = r2.gid.str[3:]
	r2 = r2.sort_values(["season", "team", "o"])
	r2["odd"] = r2.groupby(["season", "team"]).cumcount() % 2
	w = r2.groupby(["season", "team", "odd"]).agg(w=("win", "sum"), g=("win", "size"))
	pw = pw.join(w, how="inner")
	pw = pw[pw.index.get_level_values("season") != 2020]
	d = ((pw["W2 role"] - pw["v2.1"]) * 162 / pw.g).unstack("odd").dropna()
	rr = ((pw.w - BASE * pw.g - pw["v2.1"]) * 162 / pw.g).unstack("odd").reindex(d.index)
	res["W2 role: odd/even r of team change"] = round(float(np.corrcoef(d[0], d[1])[0, 1]), 3)
	res["W2 role: change predicts residual, same games"] = round(float(0.5 * (np.corrcoef(d[0], rr[0])[0, 1] + np.corrcoef(d[1], rr[1])[0, 1])), 3)
	res["W2 role: change predicts residual, other games"] = round(float(0.5 * (np.corrcoef(d[0], rr[1])[0, 1] + np.corrcoef(d[1], rr[0])[0, 1])), 3)
	(C.RES / "role.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
