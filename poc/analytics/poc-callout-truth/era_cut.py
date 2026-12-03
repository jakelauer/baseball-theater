"""Post-hoc description: the two surviving 'expect' facts in the current rules era (2023-2025).
Run after part_a.py: python3 -I poc-callout-truth/era_cut.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from harness import prior_cum, decile_gap
HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_parquet(os.path.join(HERE, "..", "data", "retro_pa_residuals.parquet"))
r = df.r_tough.to_numpy(); df["_r"] = r; days = df.date.to_numpy()
sp = df.pitcher.to_numpy() == df.groupby(["gid", "home"], observed=True).pitcher.transform("first").to_numpy()
out = {}
rng = np.random.default_rng(7)
for a, b in ((2015, 2019), (2021, 2022), (2023, 2025)):
    m = ((df.season >= a) & (df.season <= b)).to_numpy() & sp
    row = {}
    for L, lab in ((2, "2nd look"), (3, "3rd+ look")):
        x = m & ((df.look >= 3) if L == 3 else (df.look == 2)).to_numpy(); y = m & (df.look == 1).to_numpy()
        t = pd.DataFrame({"d": days, "as": r * x, "an": x, "bs": r * y, "bn": y})[m].groupby("d").sum().to_numpy(float)
        g = lambda i: t[i, 0].sum() / t[i, 1].sum() - t[i, 2].sum() / t[i, 3].sum()
        bs = [g(rng.integers(0, len(t), len(t))) for _ in range(400)]
        row[lab] = [round(1000 * g(np.arange(len(t))), 1), round(1000 * np.quantile(bs, .025), 1), round(1000 * np.quantile(bs, .975), 1)]
    for s_, nm in ((1, "pitcher vs LHB"), (0, "pitcher vs RHB")):
        cond = (df.bs == s_).to_numpy(); s1, n1 = prior_cum(df, ["pitcher"], "_r", mask=cond)
        f = np.where(cond & (n1 > 0), s1 / (n1 + 400), np.nan); me = ((df.season >= a) & (df.season <= b)).to_numpy()
        g = decile_gap(f[me], r[me], days[me]); row[nm] = [round(1000 * g[0], 1), round(1000 * g[1], 1), round(1000 * g[2], 1)]
    out[f"{a}-{b}"] = row
json.dump(out, open(os.path.join(HERE, "results", "era_cut.json"), "w"), indent=1); print(json.dumps(out))
