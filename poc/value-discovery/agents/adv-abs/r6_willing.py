"""Adversarial check (6): do the most willing challengers keep the same success rate once count is held fixed, and does the
lost-challenge cost (0.030 vs 0.044) change the challenge-value rankings?  Reads scratch files from r2/r3.
Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r6_willing.py"""
import pathlib, numpy as np, pandas as pd
ME = pathlib.Path("poc/value-discovery/agents/adv-abs")
for side in ("batter", "catcher"):
    a = pd.read_parquet(ME / f"scratch/craa_{side}_0.030.parquet"); b = pd.read_parquet(ME / f"scratch/craa_{side}_0.044.parquet")
    print(f"{side}: season challenge value at cost 0.030 vs 0.044: r = {np.corrcoef(a.vh, b.vh)[0,1]:.3f}; Spearman {a.vh.rank().corr(b.vh.rank()):.3f}; "
          f"top-10 overlap {len(set(a.vh.nlargest(10).index) & set(b.vh.nlargest(10).index))}/10")
    a["q"] = pd.qcut(a.c / a.op, 4, labels=["least", "q2", "q3", "most"])
    P = pd.read_parquet(ME / "scratch/pitch26.parquet")
    who = P.batter if side == "batter" else P.fielder_2
    c = P[(P.chal == 1) & (P.role == side)].assign(who=who)
    c = c.join(a.q, on="who").dropna(subset=["q"])
    c["hi"] = np.where(c.price >= 0.2, "price>=0.2", "price<0.2")
    print(c.groupby(["q", "hi"], observed=True).ot.agg(["size", "mean"]).round(3).unstack().to_string())

# accuracy spread explained by the mix of situations a player challenges in (count, challenges left, inning group)?
P = pd.read_parquet(ME / "scratch/pitch26.parquet"); P["ig"] = pd.cut(P.inning, [0, 3, 6, 8, 99], labels=False)
for side in ("batter", "catcher"):
    c = P[(P.chal == 1) & (P.role == side)].copy(); c["who"] = c.batter if side == "batter" else c.fielder_2
    c["ex"] = c.groupby(["balls", "strikes", "left", "ig"]).ot.transform("mean")
    g = c.groupby("who").agg(n=("ot", "size"), k=("ot", "mean"), ex=("ex", "mean")); g = g[g.n >= 10]
    print(f"{side}: {len(g)} players with 10+ challenges; SD of overturn rate expected from situation mix {g.ex.std():.3f}; "
          f"weighted SD of (actual - expected) {np.sqrt(np.average((g.k-g.ex-np.average(g.k-g.ex,weights=g.n))**2, weights=g.n)):.3f}; mean binomial noise SD {np.sqrt(np.mean(g.k.mean()*(1-g.k.mean())/g.n)):.3f}")

# overdispersion test after the situation mix: z = (overturns - expected) / sqrt(sum ex(1-ex)); Var(z) = 1 if accuracy is not a skill
rng = np.random.default_rng(16)
for side in ("batter", "catcher"):
    c = P[(P.chal == 1) & (P.role == side)].copy(); c["who"] = c.batter if side == "batter" else c.fielder_2
    c["ex"] = c.groupby(["balls", "strikes", "left", "ig"]).ot.transform("mean"); c["vv"] = c.ex * (1 - c.ex)
    g = c.groupby("who").agg(n=("ot", "size"), k=("ot", "sum"), e=("ex", "sum"), v=("vv", "sum")); g = g[g.n >= 10]
    z = (g.k - g.e) / np.sqrt(g.v); bs = [np.var(z.values[rng.integers(0, len(z), len(z))], ddof=1) for _ in range(2000)]
    # implied true SD of accuracy: Var(z) - 1 = tau^2 * mean(n^2/v)/... approximate with per-player n/v
    tau2 = (np.var(z, ddof=1) - 1) / np.mean(g.n ** 2 / g.v)
    print(f"{side}: Var(z) = {np.var(z, ddof=1):.2f} [{np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}] (1 = no skill); implied true SD of mix-adjusted accuracy {np.sqrt(max(tau2,0)):.3f}")
