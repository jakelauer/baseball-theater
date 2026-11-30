"""Magnet follow-up: (1) PAs in which the runner never attempted (removes the 'runner moved, first base opened' route);
(2) PAs where the runner stayed on 1st and the PA ended w/o a runner-affecting steal; (3) split by prior-season threat (previous-season
attempts, no same-year info) to avoid parity-based threat noise."""
import sys; sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from my_magnet import *
f = lambda b, se: f"{b:+.4f} (se {se:.4f}) = {b*2*145:+.2f} runs/season (+2SD runner, 145 PA)"
for name, yrs in [("train", range(1998, 2015)), ("test", [y for y in range(2015, 2026) if y != 2020])]:
    yrs = list(yrs); e, sd = build(yrs); e = add_gap(e, yrs)
    base = e[e.s1 & ~e.s2 & e.thr.notna() & e.srun.notna()].reset_index(drop=True)
    base["gapc"] = base.gap.fillna(-1).astype(int)
    na = base[base.att == 0].reset_index(drop=True)
    print(name, "no-attempt PAs", len(na), "of", len(base), flush=True)
    for lab, cols in [("state", ["ctxk"]), ("+batter-season FE", ["ctxk", "bs"]), ("+inn,slot,gap", ["ctxk", "inn_c", "lp_c", "gapc"])]:
        print(f"  no-attempt PAs, val2 {lab:18s}", f(*slope(na, "val2", na.thr_z, cols)[:2]), flush=True)
    for yc in ["walk", "k"]:
        print(f"  no-attempt PAs, {yc:5s} prob slope per SD {slope(na, yc, na.thr_z, ['ctxk'])[0]:+.5f}", flush=True)
