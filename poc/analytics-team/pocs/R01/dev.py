"""R01 development run, one season at a time (2023 or 2024 Statcast only).

  python3 poc/analytics-team/pocs/R01/dev.py 2023 [--variant basesout0|others1]

Prints every read the screen requires (dose bins and gaps, gradient against the walk arm per pitch group,
placebos, paired post-minus-pre, the descriptive home-run read) and writes the headline numbers to
scratch/dev_<season>[_<variant>].json. The frozen tests are the same functions judge.py calls (rematch.frozen_tests).
One core, under 2 GB, about a minute per season.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import rematch as R

ap = argparse.ArgumentParser(); ap.add_argument("season", type=int); ap.add_argument("--variant", default="")
a = ap.parse_args()
assert a.season in (2023, 2024), "development seasons only"
if a.variant == "basesout0": R.C04.K_BASEOUT = 1e12          # norm = pitcher x side x count only (no base-out shift)
if a.variant == "others1": R.OTHERS = (-1, 1)                 # only the batter just before and just after

T, pa, post, pre = R.season(a.season)
res = R.frozen_tests(T, post, pre, verbose=True, pa=pa)
masks = R.arm_masks(T)
f = lambda r: "%+6.2f [%+6.2f, %+6.2f] n=%d" % (r["est"], r["lo"], r["hi"], r["na"])

print("\nDescriptive (development only)")
print(" rematch rate (share of triggers whose batter faces the same pitcher again that game)")
for lab, m in masks.items():
    n = int(m.sum()); k = int(post.tid.isin(T.tid[m]).sum())
    print(f"  {lab:18s} triggers {n:6d}  rematch {100 * k / max(n, 1):5.1f}%")
print(" balance across dose bins at the rematch: his pitch count before it, PAs since the trigger")
for lab in [x for x in masks if x.startswith("air out")]:
    x = post[post.tid.isin(T.tid[masks[lab]])]
    print(f"  {lab:18s} pc0 {x.pc0.mean():5.1f}  margin0 {x.margin0.mean():+5.2f}  rematch pitches {x.n.mean():4.2f}")
print(" raw arm means, him minus others (whole PA | first pitch), and by trigger group (whole PA)")
for lab, m in masks.items():
    x = post[post.tid.isin(T.tid[m])]
    by = "  ".join(f"{g} {R.contrast(x[x.g == j])['est']:+6.2f}" for j, g in enumerate(R.GROUPS) if (x.g == j).any())
    print(f"  {lab:18s} {f(R.contrast(x))} | {f(R.contrast(x, col='d1'))} | {by}")
k0 = T[["tid", "game_pk", "pitcher", "at_bat"]].merge(pa[["game_pk", "pitcher", "at_bat", "k"]], on=["game_pk", "pitcher", "at_bat"])
kk = post[["tid", "k"]].merge(k0[["tid", "k"]], on="tid", suffixes=("", "0"))
print(f" trigger PA inside the rematch's 'others' (rematch k minus trigger k <= {max(R.OTHERS)}): {int((kk.k - kk.k0 <= max(R.OTHERS)).sum())} of {len(kk)};"
      f" median distance {int((kk.k - kk.k0).median())} PAs")
print(" first-pitch dose gap, each group separately (100+ minus <80)")
hi_, lo_ = post[post.tid.isin(T.tid[masks["air out 100+"]])], post[post.tid.isin(T.tid[masks["air out <80"]])]
for j, g in enumerate(R.GROUPS):
    print(f"  {g}: whole {f(R.contrast(hi_[hi_.g == j], lo_[lo_.g == j]))}  first {f(R.contrast(hi_[hi_.g == j], lo_[lo_.g == j], col='d1'))}")
print(" dose gap unstandardised (pooled groups, the screen's probe form)")
print(f"  whole {f(R.contrast(hi_, lo_, std=False))}  first {f(R.contrast(hi_, lo_, col='d1', std=False))}")
print(" split-half across pitchers of the 100+ air-out rematch (him minus others, whole PA), seed 3")
x = hi_.dropna(subset=["d"]); rng = np.random.default_rng(3); x = x.assign(h=rng.integers(0, 2, len(x)))
c = x.groupby("pitcher").d.count(); x = x[x.pitcher.isin(c[c >= 6].index)]
t = x.groupby(["pitcher", "h"]).d.mean().unstack().dropna()
print(f"  r = {np.corrcoef(t[0], t[1])[0, 1]:+.3f} over {len(t)} pitchers with >= 6 cases")

out = os.path.join(R.HERE, "scratch", f"dev_{a.season}{'_' + a.variant if a.variant else ''}.json")
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump({k: ({kk: vv for kk, vv in v.items() if kk != "draws"} if isinstance(v, dict) else v) for k, v in res.items()}, open(out, "w"), indent=1)
print("wrote", out)
import resource; print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")
