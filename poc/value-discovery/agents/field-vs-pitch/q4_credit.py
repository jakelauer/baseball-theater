"""field-vs-pitch, question 4 support: where v2.2's ball-in-play credit lands against the measured pieces,
and what a larger fielder share would move.

1. 2023-2025, the Retrosheet rule (v2.2 as graded: phi 0.465 everywhere): for each pitcher-season (400+ BF),
   the ball-in-play credit he keeps beyond batted-ball type, (1 - phi) x his own result, regressed on the
   measured pieces of his balls (contact, direction, the fielder play behind him, park, detail). For each
   fielder-season (2,500+ outs), his ball-in-play credit regressed on his measured fielder play.
2. Who moves when phi goes from 0.465 to 0.9 (the movers test's best correlation), v2.2, 2015-2025 without
   2020, regulars: SD of the change in wins by role, and the shift in the fielding spread.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/q4_credit.py
Writes results/q4_credit.json and results/q4_phi09_top10.csv (our own numbers only).
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fvp  # noqa: E402

PCOMP = ["contact", "direction", "fielders", "park", "detail"]


def ols(y: np.ndarray, X: np.ndarray) -> np.ndarray:
	return np.linalg.lstsq(np.column_stack([np.ones(len(y)), X]), y, rcond=None)[0][1:]


def main() -> None:
	info = {}
	years = list(range(2015, 2026))
	R = fvp.rows(years)
	phi0 = R.phi0
	# ---- 1. pitchers: what of the measured pieces stays on them (Retrosheet rule)
	b = pd.concat([pd.read_parquet(fvp.SCR / f"ball_{y}.parquet", columns=["season", "pitcher"] + PCOMP) for y in fvp.SC3], ignore_index=True)
	pm = b.groupby(["season", "pitcher"])[PCOMP].sum()
	pit = R.pit[R.pit.season.isin(fvp.SC3)].groupby(["season", "player"])[["bf", "bipres_lw_raa"]].sum()
	j = pit.join(pm.rename_axis(["season", "player"]), how="inner")
	j = j[j.bf >= 400]
	keep = (1 - phi0) * j.bipres_lw_raa.to_numpy()
	X = j[PCOMP].to_numpy()
	co = ols(keep, X)
	rng = np.random.default_rng(fvp.SEED)
	bs = np.array([ols(keep[i], X[i]) for i in (rng.integers(0, len(j), len(j)) for _ in range(1000))])
	info["1a. pitchers 400+ BF 2023-25: runs of each measured piece that stay on the pitcher under v2.2 (Retrosheet rule, phi 0.465)"] = {
		"n": int(len(j)), **{c: [round(float(co[k]), 3), round(float(np.percentile(bs[:, k], 2.5)), 3), round(float(np.percentile(bs[:, k], 97.5)), 3)] for k, c in enumerate(PCOMP)},
		"SD of the fielder play behind him (runs)": round(float(j.fielders.std()), 2), "SD of his contact (runs)": round(float(j.contact.std()), 2)}
	# ---- 1b. fielders: v2.2 ball-in-play credit against their measured fielder play
	parts = []
	for y in fvp.SC3:
		x = pd.read_parquet(fvp.SCR / f"sc_fld_pooled3_{y}.parquet")
		x["season"] = y
		parts.append(x[x.pos > 1])
	sc = pd.concat(parts).groupby(["season", "player"]).sc_fld.sum()
	t = fvp.v21.build21(R, fvp.cfg(False), by=("season", "player"), parts=True).set_index(["season", "player"])
	f = t[["f_range", "fld_outs"]].join(sc, how="inner")
	f = f[(f.fld_outs >= 2500) & f.index.get_level_values("season").isin(fvp.SC3)]
	f = f[~f.index.get_level_values("player").isin(set(R.pit.player))]
	sl = float(np.cov(f.f_range, f.sc_fld)[0, 1] / f.sc_fld.var())
	ci = fvp.boot_ci(lambda i: float(np.cov(f.f_range.to_numpy()[i], f.sc_fld.to_numpy()[i])[0, 1] / f.sc_fld.to_numpy()[i].var(ddof=1)), len(f))
	info["1b. fielders 2,500+ outs 2023-25: v2.2 ball-in-play credit per run of measured fielder play"] = {"n": int(len(f)), "slope": [round(sl, 3), round(ci[0], 3), round(ci[1], 3)], "corr": round(fvp.corr(f.f_range.to_numpy(), f.sc_fld.to_numpy()), 3),
		"SD v2.2 (runs)": round(float(f.f_range.std()), 2), "SD measured (runs)": round(float(f.sc_fld.std()), 2)}
	# ---- 2. phi 0.465 -> 0.9, v2.2 (W3 term is identical in both, so it cancels in the change)
	a = t
	fvp.set_phi(R, 0.9)
	c = fvp.v21.build21(R, fvp.cfg(False), by=("season", "player"), parts=True).set_index(["season", "player"])
	fvp.set_phi(R, phi0)
	d = (c.war - a.war).rename("dwar")
	mp = fvp.v2.main_pos(R).idxmax(axis=1)
	T = a[["war", "pa", "bf", "fld_outs", "fld", "f_range"]].join(d).join(mp.rename("pos")).join(c[["fld", "f_range"]], rsuffix="_09")
	T = T[T.index.get_level_values("season") != 2020]
	roles = {"starters 500+ BF": (T.bf >= 500) & (T.pa < 100), "relievers 150-499 BF": T.bf.between(150, 499) & (T.pa < 100),
		"fielders 2,500+ outs (not C)": (T.fld_outs >= 2500) & T.pos.between(3, 9), "SS + CF 2,500+ outs": (T.fld_outs >= 2500) & T.pos.isin([6, 8]), "catchers 2,000+ outs": (T.fld_outs >= 2000) & (T.pos == 2)}
	info["2. phi 0.465 -> 0.9, change in WAR per player-season, 2015-2025 without 2020"] = {k: {"n": int(m.sum()), "SD change (wins)": round(float(T.dwar[m].std()), 3), "mean change": round(float(T.dwar[m].mean()), 3),
		"share over 0.5 wins": round(float((T.dwar[m].abs() > 0.5).mean()), 3)} for k, m in roles.items()}
	m = roles["fielders 2,500+ outs (not C)"]
	info["2b. fielding spread, fielders 2,500+ outs (runs SD): phi 0.465 / 0.9"] = [round(float(T.fld[m].std()), 2), round(float(T.fld_09[m].std()), 2)]
	reg = fvp.register()
	top = T[m | roles["starters 500+ BF"]].copy().reset_index()
	top["name"] = top.player.map(reg.name_first + " " + reg.name_last)
	top = pd.concat([top.nlargest(10, "dwar"), top.nsmallest(10, "dwar")])[["season", "name", "pos", "war", "dwar"]].round(2)
	top.to_csv(fvp.RES / "q4_phi09_top10.csv", index=False)
	(fvp.RES / "q4_credit.json").write_text(json.dumps(info, indent="\t") + "\n")
	print(json.dumps(info, indent=1))
	print(top.to_string(index=False))


if __name__ == "__main__":
	main()
