"""Shared helpers: data loading and a crossed ridge (partial-pooling) linear model.

The model is   y_i = context_i + sum_f b_f[level_f(i)] + e_i,   weights w_i,
fit by weighted least squares with a ridge penalty lambda_f * sum b_f^2 on each
player factor (context terms are effectively unpenalized). With y a 0/1 outcome
this is a linear probability model; lambda_f in units of "trials" is the usual
partial-pooling prior strength, about p(1-p)/tau_f^2 where tau_f is the SD of the
true effects. Solved with scipy's LSQR by scaling each factor's columns by
1/sqrt(lambda_f) and using damp=1.
"""
import numpy as np, pandas as pd
import scipy.sparse as sp
from scipy.sparse.linalg import lsqr

SCR = "poc/value-discovery/agents/battery-running/scratch"
TRAIN = list(range(1998, 2015))
TEST = [y for y in range(2015, 2026) if y != 2020]


def load(years, cols=None, filt=None):
	out = []
	for y in years:
		d = pd.read_parquet(f"{SCR}/rows_{y}.parquet", columns=cols)
		if filt is not None:
			d = filt(d)
		out.append(d)
	return pd.concat(out, ignore_index=True)


def fit(df, y, w, factors, ctx, ctx_scale=100.0, iters=400):
	"""factors: {name: (column, lambda)}; ctx: list of categorical columns.
	Returns (effects {name: Series indexed by level}, fitted array, intercept)."""
	n = len(df)
	yv = df[y].to_numpy(float) if isinstance(y, str) else np.asarray(y, float)
	wv = np.ones(n) if w is None else (df[w].to_numpy(float) if isinstance(w, str) else np.asarray(w, float))
	mu = np.average(yv, weights=wv)
	blocks, meta = [], []
	for name, (col, lam) in factors.items():
		codes, uniq = pd.factorize(df[col], sort=False)
		ok = codes >= 0
		m = sp.csr_matrix((np.full(ok.sum(), 1 / np.sqrt(lam)), (np.nonzero(ok)[0], codes[ok])), shape=(n, len(uniq)))
		blocks.append(m); meta.append((name, uniq, 1 / np.sqrt(lam)))
	for col in ctx:
		codes, uniq = pd.factorize(df[col], sort=False)
		m = sp.csr_matrix((np.full(n, ctx_scale), (np.arange(n), codes)), shape=(n, len(uniq)))
		blocks.append(m); meta.append((col, uniq, ctx_scale))
	X = sp.hstack(blocks).tocsr()
	sw = np.sqrt(wv)
	Xw = sp.diags(sw) @ X
	b = lsqr(Xw, sw * (yv - mu), damp=1.0, iter_lim=iters, atol=1e-10, btol=1e-10)[0]
	fitted = mu + X @ b
	eff, k = {}, 0
	for name, uniq, sc in meta:
		eff[name] = pd.Series(b[k:k + len(uniq)] * sc, index=uniq)
		k += len(uniq)
	return eff, fitted, mu


def wcorr(a, b, w):
	a, b, w = map(np.asarray, (a, b, w))
	am, bm = np.average(a, weights=w), np.average(b, weights=w)
	c = np.average((a - am) * (b - bm), weights=w)
	return c / np.sqrt(np.average((a - am) ** 2, weights=w) * np.average((b - bm) ** 2, weights=w))


def wcov(a, b, w):
	a, b, w = map(np.asarray, (a, b, w))
	return np.average((a - np.average(a, weights=w)) * (b - np.average(b, weights=w)), weights=w)


def boot_ci(fn, n_items, B=500, seed=7):
	"""Percentile bootstrap over items (players, team-seasons): fn(index array)->scalar or array."""
	rng = np.random.default_rng(seed)
	vals = np.array([fn(rng.integers(0, n_items, n_items)) for _ in range(B)])
	return np.percentile(vals, [2.5, 97.5], axis=0)


def odd_day(df):
	return (df["date"].astype(np.int64) % 2).to_numpy()


