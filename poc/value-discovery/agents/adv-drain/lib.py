"""adv-drain shared helpers: fixed-effect least squares with cluster bootstrap (own implementation)."""
import numpy as np
import pandas as pd

SEED = 7
S = "poc/value-discovery/agents/adv-drain/scratch"


def demean(a, ids, w, iters=1):
    """Weighted within-transformation; several id arrays are swept alternately (iters passes)."""
    a = a.copy()
    for _ in range(iters):
        for cid in ids:
            n = cid.max() + 1
            ws = np.bincount(cid, w, n)
            for j in range(a.shape[1]):
                a[:, j] -= (np.bincount(cid, w * a[:, j], n) / np.where(ws > 0, ws, 1))[cid]
    return a


def fe(df, y, xs, fe_cols, cl, w=None, z=None, nboot=200, seed=SEED, iters=None):
    """OLS / IV (z = instruments replacing xs, same length) after absorbing fixed effects in fe_cols.
    Intervals: percentile bootstrap over clusters `cl` (moment matrices resampled; FE not re-estimated).
    Returns DataFrame term, coef, lo, hi, n."""
    z = z or xs
    cols = list(dict.fromkeys([y] + xs + z))
    d = df.dropna(subset=cols + ([w] if w else []))
    a = d[cols].to_numpy(float)
    wt = d[w].to_numpy(float) if w else np.ones(len(d))
    ids = [pd.factorize(d[c])[0] for c in fe_cols]
    a = demean(a, ids, wt, iters or (1 if len(ids) == 1 else 8))
    ix = {c: j for j, c in enumerate(cols)}
    Y, X, Z = a[:, ix[y]], a[:, [ix[c] for c in xs]], a[:, [ix[c] for c in z]]
    cid = pd.factorize(d[cl])[0]
    nc = cid.max() + 1
    k = len(xs)
    ZX = np.zeros((nc, k, k))
    ZY = np.zeros((nc, k))
    for i in range(k):
        ZY[:, i] = np.bincount(cid, wt * Z[:, i] * Y, nc)
        for j in range(k):
            ZX[:, i, j] = np.bincount(cid, wt * Z[:, i] * X[:, j], nc)
    b = np.linalg.solve(ZX.sum(0), ZY.sum(0))
    rng = np.random.default_rng(seed)
    bs = np.empty((nboot, k))
    for r in range(nboot):
        s = rng.integers(0, nc, nc)
        cnt = np.bincount(s, minlength=nc).astype(float)
        bs[r] = np.linalg.solve(np.tensordot(cnt, ZX, 1), cnt @ ZY)
    lo, hi = np.percentile(bs, [2.5, 97.5], 0)
    return pd.DataFrame({"term": xs, "coef": b, "lo": lo, "hi": hi, "n": len(d), "nclust": nc})


def show(tag, r, terms=None, scale=1.0):
    r = r if terms is None else r[r.term.isin(terms)]
    s = "; ".join(f"{t} {c*scale:+.4f} ({l*scale:+.4f},{h*scale:+.4f})" for t, c, l, h in zip(r.term, r.coef, r.lo, r.hi))
    print(f"  {tag} [n={r.n.iloc[0]}]: {s}", flush=True)
