"""The "smart fan" expectation for a plate appearance in the pitch-data seasons.

One implementation, used by the callout truth test (Part B) and the today's-stuff POC:
batter skill and pitcher skill (this season to date plus last season at 0.6, shrunk to the
league), the four handedness cells, and home or away; fitted on 2024 only, earlier days only.
"""
import numpy as np, pandas as pd
from harness import prior_cum, ols


def pa_with_baseline(P, fit_season=2024):
    """Returns (plate-appearance frame with `base` and residual `r`, meta dict)."""
    pa = P[P.is_pa].copy()
    lg = pa.groupby("season").woba.mean(); pa["lg"] = pa.season.map(lg.shift(1))
    def skill(key):
        s, n = prior_cum(pa, [key, "season"], "woba")
        tot = pa.groupby([key, "season"]).woba.agg(["sum", "count"]).reset_index(); tot["season"] += 1
        m = pa[[key, "season"]].merge(tot, on=[key, "season"], how="left").fillna(0.0)
        return lambda K: (s + .6 * m["sum"].to_numpy() + K * pa.lg.to_numpy()) / (n + .6 * m["count"].to_numpy() + K)
    bsk, psk = skill("batter"), skill("pitcher")
    fit = (pa.season == fit_season).to_numpy(); y = pa.woba.to_numpy()
    cell = ((pa.stand == "L") * 2 + (pa.p_throws == "L")).to_numpy()
    def design(bK, pK):
        l = pa.lg.to_numpy()
        return np.column_stack([np.ones(len(pa)), bsk(bK) - l, psk(pK) - l, cell == 1, cell == 2, cell == 3, pa.bat_home.to_numpy()]).astype(float)
    best = None
    for bK in (100, 200, 300, 500):
        for pK in (100, 200, 300, 500):
            X = design(bK, pK); b = ols(X[fit], y[fit]); m = np.mean((y[fit] - X[fit] @ b) ** 2)
            if best is None or m < best[0]: best = (m, bK, pK, b)
    _, bK, pK, beta = best
    first = int(pa.season.min())
    # A later season's league level is unknown before it starts: use last season's mean, as a live product would.
    pa["base"] = design(bK, pK) @ beta + (pa.lg.to_numpy() - lg[first])
    pa["r"] = y - pa.base; pa.loc[pa.season == first, "r"] = 0.0
    return pa, dict(bK=bK, pK=pK, beta=[float(x) for x in beta])
