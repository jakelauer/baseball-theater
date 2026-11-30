"""Shared data layer for the play-level validation of runner, forced-error, catcher and arm credit.

build(year) reads one season of Retrosheet play-by-play (regular season only), attaches the prior study's
run-expectancy columns row by row (poc/war events parquet, same rows in the same order; the alignment is
asserted on gid and batter), works out where each runner ended up, and caches a slim parquet in scratch/.
Physical measures (sprint speed, home-to-first, arm strength, pop time, blocking) come from Baseball Savant
player-season leaderboards and are joined through the Chadwick register (retro id -> MLBAM id).

All functions assume they run from the worktree root and use at most one core."""
from __future__ import annotations

import glob
import pathlib
import zipfile

import numpy as np
import pandas as pd

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
SAV = SCR / "savant"
YEARS = list(range(2016, 2026))

RCOLS = ["gid", "event", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand",
	"single", "double", "triple", "hr", "sh", "sf", "roe", "fc", "bunt", "ground", "fly", "line", "gdp", "othdp", "k", "walk", "hbp", "bip",
	"wp", "pb", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "outs_post",
	"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "run_b", "run1", "run2", "run3",
	"brout_b", "brout1", "brout2", "brout3", "f2", "f7", "f8", "f9", "firstf", "loc", "hittype", "dpopp", "date", "gametype"]
ECOLS = ["gid", "batter", "re_pre", "dre", "s_pre", "s_post", "runs", "half"]


def dest(df: pd.DataFrame, b: str) -> np.ndarray:
	"""Where the runner who started on base b ('1','2','3' or 'b' for the batter) ended the play:
	4 = scored, 1-3 = that base, 0 = out (or left the field, e.g. third out made elsewhere is still 'stayed'),
	-1 = no such runner. Runner ids are compared with the post-play base occupants, which Retrosheet records."""
	rid = df["batter"] if b == "b" else df[f"br{b}_pre"]
	out = np.full(len(df), -1, dtype=np.int8)
	has = rid.notna().to_numpy()
	out[has] = 0
	for base in (1, 2, 3):
		out[has & (df[f"br{base}_post"] == rid).to_numpy()] = base
	out[has & (df[f"run_{b}" if b == "b" else f"run{b}"] == rid).to_numpy()] = 4
	return out


def build(year: int) -> pd.DataFrame:
	"""One season's slim play table, cached in scratch/plays_<year>.parquet."""
	p = SCR / f"plays_{year}.parquet"
	if p.exists():
		return pd.read_parquet(p)
	d = pd.read_csv(zipfile.ZipFile(WAR / "retrosheet" / f"{year}plays.zip").open(f"{year}plays.csv"), usecols=RCOLS, low_memory=False)
	d = d[d.gametype == "regular"].reset_index(drop=True)
	e = pd.read_parquet(WAR / "events" / f"{year}.parquet", columns=ECOLS)
	assert len(e) == len(d) and (e.gid.to_numpy() == d.gid.to_numpy()).all() and (e.batter.to_numpy() == d.batter.to_numpy()).all(), year
	for c in ["re_pre", "dre", "s_pre", "s_post", "half"]:
		d[c] = e[c].to_numpy()
	for b in ("b", "1", "2", "3"):
		d[f"d{b}"] = dest(d, b)
	d["season"] = year
	d["te"] = d.event.str.contains("/TH", regex=False)  # a throwing error appears anywhere in the play
	d["nerr"] = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1).astype(np.int8)
	d = d.drop(columns=["gametype"])
	d.to_parquet(p)
	return d


def load(years=YEARS, cols=None) -> pd.DataFrame:
	"""Seasons stacked; build() each once so the cache exists, then read only the requested columns."""
	for y in years:
		if not (SCR / f"plays_{y}.parquet").exists():
			build(y)
	return pd.concat([pd.read_parquet(SCR / f"plays_{y}.parquet", columns=cols) for y in years], ignore_index=True)


_REG = None


def register() -> pd.DataFrame:
	global _REG
	if _REG is None:
		fs = sorted(glob.glob(str(WAR / "register" / "people-*.csv")))
		r = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam", "name_first", "name_last"], dtype=str) for f in fs])
		_REG = r.dropna(subset=["key_retro", "key_mlbam"]).drop_duplicates("key_retro")
		_REG["key_mlbam"] = _REG.key_mlbam.astype(float).astype(int)
	return _REG


def _sav(pattern: str, year: int) -> pd.DataFrame:
	f = pattern.format(y=year)
	x = pd.read_csv(f, encoding="utf-8-sig")
	x["season"] = year
	return x


def speed() -> pd.DataFrame:
	"""Retro id x season -> sprint speed (ft/s) and home-to-first (s), players with >= 10 competitive runs."""
	rows = []
	for y in YEARS:
		x = _sav(str(WAR / "savant" / "sprint_{y}.csv"), y)
		x = x[pd.to_numeric(x.competitive_runs, errors="coerce") >= 10]
		rows.append(pd.DataFrame({"mlbam": x.player_id.astype(int), "season": y,
			"spd": pd.to_numeric(x.sprint_speed, errors="coerce"), "h1b": pd.to_numeric(x.hp_to_1b, errors="coerce")}))
	s = pd.concat(rows).dropna(subset=["spd"]).drop_duplicates(["mlbam", "season"])
	r = register()[["key_retro", "key_mlbam"]].rename(columns={"key_retro": "pid", "key_mlbam": "mlbam"})
	return s.merge(r, on="mlbam")[["pid", "season", "spd", "h1b"]]


