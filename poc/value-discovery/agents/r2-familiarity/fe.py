"""Small fixed-effects least squares with cluster-robust standard errors (numpy only).

ols_fe(y, X, fes, cluster) sweeps every fixed-effect set out of y and X by alternating
projections (repeated group demeaning until nothing moves), then runs ordinary least squares on
what is left (the Frisch-Waugh result: same slopes as putting every dummy in the regression).
Standard errors are clustered (Liang-Zeger sandwich) on the integer codes in `cluster`, with the
usual small-sample factor. Degrees of freedom lost to the fixed effects are ignored, which is
harmless with thousands of PAs per group but is stated here so nobody relies on the t-values
for tiny groups.
"""
import numpy as np


def codes(*cols):
	"""Integer codes for the combination of one or more key arrays."""
	if len(cols) == 1:
		return np.unique(np.asarray(cols[0]), return_inverse=True)[1]
	k = np.zeros(len(cols[0]), dtype=np.int64)
	for c in cols:
		c = np.unique(np.asarray(c), return_inverse=True)[1]
		k = k * (c.max() + 1) + c
	return np.unique(k, return_inverse=True)[1]


def demean(M, fes, tol=1e-7, maxit=300):
	"""Sweep the fixed effects out of every column of M (in place on a float64 copy)."""
	M = np.array(M, dtype=np.float64, copy=True)
	if M.ndim == 1:
		M = M[:, None]
	counts = [np.bincount(f).astype(np.float64) for f in fes]
	for _ in range(maxit):
		moved = 0.0
		for f, n in zip(fes, counts):
			for j in range(M.shape[1]):
				m = np.bincount(f, M[:, j], len(n)) / n
				M[:, j] -= m[f]
				moved = max(moved, float(np.abs(m).max()))
		if moved < tol:
			break
	return M


def ols_fe(y, X, fes, cluster, names=None):
	"""Slopes of y on X after sweeping out `fes`; returns dict name -> (beta, se)."""
	Z = demean(np.column_stack([y, X]), fes)
	return ols_pre(Z[:, 0], Z[:, 1:], cluster, names)


def ols_pre(yt, Xt, cluster, names=None):
	"""OLS with clustered errors on columns that have already been demeaned."""
	XtX = Xt.T @ Xt
	inv = np.linalg.pinv(XtX)
	b = inv @ (Xt.T @ yt)
	e = yt - Xt @ b
	G = cluster.max() + 1
	S = np.column_stack([np.bincount(cluster, Xt[:, j] * e, G) for j in range(Xt.shape[1])])
	n, k = Xt.shape
	adj = G / (G - 1) * (n - 1) / max(n - k, 1)
	V = adj * inv @ (S.T @ S) @ inv
	se = np.sqrt(np.diag(V))
	names = names or [f"x{j}" for j in range(k)]
	return {nm: (float(bb), float(s)) for nm, bb, s in zip(names, b, se)}, V


def dummies(v, levels, prefix):
	"""0/1 columns for each level in `levels` (the omitted base is whatever is not listed)."""
	v = np.asarray(v)
	return np.column_stack([(v == L).astype(np.float64) for L in levels]), [f"{prefix}={L}" for L in levels]
