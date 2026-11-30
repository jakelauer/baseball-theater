"""Stage 3: player-game credits -> player-season WAR under several accounting variants.

Everything here is arithmetic on the stage 2 tables: league baselines, park adjustment,
the pitcher/fielder division of the ball-in-play pot, positional adjustment, replacement
level and runs-to-wins. `build(...)` can be run on any subset of games (e.g. a team's odd
or even games) so the same code gives split-half reliabilities.

Variants (columns of the output, all in wins):
  war_fip   neutral linear-weight batting, full plays-made fielding, FIP-only pitching
            (our replica of the FanGraphs design, from the same data as everything else)
  war_ra    neutral batting, full plays-made fielding, pitchers get all runs minus the
            team's fielding (our replica of the Baseball-Reference design)
  war_seq   sequencing-neutral: linear weights for batters AND pitchers, balls in play
            included, pot split PHI fielders / 1-PHI pitchers, team-constrained fielding.
            Counts what happened on every play but not the order plays came in.
  war_ctx   base-out-aware batting and pitching (RE24), pot split PHI fielders / 1-PHI
            pitchers at the team rate, team-constrained fielding; no timing credit
  war_lev   war_ctx with the sites' reliever leverage rule, (1+gmLI)/2
  war_tNN   war_ctx blended NN% of the way to win probability added: every player, not
            only relievers, gets NN% of the credit for *when* his plays happened.
            war_t100 is WPA-based WAR; war_t50 is the proposal's headline.
  clutch    the timing term itself: WPA minus what the same RE24 is worth on average

Two constants are fitted on training seasons only (results/phi.json, results/kappa.json):
PHI, the fielders' share of the ball-in-play pot, and KAPPA, the scale that makes summed
runs above average line up with team wins.
"""
from __future__ import annotations

import json
import pathlib
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"
RES = HERE / "results"

AL = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"}
# Conventional positional adjustments, runs per 162 defensive games (FanGraphs' values).
POS_ADJ = {2: 12.5, 3: -12.5, 4: 2.5, 5: 2.5, 6: 7.5, 7: -7.5, 8: 2.5, 9: -7.5}
DH_ADJ = -17.5
OUTS_PER_SEASON = 4374.0  # 162 games x 27 outs
DH_PA_PER_SEASON = 700.0
REP_SHARE_POS = 0.57  # FanGraphs/B-R joint convention: 1,000 WAR per 2,430 games, 57% to position players
SP_REP, RP_REP = 0.12, 0.03  # wins per 9 innings below average: FanGraphs' .380 and .470 replacement levels
DEFAULT_PHI = 0.5
LAMBDAS = (0.25, 0.5, 0.75, 1.0)
TRAIN_END = 2014


def league(team: pd.Series, season: pd.Series) -> np.ndarray:
	al = team.isin(AL) | ((team == "HOU") & (season >= 2013)) | ((team == "MIL") & (season < 1998))
	return np.where(al, "AL", "NL")


def load_phi() -> float:
	p = RES / "phi.json"
	return json.loads(p.read_text())["phi"] if p.exists() else DEFAULT_PHI


def load_kappa() -> float:
	p = RES / "kappa.json"
	return json.loads(p.read_text())["kappa"] if p.exists() else 1.0


def games() -> pd.DataFrame:
	"""Regular-season games with scores, and each team's game number (for odd/even splits)."""
	with zipfile.ZipFile(DATA / "retrosheet" / "gameinfo.zip") as z:
		g = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "site", "date", "number", "innings", "gametype", "vruns", "hruns", "season"], low_memory=False, encoding="latin-1")
	g = g[(g.gametype == "regular") & (g.season >= 1998) & g.vruns.notna()].copy()
	return g.sort_values(["date", "number", "gid"]).reset_index(drop=True)


