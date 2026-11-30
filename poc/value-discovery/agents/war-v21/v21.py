"""WAR v2.1: war-v2 with the adversaries' five corrections, each a switch.

Built on war-v2's library (agents/war-v2/v2.py, imported unchanged: its `Rows` reads war-v2's
row tables, its `V1`/`v2cfg` configurations and `team_pred`). `build21` is a copy of
`v2.build` with the new switches added; with every new switch at its v2 value it reproduces
`v2.build` exactly (asserted in conserve21.py).

New switches (v2 values first):
  mirror   False   correction 1: charge the defence the exact negative of the leftover the
                   offence is credited for (p1_plays.py names who gets which piece)
  mirror_q 0.0     variant of 1 (not the default): the pitcher takes this share of the non-
                   double-play mirror on his plays, the fielders the rest
  s        0.45    correction 2: runner share of the advancement leftover (v2.1: 0.85)
  perplay  False   correction 2, 2024-25: adv-follow's per-play rule where a measured ball exists
  park     "season" correction 3 (Statcast rule only): "none" / "season" (v2) / "pooled" (v2.1)
  steal_c  0.5     correction 4: catcher share of steal attempts (v2.1: 0.40)
  pko_p    False   correction 4: pickoff-caught-stealing plays go to the pitcher in full
  wpb      "v2"    correction 5: "v2" = half of wild pitches to the catcher, passed balls his;
                   "pool" = the pitcher gets `p_wpb` of wild pitches AND passed balls, the catcher the rest
  p_wpb    0.85
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "war-v2"))
import v2  # noqa: E402  (war-v2, unchanged)

SCR = HERE / "scratch"
K = ["gid", "team", "player"]
NEW = dict(mirror=False, mirror_q=0.0, perplay=False, park="season", steal_c=0.5, pko_p=False, wpb="v2", p_wpb=0.85)
V1 = {**v2.V1, **NEW}
V2 = {**v2.v2cfg(), **NEW}
STEPS = [
	("v2", {}),
	("1 + defensive mirror to named defenders", dict(mirror=True)),
	("2a + runner share 0.85", dict(s=0.85)),
	("2b + per-play runner rule where Statcast exists (2024-25)", dict(perplay=True)),
	("3 + park rate pooled over 2024-25 (Statcast rule only)", dict(park="pooled")),
	("4 + running game: catcher 0.40, pickoffs to the pitcher", dict(steal_c=0.4, pko_p=True)),
	("5 + wild pitches and passed balls: pitcher 0.85 of both  = v2.1", dict(wpb="pool")),
]
SC = dict(bip="statcast", framing=True)
PIT_COMPS = ["dp", "err", "of", "bst", "bpocs", "bwp", "bpb", "bpko", "rnamed", "rpot", "nst", "npocs", "nwp", "npb"]
FLD_COMPS = ["dp", "err", "of", "bst", "bpocs", "bwp", "bpb", "bpko", "nst", "npocs", "nwp", "npb"]
PP_COMPS = ["pp_bat_m", "adv_bat_u", "pp_run_m", "br_pa_u"]


def ladder() -> list[tuple[str, dict]]:
	out, cfg = [], dict(V2)
	for name, ch in STEPS:
		cfg = {**cfg, **ch}
		out.append((name, dict(cfg)))
	return out


def v21cfg(**kw) -> dict:
	return {**ladder()[-1][1], **kw}


def _centre(t: pd.DataFrame, cols: list[str], expo: str, by: list[str]) -> None:
	"""c_<col> = col - exposure x (league total / league exposure), per season (and position)."""
	for c in cols:
		rate = t.groupby(by)[c].transform("sum") / t.groupby(by)[expo].transform("sum")
		t["c_" + c] = t[c] - t[expo] * rate.fillna(0.0)


class Rows21(v2.Rows):
	def __init__(self, seasons: list[int] | None = None) -> None:
		super().__init__(seasons)
		pit, fld, bat = self.pit, self.fld, self.bat
		sel = (lambda x: x[x.season.isin(seasons)]) if seasons is not None else (lambda x: x)
		# ---- mirror and battery pieces. Centring uses FULL-season league rates, as v2 does.
		mp = pd.read_parquet(SCR / "m_pit.parquet")
		mf = pd.read_parquet(SCR / "m_fld.parquet")
		fullp = pd.read_parquet(v2.SCR / "rows_pit.parquet", columns=["season", "gid", "team", "player", "bf"]).merge(mp, on=["season"] + K, how="left")
		fullf = pd.read_parquet(v2.SCR / "rows_fld.parquet", columns=["season", "gid", "team", "player", "pos", "pa_on"]).merge(mf, on=["season"] + K + ["pos"], how="left")
		for t, cols in ((fullp, PIT_COMPS), (fullf, FLD_COMPS)):
			t[cols] = t[cols].fillna(0.0)
		self.m_unplaced = {"pitcher-row pieces with no pitcher row (runs)": float(mp[PIT_COMPS].sum().sum() - fullp[PIT_COMPS].sum().sum()), "fielder pieces with no fielder row (runs)": float(mf[FLD_COMPS].sum().sum() - fullf[FLD_COMPS].sum().sum())}
		_centre(fullp, PIT_COMPS, "bf", ["season"])
		_centre(fullf, FLD_COMPS, "pa_on", ["season", "pos"])
		cc = lambda cols: ["c_" + c for c in cols]
		n0 = len(pit)
		self.pit = pit = pit.merge(sel(fullp)[["season"] + K + cc(PIT_COMPS)], on=["season"] + K, how="left")
		assert len(pit) == n0
		n0 = len(fld)
		self.fld = fld = fld.merge(sel(fullf)[["season"] + K + ["pos"] + cc(FLD_COMPS)], on=["season"] + K + ["pos"], how="left")
		assert len(fld) == n0
		# team pots (team-season), centred by the team's plate appearances against
		mt = pd.read_parquet(SCR / "m_team.parquet")
		tpa = fullp.groupby(["season", "team"]).bf.sum()
		tt = mt.groupby(["season", "team"])[["m_pot", "m_ipot"]].sum().reindex(tpa.index).fillna(0.0)
		for c in ("m_pot", "m_ipot"):
			rate = tt[c].groupby(level="season").transform("sum") / tpa.groupby(level="season").transform("sum")
			tt["c_" + c] = tt[c] - tpa * rate
		self.tt = tt
		kf = pd.MultiIndex.from_arrays([fld.season, fld.team])
		inf = fld.pos.between(3, 6).to_numpy()
		ff = pd.read_parquet(v2.SCR / "rows_fld.parquet", columns=["season", "team", "pos", "bip_on_range"])
		ib = ff[ff.pos.between(3, 6)].groupby(["season", "team"]).bip_on_range.sum()
		fld["ishare"] = np.where(inf, fld.bip_on_range / kf.map(ib.replace(0, np.nan)).to_numpy(), 0.0)
		fld["ishare"] = fld.ishare.fillna(0.0)
		fld["pot_v"] = fld.type_extra_unit * kf.map(tt.c_m_pot).to_numpy()
		fld["ipot_v"] = fld.ishare * kf.map(tt.c_m_ipot).to_numpy()
		# ---- per-play runner rule pieces (2024-25)
		op = pd.read_parquet(SCR / "off_pp.parquet")
		fullb = pd.read_parquet(v2.SCR / "rows_bat.parquet", columns=["season", "gid", "team", "player", "pa"]).merge(op, on=["season"] + K, how="left")
		fullb[PP_COMPS] = fullb[PP_COMPS].fillna(0.0)
		_centre(fullb, PP_COMPS, "pa", ["season"])
		n0 = len(bat)
		self.bat = bat = bat.merge(sel(fullb)[["season"] + K + cc(PP_COMPS)], on=["season"] + K, how="left")
		assert len(bat) == n0
		bat[cc(PP_COMPS)] = bat[cc(PP_COMPS)].fillna(0.0)
		self.pp_seasons = tuple(int(y) for y in op.season[(op.pp_bat_m != 0)].unique())
		# ---- Statcast rule by park mode
		for mode in ("none", "season", "pooled"):
			fs = [(SCR / f"sc_fld_{mode}_{y}.parquet", SCR / f"sc_pit_{mode}_{y}.parquet") for y in v2.SC_YEARS]
			fs = [f for f in fs if f[0].exists()]
			if not fs:
				continue
			x = pd.concat([pd.read_parquet(a) for a, _ in fs], ignore_index=True)
			gp = pd.concat([pd.read_parquet(b) for _, b in fs], ignore_index=True).rename(columns={"sc_give": "scg_" + mode})[K + ["scg_" + mode]]
			own = x[x.pos == 1].rename(columns={"sc_fld": "sco_" + mode})[K + ["sco_" + mode]]
			n0 = len(self.pit)
			self.pit = self.pit.merge(gp, on=K, how="left").merge(own, on=K, how="left")
			assert len(self.pit) == n0
			n0 = len(self.fld)
			self.fld = self.fld.merge(x[x.pos > 1].rename(columns={"sc_fld": "scf_" + mode}), on=K + ["pos"], how="left")
			assert len(self.fld) == n0
			self.pit[["scg_" + mode, "sco_" + mode]] = self.pit[["scg_" + mode, "sco_" + mode]].fillna(0.0)
			self.fld["scf_" + mode] = self.fld["scf_" + mode].fillna(0.0)


def build21(R: Rows21, cfg: dict, by: tuple[str, ...] = ("season", "team", "player"), parts: bool = False) -> pd.DataFrame:
	"""Copy of v2.build with the v2.1 switches. Identical to v2.build when they are at NEW's values."""
	by = list(by)
	bat, pit, fld = R.bat, R.pit, R.fld
	phi = float(R.c.phi.iloc[0])
	s = cfg["s"]
	sc = cfg["bip"] == "statcast"
	# ---- offence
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
	# ---- battery shares (relative to the prior's built-in split: steals 50/50, wild pitches pitcher, passed balls catcher)
	p_st = 1 - cfg["steal_c"]
	p_pocs = 1.0 if cfg["pko_p"] else p_st
	if cfg["wpb"] == "v2":
		p_wp, p_pb = 1 - cfg["wp_c"], 0.0
	else:
		p_wp = p_pb = cfg["p_wpb"]
	bat_p = (p_st - 0.5) * pit.c_nst + (p_pocs - 0.5) * pit.c_npocs + (p_wp - 1.0) * pit.c_nwp + p_pb * pit.c_npb
	cat = fld.pos.to_numpy() == 2
	bat_c = np.where(cat, (0.5 - p_st) * fld.c_nst + (0.5 - p_pocs) * fld.c_npocs + (1 - p_wp) * fld.c_nwp - p_pb * fld.c_npb, 0.0)
	# ---- mirror
	q = cfg["mirror_q"]
	if cfg["mirror"]:
		m_p_bat = p_st * pit.c_bst + p_pocs * pit.c_bpocs + p_wp * pit.c_bwp + p_pb * pit.c_bpb + pit.c_bpko
		m_p_fld = pit.c_dp + (1 - q) * (pit.c_err + pit.c_of) + q * (pit.c_rnamed + pit.c_rpot)
		m_c_bat = np.where(cat, (1 - p_st) * fld.c_bst + (1 - p_pocs) * fld.c_bpocs + (1 - p_wp) * fld.c_bwp + (1 - p_pb) * fld.c_bpb, 0.0)
		m_f = fld.c_dp + fld.ipot_v + (1 - q) * (fld.c_err + fld.c_of + fld.pot_v)
	else:
		m_p_bat = m_p_fld = 0.0
		m_c_bat = m_f = 0.0
	# ---- pitching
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
	p_m = m_p_bat + m_p_fld
	pitv = pit.lw_def_raa + (pit.sched if cfg["sched"] else 0.0) - give + p_own + bat_p - p_fr + p_m
	# ---- fielding
	is_sc_f = fld.season.isin(R.sc_seasons).to_numpy() & sc
	rng = phi * (fld.tz_adj + fld.slack)
	if mode == "type":
		rng = rng + (fld._pool_type - phi * fld._t_res) * fld.type_extra_unit
	rng = np.where(is_sc_f, fld["scf_" + pk], rng)
	f_cat = fld.cat_raa + bat_c + (fld.fr_cat if cfg["framing"] else 0.0) + m_c_bat
	f_m = m_f
	fldv = rng + f_cat + f_m
	cb, cp, cf = v2.conv(R, cfg, bat.season), v2.conv(R, cfg, pit.season), v2.conv(R, cfg, fld.season)
	rep_b, rep_p = bat["rep_" + cfg["rep"]], pit["rep_" + cfg["rep"]]
	B = pd.DataFrame({**{k: bat[k] for k in by}, "pa": bat.pa, "pa_np": bat.pa_np, "off": off, "posadj": bat.posadj_b, "rep": rep_b, "waa": cb * (off + bat.posadj_b)})
	P = pd.DataFrame({**{k: pit[k] for k in by}, "bf": pit.bf, "outs": pit.outs, "sp_outs": pit.sp_outs, "rp_outs": pit.rp_outs, "pit": pitv, "rep": rep_p, "waa": cp * pitv})
	F = pd.DataFrame({**{k: fld[k] for k in by}, "fld_outs": fld.outs, "fld": fldv, "posadj": fld.pos_adj, "waa": cf * (fldv + fld.pos_adj)})
	if parts:
		B["o_bat"], B["o_dp"], B["o_advb"], B["o_run"] = o_bat, o_dp, o_advb, o_run
		P["p_give"], P["p_own"], P["p_wp"], P["p_fr"] = -give, p_own, bat_p, -p_fr
		P["p_mbat"], P["p_mfld"] = m_p_bat, m_p_fld
		F["f_range"], F["f_cat"] = rng, f_cat
		F["f_mdp"] = (fld.c_dp + fld.ipot_v) if cfg["mirror"] else 0.0
		F["f_mof"] = (1 - q) * fld.c_of if cfg["mirror"] else 0.0
		F["f_merr"] = (1 - q) * fld.c_err if cfg["mirror"] else 0.0
		F["f_mpot"] = (1 - q) * fld.pot_v if cfg["mirror"] else 0.0
		F["f_mcat"] = m_c_bat
	out = pd.concat([B.groupby(by).sum(), P.groupby(by).sum(), F.groupby(by).sum()]).groupby(level=list(range(len(by)))).sum()
	out["raa"] = out.off + out.fld + out.posadj + out.pit
	out["war"] = out.waa + out.rep
	return out.reset_index()
