"""leverage-weight, stage 6: is a variant's gain on actual wins value, or game-timing luck?

For each variant, its team-level change d = variant minus v2.1 predicted wins (per 162).
  1. Same games: correlation of d with the team's run-to-win luck (L1 = actual wins - PythagenPat on its
     own runs), with its order-of-events layers (L2o + L2d), and with v2.1's actual-wins residual.
  2. Other games (the luck test; a reliability check of a team stat, not an attribution test): split each
     team-season into odd and even team games. Does d in odd games predict v2.1's actual-wins residual in
     even games (and the reverse)? A value source should; timing luck should not. Also odd/even r of d.
Team-seasons 1998-2025 without 2020 (810); intervals from 1,000 bootstrap draws over team-seasons.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/timing.py
Writes results/timing.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

sys.path.insert(0, str(C.AG / "war-v21"))
sys.path.insert(0, str(C.AG / "target-principles"))
import ladder as tp  # noqa: E402
from v21 import v2  # noqa: E402

RNG = np.random.default_rng(20261130)
BASE = 0.5 - v2.REP_WINPCT


def ci(f, n: int) -> list[float]:
	v = f(np.arange(n))
	bs = [f(RNG.integers(0, n, n)) for _ in range(1000)]
	return [round(float(v), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	tg = pd.read_parquet(C.AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), ["season", "team"])
	del tg
	st = pd.read_parquet(C.SCR / "stint.parquet")
	names = [c for c in st.columns if c not in ("season", "team", "player")]
	sel = json.loads((C.RES / "variants.json").read_text())["selected"]
	key = list(dict.fromkeys([sel["W1"], sel["W2"], "W2 k=1.0", sel["W5"], "W6 team", "W6 player", "W3pp", "W3full"] + [n for n in names if n.endswith("+ W3full")]))
	tw = st.groupby(["season", "team"])[names].sum().reindex(T.index)
	pred = {n: BASE * 162 + tw[n] * 162 / T.g for n in names}
	keep = T.index.get_level_values("season") != 2020
	res = {"team-seasons": int(keep.sum())}
	resid = (T.real - pred["v2.1"])[keep].to_numpy()
	L1 = T.L1[keep].to_numpy()
	L2 = (T.L2o + T.L2d)[keep].to_numpy()
	n = len(resid)
	same = {}
	for v in key:
		d = (pred[v] - pred["v2.1"])[keep].to_numpy()
		same[v] = {"SD of team change (wins)": round(float(d.std()), 2),
			"corr with v2.1's actual-wins residual": ci(lambda i: np.corrcoef(d[i], resid[i])[0, 1], n),
			"corr with run-to-win luck L1": ci(lambda i: np.corrcoef(d[i], L1[i])[0, 1], n),
			"corr with order-of-events layers L2o+L2d": round(float(np.corrcoef(d, L2)[0, 1]), 3)}
	res["same games"] = same
	# odd / even team games
	par = pd.read_parquet(C.SCR / "parity.parquet")
	pw = par.groupby(["season", "team", "odd"])[names].sum()
	r2 = pd.read_parquet(C.AG / "r2-drift" / "scratch" / "team_game.parquet", columns=["gid", "team", "season", "win"])
	r2["o"] = r2.gid.str[3:]
	r2 = r2.sort_values(["season", "team", "o"])
	r2["odd"] = r2.groupby(["season", "team"]).cumcount() % 2
	wins = r2.groupby(["season", "team", "odd"]).agg(w=("win", "sum"), g=("win", "size"))
	pw = pw.join(wins, how="inner")
	pw = pw[pw.index.get_level_values("season") != 2020]
	res_p = pw.w - (BASE * pw.g + pw["v2.1"])
	oe = {}
	for v in key:
		dd = ((pw[v] - pw["v2.1"]) * 162 / pw.g).unstack("odd").dropna()
		rr = (res_p * 162 / pw.g).unstack("odd").reindex(dd.index)
		a0, a1, r0, r1 = dd[0].to_numpy(), dd[1].to_numpy(), rr[0].to_numpy(), rr[1].to_numpy()
		m = len(a0)
		oe[v] = {"odd/even r of the team change": ci(lambda i: np.corrcoef(a0[i], a1[i])[0, 1], m),
			"change predicts the residual in the SAME games (mean of odd and even)": ci(lambda i: 0.5 * (np.corrcoef(a0[i], r0[i])[0, 1] + np.corrcoef(a1[i], r1[i])[0, 1]), m),
			"change predicts the residual in the OTHER games": ci(lambda i: 0.5 * (np.corrcoef(a0[i], r1[i])[0, 1] + np.corrcoef(a1[i], r0[i])[0, 1]), m)}
	res["odd/even team games"] = oe
	(C.RES / "timing.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
