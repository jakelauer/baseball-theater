"""WAR v2: grading the owner's way. Full seasons, per stint, same games.

For every team-season: predicted wins per 162 = a replacement team (.2942) + the WAR earned in
that team's games (stint rows; nothing a player earned elsewhere), scored against
  N2x  neutral BaseRuns+ through PythagenPat (target-principles' primary),
  N0   neutral PythagenPat on real runs, N2 neutral basic BaseRuns (its secondaries),
  actual wins (per team, and pooled calibration: slope of real on predicted, ten-bin error).
Targets come from target-principles' own code and team-game table (imported, not copied).
Competitors: Baseball-Reference published per-stint WAR and the second-hand FanGraphs file,
both as per-team sums from full-season's loader output (scratch, never committed); only
aggregate error metrics are written here.

Nothing is fitted in this script. Scored on 2015-2025 without 2020 (300 team-seasons;
FanGraphs 2015-2023, 240); 1998-2014 shown beside it. Intervals: 2,000 bootstrap draws
over team-seasons, seed 20261130.

Run from the worktree root:  python3 poc/value-discovery/agents/war-v2/grade.py
Writes results/grade_table.csv, results/grade.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

import v2

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402  (target-principles' target code)

KEY = ["season", "team"]
TARGETS = ["N2x", "N0", "N2", "real"]
RNG = np.random.default_rng(20261130)
NB = 2000


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def slope0(pred: np.ndarray, real: np.ndarray) -> float:
	x, y = pred - 81.0, real - 81.0
	return float((x * y).sum() / (x * x).sum())


def bins(pred: np.ndarray, real: np.ndarray, n: int = 10) -> tuple[float, float, float]:
	o = np.argsort(pred)
	parts = np.array_split(o, n)
	gap = np.array([pred[i].mean() - real[i].mean() for i in parts])
	return rmse(gap), float(gap[-1]), float(gap[0])


def score(pred: pd.Series, T: pd.DataFrame, idx: np.ndarray) -> dict:
	p = pred.to_numpy()[idx]
	out = {"n": int(len(p))}
	for t in TARGETS:
		out["rmse_" + t] = rmse(p - T[t].to_numpy()[idx])
		out["bias_" + t] = float(np.mean(p - T[t].to_numpy()[idx]))
	real = T.real.to_numpy()[idx]
	out["slope_real"] = slope0(p, real)
	bs = np.array([slope0(p[i], real[i]) for i in (RNG.integers(0, len(p), len(p)) for _ in range(500))])
	out["slope_lo"], out["slope_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
	out["slope_N2x"] = slope0(p, T.N2x.to_numpy()[idx])
	out["bin_rmse_real"], out["top_bin_gap"], out["bottom_bin_gap"] = bins(p, real)
	out["sd_pred"] = float(np.std(p))
	return out


def paired(a: pd.Series, b: pd.Series, T: pd.DataFrame, idx: np.ndarray, target: str) -> list[float]:
	"""RMSE(a) - RMSE(b) against `target` with a 95% interval (negative = a closer)."""
	ea = (a.to_numpy() - T[target].to_numpy())[idx]
	eb = (b.to_numpy() - T[target].to_numpy())[idx]
	ok = np.isfinite(ea) & np.isfinite(eb)
	ea, eb = ea[ok], eb[ok]
	d = rmse(ea) - rmse(eb)
	bs = [rmse(ea[i]) - rmse(eb[i]) for i in (RNG.integers(0, len(ea), len(ea)) for _ in range(NB))]
	return [round(d, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "P0", "P2x", "P2", "N0", "N2x", "N2"]]
	del tg
	R = v2.Rows()
	games = T.g
	preds = {}
	tabs = {}
	for name, cfg in v2.ladder():
		tab = v2.build(R, cfg)
		preds[name] = v2.team_pred(tab, games).reindex(T.index)
		tabs[name] = tab.groupby(KEY)[["raa", "rep", "war", "off", "pit", "fld"]].sum().reindex(T.index)
	names = list(preds)
	v1n, v2n = names[0], names[-1]
	# sensitivity: the prior with schedule off, and the exact per-game form of the half-inning correction
	preds["v1 without the schedule term"] = v2.team_pred(v2.build(R, {**v2.V1, "sched": False}), games).reindex(T.index)
	outs = pd.read_parquet(v2.SCR / "team_game_outs.parquet").groupby(KEY).d_hi.sum().reindex(T.index)
	season = T.index.get_level_values("season")
	c = R.c
	raa2 = tabs[v2n].raa
	waa_exact = (raa2 - season.map(c.r_hi).to_numpy() * outs) / season.map(c.rpw).to_numpy()
	preds["v2 with the half-inning correction taken per game instead (team level only)"] = (81.0 + (waa_exact + tabs[v2n].rep - v2.REP_PER_TEAM_GAME * T.g) * 162 / T.g)
	waa_none = raa2 / season.map(c.rpw).to_numpy()
	preds["v2 with no half-inning correction at all (runs / PythagenPat runs per win)"] = 81.0 + (waa_none + tabs[v2n].rep - v2.REP_PER_TEAM_GAME * T.g) * 162 / T.g
	# competitors (per-team sums of per-stint published WAR; aggregates only leave this script)
	fs = pd.read_parquet(AG / "full-season" / "scratch" / "team.parquet").set_index(KEY).reindex(T.index)
	preds["Baseball-Reference, published (per stint)"] = (0.5 - v2.REP_WINPCT) * 162 + (fs.rb_WAR + fs.rp_WAR) * 162 / fs.g_site
	fg = (0.5 - v2.REP_WINPCT) * 162 + (fs.f_pos + fs.f_pit) * 162 / fs.g_site
	preds["FanGraphs, second-hand (per stint, through 2023)"] = fg.where(season <= 2023)

	# by construction: steps that only move credit inside a team leave every team total unchanged
	same = {}
	for a, b in zip(names[:-1], names[1:]):
		same[b] = float((preds[b] - preds[a]).abs().max())
	print("largest change in any team's predicted wins at each step:", {k[:34]: round(v, 6) for k, v in same.items()})

	test = np.flatnonzero((season >= 2015) & (season != 2020))
	train = np.flatnonzero(season <= 2014)
	fgtest = np.flatnonzero((season >= 2015) & (season <= 2023) & (season != 2020))
	rows = []
	for name, p in preds.items():
		is_fg = name.startswith("FanGraphs")
		for label, idx in (("2015-2025 ex 2020", fgtest if is_fg else test), ("1998-2014", train), ("2015-2023 ex 2020 (FanGraphs' seasons)", fgtest)):
			rows.append({"system": name, "seasons": label, **score(p, T, idx)})
	# the targets themselves against real wins
	for t in ("N2x", "N0", "N2"):
		for label, idx in (("2015-2025 ex 2020", test), ("1998-2014", train)):
			rows.append({"system": f"target {t} itself", "seasons": label, **score(T[t], T, idx)})
	tabd = pd.DataFrame(rows)
	(HERE / "results").mkdir(exist_ok=True)
	tabd.round(4).to_csv(HERE / "results" / "grade_table.csv", index=False)
	show = tabd[tabd.seasons == "2015-2025 ex 2020"][["system", "n", "rmse_N2x", "rmse_N0", "rmse_N2", "rmse_real", "slope_real", "slope_lo", "slope_hi", "bin_rmse_real", "top_bin_gap", "sd_pred"]]
	print(show.round(3).to_string(index=False))
	print(tabd[tabd.seasons == "1998-2014"][["system", "rmse_N2x", "rmse_N0", "rmse_N2", "rmse_real", "slope_real", "bin_rmse_real", "top_bin_gap"]].round(3).to_string(index=False))
	print(tabd[tabd.seasons.str.startswith("2015-2023")][["system", "n", "rmse_N2x", "rmse_N0", "rmse_N2", "rmse_real", "slope_real"]].round(3).to_string(index=False))

	br, fgn = "Baseball-Reference, published (per stint)", "FanGraphs, second-hand (per stint, through 2023)"
	js = {"largest change in any team's predicted wins at each step (wins per 162; 0 = by construction a pure move inside teams)": same, "paired RMSE differences, 2015-2025 ex 2020 (negative = first is closer), [difference, 2.5%, 97.5%]": {}}
	pd_ = js["paired RMSE differences, 2015-2025 ex 2020 (negative = first is closer), [difference, 2.5%, 97.5%]"]
	for t in TARGETS:
		pd_[f"v2 minus v1, target {t}"] = paired(preds[v2n], preds[v1n], T, test, t)
		pd_[f"v2 minus B-R published, target {t}"] = paired(preds[v2n], preds[br], T, test, t)
		pd_[f"v1 minus B-R published, target {t}"] = paired(preds[v1n], preds[br], T, test, t)
		pd_[f"v2 minus FanGraphs second-hand (240), target {t}"] = paired(preds[v2n], preds[fgn], T, fgtest, t)
		for a, b in zip(names[:-1], names[1:]):
			if same[b] > 1e-9:
				pd_[f"step [{b}] minus the step before, target {t}"] = paired(preds[b], preds[a], T, test, t)
	# how much of v2's team total is the same arithmetic as each target: correlation and slope of v2's
	# team wins above average with each target's wins above average
	arith = {}
	for t in ("N2x", "N0", "N2", "real"):
		x, y = (preds[v2n].to_numpy() - 81)[test], (T[t].to_numpy() - 81)[test]
		arith[t] = {"corr": round(float(np.corrcoef(x, y)[0, 1]), 4), "slope of target on v2": round(float((x * y).sum() / (x * x).sum()), 3), "slope of v2 on target": round(float((x * y).sum() / (y * y).sum()), 3)}
	js["v2 team wins above average against each target, 2015-2025 ex 2020"] = arith
	# drift left over: slope of real wins on v2 by period
	per = {}
	for label, m in (("1998-2005", (season <= 2005)), ("2006-2014", (season >= 2006) & (season <= 2014)), ("2015-2019", (season >= 2015) & (season <= 2019)), ("2021-2025", season >= 2021)):
		i = np.flatnonzero(m)
		per[label] = {"v2": round(slope0(preds[v2n].to_numpy()[i], T.real.to_numpy()[i]), 3), "v1": round(slope0(preds[v1n].to_numpy()[i], T.real.to_numpy()[i]), 3),
			"B-R published": round(slope0(preds[br].to_numpy()[i], T.real.to_numpy()[i]), 3), "target N2x": round(slope0(T.N2x.to_numpy()[i], T.real.to_numpy()[i]), 3), "target N0": round(slope0(T.N0.to_numpy()[i], T.real.to_numpy()[i]), 3)}
	js["slope of real wins on predicted, by period (1 = calibrated)"] = per
	js["season constants used by the structural runs-to-wins step (mean over seasons)"] = {"b (half innings pitched beyond batted per home win)": round(float(c.b_struct.mean()), 4), "league runs per half inning": round(float(c.r_hi.mean()), 4),
		"implied shrink of wins per run vs PythagenPat": round(float((c.rpw / (c.rpw + c.r_hi * c.b_struct)).mean()), 4), "prior's fitted scale (kappa)": float(c.kappa.iloc[0])}
	(HERE / "results" / "grade.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps(js, indent=1)[:6000])


if __name__ == "__main__":
	main()
