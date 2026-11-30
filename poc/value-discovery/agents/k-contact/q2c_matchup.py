"""Question 2 (matchups): is strikeout tendency an exception to "batter + pitcher is additive"?

A. Strikeout probability. logit P(K) = a + b0*league + b1*batter + b2*pitcher + b3*batter*pitcher, where
   batter / pitcher are each man's season K rate in his OTHER games (leave-this-game-out), as log-odds
   relative to the league's. The odds-ratio ("log5") rule says b1 = b2 = 1, b3 = 0 [memory].
B. Run value. dre = a + quality terms + c_bk*zb + c_pk*zp + c_x*zb*zp (+ c_q*bq*pq, + c_h*zh*zp), where zb, zp
   are standardised K log-odds, bq / pq the batter's and pitcher's leave-this-game-out run value per PA,
   zh the batter's standardised home-run log-odds. c_x < 0 would mean a strikeout hitter loses more than
   the additive model says against strikeout pitchers (so a contact hitter "holds his value").
C. October-type matchups: the same slopes inside the best quarter of pitchers (by pq) against the rest.

Sample: non-pitcher batters, no intentional walks or bunts, batter and pitcher both with 200+ PA that
season. Fit 1998-2014; confirm 2015-2025 without 2020; 2023-2025 shown. Intervals: bootstrap over dates.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q2c_matchup.py
Writes results/q2c_matchup.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import RES, SEED, ci, load_pa  # noqa: E402

rng = np.random.default_rng(SEED)
NB = 60


def logit(p):
	p = np.clip(p, 0.01, 0.99)
	return np.log(p / (1 - p))


def irls(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None, it: int = 8) -> np.ndarray:
	b = np.zeros(X.shape[1])
	b[0] = logit(y.mean())
	for _ in range(it):
		p = 1 / (1 + np.exp(-(X @ b)))
		v = p * (1 - p) * (1 if w is None else w)
		g = X.T @ ((y - p) * (1 if w is None else w))
		H = (X * v[:, None]).T @ X
		b = b + np.linalg.solve(H, g)
	return b


def wols(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
	Xw = X * w[:, None]
	return np.linalg.solve(Xw.T @ X, Xw.T @ y)


def main() -> None:
	d = load_pa(cols=["season", "gid", "date", "batter", "pitcher", "bat_f", "ev0", "fam", "dre"])
	d = d[(d.bat_f != 1) & (d.ev0 != "IBB") & (d.fam != "B") & (d.season != 2020)].reset_index(drop=True)
	d["k"] = (d.ev0 == "K").astype(float)
	d["hr"] = (d.ev0 == "HR").astype(float)
	for who in ("batter", "pitcher"):
		gs = d.groupby(["season", who])
		gg = d.groupby(["season", who, "gid"])
		n = gs.k.transform("size") - gg.k.transform("size")
		d[who[0] + "n"] = gs.k.transform("size")
		d[who[0] + "k"] = (gs.k.transform("sum") - gg.k.transform("sum")) / n.clip(lower=1)
		d[who[0] + "q"] = (gs.dre.transform("sum") - gg.dre.transform("sum")) / n.clip(lower=1)
		if who == "batter":
			d["bh"] = (gs.hr.transform("sum") - gg.hr.transform("sum")) / n.clip(lower=1)
	d = d[(d.bn >= 200) & (d.pn >= 200)].reset_index(drop=True)
	lg = d.groupby("season").k.transform("mean")
	d["lgl"] = logit(lg) - logit(d.k.mean())
	d["lb"] = logit(d.bk) - logit(lg)
	d["lp"] = logit(d.pk) - logit(lg)
	fit = d.season <= 2014
	sb, sp = d.lb[fit].std(), d.lp[fit].std()
	d["zb"], d["zp"] = d.lb / sb, d.lp / sp
	lh = logit(np.clip(d.bh, 0.002, 0.2)) - logit(d.groupby("season").hr.transform("mean"))
	d["zh"] = (lh - lh[fit].mean()) / lh[fit].std()
	d["bqc"] = d.bq - d.groupby("season").bq.transform("mean")
	d["pqc"] = d.pq - d.groupby("season").pq.transform("mean")
	out = {"n_pa": {"fit 1998-2014": int(fit.sum()), "test 2015-2025": int((~fit).sum()), "2023-2025": int((d.season >= 2023).sum())}, "sd_logodds_fit": {"batter": round(float(sb), 3), "pitcher": round(float(sp), 3)}}
	XA = np.column_stack([np.ones(len(d)), d.lgl, d.lb, d.lp, d.lb * d.lp])
	XB = np.column_stack([np.ones(len(d)), d.bqc, d.pqc, d.zb, d.zp, d.zb * d.zp, d.bqc * d.pqc * 1000, d.zh, d.zh * d.zp])
	nmB = ["const", "batter quality", "pitcher quality", "batter K (per SD)", "pitcher K (per SD)", "K x K (runs per PA per SD x SD)", "quality x quality (x1000)", "batter HR (per SD)", "batter HR x pitcher K"]
	y, v = d.k.to_numpy(), d.dre.to_numpy()
	dt, _ = pd.factorize(d.season * 100000 + d.date % 100000)
	eras = {"fit 1998-2014": fit.to_numpy(), "test 2015-2025": (~fit).to_numpy(), "2023-2025": (d.season >= 2023).to_numpy()}
	bA_fit = irls(XA[eras["fit 1998-2014"]], y[eras["fit 1998-2014"]])
	bA_fit_add = irls(XA[eras["fit 1998-2014"]][:, :4], y[eras["fit 1998-2014"]])
	A, B, C = {}, {}, {}
	for era, m in eras.items():
		Xa, Xb, ya, va, da = XA[m], XB[m], y[m], v[m], dt[m]
		ud, inv = np.unique(da, return_inverse=True)
		ba, bb = irls(Xa, ya), wols(Xb, va, np.ones(len(va)))
		# held-out gain of the product term, both models frozen from the fit era
		p1 = 1 / (1 + np.exp(-(Xa @ bA_fit)))
		p0 = 1 / (1 + np.exp(-(Xa[:, :4] @ bA_fit_add)))
		ll = (ya * np.log(p1) + (1 - ya) * np.log(1 - p1)) - (ya * np.log(p0) + (1 - ya) * np.log(1 - p0))
		top = d.pqc.to_numpy()[m] <= np.quantile(d.pqc.to_numpy()[m], 0.25)
		Xc = np.column_stack([np.ones(len(va)), d.bqc.to_numpy()[m], d.zb.to_numpy()[m]])

		def oct_(w):
			t = wols(Xc[top], va[top], w[top])
			r = wols(Xc[~top], va[~top], w[~top])
			return np.array([t[2], r[2], t[2] - r[2], t[1], r[1]])

		c0 = oct_(np.ones(len(va)))
		bsa, bsb, bsl, bsc = [], [], [], []
		for _ in range(NB):
			w = np.bincount(rng.integers(0, len(ud), len(ud)), minlength=len(ud)).astype(float)[inv]
			bsa.append(irls(Xa, ya, w, it=6))
			bsb.append(wols(Xb, va, w))
			bsl.append((ll * w).sum() / w.sum() * 1000)
			bsc.append(oct_(w))
		bsa, bsb, bsc = np.array(bsa), np.array(bsb), np.array(bsc)
		A[era] = {n_: {"coef": round(float(ba[i]), 4), "ci": ci(bsa[:, i])} for i, n_ in enumerate(["const", "league", "batter", "pitcher", "batter x pitcher"])}
		A[era]["heldout_loglik_gain_per_1000_PA_of_product_term (fit-era coefficients)"] = {"gain": round(float(ll.mean() * 1000), 4), "ci": ci(bsl)}
		# what the product term means on the probability scale for an extreme pair
		lgk = float(ya.mean())
		for lab, zb_, zp_ in (("high-K hitter (+2 SD) vs high-K pitcher (+1.3 SD)", 2, 1.3), ("contact hitter (-2 SD) vs high-K pitcher (+1.3 SD)", -2, 1.3)):
			x1 = np.array([1, 0, zb_ * sb, zp_ * sp, zb_ * sb * zp_ * sp])
			pk = 1 / (1 + np.exp(-(x1 @ ba + (logit(lgk) - ba[0]) * 0)))
			x0 = x1.copy()
			x0[4] = 0
			A[era][lab] = {"P(K) with product": round(float(1 / (1 + np.exp(-(x1 @ ba)))), 4), "P(K) without": round(float(1 / (1 + np.exp(-(x0 @ ba)))), 4)}
		B[era] = {n_: {"coef": round(float(bb[i]), 5), "ci": [round(float(np.percentile(bsb[:, i], 2.5)), 5), round(float(np.percentile(bsb[:, i], 97.5)), 5)]} for i, n_ in enumerate(nmB)}
		C[era] = {k: {"slope": round(float(c0[i]), 5), "ci": [round(float(np.percentile(bsc[:, i], 2.5)), 5), round(float(np.percentile(bsc[:, i], 97.5)), 5)]} for i, k in enumerate(["batter K slope vs best-quarter pitchers (runs per PA per SD)", "batter K slope vs the rest", "difference", "batter quality slope vs best quarter", "batter quality slope vs the rest"])}
		# size of the non-additive part per hitter-season: sum over his actual PAs of c_x * zb * zp
		dd = d[m]
		inter = bb[5] * dd.zb * dd.zp
		ps = pd.DataFrame({"x": inter, "zb": dd.zb, "pa": 1.0}).groupby([dd.season, dd.batter]).sum()
		ps = ps[ps.pa >= 400]
		B[era]["non-additive K runs per hitter-season (400+ PA), using this era's coefficient"] = {"sd": round(float(ps.x.std()), 3), "min": round(float(ps.x.min()), 3), "max": round(float(ps.x.max()), 3), "n": int(len(ps))}
		B[era]["extreme hitter (+2 SD K), 600 PA all against +1.3 SD K pitchers, runs"] = {"point": round(float(bb[5] * 2 * 1.3 * 600), 2), "ci": [round(float(np.percentile(bsb[:, 5], 2.5) * 2 * 1.3 * 600), 2), round(float(np.percentile(bsb[:, 5], 97.5) * 2 * 1.3 * 600), 2)]}
		B[era]["same, 60 PA (a long October)"] = round(float(bb[5] * 2 * 1.3 * 60), 3)
		print(era, "A:", {k: (x["coef"], x["ci"]) for k, x in A[era].items() if "coef" in x}, A[era]["heldout_loglik_gain_per_1000_PA_of_product_term (fit-era coefficients)"])
		print("   B:", {k: (x["coef"], x["ci"]) for k, x in B[era].items() if isinstance(x, dict) and "coef" in x})
		print("   C:", C[era], flush=True)
	out["A_strikeout_probability"] = A
	out["B_run_value"] = B
	out["C_best_quarter_pitchers"] = C
	(RES / "q2c_matchup.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
