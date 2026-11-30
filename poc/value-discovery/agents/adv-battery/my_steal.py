"""Independent re-derivation: pitcher share of steal attempts / success / running-game runs (train 1998-2014, test 2015-2025 w/o 2020)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from mylib import *
VSB = {0: .26, 1: .18, 2: .10}; VCS = {0: -.62, 1: -.43, 2: -.23}   # run values copied from battery-running (documented); also run a flat version
def opps(years):
    d = rows(years, ["gid","pa_id","pa_start","batter","pitcher","f2","batteam","pitteam","outs_pre","r1","r2","r3","br1_pre","sb2","cs2","pko1","odd","season","inning","pa"])
    first = d[d.pa_start & d.r1 & ~d.r2]
    ev = d[(d.sb2 + d.cs2 > 0)].groupby("pa_id").agg(sb=("sb2", "max"), cs=("cs2", "max"))
    pk = d[(d.pko1 > 0) & (d.cs2 == 0)].groupby("pa_id").size().rename("pk")
    o = first.set_index("pa_id").join(ev).join(pk).fillna({"sb": 0, "cs": 0, "pk": 0}).reset_index()
    o["att"] = ((o.sb + o.cs) > 0).astype(float); o["sb"] = (o.sb > 0).astype(float); o["pk"] = (o.pk > 0).astype(float)
    o["rv"] = np.where(o.sb > 0, o.outs_pre.map(VSB), np.where(o.att > 0, o.outs_pre.map(VCS), 0.0))
    o["rv_pk"] = o.rv + o.pk * -0.45     # pickoff ~ -0.45 runs (approx. CS-like), only as a variant
    o["runner"] = o.br1_pre; o["bts"] = o.batteam + o.season.astype(str); o["ptsn"] = o.pitteam + o.season.astype(str)
    o["ctxkey"] = o.season * 100 + o.outs_pre * 10 + o.r3.astype(int)
    return o
for name, yrs in [("train", range(1998, 2015)), ("test", [y for y in range(2015, 2026) if y != 2020])]:
    o = opps(list(yrs)); print(name, "opps", len(o), "att", o.att.mean().round(4), "sb|att", o[o.att > 0].sb.mean().round(3), flush=True)
    for lab, df, y, mn in [("attempt", o, "att", dict(pitcher=150, f2=300, runner=80)), ("success|att", o[o.att > 0], "sb", dict(pitcher=15, f2=25, runner=10)),
                           ("runs(rv)", o, "rv", dict(pitcher=150, f2=300, runner=80)), ("runs+pk", o, "rv_pk", dict(pitcher=150, f2=300, runner=80))]:
        facs = ["pitcher", "f2", "runner"]
        vc = varcomp(df.assign(), y, None, facs, ["ctxkey"], mn)
        s, ci = share_ci(vc["pitcher"][3], vc["f2"][3])
        sd = {f: np.sqrt(max(vc[f][0], 0)) for f in facs}
        print(f"  {lab:12s} pitcher share {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}]  SD p/c/r {sd['pitcher']:.4f}/{sd['f2']:.4f}/{sd['runner']:.4f}  n p/c {vc['pitcher'][2]}/{vc['f2'][2]}  oddeven r p/c {vc['pitcher'][1]:.2f}/{vc['f2'][1]:.2f}", flush=True)
