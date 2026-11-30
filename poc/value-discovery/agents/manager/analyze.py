"""Manager study: do the same managers sit in the gaps, do measurable decisions carry it, and do decisions explain residuals?

Reads scratch tables from managers.py, resid.py, dec.py.  Writes results/summary.json and small csv tables.
Fit 1998-2014, confirm 2015-2025; 2020 dropped everywhere.  Seeds fixed.
Run from the worktree root, one part at a time (each under 10 minutes): python3 poc/value-discovery/agents/manager/analyze.py 1 | 2 | 5
(part 2 also runs part 3; each writes results/summary_part<N>.json)
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
	os.environ.setdefault(_v, "1")  # one core: the machine is shared
import json
import warnings

import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.linalg import solve_triangular

import sys

import lib

PARTS = sys.argv[1:] or ["1", "2", "5"]

warnings.simplefilter("ignore")
OUT = {}
RNG = np.random.default_rng(20261130)
YS = ["A", "E", "L1", "L2", "A_adj", "E_adj"]


def wmean(x, w):
	return float(np.sum(x * w) / np.sum(w))


# ------------------------------------------------------------------ variance components (maximum likelihood, numpy)
def vc_fit(y, g, K, fix0=None, start=None):
	"""y ~ N(0, sum_k s_k^2 K_k + s_e^2 diag(162/g)).  K: list of 0/1 'same group' matrices.  fix0: (index, value) to pin one variance."""
	n = len(y)
	D = np.diag(162.0 / g)

	def nll(th):
		v = np.exp(th)
		if fix0 is not None:
			v = np.insert(v, fix0[0], fix0[1])
		V = sum(vk * Kk for vk, Kk in zip(v[:-1], K)) + v[-1] * D
		try:
			L = np.linalg.cholesky(V)
		except np.linalg.LinAlgError:
			return 1e12
		a = solve_triangular(L, y, lower=True)
		return float(np.sum(np.log(np.diag(L))) + 0.5 * a @ a)

	k = len(K) + 1 - (fix0 is not None)
	best = None
	starts = [np.log(np.r_[np.full(k - 1, 0.3), np.var(y)])] if start is None else [start]
	for s0 in starts:
		r = optimize.minimize(nll, s0, method="L-BFGS-B", bounds=[(-12, 6)] * k, options={"maxiter": 60})
		if best is None or r.fun < best.fun:
			best = r
	v = np.exp(best.x)
	if fix0 is not None:
		v = np.insert(v, fix0[0], fix0[1])
	return v, best.fun


def vc(T, col, names=("mgr", "fr", "frblock"), profile=True):
	y = T[col].to_numpy()
	g = T.g.to_numpy()
	K = [(T[n].to_numpy()[:, None] == T[n].to_numpy()[None, :]).astype(float) for n in names]
	v, f = vc_fit(y, g, K)
	if not profile:
		return {"sd_" + n: round(float(np.sqrt(vk)), 2) for n, vk in zip(names, v[:-1])} | {"sd_noise_full_season": round(float(np.sqrt(v[-1])), 2)}, v, K
	warm = np.log(np.maximum(v[1:], 1e-5))
	v0, f0 = vc_fit(y, g, K, fix0=(0, 1e-10), start=warm)
	f = min(f, f0)
	lr = max(2 * (f0 - f), 0.0)
	# profile interval for the manager variance (SD grid 0 to 3 wins in steps of 0.25)
	grid = np.linspace(0, 3.0, 13) ** 2
	prof = np.array([vc_fit(y, g, K, fix0=(0, max(s, 1e-10)), start=warm)[1] for s in grid])
	inside = grid[2 * (prof - f) <= 3.84]
	res = {"sd_" + n: round(float(np.sqrt(vk)), 2) for n, vk in zip(names, v[:-1])}
	res.update(sd_noise_full_season=round(float(np.sqrt(v[-1])), 2), lr_manager=round(lr, 2), p_manager=round(float(0.5 * stats.chi2.sf(lr, 1)), 4),
			   sd_mgr_95=[round(float(np.sqrt(inside.min())), 2), round(float(np.sqrt(inside.max())), 2)] if len(inside) else None, n=int(len(y)))
	return res, v, K


def pair_stats(T, col, st, su, mv):
	y = T[col].to_numpy()
	m = T.mgr.to_numpy()
	o = {"stay (same manager, same club, next season)": lib.corr_ci(y[st[:, 0]], y[st[:, 1]], m[st[:, 0]]),
		 "successor (same club, new manager, next season)": lib.corr_ci(y[su[:, 0]], y[su[:, 1]], T.fr.to_numpy()[su[:, 0]]),
		 "mover (same manager, last season old club -> first season new club)": lib.corr_ci(y[mv[:, 0]], y[mv[:, 1]], m[mv[:, 0]])}
	return o


def mover_table(T, col, span=3):
	"""One row per move: manager's g-weighted mean over his last `span` stints with the old club, his first `span` with the new club,
	the new club's mean in the `span` seasons before he came (other managers), the old club's mean in the `span` seasons after he left."""
	rows = []
	T = T.sort_values(["season", "inseason"]).reset_index(drop=True)
	for m, d in T.groupby("mgr"):
		runs = (d.fr != d.fr.shift()).cumsum()
		blocks = [b for _, b in d.groupby(runs)]
		for a, b in zip(blocks[:-1], blocks[1:]):
			old, new = a.tail(span), b.head(span)
			s0, s1 = int(new.season.iloc[0]), int(old.season.iloc[-1])
			cp = T[(T.fr == new.fr.iloc[0]) & (T.season < s0) & (T.season >= s0 - span) & (T.mgr != m)]
			lb = T[(T.fr == old.fr.iloc[0]) & (T.season > s1) & (T.season <= s1 + span) & (T.mgr != m)]
			rows.append(dict(mgr=m, old=wmean(old[col], old.g), new=wmean(new[col], new.g), n_old=len(old), n_new=len(new),
							 club_prior=wmean(cp[col], cp.g) if len(cp) else np.nan, left_behind=wmean(lb[col], lb.g) if len(lb) else np.nan))
	return pd.DataFrame(rows)


def mover_stats(T, col, nb=2000):
	mt = mover_table(T, col).dropna(subset=["old", "new"])
	o = {"n_moves": int(len(mt)), "r_old_new": lib.corr_ci(mt.old, mt.new, mt.mgr)}
	o["r_old_leftbehind (club keeps it after he leaves)"] = lib.corr_ci(mt.old, mt.left_behind, mt.mgr)
	o["r_clubprior_new (club had it before he came)"] = lib.corr_ci(mt.club_prior, mt.new, mt.mgr)
	c = mt.dropna(subset=["club_prior"])
	if len(c) > 10:
		X, yv = c[["old", "club_prior"]].to_numpy(), c.new.to_numpy()
		b = lib.ols(X, yv)
		rng = np.random.default_rng(3)
		bs = np.array([lib.ols(X[k], yv[k]) for k in (rng.integers(0, len(c), len(c)) for _ in range(nb))])
		lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
		o["new ~ manager_old + club_prior"] = {"manager_old": [round(b[1], 2), round(lo[1], 2), round(hi[1], 2)], "club_prior": [round(b[2], 2), round(lo[2], 2), round(hi[2], 2)], "n": int(len(c))}
	# manager-specific variance = covariance of the same manager's value across clubs
	rng = np.random.default_rng(4)
	x, yv = mt.old.to_numpy(), mt.new.to_numpy()
	cov = float(np.cov(x, yv)[0, 1])
	bs = [np.cov(x[k], yv[k])[0, 1] for k in (rng.integers(0, len(mt), len(mt)) for _ in range(nb))]
	lo, hi = np.percentile(bs, [2.5, 97.5])
	sgn = lambda v: float(np.sign(v) * np.sqrt(abs(v)))
	o["manager_sd_from_cross_club_cov (signed sqrt)"] = [round(sgn(cov), 2), round(sgn(lo), 2), round(sgn(hi), 2)]
	return o, mt


def main() -> None:
	T, H = lib.load(100)
	T["frblock"] = T.fr + "_" + ((T.season - 1998) // 7).astype(str)
	tr = T.season <= 2014
	# roster-quality adjustment: the credited total is over-spread (war-v2: slope 0.91), so good rosters carry negative residuals
	for c in ["A", "E"]:
		b = lib.ols((T.cred[tr] - 81).to_numpy(), T[c][tr].to_numpy(), T.g[tr].to_numpy())
		T[c + "_adj"] = T[c] - b[0] - b[1] * (T.cred - 81)
		OUT.setdefault("roster_slope_fit_1998_2014", {})[c] = round(float(b[1]), 3)
	st, su, mv = lib.pairs(T)
	OUT["sample"] = dict(stints_100g=int(len(T)), managers=int(T.mgr.nunique()), stay_pairs=int(len(st)), successor_pairs=int(len(su)), mover_pairs=int(len(mv)),
						 sd_per162={c: round(float(T[c].std()), 2) for c in YS})

	if "1" in PARTS:
		part1(T, st, su, mv)
	if "2" in PARTS or "3" in PARTS:
		part23(T, H)
	if "5" in PARTS:
		part5()
	for p in PARTS:
		json.dump(OUT, open(lib.RES / f"summary_part{''.join(PARTS)}.json", "w"), indent=1, default=float)
	print(json.dumps(OUT, indent=1, default=float))


def part1(T, st, su, mv):
	P1 = {}
	blups = {}
	for c in YS:
		r3, v, K = vc(T, c)
		r2, _, _ = vc(T, c, names=("mgr", "fr"), profile=False)
		print("vc done", c, r3, flush=True)
		P1[c] = {"variance_components (manager, franchise, franchise x 7-year block, noise)": r3, "variance_components (manager, franchise, noise)": r2,
				 "persistence": pair_stats(T, c, st, su, mv)}
		ms, mt = mover_stats(T, c)
		P1[c]["movers_3_season_means"] = ms
		# first three seasons -> later seasons (survivorship check)
		d = T.sort_values("season")
		d["k"] = d.groupby("mgr").cumcount()
		e = d[d.k < 3].groupby("mgr").apply(lambda x: wmean(x[c], x.g))
		l = d[d.k >= 3].groupby("mgr").apply(lambda x: wmean(x[c], x.g))
		j = pd.concat([e, l], axis=1, keys=["e", "l"]).dropna()
		P1[c]["first3_vs_later"] = lib.corr_ci(j.e, j.l)
		# raw manager z-scores and the chance count (manager labels shuffled among stints within three eras)
		y, g, m = T[c].to_numpy(), T.g.to_numpy(), T.mgr.to_numpy()
		sd = float(np.sqrt(np.average(y ** 2, weights=g)))
		era = np.digitize(T.season.to_numpy(), [2007, 2016])

		def zs(lab):
			df = pd.DataFrame({"m": lab, "yg": y * g, "g": g})
			a = df.groupby("m").sum()
			return (a.yg / a.g) / (sd / np.sqrt(a.g / 162.0)), a.g / 162.0

		z, ns = zs(m)
		big = z[ns >= 3]
		cnt, sds = [], []
		for _ in range(1000):
			lab = m.copy()
			for e_ in range(3):
				k = np.where(era == e_)[0]
				lab[k] = lab[RNG.permutation(k)]
			zp, nsp = zs(lab)
			cnt.append(int((zp[nsp >= 3].abs() > 2).sum()))
			sds.append(float(zp[nsp >= 3].std()))
		P1[c]["managers_3plus_seasons"] = int(len(big))
		P1[c]["abs_z_over_2: observed / chance mean / chance 95th pct"] = [int((big.abs() > 2).sum()), round(float(np.mean(cnt)), 1), float(np.percentile(cnt, 95))]
		P1[c]["sd_of_z: observed / chance mean / share of shuffles >= observed"] = [round(float(big.std()), 2), round(float(np.mean(sds)), 2), round(float(np.mean(np.array(sds) >= big.std())), 3)]
		# shrunk effects (BLUP under the 3-component fit)
		V = sum(vk * Kk for vk, Kk in zip(v[:-1], K)) + v[-1] * np.diag(162.0 / g)
		Vi_y = np.linalg.solve(V, y)
		u = pd.Series(v[0] * Vi_y).groupby(m).sum()
		raw = pd.DataFrame({"m": m, "yg": y * g, "g": g}).groupby("m").sum()
		blups[c] = pd.DataFrame({"shrunk_wins_per_162": u.round(2), "raw_mean": (raw.yg / raw.g).round(2), "seasons": (raw.g / 162).round(1), "z": z.round(2)})
	OUT["part1_residuals"] = P1
	lead = []
	for c in ["A", "E"]:
		b = blups[c][blups[c].seasons >= 3].sort_values("raw_mean")
		for side, x in (("lowest", b.head(5)), ("highest", b.tail(5)[::-1])):
			for name, r in x.iterrows():
				lead.append(dict(residual=c, side=side, manager=name, **r.to_dict()))
	pd.DataFrame(lead).to_csv(lib.RES / "manager_residual_leaders.csv", index=False)



def part23(T, H):
	D = T[T.season >= 1999].reset_index(drop=True)
	st2, su2, mv2 = lib.pairs(D)
	fam = []
	for f in lib.VALUED + ["total"] + lib.RATES:
		h = H.pivot(index="mstint", columns="odd", values=f).reindex(D.mstint)
		rh = lib.corr_ci(h[0], h[1], nb=500)
		rel = 2 * rh["r"] / (1 + rh["r"]) if rh["r"] > -1 else np.nan
		ps = pair_stats(D, f, st2, su2, mv2)
		ms, _ = mover_stats(D, f, nb=1000)
		reg = ms.get("new ~ manager_old + club_prior", {})
		sdm = ms["manager_sd_from_cross_club_cov (signed sqrt)"]
		row = dict(family=f, sd_obs=round(float(D[f].std()), 3), split_half_r=rh["r"], reliability_full=round(rel, 2),
				   stay_r=ps["stay (same manager, same club, next season)"]["r"], successor_r=ps["successor (same club, new manager, next season)"]["r"],
				   mover_r=ms["r_old_new"]["r"], mover_lo=ms["r_old_new"]["lo"], mover_hi=ms["r_old_new"]["hi"], n_moves=ms["n_moves"],
				   left_behind_r=ms["r_old_leftbehind (club keeps it after he leaves)"]["r"],
				   coef_manager=reg.get("manager_old", [np.nan] * 3)[0], coef_manager_lo=reg.get("manager_old", [np.nan] * 3)[1], coef_manager_hi=reg.get("manager_old", [np.nan] * 3)[2],
				   coef_club=reg.get("club_prior", [np.nan] * 3)[0], mgr_sd=sdm[0], mgr_sd_lo=sdm[1], mgr_sd_hi=sdm[2])
		fam.append(row)
	F = pd.DataFrame(fam)
	F.to_csv(lib.RES / "decision_families.csv", index=False)
	OUT["part2_decisions_note"] = "valued families in runs per 162 games (league-season centred); rates in their own units; mgr_sd = signed sqrt of the covariance of one manager's 3-season means across two clubs"

	# ---------------- 3. do decisions explain residuals?
	P3 = {}
	W = D.copy()
	for f in lib.VALUED + ["total"]:
		W[f] = W[f] / lib.RPW
	zr = (W[lib.RATES] - W[lib.RATES].mean()) / W[lib.RATES].std()
	trn, tst = (W.season <= 2014).to_numpy(), (W.season >= 2015).to_numpy()
	sets = {"nine valued families (wins)": W[lib.VALUED].to_numpy(), "total decision value (wins), one number": W[["total"]].to_numpy(), "twelve rates (z-scores)": zr.to_numpy()}
	big = tst & (W.A_raw.abs() >= np.quantile(W.A_raw[tst].abs(), 0.85)).to_numpy()
	for c in ["A", "E", "L1", "L2"]:
		y, g = W[c].to_numpy(), W.g.to_numpy()
		P3[c] = {}
		for nm, X in sets.items():
			b = lib.ols(X[trn], y[trn], g[trn])
			pred = b[0] + X @ b[1:]
			r2 = lambda k: 1 - np.sum(g[k] * (y[k] - pred[k]) ** 2) / np.sum(g[k] * y[k] ** 2)
			idx = np.where(tst)[0]
			bs = [r2(idx[RNG.integers(0, len(idx), len(idx))]) for _ in range(2000)]
			res = dict(r2_fit=round(float(r2(trn)), 3), r2_test=round(float(r2(tst)), 3), r2_test_95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
					   r2_test_biggest_misses=round(float(r2(big)), 3), n_fit=int(trn.sum()), n_test=int(tst.sum()), n_big=int(big.sum()))
			if X.shape[1] <= 9 and nm.startswith("nine"):
				res["coef_fit"] = {f: round(float(v), 2) for f, v in zip(lib.VALUED, b[1:])}
			if X.shape[1] == 1:
				res["coef_fit"] = round(float(b[1]), 2)
				res["rms_test: residual / residual minus decision wins at face value"] = [round(float(np.sqrt(np.average(y[tst] ** 2, weights=g[tst]))), 3), round(float(np.sqrt(np.average((y[tst] - X[tst, 0]) ** 2, weights=g[tst]))), 3)]
			P3[c][nm] = res
		P3[c]["r with bullpen leverage matching (fit / test)"] = [lib.corr_ci(W.pen_align[trn], y[trn], nb=1000), lib.corr_ci(W.pen_align[tst], y[tst], nb=1000)]
	OUT["part3_regressions"] = P3

	print(F.round(2).to_string())


def part5():
	Ta, _ = lib.load(1)
	Ta["W"] = Ta.real - 81
	Ta["C"] = Ta.cred - 81
	cols = ["W", "C", "A", "E", "L1", "L2"]
	ts = Ta.groupby(["fr", "season"]).apply(lambda x: pd.Series({**{c: wmean(x[c], x.g) for c in cols}, "primary": x.mgr.iloc[int(np.argmax(x.g.to_numpy()))], "last": x.sort_values("inseason").mgr.iloc[-1], "first": x.sort_values("inseason").mgr.iloc[0]})).reset_index()
	ix = ts.set_index(["fr", "season"])
	ev, noch = [], []
	for (fr, s), r in ix.iterrows():
		prev = (fr, s - 1) if s != 2021 else (fr, 2019)
		if prev not in ix.index:
			continue
		p = ix.loc[prev]
		changed = (r["first"] != p["first"]) or (p["first"] != p["last"])  # new man on opening day, or a change during the previous season
		row = {"fr": fr, "season": s, **{c + "_m1": p[c] for c in cols}, **{c + "_0": r[c] for c in cols}}
		(ev if changed else noch).append(row)
	ev, noch = pd.DataFrame(ev), pd.DataFrame(noch)
	E5 = {"changes": int(len(ev)), "no_change_pairs": int(len(noch))}
	for c in cols:
		b = lib.ols(noch[c + "_m1"].to_numpy(), noch[c + "_0"].to_numpy())
		pred = b[0] + b[1] * ev[c + "_m1"]
		diff = (ev[c + "_0"] - pred).to_numpy()
		bs = [diff[RNG.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
		se = float(ev[c + "_m1"].std() / np.sqrt(len(ev)))
		E5[c] = dict(mean_before_change=round(float(ev[c + "_m1"].mean()), 2), before_95=[round(float(ev[c + "_m1"].mean() - 1.96 * se), 2), round(float(ev[c + "_m1"].mean() + 1.96 * se), 2)], mean_after_change=round(float(ev[c + "_0"].mean()), 2),
					 expected_after_from_no_change_teams=round(float(pred.mean()), 2), change_minus_expected=[round(float(diff.mean()), 2), round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)],
					 carryover_slope_no_change=round(float(b[1]), 2))
	OUT["part5_event_study"] = E5


if __name__ == "__main__":
	main()
