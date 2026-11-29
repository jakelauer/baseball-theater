"""Team-level tests: does a WAR system's player total describe, and predict, real team wins?

T1 (descriptive): replacement wins (.294 x games) + the team's summed player WAR against
    the wins the team actually had. No fitting at all in the headline number; a second
    column lets every system have a slope and intercept fitted on training seasons.
T2 (predictive): next season's team wins from last seasons' player WAR rates, weighted by
    next season's real playing time (who was on the roster and how much they played is
    taken as known; the WAR system only supplies how good each player has been).
T6: run differential -> wins under four runs-to-wins conversions.

Training seasons: 1998-2014 (everything tuned there). Held out: 2015-2023, the last season
with FanGraphs data here; 2020 (60 games) is reported separately from the headline.
All errors are in wins per 162 games. Intervals are bootstrap over team-seasons.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import DATA, LAMBDAS, RES, Baselines

REP = 1000 / 4860  # replacement wins per game above zero: .294 win pct = .5 - REP
TRAIN_END = 2014
TEST = [y for y in range(2015, 2024) if y != 2020]
RNG = np.random.default_rng(11)
REFS = ["rWAR", "fWAR"]  # systems every row is compared with (paired); a caller may append one of ours


def rmse(e: np.ndarray) -> float:
	return float(np.sqrt(np.mean(e ** 2)))


def boot_rmse(err: pd.DataFrame, n: int = 2000) -> pd.DataFrame:
	"""RMSE of each column with a 95% bootstrap interval, and the paired difference against
	the rWAR and fWAR columns (negative = smaller error than that site)."""
	a = err.to_numpy()
	idx = RNG.integers(0, len(a), (n, len(a)))
	bs = np.sqrt((a[idx] ** 2).mean(axis=1))  # n x cols
	out = pd.DataFrame({"rmse": np.sqrt((a ** 2).mean(axis=0)), "lo": np.percentile(bs, 2.5, axis=0), "hi": np.percentile(bs, 97.5, axis=0)}, index=err.columns)
	for ref in REFS:
		if ref in err.columns:
			d = bs - bs[:, [list(err.columns).index(ref)]]
			out[f"vs_{ref}"] = out.rmse - out.rmse[ref]
			out[f"vs_{ref}_lo"], out[f"vs_{ref}_hi"] = np.percentile(d, 2.5, axis=0), np.percentile(d, 97.5, axis=0)
	return out.round(2)


def team_war_tables(ps: pd.DataFrame) -> pd.DataFrame:
	"""Summed player WAR per team-season for every system, plus actual results."""
	teams = pd.read_parquet(DATA / "team_season.parquet")
	cols = ["war_fip", "war_ra", "war_ctx", "war_lev", "clutch", "war_pos_ctx", "war_pit_ctx", "war_pos_lw", "war_pit_fip", "war_pit_ra", "war_neutral"] + [f"war_t{int(lam * 100)}" for lam in LAMBDAS]
	ours = ps.groupby(["season", "team"])[cols].sum().reset_index()
	r = sources.rwar().groupby(["season", "team"])[["war_pos", "war_pit"]].sum().sum(axis=1).rename("rWAR").reset_index()
	f = sources.fwar()
	ft = f.groupby(["season", "team"])[["war_pos", "war_pit"]].sum().sum(axis=1).rename("fWAR").reset_index()
	fra = (f.groupby(["season", "team"]).war_pos.sum() + f.groupby(["season", "team"]).ra9_pit.sum()).rename("fWAR_RA9").reset_index()
	t = teams.merge(ours, on=["season", "team"]).merge(r, on=["season", "team"], how="left").merge(ft, on=["season", "team"], how="left").merge(fra, on=["season", "team"], how="left")
	return t


def pythag_wins(rs: pd.Series, ra: pd.Series, g: pd.Series, exponent: str | float = "pat") -> pd.Series:
	x = ((rs + ra) / g) ** 0.287 if exponent == "pat" else exponent
	return g * rs ** x / (rs ** x + ra ** x)


def t1(t: pd.DataFrame) -> dict[str, pd.DataFrame]:
	systems = {
		"rWAR": "rWAR", "fWAR": "fWAR", "fWAR with RA9 pitching": "fWAR_RA9",
		"ours: neutral + FIP (fWAR design replica)": "war_fip", "ours: neutral + runs allowed (rWAR design replica)": "war_ra",
		"ours: context (RE24)": "war_ctx", "ours: context + reliever leverage": "war_lev",
		**{f"ours: context + {lam} x timing": f"war_t{int(lam * 100)}" for lam in LAMBDAS},
	}
	per162 = 162 / t.g
	actual = t.w * per162
	pred = pd.DataFrame({name: ((0.5 - REP) * t.g + t[col]) * per162 for name, col in systems.items()})
	pred["baseline: run differential (PythagenPat)"] = pythag_wins(t.rs, t.ra, t.g) * per162
	err = pred.sub(actual, axis=0)
	out = {}
	train = t.season <= TRAIN_END
	test = t.season.isin(TEST)
	for label, mask in (("train_1998_2014", train), ("test_2015_2023", test), ("only_2020", t.season == 2020), ("test_2024_2025_no_fWAR", t.season >= 2024)):
		e = err[mask]
		e = e.dropna(axis=1, how="all").dropna()
		out[label] = boot_rmse(e)
		out[label]["bias"] = e.mean().round(2)
		out[label]["corr"] = [round(float(np.corrcoef(pred.loc[e.index, c], actual[e.index])[0, 1]), 3) for c in e.columns]
		out[label]["n"] = len(e)
	# calibrated: slope and intercept per system from training seasons
	cal = {}
	for c in pred.columns:
		ok = train & pred[c].notna()
		slope, icpt = np.polyfit(pred.loc[ok, c], actual[ok], 1)
		cal[c] = icpt + slope * pred[c] - actual
		out.setdefault("calibration", {})[c] = (round(float(slope), 3), round(float(icpt), 1))
	e = pd.DataFrame(cal)[test].dropna()
	out["test_2015_2023_calibrated"] = boot_rmse(e)
	return out


# ---------------------------------------------------------------- T2

def marcel(df: pd.DataFrame, war: str, pt: str, k: float, weights=(5, 4, 3)) -> pd.DataFrame:
	"""Each player's WAR rate per unit of playing time entering each season: a weighted
	average of his last three seasons, pulled toward replacement level (zero) by `k` units
	of ballast playing time. Returns pid, season (the season being projected), rate."""
	py = df.groupby(["pid", "season"])[[war, pt]].sum().reset_index()
	frames = []
	for lag, w in enumerate(weights, start=1):
		x = py.copy()
		x["season"] = x.season + lag
		x["num"], x["den"] = w * x[war], w * x[pt]
		frames.append(x[["pid", "season", "num", "den"]])
	s = pd.concat(frames).groupby(["pid", "season"]).sum().reset_index()
	s["rate"] = (s.num / (s.den + k * sum(weights) / len(weights))).replace([np.inf, -np.inf], 0.0).fillna(0.0)
	return s[["pid", "season", "rate"]]


def project_team(df: pd.DataFrame, war: str, pt: str, k: float) -> pd.Series:
	rate = marcel(df, war, pt, k)
	x = df.merge(rate, on=["pid", "season"], how="left")
	x["proj"] = x[pt] * x.rate.fillna(0.0)
	return x.groupby(["season", "team"]).proj.sum()


def t2(ps: pd.DataFrame, teams: pd.DataFrame) -> dict:
	ours = ps.rename(columns={"player": "pid"})
	r = sources.rwar()
	f = sources.fwar()
	lam_cols = {}
	for lam in LAMBDAS:
		tag = f"t{int(lam * 100)}"
		lam_cols[f"ours: context + {lam} x timing"] = (ours, f"war_pos_{tag}", f"war_pit_{tag}", "pa", "outs")
	systems = {
		"rWAR": (r, "war_pos", "war_pit", "pa", "ipouts"),
		"fWAR": (f, "war_pos", "war_pit", "pa", "ipouts"),
		"fWAR position + rWAR pitching": None, "rWAR position + fWAR pitching": None,
		"ours: neutral + FIP (fWAR design replica)": (ours, "war_pos_lw", "war_pit_fip", "pa", "outs"),
		"ours: neutral + runs allowed (rWAR design replica)": (ours, "war_pos_lw", "war_pit_ra", "pa", "outs"),
		"ours: context (RE24)": (ours, "war_pos_ctx", "war_pit_ctx", "pa", "outs"),
		"ours: context + reliever leverage": (ours, "war_pos_ctx", "war_pit_lev", "pa", "outs"),
		"ours: context batting + FIP pitching": (ours, "war_pos_ctx", "war_pit_fip", "pa", "outs"),
		**lam_cols,
	}
	tt = teams.set_index(["season", "team"])
	actual = (tt.w * 162 / tt.g)
	train_seasons = [y for y in range(2001, TRAIN_END + 1)]
	parts: dict[str, dict[str, pd.Series]] = {}
	chosen = {}
	grid_pos, grid_pit = (50, 100, 200, 300, 450, 600, 900), (50, 100, 200, 300, 450, 600, 900)

	def fit_part(df, war, pt, grid, target_resid=None):
		best = None
		for k in grid:
			proj = project_team(df, war, pt, k).reindex(actual.index)
			m = proj.index.get_level_values("season").isin(train_seasons) & proj.notna().to_numpy()
			c = np.corrcoef(proj[m], actual[m])[0, 1]
			if best is None or c > best[0]:
				best = (c, k, proj)
		return best[1], best[2]

	for name, spec in systems.items():
		if spec is None:
			continue
		df, wpos, wpit, ptb, ptp = spec
		kb, pos = fit_part(df, wpos, ptb, grid_pos)
		kp, pit = fit_part(df, wpit, ptp, grid_pit)
		parts[name] = {"pos": pos, "pit": pit}
		chosen[name] = {"ballast_pa": kb, "ballast_outs": kp}
	parts["fWAR position + rWAR pitching"] = {"pos": parts["fWAR"]["pos"], "pit": parts["rWAR"]["pit"]}
	parts["rWAR position + fWAR pitching"] = {"pos": parts["rWAR"]["pos"], "pit": parts["fWAR"]["pit"]}

	season = actual.index.get_level_values("season")
	train = season.isin(train_seasons)
	test = season.isin([y for y in TEST if y >= 2016] + [])
	errs, coefs = {}, {}
	for name, p in parts.items():
		X = np.column_stack([np.ones(len(actual)), p["pos"].to_numpy(), p["pit"].to_numpy()])
		ok = train & ~np.isnan(X).any(axis=1)
		beta, *_ = np.linalg.lstsq(X[ok], actual.to_numpy()[ok], rcond=None)
		errs[name] = X @ beta - actual.to_numpy()
		coefs[name] = [round(float(v), 3) for v in beta]
	# baselines: last season's wins regressed to the mean, and last season's Pythagorean wins
	prev = teams.assign(season=teams.season + 1)
	prev["team"] = prev.team.replace({"FLO": "MIA", "MON": "WAS", "OAK": "ATH"}).where(prev.season.isin([2012, 2005, 2025]), prev.team)
	prev = prev.set_index(["season", "team"])
	for name, series in (("baseline: last season's wins", prev.w * 162 / prev.g), ("baseline: last season's run differential", pythag_wins(prev.rs, prev.ra, prev.g) * 162 / prev.g)):
		x = series.reindex(actual.index).to_numpy()
		ok = train & ~np.isnan(x)
		slope, icpt = np.polyfit(x[ok], actual.to_numpy()[ok], 1)
		errs[name] = icpt + slope * x - actual.to_numpy()
	e = pd.DataFrame(errs, index=actual.index)
	res = {"test_2016_2023": boot_rmse(e[test].dropna()), "train_2001_2014": boot_rmse(e[train].dropna()), "ballast": chosen, "coefficients_const_pos_pit": coefs}
	res["test_2016_2023"]["n"] = int(e[test].dropna().shape[0])
	return res


def t6(t: pd.DataFrame, b: Baselines) -> pd.DataFrame:
	"""Run differential -> wins: which runs-per-win rule is closest on held-out seasons."""
	per162 = 162 / t.g
	rd = t.rs - t.ra
	rpg = t.season.map(b.rpg)
	fg_rpw = 9 * (rpg / 2 / 9) * 1.5 + 3  # FanGraphs: 9 x (league runs per inning) x 1.5 + 3
	team_env = (t.rs + t.ra) / t.g
	conv = {
		"fixed 10 runs per win": 0.5 * t.g + rd / 10,
		"FanGraphs league formula": 0.5 * t.g + rd / fg_rpw,
		"league PythagenPat slope (used here)": 0.5 * t.g + rd / t.season.map(b.rpw),
		"team's own run environment (PythagenPat slope)": 0.5 * t.g + rd / (2 * team_env / team_env ** 0.287),
		"full PythagenPat (non-linear)": pythag_wins(t.rs, t.ra, t.g),
		"Pythagorean, exponent 1.83": pythag_wins(t.rs, t.ra, t.g, 1.83),
	}
	err = pd.DataFrame({k: (v - t.w) * per162 for k, v in conv.items()})
	rows = []
	for label, mask in (("train 1998-2014", t.season <= TRAIN_END), ("test 2015-2025 ex 2020", (t.season > TRAIN_END) & (t.season != 2020))):
		a = err[mask].to_numpy()
		idx = RNG.integers(0, len(a), (2000, len(a)))
		bs = np.sqrt((a[idx] ** 2).mean(axis=1))
		for j, c in enumerate(err.columns):
			rows.append({"seasons": label, "conversion": c, "rmse": round(rmse(a[:, j]), 3), "lo": round(float(np.percentile(bs[:, j], 2.5)), 3), "hi": round(float(np.percentile(bs[:, j], 97.5)), 3),
				"vs_fixed10": round(float(np.mean(bs[:, j] - bs[:, 0])), 3), "vs_fixed10_lo": round(float(np.percentile(bs[:, j] - bs[:, 0], 2.5)), 3), "vs_fixed10_hi": round(float(np.percentile(bs[:, j] - bs[:, 0], 97.5)), 3)})
	return pd.DataFrame(rows)


def main() -> None:
	b = Baselines()
	ps = pd.read_parquet(DATA / "player_season.parquet")
	t = team_war_tables(ps)
	# every team-season's totals, the published systems' included: kept with the raw data, not committed
	t.to_csv(DATA / "team_season_war.csv", index=False, float_format="%.2f")
	r1 = t1(t)
	for k, v in r1.items():
		if isinstance(v, pd.DataFrame):
			v.to_csv(RES / f"t1_team_reconstruction_{k}.csv")
			print("\nT1", k); print(v.to_string())
	(RES / "t1_calibration.json").write_text(json.dumps(r1["calibration"], indent="\t") + "\n")
	r2 = t2(ps, pd.read_parquet(DATA / "team_season.parquet"))
	for k in ("test_2016_2023", "train_2001_2014"):
		r2[k].to_csv(RES / f"t2_next_season_{k}.csv")
		print("\nT2", k); print(r2[k].to_string())
	(RES / "t2_settings.json").write_text(json.dumps({"ballast": r2["ballast"], "coefficients_const_pos_pit": r2["coefficients_const_pos_pit"]}, indent="\t") + "\n")
	print(json.dumps(r2["ballast"]))
	r6 = t6(t, b)
	r6.to_csv(RES / "t6_runs_to_wins.csv", index=False)
	print("\nT6"); print(r6.to_string())


if __name__ == "__main__":
	main()
