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
  war_ctx   THE PROPOSAL without the timing term: base-out-aware batting and pitching,
            pot split PHI fielders / 1-PHI pitchers at the team rate, team-constrained fielding
  war_lev   war_ctx with reliever leverage (1+gmLI)/2
  clutch    timing wins: WPA minus RE24/runs-per-win (add lambda*clutch for the blends)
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


def league(team: pd.Series, season: pd.Series) -> np.ndarray:
	al = team.isin(AL) | ((team == "HOU") & (season >= 2013)) | ((team == "MIL") & (season < 1998))
	return np.where(al, "AL", "NL")


def load_phi() -> float:
	p = RES / "phi.json"
	return json.loads(p.read_text())["phi"] if p.exists() else DEFAULT_PHI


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
		key = [bat.season, bat.lg, bat.isp]
		for col in ("bat_exp", "bat_lw", "clutch_raw"):
			m = bat.groupby(["season", "lg", "isp"])[col].sum() / bat.groupby(["season", "lg", "isp"]).pa.sum()
			bat[col + "_raa"] = bat[col] - bat.pa * pd.MultiIndex.from_arrays(key).map(m).to_numpy()
		park = bat.pa * rpa * (bat.pf - 1)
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
		key = pd.MultiIndex.from_arrays([pit.season, pit.lg])
		park = pit.bf * rpa * (pit.pf - 1)
		for col in ("ctx_base", "fip_def", "re_def", "clutch_raw", "type_def"):
			m = pit.groupby(["season", "lg"])[col].sum() / pit.groupby(["season", "lg"]).bf.sum()
			pit[col + "_raa"] = pit[col] - pit.bf * key.map(m).to_numpy()
		m = pit.groupby(["season", "lg"]).pot.sum() / pit.groupby(["season", "lg"]).bip.sum()
		pit["pot_raa"] = pit.pot - pit.bip * key.map(m).to_numpy()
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
		m = c.groupby(["season", "lg"]).cat_np.sum() / c.groupby(["season", "lg"]).pa_on.sum()
		fld["cat_raa"] = np.where(fld.pos == 2, fld.cat_np - fld.pa_on * pd.MultiIndex.from_arrays([fld.season, fld.lg]).map(m).to_numpy(), 0.0)
		fld["pos_adj"] = fld.outs * fld.pos.map(POS_ADJ).fillna(0.0) / OUTS_PER_SEASON
		fld["bip_on_range"] = np.where(fld.pos >= 3, fld.bip_on, 0.0)


def build(b: Baselines, gids: set[str] | None = None, phi: float | None = None, by: list[str] | None = None) -> pd.DataFrame:
	"""Player-season-team WAR table from the games in `gids` (all games when None)."""
	phi = load_phi() if phi is None else phi
	by = by or ["season", "team", "player"]
	sel = (lambda t: t[t.gid.isin(gids)]) if gids is not None else (lambda t: t)
	bat = sel(b.bat).groupby(by)[["pa", "pa_np", "pa_dh", "bat_ctx_raa", "bat_lw_raa", "dp_raa", "br_raa", "clutch_bat", "wpa_bat", "li_bat"]].sum()
	pit = sel(b.pit).groupby(by)[["bf", "outs", "sp_outs", "rp_outs", "bip", "ctx_base_raa", "pot_raa", "fip_def_raa", "re_def_raa", "type_def_raa", "clutch_raw_raa", "rp_g", "rp_li", "wpa_def", "runs"]].sum()
	fld = sel(b.fld).groupby(by)[["outs", "tz_adj", "cat_raa", "pos_adj", "bip_on_range"]].sum().rename(columns={"outs": "fld_outs"})
	# main position by outs (for reporting)
	team_key = [k for k in by if k != "player"]
	tp = pit.groupby(team_key)[["pot_raa", "bip"]].sum().rename(columns={"pot_raa": "t_pot", "bip": "t_bip"})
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

	df["clutch"] = df.clutch_bat + df.clutch_raw_raa
	df["war_pos_ctx"] = (df.off_ctx + df.fld_ctx + df.posadj) / rpw + df.rep_pos
	df["war_pos_lw"] = (df.off_lw + df.fld_full + df.posadj) / rpw + df.rep_pos
	df["war_pit_ctx"] = df.pit_ctx / rpw + df.rep_pit
	df["war_pit_lev"] = (df.pit_ctx / rpw + df.rep_pit) * lev
	# leverage must not mint wins: take the league's net excess back from relief innings pro rata
	excess = (df.war_pit_lev - df.war_pit_ctx).groupby("season").transform("sum")
	df["war_pit_lev"] -= excess * df.rp_outs / df.rp_outs.groupby("season").transform("sum")
	df["war_pit_ra"] = df.pit_ra / rpw + df.rep_pit
	df["war_pit_fip"] = df.pit_fip / rpw + df.rep_pit
	df["war_pit_re"] = df.pit_re / rpw + df.rep_pit
	df["war_ctx"] = df.war_pos_ctx + df.war_pit_ctx
	df["war_lev"] = df.war_pos_ctx + df.war_pit_lev
	df["war_ra"] = df.war_pos_lw + df.war_pit_ra
	df["war_fip"] = df.war_pos_lw + df.war_pit_fip
	return df.reset_index()


def team_table(b: Baselines) -> pd.DataFrame:
	"""Actual team results per season: games, wins, runs for and against."""
	g = b.g
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "w": (g.hruns > g.vruns).astype(int), "l": (g.hruns < g.vruns).astype(int), "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "w": (g.vruns > g.hruns).astype(int), "l": (g.vruns < g.hruns).astype(int), "rs": g.vruns, "ra": g.hruns})
	t = pd.concat([h, v]).groupby(["season", "team"]).sum().reset_index()
	t["g"] = t.w + t.l
	return t


if __name__ == "__main__":
	base = Baselines()
	ps = build(base)
	ps.to_parquet(DATA / "player_season.parquet", index=False)
	team_table(base).to_parquet(DATA / "team_season.parquet", index=False)
	print(ps.groupby("season")[["war_ctx", "war_lev", "war_ra", "war_fip", "war_pos_ctx", "war_pit_ctx", "clutch"]].sum().round(1).tail(8))
	top = ps[ps.season == 2019].sort_values("war_ctx", ascending=False).head(15)
	print(top[["player", "team", "pa", "outs", "off_ctx", "fld_ctx", "posadj", "pit_ctx", "war_ctx", "war_ra", "war_fip", "clutch"]].round(1).to_string())
