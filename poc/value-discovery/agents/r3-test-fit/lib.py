"""Shared helpers for r3-test-fit. Paths, franchise map, OLS, bootstraps, logistic Newton fit.

All scripts run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-fit/<script>.py
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
AG = HERE.parent
SCR = HERE / "scratch"
RES = HERE / "results"
SCR.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SAVANT = ROOT / "poc/value-discovery/data/savant_pitch"
SEED = 20261130
FIT = (1998, 2014)
TEST = (2015, 2025)

# franchise codes: renamed or moved clubs map to one franchise
FRANCHISE = {"FLO": "MIA", "MON": "WAS", "OAK": "ATH"}


def franchise(team: pd.Series) -> pd.Series:
	return team.replace(FRANCHISE)


def ols(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
	"""Weighted least squares coefficients (X already holds the constant if wanted)."""
	if w is None:
		return np.linalg.lstsq(X, y, rcond=None)[0]
	sw = np.sqrt(w)
	return np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]


def ci(a, lo=2.5, hi=97.5):
	a = np.asarray(a, float)
	a = a[np.isfinite(a)]
	return [round(float(np.percentile(a, lo)), 4), round(float(np.percentile(a, hi)), 4)]


def logit_fit(X: np.ndarray, y: np.ndarray, offset: np.ndarray | None = None, iters: int = 25, ridge: float = 1e-6) -> np.ndarray:
	"""Logistic regression by Newton steps (numpy only)."""
	n, k = X.shape
	off = np.zeros(n) if offset is None else offset
	b = np.zeros(k)
	for _ in range(iters):
		eta = off + X @ b
		p = 1 / (1 + np.exp(-eta))
		W = p * (1 - p)
		g = X.T @ (y - p) - ridge * b
		H = (X * W[:, None]).T @ X + ridge * np.eye(k)
		step = np.linalg.solve(H, g)
		b += step
		if np.max(np.abs(step)) < 1e-9:
			break
	return b


def loglik(X, y, b, offset=None):
	eta = (0 if offset is None else offset) + X @ b
	return float(np.sum(y * eta - np.logaddexp(0, eta)))


def register() -> pd.DataFrame:
	"""MLBAM <-> Retrosheet id crosswalk from the Chadwick register."""
	parts = []
	for f in sorted((WARDATA / "register").glob("people-*.csv")):
		d = pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype=str)
		parts.append(d.dropna())
	r = pd.concat(parts)
	r["key_mlbam"] = r.key_mlbam.astype(float).astype("int64")
	return r.drop_duplicates("key_mlbam")


def franchise_share(df: pd.DataFrame, col: str, group: str = "fr", nshuf: int = 500, rng=None) -> dict:
	"""Share of variance carried by group means, against a within-season shuffle of the labels."""
	rng = np.random.default_rng(SEED) if rng is None else rng
	v = df[col].to_numpy(float)
	g = df[group].to_numpy()

	def share(lbl):
		m = pd.Series(v).groupby(lbl).transform("mean").to_numpy()
		return float(np.var(m) / np.var(v))

	obs = share(g)
	seasons = df.season.to_numpy()
	sh = []
	for _ in range(nshuf):
		lbl = g.copy()
		for s in np.unique(seasons):
			i = np.where(seasons == s)[0]
			lbl[i] = lbl[rng.permutation(i)]
		sh.append(share(lbl))
	sh = np.array(sh)
	return {"share": round(obs, 4), "chance_mean": round(float(sh.mean()), 4), "chance_95": round(float(np.percentile(sh, 95)), 4), "excess": round(obs - float(sh.mean()), 4)}
