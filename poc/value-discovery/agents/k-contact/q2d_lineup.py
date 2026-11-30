"""Question 2 (lineup mixing): do a lineup's runs beyond the sum of its hitters' event credit depend on
how strikeout-heavy and contact hitters are mixed?

Unit: team-game. Outcome y = sum over the team's plate appearances of (run-expectancy change - the event's
season linear weight): the runs the lineup made beyond the sum of its hitters' event-average credit
(v2 credits exactly the linear-weight part to hitters; y is what sequencing-neutral credit leaves out).
Features from the nine starters (first batter in each lineup slot), each hitter described by his season
rates in his OTHER games (leave-this-game-out):
  k_mean   mean strikeout rate of the nine
  k_sd     spread (SD) of strikeout rate across the nine
  adj      "contact behind on-base": mean over slots of (on-base rate of the slot before - lineup mean)
           x (contact rate of this slot - lineup mean), cyclic
  obp_mean, has_p (a pitcher in the lineup) as controls
All standardised on the fit era. Two designs: between (season fixed effects) and within team-season
(team-season fixed effects: the same club's different lineups). Fit 1998-2014, confirm 2015-2025
without 2020, 2023-2025 shown. Intervals: 500 bootstraps of team-seasons (cluster sums of X'X, X'y).

Conservation: any synergy found would have to come out of the hitters' own credit (it is the same runs).

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q2d_lineup.py
Writes results/q2d_lineup.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import RES, SEED, ci, load_pa  # noqa: E402

rng = np.random.default_rng(SEED)
NB = 500


def main() -> None:
	d = load_pa(cols=["season", "gid", "batteam", "batter", "lp", "bat_f", "ev0", "fam", "dre"])
	d = d[d.season != 2020].reset_index(drop=True)
	d["lw"] = d.groupby(["season", "ev0"]).dre.transform("mean")
	d["k"] = (d.ev0 == "K").astype(float)
	d["ob"] = d.fam.isin(["H", "W"]).astype(float)
	gs, gg = d.groupby(["season", "batter"]), d.groupby(["season", "batter", "gid"])
	n = (gs.k.transform("size") - gg.k.transform("size")).clip(lower=1)
	d["n_oth"] = n
	lgk, lgo = d.groupby("season").k.transform("mean"), d.groupby("season").ob.transform("mean")
	# shrink thin samples to the league rate (50 PA of league-average added)
	d["kr"] = (gs.k.transform("sum") - gg.k.transform("sum") + 50 * lgk) / (n + 50)
	d["obr"] = (gs.ob.transform("sum") - gg.ob.transform("sum") + 50 * lgo) / (n + 50)
	y = (d.dre - d.lw).groupby([d.season, d.batteam, d.gid]).sum().rename("y")
	st = d.drop_duplicates(["gid", "batteam", "lp"])[["season", "gid", "batteam", "lp", "kr", "obr", "bat_f"]]
	st = st[st.lp.between(1, 9)]
	K = st.pivot(index=["season", "batteam", "gid"], columns="lp", values="kr")
	O = st.pivot(index=["season", "batteam", "gid"], columns="lp", values="obr")
	P = st.assign(p=(st.bat_f == 1).astype(float)).pivot(index=["season", "batteam", "gid"], columns="lp", values="p")
	ok = K.notna().all(axis=1) & O.notna().all(axis=1)
	K, O, P = K[ok], O[ok], P[ok]
	kv, ov = K.to_numpy(), O.to_numpy()
	con = 1 - kv
	prev = np.roll(ov, 1, axis=1)
	F = pd.DataFrame({"k_mean": kv.mean(axis=1), "k_sd": kv.std(axis=1), "adj": ((prev - ov.mean(axis=1, keepdims=True)) * (con - con.mean(axis=1, keepdims=True))).mean(axis=1),
		"obp_mean": ov.mean(axis=1), "has_p": P.fillna(0).to_numpy().max(axis=1)}, index=K.index)
	F = F.join(y).reset_index()
	F["era"] = np.where(F.season <= 2014, "fit", "test")
	feats = ["k_mean", "k_sd", "adj", "obp_mean", "has_p"]
	sds = {}
	for c in feats[:4]:
		F[c] = F[c] - F.groupby("season")[c].transform("mean")
		sds[c] = float(F.loc[F.era == "fit", c].std())
		F[c] = F[c] / sds[c]
	F["y"] = F.y - F.groupby("season").y.transform("mean")
	F["ts"] = F.season.astype(str) + F.batteam
	out = {"n_team_games": {"fit": int((F.era == "fit").sum()), "test": int((F.era == "test").sum()), "2023-2025": int((F.season >= 2023).sum())}, "fit_era_sd_raw": {k: round(v, 5) for k, v in sds.items()},
		"sd_y_runs_per_game": round(float(F.y.std()), 3), "corr_features_fit": F[F.era == "fit"][feats].corr().round(3).to_dict()}
	res = {}
	for design in ("between (season effects)", "within team-season"):
		G = F.copy()
		if design.startswith("within"):
			for c in feats + ["y"]:
				G[c] = G[c] - G.groupby("ts")[c].transform("mean")
		for era, sel in (("fit 1998-2014", G.era == "fit"), ("test 2015-2025", G.era == "test"), ("2023-2025", G.season >= 2023)):
			x = G[sel]
			X = np.column_stack([np.ones(len(x)), x[feats].to_numpy()])
			yy = x.y.to_numpy()
			cl, _ = pd.factorize(x.ts)
			nc = cl.max() + 1
			XX = np.zeros((nc, X.shape[1], X.shape[1]))
			Xy = np.zeros((nc, X.shape[1]))
			for j in range(X.shape[1]):
				Xy[:, j] = np.bincount(cl, X[:, j] * yy, minlength=nc)
				for k2 in range(X.shape[1]):
					XX[:, j, k2] = np.bincount(cl, X[:, j] * X[:, k2], minlength=nc)
			b = np.linalg.lstsq(XX.sum(0), Xy.sum(0), rcond=None)[0]
			bs = []
			for _ in range(NB):
				w = np.bincount(rng.integers(0, nc, nc), minlength=nc).astype(float)
				bs.append(np.linalg.lstsq(np.tensordot(w, XX, 1), w @ Xy, rcond=None)[0])
			bs = np.array(bs)
			res[f"{design} | {era}"] = {c: {"runs_per_game_per_sd": round(float(b[i + 1]), 4), "ci": ci(bs[:, i + 1]), "runs_per_162_per_sd": round(float(b[i + 1] * 162), 2), "ci_162": [round(float(np.percentile(bs[:, i + 1], 2.5) * 162), 2), round(float(np.percentile(bs[:, i + 1], 97.5) * 162), 2)]} for i, c in enumerate(feats)}
			res[f"{design} | {era}"]["n"] = int(len(x))
			print(design, era, {c: (v["runs_per_162_per_sd"], v["ci_162"]) for c, v in res[f"{design} | {era}"].items() if isinstance(v, dict)}, flush=True)
	out["regressions"] = res
	# how much does a club's season-average lineup spread differ? (to size a season effect)
	tsd = F.groupby("ts")[["k_sd", "adj", "k_mean"]].mean().std()
	out["sd_across_team_seasons_of_the_season_average_feature (in game-level SD units)"] = {k: round(float(v), 3) for k, v in tsd.items()}
	(RES / "q2d_lineup.json").write_text(json.dumps(out, indent=1))
	print(out["sd_across_team_seasons_of_the_season_average_feature (in game-level SD units)"], out["fit_era_sd_raw"], out["sd_y_runs_per_game"])


if __name__ == "__main__":
	main()
