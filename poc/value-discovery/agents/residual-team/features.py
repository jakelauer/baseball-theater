"""residual-team step 2: candidate explanatory features per team-season.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/features.py
Reads scratch/tg.parquet (step 1), war-v2's rows, the prior study's events (read-only), Retrosheet
gameinfo (read-only), game-ledger's bullpen alignment table. Writes scratch/feat.parquet.

Every feature is a description of the SAME games the residual is built from (reflective), per team-season.
Park coordinates, roofs and altitude are typed from memory [memory]; they are only used for the
travel / roof / altitude candidates.
"""
from __future__ import annotations

import io
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(AG / "war-v2"))
import v2  # noqa: E402

KEY = ["season", "team"]
# [memory] approximate home-park latitude, longitude, hours from UTC (standard time)
PARK = {
	"ANA": (33.80, -117.88, -8), "ARI": (33.45, -112.07, -7), "ATH": (38.58, -121.51, -8), "ATL": (33.80, -84.40, -5), "BAL": (39.28, -76.62, -5),
	"BOS": (42.35, -71.10, -5), "CHA": (41.83, -87.63, -6), "CHN": (41.95, -87.66, -6), "CIN": (39.10, -84.51, -5), "CLE": (41.50, -81.69, -5),
	"COL": (39.76, -104.99, -7), "DET": (42.34, -83.05, -5), "FLO": (25.96, -80.24, -5), "HOU": (29.76, -95.36, -6), "KCA": (39.05, -94.48, -6),
	"LAN": (34.07, -118.24, -8), "MIA": (25.78, -80.22, -5), "MIL": (43.03, -87.97, -6), "MIN": (44.98, -93.28, -6), "MON": (45.56, -73.55, -5),
	"NYA": (40.83, -73.93, -5), "NYN": (40.76, -73.85, -5), "OAK": (37.75, -122.20, -8), "PHI": (39.91, -75.17, -5), "PIT": (40.45, -80.01, -5),
	"SDN": (32.71, -117.16, -8), "SEA": (47.59, -122.33, -8), "SFN": (37.78, -122.39, -8), "SLN": (38.62, -90.19, -6), "TBA": (27.77, -82.65, -5),
	"TEX": (32.75, -97.08, -6), "TOR": (43.64, -79.39, -5), "WAS": (38.87, -77.01, -5),
}


def roofed(team: str, season: int) -> int:
	"""[memory] home park has a fixed or retractable roof."""
	if team in ("ARI", "TOR", "TBA", "MON", "SEA", "MIA"):
		return int(not (team == "SEA" and season < 1999))
	if team == "HOU":
		return 1
	if team == "MIL":
		return int(season >= 2001)
	if team == "MIN":
		return int(season <= 2009)
	if team == "TEX":
		return int(season >= 2020)
	return 0


def miles(a: np.ndarray, b: np.ndarray) -> np.ndarray:
	la1, lo1, la2, lo2 = np.radians(a[:, 0]), np.radians(a[:, 1]), np.radians(b[:, 0]), np.radians(b[:, 1])
	h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
	return 3959 * 2 * np.arcsin(np.sqrt(h))


