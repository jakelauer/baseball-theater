"""Shared helpers for the XBC+ analyses (run scripts from the worktree root)."""
import glob
import zipfile
import numpy as np
import pandas as pd

WARDATA = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
D = "poc/value-discovery/agents/owner-xbases"
COMP = ["own_clean", "own_bad", "own_stl", "oth_clean", "oth_bad", "oth_stl", "batout"]


def load_rr(columns=None):
	"""Runner rows with every bucket re-centred to zero per season and base (so 'average' is exact within a season)."""
	rr = pd.read_parquet(f"{D}/scratch/rr.parquet", columns=columns)
	num = [c for c in rr.columns if c.endswith(("_b", "_r")) and c not in ("gift_b", "steal_b")]
	g = [rr.season, rr.slot]
	opps = rr.opp.groupby(g).transform("sum").values
	for c in num:
		tot = rr[c].groupby(g).transform("sum").values
		rr[c] = (rr[c].values - np.where(rr.opp.values == 1, tot / opps, 0)).astype(np.float32)
	return rr


def add_derived(rr):
	for u in ("r", "b"):
		rr[f"own_clean_{u}"] = rr[f"clean_{u}"]
		rr[f"own_bad_{u}"] = rr[f"bad_{u}"]
		rr[f"own_stl_{u}"] = rr[f"stl_{u}"]
		rr[f"oth_clean_{u}"] = rr[f"lead_clean_{u}"] + rr[f"trail_clean_{u}"] + rr[f"bat_clean_{u}"]
		rr[f"oth_bad_{u}"] = rr[f"lead_bad_{u}"] + rr[f"trail_bad_{u}"] + rr[f"bat_bad_{u}"]
		rr[f"oth_stl_{u}"] = rr[f"lead_stl_{u}"] + rr[f"trail_stl_{u}"]
	rr["batout_r"] = np.where(rr.opp == 1, rr.ev_val, 0).astype(np.float32)
	rr["batout_b"] = np.float32(0)
	return rr


def names():
	ids = pd.read_parquet(f"{D}/scratch/ids.parquet").retro
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro", "name_first", "name_last"], low_memory=False) for f in sorted(glob.glob(f"{WARDATA}/register/people-*.csv"))])
	reg = reg.dropna(subset=["key_retro"]).drop_duplicates("key_retro").set_index("key_retro")
	out = pd.DataFrame({"retro": ids.values})
	out["name"] = (reg.name_first.reindex(out.retro).fillna("").values + " " + reg.name_last.reindex(out.retro).fillna("").values)
	out["mlbam"] = reg.key_mlbam.reindex(out.retro).values
	return out  # index = integer player code


def sprint():
	"""Statcast sprint speed (ft/s) by player code and season, 2016-2025."""
	nm = names()
	m2c = {int(m): i for i, m in enumerate(nm.mlbam.values) if m == m}
	fr = []
	for y in range(2016, 2026):
		s = pd.read_csv(f"{WARDATA}/savant/sprint_{y}.csv", encoding="utf-8-sig")
		s = s[["player_id", "sprint_speed", "competitive_runs"]].copy()
		s["season"] = y
		fr.append(s)
	s = pd.concat(fr)
	s["sprint_speed"] = pd.to_numeric(s.sprint_speed, errors="coerce")
	s["pid"] = s.player_id.map(m2c)
	return s.dropna(subset=["pid", "sprint_speed"]).astype({"pid": int})[["pid", "season", "sprint_speed"]]


def wcorr(x, y, w=None):
	x, y = np.asarray(x, float), np.asarray(y, float)
	if w is None:
		w = np.ones(len(x))
	mx, my = np.average(x, weights=w), np.average(y, weights=w)
	return np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2))


def boot_ci(fn, groups, n=400, seed=7):
	"""Bootstrap over groups (players). fn(index_array_of_rows) -> statistic; `groups` is a group label per row."""
	rng = np.random.default_rng(seed)
	u, inv = np.unique(groups, return_inverse=True)
	order = np.argsort(inv, kind="stable")
	starts = np.searchsorted(inv[order], np.arange(len(u) + 1))
	out = []
	for _ in range(n):
		pick = rng.integers(0, len(u), len(u))
		idx = np.concatenate([order[starts[p]:starts[p + 1]] for p in pick])
		out.append(fn(idx))
	return np.nanpercentile(np.array(out, dtype=float), [2.5, 97.5], axis=0)


def demean2(v, g1, g2, iters=8):
	"""Remove two sets of fixed effects by alternating demeaning (g1, g2 are integer group codes)."""
	v = v.astype(np.float64).copy()
	n1, n2 = np.bincount(g1), np.bincount(g2)
	for _ in range(iters):
		v -= (np.bincount(g1, v) / np.maximum(n1, 1))[g1]
		v -= (np.bincount(g2, v) / np.maximum(n2, 1))[g2]
	return v


def cluster_slope(x, y, cl):
	"""OLS slope of y on x (both already residualised) with cluster-robust standard error."""
	sxx = np.sum(x * x)
	b = np.sum(x * y) / sxx
	e = y - b * x
	s = np.bincount(cl, x * e)
	se = np.sqrt(np.sum(s ** 2)) / sxx
	return b, se
