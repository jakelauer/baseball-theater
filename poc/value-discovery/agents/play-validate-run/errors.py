"""Seams 2 and 3: forced errors (the "PCA effect"), infield hits and double plays avoided, play by play,
against the measured sprint speed of the batter-runner and of the lead runner.

Every ground ball in play 2016-2025 (regular season) is one row. Outcomes: reached on error, any error on the
play, a throwing error (Retrosheet '/TH'; 2017-2018 under-code it, so throwing errors use the other seasons),
an infield single, a double play. Controls: where the ball went (Retrosheet location code incl. modifiers),
who fielded it first (position), base-out state, season, batter's side, and the first fielder's own error rate
on his OTHER ground balls that season (leave-one-out, shrunk), so a fast runner is not credited for a bad
fielder. Effects are a linear probability model: controls partialled out once (Frisch-Waugh), then speed tiers
or slopes; intervals resample whole batters (or runners) 400 times. Pre-declared: estimate on odd seasons, confirm
on even seasons (2020 flagged, kept out of both). Run from the worktree root."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.HERE / "results"
OUT.mkdir(exist_ok=True)
TIERS = [-np.inf, 26.0, 27.0, 28.0, 29.0, np.inf]
TLAB = ["<26", "26-27", "27-28", "28-29", ">=29"]
ODD, EVEN = [2017, 2019, 2021, 2023, 2025], [2016, 2018, 2022, 2024]


def load() -> pd.DataFrame:
	cols = ["gid", "date", "season", "batter", "pitcher", "bathand", "single", "roe", "gdp", "othdp", "hittype", "loc", "firstf", "f2", "f7", "f8", "f9",
		"outs_pre", "s_pre", "dre", "nerr", "te", "db", "d1", "br1_pre", "br2_pre", "br3_pre", "bip", "e2",
		"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "event"]
	d = lib.load(cols=cols)
	f = pd.concat([lib.fielders(y) for y in lib.YEARS], ignore_index=True)
	for c in ["f3", "f4", "f5", "f6"]:
		d[c] = f[c].to_numpy()
	return d


def loo_rate(d: pd.DataFrame, who: np.ndarray, y: np.ndarray, k: float = 150.0) -> np.ndarray:
	"""Each row's fielder's rate of y on his other rows that season, shrunk toward the season mean."""
	key = pd.Series(who).astype(str) + "_" + d.season.astype(str).to_numpy()
	s = pd.Series(y).groupby(key.to_numpy()).transform("sum").to_numpy()
	n = pd.Series(y).groupby(key.to_numpy()).transform("size").to_numpy()
	mu = pd.Series(y).groupby(d.season.to_numpy()).transform("mean").to_numpy()
	return ((s - y) + k * mu) / ((n - 1) + k)


_CACHE: dict = {}


def partial(C: np.ndarray, Z: np.ndarray) -> np.ndarray:
	"""Residual of each column of Z on controls C (normal equations, tiny ridge; C'C cached per matrix)."""
	key = (id(C), C.shape)
	if key not in _CACHE:
		_CACHE.clear()
		_CACHE[key] = np.linalg.cholesky(C.T @ C + 1e-6 * np.eye(C.shape[1]))
	L = _CACHE[key]
	b = np.linalg.solve(L.T, np.linalg.solve(L, C.T @ Z))
	return Z - C @ b


def tier_effects(y, T, cl, rows, B=400, seed=3):
	"""Effects of tier dummies T (reference = middle tier) after controls were partialled out, with a cluster
	bootstrap. y and T are already residualised. Returns effect per tier vs the middle tier and CIs."""
	y, T, cl = y[rows], T[rows], cl[rows]
	u, inv = np.unique(cl, return_inverse=True)
	k = T.shape[1]
	TT = np.zeros((len(u), k, k))
	Ty = np.zeros((len(u), k))
	np.add.at(TT, inv, T[:, :, None] * T[:, None, :])
	np.add.at(Ty, inv, T * y[:, None])
	est = np.linalg.solve(TT.sum(0), Ty.sum(0))
	rng = np.random.default_rng(seed)
	bs = []
	for _ in range(B):
		w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)).astype(float)
		bs.append(np.linalg.solve(np.tensordot(w, TT, 1), w @ Ty))
	bs = np.array(bs)
	return est, np.percentile(bs, 2.5, axis=0), np.percentile(bs, 97.5, axis=0)


