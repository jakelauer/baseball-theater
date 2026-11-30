"""The target ladder: per (season, team[, half]) expected-win targets and the layer each step strips.

Shared by analyze.py. All win quantities are in wins per 162 games.

Ladder (each step strips one more thing; layers are the differences, so they add up exactly):
  real   actual win%
  P0     PythagenPat on real runs                       L1  = real - P0   run-to-win conversion
  P1     BaseRuns runs scored, real runs allowed        L2o = P0 - P1     offence sequencing ("clutch" hitting)
  P2     BaseRuns both sides  (= "bsr")                 L2d = P1 - P2     defence sequencing (pitching with men on)
  P3a    offence BIP hits at league BABIP               L4ob = P2 - P3a   offence BABIP
  P3     ...and offence HR per air ball at league rate  L4oh = P3a - P3   offence HR/air-ball
  P4a    defence BIP hits allowed at league BABIP       L4db = P3 - P4a   defence BABIP (includes fielding)
  P4     ...and HR per air ball allowed at league rate  L4dh = P4a - P4   defence HR/air-ball
  N2     P2 with park and schedule removed (= "third")  Lctx = P2 - N2    park + schedule (context, not luck)
  N4     P4 with park and schedule removed
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
LINE = ["ab", "h", "tb", "single", "double", "triple", "hr", "walk", "hbp", "k", "bip_n", "bip_h", "air", "pa", "risp"]
PEN = ["p_pa", "p_ab", "p_h", "p_tb", "p_hr", "p_walk", "p_hbp", "p_k"]
LAYERS = ["L1", "L2o", "L2d", "L4ob", "L4oh", "L4db", "L4dh", "Lctx"]


def baseruns(h, tb, hr, bb, ab, m):
	a = h + bb - hr
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * bb)
	return a * b / (b + ab - h) + hr


def pyth(rs, ra, g):
	"""PythagenPat win% x 162."""
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


class League:
	"""Season constants from full seasons: BaseRuns multiplier, league BABIP and HR per air ball,
	league reliever BaseRuns per PA, and each team's opponent ratings (games vs that team excluded)."""

	def __init__(self, tg: pd.DataFrame) -> None:
		self.tg = tg
		s = tg.groupby("season")
		self.lg = s[LINE + ["a_" + c for c in LINE] + PEN + ["rs"]].sum()
		self.lg["g"] = s.size()
		self.babip = self.lg.bip_h / self.lg.bip_n
		self.hrair = self.lg.hr / self.lg.air
		self.mult = {}
		ts = tg.groupby(["season", "team"])[LINE + ["rs"]].sum()
		for y, d in ts.groupby(level=0):
			lo, hi = 0.5, 2.0
			for _ in range(50):
				mid = (lo + hi) / 2
				if baseruns(d.h, d.tb, d.hr, d.walk + d.hbp, d.ab, mid).sum() < d.rs.sum():
					lo = mid
				else:
					hi = mid
			self.mult[y] = (lo + hi) / 2
		m = self.lg.index.map(self.mult)
		self.pen_rpa = baseruns(self.lg.p_h, self.lg.p_tb, self.lg.p_hr, self.lg.p_walk + self.lg.p_hbp, self.lg.p_ab, m) / self.lg.p_pa
		self.lg_pg = self.lg.rs / self.lg.g
		# opponent ratings: opponent's BaseRuns scored / allowed per game against everyone else
		ts_all = tg.groupby(["season", "team"])[LINE + ["a_" + c for c in LINE]].sum()
		ts_all["g"] = tg.groupby(["season", "team"]).size()
		# for opponent O of team T: O's totals minus O's games vs T. In tg, O's games vs T are rows team=O, opp=T.
		ot = tg.groupby(["season", "team", "opp"])[LINE + ["a_" + c for c in LINE]].sum()
		ot["g"] = tg.groupby(["season", "team", "opp"]).size()
		ot = ot.reset_index()  # team = O (the opponent), opp = T
		base = ts_all.reindex(pd.MultiIndex.from_frame(ot[["season", "team"]])).to_numpy()
		rest = pd.DataFrame(base - ot[ts_all.columns].to_numpy(), columns=ts_all.columns)
		mm = ot.season.map(self.mult).to_numpy()
		r_rs = baseruns(rest.h, rest.tb, rest.hr, rest.walk + rest.hbp, rest.ab, mm) / rest.g
		r_ra = baseruns(rest.a_h, rest.a_tb, rest.a_hr, rest.a_walk + rest.a_hbp, rest.a_ab, mm) / rest.g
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
	babip = season.map(lg.babip).to_numpy()
	hrair = season.map(lg.hrair).to_numpy()
	lgpg = season.map(lg.lg_pg).to_numpy()
	o = {}
	for side, p in (("o", ""), ("d", "a_")):
		c = {k: agg[p + k].to_numpy(dtype=float) for k in LINE}
		bb = c["walk"] + c["hbp"]
		o[side + "_bsr"] = baseruns(c["h"], c["tb"], c["hr"], bb, c["ab"], m)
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
	g = agg.g.to_numpy(dtype=float)
	rs, ra = agg.rs.to_numpy(dtype=float), agg.ra.to_numpy(dtype=float)
	out = pd.DataFrame(index=agg.index)
	out["g"] = g
	out["real"] = agg.win.to_numpy() / g * 162
	out["P0"] = pyth(rs, ra, g)
	out["P1"] = pyth(o["o_bsr"], ra, g)
	out["P2"] = pyth(o["o_bsr"], o["d_bsr"], g)
	out["P3a"] = pyth(o["o_xb"], o["d_bsr"], g)
	out["P3"] = pyth(o["o_xbh"], o["d_bsr"], g)
	out["P4a"] = pyth(o["o_xbh"], o["d_xb"], g)
	out["P4"] = pyth(o["o_xbh"], o["d_xbh"], g)
	pf = agg.pf.to_numpy()
	adj_o = pf * agg.o_ra.to_numpy() / lgpg
	adj_d = pf * agg.o_rs.to_numpy() / lgpg
	out["N2"] = pyth(o["o_bsr"] / adj_o, o["d_bsr"] / adj_d, g)
	out["N4"] = pyth(o["o_xbh"] / adj_o, o["d_xbh"] / adj_d, g)
	out["L1"] = out.real - out.P0
	out["L2o"] = out.P0 - out.P1
	out["L2d"] = out.P1 - out.P2
	out["L4ob"] = out.P2 - out.P3a
	out["L4oh"] = out.P3a - out.P3
	out["L4db"] = out.P3 - out.P4a
	out["L4dh"] = out.P4a - out.P4
	out["Lctx"] = out.P2 - out.N2
	for k, v in o.items():
		if not k.endswith(("_bsr", "_xb", "_xbh")):
			out[k] = v
	out["rs_pg"], out["ra_pg"] = rs / g, ra / g
	out["bsr_rs_pg"], out["bsr_ra_pg"] = o["o_bsr"] / g, o["d_bsr"] / g
	out["rd_abs"] = np.abs(rs - ra) / g
	out["env"] = (rs + ra) / g / (2 * lgpg)
	# bullpen quality: runs (BaseRuns) its relievers saved vs league relievers, per 162 games
	pm = {k: agg[k].to_numpy(dtype=float) for k in PEN}
	pen_bsr = baseruns(pm["p_h"], pm["p_tb"], pm["p_hr"], pm["p_walk"] + pm["p_hbp"], pm["p_ab"], m)
	out["pen_saved"] = (season.map(lg.pen_rpa).to_numpy() * pm["p_pa"] - pen_bsr) / g * 162
	out["pen_k"] = pm["p_k"] / pm["p_pa"]
	out["risp_share"] = agg.risp.to_numpy() / agg.pa.to_numpy()
	return out
