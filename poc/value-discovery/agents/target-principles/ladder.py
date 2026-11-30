"""The target ladder: per (season, team[, half]) expected-win targets and the layer each step strips.

Shared by analyze.py. All win quantities are in wins per 162 games.

Ladder (each step strips one more thing; layers are the differences, so they add up exactly):
  real   actual win%
  P0     PythagenPat on real runs                         L1   = real - P0    run-to-win conversion (close games, bullpen timing)
  P1     BaseRuns+ runs scored, real runs allowed         L2o  = P0 - P1      offence order of events ("clutch" hitting)
  P2x    BaseRuns+ both sides                             L2d  = P1 - P2x     defence order of events
  P2b    basic BaseRuns scored, BaseRuns+ allowed         L3o  = P2x - P2b    offence events basic BaseRuns ignores
  P2     basic BaseRuns both sides (= the prior "bsr")    L3d  = P2b - P2     defence events basic BaseRuns ignores
  P3a    offence BIP hits at league BABIP                 L4ob = P2 - P3a     offence BABIP
  P3     ...and offence HR per air ball at league rate    L4oh = P3a - P3     offence HR per air ball
  P4a    defence BIP hits allowed at league BABIP         L4db = P3 - P4a     defence BABIP (pitching + fielding)
  P4     ...and HR per air ball allowed at league rate    L4dh = P4a - P4     defence HR per air ball
  N0, N2x, N2, N4   P0, P2x, P2, P4 with park and schedule removed;   Lctx = P2x - N2x  (context, not luck)

BaseRuns+ adds the events basic BaseRuns leaves out (steals, caught stealing, double plays,
reaching on error, wild pitches / passed balls / balks):
  A = H + BB + HBP + ROE - HR - CS - GDP
  B = m (1.4 TB - 0.6 H - 3 HR + 0.1 (BB + HBP + ROE) + 0.9 (SB + WP + PB + BK - CS - GDP))
  C = AB - H - ROE + CS + GDP,   D = HR,   runs = A B / (B + C) + D
  [memory, adapted from the Smyth/Tango extended BaseRuns forms; coefficients not tuned here]
Both forms set m each season so league BaseRuns equal league runs.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
LINE = ["ab", "h", "tb", "single", "double", "triple", "hr", "walk", "hbp", "k", "bip_n", "bip_h", "air", "pa", "risp",
		"sb", "cs", "gdp", "roe", "wpx", "dre", "dwe"]
PEN = ["p_pa", "p_ab", "p_h", "p_tb", "p_hr", "p_walk", "p_hbp", "p_k"]
LAYERS = ["L1", "L2o", "L2d", "L3o", "L3d", "L4ob", "L4oh", "L4db", "L4dh", "Lctx"]
STRIP = LAYERS[:-1]  # luck-candidate layers (context is removed by rule, not by the luck test)


def baseruns(h, tb, hr, bb, ab, m):
	a = h + bb - hr
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * bb)
	return a * b / (b + ab - h) + hr


def baseruns_plus(h, tb, hr, bb, ab, sb, cs, gdp, roe, wpx, m):
	a = h + bb + roe - hr - cs - gdp
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * (bb + roe) + 0.9 * (sb + wpx - cs - gdp))
	c = ab - h - roe + cs + gdp
	return a * b / (b + c) + hr


def pyth(rs, ra, g):
	"""PythagenPat win% x 162."""
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


def _solve(f, target):
	lo, hi = 0.3, 3.0
	for _ in range(60):
		mid = (lo + hi) / 2
		if f(mid) < target:
			lo = mid
		else:
			hi = mid
	return (lo + hi) / 2


def _plus(c, m, p=""):
	return baseruns_plus(c[p + "h"], c[p + "tb"], c[p + "hr"], c[p + "walk"] + c[p + "hbp"], c[p + "ab"], c[p + "sb"], c[p + "cs"], c[p + "gdp"], c[p + "roe"], c[p + "wpx"], m)


class League:
	"""Season constants from full seasons: BaseRuns multipliers, league BABIP and HR per air ball,
	league reliever BaseRuns per PA, and each team's opponent ratings (games vs that team excluded)."""

	def __init__(self, tg: pd.DataFrame) -> None:
		s = tg.groupby("season")
		self.lg = s[LINE + ["a_" + c for c in LINE] + PEN + ["rs"]].sum()
		self.lg["g"] = s.size()
		self.babip = self.lg.bip_h / self.lg.bip_n
		self.hrair = self.lg.hr / self.lg.air
		self.mult, self.multx = {}, {}
		ts = tg.groupby(["season", "team"])[LINE + ["rs"]].sum()
		for y, d in ts.groupby(level=0):
			self.mult[y] = _solve(lambda mm: baseruns(d.h, d.tb, d.hr, d.walk + d.hbp, d.ab, mm).sum(), d.rs.sum())
			self.multx[y] = _solve(lambda mm: _plus(d, mm).sum(), d.rs.sum())
		m = self.lg.index.map(self.mult)
		self.pen_rpa = baseruns(self.lg.p_h, self.lg.p_tb, self.lg.p_hr, self.lg.p_walk + self.lg.p_hbp, self.lg.p_ab, m) / self.lg.p_pa
		self.lg_pg = self.lg.rs / self.lg.g
		# opponent ratings: opponent O's BaseRuns+ scored / allowed per game in its games against
		# everyone except team T (rows of tg with team=O, opp=T are removed from O's totals)
		cols = LINE + ["a_" + c for c in LINE]
		ts_all = tg.groupby(["season", "team"])[cols].sum()
		ts_all["g"] = tg.groupby(["season", "team"]).size()
		ot = tg.groupby(["season", "team", "opp"])[cols].sum()
		ot["g"] = tg.groupby(["season", "team", "opp"]).size()
		ot = ot.reset_index()
		base = ts_all.reindex(pd.MultiIndex.from_frame(ot[["season", "team"]])).to_numpy()
		rest = pd.DataFrame(base - ot[ts_all.columns].to_numpy(), columns=ts_all.columns)
		mm = ot.season.map(self.multx).to_numpy()
		r_rs = _plus(rest, mm) / rest.g
		r_ra = _plus(rest, mm, "a_") / rest.g
		self.opp_rating = pd.DataFrame({"season": ot.season, "opp": ot.team, "team": ot.opp, "o_rs": r_rs.to_numpy(), "o_ra": r_ra.to_numpy()}).set_index(["season", "team", "opp"])