def park_factors(g: pd.DataFrame) -> pd.Series:
	"""Run park factor per (season, home team), relative to an average park.

	Classic home/road ratio of total runs per game, pooled over seasons t-1..t+1, corrected
	for the home park being missing from the team's road schedule, and regressed 10% to 1.
	Applied per game to everyone who played in it, so traded players and neutral-site
	series need no special case (a home site with under 20 games in a season gets 1.0).
	"""
	g = g.assign(runs=g.vruns + g.hruns)
	main_site = g.groupby(["season", "hometeam"]).site.agg(lambda s: s.value_counts().index[0])
	home = g.groupby(["season", "hometeam"]).runs.agg(["sum", "size"])
	road = g.groupby(["season", "visteam"]).runs.agg(["sum", "size"])
	out = {}
	for (season, team) in home.index:
		hs = hn = rs = rn = 0.0
		for y in (season - 1, season, season + 1):
			if (y, team) in home.index and main_site.get((y, team)) == main_site[(season, team)]:
				hs += home.loc[(y, team), "sum"]; hn += home.loc[(y, team), "size"]
				rs += road.loc[(y, team), "sum"]; rn += road.loc[(y, team), "size"]
		raw = (hs / hn) / (rs / rn)
		full = raw * 30 / (29 + raw)
		out[(season, team)] = 1 + 0.9 * (full - 1)
	pf = pd.Series(out)
	pf.index.names = ["season", "hometeam"]
	n_main = g[g.site == g.set_index(["season", "hometeam"]).index.map(main_site).to_numpy()].groupby("gid").size()
	return pf, set(n_main.index)


