"""Outliers step 2: candidate traits for every team-season (840, 1998-2025), so each trait seen
in the outlier cases can be tested on the whole population.

Sources: the prior study's events (play-by-play with run and win expectancy), target-principles'
team-game table, war-v2's player-game rows (via step 1's stints). Nothing here is fitted to wins.

Traits (o_ = offence side, d_ = run-prevention side; "rel" = minus the league-season mean per play):
  game records   one-run W/L, extra-inning W/L, blowout (5+) W/L
  timing         wpr = season slope of win-probability change on (leverage x run-expectancy change).
                 clutch = WPA - wpr * sum(leverage x run change): wins from WHEN things happened beyond
                 what their run value at their leverage gives. Split offence / starters / bullpen.
  bullpen        pen_wpa; pen_runs (run expectancy saved vs league per PA); pen_align = wpr x sum over
                 relievers of BF x (his mean leverage - pen mean leverage) x (his run value per BF - pen
                 mean): the "best relievers got the big moments" part; pen_bf_share; closer quality.
  platoon        share of PA with the platoon advantage (switch hitters always have it); both sides
  bench          share of PA by players not in that game's starting lineup slot; their run value
  lineup         distinct batting orders per game; PA-weighted corr of slot with on-base rate
  sequencing     wOBA-lite with runners in scoring position minus overall, both sides; runs per baserunner
  roster         players used, arrivals mid-season (players with another team that season) and their WAR
                 share, top-5 regulars' share of team games played, catchers used, continuity from last season
  fielding       BABIP allowed vs league, credited fielding runs (v2)
  schedule       home/road switches (trips), doubleheaders
  gapE pieces    gapE = runs part (neutral BaseRuns+ run differential - credited runs above average, in wins
                 at v2's conversion) + conversion part (PythagenPat's curve vs v2's straight line)

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s2_traits.py
Writes scratch/traits.parquet; with argument odd|even, the play-level traits on odd / even calendar days only
(scratch/traits_odd.parquet, traits_even.parquet) for the reliability check
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402

SCR = HERE / "scratch"
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
V2S = AG / "war-v2" / "scratch"
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bathand", "pithand", "pa", "ev", "dre", "dwe", "li",
	"br1_pre", "br2_pre", "br3_pre", "single", "double", "triple", "hr", "walk", "hbp", "iw"]
KEY = ["season", "team"]


def wlite(d: pd.DataFrame) -> pd.Series:
	"""A fixed-weight on-base value per PA (walks .7, singles .9, doubles 1.25, triples 1.6, HR 2.0), intentional walks out."""
	return 0.7 * ((d.walk & ~d.iw) | d.hbp) + 0.9 * d.single + 1.25 * d.double + 1.6 * d.triple + 2.0 * d.hr


def day_parity(gid: pd.Series) -> pd.Series:
	"""1 on odd calendar days, 0 on even (both teams of a game share it): the pre-declared reliability split."""
	return gid.str[9:11].astype(int) % 2


def season_traits(y: int, half: int | None = None) -> pd.DataFrame:
	e = pd.read_parquet(EV / f"{y}.parquet", columns=COLS)
	if half is not None:
		e = e[day_parity(e.gid) == half].reset_index(drop=True)
	for c in ("single", "double", "triple", "hr", "walk", "hbp", "iw"):
		e[c] = e[c].astype(bool)
	e["seq"] = np.arange(len(e))
	# starters: first pitcher for each side in each game; starting lineup: first batter in each slot
	first_p = e.groupby(["gid", "pitteam"]).pitcher.transform("first")
	e["rel"] = e.pitcher != first_p
	first_b = e.groupby(["gid", "batteam", "lp"]).batter.transform("first")
	e["sub"] = e.batter != first_b
	e["dre_rel"] = e.dre - e.dre.mean()
	e["lre"] = e.li * e.dre
	wpr = float((e.dwe * e.lre).sum() / (e.lre ** 2).sum())
	e["lre_rel"] = e.li * e.dre_rel
	P = e[e.pa == 1].copy()
	P["adv"] = (P.bathand == "B") | (P.bathand != P.pithand)
	P["w"] = wlite(P)
	P["risp"] = P.br2_pre.notna() & (P.br2_pre != "") | P.br3_pre.notna() & (P.br3_pre != "")
	lg_w = P.w.mean()
	out = {}
	# offence
	o = e.groupby("batteam")
	op = P.groupby("batteam")
	out["o_wpa"] = o.dwe.sum()
	out["o_clutch"] = o.dwe.sum() - wpr * o.lre.sum()
	out["o_lev"] = wpr * (o.lre_rel.sum() - o.dre_rel.sum())  # wins from the leverage at which its run value came
	out["o_adv"] = op.adv.mean()
	out["o_sub_share"] = op["sub"].mean()
	out["o_sub_runs"] = P[P["sub"]].groupby("batteam").dre_rel.sum()
	out["o_risp_diff"] = P[P.risp].groupby("batteam").w.mean() - op.w.mean()
	out["o_w"] = op.w.mean() - lg_w
	# run prevention, starters and bullpen separately (signs: positive = good for the fielding team)
	for tag, m in (("sp", ~e.rel), ("pen", e.rel)):
		d = e[m].groupby("pitteam")
		out[f"{tag}_wpa"] = -d.dwe.sum()
		out[f"{tag}_clutch"] = -(d.dwe.sum() - wpr * d.lre.sum())
		out[f"{tag}_runs"] = -d.dre_rel.sum()
		out[f"{tag}_lev"] = -wpr * (d.lre_rel.sum() - d.dre_rel.sum())
		out[f"{tag}_bf"] = e[m & (e.pa == 1)].groupby("pitteam").size()
	dp = P.groupby("pitteam")
	out["d_adv"] = dp.adv.mean()
	out["d_risp_diff"] = P[P.risp].groupby("pitteam").w.mean() - dp.w.mean()
	out["d_w"] = dp.w.mean() - lg_w
	R = pd.DataFrame(out)
	R["pen_bf_share"] = R.pen_bf / (R.pen_bf + R.sp_bf)
	R["pen_li"] = e[e.rel & (e.pa == 1)].groupby("pitteam").li.mean()
	# reliever alignment: covariance of a reliever's mean leverage with his run value per BF, inside the pen
	rp = e[e.rel & (e.pa == 1)].groupby(["pitteam", "pitcher"]).agg(bf=("li", "size"), li=("li", "mean"), v=("dre_rel", "sum"))
	rp["v"] = -rp.v / rp.bf
	def align(g: pd.DataFrame) -> float:
		w = g.bf
		lm, vm = np.average(g.li, weights=w), np.average(g.v, weights=w)
		return float(wpr * (w * (g.li - lm) * (g.v - vm)).sum())
	R["pen_align"] = rp.groupby(level=0).apply(align)
	R["n_pitchers"] = e.groupby("pitteam").pitcher.nunique()
	# closer: the reliever with the most PAs at leverage >= 1.5 in the 9th inning or later; his runs saved per 100 BF
	hi = e[e.rel & (e.pa == 1) & (e.inning >= 9) & (e.li >= 1.5)]
	cl = hi.groupby(["pitteam", "pitcher"]).size().reset_index(name="n").sort_values("n").groupby("pitteam").tail(1).set_index("pitteam")
	cv = rp.reset_index().set_index(["pitteam", "pitcher"])
	R["closer_v100"] = [100 * cv.v.get((t, p), np.nan) for t, p in zip(cl.index, cl.pitcher)] if len(cl) else np.nan
	R["closer_share_hi"] = cl.n / hi.groupby("pitteam").size()
	# lineup construction: distinct starting orders per game; slot vs on-base rate (starters, PA-weighted)
	st = e[~e["sub"] & (e.pa == 1)]
	obp = P.groupby(["batteam", "batter"]).agg(ob=("w", lambda s: (s > 0).mean()), n=("w", "size"))
	lineups = st.drop_duplicates(["gid", "batteam", "lp"]).sort_values(["gid", "batteam", "lp"]).groupby(["gid", "batteam"]).batter.agg(tuple)
	lu = lineups.reset_index().groupby("batteam")
	R["lineups_per_game"] = lu.batter.nunique() / lu.size()
	sl = st.groupby(["batteam", "batter"]).lp.agg(lambda s: s.mode().iloc[0]).rename("slot").to_frame().join(obp)
	sl = sl[sl.n >= 100]
	R["slot_ob_corr"] = sl.groupby(level=0).apply(lambda g: float(np.corrcoef(g.slot, g.ob)[0, 1]) if len(g) > 3 else np.nan)
	# extra innings and game records
	gi = e.groupby("gid").inning.max()
	R.index.name = "team"
	R = R.reset_index()
	R["season"] = y
	R["wpr"] = wpr
	return R, gi


def main() -> None:
	half = {"odd": 1, "even": 0}.get(sys.argv[1]) if len(sys.argv) > 1 else None
	stints = pd.read_parquet(SCR / "stints.parquet")
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	if half is not None:
		tg = tg[day_parity(tg.gid) == half].reset_index(drop=True)
	parts, gis = [], []
	for y in range(1998, 2026):
		R, gi = season_traits(y, half)
		parts.append(R)
		gis.append(gi)
		print(y, len(R), flush=True)
	T = pd.concat(parts, ignore_index=True).set_index(KEY)
	gi = pd.concat(gis)
	tg["inn"] = tg.gid.map(gi)
	tg["margin"] = tg.rs - tg.ra
	tg["one"] = tg.margin.abs() == 1
	tg["xinn"] = tg.inn > 9
	tg["blow"] = tg.margin.abs() >= 5
	g = tg.groupby(KEY)
	for k in ("one", "xinn", "blow"):
		T[f"g_{k}"] = g[k].sum()
		T[f"w_{k}"] = tg[tg[k]].groupby(KEY).win.sum()
	T["runs_per_br"] = g.rs.sum() / (g.h.sum() + g.walk.sum() + g.hbp.sum() + g.roe.sum())
	T["d_runs_per_br"] = g.ra.sum() / (g.a_h.sum() + g.a_walk.sum() + g.a_hbp.sum() + g.a_roe.sum())
	if half is not None:
		T["wins"], T["g"] = g.win.sum(), g.size()
		T.reset_index().to_parquet(SCR / f"traits_{sys.argv[1]}.parquet")
		return
	lgb = tg.groupby("season").a_bip_h.sum() / tg.groupby("season").a_bip_n.sum()
	T["babip_allowed_rel"] = g.a_bip_h.sum() / g.a_bip_n.sum() - T.index.get_level_values(0).map(lgb).to_numpy()
	tg = tg.sort_values(["season", "team", "date", "number"])
	tg["trip"] = tg.groupby(KEY).home.transform(lambda s: (s != s.shift()).cumsum())
	T["trips"] = tg.groupby(KEY).trip.max()
	T["dh_games"] = (tg.number > 0).groupby([tg.season, tg.team]).sum()
	# gapE pieces: neutral BaseRuns+ runs from the targets' own arithmetic
	lg = tp.League(tg)
	t = tg.join(lg.opp_rating, on=["season", "team", "opp"])
	agg = t.groupby(KEY)[tp.LINE + ["a_" + c for c in tp.LINE]].sum()
	season = agg.index.get_level_values(0)
	mx = season.map(lg.multx).to_numpy()
	c = {k: agg[k].to_numpy(float) for k in tp.LINE}
	ca = {k: agg["a_" + k].to_numpy(float) for k in tp.LINE}
	o_plus, d_plus = tp._plus(c, mx), tp._plus(ca, mx)
	lgpg = season.map(lg.lg_pg).to_numpy()
	pf = t.groupby(KEY).pf.mean().to_numpy()
	adj_o = pf * t.groupby(KEY).o_ra.mean().to_numpy() / lgpg
	adj_d = pf * t.groupby(KEY).o_rs.mean().to_numpy() / lgpg
	gg = g.size().reindex(agg.index).to_numpy()
	nrs, nra = o_plus / adj_o, d_plus / adj_d
	T["n_rd162"] = pd.Series((nrs - nra) / gg * 162, index=agg.index)
	T["n_rpg"] = pd.Series((nrs + nra) / gg, index=agg.index)
	T["pf"] = pd.Series(pf, index=agg.index)
	# roster traits from v2 stints and player-game rows
	rb = pd.read_parquet(V2S / "rows_bat.parquet", columns=["season", "gid", "team", "player", "pa"])
	rp_ = pd.read_parquet(V2S / "rows_pit.parquet", columns=["season", "gid", "team", "player", "bf"])
	rf = pd.read_parquet(V2S / "rows_fld.parquet", columns=["season", "gid", "team", "player", "pos", "outs"])
	allp = pd.concat([rb[["season", "gid", "team", "player"]], rp_[["season", "gid", "team", "player"]]]).drop_duplicates()
	T["n_players"] = allp.groupby(KEY).player.nunique()
	nteams = allp.drop_duplicates(["season", "team", "player"]).groupby(["season", "player"]).team.nunique()
	multi = nteams[nteams > 1].index
	stt = stints.set_index(["season", "player"])
	stt["multi"] = stt.index.isin(multi)
	stt = stt.reset_index()
	T["movers_war"] = stt[stt.multi].groupby(KEY).war.sum()
	T["movers_n"] = stt[stt.multi].groupby(KEY).player.nunique()
	# top-5 position players by v2 WAR: share of team games they appeared in (absences: injury, arrival, benching)
	pos = stt[stt.pa_np >= 100].sort_values("war").groupby(KEY).tail(5)
	gp = rb.groupby(["season", "team", "player"]).gid.nunique().rename("gp")
	pos = pos.join(gp, on=["season", "team", "player"])
	pos["gshare"] = pos.gp / pos.set_index(KEY).index.map(g.size()).to_numpy()
	T["top5_gshare"] = pos.groupby(KEY).gshare.mean()
	cat = rf[rf.pos == 2].groupby(["season", "team", "player"]).outs.sum()
	T["n_catchers10"] = (cat >= 270).groupby(level=[0, 1]).sum()
	T["c1_share"] = cat.groupby(level=[0, 1]).max() / cat.groupby(level=[0, 1]).sum()
	# continuity: share of this season's PA + BF by players on the same team last season
	w = pd.concat([rb.rename(columns={"pa": "n"}), rp_.rename(columns={"bf": "n"})]).groupby(["season", "team", "player"]).n.sum().reset_index()
	prev = set(zip(w.season + 1, w.team, w.player))
	w["kept"] = [(s, t_, p) in prev for s, t_, p in zip(w.season, w.team, w.player)]
	T["continuity"] = (w.n * w.kept).groupby([w.season, w.team]).sum() / w.groupby(["season", "team"]).n.sum()
	T.loc[(T.index.get_level_values(0) == 1998) | (T.continuity < 0.05), "continuity"] = np.nan  # first season, renamed franchises
	T.reset_index().to_parquet(SCR / "traits.parquet")
	print(T.describe().T.round(3).to_string())


if __name__ == "__main__":
	main()
