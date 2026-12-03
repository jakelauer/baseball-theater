"""Self-tests for the harness: known answers, and a planted leak that must be caught.

Run: python3 -I lib/test_harness.py   (prints PASS lines; exits non-zero on failure)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from harness import prior_cum, window_before_day, decile_gap, bh

rng = np.random.default_rng(1)
# 1. prior_cum: same-day rows never count, earlier days do.
t = pd.DataFrame({"p": [1, 1, 1, 1, 2], "date": [1, 1, 2, 3, 3], "v": [10.0, 20.0, 5.0, 1.0, 7.0]})
s, n = prior_cum(t, ["p"], "v")
assert list(s) == [0, 0, 30, 35, 0] and list(n) == [0, 0, 2, 3, 0], (s, n)
print("PASS prior_cum excludes same-day rows")
# 2. window_before_day: a full window of earlier rows only, NaN until one exists.
t = pd.DataFrame({"p": [1] * 6, "date": [1, 2, 3, 3, 4, 5], "v": [1.0, 2, 3, 4, 5, 6]})
w = window_before_day(t, ["p"], "v", 2)
assert np.isnan(w[0]) and np.isnan(w[1]) and w[2] == 1.5 and w[3] == 1.5 and w[4] == 3.5 and w[5] == 4.5, w
print("PASS window_before_day uses only rows before today")
# 3. Planted leak canary: pure-noise outcomes; a feature that includes today's outcome must show a gap,
#    the leak-free one must not. If the harness ever lets the first look like the second, it is broken.
N = 200_000
d = pd.DataFrame({"p": rng.integers(0, 500, N), "date": np.sort(rng.integers(0, 400, N)), "y": rng.normal(0, 1, N)})
s, n = prior_cum(d, ["p"], "y"); clean = np.where(n > 0, s / (n + 5), np.nan)
day = d.groupby(["p", "date"]).y.transform("sum").to_numpy(); leaky = (s + day) / (n + 5)
g_clean = decile_gap(clean, d.y.to_numpy(), d.date.to_numpy()); g_leak = decile_gap(leaky, d.y.to_numpy(), d.date.to_numpy())
assert g_clean[1] < 0 < g_clean[2], g_clean
assert g_leak[1] > 0.1, g_leak
print(f"PASS canary: leak-free gap {g_clean[0]:+.3f} (interval covers 0); planted leak gap {g_leak[0]:+.3f} (caught)")
# 4. Shuffled-label placebo: a real effect disappears when outcomes are shuffled within day.
skill = rng.normal(0, .3, 500); d["y2"] = skill[d.p] + rng.normal(0, 1, N)
s, n = prior_cum(d, ["p"], "y2"); f = np.where(n > 0, s / (n + 5), np.nan)
real = decile_gap(f, d.y2.to_numpy(), d.date.to_numpy())
sh = d.groupby("date").y2.transform(lambda x: rng.permutation(x.to_numpy())).to_numpy()
plc = decile_gap(f, sh, d.date.to_numpy())
assert real[1] > 0 and plc[1] < 0 < plc[2], (real, plc)
print(f"PASS shuffle placebo: real gap {real[0]:+.3f}, shuffled {plc[0]:+.3f}")
# 5. Benjamini-Hochberg on pure noise passes (almost) nothing; with real effects mixed in it finds them.
p = rng.uniform(0, 1, 300); assert bh(p, .10).sum() <= 2
p[:20] = rng.uniform(0, 1e-4, 20); m = bh(p, .10); assert m[:20].all() and m[20:].sum() <= 4
print("PASS false-discovery control")