class Baselines:
	"""League baselines computed once from full seasons, then applied to any subset of games."""

	def __init__(self) -> None:
		self.g = games()
		self.pf, self.main_site_games = park_factors(self.g)
		gi = self.g.set_index("gid")
		pfg = pd.Series(self.pf.reindex(pd.MultiIndex.from_arrays([gi.season, gi.hometeam])).to_numpy(), index=gi.index)
		self.pf_game = pfg.where(pfg.index.isin(self.main_site_games), 1.0).fillna(1.0)
		self.bat = pd.read_parquet(DATA / "credit" / "bat.parquet")
		self.pit = pd.read_parquet(DATA / "credit" / "pit.parquet")
		self.fld = pd.read_parquet(DATA / "credit" / "fld.parquet")
		self.def_means = pd.read_parquet(DATA / "credit" / "def_means.parquet")
		for t in (self.bat, self.pit, self.fld):
			t["lg"] = league(t.team, t.season)
			t["pf"] = t.gid.map(self.pf_game).fillna(1.0).to_numpy()
		runs = self.g.groupby("season").apply(lambda d: (d.vruns + d.hruns).sum(), include_groups=False)
		ngames = self.g.groupby("season").size()
		self.rpg = runs / ngames  # both teams
		self.ngames = ngames
		# PythagenPat runs per win at the league run environment.
		self.rpw = 2 * self.rpg / self.rpg ** 0.287
		self.lg_rpa = runs / self.bat.groupby("season").pa.sum()
		# Wins per run inside the win-expectancy model: the slope of game WPA on game RE24 over
		# pitcher-games. The timing term is WPA minus this slope times RE24, so it measures
		# *when* runs came, not a disagreement between two runs-to-wins conversions.
		p = self.pit
		self.wpr = (p.wpa_def * p.re_def).groupby(p.season).sum() / (p.re_def ** 2).groupby(p.season).sum()
		self._prepare()

	def _prepare(self) -> None:
		bat, pit, fld = self.bat, self.pit, self.fld
		rpa = bat.season.map(self.lg_rpa)
		rpw = bat.season.map(self.rpw)
		bat["isp"] = bat.pa_p > bat.pa / 2
		bat["clutch_raw"] = (bat.wpa_bat + bat.wpa_run) - (bat.re_bat + bat.re_run) * bat.season.map(self.wpr)
		# Baselines are MLB-wide (so a stronger league shows up as stronger), separately for
		# pitchers batting and everyone else (so a pitcher's bat is judged against pitchers).
		key = [bat.season, bat.isp]
		for col in ("bat_exp", "bat_lw", "clutch_raw"):
			m = bat.groupby(["season", "isp"])[col].sum() / bat.groupby(["season", "isp"]).pa.sum()
			bat[col + "_raa"] = bat[col] - bat.pa * pd.MultiIndex.from_arrays(key).map(m).to_numpy()
		for col in ("lw_k", "lw_bb", "lw_hr", "lw_roe", "lw_bipx", "br_err"):
			m = bat.groupby(["season", "isp"])[col].sum() / bat.groupby(["season", "isp"]).pa.sum()
			bat["c_" + col] = bat[col] - bat.pa * pd.MultiIndex.from_arrays(key).map(m).to_numpy()
		park = bat.pa * rpa * (bat.pf - 1)
		# "Batter gets the whole play" alternative, for the attribution tests: the play's full
		# RE24 to the batter, and only non-PA events (steals, wild pitches ...) to runners.
		m = bat.groupby(["season", "isp"]).re_bat.sum() / bat.groupby(["season", "isp"]).pa.sum()
		bat["re_bat_raa"] = bat.re_bat - bat.pa * pd.MultiIndex.from_arrays(key).map(m).to_numpy() - park
		m = bat.groupby("season").re_run.sum() / bat.groupby("season").pa.sum()
		bat["re_run_raa"] = bat.re_run - bat.pa * bat.season.map(m)
		bat["c_lw_bipx"] -= park
		bat["bat_ctx_raa"] = bat.bat_exp_raa - park
		bat["bat_lw_raa"] = bat.bat_lw_raa - park
		bat["clutch_bat"] = bat.clutch_raw_raa
		m = bat.groupby("season").br.sum() / bat.groupby("season").pa.sum()
		bat["br_raa"] = bat.br - bat.pa * bat.season.map(m)
		# Double plays for the neutral variant: the neutral weight treats a GDP as a plain out.
		np_rows = bat[~bat.isp]
		dp_rate = np_rows.groupby("season").gdp.sum() / np_rows.groupby("season").dpopp.sum()
		bat["dp_raa"] = -0.37 * (bat.gdp - bat.dpopp * bat.season.map(dp_rate))  # ~0.37 runs: extra cost of the second out
		bat["pa_np"] = np.where(bat.isp, 0, bat.pa)

		rpa = pit.season.map(self.lg_rpa)
		rpw = pit.season.map(self.rpw)
		pit["ctx_base"] = pit.pit_nonbip + pit.pit_bipexp + pit.pit_np
		pit["clutch_raw"] = pit.wpa_def - pit.re_def * pit.season.map(self.wpr)
		park = pit.bf * rpa * (pit.pf - 1)
		# Each pitcher is compared with the MLB average against the same mix of batters he
		# faced: pitchers batting are much easier outs, and before 2022 only some teams saw them.
		dm = self.def_means.set_index(["season", "vp"])
		tot = self.def_means.groupby("season")[["bf"]].sum().bf
		k1 = pd.MultiIndex.from_arrays([pit.season, np.ones(len(pit), dtype=int)])
		k0 = pd.MultiIndex.from_arrays([pit.season, np.zeros(len(pit), dtype=int)])
		bf_np, bip_np = pit.bf - pit.bf_vp, pit.bip - pit.bip_vp

		def expected(col: str, per: str = "bf") -> np.ndarray:
			rate = dm[col] / dm["bf" if per == "bf" else "bipn"]
			n1, n0 = (pit.bf_vp, bf_np) if per == "bf" else (pit.bip_vp, bip_np)
			return n1 * k1.map(rate).fillna(0.0).to_numpy() + n0 * k0.map(rate).to_numpy()

		first = self.def_means.drop_duplicates("season").set_index("season")
		np_ctx = pit.bf * pit.season.map(first.pit_np / tot)
		np_re = pit.bf * pit.season.map(first.re_def_np / tot)
		pit["ctx_base_raa"] = pit.ctx_base - expected("ctx_pa") - np_ctx
		pit["fip_def_raa"] = pit.fip_def - expected("fip_def")
		pit["type_def_raa"] = pit.type_def - expected("type_def")
		pit["re_def_raa"] = pit.re_def - expected("re_def_pa") - np_re
		pit["pot_raa"] = pit.pot - expected("pot", per="bip")
		# sequencing-neutral pieces: every event at its average value, whatever the base-out state
		pit["lw_def_raa"] = pit.lw_def - expected("lw_def") + (pit.pit_np - np_ctx) + park
		pit["bipres_lw_raa"] = pit.bipres_lw - expected("bipres_lw", per="bip")
		for col in ("pk_def", "pbb_def", "phr_def"):
			pit["c_" + col] = pit[col] - expected(col)
		m = pit.groupby("season").clutch_raw.sum() / pit.groupby("season").bf.sum()
		pit["clutch_raw_raa"] = pit.clutch_raw - pit.bf * pit.season.map(m)
		# the park moves runs on every kind of play; book it against the non-pot part
		pit["ctx_base_raa"] += park
		pit["fip_def_raa"] += park
		pit["re_def_raa"] += park
		pit["sp_outs"] = pit.outs * pit.starter
		pit["rp_outs"] = pit.outs * (1 - pit.starter)
		pit["rp_g"] = 1 - pit.starter
		pit["rp_li"] = pit.li_entry.fillna(1.0) * (1 - pit.starter)

		# Fielding: remove a park effect estimated from visiting fielders only, then re-centre.
		fld["home"] = fld.gid.str[:3]
		vis = fld[fld.team != fld.home]
		pk = vis.groupby(["season", "home", "pos"]).agg(tz=("tz", "sum"), ch=("chances", "sum")).reset_index()
		frames = []
		for d in (-1, 0, 1):
			x = pk.copy(); x["season"] = x.season - d; frames.append(x)
		pk3 = pd.concat(frames).groupby(["season", "home", "pos"]).sum()
		park_rate = (pk3.tz / (pk3.ch + 300.0)).rename("park_rate")
		fld["park_rate"] = pd.MultiIndex.from_arrays([fld.season, fld.home, fld.pos]).map(park_rate).to_numpy()
		fld["tz_adj"] = fld.tz - fld.chances * fld.park_rate.fillna(0.0)
		m = fld.groupby(["season", "pos"]).tz_adj.sum() / fld.groupby(["season", "pos"]).chances.sum()
		fld["tz_adj"] -= fld.chances * pd.MultiIndex.from_arrays([fld.season, fld.pos]).map(m).to_numpy()
		c = fld[fld.pos == 2]
		m = c.groupby("season").cat_np.sum() / c.groupby("season").pa_on.sum()
		fld["cat_raa"] = np.where(fld.pos == 2, fld.cat_np - fld.pa_on * fld.season.map(m), 0.0)
		fld["pos_adj"] = fld.outs * fld.pos.map(POS_ADJ).fillna(0.0) / OUTS_PER_SEASON
		fld["bip_on_range"] = np.where(fld.pos >= 3, fld.bip_on, 0.0)


