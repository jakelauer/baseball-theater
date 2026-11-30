"""Part 4: platoon exposure. Context to neutralise, or part of the player's value?

Run from the worktree root, after park.py:  python3 poc/value-discovery/agents/context-v2/platoon.py

Platoon advantage = the batter hits from the side opposite the pitcher's hand (switch hitters
always have it). Value `a` = linear-weight value relative to the batter's type, park-adjusted (v2h).
Measures:
  1. League platoon gap per season: value per PA with the advantage minus without (non-pitchers).
  2. Exposure value of a batter-season = (his share of PA with the advantage - league share)
     x league gap x PA, in runs. This is what an M17-style "cell baseline" (judging each PA
     against the league mean for its batter-side x pitcher-hand cell) would take away.
  3. Who controls the share? Variance of the share explained by the batter's own side
     (L / R / switch); year-to-year correlation for players who stayed vs players who moved team
     (if movers keep their share, it travels with the player; if not, it is the manager's).
  4. Is a player's own platoon split a real trait? Odd/even-game reliability of the split
     (rate with advantage minus rate without), regulars.
"""
from __future__ import annotations

import json
import pathlib
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")


def main() -> None:
	pa = pd.read_parquet(SCRATCH / "pa.parquet", columns=["season", "gid", "batteam", "batter", "bh", "ph", "switch", "isp", "lw"])
	pk = pd.read_parquet(SCRATCH / "park_terms.parquet", columns=["park_v2h"])
	pa["a"] = pa.lw - pa.groupby(["season", "isp"]).lw.transform("mean") - pk.park_v2h.to_numpy()
	pa = pa[~pa.isp].copy()
	pa["adv"] = (pa.bh.astype(str) != pa.ph.astype(str))
	pa["batter"] = pa.batter.astype(str)
	res = {}
	gap = pa.groupby(["season", "adv"]).a.mean().unstack()
	gap = gap[True] - gap[False]
	res["league platoon gap, runs per PA (every 3rd season)"] = gap.round(4).iloc[::3].to_dict()
	res["league platoon gap, runs per 600 PA, mean 1998-2025"] = round(float(gap.mean() * 600), 2)
	lg_share = pa.groupby("season").adv.mean()
	res["league share of PA with the advantage, 1998 / 2025"] = [round(float(lg_share.loc[1998]), 3), round(float(lg_share.loc[2025]), 3)]
	# batter-season table
	kind = np.where(pa.switch, "S", pa.bh.astype(str))
	pa["kind"] = kind
	g = pa.groupby(["season", "batter"]).agg(n=("a", "size"), share=("adv", "mean"), team=("batteam", lambda s: s.astype(str).value_counts().index[0]), kind=("kind", lambda s: s.value_counts().index[0]))
	g["expo_runs"] = (g.share - g.index.get_level_values("season").map(lg_share).to_numpy()) * g.index.get_level_values("season").map(gap).to_numpy() * g.n
	reg = g[g.n >= 400]
	res["exposure value, regulars 400+ PA: sd, 5th and 95th percentile, runs per season"] = [round(float(reg.expo_runs.std()), 2), round(float(reg.expo_runs.quantile(0.05)), 2), round(float(reg.expo_runs.quantile(0.95)), 2)]
	part = g[(g.n >= 100) & (g.n < 400)]
	res["exposure value, part-timers 100-399 PA: sd, 5th and 95th percentile, runs per season"] = [round(float(part.expo_runs.std()), 2), round(float(part.expo_runs.quantile(0.05)), 2), round(float(part.expo_runs.quantile(0.95)), 2)]
	res["mean share with advantage by batter kind (L, R, S), 200+ PA"] = g[g.n >= 200].groupby("kind").share.mean().round(3).to_dict()
	m = g[g.n >= 200]
	within = (m.share - m.groupby("kind").share.transform("mean"))
	res["share of variance in advantage share explained by batter kind, 200+ PA"] = round(float(1 - within.var() / m.share.var()), 3)
	# within-kind share (deployment): stayers vs movers year to year
	m = m.assign(dep=within)
	nx = m.reset_index().assign(season=lambda x: x.season - 1)
	j = m.reset_index().merge(nx, on=["season", "batter"], suffixes=("", "_n"))
	j = j[j.kind == j.kind_n]
	st, mv = j[j.team == j.team_n], j[j.team != j.team_n]
	res["deployment part of the share (within batter kind), year-to-year r: stayers, movers (n)"] = [round(float(np.corrcoef(st.dep, st.dep_n)[0, 1]), 3), round(float(np.corrcoef(mv.dep, mv.dep_n)[0, 1]), 3), int(len(st)), int(len(mv))]
	# own platoon split reliability (odd/even games), 400+ PA, single hand only
	pa["odd"] = pd.factorize(pa.gid)[0] % 2
	h = pa[~pa.switch].groupby(["season", "batter", "odd", "adv"]).a.agg(["mean", "size"]).unstack(["odd", "adv"])
	ok = (h["size"] >= 40).all(axis=1)
	h = h[ok]
	s0 = h[("mean", 0, True)] - h[("mean", 0, False)]
	s1 = h[("mean", 1, True)] - h[("mean", 1, False)]
	res["own platoon split, odd/even-game r, one-handed batters with 40+ PA in each cell (n)"] = [round(float(np.corrcoef(s0, s1)[0, 1]), 3), int(ok.sum())]
	# career level: split-half by alternating seasons
	c = pa[~pa.switch].assign(par=pa.season % 2).groupby(["batter", "par", "adv"]).a.agg(["mean", "size"]).unstack(["par", "adv"])
	c = c[(c["size"] >= 300).all(axis=1)]
	c0 = c[("mean", 0, True)] - c[("mean", 0, False)]
	c1 = c[("mean", 1, True)] - c[("mean", 1, False)]
	res["own platoon split, career, even vs odd seasons r, 300+ PA per cell (n)"] = [round(float(np.corrcoef(c0, c1)[0, 1]), 3), int(len(c))]
	# leaderboard 2025 of exposure value (our own stat)
	with zipfile.ZipFile(WARDATA / "retrosheet" / "allplayers.zip") as z:
		a = pd.read_csv(z.open("allplayers.csv"), low_memory=False, encoding="latin-1").drop_duplicates("id")
	nm = (a["first"].astype(str) + " " + a["last"].astype(str)).set_axis(a["id"])
	g25 = g.xs(2025, level="season")
	g25 = g25[g25.n >= 250].assign(name=lambda x: x.index.map(nm)).sort_values("expo_runs")
	pd.concat([g25.head(10), g25.tail(10)])[["name", "team", "kind", "n", "share", "expo_runs"]].round(3).to_csv(HERE / "lb_platoon_exposure_2025.csv")
	(HERE / "platoon_results.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