def from_games(tg: pd.DataFrame) -> pd.DataFrame:
	tg = tg.sort_values(["season", "team", "date", "number"]).reset_index(drop=True)
	tg["margin"] = tg.rs - tg.ra
	tg["one"] = (tg.margin.abs() == 1).astype(float)
	tg["xinn"] = ((tg.outs_bat > 27) | (tg.outs_pit > 27)).astype(float)
	tg["blow"] = (tg.margin.abs() >= 5).astype(float)
	tg["dh"] = (tg.number > 0).astype(float)
	site = np.where(tg.home == 1, tg.team, tg.opp)
	xy = np.array([PARK[s] for s in site])
	d = pd.to_datetime(tg.date.astype(str), format="%Y%m%d")
	same = (tg.team == tg.team.shift()) & (tg.season == tg.season.shift())
	gap = (d - d.shift()).dt.days.where(same)
	prev = np.vstack([xy[:1], xy[:-1]])
	tg["miles"] = np.where(same, miles(prev[:, :2], xy[:, :2]), 0.0)
	tg["tzshift"] = np.where(same, np.abs(prev[:, 2] - xy[:, 2]), 0.0)
	tg["offday"] = (gap >= 2).astype(float)
	tg["norest_travel"] = ((gap <= 1) & (tg.miles > 500)).astype(float)
	tg["roof_home"] = [roofed(t, s) for t, s in zip(tg.team, tg.season)]
	g = tg.groupby(KEY)
	n = g.size()
	f = pd.DataFrame(index=n.index)
	f["one_run_share"] = g.one.mean()
	f["one_run_excess"] = (tg.one * (tg.win - 0.5)).groupby([tg.season, tg.team]).sum() / n * 162
	f["xinn_share"] = g.xinn.mean()
	f["xinn_excess"] = (tg.xinn * (tg.win - 0.5)).groupby([tg.season, tg.team]).sum() / n * 162
	f["blowout_share"] = g.blow.mean()
	f["blowout_excess"] = (tg.blow * (tg.win - 0.5)).groupby([tg.season, tg.team]).sum() / n * 162
	f["rs_disp"] = g.rs.var() / g.rs.mean()
	f["ra_disp"] = g.ra.var() / g.ra.mean()
	f["rs_ra_corr"] = g[["rs", "ra"]].corr().unstack().iloc[:, 1]
	f["dh_share"] = g.dh.mean()
	f["miles_pg"] = g.miles.mean()
	f["tzshift_pg"] = g.tzshift.mean()
	f["offday_share"] = g.offday.mean()
	f["norest_travel_share"] = g.norest_travel.mean()
	f["roof"] = g.roof_home.mean()
	f["altitude"] = (f.index.get_level_values("team") == "COL").astype(float)
	f["home_road_gap"] = (tg[tg.home == 1].groupby(KEY).win.mean() - tg[tg.home == 0].groupby(KEY).win.mean()) * 81
	f["d_hi_pg"] = g.d_hi.mean()
	f["sp_outs_pg"] = g.sp_outs.mean()
	f["rp_share"] = g.rp_outs.sum() / (g.rp_outs.sum() + g.sp_outs.sum())
	for c in ("off", "pit", "fld", "o_runv", "posadj"):
		f["v_" + c] = g[c].sum() / n * 162
	f["k_bat"] = g.k.sum() / g.pa.sum()
	f["k_pit"] = g.a_k.sum() / g.a_pa.sum()
	f["bb_bat"] = g.walk.sum() / g.pa.sum()
	f["bb_pit"] = g.a_walk.sum() / g.a_pa.sum()
	f["hr_bat"] = g.hr.sum() / g.pa.sum()
	f["hr_pit"] = g.a_hr.sum() / g.a_pa.sum()
	f["sb_att"] = (g.sb.sum() + g.cs.sum()) / g.pa.sum()
	f["sb_att_against"] = (g.a_sb.sum() + g.a_cs.sum()) / g.a_pa.sum()
	f["gdp_bat"] = g.gdp.sum() / g.pa.sum()
	f["gdp_pit"] = g.a_gdp.sum() / g.a_pa.sum()
	f["roe_bat"] = g.roe.sum() / g.pa.sum()
	f["roe_pit"] = g.a_roe.sum() / g.a_pa.sum()
	f["wp_pit"] = g.a_wpx.sum() / g.a_pa.sum()
	f["air_bat"] = g.air.sum() / g.bip_n.sum()
	f["air_pit"] = g.a_air.sum() / g.a_bip_n.sum()
	return f


def from_gameinfo(tg: pd.DataFrame) -> pd.DataFrame:
	with zipfile.ZipFile(WARDATA / "retrosheet" / "gameinfo.zip") as z:
		gi = pd.read_csv(io.BytesIO(z.read("gameinfo.csv")), usecols=["gid", "daynight", "temp", "windspeed", "season", "gametype"], low_memory=False)
	gi = gi[(gi.season >= 1998) & (gi.gametype == "regular")]
	t = tg[["gid", "season", "team", "home"]].merge(gi[["gid", "daynight", "temp", "windspeed"]], on="gid", how="left")
	t["day"] = (t.daynight == "day").astype(float)
	t["temp"] = pd.to_numeric(t.temp, errors="coerce")
	t["temp"] = t.temp.where(t.temp > 0)
	t["wind"] = pd.to_numeric(t.windspeed, errors="coerce")
	t["wind"] = t.wind.where(t.wind >= 0)
	g = t.groupby(KEY)
	f = pd.DataFrame({"day_share": g.day.mean(), "temp_all": g.temp.mean(), "wind_all": g.wind.mean()})
	f["temp_home"] = t[t.home == 1].groupby(KEY).temp.mean()
	return f


