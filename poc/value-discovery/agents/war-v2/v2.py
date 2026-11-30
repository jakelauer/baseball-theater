"""WAR v2: the conserving, sequencing-neutral WAR with the lab's supported changes as switches.

Everything is row-level arithmetic on the stage 2 player-game rows, so a table grouped by
stint, by month or by game adds up to the same totals. A configuration is a dict of switches;
`STEPS` lists the ladder from the prior study's version (v1) to v2, one change at a time.

Switches (defaults = the prior study's carried-forward version, `war_seq` with park+schedule):
  sched    True       schedule term on batter and pitcher (prior study's, coefficients fitted 1998-2014)
  calib    "v1"       runs to wins: "v1" = 0.93 x runs / PythagenPat runs per win (0.93 fitted to real wins);
                      "struct" = runs / (runs per win + league runs per half inning x b), b = half innings
                      pitched beyond batted per home win, a count from the season's games; nothing fitted to wins
  rep      "pa"       replacement wins: "pa" = league pool by plate appearances / role-weighted outs (prior);
                      "game" = every team-game hands out the same 1000/4860 wins, shared inside the game
  dpfix    False      double plays: False = prior (runners carry the double-play leftover AND the batter is
                      charged `dp_raa` for the same thing); True = the batter carries it, once
  s        1.0        runner's share of the advancement leftover on batted balls (prior 1; v2 0.45)
  bip      "team"     pitcher/fielder split of the ball-in-play result beyond type:
                      "team" = prior as coded (pitcher gives up phi x his balls x the TEAM's average result);
                      "play" = pitcher gives up phi x the result on HIS OWN balls; "type" = same with shares
                      by batted-ball type; "statcast" = 2024-25: fielders get fielder play in full per ball
                      (park-adjusted), pitcher keeps the rest; other seasons fall back to "play"
  wp_c     0.0        share of wild-pitch value charged to the catcher (passed balls stay his); v2 0.5
  framing  False      2024-25: zone-model's catcher term, taken from his pitchers pitch by pitch
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
REP_SHARE_POS = 0.57
DH_ADJ, DH_PA = -17.5, 700.0
REP_PER_TEAM_GAME = 1000.0 / 4860.0
REP_WINPCT = 1000.0 / 4860.0  # per team-game; a replacement team is .500 - this = .2942
PHI_TYPE = {"G": 0.71, "F": 0.59, "L": 0.57, "O": 0.89}  # play-validate-bip per-ball shares (adv-bip: these measure chance, see RESULT.md)
SC_YEARS = (2024, 2025)  # seasons with the Statcast ball-in-play rule available
FR_YEARS = (2024, 2025)  # seasons with zone-model's framing term

V1 = dict(sched=True, calib="v1", rep="pa", dpfix=False, s=1.0, bip="team", wp_c=0.0, framing=False)
STEPS = [
	("v1 (prior, park+schedule)", {}),
	("a1 structural runs-to-wins, no fitted scale", dict(calib="struct")),
	("a2 + replacement wins per team-game", dict(rep="game")),
	("b0 + double plays to the batter, once", dict(dpfix=True)),
	("b1 + runner share of advancement 0.45", dict(s=0.45)),
	("c1 + pitcher/fielder split per play", dict(bip="play")),
	("d1 + half of wild pitches to the catcher  = v2", dict(wp_c=0.5)),
]
EXTRA = [
	("v2 + Statcast ball-in-play rule (2024-25)", dict(bip="statcast")),
	("v2 + Statcast rule + framing (2024-25)  = v2 for Statcast seasons", dict(bip="statcast", framing=True)),
	("v2 with by-type shares instead (not adopted)", dict(bip="type")),
]


def ladder() -> list[tuple[str, dict]]:
	"""Cumulative configurations: each step adds its switches to the one before."""
	out, cfg = [], dict(V1)
	for name, ch in STEPS:
		cfg = {**cfg, **ch}
		out.append((name, dict(cfg)))
	return out


def v2cfg(**kw) -> dict:
	return {**ladder()[-1][1], **kw}


class Rows:
	"""The stage 2 tables plus team-season constants."""

	def __init__(self, seasons: list[int] | None = None) -> None:
		rd = lambda n: pd.read_parquet(SCR / f"rows_{n}.parquet")
		self.bat, self.pit, self.fld = rd("bat"), rd("pit"), rd("fld")
		if seasons is not None:
			self.bat, self.pit, self.fld = (t[t.season.isin(seasons)].reset_index(drop=True) for t in (self.bat, self.pit, self.fld))
		self.c = pd.read_parquet(SCR / "season_consts.parquet").set_index("season")
		bat, pit, fld = self.bat, self.pit, self.fld
		# full-season league and team constants (never recomputed on a subset of games)
		full = (lambda n, cols: pd.read_parquet(SCR / f"rows_{n}.parquet", columns=cols)) if seasons is not None else (lambda n, cols: getattr(self, n)[cols])
		fb, fp, ff = full("bat", ["season", "lg", "pa_np", "pa_dh"]), full("pit", ["season", "team", "bip", "bipres_lw_raa", "res_G", "res_F", "res_L", "res_O", "raw_p"]), full("fld", ["season", "team", "lg", "tz_adj", "bip_on_range", "pos_adj"])
		ts = fp.groupby(["season", "team"])[["bip", "bipres_lw_raa", "res_G", "res_F", "res_L", "res_O"]].sum()
		ts = ts.join(ff.groupby(["season", "team"])[["tz_adj", "bip_on_range"]].sum())
		self.ts = ts
		kp = pd.MultiIndex.from_arrays([pit.season, pit.team])
		kf = pd.MultiIndex.from_arrays([fld.season, fld.team])
		pit["t_rate"] = kp.map(ts.bipres_lw_raa / ts.bip.replace(0, np.nan)).to_numpy()
		pit["t_rate"] = pit.t_rate.fillna(0.0)
		share = fld.bip_on_range / kf.map(ts.bip_on_range.replace(0, np.nan)).to_numpy()
		share = share.fillna(0.0)
		fld["slack"] = (kf.map(ts.bipres_lw_raa - ts.tz_adj).to_numpy()) * share
		pool_type = sum(PHI_TYPE[k] * ts["res_" + k] for k in PHI_TYPE)
		self.pool_type = pool_type
		fld["type_extra_unit"] = share  # times (pool_type - phi * t_res), filled in build
		fld["_pool_type"] = kf.map(pool_type).to_numpy()
		fld["_t_res"] = kf.map(ts.bipres_lw_raa).to_numpy()
		# positional league adjustment and the prior's replacement pools
		L = (ff.groupby(["season", "lg"]).pos_adj.sum().add((fb.pa_dh * DH_ADJ / DH_PA).groupby([fb.season, fb.lg]).sum(), fill_value=0.0)) / fb.groupby(["season", "lg"]).pa_np.sum()
		bat["posadj_b"] = bat.pa_dh * DH_ADJ / DH_PA - bat.pa_np * pd.MultiIndex.from_arrays([bat.season, bat.lg]).map(L).to_numpy()
		gshare = self.c.ngames / 2430.0
		bat["rep_pa"] = 1000 * REP_SHARE_POS * bat.season.map(gshare) * bat.pa_np / bat.season.map(fb.groupby("season").pa_np.sum())
		pit["rep_pa"] = 1000 * (1 - REP_SHARE_POS) * pit.season.map(gshare) * pit.raw_p / pit.season.map(fp.groupby("season").raw_p.sum())
		bat["rep_game"] = REP_PER_TEAM_GAME * REP_SHARE_POS * bat.rep_gshare
		pit["rep_game"] = REP_PER_TEAM_GAME * (1 - REP_SHARE_POS) * pit.rep_gshare
		# Statcast and framing rows
		K = ["gid", "team", "player"]

		def read(name: str, years: tuple[int, ...]) -> pd.DataFrame | None:
			fs = [SCR / f"{name}_{y}.parquet" for y in years if (SCR / f"{name}_{y}.parquet").exists()]
			return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else None

		for name, tab, on, cols, yrs in (("sc_pit", "pit", K, ["sc_give", "sc_n"], SC_YEARS), ("fr_pit", "pit", K, ["fr_give"], FR_YEARS), ("fr_cat", "fld", K + ["pos"], ["fr_cat"], FR_YEARS)):
			t = getattr(self, tab)
			x = read(name, yrs)
			if x is not None:
				if name == "fr_cat":
					x["pos"] = 2
				n0 = len(t)
				t = t.merge(x[on + cols], on=on, how="left")
				assert len(t) == n0
				setattr(self, tab, t)
			else:
				for c in cols:
					t[c] = np.nan
		x = read("sc_fld", SC_YEARS)
		self.sc_seasons = tuple(y for y in SC_YEARS if (SCR / f"sc_fld_{y}.parquet").exists())
		if x is not None:
			own = x[x.pos == 1].rename(columns={"sc_fld": "sc_own"})[K + ["sc_own"]]
			n0 = len(self.pit)
			self.pit = self.pit.merge(own, on=K, how="left")
			assert len(self.pit) == n0
			n0 = len(self.fld)
			self.fld = self.fld.merge(x[x.pos > 1], on=K + ["pos"], how="left")
			assert len(self.fld) == n0
			self.sc_unplaced = float(x.sc_fld.sum() - self.pit.sc_own.sum() - self.fld.sc_fld.sum()) if seasons is None else 0.0
		else:
			self.pit["sc_own"] = np.nan
			self.fld["sc_fld"] = np.nan
			self.sc_unplaced = 0.0
		for t, cols in ((self.pit, ["sc_give", "sc_n", "sc_own", "fr_give"]), (self.fld, ["sc_fld", "fr_cat"])):
			t[cols] = t[cols].fillna(0.0)


def conv(R: Rows, cfg: dict, season: pd.Series) -> np.ndarray:
	"""Wins per run for each row's season."""
	c = R.c
	if cfg["calib"] == "v1":
		return season.map(c.kappa / c.rpw).to_numpy()
	return season.map(1.0 / (c.rpw + c.r_hi * c.b_struct)).to_numpy()


