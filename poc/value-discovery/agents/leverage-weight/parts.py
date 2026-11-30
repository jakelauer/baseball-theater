"""leverage-weight, stage 2: v2.1's per-row credit (runs) split into the part priced play by play and the rest.

`rows21(cfg)` copies the per-row arithmetic of war-v21's `build21` (agents/war-v21/v21.py, lines 140-207,
imported library unchanged) and returns the three row frames (batter, pitcher, fielder) BEFORE grouping, so
each row can be re-priced with play weights. Asserted: grouping them reproduces `build21` exactly.

Per row, with the ledger (ledger.py):
  batter   E_b = sum over his PAs of (lw - m[season, pitcher-batting]),  Rb = off + posadj - E_b
           (park, schedule, double plays, advancement leftover, running, DH adjustment)
  pitcher  E_p = sum over batters faced of (-lw - e[season, faced a pitcher]),  Rp = pitv - E_p
           (park, schedule, non-PA plays, ball-in-play give to fielders, battery, mirror, framing)
  fielder  Rf = fldv + pos_adj (all of it; priced at his row-mean weight)
A weighted row = the E part summed play by play with each play's weight, plus the rest times the mean
weight of the plays the row was earned on (batter and runner plays; plays pitched; plays on the field).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

sys.path.insert(0, str(C.AG / "war-v21"))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

K = ["season", "gid", "team", "player"]


def rows21(R: v21.Rows21, cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	"""Copy of build21's row arithmetic (v21.py), returned per row instead of grouped."""
	bat, pit, fld = R.bat, R.pit, R.fld
	phi = float(R.c.phi.iloc[0])
	s = cfg["s"]
	sc = cfg["bip"] == "statcast"
	o_bat = bat.bat_lw_raa + (bat.sched if cfg["sched"] else 0.0)
	o_dp = bat.c_dp_bat if cfg["dpfix"] else bat.dp_raa
	if cfg["perplay"]:
		pp = bat.season.isin(R.pp_seasons).to_numpy()
		o_advb = np.where(pp, bat.c_pp_bat_m + (1 - s) * bat.c_adv_bat_u, (1 - s) * bat.c_adv_bat)
		o_runpa = np.where(pp, bat.c_pp_run_m + s * bat.c_br_pa_u, s * bat.c_br_pa)
	else:
		o_advb = (1 - s) * bat.c_adv_bat
		o_runpa = s * bat.c_br_pa
	o_run = o_runpa + bat.c_br_np + bat.c_br_alone + (0.0 if cfg["dpfix"] else bat.c_br_dp)
	off = o_bat + o_dp + o_advb + o_run
	p_st = 1 - cfg["steal_c"]
	p_pocs = 1.0 if cfg["pko_p"] else p_st
	if cfg["wpb"] == "v2":
		p_wp, p_pb = 1 - cfg["wp_c"], 0.0
	else:
		p_wp = p_pb = cfg["p_wpb"]
	bat_p = (p_st - 0.5) * pit.c_nst + (p_pocs - 0.5) * pit.c_npocs + (p_wp - 1.0) * pit.c_nwp + p_pb * pit.c_npb
	cat = fld.pos.to_numpy() == 2
	bat_c = np.where(cat, (0.5 - p_st) * fld.c_nst + (0.5 - p_pocs) * fld.c_npocs + (1 - p_wp) * fld.c_nwp - p_pb * fld.c_npb, 0.0)
	q = cfg["mirror_q"]
	if cfg["mirror"]:
		m_p_bat = p_st * pit.c_bst + p_pocs * pit.c_bpocs + p_wp * pit.c_bwp + p_pb * pit.c_bpb + pit.c_bpko
		m_p_fld = pit.c_dp + (1 - q) * (pit.c_err + pit.c_of) + q * (pit.c_rnamed + pit.c_rpot)
		m_c_bat = np.where(cat, (1 - p_st) * fld.c_bst + (1 - p_pocs) * fld.c_bpocs + (1 - p_wp) * fld.c_bwp + (1 - p_pb) * fld.c_bpb, 0.0)
		m_f = fld.c_dp + fld.ipot_v + (1 - q) * (fld.c_err + fld.c_of + fld.pot_v)
	else:
		m_p_bat = m_p_fld = 0.0
		m_c_bat = m_f = 0.0
	is_sc_p = pit.season.isin(R.sc_seasons).to_numpy() & sc
	mode = "play" if sc else cfg["bip"]
	if mode == "team":
		give = phi * pit.bip * pit.t_rate
	elif mode == "play":
		give = phi * pit.bipres_lw_raa
	else:
		give = sum(v2.PHI_TYPE[k] * pit["res_" + k] for k in v2.PHI_TYPE)
	pk = cfg["park"]
	give = np.where(is_sc_p, pit["scg_" + pk], give)
	p_own = np.where(is_sc_p, pit["sco_" + pk], 0.0)
	p_fr = pit.fr_give if cfg["framing"] else 0.0
	pitv = pit.lw_def_raa + (pit.sched if cfg["sched"] else 0.0) - give + p_own + bat_p - p_fr + m_p_bat + m_p_fld
	is_sc_f = fld.season.isin(R.sc_seasons).to_numpy() & sc
	rng = phi * (fld.tz_adj + fld.slack)
	if mode == "type":
		rng = rng + (fld._pool_type - phi * fld._t_res) * fld.type_extra_unit
	rng = np.where(is_sc_f, fld["scf_" + pk], rng)
	f_cat = fld.cat_raa + bat_c + (fld.fr_cat if cfg["framing"] else 0.0) + m_c_bat
	fldv = rng + f_cat + m_f
	cb, cp, cf = v2.conv(R, cfg, bat.season), v2.conv(R, cfg, pit.season), v2.conv(R, cfg, fld.season)
	B = pd.DataFrame({"season": bat.season, "gid": bat.gid, "team": bat.team, "player": bat.player, "pa": bat.pa, "raa": off + bat.posadj_b,
		"sched": bat.sched if cfg["sched"] else 0.0, "conv": cb, "rep": bat["rep_" + cfg["rep"]]})
	P = pd.DataFrame({"season": pit.season, "gid": pit.gid, "team": pit.team, "player": pit.player, "bf": pit.bf, "outs": pit.outs, "sp_outs": pit.sp_outs, "raa": pitv,
		"sched": pit.sched if cfg["sched"] else 0.0, "conv": cp, "rep": pit["rep_" + cfg["rep"]]})
	F = pd.DataFrame({"season": fld.season, "gid": fld.gid, "team": fld.team, "player": fld.player, "pos": fld.pos, "outs": fld.outs, "raa": fldv + fld.pos_adj, "conv": cf, "rep": 0.0})
	return B, P, F


def check(R: v21.Rows21, cfg: dict) -> float:
	B, P, F = rows21(R, cfg)
	war = pd.concat([(t.conv * t.raa + t.rep).groupby([t.season, t.team, t.player]).sum() for t in (B, P, F)]).groupby(level=[0, 1, 2]).sum()
	ref = v21.build21(R, cfg).set_index(["season", "team", "player"]).war
	return float((war.reindex(ref.index) - ref).abs().max())


if __name__ == "__main__":
	R = v21.Rows21()
	print("max |rows21 grouped - build21| wins:", check(R, v21.v21cfg()))
