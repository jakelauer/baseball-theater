"""Idea 4: bootstrap (over franchises) of the share of the franchise part of U removed by each candidate.
Share removed = 1 - tau2_franchise(U - b*x) / tau2_franchise(U), b fitted on 1998-2014. Reads scratch/f4_team.parquet.
Writes results/f4c.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import FIT, RES, SCR, SEED, ci, ols

rng = np.random.default_rng(SEED)


def tau2(df, col):
	g = df.groupby("fr")[col]
	n = g.size()
	within = (g.var(ddof=1) * (n - 1)).sum() / (n - 1).sum()
	k, N = len(n), n.sum()
	n0 = (N - (n ** 2).sum() / N) / (k - 1)
	msb = (n * (g.mean() - df[col].mean()) ** 2).sum() / (k - 1)
	return (msb - within) / n0


def share_removed(d, cols):
	fit = (d.season <= FIT[1]).to_numpy()
	X = np.column_stack([np.ones(len(d))] + [d[c].fillna(0).to_numpy(float) for c in cols])
	b = ols(X[fit], d.U.to_numpy(float)[fit])
	d = d.assign(adj=d.U - X[:, 1:] @ b[1:])
	t0 = tau2(d, "U")
	return 1 - tau2(d, "adj") / t0 if t0 > 0 else np.nan


def main():
	T = pd.read_parquet(SCR / "f4_team.parquet")
	out = {}
	for name, cols in (("home fingerprint HF", ["HF"]), ("home and road parts H, R", ["H", "R"]), ("weather (relative and absolute exposure)", ["wx_team", "wabs_team"]), ("park factor + park term", ["pf", "W_park"])):
		obs = share_removed(T, cols)
		bs = []
		frs = T.fr.unique()
		for _ in range(300):
			pick = rng.choice(frs, len(frs))
			parts = []
			for j, f in enumerate(pick):
				p = T[T.fr == f].copy()
				p["fr"] = f"{f}_{j}"
				parts.append(p)
			bs.append(share_removed(pd.concat(parts), cols))
		out[name] = {"share of franchise variance removed": round(float(obs), 3), "ci": ci(bs)}
	(RES / "f4c.json").write_text(json.dumps(out, indent=1))
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
