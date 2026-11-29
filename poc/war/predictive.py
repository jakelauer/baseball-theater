"""Stage 4: the predictive version, and the reliability of every component behind it.

The owner's goal for the headline number is prediction. A descriptive WAR counts every
kind of value at face value; a predictive one should count each kind only as far as it
carries over. So:

1. Reliability. For each component of a player's value -- strikeouts, walks, home runs,
   what happened on balls in play, reaching on errors, extra bases taken on errors, other
   baserunning, double plays, situational hitting, timing ("clutch"), fielding; and for
   pitchers strikeouts, walks, home runs, batted-ball type, ball-in-play results,
   sequencing, timing -- measure split-half and season-to-season correlation on held-out
   seasons. "Pressure" components are also compared with Statcast sprint speed.

2. Weights. On TRAINING seasons only (pairs ending by 2014), regress next season's
   sequencing-neutral value per plate appearance (per batter faced) on this season's
   component rates. The coefficient of a component is how many runs of next year's value
   one run of it this year foretells. Three nested versions show each group's marginal gain:
     A  classic components only
     B  A + the "pressure" split (reached-on-error and extra bases on errors on their own)
     C  B + situational hitting / sequencing and the timing (clutch) term
     D  B, with each component's weight also depending on the player's sample size

3. The predictive WAR: sum of weight x component (+ positional adjustment), converted to
   wins and replacement level exactly like the descriptive versions. Written to
   data/player_season_pred.parquet for evaluate_predict.py.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import DATA, RES, TRAIN_END, Baselines, build, load_kappa

TEST = [y for y in range(2015, 2026) if y != 2020]
RNG = np.random.default_rng(31)

BAT = {
	"strikeouts": "c_lw_k", "walks and hit-by-pitch": "c_lw_bb", "home runs": "c_lw_hr", "balls in play (hits and outs)": "c_lw_bipx",
	"reached on error (pressure)": "c_lw_roe", "double plays": "dp_raa", "extra bases on errors (pressure)": "c_br_err", "other baserunning": "br_oth",
	"situational hitting (RE24 minus neutral)": "sit", "timing / clutch": "clutch_runs", "fielding": "fld_full",
}
PIT = {
	"strikeouts": "c_pk_def", "walks and hit-by-pitch": "c_pbb_def", "home runs": "c_phr_def", "batted-ball type": "type_def_raa",
	"ball-in-play results": "bipres_lw_raa", "everything else (running game, other events)": "p_rest", "sequencing (RE24 minus neutral)": "seq", "timing / clutch": "clutch_runs",
}
BAT_SETS = {
	"A": [["c_lw_k"], ["c_lw_bb"], ["c_lw_hr"], ["c_lw_bipx", "c_lw_roe"], ["dp_raa"], ["c_br_err", "br_oth"], ["fld_full"]],
	"B": [["c_lw_k"], ["c_lw_bb"], ["c_lw_hr"], ["c_lw_bipx"], ["c_lw_roe"], ["dp_raa"], ["c_br_err"], ["br_oth"], ["fld_full"]],
	"C": [["c_lw_k"], ["c_lw_bb"], ["c_lw_hr"], ["c_lw_bipx"], ["c_lw_roe"], ["dp_raa"], ["c_br_err"], ["br_oth"], ["fld_full"], ["sit"], ["clutch_runs"]],
}
PIT_SETS = {
	"A": [["c_pk_def"], ["c_pbb_def"], ["c_phr_def"], ["type_def_raa"], ["bipres_lw_raa"], ["p_rest"]],
	"B": [["c_pk_def"], ["c_pbb_def"], ["c_phr_def"], ["type_def_raa"], ["bipres_lw_raa"], ["p_rest"]],
	"C": [["c_pk_def"], ["c_pbb_def"], ["c_phr_def"], ["type_def_raa"], ["bipres_lw_raa"], ["p_rest"], ["seq"], ["clutch_runs"]],
}


def derive(ps: pd.DataFrame, b: Baselines) -> pd.DataFrame:
	"""Add the derived component columns (all in runs above average)."""
	ps = ps.copy()
	rpw = ps.season.map(b.rpw)
	ps["br_oth"] = ps.br_raa - ps.c_br_err
	ps["sit"] = ps.bat_ctx_raa - ps.bat_lw_raa
	ps["bat_clutch_runs"] = ps.clutch_bat * rpw
	ps["pit_clutch_runs"] = ps.clutch_pit * rpw
	ps["p_rest"] = ps.lw_def_raa - ps.c_pk_def - ps.c_pbb_def - ps.c_phr_def - ps.type_def_raa - ps.bipres_lw_raa
	ps["seq"] = ps.pit_re - ps.lw_def_raa
	ps["bat_target"] = ps.off_lw + ps.fld_full
	return ps


def _col(c: str, side: str) -> str:
	return f"{side}_clutch_runs" if c == "clutch_runs" else c


def player_seasons(ps: pd.DataFrame, side: str) -> pd.DataFrame:
	comps = sorted({_col(c, side) for c in (BAT if side == "bat" else PIT).values()})
	extra = ["pa_np", "bat_target", "n_roe", "n_gb_nohit"] if side == "bat" else ["bf", "lw_def_raa", "outs"]
	return ps.groupby(["player", "season"])[comps + extra].sum().reset_index()


def reliability(b: Baselines, ps: pd.DataFrame) -> pd.DataFrame:
	"""Split-half and season-to-season correlation of each component's rate, held-out seasons."""
	g = b.g[b.g.season.isin(TEST)].reset_index(drop=True)
	h0, h1 = derive(build(b, set(g.gid[::2])), b), derive(build(b, set(g.gid[1::2])), b)
	rows = []
	for side, names, pt, min_half, min_full in (("bat", BAT, "pa_np", 200, 400), ("pit", PIT, "bf", 200, 400)):
		a, c = player_seasons(h0, side), player_seasons(h1, side)
		m = a.merge(c, on=["player", "season"], suffixes=("_a", "_b"))
		m = m[(m[pt + "_a"] >= min_half) & (m[pt + "_b"] >= min_half)]
		full = player_seasons(ps[ps.season.isin(TEST)], side)
		full = full[full[pt] >= min_full]
		y = full.merge(full.assign(season=full.season - 1), on=["player", "season"], suffixes=("", "_next"))
		y = y[(y.season + 1).isin(TEST)]
		for label, col in names.items():
			col = _col(col, side)
			r_half = float(np.corrcoef(m[col + "_a"] / m[pt + "_a"], m[col + "_b"] / m[pt + "_b"])[0, 1])
			r_year = float(np.corrcoef(y[col] / y[pt], y[col + "_next"] / y[pt + "_next"])[0, 1])
			sd = float((full[col] / full[pt] * (600 if side == "bat" else 750)).std())
			rows.append({"who": "hitters (400+ PA)" if side == "bat" else "pitchers (400+ batters faced)", "component": label, "sd_runs_per_season": round(sd, 1),
				"split_half_r": round(r_half, 3), "full_season_reliability": round(max(0.0, 2 * r_half / (1 + r_half)), 3), "season_to_season_r": round(r_year, 3), "n_half": len(m), "n_year_pairs": len(y)})
	return pd.DataFrame(rows)


