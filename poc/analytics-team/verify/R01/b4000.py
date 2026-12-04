"""R01 build adversary: the frozen tests with B_DRAWS = 4000 instead of 300 (same seed 7), from build_cache.py's cache.
  python3 poc/analytics-team/verify/R01/b4000.py 2023|2024   (development only; times the run)"""
import os, sys, time, resource
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R01"))
import rematch as R  # noqa: E402
season = int(sys.argv[1]); assert season in (2023, 2024)
L = lambda n: pd.read_parquet(os.path.join(HERE, "scratch", f"{season}_{n}.parquet"))
T, post, pre = L("T"), L("post"), L("pre")
for B in (300, 4000):
    R.B_DRAWS = B
    R.contrast.__defaults__ = (None, "d", True, B, R.SEED, 100.0); R.cell_matched.__defaults__ = ("d", B, R.SEED, 100.0)
    t0 = time.time(); r = R.frozen_tests(T, post, pre, parts=("dose", "gradient", "placebo", "paired"))
    g = lambda k: f"{r[k]['est']:+.2f} [{r[k]['lo']:+.2f}, {r[k]['hi']:+.2f}]"
    print(f"{season} B={B}: T1a {g(R.T1A)}  T1b {g(R.T1B)}  test1 {r['verdict_test1']}  test2 {r['verdict_test2']}  "
          f"N1 ok {r['verdict_placebo']}  N2p ok {r['verdict_hbp']}  ({time.time() - t0:.0f} s)")
print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")