def tiers(spd: np.ndarray) -> np.ndarray:
	t = np.digitize(spd, TIERS[1:-1])
	return t  # 0..4; NaN speed -> 5 (dropped by caller)


def grounders(d: pd.DataFrame, sp: pd.Series, rep: dict) -> None:
	g = d[(d.bip == 1) & (d.hittype == "G")].reset_index(drop=True)
	g["bs"] = sp.reindex(pd.MultiIndex.from_arrays([g.batter, g.season])).to_numpy()
	g = g[g.bs.notna() & (g.season != 2020)].reset_index(drop=True)
	fid = lib.fielder_id(g)
	g["err"] = (g.nerr > 0).astype(float)
	g["thr"] = g.te.astype(float)
	g["ifh"] = ((g.single == 1) & g.firstf.between(1, 6)).astype(float)
	g["dp"] = ((g.gdp == 1) | (g.othdp == 1)).astype(float)
	g["roe"] = g.roe.astype(float)
	g["safe"] = (g.db > 0).astype(float)
	g["loo_err"] = loo_rate(g, fid, g.err.to_numpy())
	C = np.hstack([np.ones((len(g), 1)), lib.dummies(g, ["loc", "firstf", "s_pre", "season", "bathand"], 30), g[["loo_err"]].to_numpy()])
	t = tiers(g.bs.to_numpy())
	T = np.stack([(t == i).astype(float) for i in (0, 1, 3, 4)], 1)  # middle tier (27-28) is the reference
	Tr = partial(C, T)
	cl = (g.batter + g.season.astype(str)).to_numpy()
	odd, even = g.season.isin(ODD).to_numpy(), g.season.isin(EVEN).to_numpy()
	thr_ok = ~g.season.isin([2017, 2018]).to_numpy()
	out = {"n_grounders": int(len(g)), "n_batter_seasons": int(len(np.unique(cl)))}
	# run value of reaching on an error instead of being put out, same base-out state
	gg = g[(g.roe == 1) | (g.db == 0)]
	m = gg.groupby(["season", "s_pre", "roe"]).dre.mean().unstack("roe")
	dv = (m[1.0] - m[0.0]).rename("dv")
	g["dv_roe"] = g.join(dv, on=["season", "s_pre"]).dv.fillna((m[1.0] - m[0.0]).mean()).to_numpy()
	mi = g[(g.ifh == 1) | (g.db == 0)].groupby(["season", "s_pre", "ifh"]).dre.mean().unstack("ifh")
	g["dv_ifh"] = g.join((mi[1.0] - mi[0.0]).rename("dvi"), on=["season", "s_pre"]).dvi.fillna((mi[1.0] - mi[0.0]).mean()).to_numpy()
	out["run_value_roe_vs_out"] = float(g.dv_roe.mean())
	out["run_value_ifh_vs_out"] = float(g.dv_ifh.mean())
	for yname in ["roe", "err", "thr", "ifh", "safe"]:
		y = g[yname].to_numpy()
		yr = partial(C, y[:, None])[:, 0]
		res = {}
		for lab, rows in (("odd", odd), ("even", even)):
			rows = rows & thr_ok if yname == "thr" else rows
			est, lo, hi = tier_effects(yr, Tr, cl, rows)
			raw = [float(y[rows & (t == i)].mean()) for i in range(5)]
			n = [int((rows & (t == i)).sum()) for i in range(5)]
			res[lab] = {"raw_rate": dict(zip(TLAB, raw)), "n": dict(zip(TLAB, n)),
				"effect_vs_27_28": dict(zip([TLAB[i] for i in (0, 1, 3, 4)], [[float(a), float(b), float(c)] for a, b, c in zip(est, lo, hi)]))}
		out[yname] = res
		print(yname, json.dumps(res["odd"]["effect_vs_27_28"]), json.dumps(res["even"]["effect_vs_27_28"]), flush=True)
	# slope per ft/s for each outcome (all non-2020 seasons), with batter-cluster CI
	sc = (g.bs - g.groupby("season").bs.transform("mean")).to_numpy()
	sr = partial(C, sc[:, None])
	for yname in ["roe", "err", "thr", "ifh"]:
		rows = thr_ok if yname == "thr" else np.ones(len(g), bool)
		yr = partial(C, g[yname].to_numpy()[:, None])[:, 0]
		est, lo, hi = tier_effects(yr, sr, cl, rows)
		out[f"slope_per_ftps_{yname}"] = [float(est[0]), float(lo[0]), float(hi[0])]
	# home-to-first time (seconds) as the alternative speed measure for the batter-runner
	h1 = sp_h1.reindex(pd.MultiIndex.from_arrays([g.batter, g.season])).to_numpy()
	ok = np.isfinite(h1)
	hc = np.where(ok, h1 - np.nanmean(h1), 0.0)
	Cok = C[ok]
	hr_ = partial(Cok, hc[ok][:, None])
	for yname in ["roe", "ifh"]:
		yr = partial(Cok, g[yname].to_numpy()[ok][:, None])[:, 0]
		est, lo, hi = tier_effects(yr, hr_, cl[ok], np.ones(ok.sum(), bool))
		out[f"slope_per_second_h1b_{yname}"] = [float(est[0]), float(lo[0]), float(hi[0])]
	out["n_h1b"] = int(ok.sum())
	# runs per season: the speed-caused part of ROE and infield hits, credited to the batter-runner
	b_roe = out["slope_per_ftps_roe"][0]
	b_ifh = out["slope_per_ftps_ifh"][0]
	g["roe_speed_runs"] = b_roe * sc * g.dv_roe
	g["ifh_speed_runs"] = b_ifh * sc * g.dv_ifh
	ps = g.groupby(["batter", "season"]).agg(n=("roe", "size"), roe=("roe_speed_runs", "sum"), ifh=("ifh_speed_runs", "sum"), spd=("bs", "first"))
	ps = ps[ps.n >= 100]
	fast = ps[ps.spd >= 29]
	out["fastest_tier_regulars"] = {"n_player_seasons": int(len(fast)), "mean_grounders": float(fast.n.mean()),
		"roe_runs_per_season": float(fast.roe.mean()), "ifh_runs_per_season": float(fast.ifh.mean())}
	out["sd_roe_speed_runs_regulars"] = float(ps.roe.std())
	out["sd_ifh_speed_runs_regulars"] = float(ps.ifh.std())
	# where that credit comes from today: the first fielder. Per infielder-season, the speed-caused part of the
	# errors and hits he was charged with (i.e. what moves from him to the batter-runners if credited to them)
	g["fid"] = fid
	inf = g[g.firstf.between(3, 6)].groupby(["fid", "season"]).agg(n=("roe", "size"), roe=("roe_speed_runs", "sum"), ifh=("ifh_speed_runs", "sum"))
	inf = inf[inf.n >= 150]
	out["infielder_seasons"] = int(len(inf))
	out["sd_runs_moved_from_infielder_roe"] = float(inf.roe.std())
	out["sd_runs_moved_from_infielder_ifh"] = float(inf.ifh.std())
	out["max_abs_runs_moved_from_infielder_roeifh"] = float((inf.roe + inf.ifh).abs().max())
	rep["grounders"] = out