def to_retro(df: pd.DataFrame, col: str = "player_id") -> pd.DataFrame:
	r = register()[["key_retro", "key_mlbam"]].rename(columns={"key_retro": "pid", "key_mlbam": col})
	df = df.copy()
	df[col] = pd.to_numeric(df[col], errors="coerce")
	return df.dropna(subset=[col]).astype({col: int}).merge(r, on=col)


def savant_board(name: str, years=YEARS) -> pd.DataFrame:
	"""A downloaded Savant board (scratch/savant/<name>_<year>.csv), all available years, with retro ids."""
	xs = []
	for y in years:
		f = SAV / f"{name}_{y}.csv"
		if f.exists() and f.stat().st_size > 300:
			try:
				xs.append(_sav(str(f), y))
			except Exception:
				pass
	x = pd.concat(xs, ignore_index=True)
	idc = "entity_id" if "entity_id" in x.columns else "player_id"
	return to_retro(x, idc)


# ---- small statistics toolkit (numpy only) ----

def ols(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None, ridge: float = 1e-8) -> np.ndarray:
	w = np.ones(len(y)) if w is None else w
	Xw = X * w[:, None]
	return np.linalg.solve(X.T @ Xw + ridge * np.eye(X.shape[1]), Xw.T @ y)


def logit(X: np.ndarray, y: np.ndarray, iters: int = 30, ridge: float = 1e-4) -> np.ndarray:
	"""Logistic regression by Newton steps with a tiny ridge for the many dummy columns."""
	b = np.zeros(X.shape[1])
	for _ in range(iters):
		p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
		g = X.T @ (y - p) - ridge * b
		H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(X.shape[1])
		step = np.linalg.solve(H, g)
		b += step
		if np.abs(step).max() < 1e-7:
			break
	return b


def dummies(df: pd.DataFrame, cols: list[str], min_n: int = 30) -> np.ndarray:
	"""One-hot (dropping each column's most common level) for the context controls; rare levels pooled."""
	mats = []
	for c in cols:
		v = df[c].astype(str)
		vc = v.value_counts()
		v = v.where(v.map(vc) >= min_n, "_rare")
		lv = [l for l in v.value_counts().index[1:]]
		if lv:
			mats.append((v.to_numpy()[:, None] == np.array(lv)[None, :]).astype(np.float32))
	return np.hstack(mats) if mats else np.zeros((len(df), 0), dtype=np.float32)


def cluster_boot(groups: np.ndarray, stat, B: int = 300, seed: int = 7) -> tuple[float, float]:
	"""95% interval of stat(idx) resampling whole clusters (e.g. player-seasons or games) with replacement."""
	rng = np.random.default_rng(seed)
	u, inv = np.unique(groups, return_inverse=True)
	order = np.argsort(inv, kind="stable")
	starts = np.searchsorted(inv[order], np.arange(len(u)))
	ends = np.append(starts[1:], len(order))
	vals = []
	for _ in range(B):
		pick = rng.integers(0, len(u), len(u))
		idx = np.concatenate([order[starts[k]:ends[k]] for k in pick])
		vals.append(stat(idx))
	return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def wcorr(a, b, w=None) -> float:
	a, b = np.asarray(a, float), np.asarray(b, float)
	w = np.ones(len(a)) if w is None else np.asarray(w, float)
	m = np.isfinite(a) & np.isfinite(b) & np.isfinite(w)
	a, b, w = a[m], b[m], w[m]
	am, bm = np.average(a, weights=w), np.average(b, weights=w)
	return float(np.average((a - am) * (b - bm), weights=w) / np.sqrt(np.average((a - am) ** 2, weights=w) * np.average((b - bm) ** 2, weights=w)))


def fielders(year: int) -> pd.DataFrame:
	"""Infield fielder ids (f3-f6) for one season's regular-season rows, same row order as build(year)."""
	p = SCR / f"fld_{year}.parquet"
	if p.exists():
		return pd.read_parquet(p)
	d = pd.read_csv(zipfile.ZipFile(WAR / "retrosheet" / f"{year}plays.zip").open(f"{year}plays.csv"), usecols=["gametype", "f3", "f4", "f5", "f6", "pitcher"], low_memory=False)
	d = d[d.gametype == "regular"].drop(columns=["gametype"]).reset_index(drop=True)
	d.to_parquet(p)
	return d


def fielder_id(d: pd.DataFrame, pos_col: str = "firstf") -> np.ndarray:
	"""Player id of the fielder at the position in pos_col (1 = pitcher, 2-9 from f2..f9); None if 0."""
	out = np.full(len(d), None, dtype=object)
	for pos in range(1, 10):
		m = (d[pos_col] == pos).to_numpy()
		out[m] = d["pitcher" if pos == 1 else f"f{pos}"].to_numpy()[m]
	return out