def build(b: Baselines, gids: set[str] | None = None, phi: float | None = None, by: list[str] | None = None, kappa: float | None = None) -> pd.DataFrame:
	"""Player-season-team WAR table from the games in `gids` (all games when None)."""
	phi = load_phi() if phi is None else phi
	kappa = load_kappa() if kappa is None else kappa
	by = by or ["season", "team", "player"]
	sel = (lambda t: t[t.gid.isin(gids)]) if gids is not None else (lambda t: t)
	bat = sel(b.bat).groupby(by)[["pa", "pa_np", "pa_dh", "bat_ctx_raa", "bat_lw_raa", "dp_raa", "br_raa", "re_bat_raa", "re_run_raa", "clutch_bat", "wpa_bat", "li_bat", "c_lw_k", "c_lw_bb", "c_lw_hr", "c_lw_roe", "c_lw_bipx", "c_br_err", "n_roe", "n_gb", "n_gb_nohit"]].sum()
	pit = sel(b.pit).groupby(by)[["bf", "bf_vp", "outs", "sp_outs", "rp_outs", "bip", "ctx_base_raa", "pot_raa", "lw_def_raa", "bipres_lw_raa", "c_pk_def", "c_pbb_def", "c_phr_def", "fip_def_raa", "re_def_raa", "type_def_raa", "clutch_raw_raa", "rp_g", "rp_li", "wpa_def", "runs"]].sum()
	fld = sel(b.fld).groupby(by)[["outs", "tz_adj", "cat_raa", "pos_adj", "bip_on_range"]].sum().rename(columns={"outs": "fld_outs"})
	# main position by outs (for reporting)
	team_key = [k for k in by if k != "player"]
	tp = pit.groupby(team_key)[["pot_raa", "bip", "bipres_lw_raa"]].sum().rename(columns={"pot_raa": "t_pot", "bip": "t_bip", "bipres_lw_raa": "t_res"})
	tf = fld.groupby(team_key)[["tz_adj", "bip_on_range"]].sum().rename(columns={"tz_adj": "t_tz", "bip_on_range": "t_bipon"})
	df = bat.join(pit, how="outer").join(fld, how="outer").fillna(0.0)
	df = df.join(tp, on=team_key).join(tf, on=team_key)
	season = df.index.get_level_values("season")
	rpw = pd.Series(season.map(b.rpw).to_numpy(), index=df.index)

	# --- fielding
	slack = (df.t_pot - df.t_tz) * df.bip_on_range / df.t_bipon.replace(0, np.nan)
	df["fld_ctx"] = phi * (df.tz_adj + slack.fillna(0.0)) + df.cat_raa
	df["fld_full"] = df.tz_adj + df.cat_raa
	# --- pitching (runs above average)
	team_rate = (df.t_pot / df.t_bip.replace(0, np.nan)).fillna(0.0)
	df["pit_ctx"] = df.ctx_base_raa + df.pot_raa - phi * df.bip * team_rate
	df["pit_ra"] = df.ctx_base_raa + df.pot_raa - df.bip * (df.t_tz / df.t_bip.replace(0, np.nan)).fillna(0.0)
	df["pit_fip"] = df.fip_def_raa
	df["pit_re"] = df.ctx_base_raa + df.pot_raa  # no defence removed at all (FanGraphs' RA9-WAR idea, RE24 flavour)
	# --- position players (runs above average)
	df["posadj"] = df.pos_adj + df.pa_dh * DH_ADJ / DH_PA_PER_SEASON
	# League adjustment: positional adjustments do not sum to zero where a DH exists, so the
	# average position player would come out below average. Give the shortfall back per PA,
	# within each league-season (what FanGraphs calls the league adjustment).
	lgkey = [df.index.get_level_values("season"), league(pd.Series(df.index.get_level_values("team")), pd.Series(season)).tolist()]
	lgadj = -df.posadj.groupby(lgkey).transform("sum") * df.pa_np / df.pa_np.groupby(lgkey).transform("sum")
	df["posadj"] = df.posadj + lgadj
	df["off_ctx"] = df.bat_ctx_raa + df.br_raa
	df["off_lw"] = df.bat_lw_raa + df.dp_raa + df.br_raa
	# --- replacement level, calibrated per season to the 1,000-WAR convention
	gshare = pd.Series(season.map(b.ngames).to_numpy() / 2430.0, index=df.index)
	if gids is not None:
		gshare = gshare * (len(gids) / len(b.g))  # only used for split halves, where every season is halved
	pa_tot = df.groupby("season").pa_np.transform("sum")
	df["rep_pos"] = 1000 * REP_SHARE_POS * gshare * df.pa_np / pa_tot  # wins
	raw_p = (SP_REP * df.sp_outs + RP_REP * df.rp_outs) / 27.0
	df["rep_pit"] = 1000 * (1 - REP_SHARE_POS) * gshare * raw_p / raw_p.groupby("season").transform("sum")
	gmli = (df.rp_li / df.rp_g.replace(0, np.nan)).fillna(1.0)
	rp_share = (df.rp_outs / df.outs.replace(0, np.nan)).fillna(0.0)
	df["gmli"] = gmli
	lev = 1 + rp_share * ((1 + gmli) / 2 - 1)

	wpr = pd.Series(season.map(b.wpr).to_numpy(), index=df.index)
	df["clutch_pit"] = df.clutch_raw_raa
	df["clutch"] = df.clutch_bat + df.clutch_pit
	df["raa_pos_ctx"] = df.off_ctx + df.fld_ctx + df.posadj
	df["waa_pos_ctx"] = kappa * df.raa_pos_ctx / rpw
	df["waa_pit_ctx"] = kappa * df.pit_ctx / rpw
	df["war_pos_ctx"] = df.waa_pos_ctx + df.rep_pos
	df["war_pit_ctx"] = df.waa_pit_ctx + df.rep_pit
	df["war_pos_lw"] = (df.off_lw + df.fld_full + df.posadj) / rpw + df.rep_pos
	df["war_pit_lev"] = df.war_pit_ctx * lev
	# leverage must not mint wins: take the league's net excess back from relief innings pro rata
	excess = (df.war_pit_lev - df.war_pit_ctx).groupby("season").transform("sum")
	df["war_pit_lev"] -= excess * df.rp_outs / df.rp_outs.groupby("season").transform("sum")
	df["war_pit_ra"] = df.pit_ra / rpw + df.rep_pit
	df["war_pit_fip"] = df.pit_fip / rpw + df.rep_pit
	df["war_pit_re"] = kappa * df.pit_re / rpw + df.rep_pit
	df["war_ctx"] = df.war_pos_ctx + df.war_pit_ctx
	# attribution alternatives (see attribution.py)
	df["war_pos_ball"] = kappa * (df.re_bat_raa + df.re_run_raa + df.fld_ctx + df.posadj) / rpw + df.rep_pos  # batter gets the whole play
	df["war_lev"] = df.war_pos_ctx + df.war_pit_lev
	df["war_ra"] = df.war_pos_lw + df.war_pit_ra
	df["war_fip"] = df.war_pos_lw + df.war_pit_fip
	# Sequencing-neutral design: linear weights on both sides of the ball. Balls in play count
	# (unlike FIP) but the order events came in does not (unlike RE24). Same PHI split and
	# team constraint as the context design, applied to the neutral ball-in-play residual.
	res_rate = (df.t_res / df.t_bip.replace(0, np.nan)).fillna(0.0)
	df["pit_seq"] = df.lw_def_raa - phi * df.bip * res_rate
	slack_seq = (df.t_res - df.t_tz) * df.bip_on_range / df.t_bipon.replace(0, np.nan)
	df["fld_seq"] = phi * (df.tz_adj + slack_seq.fillna(0.0)) + df.cat_raa
	df["raa_pos_seq"] = df.off_lw + df.fld_seq + df.posadj
	df["war_pos_seq"] = kappa * df.raa_pos_seq / rpw + df.rep_pos
	df["war_pit_seq"] = kappa * df.pit_seq / rpw + df.rep_pit
	df["war_seq"] = df.war_pos_seq + df.war_pit_seq
	df["war_pos_seq_nobr"] = kappa * (df.off_lw - df.br_raa + df.fld_seq + df.posadj) / rpw + df.rep_pos  # nobody gets baserunning
	df["war_pos_seq_nofld"] = kappa * (df.off_lw + df.cat_raa + df.posadj) / rpw + df.rep_pos  # fielders get nothing for balls in play
	df["war_pos_seq_fullfld"] = kappa * (df.off_lw + df.fld_full + df.posadj) / rpw + df.rep_pos  # fielders get their full plays-made rating
	df["war_pit_seq_nodef"] = kappa * df.lw_def_raa / rpw + df.rep_pit  # pitcher keeps every ball in play, sequencing-neutral
	# the neutral design on the proposal's own runs-to-wins scale, for the team ledger
	df["war_neutral"] = kappa * (df.off_lw + df.fld_full + df.posadj + df.pit_fip) / rpw + df.rep_pos + df.rep_pit
	# Timing blends. At lam = 1 a run is converted at the win model's own average rate (wpr)
	# and the whole timing term is added, which makes a team's total equal its summed WPA.
	for lam in LAMBDAS:
		conv = (1 - lam) * kappa / rpw + lam * wpr
		tag = f"t{int(lam * 100)}"
		df[f"war_pos_{tag}"] = df.raa_pos_ctx * conv + df.rep_pos + lam * df.clutch_bat
		df[f"war_pit_{tag}"] = df.pit_ctx * conv + df.rep_pit + lam * df.clutch_pit
		df[f"war_{tag}"] = df[f"war_pos_{tag}"] + df[f"war_pit_{tag}"]
	return df.reset_index()


