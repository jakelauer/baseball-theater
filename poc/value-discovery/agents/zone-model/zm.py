"""Shared pieces of the called-strike model (numpy/scipy only).

1. zone_design / fit_surface: a penalised logistic GAM for P(called strike) on taken pitches:
   logit p = f_side(plate_x, zn)  (tensor cubic B-splines, one surface per batter side)
           + a_count + g_count(plate_x) + h_count(zn)   (count bends the zone edges)
   zn = (plate_z - sz_bot) / (sz_top - sz_bot), so 0..1 is the batter's own rulebook height.
   Penalty: second differences of the spline coefficients (smoothness), fitted by penalised IRLS.
2. fit_effects: crossed ridge (shrunk) logistic effects for catcher, umpire, pitcher, batter on top of the
   surface's logit as a fixed offset, estimated JOINTLY by block-coordinate Newton steps, so a strike is
   never explained twice. Penalty lam_k = 1/sigma_k^2 on the logit scale.
3. split_credit: exact additive split of each pitch's (p_full - p_surface) among the four parties using the
   secant slope, so the parties' shares add to exactly the modelled excess on every pitch.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # lab rule: one core
import numpy as np, pandas as pd
from scipy import sparse
from scipy.interpolate import BSpline

SC = 'poc/value-discovery/agents/zone-model/scratch'
OUTD = 'poc/value-discovery/agents/zone-model/out'
XR = (-2.0, 2.0)    # feet from plate centre (clipped)
ZR = (-0.8, 1.8)    # zone-normalised height (clipped)


def bbasis(v, lo, hi, nint):
    """cubic B-spline design (sparse CSR) on [lo, hi] with nint equal intervals; values clipped into range."""
    k = 3
    t = np.r_[[lo] * k, np.linspace(lo, hi, nint + 1), [hi] * k]
    v = np.clip(np.asarray(v, float), lo, hi - 1e-9)
    return BSpline.design_matrix(v, t, k).tocsr()


def d2pen(n):
    D = np.diff(np.eye(n), 2, axis=0)
    return D.T @ D


def zone_design(df, nx=12, nz=12, n1=6):
    """sparse design + block penalty matrix (same ordering) for the surface model."""
    Bx = bbasis(df.plate_x.values, *XR, nx)
    Bz = bbasis(df.zn.values, *ZR, nz)
    px, pz = Bx.shape[1], Bz.shape[1]
    # row-wise tensor product
    T = _rowkron(Bx, Bz)
    side = (df.stand.values == 'L').astype(int)
    blocks, pens = [], []
    Pt = np.kron(d2pen(px), np.eye(pz)) + np.kron(np.eye(px), d2pen(pz))
    for s in (0, 1):
        m = sparse.diags((side == s).astype(float))
        blocks.append(m @ T); pens.append(Pt)
    cnt = df['count'].values
    Bx1 = bbasis(df.plate_x.values, *XR, n1); Bz1 = bbasis(df.zn.values, *ZR, n1)
    for c in range(1, 12):  # count 0 (0-0) is the reference; its bends are in the main surface
        m = sparse.diags((cnt == c).astype(float))
        blocks.append(sparse.csr_matrix(m @ np.ones((len(df), 1)))); pens.append(np.zeros((1, 1)))
        blocks.append(m @ Bx1); pens.append(d2pen(Bx1.shape[1]) + 1.0 * np.eye(Bx1.shape[1]))  # ridge too: count bends are deviations
        blocks.append(m @ Bz1); pens.append(d2pen(Bz1.shape[1]) + 1.0 * np.eye(Bz1.shape[1]))
    X = sparse.hstack(blocks).tocsr()
    P = sparse.block_diag(pens).toarray()
    return X, P


def _rowkron(A, B):
    """row-wise Kronecker product of two sparse CSR matrices with the same number of rows."""
    A = A.tocsr(); B = B.tocsr()
    n = A.shape[0]
    ra = np.diff(A.indptr); rb = np.diff(B.indptr)
    # cubic B-splines: exactly 4 non-zeros per row (clipped values keep that)
    assert (ra == ra[0]).all() and (rb == rb[0]).all()
    ka, kb = ra[0], rb[0]
    ai = A.indices.reshape(n, ka); av = A.data.reshape(n, ka)
    bi = B.indices.reshape(n, kb); bv = B.data.reshape(n, kb)
    cols = (ai[:, :, None] * B.shape[1] + bi[:, None, :]).reshape(n, -1)
    vals = (av[:, :, None] * bv[:, None, :]).reshape(n, -1)
    indptr = np.arange(0, n * ka * kb + 1, ka * kb)
    return sparse.csr_matrix((vals.ravel(), cols.ravel(), indptr), shape=(n, A.shape[1] * B.shape[1]))


def fit_surface(X, y, P, lam=3.0, iters=25, beta=None, tol=1e-7):
    """penalised IRLS logistic (stops when the penalised deviance changes by < tol relative);
    intercept absorbed by the surfaces (tensor B-splines sum to one). beta = optional warm start."""
    p_ = X.shape[1]; beta = np.zeros(p_) if beta is None else beta.copy(); prev = None
    Xt = X.T.tocsr()
    for it in range(iters):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        dev = deviance(y, eta) + lam * beta @ P @ beta
        if prev is not None and abs(prev - dev) < tol * dev:
            break
        prev = dev
        w = np.clip(mu * (1 - mu), 1e-6, None)
        z = eta + (y - mu) / w
        H = (Xt @ sparse.diags(w) @ X).toarray() + lam * P + 1e-6 * np.eye(p_)
        beta = np.linalg.solve(H, Xt @ (w * z))
    return beta


def crossfit_surface(df, y, folds, **kw):
    """out-of-fold logit of the surface: a pitch is never scored by a model fitted on its own game."""
    X, P = zone_design(df)
    eta = np.zeros(len(df)); b = None
    for f in np.unique(folds):
        tr = folds != f
        b = fit_surface(X[tr], y[tr], P, beta=b, **kw)
        eta[~tr] = X[~tr] @ b
    return eta


def fit_effects(y, off, factors, lams, iters=60, tol=1e-7):
    """crossed ridge-logistic effects on a fixed offset. factors: list of int code arrays. lams: penalties.
    Block-coordinate one-step Newton per level (exact for a level given the others up to curvature).
    Returns list of effect arrays and the final linear predictor."""
    th = [np.zeros(c.max() + 1) for c in factors]
    eta = off.copy(); prev = None
    for it in range(iters):
        for k, c in enumerate(factors):
            mu = 1 / (1 + np.exp(-eta))
            g = np.bincount(c, weights=y - mu, minlength=len(th[k])) - lams[k] * th[k]
            h = np.bincount(c, weights=mu * (1 - mu), minlength=len(th[k])) + lams[k]
            step = g / h
            th[k] += step; eta += step[c]
        mu = 1 / (1 + np.exp(-eta))
        ll = float(np.sum(y * np.log(mu + 1e-12) + (1 - y) * np.log(1 - mu + 1e-12)) - 0.5 * sum(l * np.sum(t ** 2) for l, t in zip(lams, th)))
        if prev is not None and abs(ll - prev) < tol * abs(prev):
            break
        prev = ll
    return th, eta


def deviance(y, eta):
    mu = np.clip(1 / (1 + np.exp(-eta)), 1e-12, 1 - 1e-12)
    return -2 * float(np.sum(y * np.log(mu) + (1 - y) * np.log(1 - mu)))


def split_credit(off, contribs):
    """contribs: list of per-pitch logit contributions (theta_k[idx]); returns per-pitch probability shares
    that add exactly to p(off + sum) - p(off). Secant slope; derivative where the total shift is ~0."""
    tot = np.sum(contribs, axis=0)
    p0 = 1 / (1 + np.exp(-off)); p1 = 1 / (1 + np.exp(-(off + tot)))
    slope = np.where(np.abs(tot) > 1e-9, (p1 - p0) / np.where(np.abs(tot) > 1e-9, tot, 1), p0 * (1 - p0))
    return [slope * c for c in contribs], p0, p1


def run_values(df):
    """runs saved by the defence when a taken pitch is called a strike instead of a ball, by count:
    mean Savant delta_run_exp (batting side) of balls minus that of called strikes at the same count.
    One league table (12 numbers) from all taken pitches of the season."""
    g = df.groupby(['count', 'y']).delta_run_exp.mean().unstack()
    return (g[0] - g[1]).reindex(range(12))


def wcorr(a, b, w=None):
    a = np.asarray(a, float); b = np.asarray(b, float)
    w = np.ones_like(a) if w is None else np.asarray(w, float)
    ma = np.average(a, weights=w); mb = np.average(b, weights=w)
    return np.average((a - ma) * (b - mb), weights=w) / np.sqrt(np.average((a - ma) ** 2, weights=w) * np.average((b - mb) ** 2, weights=w))


def boot_corr(a, b, w=None, B=2000, seed=11):
    """corr with a bootstrap 95% interval over players (rows)."""
    r = np.random.default_rng(seed); n = len(a); a = np.asarray(a); b = np.asarray(b)
    w = np.ones(n) if w is None else np.asarray(w)
    bs = []
    for _ in range(B):
        i = r.integers(0, n, n)
        bs.append(wcorr(a[i], b[i], w[i]))
    return wcorr(a, b, w), np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5)


def boot_corr_diff(a0, a1, b0, b1, B=2000, seed=13):
    """paired bootstrap over players of corr(a0, a1) - corr(b0, b1): two measures on the same players."""
    r = np.random.default_rng(seed); n = len(a0); a0, a1, b0, b1 = map(np.asarray, (a0, a1, b0, b1))
    bs = []
    for _ in range(B):
        i = r.integers(0, n, n)
        bs.append(np.corrcoef(a0[i], a1[i])[0, 1] - np.corrcoef(b0[i], b1[i])[0, 1])
    return np.corrcoef(a0, a1)[0, 1] - np.corrcoef(b0, b1)[0, 1], np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5)
