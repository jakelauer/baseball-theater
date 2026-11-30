"""by-quality, stage 4b: how much of the quality pattern do known causes explain, and what is left.

Quality pattern = how residual A (actual wins - predicted wins) changes with the system's own
predicted wins: (i) the slope per predicted win, (ii) the top-decile mean, (iii) top minus bottom
decile. Fit era 1998-2014 (510 team-seasons), confirm era 2015-2025 without 2020 (300).

Part A, the ladder from v1 to v2 (each step's team-total change):
  v1 -> + double plays booked once (b0) -> + replacement wins per team-game (a2) -> + half-inning
  baseline (a1: good teams pitch more half innings than they bat, mostly the home ninth not batted) = v2.
Part B, on v2, one known cause removed at a time, then all together:
  garbage time  credited runs scored and allowed while the game was decided (batting side's win
                expectancy >= .95 or <= .05 before the play) are taken out of the team's credit,
                at v2's own wins per run (actual runs used as a proxy for credited runs there)
  pos. players pitching  same, for runs off position players pitching
  curvature     Pythagorean curvature: v2 converts runs to wins on a straight line; PythagenPat
                gives fewer wins per run far from .500. Added: PythagenPat wins on v2's own runs
                scored/allowed equivalents minus its straight-line tangent at the team's own run total
  team run env  PythagenPat's wins per run depend on the team's own runs per game (high-scoring games
                need more runs per win); v2 uses the league's
  drift         r2-drift's results-free season shape factor on runs per win (r2-drift/results/war_conv.json)
  schedule      v2 without the schedule term (actual wins are not schedule-neutral)
Part C, theories for what is left (game-level, v2 WAR per team-game from games.py):
  T1 the one-win cap per game (concave win value in run margin): a team's residual split by game margin;
     a team trait "excess margin" (signed runs beyond a 4-run margin, per game, summed), fitted on
     1998-2014 and applied to 2015-2025
  T2 late season and the deadline: residual by month for the top and bottom deciles; whether the
     deadline-contender and buyer effects survive in games after 31 July only (selection test)
  T3 bullpen leverage deployment: per plate appearance, (leverage index - 1) x the pitcher's season
     credited run-prevention rate per batter faced, summed per team, centred on the league-season mean

Intervals: 1,000 bootstrap draws over team-seasons, seed 20261130.
Writes results/causes.json, results/causes_table.csv, results/margin_split.csv, results/month_split.csv.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/by-quality/causes.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

from quality import dec_means, slope

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(20261130)
NB = 1000
REP_WINPCT = 1000.0 / 4860.0
KS: list[float] = []


def pattern(pred: np.ndarray, real: np.ndarray, boot: bool = True) -> dict:
	r = real - pred
	dm = dec_means(pred, r)
	out = {"slope": slope(pred, r), "top_decile": float(dm[-1]), "bottom_decile": float(dm[0]), "top_minus_bottom": float(dm[-1] - dm[0]), "rms": float(np.sqrt(np.mean(r ** 2)))}
	if boot:
		n = len(r)
		S, T, TB = [], [], []
		for _ in range(NB):
			i = RNG.integers(0, n, n)
			d = dec_means(pred[i], r[i])
			S.append(slope(pred[i], r[i]))
			T.append(d[-1])
			TB.append(d[-1] - d[0])
		for k, a in (("slope", S), ("top_decile", T), ("top_minus_bottom", TB)):
			out[k + "_ci"] = [round(float(np.percentile(a, 2.5)), 3), round(float(np.percentile(a, 97.5)), 3)]
	return out


def paired_slope_change(p0: np.ndarray, p1: np.ndarray, real: np.ndarray) -> list[float]:
	"""Change in quality slope from p0 to p1, with a paired bootstrap interval."""
	n = len(real)
	d0 = slope(p1, real - p1) - slope(p0, real - p0)
	D = []
	for _ in range(NB):
		i = RNG.integers(0, n, n)
		D.append(slope(p1[i], real[i] - p1[i]) - slope(p0[i], real[i] - p0[i]))
	return [round(d0, 4), round(float(np.percentile(D, 2.5)), 4), round(float(np.percentile(D, 97.5)), 4)]


def refit(pred: np.ndarray, base0: np.ndarray, real: np.ndarray, fit: np.ndarray) -> np.ndarray:
	"""Rescale the wins-above-average part of a prediction by one constant fitted on the fit era."""
	w = pred - base0
	k = float((w[fit] * (real - base0)[fit]).sum() / (w[fit] ** 2).sum())
	KS.append(round(k, 4))
	return base0 + k * w


def pyth_wp(rs, ra, g):
	x = ((rs + ra) / g) ** 0.287
	return rs ** x / (rs ** x + ra ** x)


def main() -> None:
	t = pd.read_parquet(HERE / "scratch" / "teams.parquet")
	ax = pd.read_parquet(HERE / "scratch" / "axes.parquet")
	t = t.merge(ax, on=["season", "team"])
	s = t.season.to_numpy()
	eras = {"1998-2014": s <= 2014, "2015-2025 ex 2020": (s >= 2015) & (s != 2020)}
	g = t.g.to_numpy()
	k162 = 162.0 / g
	real = t.real.to_numpy()
	conv = 1.0 / t.c_struct.to_numpy()
	v2p = t.v2.to_numpy()
	# ---- Part B adjustments (wins per 162 to ADD to v2's prediction)
	adj = {}
	adj["garbage time"] = -(t.g_rs_dec - t.g_ra_dec).to_numpy() * conv * k162
	adj["position players pitching"] = -(t.g_rs_ppp - t.g_ra_ppp).to_numpy() * conv * k162
	lgR = (t.groupby("season").g_rs.transform("sum") / t.groupby("season").g.transform("sum")).to_numpy()
	RS = lgR * g + t.v2c_off.to_numpy() + t.v2c_posadj.to_numpy()
	RA = lgR * g - (t.v2c_pit + t.v2c_fld).to_numpy()
	M = (RS + RA) / 2
	x_t = ((RS + RA) / g) ** 0.287
	lin_team = 162 * (0.5 + (RS - RA) * x_t / (4 * M))
	x_l = (2 * lgR) ** 0.287
	lin_lg = 162 * (0.5 + (RS - RA) * x_l / (4 * lgR * g))
	adj["Pythagorean curvature"] = 162 * pyth_wp(RS, RA, g) - lin_team
	adj["team run environment"] = lin_team - lin_lg
	sf = json.loads((AG / "r2-drift" / "results" / "war_conv.json").read_text())["shape_factor"]
	f = t.season.astype(str).map(sf).fillna(1.0).to_numpy()
	adj["drift (season shape factor)"] = (f - 1.0) * t.v2c_waa.to_numpy() * k162
	adj["schedule term off"] = t["v2 no schedule term"].to_numpy() - v2p
	base0 = 81.0 - REP_WINPCT * 162 + t.v2c_rep.to_numpy() * k162  # replacement team + replacement wins handed out
	res = {"Part A ladder": {}, "Part B one at a time": {}, "Part B refitted": {}, "Part B cumulative": {}, "adjustment sizes (SD, wins/162)": {}}
	rows = []
	ladder = [("v1", t.v1.to_numpy()), ("+ double plays once (b0)", t["v2 a1 and a2 off"].to_numpy()), ("+ replacement per team-game (a2)", t["v2 runs-to-wins as v1 (a1 off)"].to_numpy()), ("+ half-inning baseline (a1) = v2", v2p)]
	for en, m in eras.items():
		prev = None
		for name, p in ladder:
			pt = pattern(p[m], real[m])
			pt["slope change vs step before"] = None if prev is None else paired_slope_change(prev[m], p[m], real[m])
			res["Part A ladder"][f"{name} | {en}"] = pt
			rows.append({"part": "A", "variant": name, "era": en, **{k: v for k, v in pt.items() if not isinstance(v, list)}})
			prev = p
		base = pattern(v2p[m], real[m])
		for name, a in adj.items():
			res["adjustment sizes (SD, wins/162)"][f"{name} | {en}"] = round(float(np.std(a[m])), 3)
			p = v2p + a
			pt = pattern(p[m], real[m])
			pt["slope change vs v2"] = paired_slope_change(v2p[m], p[m], real[m])
			pt["share of v2's slope removed"] = round(1 - pt["slope"] / base["slope"], 3) if abs(base["slope"]) > 1e-9 else None
			pt["corr of adjustment with v2 pred"] = round(float(np.corrcoef(a[m], v2p[m])[0, 1]), 3)
			res["Part B one at a time"][f"{name} | {en}"] = pt
			rows.append({"part": "B single", "variant": name, "era": en, **{k: v for k, v in pt.items() if not isinstance(v, list)}})
		# the same with runs per win refitted on 1998-2014 real wins (one constant per variant): removing
		# runs changes how many runs a win costs, so a cause must not be judged at the old price
		basefit = refit(v2p, base0, real, eras["1998-2014"])
		res["Part B refitted"][f"v2 itself, runs per win refitted | {en}"] = pattern(basefit[m], real[m])
		rows.append({"part": "B refitted", "variant": "v2 itself (refitted)", "era": en, **{k: v for k, v in res["Part B refitted"][f"v2 itself, runs per win refitted | {en}"].items() if not isinstance(v, list)}})
		for name, a in adj.items():
			p = refit(v2p + a, base0, real, eras["1998-2014"])
			pt = pattern(p[m], real[m])
			pt["slope change vs v2 refitted"] = paired_slope_change(basefit[m], p[m], real[m])
			res["Part B refitted"][f"{name} | {en}"] = pt
			rows.append({"part": "B refitted", "variant": name, "era": en, **{k: v for k, v in pt.items() if not isinstance(v, list)}})
		cum = v2p.copy()
		for name in ["garbage time", "Pythagorean curvature", "team run environment", "drift (season shape factor)", "schedule term off"]:
			cum = cum + adj[name]
			cf = refit(cum, base0, real, eras["1998-2014"])
			pt = pattern(cf[m], real[m])
			pt["slope change vs v2 refitted"] = paired_slope_change(basefit[m], cf[m], real[m])
			res["Part B cumulative"][f"+ {name} (refitted) | {en}"] = pt
			rows.append({"part": "B cumulative refitted", "variant": "+ " + name, "era": en, **{k: v for k, v in pt.items() if not isinstance(v, list)}})
		t.loc[m, "cum_pred"] = cf[m]
	t["cum_pred"] = t.cum_pred.astype(float)
	# B-R and FanGraphs: do the same team-level causes move their pattern too? (garbage time, curvature)
	for sysn in ["B-R published", "FanGraphs second-hand"]:
		p0 = t[sysn].to_numpy()
		for en, m in eras.items():
			mm = m & np.isfinite(p0)
			for name in ["garbage time", "Pythagorean curvature"]:
				res["Part B one at a time"][f"{sysn}: {name} | {en}"] = {"slope before": round(slope(p0[mm], real[mm] - p0[mm]), 4), "slope after": round(slope((p0 + adj[name])[mm], real[mm] - (p0 + adj[name])[mm]), 4),
					"change": paired_slope_change(p0[mm], (p0 + adj[name])[mm], real[mm])}

	# ---- Part C: game level
	gw = pd.read_parquet(HERE / "scratch" / "team_game_war.parquet")
	gw["pred_g"] = (0.5 - REP_WINPCT) + gw.war_v2
	gw["res_g"] = gw.win - gw.pred_g
	gw["margin"] = gw.rs - gw.ra
	gw = gw.merge(t[["season", "team", "v2", "g"]], on=["season", "team"])
	# decile of v2 prediction within era
	t["era"] = np.where(s <= 2014, "1998-2014", np.where(s == 2020, "2020", "2015-2025 ex 2020"))
	t["dec"] = t.groupby("era").v2.transform(lambda z: np.minimum((10 * (z.rank(method="first") - 1) / len(z)).astype(int), 9))
	gw = gw.merge(t[["season", "team", "era", "dec"]], on=["season", "team"])
	gw = gw[gw.era != "2020"]
	bucket = pd.cut(gw.margin, [-99, -5, -3, -1, 0.5, 2, 4, 99], labels=["L5+", "L3-4", "L1-2", "T", "W1-2", "W3-4", "W5+"])
	gw["bucket"] = bucket
	grp = np.where(gw.dec == 9, "top decile", np.where(gw.dec == 0, "bottom decile", "middle"))
	gw["grp"] = grp
	ms = gw.groupby(["era", "grp", "bucket"], observed=True).agg(games=("res_g", "size"), resid=("res_g", "sum"), credited=("pred_g", "sum"), won=("win", "sum"))
	nteam = gw.groupby(["era", "grp"]).apply(lambda d: d[["season", "team"]].drop_duplicates().shape[0])
	ms["resid_per_team_season"] = ms.resid / ms.index.droplevel(2).map(nteam).to_numpy()
	ms["credited_per_game"] = ms.credited / ms.games
	ms.round(3).to_csv(HERE / "results" / "margin_split.csv")
	res["T1 margin split (residual A per team-season, wins, by game margin)"] = {f"{a} | {b}": ms.xs((a, b))["resid_per_team_season"].round(2).to_dict() for a in ms.index.levels[0] for b in ["top decile", "middle", "bottom decile"] if (a, b) in ms.index.droplevel(2)}
	# T1 team trait: signed runs beyond a 4-run margin per game
	gw["excess"] = np.sign(gw.margin) * np.maximum(np.abs(gw.margin) - 4, 0)
	ex = gw.groupby(["season", "team"]).excess.sum()
	t["excess"] = ex.reindex(pd.MultiIndex.from_frame(t[["season", "team"]])).to_numpy()
	tr = {}
	mf, mt = eras["1998-2014"], eras["2015-2025 ex 2020"]
	for name, base in (("v2", v2p), ("v2 after known causes", t.cum_pred.to_numpy())):
		r = real - base
		xe = t.excess.to_numpy() * conv * k162  # credited wins (at v2's price) carried by excess margin
		X = np.column_stack([np.ones(mf.sum()), xe[mf]])
		beta = np.linalg.lstsq(X, r[mf], rcond=None)[0]
		adjx = beta[1] * xe  # the fitted part of excess-margin credit that real wins do not pay (beta < 0)
		p = base + adjx
		beta = [None, beta[0], beta[1]]
		tr[name] = {"coef on excess-margin credit (fit 1998-2014; -1 = worth nothing)": round(float(beta[2]), 3),
			"corr(excess credit, pred) fit / test": [round(float(np.corrcoef(t.excess.to_numpy()[mf], base[mf])[0, 1]), 3), round(float(np.corrcoef(t.excess.to_numpy()[mt], base[mt])[0, 1]), 3)],
			"test era pattern before": pattern(base[mt], real[mt]), "test era pattern after": pattern(p[mt], real[mt]),
			"test era slope change": paired_slope_change(base[mt], p[mt], real[mt]),
			"test era RMS before/after": [round(float(np.sqrt(np.mean((real - base)[mt] ** 2))), 3), round(float(np.sqrt(np.mean((real - p)[mt] ** 2))), 3)]}
		# odd/even reliability of the trait (is excess margin a repeatable team trait or luck?)
	gw["odd"] = gw.groupby(["season", "team"]).cumcount() % 2
	oe = gw.groupby(["season", "team", "odd"]).excess.sum().unstack()
	tr["odd/even game reliability of excess margin (r)"] = round(float(np.corrcoef(oe[0], oe[1])[0, 1]), 3)
	oe2 = gw.groupby(["season", "team", "odd"]).margin.sum().unstack()
	tr["odd/even game reliability of run margin itself (r)"] = round(float(np.corrcoef(oe2[0], oe2[1])[0, 1]), 3)
	res["T1 excess-margin trait"] = tr
	# T2 by month and post-deadline
	gw["month"] = (gw.date.astype(int) // 100) % 100
	gw["month"] = gw.month.clip(4, 9)
	mo = gw.groupby(["era", "grp", "month"]).agg(games=("res_g", "size"), resid=("res_g", "sum"))
	mo["resid_per_team_season"] = mo.resid / mo.index.droplevel(2).map(nteam).to_numpy()
	mo["resid_per_162"] = mo.resid / mo.games * 162
	mo.round(3).to_csv(HERE / "results" / "month_split.csv")
	res["T2 residual per 162 games by month"] = {f"{a} | {b}": mo.xs((a, b))["resid_per_162"].round(2).to_dict() for a in mo.index.levels[0] for b in ["top decile", "middle", "bottom decile"] if (a, b) in mo.index.droplevel(2)}
	post = gw[(gw.date.astype(int) % 10000) > 731].groupby(["season", "team"]).agg(r_post=("res_g", "sum"), p_post=("pred_g", "sum"), n_post=("res_g", "size"))
	pre = gw[(gw.date.astype(int) % 10000) <= 731].groupby(["season", "team"]).agg(r_pre=("res_g", "sum"), p_pre=("pred_g", "sum"), n_pre=("res_g", "size"))
	t2 = t.join(post, on=["season", "team"]).join(pre, on=["season", "team"])
	sel = {}
	for en, m in eras.items():
		d = t2[m]
		for axn in ["contender", "buyer"]:
			out = {}
			for part in ("pre", "post"):
				r = (d[f"r_{part}"] / d[f"n_{part}"] * 162).to_numpy()
				pr = (d[f"p_{part}"] / d[f"n_{part}"] * 162).to_numpy()
				pc = pr - pr.mean()
				rr = r - pc * (pc * (r - r.mean())).sum() / (pc * pc).sum()
				if axn == "contender":
					grp_ = d.contender.to_numpy() == 1
				else:
					grp_ = d.buyer.rank(pct=True).to_numpy() > 2 / 3
				lo_ = d.buyer.rank(pct=True).to_numpy() <= 1 / 3 if axn == "buyer" else ~grp_
				diff = rr[grp_].mean() - rr[lo_].mean()
				B = []
				n = len(rr)
				for _ in range(NB):
					i = RNG.integers(0, n, n)
					gi, li = grp_[i], lo_[i]
					B.append(rr[i][gi].mean() - rr[i][li].mean())
				out[f"{part}-deadline residual A per 162, quality removed: top group minus bottom"] = [round(float(diff), 2), round(float(np.percentile(B, 2.5)), 2), round(float(np.percentile(B, 97.5)), 2)]
			sel[f"{axn} | {en}"] = out
	res["T2 deadline selection test"] = sel
	# T1b results-free version (no wins or losses used): the team's run dispersion. Lumpy scoring wastes
	# runs; lumpy allowing saves wins. Trait = (pred - 81) x (dispersion of runs scored + of runs allowed,
	# variance / mean per game, minus the season's league mean); fitted on 1998-2014, applied to 2015-2025
	dsp = gw.groupby(["season", "team"]).agg(vs=("rs", "var"), ms=("rs", "mean"), va=("ra", "var"), ma=("ra", "mean"))
	dsp["disp"] = dsp.vs / dsp.ms + dsp.va / dsp.ma
	dsp["disp"] = dsp.disp - dsp.groupby(level=0).disp.transform("mean")
	t["disp"] = dsp.disp.reindex(pd.MultiIndex.from_frame(t[["season", "team"]])).to_numpy()
	tb = {}
	for name, base in (("v2", v2p), ("v2 after known causes (refitted)", t.cum_pred.to_numpy())):
		r = real - base
		xd = (base - 81) * t.disp.to_numpy()
		X = np.column_stack([np.ones(mf.sum()), xd[mf]])
		beta = np.linalg.lstsq(X, r[mf], rcond=None)[0]
		p = base + beta[1] * xd
		tb[name] = {"coef (fit 1998-2014)": round(float(beta[1]), 4), "test era pattern before": pattern(base[mt], real[mt]), "test era pattern after": pattern(p[mt], real[mt]),
			"test era slope change": paired_slope_change(base[mt], p[mt], real[mt]), "test era RMS before/after": [round(float(np.sqrt(np.mean((real - base)[mt] ** 2))), 3), round(float(np.sqrt(np.mean((real - p)[mt] ** 2))), 3)]}
	oe3 = gw.groupby(["season", "team", "odd"]).agg(vs=("rs", "var"), ms=("rs", "mean"), va=("ra", "var"), ma=("ra", "mean"))
	oe3 = (oe3.vs / oe3.ms + oe3.va / oe3.ma).unstack()
	tb["odd/even game reliability of dispersion (r)"] = round(float(np.corrcoef(oe3[0], oe3[1])[0, 1]), 3)
	res["T1b run-dispersion trait (results-free)"] = tb
	# T3 bullpen leverage deployment, results-free of the play itself: for every plate appearance a team's
	# pitcher faces, (leverage - 1) x that pitcher's season run-prevention rate per batter faced (v2 credit,
	# pitching only, this stint). Sums to the runs a manager gains by putting better pitchers in bigger spots.
	pl = pd.read_parquet(HERE / "scratch" / "players_v2.parquet", columns=["season", "team", "player", "pit"])
	lv = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=["pitteam", "pitcher", "li", "pa"])
		e = e[(e.pa == 1) & np.isfinite(e.li)]
		bf = e.groupby(["pitteam", "pitcher"]).size().rename("bf")
		lsum = (e.li - 1.0).groupby([e.pitteam, e.pitcher]).sum().rename("lsum")
		d = pd.concat([bf, lsum], axis=1).reset_index().rename(columns={"pitteam": "team", "pitcher": "player"})
		d["season"] = y
		lv.append(d)
	lv = pd.concat(lv, ignore_index=True).merge(pl, on=["season", "team", "player"], how="left")
	lv["rate"] = lv.pit.fillna(0.0) / lv.bf
	lv["dep"] = lv.lsum * lv.rate
	dep = lv.groupby(["season", "team"]).dep.sum()
	t["deploy"] = dep.reindex(pd.MultiIndex.from_frame(t[["season", "team"]])).to_numpy() * conv * k162
	# centred on the season's league mean: the league-average deployment is already inside every
	# conserving baseline, so only a team's deployment above or below its league's counts
	t["deploy"] = t.deploy - t.groupby("season").deploy.transform("mean")
	o3 = {"SD of deployment term (wins/162)": round(float(np.std(t.deploy)), 3), "mean (wins/162)": round(float(np.mean(t.deploy)), 3)}
	for en, m in eras.items():
		r = real - v2p
		dd = t.deploy.to_numpy()
		pc = v2p[m] - v2p[m].mean()
		rq = r[m] - pc * (pc * (r[m] - r[m].mean())).sum() / (pc * pc).sum()
		o3[f"corr(deployment, residual A) | {en}"] = round(float(np.corrcoef(dd[m], r[m])[0, 1]), 3)
		o3[f"corr(deployment, residual A with quality removed) | {en}"] = round(float(np.corrcoef(dd[m], rq)[0, 1]), 3)
		o3[f"corr(deployment, v2 pred) | {en}"] = round(float(np.corrcoef(dd[m], v2p[m])[0, 1]), 3)
		X = np.column_stack([np.ones(m.sum()), dd[m]])
		o3[f"coef of residual A on deployment (1 = worth face value) | {en}"] = round(float(np.linalg.lstsq(X, r[m], rcond=None)[0][1]), 3)
		o3[f"pattern if deployment added at face value | {en}"] = pattern((v2p + dd)[m], real[m])
		o3[f"slope change if added | {en}"] = paired_slope_change(v2p[m], (v2p + dd)[m], real[m])
		o3[f"RMS of residual A before / after adding at face value | {en}"] = [round(float(np.sqrt(np.mean(r[m] ** 2))), 3), round(float(np.sqrt(np.mean((r[m] - dd[m]) ** 2))), 3)]
		n = int(m.sum())
		B = []
		for _ in range(NB):
			i = RNG.integers(0, n, n)
			B.append(np.corrcoef(dd[m][i], r[m][i])[0, 1] ** 2)
		o3[f"share of residual A variance explained (r^2) [ci] | {en}"] = [round(float(np.corrcoef(dd[m], r[m])[0, 1] ** 2), 3), round(float(np.percentile(B, 2.5)), 3), round(float(np.percentile(B, 97.5)), 3)]
		for sysn in ["B-R published", "FanGraphs second-hand"]:
			ps = t[sysn].to_numpy()
			mm = m & np.isfinite(ps)
			o3[f"corr(deployment, {sysn} residual A) | {en}"] = round(float(np.corrcoef(dd[mm], (real - ps)[mm])[0, 1]), 3)
	tt = t[["season", "team", "deploy"]].set_index(["season", "team"]).deploy
	prev = tt.copy()
	prev.index = pd.MultiIndex.from_arrays([prev.index.get_level_values(0) + 1, prev.index.get_level_values(1)])
	j = pd.concat([tt, prev.rename("prev")], axis=1).dropna()
	o3["year-to-year r (same franchise code)"] = round(float(np.corrcoef(j.iloc[:, 0], j.prev)[0, 1]), 3)
	res["T3 bullpen leverage deployment"] = o3
	res["runs-per-win constants refitted (in order)"] = KS
	# B-R's quality tilt with its league tilt removed (league means of residual A subtracted within era)
	brq = {}
	for en, m in eras.items():
		ps = t["B-R published"].to_numpy()
		r = real - ps
		d = pd.DataFrame({"r": r[m], "lg": t.lg.to_numpy()[m]})
		rl = (d.r - d.groupby("lg").r.transform("mean")).to_numpy()
		brq[en] = {"slope raw": round(slope(ps[m], r[m]), 4), "slope with league means removed": round(slope(ps[m], rl), 4), "top decile raw": round(float(dec_means(ps[m], r[m])[-1]), 3), "top decile league removed": round(float(dec_means(ps[m], rl)[-1]), 3)}
	res["B-R quality tilt vs its league tilt"] = brq
	t[["season", "team", "deploy", "excess", "disp", "cum_pred"]].to_parquet(HERE / "scratch" / "theory_terms.parquet", index=False)
	pd.DataFrame(rows).round(4).to_csv(HERE / "results" / "causes_table.csv", index=False)
	(HERE / "results" / "causes.json").write_text(json.dumps(res, indent="\t", default=float) + "\n")
	pd.set_option("display.width", 250)
	print(pd.DataFrame(rows).round(3).to_string(index=False))
	print(json.dumps({k: res[k] for k in res if k.startswith("T")}, indent=1, default=float)[:12000])


if __name__ == "__main__":
	main()
