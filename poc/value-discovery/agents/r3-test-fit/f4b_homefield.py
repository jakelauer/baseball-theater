"""Idea 4 follow-up: the home-field fingerprint HF (home-game minus road-game real-runs residual, per 81 games).
Does it stay with the park or with the franchise (lag-matched pairs across park moves)? Does it line up with the
park factor? Franchise means of U and HF for the write-up (our own derived numbers).
Reads scratch/f4_team.parquet (from f4_franchise.py). Writes results/f4b.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import RES, SCR, SEED, ci

rng = np.random.default_rng(SEED)


def lag_matched(P, col):
	g = P.groupby(["lag", "same"]).apply(lambda d: pd.Series({"r": np.mean(d[col + "1"] * d[col + "2"]), "n": len(d)}), include_groups=False).unstack("same").dropna()
	w = np.minimum(g[("n", True)], g[("n", False)])
	return float(np.sum(w * g[("r", True)]) / w.sum()), float(np.sum(w * g[("r", False)]) / w.sum())


def main() -> None:
	T = pd.read_parquet(SCR / "f4_team.parquet")
	out = {}
	for col in ("HF", "H", "U"):
		Z = T[["fr", "site", "season", col]].copy()
		Z[col] = (Z[col] - Z[col].mean()) / Z[col].std()
		P = Z.merge(Z, on="fr", suffixes=("1", "2"))
		P = P[(P.season2 > P.season1)]
		P["lag"] = P.season2 - P.season1
		P["same"] = P.site1 == P.site2
		mv = Z.groupby("fr").site.nunique()
		mv = mv[mv > 1].index
		P = P[P.fr.isin(mv) & (P.lag <= 12)]
		a, b = lag_matched(P, col)
		bs = []
		for _ in range(300):
			pick = rng.choice(mv, len(mv))
			PP = pd.concat([P[P.fr == f] for f in pick])
			try:
				x, y = lag_matched(PP, col)
				bs.append([x, y, x - y])
			except Exception:
				pass
		bs = np.array(bs)
		out[f"{col}: lag-matched r, same park vs different park (moved franchises)"] = {"same": round(a, 3), "ci same": ci(bs[:, 0]), "different": round(b, 3), "ci different": ci(bs[:, 1]), "diff": round(a - b, 3), "ci diff": ci(bs[:, 2])}
	fm = T.groupby("fr")[["U", "HF", "H", "R", "pf"]].mean()
	out["franchise means: corr(HF, park factor)"] = round(float(fm.HF.corr(fm.pf)), 3)
	out["team-season: corr(HF, pf)"] = round(float(T.HF.corr(T.pf)), 3)
	out["franchise mean U (wins/162): 5 lowest, 5 highest"] = {**fm.U.nsmallest(5).round(2).to_dict(), **fm.U.nlargest(5).round(2).to_dict()}
	out["franchise mean HF (wins per 81 home games beyond road): 5 lowest, 5 highest"] = {**fm.HF.nsmallest(5).round(2).to_dict(), **fm.HF.nlargest(5).round(2).to_dict()}
	sd_true = {}
	for c in ("U", "HF"):
		g = T.groupby("fr")[c]
		n = g.size()
		within = (g.var(ddof=1) * (n - 1)).sum() / (n - 1).sum()
		k, N = len(n), n.sum()
		n0 = (N - (n ** 2).sum() / N) / (k - 1)
		msb = (n * (g.mean() - T[c].mean()) ** 2).sum() / (k - 1)
		sd_true[c] = round(float(np.sqrt(max((msb - within) / n0, 0))), 3)
	out["true franchise SD (method of moments, wins)"] = sd_true
	(RES / "f4b.json").write_text(json.dumps(out, indent=1))
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
