"""residual-team step 6: what is left after the tested theories, against the noise floor.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/accounting.py
Reads scratch/tsx.parquet (step 5). Writes results/accounting.json, results/mirror_2025_top_bottom5.csv.

 1) noise floor (a team's games resampled, 200 draws) of each layer before and after the mirror term
 2) where the calibration over-spread sits against a real-runs target (offence / defence / curve)
 3) persistence (year to year, franchise) before and after the mirror and after the style terms
 4) reverse-causation check for the stability candidates: first-81-games luck -> later roster churn
 5) our own leaderboard: the mirror term by team, 2025
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import lib

sys.path.insert(0, str(lib.AG / "war-v2"))
sys.path.insert(0, str(lib.AG / "target-principles"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402

KEY = lib.KEY
NB = 200


def slope_ci(q: np.ndarray, y: np.ndarray) -> list[float]:
	f = lambda i: float((q[i] * y[i]).sum() / (q[i] ** 2).sum())
	lo, hi = lib.boot_ci(f, len(q), 1000)
	return [round(f(np.arange(len(q))), 4), round(lo, 4), round(hi, 4)]


def r_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	ok = np.isfinite(x) & np.isfinite(y)
	x, y = x[ok], y[ok]
	lo, hi = lib.boot_ci(lambda i: np.corrcoef(x[i], y[i])[0, 1], len(x), 1000)
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(lo, 3), round(hi, 3), int(len(x))]


def floors(d: pd.DataFrame) -> dict:
	tg = pd.read_parquet(lib.SCR / "tg.parquet")
	lo = pd.read_parquet(lib.SCR / "leftover_game.parquet", columns=["gid", "team", "a_dp", "a_adv", "a_alone", "c_br_pa", "c_br_alone"])
	tg = tg.merge(lo, on=["gid", "team"], how="left", validate="one_to_one")
	tg = tg[tg.season != 2020].reset_index(drop=True)
	lg = tp.League(tg)
	base = d.set_index(KEY)[["conv"]]
	# league-season means per game of the mirror pieces (held fixed, like every league constant)
	for c in ("a_dp", "a_adv", "a_alone", "c_br_pa", "c_br_alone"):
		tg[c] = tg[c] - tg.groupby("season")[c].transform("mean")
	grp = tg.groupby(KEY, sort=True).indices
	rng = np.random.default_rng(lib.SEED)
	names = ["R1x", "R10", "R2", "L2o", "L2d", "R1x_m", "R10_m", "R2_m", "L2d_m", "L2o_own", "R1x_dp", "m_all"]
	acc = {n: [] for n in names}
	for _ in range(NB):
		idx = np.concatenate([rng.choice(ix, len(ix)) for ix in grp.values()])
		t = tg.iloc[idx]
		T = tp.targets(t, lg, KEY)
		w = t.groupby(KEY)[["war", "a_dp", "a_adv", "a_alone", "c_br_pa", "c_br_alone"]].sum()
		o = T.join(w).join(base)
		pred = (0.5 - v2.REP_WINPCT) * 162 + o.war * 162 / o.g
		k = o.conv * 162 / o.g
		m_dp, m_rest = -k * o.a_dp, -k * (o.a_adv + o.a_alone)
		m = m_dp + m_rest
		vals = {"R1x": o.N2x - pred, "R10": o.N0 - pred, "R2": o.real - pred, "L2o": o.L2o, "L2d": o.L2d, "m_all": m}
		vals.update({"R1x_m": vals["R1x"] - m, "R10_m": vals["R10"] - m, "R2_m": vals["R2"] - m, "L2d_m": o.L2d - m_rest, "L2o_own": o.L2o - k * (o.c_br_pa + o.c_br_alone), "R1x_dp": vals["R1x"] - m_dp})
		for n in names:
			acc[n].append(vals[n].to_numpy())
	fl = {n: float(np.sqrt(np.mean(np.vstack(acc[n]).var(axis=0, ddof=1)))) for n in names}
	dd = d[d.ok]
	obs = {"R1x": dd.R1x, "R10": dd.R10, "R2": dd.R2, "L2o": dd.L2o, "L2d": dd.L2d, "m_all": dd.m_all, "R1x_m": dd.R1x - dd.m_all, "R10_m": dd.R10 - dd.m_all, "R2_m": dd.R2 - dd.m_all,
		"L2d_m": dd.L2d - dd.m_adv - dd.m_alone, "L2o_own": dd.L2o - dd.own_left, "R1x_dp": dd.R1x - dd.m_dp}
	out = {}
	for n in names:
		sd = float(obs[n].std())
		st = max(sd ** 2 - fl[n] ** 2, 0.0)
		out[n] = {"sd": round(sd, 3), "noise_floor_sd": round(fl[n], 3), "noise_share_of_variance": round(min(1.0, fl[n] ** 2 / sd ** 2), 3), "structured_sd (beyond the floor)": round(float(np.sqrt(st)), 3)}
	return out


def churn_check(d: pd.DataFrame) -> dict:
	"""Does bad luck come BEFORE roster churn? First-81-games residual against the share of later
	playing time given to players who had not yet appeared for the team. (A causal-order check on a
	team descriptor; not an attribution test.)"""
	tg = pd.read_parquet(lib.SCR / "tg.parquet")
	tg = tg[tg.season != 2020]
	tg["late"] = (tg.gnum > 81).astype(int)
	lg = tp.League(tg)
	T = tp.targets(tg, lg, KEY + ["late"])
	w = tg.groupby(KEY + ["late"]).war.sum()
	T["pred"] = (0.5 - v2.REP_WINPCT) * 162 + w * 162 / T.g
	T["R2"], T["L1h"], T["q"] = T.real - T.pred, T.real - T.P0, T.pred - 81
	gn = tg[["gid", "team", "gnum"]]
	vol = []
	for name, col in (("bat", "pa"), ("pit", "bf")):
		r = pd.read_parquet(lib.AG / "war-v2" / "scratch" / f"rows_{name}.parquet", columns=["season", "gid", "team", "player", col]).rename(columns={col: "vol"})
		vol.append(r[r.season != 2020])
	r = pd.concat(vol, ignore_index=True).merge(gn, on=["gid", "team"])
	r["first"] = r.groupby(["season", "team", "player"]).gnum.transform("min")
	late = r[r.gnum > 81]
	churn = (late.vol * (late["first"] > 81)).groupby([late.season, late.team]).sum() / late.groupby(KEY).vol.sum()
	a = T.xs(0, level="late").join(T.xs(1, level="late"), lsuffix="_1", rsuffix="_2").join(churn.rename("churn"))
	a = a.reset_index()
	dm = lambda c: (a[c] - a.groupby("season")[c].transform("mean")).to_numpy(dtype=float)
	out = {}
	for era, m in (("1998-2014", (a.season <= 2014).to_numpy()), ("2015-2025", (a.season >= 2015).to_numpy())):
		q1, q2 = dm("q_1")[m], dm("q_2")[m]
		ch = dm("churn")[m]
		f1 = lambda i: lib.pcorr(dm("R2_1")[m][i], ch[i], q1[i][:, None])
		f2 = lambda i: lib.pcorr(dm("R2_2")[m][i], ch[i], q2[i][:, None])
		f3 = lambda i: lib.pcorr(dm("real_1")[m][i], ch[i])
		n = int(m.sum())
		al = np.arange(n)
		out[era] = {"n": n, "first-half residual (actual - credited) vs later churn, quality held [r, lo, hi]": [round(f1(al), 3)] + [round(v, 3) for v in lib.boot_ci(f1, n, 1000)],
			"second-half residual vs churn in those same games, quality held": [round(f2(al), 3)] + [round(v, 3) for v in lib.boot_ci(f2, n, 1000)],
			"first-half actual wins vs later churn (sellers churn)": [round(f3(al), 3)] + [round(v, 3) for v in lib.boot_ci(f3, n, 1000)]}
	out["mean share of late playing time by players new to the team after game 81"] = round(float(a.churn.mean()), 3)
	return out


def main() -> None:
	d = pd.read_parquet(lib.SCR / "tsx.parquet")
	fit, conf = lib.fit_mask(d), lib.confirm_mask(d)
	out: dict = {}
	out["1_noise_floor_before_and_after (suffix _m = mirror added; L2o_own = offence sequencing layer minus own advancement leftover; R1x_dp = double-play mirror only)"] = floors(d)
	# 2) over-spread against real runs
	rs0, ra0 = d.rs / d.adj_o / d.g, d.ra / d.adj_d / d.g
	mo = (rs0 * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	md = (ra0 * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	d["C0"] = d.N0 - (81 + d.conv * 162 * (rs0 - ra0))
	d["G0_off"] = d.conv * 162 * ((rs0 - mo) - d.off / d.g)
	d["G0_def"] = d.conv * 162 * (-(ra0 - md) - (d.pit + d.fld) / d.g)
	cal = {}
	for era, m in (("1998-2014", fit), ("2015-2025", conf)):
		q = d.loc[m, "q"].to_numpy()
		cal[era] = {c: slope_ci(q, d.loc[m, c].to_numpy()) for c in ("R2", "L1", "Lctx0", "R10", "C0", "G0_off", "G0_def")}
		cal[era]["R10 after mirror"] = slope_ci(q, (d.loc[m, "R10"] - d.loc[m, "m_all"]).to_numpy())
		cal[era]["G0_def after mirror"] = slope_ci(q, (d.loc[m, "G0_def"] - d.loc[m, "m_all"]).to_numpy())
		# the same slopes with quality measured by the TARGET (N0-81), to show how much is regression dilution
		q0 = (d.loc[m, "N0"] - 81).to_numpy()
		cal[era]["slope of (pred - 81) on (N0 - 81)  [1 = no over-spread; errors in pred alone pull slope-on-pred below 1]"] = slope_ci(q0, q)
		cal[era]["corr(pred, N0)"] = round(float(np.corrcoef(q, q0)[0, 1]), 4)
		cal[era]["sd pred, sd N0, sd real"] = [round(float(np.std(q)), 2), round(float(np.std(q0)), 2), round(float(d.loc[m, "real"].std()), 2)]
	out["2_calibration: slope of each piece on (pred - 81); R2 = L1 + Lctx0 + R10; R10 = C0 + G0_off + G0_def (+ small)"] = cal
	# 3) persistence
	style = ["k_bat", "air_bat", "hr_bat", "bb_bat", "gdp_bat", "sb_att", "k_pit", "air_pit", "hr_pit", "bb_pit", "gdp_pit", "xinn_share"]
	grp = d.season.astype(str) + "_" + d.al.astype(int).astype(str)
	X = np.column_stack([np.ones(len(d))] + [(d[c] - d[c].groupby(grp).transform("mean")).to_numpy(dtype=float) for c in style])
	y = (d.R1x - d.m_all).to_numpy()
	b, *_ = np.linalg.lstsq(X[fit], y[fit], rcond=None)
	d["R1x_ms"] = y - X @ b  # after mirror and style (style coefficients from the fit era only)
	d["R1x_m"], d["R10_m"], d["R2_m"] = d.R1x - d.m_all, d.R10 - d.m_all, d.R2 - d.m_all
	cols = ["R1x", "R1x_m", "R1x_ms", "R10", "R10_m", "R2", "R2_m", "m_all"]
	nxt = d[["season", "fr"] + cols].copy()
	nxt["season"] -= 1
	yy = d[d.ok].merge(nxt, on=["season", "fr"], suffixes=("", "_n"))
	yy = yy[~yy.season.isin([2019, 2020])]
	out["3_year_to_year_r [r, lo, hi, n]"] = {c: {"all": r_ci(yy[c].to_numpy(), yy[c + "_n"].to_numpy()), "2015-2025 pairs": r_ci(yy.loc[yy.season >= 2015, c].to_numpy(), yy.loc[yy.season >= 2015, c + "_n"].to_numpy())} for c in cols}
	rng = np.random.default_rng(lib.SEED)
	dv = d[d.ok]
	fr = {}
	for c in ("R1x", "R1x_m", "R1x_ms", "R10", "R10_m", "R2", "R2_m"):
		yv = dv[c].to_numpy()
		eta = lambda v: float(pd.Series(v).groupby(dv.fr.to_numpy()).transform("mean").var() / v.var())
		null = np.array([eta(rng.permutation(yv)) for _ in range(500)])
		fr[c] = {"between_franchise_share": round(eta(yv), 3), "null_mean": round(float(null.mean()), 3), "null_p95": round(float(np.percentile(null, 95)), 3)}
	out["3_franchise_share_of_variance"] = fr
	# 4) reverse causation
	out["4_stability_reverse_causation"] = churn_check(d)
	# 5) leaderboard (our own stat): the uncredited defence mirror, runs, 2025
	t = d[d.season == 2025].assign(dp_runs=lambda x: x.m_dp / (x.conv * 162 / x.g), adv_runs=lambda x: (x.m_adv + x.m_alone) / (x.conv * 162 / x.g)).assign(total_runs=lambda x: x.dp_runs + x.adv_runs)
	t = t.sort_values("total_runs", ascending=False)[["team", "dp_runs", "adv_runs", "total_runs"]].round(1)
	pd.concat([t.head(5), t.tail(5)]).to_csv(lib.RES / "mirror_2025_top_bottom5.csv", index=False)
	out["5_mirror_2025_top5_bottom5 (runs a team's defence saved on double plays and runner advancement, credited to nobody)"] = pd.concat([t.head(5), t.tail(5)]).to_dict("records")
	(lib.RES / "accounting.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
