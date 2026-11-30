"""Shared helpers for residual-team: loading, eras, partial correlation, bootstrap, out-of-era share explained."""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
RES = HERE / "results"
KEY = ["season", "team"]
SEED = 20261130
FRANCHISE = {"FLO": "MIA", "MON": "WAS", "OAK": "ATH"}
LAYERS = ["R2", "L1", "L2o", "L2d", "Lctx", "R1x", "R10"]


def load() -> pd.DataFrame:
	"""Team-season table: residual layers + features + the exact split of R1x. 2020 kept but flagged."""
	ts = pd.read_parquet(SCR / "ts.parquet")
	f = pd.read_parquet(SCR / "feat.parquet")
	d = ts.merge(f, on=KEY, how="left", validate="one_to_one")
	c = pd.read_parquet(AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	conv = d.season.map(1.0 / (c.rpw + c.r_hi * c.b_struct)).to_numpy()
	d["conv"] = conv
	rsn = d.plus_rs / d.adj_o / d.g
	ran = d.plus_ra / d.adj_d / d.g
	# league mean of the neutral runs per game, each side (weights: games)
	mo = (rsn * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	md = (ran * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	d["wlin"] = 81 + conv * 162 * (rsn - ran)
	d["C_shape"] = d.N2x - d.wlin  # PythagenPat curve minus a straight line through the same neutral runs
	d["G_off"] = conv * 162 * ((rsn - mo) - d.off / d.g)  # neutral BaseRuns+ offence above league minus credited offence
	d["G_def"] = conv * 162 * (-(ran - md) - (d.pit + d.fld) / d.g)
	d["G_other"] = d.R1x - d.C_shape - d.G_off - d.G_def  # position adjustment + the two league means not being equal
	d["q"] = d.pred - 81.0
	d["off_pg"] = d.off / d.g
	d["def_pg"] = (d.pit + d.fld) / d.g
	d["fr"] = d.team.replace(FRANCHISE)
	d["era"] = np.where(d.season <= 2014, "fit", "confirm")
	d["ok"] = d.season != 2020
	return d


def fit_mask(d: pd.DataFrame) -> np.ndarray:
	return ((d.season <= 2014) & d.ok).to_numpy()


def confirm_mask(d: pd.DataFrame) -> np.ndarray:
	return ((d.season >= 2015) & d.ok).to_numpy()


def season_demean(d: pd.DataFrame, col: str) -> np.ndarray:
	return (d[col] - d.groupby("season")[col].transform("mean")).to_numpy(dtype=float)


def resid_on(y: np.ndarray, X: np.ndarray) -> np.ndarray:
	b, *_ = np.linalg.lstsq(X, y, rcond=None)
	return y - X @ b


def pcorr(y: np.ndarray, x: np.ndarray, Z: np.ndarray | None = None) -> float:
	ok = np.isfinite(y) & np.isfinite(x)
	if Z is not None:
		ok &= np.isfinite(Z).all(axis=1)
	y, x = y[ok], x[ok]
	if Z is not None:
		Z1 = np.column_stack([np.ones(ok.sum()), Z[ok]])
		y, x = resid_on(y, Z1), resid_on(x, Z1)
	if y.std() == 0 or x.std() == 0:
		return np.nan
	return float(np.corrcoef(y, x)[0, 1])


def boot_ci(fn, n: int, nb: int = 1000, seed: int = SEED) -> tuple[float, float]:
	rng = np.random.default_rng(seed)
	v = np.array([fn(rng.integers(0, n, n)) for _ in range(nb)])
	return float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))


def share_out(y: np.ndarray, X: np.ndarray, fit: np.ndarray, conf: np.ndarray, nb: int = 1000) -> dict:
	"""Fit y ~ X (with intercept) on `fit`, apply unchanged to `conf`.
	Share explained = 1 - SSE/SST around the confirm era's own mean... no: around ZERO for the residual's
	level is unfair to a mean shift, so both are reported: share of the mean square (level + spread) and
	share of the variance. Intervals: bootstrap over confirm team-seasons (coefficients held fixed)."""
	ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
	fi, co = fit & ok, conf & ok
	X1 = np.column_stack([np.ones(len(y)), X])
	b, *_ = np.linalg.lstsq(X1[fi], y[fi], rcond=None)
	p = X1 @ b
	yf, pf_, yc, pc = y[fi], p[fi], y[co], p[co]

	def ms(i):
		return 1 - np.mean((yc[i] - pc[i]) ** 2) / np.mean(yc[i] ** 2)

	def var(i):
		e = yc[i] - pc[i]
		return 1 - np.var(e) / np.var(yc[i])

	al = np.arange(len(yc))
	out = {"n_fit": int(fi.sum()), "n_confirm": int(co.sum()), "coef": [round(float(x), 5) for x in b],
		"fit_share_var": round(float(1 - np.var(yf - pf_) / np.var(yf)), 4),
		"confirm_share_var": round(float(var(al)), 4), "confirm_share_var_ci": [round(x, 4) for x in boot_ci(var, len(yc), nb)],
		"confirm_share_meansq": round(float(ms(al)), 4), "confirm_share_meansq_ci": [round(x, 4) for x in boot_ci(ms, len(yc), nb)],
		"confirm_rmse_before": round(float(np.sqrt(np.mean(yc ** 2))), 4), "confirm_rmse_after": round(float(np.sqrt(np.mean((yc - pc) ** 2))), 4)}
	return out