def pressure(b: Baselines, ps: pd.DataFrame) -> dict:
	"""Is forcing errors a repeatable skill, and does it go with speed?"""
	d = ps[ps.season >= 1998].groupby(["player", "season"])[["n_roe", "n_gb_nohit", "c_lw_roe", "c_br_err", "br_oth", "pa_np"]].sum().reset_index()
	d = d[d.pa_np >= 350]
	d["roe_rate"] = d.n_roe / d.n_gb_nohit.clip(lower=1)
	d["br_err_rate"] = d.c_br_err / d.pa_np * 600
	d["br_oth_rate"] = d.br_oth / d.pa_np * 600
	y = d.merge(d.assign(season=d.season - 1), on=["player", "season"], suffixes=("", "_next"))
	out = {"season_to_season_r (350+ PA both, 1998-2025)": {"n": int(len(y)), "reached-on-error rate per grounder not a hit": round(float(np.corrcoef(y.roe_rate, y.roe_rate_next)[0, 1]), 3),
		"extra bases on errors, runs per 600 PA": round(float(np.corrcoef(y.br_err_rate, y.br_err_rate_next)[0, 1]), 3), "other baserunning, runs per 600 PA": round(float(np.corrcoef(y.br_oth_rate, y.br_oth_rate_next)[0, 1]), 3)}}
	# career-level: does it add up over a career? odd seasons against even seasons
	d["odd"] = d.season % 2
	car = d.groupby(["player", "odd"])[["n_roe", "n_gb_nohit", "c_br_err", "pa_np"]].sum().unstack()
	car = car[(car[("pa_np", 0)] >= 1200) & (car[("pa_np", 1)] >= 1200)]
	out["career odd-vs-even seasons r (1,200+ PA in each)"] = {"n": int(len(car)),
		"reached-on-error rate": round(float(np.corrcoef(car[("n_roe", 0)] / car[("n_gb_nohit", 0)], car[("n_roe", 1)] / car[("n_gb_nohit", 1)])[0, 1]), 3),
		"extra bases on errors per PA": round(float(np.corrcoef(car[("c_br_err", 0)] / car[("pa_np", 0)], car[("c_br_err", 1)] / car[("pa_np", 1)])[0, 1]), 3)}
	sp = []
	for f in sorted((DATA / "savant").glob("sprint_*.csv")):
		x = pd.read_csv(f)[["player_id", "sprint_speed", "bolts", "competitive_runs"]]
		x["season"] = int(f.stem.split("_")[1])
		sp.append(x)
	if sp:
		sp = pd.concat(sp)
		reg = sources.register().dropna(subset=["key_mlbam"])
		sp["player"] = sp.player_id.map(reg.set_index("key_mlbam").key_retro)
		sp["sprint_speed"] = pd.to_numeric(sp.sprint_speed, errors="coerce")
		m = d.merge(sp, on=["player", "season"]).dropna(subset=["sprint_speed"])
		out["correlation with Statcast sprint speed (350+ PA, 2016-2025)"] = {"n": int(len(m)), "reached-on-error rate": round(float(np.corrcoef(m.sprint_speed, m.roe_rate)[0, 1]), 3),
			"extra bases on errors": round(float(np.corrcoef(m.sprint_speed, m.br_err_rate)[0, 1]), 3), "other baserunning": round(float(np.corrcoef(m.sprint_speed, m.br_oth_rate)[0, 1]), 3)}
		car = m.groupby("player").agg(speed=("sprint_speed", "mean"), roe=("n_roe", "sum"), gb=("n_gb_nohit", "sum"), err=("c_br_err", "sum"), pa=("pa_np", "sum"))
		car = car[car.pa >= 1500]
		slope = np.polyfit(car.speed, car.roe / car.gb, 1)[0]
		out["career level (1,500+ PA, 2016-2025)"] = {"n": int(len(car)), "r speed vs reached-on-error rate": round(float(np.corrcoef(car.speed, car.roe / car.gb)[0, 1]), 3),
			"reached-on-error rate change per 1 ft/s of sprint speed": round(float(slope), 4), "r speed vs extra bases on errors": round(float(np.corrcoef(car.speed, car.err / car.pa)[0, 1]), 3)}
	out["size: SD across qualified hitter-seasons, runs per 600 PA"] = {"reached on error (batting)": round(float((d.c_lw_roe / d.pa_np * 600).std()), 2), "extra bases on errors": round(float(d.br_err_rate.std()), 2), "other baserunning": round(float(d.br_oth_rate.std()), 2)}
	return out