def targets(tg: pd.DataFrame, lg: League, keys: list[str]) -> pd.DataFrame:
	"""Targets and layers per group (keys always start with season, team)."""
	t = tg.join(lg.opp_rating, on=["season", "team", "opp"])
	agg = t.groupby(keys)[LINE + ["a_" + c for c in LINE] + PEN + ["p_runs", "rs", "ra", "win"]].sum()
	agg["g"] = t.groupby(keys).size()
	agg["pf"] = t.groupby(keys).pf.mean()
	agg["o_rs"] = t.groupby(keys).o_rs.mean()
	agg["o_ra"] = t.groupby(keys).o_ra.mean()
	season = agg.index.get_level_values("season")
	m = season.map(lg.mult).to_numpy()
	mx = season.map(lg.multx).to_numpy()
	babip = season.map(lg.babip).to_numpy()
	hrair = season.map(lg.hrair).to_numpy()
	lgpg = season.map(lg.lg_pg).to_numpy()
	o = {}
	for side, p in (("o", ""), ("d", "a_")):
		c = {k: agg[p + k].to_numpy(dtype=float) for k in LINE}
		bb = c["walk"] + c["hbp"]
		o[side + "_bsr"] = baseruns(c["h"], c["tb"], c["hr"], bb, c["ab"], m)
		o[side + "_plus"] = _plus(c, mx)
		# BABIP at league rate: scale BIP hits (singles, doubles, triples) so BIP hits = BIP x league BABIP
		f = np.where(c["bip_h"] > 0, c["bip_n"] * babip / np.maximum(c["bip_h"], 1), 1.0)
		xtb_bip = (c["single"] + 2 * c["double"] + 3 * c["triple"]) * f
		h_b = c["h"] - c["bip_h"] + c["bip_h"] * f
		tb_b = c["tb"] - (c["single"] + 2 * c["double"] + 3 * c["triple"]) + xtb_bip
		o[side + "_xb"] = baseruns(h_b, tb_b, c["hr"], bb, c["ab"], m)
		# then HR per air ball at league rate (extra or missing HR swap with air outs)
		dh = c["air"] * hrair - c["hr"]
		o[side + "_xbh"] = baseruns(h_b + dh, tb_b + 4 * dh, c["hr"] + dh, bb, c["ab"], m)
		o[side + "_babip"] = c["bip_h"] / c["bip_n"]
		o[side + "_hrair"] = c["hr"] / c["air"]
		o[side + "_obp"] = (c["h"] + bb) / c["pa"]
		o[side + "_slg"] = c["tb"] / c["ab"]
		o[side + "_k"] = c["k"] / c["pa"]
		o[side + "_run"] = (c["sb"] - 2 * c["cs"] - c["gdp"]) / c["pa"]
		o[side + "_roe"] = c["roe"] / c["pa"]
		o[side + "_re24"] = c["dre"]
		o[side + "_wpa"] = c["dwe"]
	g = agg.g.to_numpy(dtype=float)
	rs, ra = agg.rs.to_numpy(dtype=float), agg.ra.to_numpy(dtype=float)
	out = pd.DataFrame(index=agg.index)
	out["g"] = g
	out["real"] = agg.win.to_numpy() / g * 162
	out["P0"] = pyth(rs, ra, g)
	out["P1"] = pyth(o["o_plus"], ra, g)
	out["P2x"] = pyth(o["o_plus"], o["d_plus"], g)
	out["P2b"] = pyth(o["o_bsr"], o["d_plus"], g)
	out["P2"] = pyth(o["o_bsr"], o["d_bsr"], g)
	out["P3a"] = pyth(o["o_xb"], o["d_bsr"], g)
	out["P3"] = pyth(o["o_xbh"], o["d_bsr"], g)
	out["P4a"] = pyth(o["o_xbh"], o["d_xb"], g)
	out["P4"] = pyth(o["o_xbh"], o["d_xbh"], g)
	pf = agg.pf.to_numpy()
	adj_o = pf * agg.o_ra.to_numpy() / lgpg
	adj_d = pf * agg.o_rs.to_numpy() / lgpg
	out["N0"] = pyth(rs / adj_o, ra / adj_d, g)
	out["N2x"] = pyth(o["o_plus"] / adj_o, o["d_plus"] / adj_d, g)
	out["N2"] = pyth(o["o_bsr"] / adj_o, o["d_bsr"] / adj_d, g)
	out["N4"] = pyth(o["o_xbh"] / adj_o, o["d_xbh"] / adj_d, g)
	out["L1"] = out.real - out.P0
	out["L2o"] = out.P0 - out.P1
	out["L2d"] = out.P1 - out.P2x
	out["L3o"] = out.P2x - out.P2b
	out["L3d"] = out.P2b - out.P2
	out["L4ob"] = out.P2 - out.P3a
	out["L4oh"] = out.P3a - out.P3
	out["L4db"] = out.P3 - out.P4a
	out["L4dh"] = out.P4a - out.P4
	out["Lctx"] = out.P2x - out.N2x
	# the prior study's single BaseRuns step, for reference: real runs -> basic BaseRuns
	out["L2o_basic"] = out.P0 - pyth(o["o_bsr"], ra, g)
	out["L2d_basic"] = pyth(o["o_bsr"], ra, g) - out.P2
	for k, v in o.items():
		if not k.endswith(("_bsr", "_xb", "_xbh", "_plus")):
			out[k] = v
	out["rs"], out["ra"] = rs, ra
	out["bsr_rs"], out["bsr_ra"], out["plus_rs"], out["plus_ra"] = o["o_bsr"], o["d_bsr"], o["o_plus"], o["d_plus"]
	out["rd_abs"] = np.abs(rs - ra) / g
	out["env"] = (rs + ra) / g / (2 * lgpg)
	# bullpen quality: runs (basic BaseRuns) its relievers saved vs league relievers, per 162 games
	pm = {k: agg[k].to_numpy(dtype=float) for k in PEN}
	pen_bsr = baseruns(pm["p_h"], pm["p_tb"], pm["p_hr"], pm["p_walk"] + pm["p_hbp"], pm["p_ab"], m)
	out["pen_saved"] = (season.map(lg.pen_rpa).to_numpy() * pm["p_pa"] - pen_bsr) / g * 162
	out["pen_k"] = pm["p_k"] / pm["p_pa"]
	out["risp_share"] = agg.risp.to_numpy() / agg.pa.to_numpy()
	return out
