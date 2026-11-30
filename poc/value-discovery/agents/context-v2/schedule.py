"""Part 2: opponent-by-opponent schedule adjustment (and starter-vs-bullpen exposure, H12).

Run from the worktree root, after park.py:  python3 poc/value-discovery/agents/context-v2/schedule.py

Value of a plate appearance `a` = its linear-weight value relative to the batter's type,
minus the production park term (v2h, from park.py), so opponent quality is park-neutral.

  v1   (the prior study's design, re-implemented on the same footing) each opposing team's
       run-prevention rate per PA (for batters) or offence rate (for pitchers), measured in
       its games against everyone except this player's team.
  v15  v1 split by starter / bullpen: the opposing team's starters' rate or relievers'
       rate, whichever the batter actually faced (H12 at team level). Batters only.
  v2   the actual pitcher faced (for batters) / batter faced (for pitchers): that player's
       season rate with every PA against THIS player's TEAM removed, shrunk toward the league
       with k PA (k = noise variance / true-talent variance, estimated on 1998-2014).
  v2p  the same with only PAs against this player himself removed. Leaky: his teammates'
       PAs in the same games share weather, umpire and game state with his, so a pitcher
       who had a bad day against his team looks weak AND the batter looks good. Kept to
       show the size of that leak; not a candidate.
Each term is a per-PA quality of the opponent, centred to league mean zero per season.
The booked adjustment is c x term (c fitted on 1998-2014 as the slope of player value rate on
the term; a perfect, noise-free term would give c = 1). Batters are debited c_b x term (they
faced weak pitchers -> they look better than they are); pitchers are debited c_p x term on
value allowed (credited when they faced strong batters). Booked once on the batter and once
on the pitcher; centred so each side sums to zero over every league-season.
Tests (held out 2015-2025, 2020 flagged and excluded from slopes): PA-weighted slope of player
value rate on each term, with season demeaned, before and after each adjustment; joint
regression on v1 and v2 terms; mover (follows-the-player) check; reliability of exposure.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
TRAIN_END = 2014
TEST = [s for s in range(2015, 2026) if s != 2020]
RNG = np.random.default_rng(1130)


def load() -> pd.DataFrame:
	pa = pd.read_parquet(SCRATCH / "pa.parquet", columns=["season", "gid", "batteam", "pitteam", "batter", "pitcher", "isp", "lw", "starter"])
	pk = pd.read_parquet(SCRATCH / "park_terms.parquet", columns=["park_v2h"])
	for c in ("batteam", "pitteam", "batter", "pitcher"):
		pa[c] = pa[c].astype(str)
	pa["a"] = (pa.lw - pa.groupby(["season", "isp"]).lw.transform("mean") - pk.park_v2h.to_numpy()).astype(np.float64)
	return pa.drop(columns="lw")


def shrink_k(pa: pd.DataFrame, who: str) -> dict:
	"""k = per-PA noise variance / variance of true rates across players, training seasons."""
	t = pa[(pa.season <= TRAIN_END) & (~pa.isp if who == "batter" else True)]
	g = t.groupby(["season", who]).a.agg(["mean", "size", "var"])
	g = g[g["size"] >= 100]
	s2 = float(np.average(g["var"], weights=g["size"]))
	tau2 = float(np.average((g["mean"] - np.average(g["mean"], weights=g["size"])) ** 2, weights=g["size"]) - np.average(s2 / g["size"], weights=g["size"]))
	return {"noise var per PA": round(s2, 4), "true sd per PA": round(float(np.sqrt(max(tau2, 1e-9))), 4), "k (PA)": round(s2 / max(tau2, 1e-9), 1)}


def loo_rating(pa: pd.DataFrame, who: str, other: str, k: float) -> np.ndarray:
	"""Rating of `who` (per PA), excluding every PA against `other` on this row, shrunk with k."""
	tot = pa.groupby(["season", who]).a.agg(["sum", "size"])
	pair = pa.groupby(["season", who, other]).a.agg(["sum", "size"])
	i1 = pd.MultiIndex.from_arrays([pa.season, pa[who]])
	i2 = pd.MultiIndex.from_arrays([pa.season, pa[who], pa[other]])
	s = tot["sum"].reindex(i1).to_numpy() - pair["sum"].reindex(i2).to_numpy()
	n = tot["size"].reindex(i1).to_numpy() - pair["size"].reindex(i2).to_numpy()
	return s / (n + k)


def team_rate(pa: pd.DataFrame, team_col: str, opp_col: str, extra: list[str] | None = None) -> np.ndarray:
	"""The team's per-PA rate in its games against every team except this row's opponent."""
	extra = extra or []
	tot = pa.groupby(["season", team_col] + extra).a.agg(["sum", "size"])
	pair = pa.groupby(["season", team_col, opp_col] + extra).a.agg(["sum", "size"])
	i1 = pd.MultiIndex.from_arrays([pa.season, pa[team_col]] + [pa[e] for e in extra])
	i2 = pd.MultiIndex.from_arrays([pa.season, pa[team_col], pa[opp_col]] + [pa[e] for e in extra])
	s = tot["sum"].reindex(i1).to_numpy() - pair["sum"].reindex(i2).fillna(0).to_numpy()
	n = tot["size"].reindex(i1).to_numpy() - pair["size"].reindex(i2).fillna(0).to_numpy()
	return s / n


def centre(x: np.ndarray, season: pd.Series) -> np.ndarray:
	return x - pd.Series(x).groupby(season.to_numpy()).transform("mean").to_numpy()


def player_table(pa: pd.DataFrame, who: str, team: str, cols: list[str]) -> pd.DataFrame:
	g = pa.groupby(["season", team, who])[["a"] + cols].mean()
	g["n"] = pa.groupby(["season", team, who]).size()
	return g.reset_index()


def demean(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
	out = df.copy()
	for c in cols:
		m = out.groupby("season").apply(lambda d: np.average(d[c], weights=d.n), include_groups=False)
		out[c] = out[c] - out.season.map(m)
	return out


def wls(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
	sw = np.sqrt(w)
	return np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]


def slope_ci(x, y, w, boot):
	f = lambda i: float(wls(x[i, None], y[i], w[i])[0])
	pt = f(np.arange(len(y)))
	bs = [f(i) for i in boot]
	return [round(pt, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def evaluate(tab: pd.DataFrame, terms: list[str], coef: dict, min_n: int = 100) -> dict:
	t = tab[tab.season.isin(TEST) & (tab.n >= min_n)]
	t = demean(t, ["a"] + terms)
	w, y = t.n.to_numpy(float), t.a.to_numpy()
	boot = [RNG.integers(0, len(t), len(t)) for _ in range(300)]
	X = {k: t[k].to_numpy() for k in terms}
	out = {"player-stint-seasons (n >= %d, 2015-2025 excl. 2020)" % min_n: int(len(t))}
	out["slope of value rate on term, before any adjustment"] = {k: slope_ci(X[k], y, w, boot) for k in terms}
	for adj in terms:
		ya = y - coef[adj] * X[adj]
		out[f"after the {adj} adjustment: slope on each term (0 = no dependence left)"] = {k: slope_ci(X[k], ya, w, boot) for k in terms}
	if "v1" in terms and "v2" in terms:
		Xj = np.column_stack([X["v1"], X["v2"]])
		b = wls(Xj, y, w)
		bs = np.array([wls(Xj[i], y[i], w[i]) for i in boot])
		out["joint regression on v1 and v2 terms: coefficients [v1, v2] with intervals"] = [[round(float(b[j]), 3), round(float(np.percentile(bs[:, j], 2.5)), 3), round(float(np.percentile(bs[:, j], 97.5)), 3)] for j in range(2)]
	return out


def movers(tab: pd.DataFrame, terms: list[str], coef: dict, who_n: int = 300) -> dict:
	"""Players with 300+ PA for one team in season s and another team in s+1 (main team each
	season). Change in value rate vs change in opposition term. Assumes the player was equally
	good in both seasons (biased toward stable components; the opposition term is not a skill)."""
	g = tab.sort_values("n").groupby(["season", "player"]).tail(1)
	g = g[g.n >= who_n]
	nx = g.assign(season=g.season - 1)
	j = g.merge(nx, on=["season", "player"], suffixes=("", "_n"))
	j = j[(j.team != j.team_n) & (j.season >= 2014) & (j.season != 2019) & (j.season != 2020)]
	w = 1 / (1 / j.n + 1 / j.n_n)
	dy = (j.a_n - j.a).to_numpy()
	out = {"moves": int(len(j))}
	for k in terms:
		dx = (j[k + "_n"] - j[k]).to_numpy()
		out[k] = {"slope of value change on term change": round(float(wls(dx[:, None], dy, w.to_numpy())[0]), 3), "coefficient used": round(coef[k], 3)}
	return out


def reliability(pa: pd.DataFrame, who: str, cols: list[str]) -> dict:
	"""Odd/even games (alternating by game id) and year-to-year correlation of a player's
	average opposition quality, 300+ PA. Exposure is not a skill: a high value means the
	exposure is systematic (role, lineup slot, platoon use), not noise."""
	gi = pd.factorize(pa.gid)[0] % 2
	d = pa.assign(odd=gi)
	g = d.groupby(["season", who, "odd"])[cols].mean().unstack("odd")
	n = d.groupby(["season", who, "odd"]).size().unstack("odd")
	m = (n[0] >= 150) & (n[1] >= 150)
	out = {}
	for c in cols:
		out[f"{c}: odd/even r"] = round(float(np.corrcoef(g[(c, 0)][m], g[(c, 1)][m])[0, 1]), 3)
	s = d.groupby(["season", who])[cols].mean()
	s = s[d.groupby(["season", who]).size() >= 300].reset_index()
	yy = s.merge(s.assign(season=s.season - 1), on=["season", who], suffixes=("", "_n"))
	for c in cols:
		out[f"{c}: year-to-year r"] = round(float(np.corrcoef(yy[c], yy[c + "_n"])[0, 1]), 3)
	if "v1" in cols and "v2" in cols:
		dd0, dd1 = g[("v2", 0)] - g[("v1", 0)], g[("v2", 1)] - g[("v1", 1)]
		out["v2 - v1: odd/even r"] = round(float(np.corrcoef(dd0[m], dd1[m])[0, 1]), 3)
	return out


def main() -> None:
	pa = load()
	res = {"shrinkage": {"pitchers (value allowed)": shrink_k(pa, "pitcher"), "batters": shrink_k(pa, "batter")}}
	kp, kb = res["shrinkage"]["pitchers (value allowed)"]["k (PA)"], res["shrinkage"]["batters"]["k (PA)"]
	print(res, flush=True)
	# batter side: quality of pitchers faced (value they allow; high = weak pitcher)
	B = pd.DataFrame(index=pa.index)
	B["v1"] = team_rate(pa, "pitteam", "batteam")
	B["v15"] = team_rate(pa, "pitteam", "batteam", ["starter"])
	B["v2"] = loo_rating(pa, "pitcher", "batteam", kp)
	B["v2p"] = loo_rating(pa, "pitcher", "batter", kp)
	# pitcher side: quality of batters faced (high = strong batter)
	P = pd.DataFrame(index=pa.index)
	P["v1"] = team_rate(pa, "batteam", "pitteam")
	P["v2"] = loo_rating(pa, "batter", "pitteam", kb)
	P["v2p"] = loo_rating(pa, "batter", "pitcher", kb)
	for T in (B, P):
		for c in T.columns:
			T[c] = centre(T[c].fillna(0).to_numpy(), pa.season)
	print("terms built", flush=True)
	# fit coefficients on training seasons (player-stint level, n >= 100, season-demeaned)
	coef = {}
	tb = player_table(pa[~pa.isp].join(B), "batter", "batteam", list(B.columns)).rename(columns={"batter": "player", "batteam": "team"})
	tp = player_table(pa.join(P), "pitcher", "pitteam", list(P.columns)).rename(columns={"pitcher": "player", "pitteam": "team"})
	for side, tab, cols in (("batters", tb, list(B.columns)), ("pitchers", tp, list(P.columns))):
		tr = demean(tab[(tab.season <= TRAIN_END) & (tab.n >= 100)], ["a"] + cols)
		coef[side] = {c: float(wls(tr[c].to_numpy()[:, None], tr.a.to_numpy(), tr.n.to_numpy(float))[0]) for c in cols}
	res["coefficients fitted on 1998-2014 (1 = take the term at face value)"] = {s: {k: round(v, 3) for k, v in d.items()} for s, d in coef.items()}
	res["batters: held-out test"] = evaluate(tb, list(B.columns), coef["batters"])
	res["pitchers: held-out test"] = evaluate(tp, list(P.columns), coef["pitchers"])
	res["batters: held-out test, regulars only (400+ PA)"] = evaluate(tb, list(B.columns), coef["batters"], 400)
	res["batters: movers"] = movers(tb, list(B.columns), coef["batters"])
	res["pitchers: movers"] = movers(tp, list(P.columns), coef["pitchers"])
	print("tests done", flush=True)
	# sizes, in runs per season, of the booked adjustment
	sz = {}
	bk = pd.DataFrame({"season": pa.season, "batter": pa.batter, "pitcher": pa.pitcher, "batteam": pa.batteam, "pitteam": pa.pitteam, "isp": pa.isp, "starter": pa.starter, "gid": pa.gid})
	for c in B.columns:
		bk["sb_" + c] = (coef["batters"][c] * B[c]).astype(np.float32)
	for c in P.columns:
		bk["sp_" + c] = (coef["pitchers"][c] * P[c]).astype(np.float32)
	for role, who, pre, base in (("hitters 400+ PA", "batter", "sb_", bk[~bk.isp]), ("pitchers 400+ BF", "pitcher", "sp_", bk)):
		cs = [c for c in bk.columns if c.startswith(pre)]
		s = base.groupby(["season", who])[cs].sum()
		s = s[base.groupby(["season", who]).size() >= 400]
		s = s[s.index.get_level_values("season") != 2020]
		sz[role] = {"sd of season adjustment, runs": s.std().round(2).to_dict(), "sd of v2 minus v1": round(float((s[pre + "v2"] - s[pre + "v1"]).std()), 2), "corr v1, v2": round(float(np.corrcoef(s[pre + "v1"], s[pre + "v2"])[0, 1]), 3)}
	tt = bk[bk.season != 2020]
	team = tt.groupby(["season", "batteam"])[["sb_v1", "sb_v2"]].sum().rename_axis(["season", "team"]).join(tt.groupby(["season", "pitteam"])[["sp_v1", "sp_v2"]].sum().rename_axis(["season", "team"]))
	sz["team-season net (batting minus pitching adjustment), runs"] = {"sd v1": round(float((team.sb_v1 - team.sp_v1).std()), 2), "sd v2": round(float((team.sb_v2 - team.sp_v2).std()), 2), "sd of difference": round(float(((team.sb_v2 - team.sp_v2) - (team.sb_v1 - team.sp_v1)).std()), 2)}
	cons = bk.groupby("season")[[c for c in bk.columns if c[:3] in ("sb_", "sp_")]].sum().abs().max().round(3).to_dict()
	sz["conservation: largest absolute league-season sum of each booked term, runs"] = cons
	res["sizes"] = sz
	# H12: starter vs bullpen exposure. League gap in quality of relievers vs starters faced;
	# each batter's share of PA vs relievers; the part of v2 explained by that exposure.
	h = pa[~pa.isp].assign(q=B.v2.to_numpy()[~pa.isp.to_numpy()])
	gap = h.groupby(["season", "starter"]).q.mean().unstack()
	res["H12: mean quality of pitchers faced, starters minus relievers (runs per PA allowed; positive = starters easier)"] = (gap[True] - gap[False]).round(4).iloc[::3].to_dict()
	pl = h.groupby(["season", "batter"]).agg(n=("q", "size"), rp=("starter", lambda s: 1 - s.mean()), q=("q", "mean"))
	pl = pl[(pl.n >= 400) & (pl.index.get_level_values("season") != 2020)]
	lg_rp = pl.groupby("season").rp.transform("mean")
	expo = (pl.rp - lg_rp) * pl.index.get_level_values("season").map(gap[False] - gap[True]).to_numpy() * pl.n * coef["batters"]["v2"]
	res["H12: share of PA vs relievers, regulars (mean, sd)"] = [round(float(pl.rp.mean()), 3), round(float(pl.rp.std()), 3)]
	res["H12: sd of the starter/bullpen exposure part of the adjustment, runs per season"] = round(float(expo.std()), 2)
	res["H12: v15 vs v1 sd of difference, runs per season (regulars)"] = None
	s = bk[~bk.isp].groupby(["season", "batter"])[["sb_v1", "sb_v15"]].sum()
	s = s[bk[~bk.isp].groupby(["season", "batter"]).size() >= 400]
	res["H12: v15 vs v1 sd of difference, runs per season (regulars)"] = round(float((s.sb_v15 - s.sb_v1).std()), 2)
	res["reliability of opposition faced, batters"] = reliability(pa[~pa.isp].join(B), "batter", list(B.columns))
	res["reliability of opposition faced, pitchers"] = reliability(pa.join(P), "pitcher", list(P.columns))
	bk.drop(columns=["isp", "starter"]).to_parquet(SCRATCH / "sched_terms.parquet", index=False)
	(HERE / "schedule_results.json").write_text(json.dumps(res, indent="\t", default=str) + "\n")
	print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
	main()
