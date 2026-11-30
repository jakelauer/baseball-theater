"""K1: complementarity in lineups, tested against REAL run scoring (not the BaseRuns formula).

Why a sharper test than residual-team T5: T5 measured BaseRuns+'s own curvature (formula minus its straight
line). That shows how much interaction the *target* builds in, not whether real innings have it. Here:

  D = (sum of play run values, dre) - (sum of league average run value of each event type)   per team-season
    = real runs beyond the sequencing-neutral linear-weight sum (what v2 offence credits).

If on-base and power complement each other, D rises with (OBP - lg) x (ISO - lg). Second pre-declared
interaction: speed x contact (steal-attempt rate x (1 - strikeout rate)). Same regressions on the basic
BaseRuns nonlinearity (BaseRuns minus its linearisation at the league team) give the formula's slope.

Fit 1998-2014, confirm 2015-2025 (2020 dropped). Bootstrap over team-seasons (seed in lib).
Writes results/k1.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import FIT, RES, SEED, WARDATA, ci, ols

COLS = ["season", "gid", "batteam", "pa", "ev0", "single", "double", "triple", "hr", "walk", "hbp", "k", "sb2", "sb3", "sbh", "cs2", "cs3", "csh",
	"wp", "pb", "bk", "pko1", "pko2", "pko3", "oa", "di", "dre", "br1_pre", "gdp"]


def season_table(y: int) -> pd.DataFrame:
	e = pd.read_parquet(WARDATA / f"events/{y}.parquet", columns=COLS)
	np_cls = ("NP" + e.sb2.astype(str) + e.sb3.astype(str) + e.sbh.astype(str) + e.cs2.astype(str) + e.cs3.astype(str) + e.csh.astype(str) + e.wp.astype(str) + e.pb.astype(str)
		+ e.bk.astype(str) + e.pko1.astype(str) + e.pko2.astype(str) + e.pko3.astype(str) + e.oa.astype(str) + e.di.astype(str))
	e["cls"] = np.where(e.pa == 1, e.ev0.astype(str), np_cls)
	e["lw"] = e.groupby("cls").dre.transform("mean")
	e["sh"] = (e.ev0 == "SH").astype(int)
	e["sf"] = (e.ev0 == "SF").astype(int)
	e["att"] = e[["sb2", "sb3", "sbh", "cs2", "cs3", "csh"]].sum(axis=1)
	e["on1"] = ((e.pa == 1) & e.br1_pre.notna() & (e.br1_pre.astype(str) != "")).astype(int)
	g = e.groupby("batteam")
	t = pd.DataFrame({"dre": g.dre.sum(), "lw": g.lw.sum(), "pa": g.pa.sum(), "h": g.single.sum() + g.double.sum() + g.triple.sum() + g.hr.sum(),
		"s": g.single.sum(), "d": g.double.sum(), "t": g.triple.sum(), "hr": g.hr.sum(), "bb": g.walk.sum(), "hbp": g.hbp.sum(), "k": g.k.sum(), "sh": g.sh.sum(), "sf": g.sf.sum(),
		"att": g.att.sum(), "gdp": g.gdp.sum(), "games": g.gid.nunique()}).reset_index().rename(columns={"batteam": "team"})
	t["season"] = y
	return t


def basic_baseruns(t: pd.DataFrame, bmult: float) -> np.ndarray:
	"""Basic BaseRuns [memory: Smyth's form A*B/(B+C)+D]; B multiplier scaled per season so league runs match."""
	ab = t.pa - t.bb - t.hbp - t.sh - t.sf
	tb = t.s + 2 * t.d + 3 * t.t + 4 * t.hr
	A = t.h + t.bb + t.hbp - t.hr
	B = (1.4 * tb - 0.6 * t.h - 3 * t.hr + 0.1 * (t.bb + t.hbp)) * bmult
	C = ab - t.h + t.sh + t.sf
	return (A * B / (B + C) + t.hr).to_numpy(float)


def main() -> None:
	T = pd.concat([season_table(y) for y in range(1998, 2026)], ignore_index=True)
	T = T[T.season != 2020].copy()
	T["D"] = (T.dre - T.lw) * 162 / T.games
	T["ab"] = T.pa - T.bb - T.hbp - T.sh - T.sf
	T["obp"] = (T.h + T.bb + T.hbp) / (T.pa - T.sh)
	T["iso"] = (T.d + 2 * T.t + 3 * T.hr) / T.ab
	T["spd"] = T.att / (T.h + T.bb + T.hbp - T.hr)
	T["con"] = 1 - T.k / T.pa
	for c in ("obp", "iso", "spd", "con"):
		T[c + "_c"] = T[c] - T.groupby("season")[c].transform("mean")
		T[c + "_z"] = T[c + "_c"] / T[c + "_c"].std()
	T["ob_x_pw"] = T.obp_z * T.iso_z
	T["sp_x_co"] = T.spd_z * T.con_z
	# BaseRuns nonlinearity: formula at the team minus first-order expansion around the league-average team (per PA)
	nl = []
	for y, d in T.groupby("season"):
		# choose B multiplier so league BaseRuns = league real runs proxy (sum of dre + runs baseline is not runs; use scale 1.0 search on lw-implied runs)
		mult = 1.0
		br = basic_baseruns(d, mult)
		avg = d[["pa", "h", "s", "d", "t", "hr", "bb", "hbp", "sh", "sf"]].sum() / d.pa.sum()
		base = pd.DataFrame([avg * 6200])
		f0 = basic_baseruns(base, mult)[0]
		grad = {}
		for c in ["s", "d", "t", "hr", "bb", "hbp", "sh", "sf"]:
			b2 = base.copy()
			b2[c] += 1
			if c in ("s", "d", "t", "hr"):
				b2["h"] += 1
			b2["pa"] += 1
			grad[c] = basic_baseruns(b2, mult)[0] - f0
		gout = basic_baseruns(base.assign(pa=base.pa + 1), mult)[0] - f0  # an added out (PA with no event)
		x = d[["s", "d", "t", "hr", "bb", "hbp", "sh", "sf"]].to_numpy(float) / d.pa.to_numpy()[:, None] * 6200
		x0 = base[["s", "d", "t", "hr", "bb", "hbp", "sh", "sf"]].to_numpy(float)
		lin = f0 + (x - x0) @ np.array([grad[c] - gout for c in ["s", "d", "t", "hr", "bb", "hbp", "sh", "sf"]])
		brpa = br / d.pa.to_numpy() * 6200
		nl.append(pd.Series((brpa - lin), index=d.index))
	T["BRNL"] = pd.concat(nl)  # runs per 6200 PA (about a season)
	fit = (T.season >= FIT[0]) & (T.season <= FIT[1])
	tst = ~fit
	rng = np.random.default_rng(SEED)
	out = {"n team-seasons": {"fit": int(fit.sum()), "test": int(tst.sum())}, "SD of D (runs/162)": round(float(T.D.std()), 2),
		"SD of BaseRuns nonlinearity (runs/season)": round(float(T.BRNL.std()), 2)}
	terms = ["obp_z", "iso_z", "ob_x_pw", "spd_z", "con_z", "sp_x_co"]
	for ycol in ("D", "BRNL"):
		res = {}
		for name, m in (("fit 1998-2014", fit), ("test 2015-2025", tst)):
			d = T[m]
			X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in terms])
			y = d[ycol].to_numpy(float)
			b = ols(X, y)
			bs = []
			for _ in range(1000):
				i = rng.integers(0, len(d), len(d))
				bs.append(ols(X[i], y[i]))
			bs = np.array(bs)
			res[name] = {t: {"coef": round(float(b[j + 1]), 3), "ci": ci(bs[:, j + 1])} for j, t in enumerate(terms)}
			e = y - X @ b
			res[name]["R2"] = round(1 - float(np.var(e) / np.var(y)), 4)
		out[f"{ycol} on z-scored terms (runs per season per 1 SD x 1 SD)"] = res
	# size: SD across team-seasons of the interaction part implied by the fit-era real-data coefficient
	d = T[fit]
	X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in terms])
	b = ols(X, d.D.to_numpy(float))
	T["k1_inter"] = b[3] * T.ob_x_pw + b[6] * T.sp_x_co
	out["SD of the fitted interaction part, all seasons (runs/162)"] = round(float(T.k1_inter.std()), 2)
	# held-out: does the fit-era interaction predict test-era D?
	te = T[tst]
	pred = b[3] * te.ob_x_pw + b[6] * te.sp_x_co
	r = np.corrcoef(pred, te.D)[0, 1]
	out["held-out corr of fitted interaction with D"] = round(float(r), 3)
	out["SD of (obp_z, iso_z) product"] = round(float(T.ob_x_pw.std()), 3)
	# sanity: LW sum is sequencing neutral; D should be centred on 0 within season
	out["mean D by era"] = {"fit": round(float(T[fit].D.mean()), 2), "test": round(float(T[tst].D.mean()), 2)}
	T[["season", "team", "D", "BRNL", "obp_z", "iso_z", "ob_x_pw", "spd_z", "con_z", "sp_x_co", "k1_inter"]].to_parquet(__import__("lib").SCR / "k1_team.parquet")
	(RES / "k1.json").write_text(json.dumps(out, indent=1))
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
