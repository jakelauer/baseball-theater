"""Shared helpers: per-game decomposition of the prior study's sequencing-neutral WAR (war_seq).

war_seq is linear in per-game credits once the season-team constants (the ball-in-play pot
slack, replacement shares, league position adjustment) are fixed. We replicate assemble.build's
formulas per player-game, with constants from the full season, and assert that the per-game
credits sum back to build()'s war_seq per player-team-season (exact check, see check()).
"""
import os, sys, pathlib
sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[4]
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(ROOT / "poc" / "war"))
import numpy as np, pandas as pd
import assemble
assemble.DATA = WARDATA          # read-only data lives in another worktree
from assemble import Baselines, build, load_kappa, load_phi, POS_ADJ, DH_ADJ, DH_PA_PER_SEASON, SP_REP, RP_REP, REP_SHARE_POS, OUTS_PER_SEASON, league
HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"


def per_game(b: Baselines, years) -> pd.DataFrame:
	"""One row per (gid, team, player): war_seq credit of that game (wins), split pos/pit, plus pa and outs."""
	phi, kappa = load_phi(), load_kappa()
	key = ["season", "team", "player", "gid"]
	f = build(b, by=["season", "team", "player"])  # for team constants
	tc = f.groupby(["season", "team"])[["t_res", "t_tz", "t_bip", "t_bipon"]].first()
	bat = b.bat[b.bat.season.isin(years)].groupby(key)[["pa", "pa_np", "pa_dh", "bat_lw_raa", "dp_raa", "br_raa"]].sum()
	pit = b.pit[b.pit.season.isin(years)].groupby(key)[["bf", "outs", "sp_outs", "rp_outs", "bip", "lw_def_raa"]].sum()
	fld = b.fld[b.fld.season.isin(years)].groupby(key)[["outs", "tz_adj", "cat_raa", "pos_adj", "bip_on_range"]].sum().rename(columns={"outs": "fld_outs"})
	df = bat.join(pit, how="outer").join(fld, how="outer").fillna(0.0).reset_index()
	df = df.join(tc, on=["season", "team"])
	rpw = df.season.map(b.rpw)
	df["posadj"] = df.pos_adj + df.pa_dh * DH_ADJ / DH_PA_PER_SEASON
	lg = pd.Series(league(df.team, df.season), index=df.index)
	g = [df.season, lg]
	# league adjustment constants from the full season (build() computes them on its season rows)
	fl = f.copy()
	fl["lg"] = league(fl.team, fl.season)
	sums = fl.groupby(["season", "lg"]).agg(pos=("posadj", "sum"), pa=("pa_np", "sum"))
	# build's lgadj uses posadj AFTER no league adj; recover pre-adjustment sum = sum(posadj_final)+sum(lgadj)=0 -> pre sum = -sum(lgadj) ; simpler: recompute from game rows
	pre = df.groupby(["season", lg]).posadj.transform("sum")
	pat = df.groupby(["season", lg]).pa_np.transform("sum")
	df["posadj"] = df.posadj - pre * df.pa_np / pat
	df["off_lw"] = df.bat_lw_raa + df.dp_raa + df.br_raa
	slack = (df.t_res - df.t_tz) * df.bip_on_range / df.t_bipon.replace(0, np.nan)
	df["fld_seq"] = phi * (df.tz_adj + slack.fillna(0.0)) + df.cat_raa
	res_rate = (df.t_res / df.t_bip.replace(0, np.nan)).fillna(0.0)
	df["pit_seq"] = df.lw_def_raa - phi * df.bip * res_rate
	gshare = df.season.map(b.ngames) / 2430.0
	pa_tot = df.groupby("season").pa_np.transform("sum")
	df["rep_pos"] = 1000 * REP_SHARE_POS * gshare * df.pa_np / pa_tot
	raw_p = (SP_REP * df.sp_outs + RP_REP * df.rp_outs) / 27.0
	df["rep_pit"] = 1000 * (1 - REP_SHARE_POS) * gshare * raw_p / raw_p.groupby(df.season).transform("sum")
	df["war_pos"] = kappa * (df.off_lw + df.fld_seq + df.posadj) / rpw + df.rep_pos
	df["war_pit"] = kappa * df.pit_seq / rpw + df.rep_pit
	df["war"] = df.war_pos + df.war_pit
	# runs above average (no replacement), at the park-adjusted per-game credit; wins above avg:
	df["waa_pos"] = kappa * (df.off_lw + df.fld_seq + df.posadj) / rpw
	df["waa_pit"] = kappa * df.pit_seq / rpw
	df["waa"] = df.waa_pos + df.waa_pit
	return df, f


def check(df, f, years):
	a = df.groupby(["season", "team", "player"]).war.sum()
	b_ = f[f.season.isin(years)].set_index(["season", "team", "player"]).war_seq
	d = (a - b_.reindex(a.index)).abs()
	return float(d.max()), float(d.mean())