def from_rows() -> pd.DataFrame:
	R = v2.Rows()
	tab = v2.build(R, v2.v2cfg())  # per (season, team, player) stint lines
	games = pd.read_parquet(SCR / "tg.parquet", columns=["season", "team", "gid", "date"])
	ng = games.groupby(KEY).size()
	g = tab.groupby(KEY)
	f = pd.DataFrame(index=ng.index)
	pos = tab.war.clip(lower=0)
	sh = pos / pos.groupby([tab.season, tab.team]).transform("sum")
	f["war_hhi"] = (sh ** 2).groupby([tab.season, tab.team]).sum()
	f["war_top3_share"] = sh.groupby([tab.season, tab.team]).apply(lambda x: x.nlargest(3).sum())
	f["neg_war"] = tab.war.clip(upper=0).groupby([tab.season, tab.team]).sum() / ng * 162
	f["n_players"] = g.size()
	f["n_batters"] = (tab.pa > 0).groupby([tab.season, tab.team]).sum()
	f["n_pitchers"] = (tab.bf > 0).groupby([tab.season, tab.team]).sum()
	f["bench_pa_share"] = 1 - tab.groupby(KEY).pa.apply(lambda x: x.nlargest(9).sum()) / g.pa.sum()
	pit = R.pit[["season", "team", "gid", "player", "starter", "outs", "bf"]].merge(games[["gid", "team", "date"]], on=["gid", "team"], how="left")
	st = pit[pit.starter == 1]
	f["n_starters"] = st.groupby(KEY).player.nunique()
	f["top5_start_share"] = st.groupby(KEY).player.apply(lambda x: x.value_counts().nlargest(5).sum() / len(x))
	rl = pit[pit.starter == 0].sort_values(["season", "team", "player", "date"])
	f["n_relievers"] = rl.groupby(KEY).player.nunique()
	f["relievers_pg"] = rl.groupby(KEY).size() / ng
	d = pd.to_datetime(rl.date.astype(str), format="%Y%m%d")
	same = (rl.player == rl.player.shift()) & (rl.team == rl.team.shift()) & (rl.season == rl.season.shift())
	rl["b2b"] = (same & ((d - d.shift()).dt.days <= 1)).astype(float)
	f["b2b_share"] = rl.groupby(KEY).b2b.mean()
	# roster continuity into this season: share of this season's PA + BF by players on the team the season before
	tab["vol"] = tab.pa.fillna(0) + tab.bf.fillna(0)
	prev = tab[["season", "team", "player"]].assign(season=lambda x: x.season + 1, was=1.0)
	m = tab.merge(prev, on=["season", "team", "player"], how="left")
	f["continuity"] = (m.vol * m.was.fillna(0)).groupby([m.season, m.team]).sum() / m.groupby(KEY).vol.sum()
	f.loc[f.index.get_level_values("season") == 1998, "continuity"] = np.nan
	return f