# ---------------------------------------------------------------- generic tests
def counts_by(df, col, w=None):
	return (df.groupby(col)[w].sum() if w else df.groupby(col).size())


def varcomp(df, y, w, factors, ctx, min_n, lam0=20.0):
	"""True-effect variance tau^2 per factor from odd/even-day split halves:
	fit each half with a weak ridge (lam0 trials), then tau^2 = weighted covariance
	of the two halves' effects over levels with >= min_n[f] weight in both halves.
	Returns {f: (tau2, r_halves, n_levels, frame)}; frame has per-level a, b, wt."""
	odd = odd_day(df) == 1
	fs = {k: (c, lam0) for k, (c, _) in factors.items()}
	ea, _, _ = fit(df[odd], y, w, fs, ctx)
	eb, _, _ = fit(df[~odd], y, w, fs, ctx)
	out = {}
	for k, (c, _) in factors.items():
		na = counts_by(df[odd], c, w); nb = counts_by(df[~odd], c, w)
		fr = pd.DataFrame({"a": ea[k], "b": eb[k], "na": na, "nb": nb}).dropna()
		fr = fr[(fr.na >= min_n[k]) & (fr.nb >= min_n[k])]
		fr["wt"] = 2 / (1 / fr.na + 1 / fr.nb)
		out[k] = (wcov(fr.a, fr.b, fr.wt), wcorr(fr.a, fr.b, fr.wt), len(fr), fr)
	return out


def split_half(df, y, w, factors, ctx, min_n):
	"""Odd/even-day reliability with the tuned ridge: weighted r per factor."""
	odd = odd_day(df) == 1
	ea, _, _ = fit(df[odd], y, w, factors, ctx)
	eb, _, _ = fit(df[~odd], y, w, factors, ctx)
	res = {}
	for k, (c, _) in factors.items():
		na = counts_by(df[odd], c, w); nb = counts_by(df[~odd], c, w)
		fr = pd.DataFrame({"a": ea[k], "b": eb[k], "na": na, "nb": nb}).dropna()
		fr = fr[(fr.na >= min_n[k]) & (fr.nb >= min_n[k])]
		res[k] = (wcorr(fr.a, fr.b, 2 / (1 / fr.na + 1 / fr.nb)), len(fr))
	return res, ea, eb


def season_fits(df, y, w, factors, ctx, seasons):
	"""Fit each season separately; return {season: effects}."""
	return {s: fit(df[df.season == s], y, w, factors, ctx)[0] for s in seasons}


def main_team(df, col, w=None):
	"""Each player's main fielding team per season (most weight)."""
	g = df.groupby(["season", col, "pt_s"])[w].sum() if w else df.groupby(["season", col, "pt_s"]).size()
	g = g.rename("n").reset_index().sort_values("n").drop_duplicates(["season", col], keep="last")
	return g.set_index(["season", col]).pt_s.str[:3]


def mover_test(df, w, fits, fac, col, min_n, B=500):
	"""Year-to-year r of a factor's per-season effects for stayers vs movers
	(main team differs between t and t+1). Bootstrap CI over player-pairs."""
	mt = main_team(df, col, w)
	n = (df.groupby(["season", col])[w].sum() if w else df.groupby(["season", col]).size())
	rows = []
	ss = sorted(fits)
	for s in ss:
		if s + 1 not in fits:
			continue
		a, b = fits[s][fac], fits[s + 1][fac]
		for p in a.index.intersection(b.index):
			na, nb = n.get((s, p), 0), n.get((s + 1, p), 0)
			if na >= min_n and nb >= min_n:
				rows.append((s, p, a[p], b[p], 2 / (1 / na + 1 / nb), mt.get((s, p)) != mt.get((s + 1, p))))
	fr = pd.DataFrame(rows, columns=["s", "p", "a", "b", "wt", "moved"])
	out = {}
	for lab, sub in [("stayers", fr[~fr.moved]), ("movers", fr[fr.moved])]:
		sub = sub.reset_index(drop=True)
		r = wcorr(sub.a, sub.b, sub.wt)
		ci = boot_ci(lambda ix: wcorr(sub.a.values[ix], sub.b.values[ix], sub.wt.values[ix]), len(sub), B)
		out[lab] = (r, ci, len(sub))
	return out, fr


