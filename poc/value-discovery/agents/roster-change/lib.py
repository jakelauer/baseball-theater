"""Shared machinery for the roster-change tests (R1 across seasons, R2 across the trade deadline, R3 by side).

The idea in one paragraph. A player's credit is measured in a SOURCE set of games (last season, or this
season before the deadline) and turned into a rate per unit of playing time, shrunk toward replacement
level with a ballast k:  rate = credit / (playing time + k).  In a DESTINATION set of games (this season,
or after the deadline) every team's players are sorted into
  stayers    had source playing time with this same team
  arrivals   had source playing time, none of it with this team (their rate was earned elsewhere)
  no prior   no source playing time at all (valued at replacement: rate 0, playing time kept as a regressor)
and the team's destination result is regressed on  sum(destination playing time x source rate)  for each
group. Arrivals' rates share neither games nor teammates with the result they must explain, so their
slope is the clean test of whether credit belongs to the player or was smeared from his old teammates.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
RES = HERE / "results"
FRANCHISE = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}
GRID = (25, 50, 100, 200, 400, 800, 1600)
PHI = 0.465
TRAIN_END = 2014
NBOOT = 2000

# name -> (position-player wins column, pitcher wins column). Playing time: PA for the first, outs for the second.
VARIANTS = {
	"ours: sequencing-neutral (phi 0.465)": ("war_pos_seq", "war_pit_seq"),
	"ours: context (RE24)": ("war_pos_ctx", "war_pit_ctx"),
	"FanGraphs-design replica": ("war_pos_lw", "war_pit_fip"),
	"B-R-design replica": ("war_pos_lw", "war_pit_ra"),
	"seq, phi = 0 (pitchers keep the pot; fielders get nothing)": ("wpos_phi0", "wpit_phi0"),
	"seq, phi = 1 (fielders get the whole pot)": ("wpos_phi1", "wpit_phi1"),
	"seq, nobody credited for baserunning": ("war_pos_seq_nobr", "war_pit_seq"),
	"context, batter gets the whole play (runners only steals)": ("war_pos_ball", "war_pit_ctx"),
	"seq, full plays-made fielding": ("war_pos_seq_fullfld", "war_pit_ra_seq"),
	"NEGATIVE CONTROL: team smear": ("smear_pos", "smear_pit"),
	"control: 75% ours + 25% smear": ("mix25_pos", "mix25_pit"),
	"control: 50% ours + 50% smear": ("mix50_pos", "mix50_pit"),
	"control: 25% ours + 75% smear": ("mix75_pos", "mix75_pit"),
}
REF = "ours: sequencing-neutral (phi 0.465)"
# run components (runs above average, positive = good for the player's team) -> playing-time column
RUN_COMPS = {
	"r_bat": "pa", "r_br": "pa", "r_batctx": "pa", "r_ballgap": "pa", "r_off_smear": "pa",
	"p_lw": "outs", "p_nonbip": "outs", "p_own": "outs", "p_team": "outs", "p_fip": "outs", "p_rest": "outs", "p_def_smear": "outs",
	"f_tz": "fld_outs", "f_slack": "fld_outs", "f_cat": "fld_outs",
}
KREF = {"pa": ("r_bat", "y_off"), "outs": ("p_lw", "y_def"), "fld_outs": ("f_tz", "y_def")}


def load(name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
	ps = pd.read_parquet(SCRATCH / f"ps_{name}.parquet")
	tg = pd.read_parquet(SCRATCH / f"tg_{name}.parquet")
	ps["fr"], tg["fr"] = ps.team.replace(FRANCHISE), tg.team.replace(FRANCHISE)
	k, rpw = ps.kappa, ps.rpw
	new = {}
	for phi, tag in ((0.0, "phi0"), (PHI, "phichk"), (1.0, "phi1")):
		new[f"wpos_{tag}"] = k * (ps.off_lw + phi * (ps.tz_adj + ps.slack_seq) + ps.cat_raa + ps.posadj) / rpw + ps.rep_pos
		new[f"wpit_{tag}"] = k * (ps.lw_def_raa - phi * ps.ded_seq) / rpw + ps.rep_pit
	assert np.allclose(new["wpos_phichk"], ps.war_pos_seq) and np.allclose(new["wpit_phichk"], ps.war_pit_seq)
	new["war_pit_ra_seq"] = k * (ps.lw_def_raa - ps.ded_tz) / rpw + ps.rep_pit
	grp = ps.groupby(["season", "team"])
	tsum = lambda c: grp[c].transform("sum")
	# Negative control: every player gets his team's average credit per unit of playing time.
	new["smear_pos"] = ps.pa * tsum("war_pos_seq") / tsum("pa")
	new["smear_pit"] = ps.outs * tsum("war_pit_seq") / tsum("outs")
	for a in (25, 50, 75):
		new[f"mix{a}_pos"] = (1 - a / 100) * ps.war_pos_seq + a / 100 * new["smear_pos"]
		new[f"mix{a}_pit"] = (1 - a / 100) * ps.war_pit_seq + a / 100 * new["smear_pit"]
	# each variant's credit split into the part a player shares with his teammates (team rate x his playing time) and his own deviation
	for cp, cq in VARIANTS.values():
		for c, ptc in ((cp, "pa"), (cq, "outs")):
			if c + "_tm" not in new and not c.startswith(("smear", "mix")):
				v = new[c] if c in new else ps[c]
				new[c + "_tm"] = ps[ptc] * v.groupby([ps.season, ps.team]).transform("sum") / tsum(ptc)
				new[c + "_own"] = v - new[c + "_tm"]
	# --- run components
	new["r_bat"] = ps.bat_lw_raa + ps.dp_raa  # batting events at average value
	new["r_br"] = ps.br_raa  # baserunning: extra advancement, steals, advances on errors
	new["r_batctx"] = ps.bat_ctx_raa - new["r_bat"]  # what RE24 adds to the batter over linear weights
	new["r_ballgap"] = (ps.re_bat_raa + ps.re_run_raa) - (ps.bat_ctx_raa + ps.br_raa)  # credit that moves when the batter keeps the whole play
	new["r_off_smear"] = ps.pa * (tsum("off_lw")) / tsum("pa")
	new["p_lw"] = ps.lw_def_raa  # pitcher keeps everything (phi = 0)
	new["p_nonbip"] = ps.lw_def_raa - ps.bipres_lw_raa  # strikeouts, walks, homers, hit batters, wild pitches, park, schedule
	new["p_own"] = ps.bipres_lw_raa - ps.ded_seq  # his own ball-in-play results relative to his team's rate
	new["p_team"] = ps.ded_seq  # his team's ball-in-play result rate x his balls in play
	new["p_fip"] = ps.pit_fip
	new["p_rest"] = ps.lw_def_raa - ps.pit_fip
	new["p_def_smear"] = ps.outs * (tsum("lw_def_raa") + tsum("cat_raa")) / tsum("outs")
	new["f_tz"] = ps.tz_adj  # his own plays-made rating
	new["f_slack"] = ps.slack_seq  # the rest of the team's ball-in-play result, shared by playing time
	new["f_cat"] = ps.cat_raa
	ps = pd.concat([ps, pd.DataFrame(new)], axis=1)
	# targets: per 162, season-demeaned later
	sc = 162 / tg.g
	tg["y_off"], tg["y_def"] = tg.n_rs * sc, -tg.n_ra * sc
	tg["y_off_real"], tg["y_def_real"] = tg.nreal_rs * sc, -tg.nreal_ra * sc
	tg["y_off_raw"], tg["y_def_raw"] = tg.bsr_rs * sc, -tg.bsr_ra * sc
	return ps, tg


def pieces(src: pd.DataFrame, dst: pd.DataFrame, g_src: pd.Series, g_dst: pd.Series, cols: dict[str, str], min_arr: float = 0.0) -> dict:
	"""Team pieces for every (credit column, ballast). `src` and `dst` carry a common `skey` (the destination season).

	Returns {"L": {(col, k): frame[stay, arr]}, "P": {(col, k): frame[stay, dep]}, "pt": playing time per 162 of arrivals,
	no-prior players and departures (PA and outs), "n": shares};
	every frame is indexed by (skey, fr) and is per 162 team games. L = destination playing time x source rate
	(levels); P = source playing time with the same team x the same rate ("what we had").
	"""
	pts = sorted(set(cols.values()) | {"pa", "outs", "bf"})
	vals = list(cols)
	pl = src.groupby(["skey", "player"])[vals + pts].sum()
	d = dst[["skey", "fr", "player"] + pts].groupby(["skey", "fr", "player"], as_index=False).sum()
	s = src[["skey", "fr", "player"] + pts].groupby(["skey", "fr", "player"], as_index=False).sum()
	src_keys = pd.MultiIndex.from_frame(s[["skey", "fr", "player"]])
	dst_keys = pd.MultiIndex.from_frame(d[["skey", "fr", "player"]])
	d_pl = pd.MultiIndex.from_frame(d[["skey", "player"]])
	in_src = d_pl.isin(pl.index)
	on_t = dst_keys.isin(src_keys)
	big = (pl.pa + pl.bf).reindex(d_pl).fillna(0).to_numpy() >= min_arr
	cat = np.where(on_t, "stay", np.where(in_src & big, "arr", "nop"))
	s_cat = np.where(src_keys.isin(dst_keys), "stay", "dep")
	s_pl = pd.MultiIndex.from_frame(s[["skey", "player"]])
	sc_d = (162 / g_dst).reindex(pd.MultiIndex.from_frame(d[["skey", "fr"]])).to_numpy()
	sc_s = (162 / g_src).reindex(pd.MultiIndex.from_frame(s[["skey", "fr"]])).to_numpy()
	out = {"L": {}, "P": {}}
	dk, sk = [d.skey, d.fr], [s.skey, s.fr]
	for k in GRID:
		rate = pd.DataFrame({c: pl[c] / (pl[cols[c]] + k) for c in vals})
		rd = rate.reindex(d_pl).fillna(0.0).to_numpy()
		rs = rate.reindex(s_pl).to_numpy()
		vd = rd * np.column_stack([d[cols[c]].to_numpy() for c in vals]) * sc_d[:, None]
		vs = rs * np.column_stack([s[cols[c]].to_numpy() for c in vals]) * sc_s[:, None]
		vd = pd.DataFrame(vd, columns=vals)
		vs = pd.DataFrame(vs, columns=vals)
		ld = {c: vd[cat == c].groupby([x[cat == c] for x in dk]).sum() for c in ("stay", "arr")}
		ls = {c: vs[s_cat == c].groupby([x[s_cat == c] for x in sk]).sum() for c in ("stay", "dep")}
		idx = g_dst.index
		for c in vals:
			out["L"][(c, k)] = pd.DataFrame({n: ld[n][c].reindex(idx).fillna(0.0) for n in ("stay", "arr")})
			out["P"][(c, k)] = pd.DataFrame({n: ls[n][c].reindex(idx).fillna(0.0) for n in ("stay", "dep")})
	pt = {}
	for c in ("arr", "nop"):
		m = cat == c
		for col in ("pa", "outs"):
			pt[f"{c}_{col}"] = (d[col][m] * sc_d[m]).groupby([d.skey[m], d.fr[m]]).sum()
	m = s_cat == "dep"
	for col in ("pa", "outs"):
		pt[f"dep_{col}"] = (s[col][m] * sc_s[m]).groupby([s.skey[m], s.fr[m]]).sum()
	out["pt"] = pd.DataFrame(pt).reindex(g_dst.index).fillna(0.0)
	share = lambda c, col: (d[col] * (cat == c)).groupby(dk).sum() / d[col].groupby(dk).sum()
	out["n"] = pd.DataFrame({f"{c}_{col}_share": share(c, col) for c in ("stay", "arr", "nop") for col in ("pa", "outs")}).reindex(g_dst.index)
	out["n"]["n_arr"] = pd.Series(cat == "arr").groupby(dk).sum().reindex(g_dst.index).fillna(0)
	return out


def demean(x: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
	"""Remove season means (the league's run environment and the 81-win mean carry no information here)."""
	return x - x.groupby(level=0).transform("mean")


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
	return np.linalg.lstsq(X, y, rcond=None)[0]


def choose_k(P: dict, col: str, y: pd.Series, train: np.ndarray) -> int:
	"""Ballast with the best training-season correlation between the projected team total and the target."""
	best = None
	for k in GRID:
		x = demean(P["L"][(col, k)].sum(axis=1)).to_numpy()[train]
		if x.std() == 0:
			continue
		r = np.corrcoef(x, y.to_numpy()[train])[0, 1]
		if best is None or r > best[0]:
			best = (r, k)
	return best[1]


def boot_idx(n: int, seed: int) -> np.ndarray:
	return np.random.default_rng(seed).integers(0, n, (NBOOT, n))


def ci(a: np.ndarray) -> tuple[float, float]:
	return float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))


def fmt(pt: float, a: np.ndarray, d: int = 2) -> str:
	lo, hi = ci(a)
	return f"{pt:+.{d}f} ({lo:+.{d}f}, {hi:+.{d}f})"


def reg_stats(X: np.ndarray, y: np.ndarray, j: int) -> tuple[np.ndarray, float]:
	"""OLS with intercept; returns coefficients (without intercept) and the partial R-squared of column j."""
	A = np.column_stack([np.ones(len(y)), X])
	b = ols(A, y)
	sse = ((y - A @ b) ** 2).sum()
	A0 = np.delete(A, j + 1, axis=1)
	sse0 = ((y - A0 @ ols(A0, y)) ** 2).sum()
	return b[1:], 1 - sse / sse0