def dp_lead_runner(d: pd.DataFrame, sp: pd.Series, rep: dict) -> None:
	"""Ground balls with a runner on first and fewer than two out: batter speed vs lead-runner speed."""
	g = d[(d.bip == 1) & (d.hittype == "G") & d.br1_pre.notna() & (d.outs_pre < 2) & (d.season != 2020)].reset_index(drop=True)
	g["bs"] = sp.reindex(pd.MultiIndex.from_arrays([g.batter, g.season])).to_numpy()
	g["rs"] = sp.reindex(pd.MultiIndex.from_arrays([g.br1_pre, g.season])).to_numpy()
	g = g[g.bs.notna() & g.rs.notna()].reset_index(drop=True)
	fid = lib.fielder_id(g)
	g["err"] = (g.nerr > 0).astype(float)
	g["thr"] = g.te.astype(float)
	g["dp"] = ((g.gdp == 1) | (g.othdp == 1)).astype(float)
	g["loo_err"] = loo_rate(g, fid, g.err.to_numpy())
	C = np.hstack([np.ones((len(g), 1)), lib.dummies(g, ["loc", "firstf", "s_pre", "season", "bathand"], 30), g[["loo_err"]].to_numpy()])
	S = np.c_[g.bs - g.groupby("season").bs.transform("mean"), g.rs - g.groupby("season").rs.transform("mean")]
	Sr = partial(C, S)
	thr_ok = ~g.season.isin([2017, 2018]).to_numpy()
	out = {"n": int(len(g))}
	clb = (g.batter + g.season.astype(str)).to_numpy()
	md = g[g.dp == 1].groupby(["season", "s_pre"]).dre.mean() - g[(g.dp == 0) & (g.db == 0)].groupby(["season", "s_pre"]).dre.mean()
	out["run_value_dp_vs_single_out"] = float(md.mean())
	for yname in ["dp", "err", "thr"]:
		rows = thr_ok if yname == "thr" else np.ones(len(g), bool)
		yr = partial(C, g[yname].to_numpy()[:, None])[:, 0]
		for lab, rr in (("odd", g.season.isin(ODD).to_numpy()), ("even", g.season.isin(EVEN).to_numpy())):
			est, lo, hi = tier_effects(yr, Sr, clb, rows & rr)
			out[f"{yname}_{lab}"] = {"batter_per_ftps": [float(est[0]), float(lo[0]), float(hi[0])], "runner1_per_ftps": [float(est[1]), float(lo[1]), float(hi[1])]}
		# share of the explained speed variance that is the runner's (who should get 'DP avoided' credit)
		est, lo, hi = tier_effects(yr, Sr, clb, rows)
		comp_b, comp_r = est[0] * Sr[:, 0], est[1] * Sr[:, 1]
		tot = comp_b + comp_r
		out[f"{yname}_runner_share_of_speed_part"] = float(np.cov(comp_r, tot)[0, 1] / np.var(tot))
		print(yname, out[f"{yname}_odd"], out[f"{yname}_even"], flush=True)
	rep["dp_lead_runner"] = out


