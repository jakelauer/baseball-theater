"""Shared helpers for the pitch-drain scripts.

build_all() joins scratch/ev_<year>.parquet into one compact table, scratch/all.parquet,
with every id as a small integer (lookups in scratch/ids.json).  Run once:
    python3 poc/value-discovery/agents/pitch-drain/common.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/pitch-drain")
SCR, RES = HERE / "scratch", HERE / "results"
WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SEED = 20261130
FIT = (1998, 2014)  # fit era; test era is 2015-2025 without 2020


def era_of(season):
	return np.where(season <= FIT[1], "fit", np.where(season == 2020, "2020", "test"))


class Coder:
	"""Gives every distinct string one integer, stable across seasons."""

	def __init__(self):
		self.m: dict[str, int] = {}

	def code(self, s: pd.Series, dtype=np.int32) -> np.ndarray:
		codes, uniq = pd.factorize(s)
		g = np.array([self.m.setdefault(u, len(self.m)) for u in uniq], dtype=np.int64)
		return g[codes].astype(dtype)

	def names(self):
		return [k for k, _ in sorted(self.m.items(), key=lambda kv: kv[1])]


def build_all():
	cod = {k: Coder() for k in ("player", "team", "site", "ev0", "gid")}
	parts = []
	for y in range(1998, 2026):
		x = pd.read_parquet(SCR / f"ev_{y}.parquet")
		o = pd.DataFrame({
			"season": x.season.to_numpy(np.int16),
			"g": cod["gid"].code(x.gid),
			"date": x.date.to_numpy(np.int32),
			"gnum": x.gid.str[-1].astype(np.int8).to_numpy(),
			"home": cod["team"].code(x.gid.str[:3], np.int16),
			"site": cod["site"].code(x.site, np.int16),
			"inning": x.inning.to_numpy(), "top_bot": x.top_bot.to_numpy(),
			"bt": cod["team"].code(x.batteam, np.int16), "pt": cod["team"].code(x.pitteam, np.int16),
			"batter": cod["player"].code(x.batter), "pitcher": cod["player"].code(x.pitcher),
			"lp": x.lp.to_numpy(), "pa": x.pa.to_numpy(), "ev0": cod["ev0"].code(x.ev0.fillna(""), np.int8),
			"runs": x.runs.to_numpy(), "outs": x.outs.to_numpy(), "plead": x.plead.to_numpy(),
			"np": x.np.to_numpy(), "lw": x.lw.to_numpy(), "dre": x.dre.to_numpy(), "li": x.li.to_numpy(),
			"extra": x.extra.to_numpy(bool), "dwe": x.dwe.to_numpy(),
		})
		ispa = o.pa == 1
		# fill missing pitch counts (1998-99) with the season mean for the event type
		m = o[ispa].groupby("ev0").np.transform("mean")
		o["np_miss"] = o.np.isna()
		o.loc[ispa, "np"] = o.loc[ispa, "np"].fillna(m)
		o["np"] = o.np.fillna(o.np[ispa].mean()).astype(np.float32)
		o["lwc"] = np.where(ispa, o.lw - o.lw[ispa].mean(), 0.0).astype(np.float32)
		parts.append(o)
	d = pd.concat(parts, ignore_index=True)
	d["gs"] = d.g.astype(np.int64) * 2 + d.top_bot
	d["seq"] = (d.groupby("gs").pa.cumsum() - d.pa).astype(np.int16)  # PAs completed before this event
	d["starter"] = d.groupby("gs").pitcher.transform("first")
	d["is_st"] = d.pitcher == d.starter
	d.to_parquet(SCR / "all.parquet", index=False)
	json.dump({k: c.names() for k, c in cod.items() if k != "gid"}, open(SCR / "ids.json", "w"))
	print("all.parquet rows", len(d), "games", d.g.nunique())


def load(cols=None) -> pd.DataFrame:
	return pd.read_parquet(SCR / "all.parquet", columns=cols)


def ids():
	return json.load(open(SCR / "ids.json"))


def day_ord(date: pd.Series) -> np.ndarray:
	"""yyyymmdd integer -> day number (days since 1970)."""
	return (pd.to_datetime(date.astype(str), format="%Y%m%d").to_numpy().astype("datetime64[D]").astype(np.int64)).astype(np.int32)


def fe_fit(df: pd.DataFrame, y: str, xcols: list[str], cl: str, zcols: list[str] | None = None, w: str | None = None,
		   nboot: int = 400, seed: int = SEED):
	"""Least squares (two-stage when zcols differ) with one intercept per cluster (the
	fixed effect), optional weights, and cluster-bootstrap 95% intervals.
	Returns coef, lo, hi (arrays in xcols order)."""
	zcols = zcols or xcols
	cols = list(dict.fromkeys([y] + xcols + zcols))
	a = np.array(df[cols].to_numpy(float), copy=True)
	wt = df[w].to_numpy(float) if w else np.ones(len(df))
	cid = pd.factorize(df[cl])[0]
	nc = cid.max() + 1
	ws = np.bincount(cid, wt, nc)
	for j in range(a.shape[1]):  # weighted demeaning within cluster
		a[:, j] -= (np.bincount(cid, wt * a[:, j], nc) / ws)[cid]
	ix = {c: j for j, c in enumerate(cols)}
	Y, X, Z = a[:, ix[y]], a[:, [ix[c] for c in xcols]], a[:, [ix[c] for c in zcols]]
	k = X.shape[1]
	ZX, ZY = np.zeros((nc, k, k)), np.zeros((nc, k))
	for i in range(k):
		ZY[:, i] = np.bincount(cid, wt * Z[:, i] * Y, nc)
		for j in range(k):
			ZX[:, i, j] = np.bincount(cid, wt * Z[:, i] * X[:, j], nc)
	beta = np.linalg.solve(ZX.sum(0), ZY.sum(0))
	rng = np.random.default_rng(seed)
	bs = np.empty((nboot, k))
	for b in range(nboot):
		s = rng.integers(0, nc, nc)
		bs[b] = np.linalg.solve(ZX[s].sum(0), ZY[s].sum(0))
	lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
	return beta, lo, hi


if __name__ == "__main__":
	build_all()
