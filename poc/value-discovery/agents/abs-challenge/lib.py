"""Small shared helpers: Wilson interval, bootstrap correlation interval, ridge logistic regression (numpy only)."""
import numpy as np
RNG = np.random.default_rng(20261130)

def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)

def wcorr(x, y, w=None):
    x = np.asarray(x, float); y = np.asarray(y, float); w = np.ones(len(x)) if w is None else np.asarray(w, float)
    mx = np.average(x, weights=w); my = np.average(y, weights=w)
    return np.average((x - mx) * (y - my), weights=w) / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w))

def boot_r(x, y, w=None, B=2000):
    """Correlation with a 95% bootstrap interval over players (rows)."""
    x = np.asarray(x, float); y = np.asarray(y, float); n = len(x); w = np.ones(n) if w is None else np.asarray(w, float)
    r = wcorr(x, y, w); bs = []
    for _ in range(B):
        i = RNG.integers(0, n, n)
        if np.std(x[i]) == 0 or np.std(y[i]) == 0: continue
        bs.append(wcorr(x[i], y[i], w[i]))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return r, lo, hi, n

def fmt_r(t): return f"r = {t[0]:.2f} [{t[1]:.2f}, {t[2]:.2f}], n = {t[3]}"

def logit_fit(X, y, lam=1e-3, iters=30):
    """Ridge logistic regression by Newton steps. X includes the intercept column (not penalised)."""
    b = np.zeros(X.shape[1]); P = np.eye(X.shape[1]) * lam * len(y); P[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); W = p * (1 - p)
        step = np.linalg.solve(X.T @ (X * W[:, None]) + P, X.T @ (y - p) - P @ b)
        b += step
        if np.abs(step).max() < 1e-8: break
    return b

def sigmoid(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))

R = 1.45 / 12            # ball radius, feet
HALF = 8.5 / 12          # half plate width, feet

def edge_dist(px, pz, top, bot):
    """Inches from the ball's edge to the ABS zone edge: negative = some part of the ball is in the zone."""
    dx = np.abs(px) - HALF - R
    dz = np.maximum(pz - top - R, bot - R - pz)
    out = np.where((dx > 0) & (dz > 0), np.hypot(dx, dz), np.maximum(dx, dz))
    return out * 12

