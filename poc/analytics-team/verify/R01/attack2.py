"""R01 build adversary, part 2: survivorship bound, launch-angle split, bootstrap seed noise on T1b, lab hashes.

  python3 poc/analytics-team/verify/R01/attack2.py 2023|2024

Reads build_cache.py's cache (R01's own functions, unchanged). Development seasons only. One core, under 1 GB.
"""
import hashlib, os, sys
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R01"))
import rematch as R  # noqa: E402

season = int(sys.argv[1]); assert season in (2023, 2024)
L = lambda n: pd.read_parquet(os.path.join(HERE, "scratch", f"{season}_{n}.parquet"))
T, pa, post = L("T"), L("pa"), L("post")
key = ["game_pk", "pitcher", "at_bat"]; pa = pa.drop_duplicates(key)
M = R.arm_masks(T)
f = lambda r: f"{r['est']:+6.2f} [{r['lo']:+6.2f}, {r['hi']:+6.2f}] n={r['na']}" + (f" vs {r['nb']}" if r['nb'] else "")
sel = lambda x, arm: x[x.tid.isin(T.tid.to_numpy()[M[arm]])]
hi_, lo_ = sel(post, "air out 100+"), sel(post, "air out <80")
print(f"=== R01 attack part 2, season {season} ===")

print("I. survivorship worst case (Lee-style trimming within starter x trigger-TTO cells and trigger group)")
Tm = T[["tid", "game_pk", "pitcher", "at_bat", "g"]].merge(pa[key + ["starter", "tto"]], on=key, how="left")
Tm["has"] = Tm.tid.isin(post.tid).astype(int); Tm["cell"] = Tm.starter.astype(str) + "_" + Tm.tto.clip(upper=3).astype(str)
Tm["arm"] = np.where(M["air out 100+"], "hi", np.where(M["air out <80"], "lo", ""))
rate = Tm[Tm.arm != ""].groupby(["cell", "arm"]).has.mean().unstack()
print(rate.round(3).to_string())
x = post.merge(Tm[["tid", "cell", "arm"]], on="tid")
for col in ("d", "d1"):
    keep_hi, keep_lo = [], []
    for c, rr in rate.iterrows():
        a = x[(x.cell == c) & (x.arm == "hi")]; b = x[(x.cell == c) & (x.arm == "lo")]
        if rr.hi < rr.lo:   # the <80 arm has the extra survivors: drop its highest values (worst case for R01)
            p = 1 - rr.hi / rr.lo; b = b.sort_values(col, ascending=False).iloc[int(round(p * len(b))):]
        elif rr.lo < rr.hi:  # the 100+ arm has the extra survivors: drop its lowest values
            p = 1 - rr.lo / rr.hi; a = a.sort_values(col, ascending=True).iloc[int(round(p * len(a))):]
        keep_hi.append(a); keep_lo.append(b)
    print(f"  worst-case trimmed gap ({col}): {f(R.contrast(pd.concat(keep_hi), pd.concat(keep_lo), col=col))}")

print("J. the dose within launch-angle bands (does exit speed matter at a fixed angle?), whole | first")
la = T.set_index("tid").la
for lo_a, hi_a in ((10, 20), (20, 30), (30, 45)):
    a = hi_[la.loc[hi_.tid].between(lo_a, hi_a - 1e-9).to_numpy()]; b = lo_[la.loc[lo_.tid].between(lo_a, hi_a - 1e-9).to_numpy()]
    print(f"  {lo_a}-{hi_a} deg: {f(R.contrast(a, b))} | {f(R.contrast(a, b, col='d1'))}")
ca = (la.loc[hi_.tid] // 5).astype(int).astype(str).to_numpy() + "_" + hi_.g.astype(str).to_numpy()
cb = (la.loc[lo_.tid] // 5).astype(int).astype(str).to_numpy() + "_" + lo_.g.astype(str).to_numpy()
print(f"  <80 reweighted to 100+ on 5-degree angle bins x group: {f(R.cell_matched(hi_, lo_, ca, cb))} | {f(R.cell_matched(hi_, lo_, ca, cb, col='d1'))}")

print("K. Monte Carlo noise of T1b's upper end (frozen B=300) across 40 seeds, and with B=4000")
his = np.array([R.contrast(hi_, lo_, col="d1", seed=s)["hi"] for s in range(1, 41)])
print(f"  seed 7 (frozen) {R.contrast(hi_, lo_, col='d1')['hi']:+.2f}; seeds 1-40: min {his.min():+.2f} median {np.median(his):+.2f} "
      f"max {his.max():+.2f} SD {his.std():.2f}; share with upper < 0: {np.mean(his < 0):.2f}")
r4 = R.contrast(hi_, lo_, col="d1", B=4000)
print(f"  B=4000 seed 7: {f(r4)}")

print("L. sha256 of lab files R01 imports through C04 (not checked by judge.py)")
root = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
for p in ("poc/analytics/lib/pitches.py", "poc/analytics/lib/harness.py", "poc/analytics-team/pocs/R01/rematch.py",
          "poc/analytics-team/pocs/R01/judge.py", "poc/analytics-team/pocs/C04/retreat.py"):
    print(f"  {p}: {hashlib.sha256(open(os.path.join(root, p), 'rb').read()).hexdigest()}")