def fit_weights(ps: pd.DataFrame, side: str, groups: list[list[str]]) -> dict[str, float]:
	"""Training-season regression of next season's neutral value rate on this season's component rates."""
	d = player_seasons(ps[ps.season <= TRAIN_END], side)
	pt, target, floor = ("pa_np", "bat_target", 200) if side == "bat" else ("bf", "lw_def_raa", 200)
	m = d.merge(d.assign(season=d.season - 1), on=["player", "season"], suffixes=("", "_next"))
	m = m[(m[pt] >= floor) & (m[pt + "_next"] >= floor)]
	X = np.column_stack([sum(m[_col(c, side)] for c in grp) / m[pt] for grp in groups] + [np.ones(len(m))])
	y = (m[target + "_next"] / m[pt + "_next"]).to_numpy()
	w = np.sqrt(np.minimum(m[pt], m[pt + "_next"]).to_numpy())
	beta, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
	return {_col(c, side): float(beta[i]) for i, grp in enumerate(groups) for c in grp}


def fit_weights_by_sample(ps: pd.DataFrame, side: str, groups: list[list[str]]) -> dict[str, tuple[float, float]]:
	"""Version D: like fit_weights, but each component's weight also grows with how much
	the player played: weight x n / (n + k). A reliever's 40 innings of home-run luck should
	count for less than a starter's 200. For each component the ballast k is picked from a
	grid by a one-variable fit on training seasons, then all weights are fitted together."""
	d = player_seasons(ps[ps.season <= TRAIN_END], side)
	pt, target = ("pa_np", "bat_target") if side == "bat" else ("bf", "lw_def_raa")
	m = d.merge(d.assign(season=d.season - 1), on=["player", "season"], suffixes=("", "_next"))
	m = m[(m[pt] >= 30) & (m[pt + "_next"] >= 100)]
	y = (m[target + "_next"] / m[pt + "_next"]).to_numpy()
	w = np.sqrt(m[pt + "_next"].to_numpy())
	n = m[pt].to_numpy()
	ks, cols = [], []
	for grp in groups:
		rate = (sum(m[_col(c, side)] for c in grp) / m[pt]).to_numpy()
		best = None
		for k in (0, 50, 100, 200, 400, 800, 1600, 3200):
			x = rate * n / (n + k)
			r = abs(np.corrcoef(x * w, y * w)[0, 1])
			if best is None or r > best[0]:
				best = (r, k, x)
		ks.append(best[1]); cols.append(best[2])
	X = np.column_stack(cols + [np.ones(len(m))])
	beta, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
	return {_col(c, side): (float(beta[i]), float(ks[i])) for i, grp in enumerate(groups) for c in grp}


