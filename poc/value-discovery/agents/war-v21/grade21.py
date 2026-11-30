"""WAR v2.1: full-season, per-stint team grade (the owner's way), v1 / v2 / v2.1 / Baseball-Reference.

Same method as war-v2's grade.py (imported pieces: target-principles' targets, full-season's
per-stint sums of the published files; aggregates only leave this script). Predicted wins per
162 = a .2942 team + the WAR earned in that team's games. Targets: N2x (neutral BaseRuns+ through
PythagenPat), N0 (neutral PythagenPat on real runs), N2 (neutral basic BaseRuns), actual wins;
pooled calibration slope of real wins on predicted. Nothing is fitted here.

By construction only correction 1 (the mirror) can move a team total: it moves runs between
the two teams of each game. Steps 2-5 move runs between teammates (asserted below: they change
no team total). The mirror is also split into its pieces at team level (double plays, battery,
errors, outfielders, the rest) to show which piece moves which target.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/grade21.py
Writes results/grade_table.csv, results/grade.json. 2,000 paired bootstrap draws over team-seasons, seed 20261130.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402
import v21  # noqa: E402
from v21 import v2  # noqa: E402

KEY = ["season", "team"]
TARGETS = ["N2x", "N0", "N2", "real"]
RNG = np.random.default_rng(20261130)
NB = 2000


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def slope0(p: np.ndarray, r: np.ndarray) -> float:
	x, y = p - 81.0, r - 81.0
	return float((x * y).sum() / (x * x).sum())


def score(pred: pd.Series, T: pd.DataFrame, idx: np.ndarray) -> dict:
	p = pred.to_numpy()[idx]
	out = {"n": int(len(p))}
	for t in TARGETS:
		out["rmse_" + t] = rmse(p - T[t].to_numpy()[idx])
	real = T.real.to_numpy()[idx]
	out["slope_real"] = slope0(p, real)
	bs = np.array([slope0(p[i], real[i]) for i in (RNG.integers(0, len(p), len(p)) for _ in range(500))])
	out["slope_lo"], out["slope_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
	o = np.argsort(p)
	gap = np.array([p[i].mean() - real[i].mean() for i in np.array_split(o, 10)])
	out["bin_rmse_real"], out["top_bin_gap"] = rmse(gap), float(gap[-1])
	return out


def paired(a: pd.Series, b: pd.Series, T: pd.DataFrame, idx: np.ndarray, target: str) -> list[float]:
	ea = (a.to_numpy() - T[target].to_numpy())[idx]
	eb = (b.to_numpy() - T[target].to_numpy())[idx]
	ok = np.isfinite(ea) & np.isfinite(eb)
	ea, eb = ea[ok], eb[ok]
	bs = [rmse(ea[i]) - rmse(eb[i]) for i in (RNG.integers(0, len(ea), len(ea)) for _ in range(NB))]
	return [round(rmse(ea) - rmse(eb), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "N0", "N2x", "N2"]]
	del tg
	R = v21.Rows21()
	games = T.g
	preds = {}
	lad = v21.ladder()
	for name, cfg in [("v1", v21.V1)] + lad + [("v2.1 with the mirror variant (pitcher 0.15 of non-double-play mirror)", v21.v21cfg(mirror_q=0.15)), ("v2.1, Statcast rule + framing in 2024-25", v21.v21cfg(**v21.SC))]:
		preds[name] = v2.team_pred(v21.build21(R, cfg), games).reindex(T.index)
	names = [n for n, _ in lad]
	same = {b: float((preds[b] - preds[a]).abs().max()) for a, b in zip(names[:-1], names[1:])}
	same["mirror variant vs v2.1"] = float((preds["v2.1 with the mirror variant (pitcher 0.15 of non-double-play mirror)"] - preds[names[-1]]).abs().max())
	same["Statcast + framing vs v2.1"] = float((preds["v2.1, Statcast rule + framing in 2024-25"] - preds[names[-1]]).abs().max())
	print("largest change in a team total per step:", {k[:30]: round(v, 6) for k, v in same.items()})
	for k, v in same.items():
		if not k.startswith("1 "):
			assert v < 1e-9, k
	v2n, v21n = names[0], names[-1]
	# the mirror by piece, at team level (no player key): team mirror pieces from the play table, centred, in wins per 162
	mt = pd.read_parquet(v21.SCR / "m_team.parquet")
	tpa = R.pit.groupby(KEY).bf.sum()
	season = T.index.get_level_values("season")
	conv = pd.Series(season.map(1.0 / (R.c.rpw + R.c.r_hi * R.c.b_struct)).to_numpy(), index=T.index)
	pieces = {}
	for c, lab in (("v_dp", "double plays"), ("v_battery", "battery (PA plays with a steal, wild pitch or passed ball)"), ("v_err", "errors"), ("v_of", "outfielders"), ("v_pot", "the rest (team fielders)")):
		x = mt.groupby(KEY)[c].sum().reindex(tpa.index).fillna(0.0)
		x = x - tpa * (x.groupby(level="season").transform("sum") / tpa.groupby(level="season").transform("sum"))
		pieces[lab] = (x.reindex(T.index) * conv * 162 / games)
		preds[f"v2 + mirror piece: {lab} only"] = preds[v2n] + pieces[lab]
	full = sum(pieces.values())
	chk = float((preds[v2n] + full - preds[names[1]]).abs().max())
	assert chk < 1e-6, chk
	fs = pd.read_parquet(AG / "full-season" / "scratch" / "team.parquet").set_index(KEY).reindex(T.index)
	br = "Baseball-Reference, published (per stint)"
	preds[br] = (0.5 - v2.REP_WINPCT) * 162 + (fs.rb_WAR + fs.rp_WAR) * 162 / fs.g_site
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	train = np.flatnonzero(season <= 2014)
	rows = []
	for name, p in preds.items():
		for label, idx in (("2015-2025 ex 2020", test), ("1998-2014", train)):
			rows.append({"system": name, "seasons": label, **score(p, T, idx)})
	for t in ("N2x", "N0"):
		for label, idx in (("2015-2025 ex 2020", test), ("1998-2014", train)):
			rows.append({"system": f"target {t} itself", "seasons": label, **score(T[t], T, idx)})
	tab = pd.DataFrame(rows)
	(HERE / "results").mkdir(exist_ok=True)
	tab.round(4).to_csv(HERE / "results" / "grade_table.csv", index=False)
	pd.set_option("display.width", 250)
	print(tab[["system", "seasons", "n", "rmse_N2x", "rmse_N0", "rmse_N2", "rmse_real", "slope_real", "slope_lo", "slope_hi", "bin_rmse_real", "top_bin_gap"]].round(3).to_string(index=False))
	js = {"largest change in any team total per step (wins per 162)": same, "paired RMSE differences [diff, 2.5%, 97.5%], negative = first closer": {}}
	pdd = js["paired RMSE differences [diff, 2.5%, 97.5%], negative = first closer"]
	for label, idx in (("2015-2025 ex 2020", test), ("1998-2014", train)):
		for t in TARGETS:
			pdd[f"{label} | v2.1 - v2 | {t}"] = paired(preds[v21n], preds[v2n], T, idx, t)
			pdd[f"{label} | v2.1 - v1 | {t}"] = paired(preds[v21n], preds["v1"], T, idx, t)
			pdd[f"{label} | v2.1 - B-R | {t}"] = paired(preds[v21n], preds[br], T, idx, t)
			pdd[f"{label} | v2 - B-R | {t}"] = paired(preds[v2n], preds[br], T, idx, t)
			for lab in pieces:
				pdd[f"{label} | v2 + {lab} - v2 | {t}"] = paired(preds[f"v2 + mirror piece: {lab} only"], preds[v2n], T, idx, t)
	per = {}
	for label, m in (("1998-2005", season <= 2005), ("2006-2014", (season >= 2006) & (season <= 2014)), ("2015-2019", (season >= 2015) & (season <= 2019)), ("2021-2025", season >= 2021)):
		i = np.flatnonzero(m)
		per[label] = {k: round(slope0(preds[n].to_numpy()[i], T.real.to_numpy()[i]), 3) for k, n in (("v1", "v1"), ("v2", v2n), ("v2.1", v21n), ("B-R", br))}
	js["slope of real wins on predicted, by period"] = per
	# shared arithmetic: correlation of each system's wins above average with each target's
	arith = {}
	for sysn in ("v1", v2n, v21n, br):
		x = (preds[sysn].to_numpy() - 81)[test]
		arith[sysn[:12]] = {t: round(float(np.corrcoef(x, (T[t].to_numpy() - 81)[test])[0, 1]), 4) for t in TARGETS}
	js["correlation of team wins above average with each target, 2015-2025 ex 2020"] = arith
	js["mirror, team-season SD (wins per 162)"] = round(float(full.std()), 3)
	js["mirror pieces, team-season SD (wins per 162)"] = {k: round(float(v.std()), 3) for k, v in pieces.items()}
	(HERE / "results" / "grade.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