def team_table(b: Baselines) -> pd.DataFrame:
	"""Actual team results per season: games, wins, runs for and against."""
	g = b.g
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "w": (g.hruns > g.vruns).astype(int), "l": (g.hruns < g.vruns).astype(int), "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "w": (g.vruns > g.hruns).astype(int), "l": (g.vruns < g.hruns).astype(int), "rs": g.vruns, "ra": g.hruns})
	t = pd.concat([h, v]).groupby(["season", "team"]).sum().reset_index()
	t["g"] = t.w + t.l
	return t


def fit_kappa(b: Baselines) -> float:
	"""Scale between summed runs above average (at PythagenPat runs per win) and team wins
	above .500, fitted through the origin on training seasons. It is below 1 mainly because
	good teams bat in fewer half innings (no bottom of the ninth when ahead at home), so
	per-plate-appearance baselines stretch the gap between good and bad teams."""
	ps = build(b, kappa=1.0)
	t = team_table(b).merge(ps.groupby(["season", "team"])[["waa_pos_ctx", "waa_pit_ctx"]].sum().sum(axis=1).rename("waa").reset_index(), on=["season", "team"])
	t = t[t.season <= TRAIN_END]
	y = t.w - t.g / 2
	return float((t.waa * y).sum() / (t.waa ** 2).sum())


if __name__ == "__main__":
	base = Baselines()
	kappa = fit_kappa(base)
	(RES / "kappa.json").write_text(json.dumps({"kappa": round(kappa, 4), "train_seasons": [1998, TRAIN_END]}, indent="\t") + "\n")
	print("kappa", round(kappa, 4), "phi", load_phi())
	ps = build(base)
	ps.to_parquet(DATA / "player_season.parquet", index=False)
	team_table(base).to_parquet(DATA / "team_season.parquet", index=False)
	print(ps.groupby("season")[["war_ctx", "war_lev", "war_ra", "war_fip", "war_t50", "war_t100", "war_pos_ctx", "war_pit_ctx", "clutch"]].sum().round(1).tail(4))
	top = ps[ps.season == 2019].sort_values("war_t50", ascending=False).head(12)
	print(top[["player", "team", "pa", "outs", "off_ctx", "fld_ctx", "posadj", "pit_ctx", "war_ctx", "war_t50", "war_t100", "war_ra", "war_fip", "clutch"]].round(1).to_string())