def main() -> None:
	b = Baselines()
	ps = derive(build(b), b)
	import sys
	if "skip-reliability" in sys.argv:
		rel = pd.read_csv(RES / "c1_component_reliability.csv")
	else:
		rel = reliability(b, ps)
	rel.to_csv(RES / "c1_component_reliability.csv", index=False)
	pd.set_option("display.width", 220)
	print(rel.to_string())
	pr = pressure(b, ps)
	(RES / "c2_pressure.json").write_text(json.dumps(pr, indent="\t") + "\n")
	print(json.dumps(pr, indent=1))

	kappa = load_kappa()
	rpw = ps.season.map(b.rpw)
	weights = {}
	for v in ("A", "B", "C"):
		wb, wp = fit_weights(ps, "bat", BAT_SETS[v]), fit_weights(ps, "pit", PIT_SETS[v])
		weights[v] = {"hitters": {k: round(x, 3) for k, x in wb.items()}, "pitchers": {k: round(x, 3) for k, x in wp.items()}}
		raa_pos = sum(wgt * ps[c] for c, wgt in wb.items()) + ps.posadj
		raa_pit = sum(wgt * ps[c] for c, wgt in wp.items())
		ps[f"war_pos_pred{v}"] = kappa * raa_pos / rpw + ps.rep_pos
		ps[f"war_pit_pred{v}"] = kappa * raa_pit / rpw + ps.rep_pit
		ps[f"war_pred{v}"] = ps[f"war_pos_pred{v}"] + ps[f"war_pit_pred{v}"]
	tot = ps.groupby(["player", "season"])[["pa_np", "bf"]].transform("sum")  # the player's whole season, not one team stint
	wb, wp = fit_weights_by_sample(ps, "bat", BAT_SETS["B"]), fit_weights_by_sample(ps, "pit", PIT_SETS["A"])
	weights["D"] = {"hitters (weight, ballast PA)": {k: [round(x[0], 3), x[1]] for k, x in wb.items()}, "pitchers (weight, ballast batters faced)": {k: [round(x[0], 3), x[1]] for k, x in wp.items()}}
	raa_pos = sum(wgt * ps[c] * tot.pa_np / (tot.pa_np + k) for c, (wgt, k) in wb.items()) + ps.posadj
	raa_pit = sum(wgt * ps[c] * tot.bf / (tot.bf + k) for c, (wgt, k) in wp.items())
	ps["war_pos_predD"] = kappa * raa_pos / rpw + ps.rep_pos
	ps["war_pit_predD"] = kappa * raa_pit / rpw + ps.rep_pit
	ps["war_predD"] = ps.war_pos_predD + ps.war_pit_predD
	(RES / "c3_predictive_weights.json").write_text(json.dumps(weights, indent="\t") + "\n")
	print(json.dumps(weights, indent=1))
	ps.to_parquet(DATA / "player_season_pred.parquet", index=False)


if __name__ == "__main__":
	main()
