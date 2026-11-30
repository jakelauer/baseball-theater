"""Shared helpers for the manager study: stint table with decision measures, pairs (stay / successor / mover), small statistics."""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
	os.environ.setdefault(_v, "1")  # one core: the machine is shared
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
FR = {"MON": "WAS", "FLO": "MIA", "ATH": "OAK"}
AL = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "ATH", "SEA", "TBA", "TEX", "TOR"}
RPW = 10.0  # runs per win used only to express decision runs in wins (season values run 9-10.5)
VALUED = ["ibb", "steal", "bunt", "ph", "leave_in", "lineup", "plat_bat", "plat_rel", "pen_align"]
RATES = ["r_ibb", "r_steal", "r_bunt", "r_ph", "r_leave_in", "sp_bf", "r_dsub", "r_dsub_lead", "reg_share", "lu_eff", "plat_bat_pts", "plat_rel_pts"]


def league(season, team):
	return np.where((season >= 2013) & (team == "HOU"), "AL", np.where(pd.Series(team).isin(AL), "AL", "NL"))


def agg_dec(G: pd.DataFrame, keys: list[str], platv: float) -> pd.DataFrame:
	"""Decision measures per group, per 162 games (runs for valued families), before league centring."""
	s = G.groupby(keys).sum(numeric_only=True)
	g = G.groupby(keys).size().astype(float)
	k = 162.0 / g
	o = pd.DataFrame(index=s.index)
	o["gd"] = g
	for f in ["ibb", "steal", "bunt", "ph", "leave_in"]:
		o[f] = s["g_" + f] * k
		o["r_" + f] = s["n_" + f] / g
	o["lineup"] = s.lu_gain * k
	o["lu_eff"] = s.lu_gain / s.lu_best
	n = s.bL + s.bR + s.bB
	exp = s.bB + s.bL * s.vR / n + s.bR * s.vL / n
	o["plat_bat_pts"] = (s.adv - exp) / n * 100
	o["plat_bat"] = (s.adv - exp) * platv * k
	o["plat_rel_pts"] = s.rel_same_x / s.rel_pa * 100
	o["plat_rel"] = s.rel_same_x * platv * k
	o["pen_align"] = s.pen_align * k
	o["sp_bf"] = s.sp_bf / g
	o["r_dsub"] = s.dsub / g
	o["r_dsub_lead"] = s.dsub_lead / g
	return o


def load(min_g: int = 100):
	"""Stint table: residuals + decision measures (league-season centred), 2020 dropped, stints of min_g+ games."""
	T = pd.read_parquet(SCR / "stints.parquet")
	M = pd.read_parquet(SCR / "manager_games.parquet")
	G = pd.read_parquet(SCR / "game_dec.parquet").merge(M[["gid", "team", "mstint", "gnum"]], on=["gid", "team"])
	platv = json.load(open(SCR / "platoon_value.json"))["platoon_runs_per_pa"]
	D = agg_dec(G, ["mstint"], platv)
	G["odd"] = G.gnum % 2
	H = agg_dec(G, ["mstint", "odd"], platv)
	# regulars' start share: the eight most-started position players of the stint
	S = pd.read_parquet(SCR / "starters.parquet").merge(M[["gid", "team", "mstint", "gnum"]], on=["gid", "team"])
	S = S[S.bat_f != 1]
	S["odd"] = S.gnum % 2
	c = S.groupby(["mstint", "batter"]).size().rename("n").reset_index()
	c["rk"] = c.groupby("mstint").n.rank(method="first", ascending=False)
	top = c[c.rk <= 8]
	D["reg_share"] = top.groupby("mstint").n.sum() / (8 * D.gd)
	Sh = S.merge(top[["mstint", "batter"]], on=["mstint", "batter"]).groupby(["mstint", "odd"]).size()
	H["reg_share"] = Sh.reindex(H.index) / (8 * H.gd)
	T = T.join(D, on="mstint")
	T["fr"] = T.team.replace(FR)
	T["lg"] = league(T.season.to_numpy(), T.team.to_numpy())
	T["total"] = T[VALUED].sum(axis=1, min_count=len(VALUED))
	H["total"] = H[VALUED].sum(axis=1, min_count=len(VALUED))
	T = T[(T.season != 2020) & (T.g >= min_g)].reset_index(drop=True)
	# centring: residuals by season, decisions by season and league (pitchers batting changes bunts, walks, pinch hitters)
	for c_ in ["A", "E", "L1", "L2", "Lctx"]:
		T[c_ + "_raw"] = T[c_]
		T[c_] = T[c_] - T.groupby("season")[c_].transform(lambda x: np.average(x, weights=T.loc[x.index, "g"]))
	H = H.reset_index().merge(T[["mstint", "season", "lg"]], on="mstint")
	for c_ in VALUED + RATES + ["total"]:
		mu = T.groupby(["season", "lg"])[c_].transform("mean")
		H[c_] = H[c_] - H.mstint.map(dict(zip(T.mstint, mu)))
		T[c_] = T[c_] - mu
	return T, H


def pairs(T: pd.DataFrame):
	"""Index pairs (i, j) into T: 'stay' same manager and club in consecutive seasons; 'succ' same club, different manager,
	consecutive seasons; 'move' same manager, his last stint with one club and his first with the next club."""
	stay, succ, move = [], [], []
	T = T.reset_index(drop=True)
	bykey = {}
	for i, r in T.iterrows():
		bykey.setdefault((r.fr, r.season), []).append(i)
	for i, r in T.iterrows():
		for j in bykey.get((r.fr, r.season + 1), []) + (bykey.get((r.fr, 2021), []) if r.season == 2019 else []):
			(stay if T.mgr[j] == r.mgr else succ).append((i, j))
	for m, d in T.sort_values(["season", "inseason"]).groupby("mgr"):
		idx = d.index.to_list()
		for a, b in zip(idx[:-1], idx[1:]):
			if T.fr[a] != T.fr[b]:
				move.append((a, b))
	return np.array(stay), np.array(succ), np.array(move)


def corr_ci(x, y, cl=None, nb=2000, seed=1):
	"""Pearson r with a bootstrap interval (resampling clusters when given)."""
	x, y = np.asarray(x, float), np.asarray(y, float)
	ok = np.isfinite(x) & np.isfinite(y)
	x, y = x[ok], y[ok]
	r = float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 else np.nan
	rng = np.random.default_rng(seed)
	if cl is None:
		groups = [np.array([i]) for i in range(len(x))]
	else:
		cl = np.asarray(cl)[ok]
		groups = [np.where(cl == c)[0] for c in pd.unique(cl)]
	bs = []
	for _ in range(nb):
		k = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
		if len(k) > 2 and np.std(x[k]) > 0 and np.std(y[k]) > 0:
			bs.append(np.corrcoef(x[k], y[k])[0, 1])
	lo, hi = np.percentile(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
	return dict(r=round(r, 3), lo=round(float(lo), 3), hi=round(float(hi), 3), n=int(len(x)))


def ols(X, y, w=None):
	X = np.column_stack([np.ones(len(y)), X])
	if w is not None:
		sw = np.sqrt(w)
		X, y = X * sw[:, None], y * sw
	return np.linalg.lstsq(X, y, rcond=None)[0]