def from_events() -> pd.DataFrame:
	cols = ["season", "gid", "inning", "batteam", "pitteam", "batter", "lp", "bat_f", "bathand", "pithand", "pa", "bip", "bbt", "runs", "hr", "iw", "single", "double", "triple", "walk", "hbp", "k",
		"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "li", "dre", "br1_pre", "br2_pre", "br3_pre"]
	out = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=cols)
		p = e[e.pa == 1].copy()
		p["plat"] = (p.bathand != p.pithand).astype(float)
		p["ph"] = (p.bat_f == 11).astype(float)
		p["ob"] = p.single + p.double + p.triple + p.hr + p.walk + p.hbp
		p["risp"] = (p.br2_pre.notna() & (p.br2_pre != "")) | (p.br3_pre.notna() & (p.br3_pre != ""))
		p["on"] = p.risp | (p.br1_pre.notna() & (p.br1_pre != ""))
		gb = p.groupby("batteam")
		f = pd.DataFrame({"platoon_share": gb.plat.mean(), "ph_share": gb.ph.mean()})
		f["hr_on_share"] = p[p.hr == 1].groupby("batteam").on.mean()
		f["hr_on_share_pit"] = p[p.hr == 1].groupby("pitteam").on.mean()
		f["k_risp_minus"] = p[p.risp].groupby("batteam").k.mean() - gb.k.mean()
		f["k_risp_minus_pit"] = p[p.risp].groupby("pitteam").k.mean() - p.groupby("pitteam").k.mean()
		f["platoon_share_pit"] = 1 - p.groupby("pitteam").plat.mean()
		f["iw_given"] = p.groupby("pitteam").iw.mean()
		bp = p[p.bip == 1]
		f["gb_bat"] = (bp.bbt == "G").groupby(bp.batteam).mean()
		f["gb_pit"] = (bp.bbt == "G").groupby(bp.pitteam).mean()
		f["errors_pg"] = e[["e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9"]].sum(axis=1).groupby(e.pitteam).sum() / e.groupby("pitteam").gid.nunique()
		f["hr_run_share"] = e[e.hr == 1].groupby("batteam").runs.sum() / e.groupby("batteam").runs.sum()
		f["hr_run_share_pit"] = e[e.hr == 1].groupby("pitteam").runs.sum() / e.groupby("pitteam").runs.sum()
		# lineup order: on-base rate of slots 1-2 minus the team's; slugging-ish of slots 3-5 not needed
		slot = p.groupby(["batteam", "lp"]).agg(ob=("ob", "sum"), pa=("pa", "sum"))
		team_obp = slot.groupby(level=0).ob.sum() / slot.groupby(level=0).pa.sum()
		top = slot[slot.index.get_level_values("lp").isin([1, 2])]
		f["top2_obp_gap"] = top.groupby(level=0).ob.sum() / top.groupby(level=0).pa.sum() - team_obp
		idx = slot.reset_index()
		idx["obp"] = idx.ob / idx.pa
		f["order_slope"] = idx.groupby("batteam").apply(lambda d: np.polyfit(d.lp, d.obp, 1)[0])
		# lineup stability: mean over slots of the share of games started there by the slot's most common starter
		first = p.sort_values(["gid", "inning"]).drop_duplicates(["gid", "batteam", "lp"])
		f["lineup_conc"] = first.groupby(["batteam", "lp"]).batter.apply(lambda x: x.value_counts().iloc[0] / len(x)).groupby(level=0).mean()
		# relievers' leverage: not built here (game-ledger's alignment table is used)
		f.index.name = "team"
		f["season"] = y
		out.append(f.reset_index())
		del e, p
	return pd.concat(out, ignore_index=True).set_index(KEY)


def main() -> None:
	tg = pd.read_parquet(SCR / "tg.parquet")
	f = from_games(tg).join(from_gameinfo(tg)).join(from_rows()).join(from_events())
	bp = pd.read_csv(AG / "game-ledger" / "scratch" / "bullpen_team_seasons.csv").set_index(KEY)
	f["pen_align_wins"] = bp.net_wins
	f["pen_align_pct"] = bp.pct
	lg = pd.read_parquet(AG / "war-v2" / "scratch" / "rows_bat.parquet", columns=["season", "team", "lg"]).drop_duplicates(KEY).set_index(KEY).lg
	f["al"] = (lg.reindex(f.index) == "AL").astype(float)
	opp_lg = tg[["season", "team", "opp"]].join(lg.rename("olg"), on=["season", "opp"]).join(lg.rename("tlg"), on=["season", "team"])
	f["interleague_share"] = (opp_lg.olg != opp_lg.tlg).groupby([opp_lg.season, opp_lg.team]).mean()
	f.reset_index().to_parquet(SCR / "feat.parquet")
	print(f.shape)
	print(f.describe().T[["count", "mean", "std", "min", "max"]].round(4).to_string())


if __name__ == "__main__":
	main()
