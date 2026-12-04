"""R04 power for the frozen pass rule, by simulation from the development standard errors (scratch/dev.json).

  python3 poc/analytics-team/pocs/R04/power.py

Model: each judge season's estimate ~ Normal(true, se_season), with the two development seasons' bootstrap SEs
standing in for 2025 and 2026; the pooled estimate is their inverse-variance blend (its SE matches the pooled
bootstrap SE to within 0.05); the pooled interval is estimate +- 1.96 x pooled SE; the placebo's pooled interval covers
zero with probability 0.95 when the placebo is truly null (independent draw). Pass = pooled <= -2.0, pooled upper < 0,
each season negative, placebo covers zero. Also the single-season fallback (2025 alone): estimate <= -2.0, upper < 0,
placebo covers zero. 200,000 draws, seed 404.
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "scratch", "dev.json")))
se1, se2 = D["primary: next trip"]["2023"]["se"], D["primary: next trip"]["2024"]["se"]
sep_boot = D["primary: next trip"]["pooled"]["se"]
w1, w2 = 1 / se1 ** 2, 1 / se2 ** 2
sep = (w1 + w2) ** -0.5
rng = np.random.default_rng(404)
N = 200_000
print(f"season SEs {se1:.2f}, {se2:.2f}; blended pooled SE {sep:.2f} (bootstrap pooled SE {sep_boot:.2f})")
rows = {}
for true in (-4.02, -3.5, -3.0, -2.5, -2.0, 0.0):
    s1 = rng.normal(true, se1, N); s2 = rng.normal(true, se2, N)
    p = (w1 * s1 + w2 * s2) / (w1 + w2)
    plac = rng.random(N) < 0.95
    two = (p <= -2.0) & (p + 1.96 * sep < 0) & (s1 < 0) & (s2 < 0) & plac
    one = (s1 <= -2.0) & (s1 + 1.96 * se1 < 0) & plac
    rows[true] = (two.mean(), one.mean())
    print(f"true {true:+.2f}: pooled two-season pass {two.mean():.2f}   single-season fallback pass {one.mean():.2f}")
json.dump({str(k): v for k, v in rows.items()}, open(os.path.join(HERE, "scratch", "power.json"), "w"), indent=1)
