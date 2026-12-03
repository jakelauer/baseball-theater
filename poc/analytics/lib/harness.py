"""Shared test-harness pieces for the analytics lab (numpy/pandas only).

Every POC uses these so that "earlier days only", the bootstrap and the multiple-comparison
correction are one implementation each (the lab's version of BT's one-implementation rule).
"""
import numpy as np
import pandas as pd


def prior_cum(df, keys, val, date="date", mask=None):
    """For each row: (sum of `val`, count) over rows of the same `keys` group on EARLIER days.

    Same-day rows never count (doubleheaders included), so a feature built from this can be
    shown before first pitch. `mask` limits which rows contribute (not which rows receive).
    """
    v = df[val].to_numpy(float)
    c = np.ones(len(df))
    if mask is not None:
        m = np.asarray(mask, bool); v = np.where(m, v, 0.0); c = m.astype(float)
    g = pd.DataFrame({**{k: df[k].to_numpy() for k in keys}, "_d": df[date].to_numpy(), "_v": v, "_c": c})
    day = g.groupby(keys + ["_d"], sort=True, observed=True)[["_v", "_c"]].sum().reset_index()
    cs = day.groupby(keys, sort=False, observed=True)[["_v", "_c"]].cumsum()
    day["_ps"] = cs["_v"] - day["_v"]; day["_pn"] = cs["_c"] - day["_c"]
    out = g[keys + ["_d"]].merge(day[keys + ["_d", "_ps", "_pn"]], on=keys + ["_d"], how="left")
    return out["_ps"].to_numpy(), out["_pn"].to_numpy()


def window_before_day(df, keys, val, window, date="date"):
    """Mean of `val` over the last `window` rows of the same group before today's first row.

    Rows must already be in time order within the frame. NaN when the group has fewer than
    `window` earlier rows (so a "last 25 PA" streak is always a full 25).
    """
    order = np.lexsort((np.arange(len(df)), df[date].to_numpy(), *[df[k].to_numpy() for k in reversed(keys)]))
    s = df.iloc[order]
    v = s[val].to_numpy(float)
    cs = np.concatenate([[0.0], np.cumsum(v)])
    grp = s.groupby(keys, sort=False, observed=True).ngroup().to_numpy()
    pos = np.arange(len(s))
    gstart = pd.Series(pos).groupby(grp).transform("min").to_numpy()
    dstart = pd.Series(pos).groupby([grp, s[date].to_numpy()]).transform("min").to_numpy()
    lo = dstart - window
    res = np.where(lo >= gstart, (cs[dstart] - cs[np.maximum(lo, 0)]) / window, np.nan)
    out = np.empty(len(df)); out[order] = res
    return out


def ols(X, y):
    """Least-squares coefficients (no library)."""
    return np.linalg.lstsq(X, y, rcond=None)[0]


def cluster_boot(groups, stat_fn, n=400, seed=7):
    """Bootstrap over clusters (game days, or players). `stat_fn(idx)` gets resampled cluster ids."""
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    return np.array([stat_fn(rng.choice(ug, len(ug))) for _ in range(n)])


def bh(pvals, q=0.10):
    """Benjamini-Hochberg: boolean pass mask controlling the false discovery rate at q."""
    p = np.asarray(pvals, float); m = len(p); o = np.argsort(p)
    thresh = q * (np.arange(1, m + 1)) / m
    ok = p[o] <= thresh
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    mask = np.zeros(m, bool); mask[o[:k]] = True
    return mask


def decile_gap(feature, resid, days, n_boot=400, seed=7):
    """Top-tenth minus bottom-tenth mean residual, with a bootstrap over days.

    Returns (gap, lo, hi, p, n). The per-day sums are precomputed so the bootstrap is cheap.
    """
    ok = np.isfinite(feature) & np.isfinite(resid)
    f, r, d = feature[ok], resid[ok], days[ok]
    if len(f) < 2000: return (np.nan,) * 4 + (len(f),)
    lo_c, hi_c = np.quantile(f, [0.1, 0.9])
    top, bot = f >= hi_c, f <= lo_c
    t = pd.DataFrame({"d": d, "ts": r * top, "tn": top, "bs": r * bot, "bn": bot}).groupby("d").sum()
    a = t.to_numpy(float)
    def gap(rows): s = a[rows].sum(0); return s[0] / s[1] - s[2] / s[3]
    est = gap(np.arange(len(a)))
    rng = np.random.default_rng(seed)
    bs = np.array([gap(rng.integers(0, len(a), len(a))) for _ in range(n_boot)])
    se = bs.std()
    from scipy.stats import norm
    return est, np.quantile(bs, .025), np.quantile(bs, .975), 2 * norm.sf(abs(est) / se), int(len(f))


def slope_boot(x, y, days, n_boot=400, seed=7):
    """OLS slope of y on x (with intercept), bootstrap over days. Returns (slope, lo, hi, n)."""
    ok = np.isfinite(x) & np.isfinite(y); x, y, d = x[ok], y[ok], days[ok]
    if len(x) < 2000: return (np.nan, np.nan, np.nan, len(x))
    t = pd.DataFrame({"d": d, "n": 1.0, "x": x, "y": y, "xx": x * x, "xy": x * y}).groupby("d").sum().to_numpy(float)
    def sl(rows):
        n, sx, sy, sxx, sxy = t[rows].sum(0); return (sxy - sx * sy / n) / (sxx - sx * sx / n)
    rng = np.random.default_rng(seed)
    bs = np.array([sl(rng.integers(0, len(t), len(t))) for _ in range(n_boot)])
    return sl(np.arange(len(t))), np.quantile(bs, .025), np.quantile(bs, .975), int(len(x))