def names():
	import glob
	fs = glob.glob("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/people-*.csv")
	r = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam", "name_first", "name_last"], dtype=str) for f in fs])
	r = r.dropna(subset=["key_retro"])
	return (r.name_first.fillna("") + " " + r.name_last.fillna("")).set_axis(r.key_retro).to_dict()


def share(vc_p, vc_c, B=1000, seed=11):
	"""Pitcher share tau_p^2/(tau_p^2+tau_c^2) with a bootstrap over pitchers and catchers
	(each resampled independently from its split-half frame)."""
	fp, fc = vc_p[3], vc_c[3]
	rng = np.random.default_rng(seed)
	s0 = vc_p[0] / (vc_p[0] + vc_c[0])
	vals = []
	for _ in range(B):
		a = fp.iloc[rng.integers(0, len(fp), len(fp))]
		b = fc.iloc[rng.integers(0, len(fc), len(fc))]
		tp, tc = max(wcov(a.a, a.b, a.wt), 0), max(wcov(b.a, b.b, b.wt), 0)
		vals.append(tp / (tp + tc) if tp + tc > 0 else np.nan)
	return s0, np.nanpercentile(vals, [2.5, 97.5])


def within_test(df, y, w, factors, ctx, fits, grp="pitcher", tgt="catcher", min_cell=15, B=500):
	"""Same-pitcher-different-catcher test (or the reverse with grp/tgt swapped).
	For each season s: fit the model WITHOUT the target factor, take residuals, average
	them per (group player, target player) cell; predictor = the target player's effect
	from the separate fits of seasons s-1 and s+1 (never season s). Both demeaned
	within the group player's season. Slope ~1: the target effect is real and carries
	to new partners; ~0: it is not. Bootstrap over group-player-seasons."""
	gcol, tcol = factors[grp][0], factors[tgt][0]
	fs = {k: v for k, v in factors.items() if k != tgt}
	parts = []
	for s in sorted(fits):
		pred = []
		for t in (s - 1, s + 1):
			if t in fits:
				pred.append(fits[t][tgt])
		if not pred:
			continue
		pr = pd.concat(pred, axis=1).mean(axis=1)
		sub = df[df.season == s]
		_, fitted, _ = fit(sub, y, w, fs, ctx)
		yy = sub[y].to_numpy(float) if isinstance(y, str) else y
		ww = np.ones(len(sub)) if w is None else sub[w].to_numpy(float)
		c = pd.DataFrame({"g": sub[gcol].values, "t": sub[tcol].values, "rw": (yy - fitted) * ww, "w": ww})
		c = c.groupby(["g", "t"], as_index=False).sum()
		c = c[c.w >= min_cell]
		c["r"] = c.rw / c.w
		c["x"] = c.t.map(pr)
		c = c.dropna(subset=["x"])
		c = c[c.groupby("g").t.transform("size") >= 2]
		for col in ["r", "x"]:
			m = (c[col] * c.w).groupby(c.g).transform("sum") / c.w.groupby(c.g).transform("sum")
			c[col + "d"] = c[col] - m
		c["gs"] = c.g + str(s)
		parts.append(c)
	c = pd.concat(parts, ignore_index=True)
	gs = c.gs.unique(); idx = {g: c.index[c.gs == g].to_numpy() for g in gs}
	def slope(ix):
		return (c.w.values[ix] * c.xd.values[ix] * c.rd.values[ix]).sum() / (c.w.values[ix] * c.xd.values[ix] ** 2).sum()
	allix = c.index.to_numpy()
	rng = np.random.default_rng(5)
	bs = []
	for _ in range(B):
		pick = rng.integers(0, len(gs), len(gs))
		bs.append(slope(np.concatenate([idx[gs[i]] for i in pick])))
	return slope(allix), np.percentile(bs, [2.5, 97.5]), len(gs), len(c)
