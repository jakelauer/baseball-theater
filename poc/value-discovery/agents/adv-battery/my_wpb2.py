"""WP vs PB separately (train & test): pitcher/catcher true SD per pitch and pitcher share, my own cells."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from mylib import *
for name, yrs in [("train", range(1998, 2015)), ("test", [y for y in range(2015, 2026) if y != 2020])]:
    d = rows(list(yrs), ["gid","pitcher","f2","nump","wp","pb","r1","r2","r3","odd","season"])
    d = d[(d.r1 | d.r2 | d.r3) & (d.nump > 0)]
    d["st"] = d.r1.astype(int) + 2 * d.r2.astype(int) + 4 * d.r3.astype(int); d["ctxkey"] = d.season * 10 + d.st
    d["wpe"] = (d.wp > 0).astype(float); d["pbe"] = (d.pb > 0).astype(float)
    c = d.groupby(["gid","pitcher","f2","season","odd","ctxkey"], as_index=False).agg(n=("nump","sum"), wpe=("wpe","sum"), pbe=("pbe","sum"))
    for lab in ["wpe", "pbe"]:
        c["y"] = c[lab] / c.n
        vc = varcomp(c, "y", "n", ["pitcher", "f2"], ["ctxkey"], dict(pitcher=400, f2=1500))
        s, ci = share_ci(vc["pitcher"][3], vc["f2"][3])
        print(f"{name} {lab}: rate {c[lab].sum()/c.n.sum():.5f} SD/pitch p {np.sqrt(max(vc['pitcher'][0],0)):.5f} c {np.sqrt(max(vc['f2'][0],0)):.5f}  pitcher share {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}]", flush=True)
