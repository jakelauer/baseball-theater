"""I13 wasted runs: a team trait or luck? Does it explain actual-minus-Pythagorean wins?

Run from the worktree root after build.py:
    python3 -I poc/value-discovery/agents/win-curve/wasted.py

Two pre-declared definitions (no other thresholds tried):
  margin  (brain-beyond's I13): per game, margin m = runs for - runs against. Wasted runs
          scored = max(m - 4, 0) in a win; wasted runs allowed = max(-m - 4, 0) in a loss.
          Net wasted = scored - allowed, per game.
  state   runs scored (allowed) on plays that began with the batting side's win expectancy
          >= .95 or <= .05 (game already decided either way). Net = scored - allowed, per game.

A team that is simply better has bigger margins and wastes more, so every test uses the
residual of net wasted after a within-season regression on run differential per game
("excess wasted"). Tests:
  T1 same-season, in-sample fit on 1998-2014, scored on 2015-2025 (2020 out): does
     excess wasted explain W - Pythagorean W? (partly arithmetic: given run differential,
     runs piled into blowouts are not available for close games)
  T2 trait: odd/even game split-half correlation of excess wasted; year-to-year
     correlation for the same franchise.
  T3 trait that matters: odd-game excess wasted -> even-game Pythagorean residual (and the
     reverse), and last season's excess wasted -> this season's residual.
Writes results/wasted.json.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
S = HERE / "scratch"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
RNG = np.random.default_rng(13)
TEST = [y for y in range(2015, 2026) if y != 2020]


def pythag_wd(rs: pd.Series, ra: pd.Series, g: pd.Series) -> pd.Series:
	"""PythagenPat wins above .500 from runs for/against over g games."""
	x = ((rs + ra) / g) ** 0.287
	return g * rs ** x / (rs ** x + ra ** x) - g / 2


def team_table(tg: pd.DataFrame, by: list[str]) -> pd.DataFrame:
	m = tg.rs - tg.ra
	tg = tg.assign(ws=np.where(m >= 5, m - 4, 0), wa=np.where(-m >= 5, -m - 4, 0))
	t = tg.groupby(by).agg(g=("win", "size"), w=("win", "sum"), rs=("rs", "sum"), ra=("ra", "sum"), ws=("ws", "sum"), wa=("wa", "sum"), sd=("rs_dec", "sum"), sa=("ra_dec", "sum"))
	t["wd"] = t.w - t.g / 2
	t["pw"] = pythag_wd(t.rs, t.ra, t.g)
	t["res"] = (t.wd - t.pw) * 162 / t.g
	t["rdpg"] = (t.rs - t.ra) / t.g
	t["margin"] = (t.ws - t.wa) / t.g
	t["state"] = (t.sd - t.sa) / t.g
	return t


def excess(t: pd.DataFrame, col: str) -> pd.Series:
	"""Net wasted per game minus what the team's run differential per game predicts, within season."""
	out = pd.Series(index=t.index, dtype=float)
	for y, x in t.groupby(level="season"):
		b = np.polyfit(x.rdpg, x[col], 1)
		out.loc[x.index] = x[col] - np.polyval(b, x.rdpg)
	return out


def boot_r(a: np.ndarray, b: np.ndarray, n: int = 2000) -> tuple[float, float, float]:
	r = float(np.corrcoef(a, b)[0, 1])
	idx = RNG.integers(0, len(a), (n, len(a)))
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in idx]
	return round(r, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)


def main() -> None:
	tg = pd.read_parquet(S / "team_game.parquet")
	tg = tg[tg.tie == 0]
	full = team_table(tg, ["season", "team"])
	half = team_table(tg, ["season", "team", "odd"])
	out: dict = {"team_seasons": len(full), "definitions_tried": 2}
	season = full.index.get_level_values("season")
	train, test = season <= 2014, pd.Index(season).isin(TEST)
	for col in ("margin", "state"):
		full[f"x_{col}"] = excess(full, col)
		half[f"x_{col}"] = excess(half, col)
		res = {}
		# T1: fit res ~ a + b*excess (+ c*pythag wins, the quality control) on train, score on test
		X = np.column_stack([np.ones(len(full)), full[f"x_{col}"], full.pw * 162 / full.g])
		beta, *_ = np.linalg.lstsq(X[train], full.res[train], rcond=None)
		pred = X @ beta
		res["T1_same_season_coef_per_run_per_game"] = [round(float(v), 3) for v in beta]
		res["T1_test_r_pred_vs_res"] = boot_r(pred[test], full.res[test].to_numpy())
		res["T1_test_r_excess_vs_res"] = boot_r(full[f"x_{col}"][test].to_numpy(), full.res[test].to_numpy())
		Xq = X[:, [0, 2]]
		bq, *_ = np.linalg.lstsq(Xq[train], full.res[train], rcond=None)
		res["T1_test_rmse_quality_only"] = round(float(np.sqrt(((Xq @ bq - full.res)[test] ** 2).mean())), 3)
		res["T1_test_rmse_with_wasted"] = round(float(np.sqrt(((pred - full.res)[test] ** 2).mean())), 3)
		# T2: reliability of excess wasted (odd vs even games), and of the Pythagorean residual itself
		h = half[f"x_{col}"].unstack("odd").dropna()
		res["T2_split_half_r_excess"] = boot_r(h[0].to_numpy(), h[1].to_numpy())
		hr = half.res.unstack("odd").dropna()
		res["T2_split_half_r_pythag_residual"] = boot_r(hr[0].to_numpy(), hr[1].to_numpy())
		yy = full[f"x_{col}"].rename("x").reset_index()
		nxt = yy.assign(season=yy.season - 1).rename(columns={"x": "x_next"})
		pair = yy.merge(nxt, on=["season", "team"]).dropna()
		pair = pair[(pair.season != 2019) & (pair.season != 2020)]
		res["T2_year_to_year_r_excess"] = boot_r(pair.x.to_numpy(), pair.x_next.to_numpy())
		# T3: does the trait predict the residual in OTHER games?
		xo = half[f"x_{col}"].unstack("odd")
		ro = half.res.unstack("odd")
		a = pd.concat([pd.DataFrame({"x": xo[0], "r": ro[1]}), pd.DataFrame({"x": xo[1], "r": ro[0]})]).dropna()
		res["T3_odd_excess_to_even_residual_r_all"] = boot_r(a.x.to_numpy(), a.r.to_numpy())
		rr = full.res.rename("r").reset_index()
		prev = full[f"x_{col}"].rename("x_prev").reset_index().assign(season=lambda d: d.season + 1)
		p2 = rr.merge(prev, on=["season", "team"]).dropna()
		p2 = p2[p2.season.isin(TEST)]
		res["T3_last_season_excess_to_this_residual_r_test"] = boot_r(p2.x_prev.to_numpy(), p2.r.to_numpy())
		out[col] = res
	# How strongly does team quality predict the Pythagorean residual, by era (the over-spread at the wins step)?
	for lab, m in (("1998-2014", train), ("2015-2025 ex 2020", test)):
		x = full[m]
		b = np.polyfit(x.pw * 162 / x.g, x.res, 1)[0]
		out[f"slope_pythag_residual_on_pythag_wins_{lab}"] = round(float(b), 3)
		# after adding the state-based excess, how much of that slope is left?
		X = np.column_stack([np.ones(len(x)), x.pw * 162 / x.g, x.state * 1.0])
		bb, *_ = np.linalg.lstsq(X, x.res, rcond=None)
		out[f"same_slope_controlling_raw_state_net_wasted_{lab}"] = round(float(bb[1]), 3)
	(RES / "wasted.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