def build(R: Rows, cfg: dict, by: tuple[str, ...] = ("season", "team", "player"), parts: bool = False) -> pd.DataFrame:
	"""Player table (runs above average by component, replacement wins, WAR) for one configuration."""
	by = list(by)
	bat, pit, fld = R.bat, R.pit, R.fld
	phi = float(R.c.phi.iloc[0])
	s = cfg["s"]
	sc = cfg["bip"] == "statcast"
	# ---- offence
	o_bat = bat.bat_lw_raa + (bat.sched if cfg["sched"] else 0.0)
	o_dp = bat.c_dp_bat if cfg["dpfix"] else bat.dp_raa
	o_advb = (1 - s) * bat.c_adv_bat
	o_run = s * bat.c_br_pa + bat.c_br_np + bat.c_br_alone + (0.0 if cfg["dpfix"] else bat.c_br_dp)
	off = o_bat + o_dp + o_advb + o_run
	# ---- pitching
	is_sc_p = pit.season.isin(R.sc_seasons).to_numpy() & sc
	mode = "play" if sc else cfg["bip"]
	if mode == "team":
		give = phi * pit.bip * pit.t_rate
	elif mode == "play":
		give = phi * pit.bipres_lw_raa
	else:
		give = sum(PHI_TYPE[k] * pit["res_" + k] for k in PHI_TYPE)
	give = np.where(is_sc_p, pit.sc_give, give)
	p_own = np.where(is_sc_p, pit.sc_own, 0.0)  # the pitcher's own fielding plays (Statcast rule only)
	p_fr = pit.fr_give if cfg["framing"] else 0.0
	pitv = pit.lw_def_raa + (pit.sched if cfg["sched"] else 0.0) - give + p_own - cfg["wp_c"] * pit.c_wp - p_fr
	# ---- fielding
	is_sc_f = fld.season.isin(R.sc_seasons).to_numpy() & sc
	rng = phi * (fld.tz_adj + fld.slack)
	if mode == "type":
		rng = rng + (fld._pool_type - phi * fld._t_res) * fld.type_extra_unit
	rng = np.where(is_sc_f, fld.sc_fld, rng)
	f_cat = fld.cat_raa + cfg["wp_c"] * fld.c_cat_wp + (fld.fr_cat if cfg["framing"] else 0.0)
	fldv = rng + f_cat
	cb, cp, cf = conv(R, cfg, bat.season), conv(R, cfg, pit.season), conv(R, cfg, fld.season)
	rep_b, rep_p = bat["rep_" + cfg["rep"]], pit["rep_" + cfg["rep"]]
	B = pd.DataFrame({**{k: bat[k] for k in by}, "pa": bat.pa, "pa_np": bat.pa_np, "off": off, "posadj": bat.posadj_b, "rep": rep_b, "waa": cb * (off + bat.posadj_b)})
	P = pd.DataFrame({**{k: pit[k] for k in by}, "bf": pit.bf, "outs": pit.outs, "sp_outs": pit.sp_outs, "rp_outs": pit.rp_outs, "pit": pitv, "rep": rep_p, "waa": cp * pitv})
	F = pd.DataFrame({**{k: fld[k] for k in by}, "fld_outs": fld.outs, "fld": fldv, "posadj": fld.pos_adj, "waa": cf * (fldv + fld.pos_adj)})
	if parts:
		B["o_bat"], B["o_dp"], B["o_advb"], B["o_run"] = o_bat, o_dp, o_advb, o_run
		P["p_give"], P["p_own"], P["p_wp"], P["p_fr"] = -give, p_own, -cfg["wp_c"] * pit.c_wp, -p_fr
		F["f_range"], F["f_cat"] = rng, f_cat
	out = pd.concat([B.groupby(by).sum(), P.groupby(by).sum(), F.groupby(by).sum()]).groupby(level=list(range(len(by)))).sum()
	out["raa"] = out.off + out.fld + out.posadj + out.pit
	out["war"] = out.waa + out.rep
	return out.reset_index()


def team_pred(tab: pd.DataFrame, games: pd.Series) -> pd.Series:
	"""Predicted wins per 162 for each team-season: a replacement team plus the WAR earned in
	that team's games (rows are stints, so nothing earned elsewhere is counted)."""
	w = tab.groupby(["season", "team"]).war.sum()
	return (0.5 - REP_WINPCT) * 162 + w * 162 / games.reindex(w.index)


def main_pos(R: Rows) -> pd.DataFrame:
	"""Each player-season's fielding outs by position (for role labels)."""
	return R.fld.groupby(["season", "player", "pos"]).outs.sum().unstack(fill_value=0.0)
