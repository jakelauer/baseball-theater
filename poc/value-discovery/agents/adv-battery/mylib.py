"""Independent helpers (adv-battery): backfitting ridge for crossed factors, odd/even-day variance components."""
import numpy as np, pandas as pd
D = "poc/value-discovery/agents/adv-battery/scratch"
def rows(years, cols=None):
    out = []
    for y in years:
        d = pd.read_parquet(f"{D}/mine_{y}.parquet", columns=(None if cols is None else sorted(set(cols) | {"pa_id"})))
        d["pa_id"] = d["pa_id"] + y * 10_000_000   # pa_id restarts every season: make it globally unique
        out.append(d)
    return pd.concat(out, ignore_index=True)

def backfit(y, w, fac, ctx, lam, iters=40):
    """y residual model: y = sum ctx cell means + sum player effects (ridge lam per factor, in weight units).
    fac, ctx: dict name -> int codes arrays. Returns effects dict name->array (by code)."""
    n = len(y); eff = {k: np.zeros(c.max() + 1) for k, c in fac.items()}
    cm = {k: np.zeros(c.max() + 1) for k, c in ctx.items()}
    mu = np.average(y, weights=w)
    fit = np.full(n, mu)
    def cur(skip, kind):
        return fit
    # maintain per-term contributions
    tot = np.full(n, mu)
    for it in range(iters):
        for k, c in ctx.items():
            r = y - (tot - cm[k][c])
            new = np.bincount(c, w * r, len(cm[k])) / np.maximum(np.bincount(c, w, len(cm[k])), 1e-9)
            tot += new[c] - cm[k][c]; cm[k] = new
        for k, c in fac.items():
            r = y - (tot - eff[k][c])
            new = np.bincount(c, w * r, len(eff[k])) / (np.bincount(c, w, len(eff[k])) + lam[k])
            tot += new[c] - eff[k][c]; eff[k] = new
    return eff

def wcov(a, b, w):
    am, bm = np.average(a, weights=w), np.average(b, weights=w)
    return np.average((a - am) * (b - bm), weights=w)
def wcorr(a, b, w):
    return wcov(a, b, w) / np.sqrt(wcov(a, a, w) * wcov(b, b, w))

def varcomp(df, ycol, wcol, facnames, ctxnames, minn, lam0=20.0, which=None):
    """tau^2 per factor: weighted covariance across players of odd-day vs even-day effects (weak ridge lam0).
    Returns dict f -> (tau2, r, n, frame)."""
    out = {}
    effs = []; cnts = []
    for h in (1, 0):
        s = df[df.odd == h]
        fac = {f: pd.factorize(s[f])[0] for f in facnames}
        uni = {f: pd.factorize(s[f])[1] for f in facnames}
        ctx = {f: pd.factorize(s[f])[0] for f in ctxnames}
        w = s[wcol].to_numpy(float) if wcol else np.ones(len(s))
        e = backfit(s[ycol].to_numpy(float), w, fac, ctx, {f: lam0 for f in facnames})
        effs.append({f: pd.Series(e[f], index=uni[f]) for f in facnames})
        cnts.append({f: pd.Series(np.bincount(fac[f], w), index=uni[f]) for f in facnames})
    for f in facnames:
        fr = pd.DataFrame({"a": effs[0][f], "b": effs[1][f], "na": cnts[0][f], "nb": cnts[1][f]}).dropna()
        fr = fr[(fr.na >= minn[f]) & (fr.nb >= minn[f])]
        fr["wt"] = 2 / (1 / fr.na + 1 / fr.nb)
        out[f] = (wcov(fr.a, fr.b, fr.wt), wcorr(fr.a, fr.b, fr.wt), len(fr), fr)
    return out

def share_ci(fp, fc, B=1000, seed=3):
    rng = np.random.default_rng(seed)
    t = lambda fr: max(wcov(fr.a, fr.b, fr.wt), 0)
    s0 = t(fp) / (t(fp) + t(fc)); v = []
    for _ in range(B):
        a = fp.iloc[rng.integers(0, len(fp), len(fp))]; b = fc.iloc[rng.integers(0, len(fc), len(fc))]
        tp, tc = t(a), t(b)
        if tp + tc > 0: v.append(tp / (tp + tc))
    return s0, np.percentile(v, [2.5, 97.5])