def steals(d: pd.DataFrame, sp: pd.Series, rep: dict) -> None:
	"""Steal attempts: does a faster runner draw more catcher (and other) throwing errors?"""
	rows = []
	for flag_sb, flag_cs, base in (("sb2", "cs2", "1"), ("sb3", "cs3", "2"), ("sbh", "csh", "3")):
		x = d[((d[flag_sb] == 1) | (d[flag_cs] == 1)) & (d.season != 2020)].copy()
		x["runner"] = x[f"br{base}_pre"]
		x["tgt"] = flag_sb
		rows.append(x)
	x = pd.concat(rows, ignore_index=True)
	x["rs"] = sp.reindex(pd.MultiIndex.from_arrays([x.runner, x.season])).to_numpy()
	x = x[x.rs.notna()].reset_index(drop=True)
	x["err"] = (x.nerr > 0).astype(float)
	x["e2thr"] = ((x.e2 > 0) & x.te).astype(float)
	x["loo"] = loo_rate(x, x.f2.to_numpy(), x.err.to_numpy(), k=40)
	C = np.hstack([np.ones((len(x), 1)), lib.dummies(x, ["tgt", "season", "outs_pre"], 30), x[["loo"]].to_numpy()])
	t = tiers(x.rs.to_numpy())
	T = np.stack([(t == i).astype(float) for i in (0, 1, 3, 4)], 1)
	Tr = partial(C, T)
	cl = (x.runner + x.season.astype(str)).to_numpy()
	out = {"n_attempts": int(len(x))}
	for yname in ["err", "e2thr"]:
		rows = ~x.season.isin([2017, 2018]).to_numpy() if yname == "e2thr" else np.ones(len(x), bool)
		yr = partial(C, x[yname].to_numpy()[:, None])[:, 0]
		est, lo, hi = tier_effects(yr, Tr, cl, rows)
		out[yname] = {"raw_rate": dict(zip(TLAB, [float(x[yname][rows & (t == i)].mean()) for i in range(5)])), "n": dict(zip(TLAB, [int((rows & (t == i)).sum()) for i in range(5)])),
			"effect_vs_27_28": dict(zip([TLAB[i] for i in (0, 1, 3, 4)], [[float(a), float(b), float(c)] for a, b, c in zip(est, lo, hi)]))}
	rep["steals"] = out


if __name__ == "__main__":
	d = load()
	spt = lib.speed()
	sp = spt.drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).spd
	sp_h1 = spt.drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).h1b
	rep: dict = {}
	grounders(d, sp, rep)
	dp_lead_runner(d, sp, rep)
	steals(d, sp, rep)
	(OUT / "errors.json").write_text(json.dumps(rep, indent=1))
	print(json.dumps(rep, indent=1))
