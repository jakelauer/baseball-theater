"""Independent re-derivation: pitcher share of WP+PB per pitch with runners on (scorer label ignored)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from mylib import *
def cells(years):
    d = rows(years, ["gid","pitcher","f2","nump","wp","pb","r1","r2","r3","odd","season","pitteam"])
    d = d[(d.r1 | d.r2 | d.r3) & (d.nump > 0)]
    d["ev"] = ((d.wp + d.pb) > 0).astype(float)
    d["st"] = d.r1.astype(int) + 2 * d.r2.astype(int) + 4 * d.r3.astype(int)
    c = d.groupby(["gid","pitcher","f2","season","odd","st"], as_index=False).agg(n=("nump","sum"), ev=("ev","sum"))
    c["y"] = c.ev / c.n; c["ctxkey"] = c.season * 10 + c.st
    return c
def run(c, tag, minp=400, minc=1500):
    mn = dict(pitcher=minp, f2=minc)
    vc = varcomp(c, "y", "n", ["pitcher", "f2"], ["ctxkey"], mn)
    s, ci = share_ci(vc["pitcher"][3], vc["f2"][3])
    print(f"  {tag:30s} pitcher share {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}] SD/pitch p {np.sqrt(max(vc['pitcher'][0],0)):.4f} c {np.sqrt(max(vc['f2'][0],0)):.4f} n {vc['pitcher'][2]}/{vc['f2'][2]} r {vc['pitcher'][1]:.2f}/{vc['f2'][1]:.2f}", flush=True)
    return vc
for name, yrs in [("train", range(1998, 2015)), ("test", [y for y in range(2015, 2026) if y != 2020])]:
    c = cells(list(yrs)); print(name, "cells", len(c), "pitches", int(c.n.sum()), "rate", (c.ev.sum() / c.n.sum()).round(5), flush=True)
    run(c, "all")
    # drop knuckleballers: data-driven = pitchers with WP+PB rate in the top 1% among those with >=3000 pitches
    g = c.groupby("pitcher").agg(n=("n", "sum"), ev=("ev", "sum")); g = g[g.n >= 3000]; g["r"] = g.ev / g.n
    top = g.r.nlargest(max(int(len(g) * .02), 3)).index
    run(c[~c.pitcher.isin(top)], f"drop top-2% rate pitchers ({len(top)})")
    # catcher-restricted: only games where the pitcher had >=2 catchers (identification from variation)
    # rate-weighting alternative: min exposure doubled
    run(c, "minp 800 / minc 3000", 800, 3000)
    # estimator check: a cheap different one: raw (unshrunk) pitcher & catcher rates after removing the other's rate by one pass
