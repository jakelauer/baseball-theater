"""Stage 1: run the prior study's and war-v2/v2.1's own code on a feed-built season.

Every step imports the lab's code unchanged and only redirects where it reads and writes:

  events   poc/war/events.process: that season's own 24-state run-expectancy table (RE24) and
           win expectancy, from the feed-built plays (p0_feed.py)
  credit   poc/war/credit.pooled_tables over every season on disk (1998-2025 Retrosheet + this one)
           and credit.season_credit for this season: the season's own linear weights ("event
           weights": `lw` per event class, per season) and the per-season offsets
  baseline poc/war/assemble.Baselines on the Retrosheet credit tables plus this season's, so the
           league baselines, the park factors (assemble.park_factors: three-season home/road run
           ratio, missing-home-park correction raw*30/(29+raw), regressed 10% to 1; for the last
           season on disk only t-1 and t exist), the visiting-fielder park rate (t-1..t+1, shrunk
           with +300 chances), positional adjustments and the schedule term (adjust.schedule_terms,
           coefficients fitted on 1998-2014 as before) come from the same code as every other season
  war-v2   s1_extras.season (leftover pieces), then the s2_rows arithmetic for this season
  v2.1     p1_plays.plays / offence_pp (mirror, battery, per-play columns)
  targets  target-principles' team-game table for this season (build.side_lines, park_factors)

Labels: "2026" (Retrosheet 1998-2025 + feed 2026) and "2025f" (Retrosheet 1998-2024 + feed 2025,
for the validation: the Retrosheet 2025 season is left out so nothing is pooled twice).

Run from the worktree root (about 10 minutes, ~3 GB):
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p1_pipeline.py 2026
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WT = HERE.parents[3]
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(WT / "poc" / "war"))
sys.path.insert(0, str(AG / "war-v2"))
sys.path.insert(0, str(AG / "war-v21"))
sys.path.insert(0, str(AG / "target-principles"))

import events  # noqa: E402  (prior study, unchanged)
import credit  # noqa: E402
import assemble  # noqa: E402
import adjust  # noqa: E402
import s1_extras  # noqa: E402  (war-v2, unchanged)
import p1_plays  # noqa: E402  (war-v2.1, unchanged)
import build as tpb  # noqa: E402  (target-principles, unchanged)

LABELS = {"2026": 2026, "2025f": 2025, "2025h": 2025}


def setup(label: str) -> tuple[pathlib.Path, int, list[int]]:
	season = LABELS[label]
	run = HERE / "scratch" / f"run_{label}"
	(run / "events").mkdir(parents=True, exist_ok=True)
	years = [y for y in range(1998, 2026) if y != season] + [season]
	for y in years:
		if y == season:
			continue
		lk = run / "events" / f"{y}.parquet"
		if not lk.exists():
			lk.symlink_to(WAR / "events" / f"{y}.parquet")
	return run, season, sorted(years)


def gameinfo(run: pathlib.Path, season: int) -> pd.DataFrame:
	"""Retrosheet's gameinfo for the other seasons plus this season's feed-built games."""
	with zipfile.ZipFile(WAR / "retrosheet" / "gameinfo.zip") as z:
		gi = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "site", "date", "number", "innings", "gametype", "vruns", "hruns", "season"], low_memory=False, encoding="latin-1")
	gi = gi[gi.season != season]
	mine = pd.read_parquet(run / f"games_{season}.parquet")
	g = pd.concat([gi, mine[gi.columns]], ignore_index=True)
	buf = io.StringIO()
	g.to_csv(buf, index=False)
	with zipfile.ZipFile(run / "retrosheet" / "gameinfo.zip", "w", zipfile.ZIP_DEFLATED) as z:
		z.writestr("gameinfo.csv", buf.getvalue())
	return g


def raw_cols_factory(run: pathlib.Path, season: int):
	def raw_cols(year: int) -> pd.DataFrame:
		assert year == season
		with zipfile.ZipFile(run / "retrosheet" / f"{year}plays.zip") as z:
			r = pd.read_csv(z.open(z.namelist()[0]), usecols=["gid", "batter", "gametype", "fseq", "pivot", "event"], low_memory=False, encoding="latin-1")
		return r[r.gametype == "regular"].reset_index(drop=True)
	return raw_cols


def main() -> None:
	label = sys.argv[1]
	run, season, years = setup(label)
	out2, out21 = run / "v2", run / "v21"
	out2.mkdir(exist_ok=True)
	out21.mkdir(exist_ok=True)
	log = {}

	# ---- events: this season's own RE24 table and win expectancy
	events.DATA = run
	g = gameinfo(run, season)
	gi = g[g.gametype == "regular"][["gid", "innings", "season", "gametype"]]
	ev = events.process(season, gi)
	ev[events.KEEP].to_parquet(run / "events" / f"{season}.parquet", index=False)
	re = ev[ev.pa == 1].groupby("s_pre").re_pre.first().round(3)
	log["run expectancy, 24 states (bases bitmask*3 + outs), this season"] = {int(k): float(v) for k, v in re.items()}
	print(season, len(ev), "plays; RE(empty,0) %.3f" % re.loc[0], flush=True)
	del ev

	# ---- credit
	credit.EV = run / "events"
	t = credit.pooled_tables(years)
	lw = t["lw"].unstack().loc[season]
	log["event weights (season linear weights, runs per event)"] = {k: round(float(v), 4) for k, v in lw.dropna().items()}
	bat, pit, fld, means = credit.season_credit(season, t)
	(run / "credit").mkdir(exist_ok=True)
	for name, mine in (("bat", bat), ("pit", pit), ("fld", fld), ("def_means", means)):
		old = pd.read_parquet(WAR / "credit" / f"{name}.parquet")
		old = old[old.season != season]
		pd.concat([old, mine[old.columns]], ignore_index=True).to_parquet(run / "credit" / f"{name}.parquet", index=False)
		del old
	del bat, pit, fld, means

	# ---- baselines (league, park, schedule) with the prior's code
	if os.environ.get("BT_PARTIAL"):  # code test on a part-season only: park factors 1.0 (never used for results)
		def _pf(g: pd.DataFrame):
			pf = pd.Series(1.0, index=pd.MultiIndex.from_frame(g[["season", "hometeam"]].drop_duplicates()))
			pf.index.names = ["season", "hometeam"]
			return pf, set(g.gid)
		assemble.park_factors = _pf
		tpb.park_factors = lambda g: pd.Series(1.0, index=g.gid)
	assemble.DATA = run
	adjust.DATA = run
	b = assemble.Baselines()
	info = adjust.schedule_terms(b)
	log["schedule coefficients (fitted 1998-2014 by the prior's code)"] = info["coefficients used"]
	if not os.environ.get("BT_PARTIAL"):  # the training seasons are untouched, so the fit must equal the one war-v2's rows used
		assert info["coefficients used"] == {"batters": 0.624, "pitchers": 0.602}, info["coefficients used"]
	pf = b.pf.xs(season, level="season")
	log["park factors this season (home team: factor)"] = {k: round(float(v), 3) for k, v in pf.sort_values().items()}
	K = ["gid", "team", "player"]

	# ---- war-v2 stage 1 for this season (leftover pieces)
	credit.EV = run / "events"
	s1_extras.credit.EV = run / "events"
	s1_extras.YEARS = years
	dpt = s1_extras.dp_table()
	xb, xp, xc, tgo = s1_extras.season(season, t, dpt)

	# ---- war-v2 stage 2 arithmetic (copied from s2_rows.main, restricted to this season)
	bat = b.bat[b.bat.season == season].copy()
	pit = b.pit[b.pit.season == season].copy()
	fld = b.fld[b.fld.season == season].copy()
	n0 = len(bat)
	bat = bat.merge(xb.drop(columns="season"), on=K, how="left")
	assert len(bat) == n0 and bat.br_pa.notna().all()
	chk = (bat.br_pa + bat.br_dp + bat.br_np + bat.br_alone - bat.br).abs().max()
	assert chk < 1e-9, chk
	for c in ("br_pa", "br_dp", "br_np", "br_alone", "adv_bat", "dp_bat"):
		m = bat.groupby("season")[c].sum() / bat.groupby("season").pa.sum()
		bat["c_" + c] = bat[c] - bat.pa * bat.season.map(m)
	bat["rep_gshare"] = bat.pa_np / bat.groupby(["gid", "team"]).pa_np.transform("sum")
	bat[["season", "gid", "team", "player", "lg", "pa", "pa_np", "pa_dh", "bat_lw_raa", "dp_raa", "br_raa", "sched", "c_br_pa", "c_br_dp", "c_br_np", "c_br_alone", "c_adv_bat", "c_dp_bat", "c_lw_hr", "rep_gshare"]].to_parquet(out2 / "rows_bat.parquet", index=False)
	n0 = len(pit)
	pit = pit.merge(xp.drop(columns="season"), on=K, how="left")
	assert len(pit) == n0 and pit.wp_def.notna().all()
	m = pit.groupby("season").wp_def.sum() / pit.groupby("season").bf.sum()
	pit["c_wp"] = pit.wp_def - pit.bf * pit.season.map(m)
	pit["raw_p"] = (assemble.SP_REP * pit.sp_outs + assemble.RP_REP * pit.rp_outs) / 27.0
	pit["rep_gshare"] = pit.raw_p / pit.groupby(["gid", "team"]).raw_p.transform("sum")
	pit[["season", "gid", "team", "player", "lg", "bf", "outs", "sp_outs", "rp_outs", "starter", "bip", "lw_def_raa", "bipres_lw_raa", "sched", "c_wp", "n_wp", "res_G", "res_F", "res_L", "res_O", "raw_p", "rep_gshare"]].to_parquet(out2 / "rows_pit.parquet", index=False)
	xc = xc.drop(columns="season")
	xc["pos"] = 2
	n0 = len(fld)
	fld = fld.merge(xc, on=K + ["pos"], how="left")
	assert len(fld) == n0
	fld[["cat_wp", "cat_nwp"]] = fld[["cat_wp", "cat_nwp"]].fillna(0.0)
	c = fld[fld.pos == 2]
	m = c.groupby("season").cat_wp.sum() / c.groupby("season").pa_on.sum()
	fld["c_cat_wp"] = np.where(fld.pos == 2, fld.cat_wp - fld.pa_on * fld.season.map(m), 0.0)
	fld[["season", "gid", "team", "player", "lg", "pos", "outs", "pa_on", "tz_adj", "cat_raa", "pos_adj", "bip_on_range", "c_cat_wp"]].to_parquet(out2 / "rows_fld.parquet", index=False)
	# season constants (same definitions as s2_rows)
	gg = b.g.set_index("gid")
	tgo = tgo[tgo.gid.isin(gg.index)].copy()
	hw = gg.hruns > gg.vruns
	tgo["home_win"] = tgo.gid.map(hw).to_numpy() & tgo.home.to_numpy()
	tgo["road_loss"] = tgo.gid.map(hw).to_numpy() & ~tgo.home.to_numpy()
	tgo["d_hi"] = (tgo.outs_pit - tgo.outs_bat) / 3.0
	gs = b.g[b.g.season == season]
	runs = float((gs.vruns + gs.hruns).sum())
	const = pd.DataFrame({"rpw": [b.rpw[season]], "rpg": [b.rpg[season]], "ngames": [b.ngames[season]], "lg_rpa": [b.lg_rpa[season]],
		"r_hi": [runs / (tgo.outs_bat.sum() / 3.0)], "b_struct": [tgo[tgo.home_win].d_hi.mean()], "b_road": [-tgo[tgo.road_loss].d_hi.mean()],
		"kappa": [assemble.load_kappa()], "phi": [assemble.load_phi()]}, index=pd.Index([season], name="season"))
	const.reset_index().to_parquet(out2 / "season_consts.parquet", index=False)
	tgo.to_parquet(out2 / "team_game_outs.parquet", index=False)
	b.g[b.g.season == season][["gid", "season", "date", "number", "hometeam", "visteam", "hruns", "vruns"]].to_parquet(out2 / "games.parquet", index=False)
	log["season constants"] = {k: round(float(v), 4) for k, v in const.iloc[0].items()}
	print(const.round(4).to_string(), flush=True)
	gpf = b.pf_game
	del b, bat, pit, fld

	# ---- v2.1 pieces (mirror, battery, per-play offence columns) with p1_plays' own functions
	p1_plays.credit.EV = run / "events"
	p1_plays.raw_cols = raw_cols_factory(run, season)
	d = p1_plays.plays(season, t, dpt)
	w, tm = d.attrs["mirror_long"], d.attrs["mirror_team"]
	w["season"], tm["season"] = season, season
	w = w.fillna(0.0)
	import v21  # noqa: E402  (war-v2.1's column lists)
	for c in sorted(set(v21.PIT_COMPS + v21.FLD_COMPS)):
		if c not in w.columns:  # a piece that never happened this season (e.g. no passed ball on a plate appearance)
			w[c] = 0.0
	w[w.pos == 1].drop(columns="pos").to_parquet(out21 / "m_pit.parquet", index=False)
	w[w.pos > 1].to_parquet(out21 / "m_fld.parquet", index=False)
	tm.to_parquet(out21 / "m_team.parquet", index=False)
	ppf = out21 / f"pp_{season}.parquet"
	o = p1_plays.offence_pp(d, pd.read_parquet(ppf) if ppf.exists() else None)
	o["season"] = season
	chk = o.merge(xb[["gid", "team", "player", "br_pa", "adv_bat"]], on=K, how="outer", suffixes=("", "_v2")).fillna(0.0)
	gap = max((chk.br_pa - chk.br_pa_v2).abs().max(), (chk.adv_bat - chk.adv_bat_v2).abs().max())
	assert gap < 1e-9, gap
	o[["season", "gid", "team", "player", "pp_bat_m", "adv_bat_u", "pp_run_m", "br_pa_u"]].to_parquet(out21 / "off_pp.parquet", index=False)
	s = tm.sum(numeric_only=True)
	log["mirror (runs)"] = {k: round(float(s[k]), 2) for k in ("M", "v_battery", "v_dp", "v_err", "v_of", "v_pot")}
	log["per-play pieces present"] = bool(ppf.exists())
	del d

	# ---- target-principles team-game table for this season
	pfg = tpb.park_factors(g[(g.gametype == "regular") & (g.season >= 1998) & g.vruns.notna()].sort_values(["date", "number", "gid"]).reset_index(drop=True))
	e = pd.read_parquet(run / "events" / f"{season}.parquet", columns=tpb.COLS)
	gs = g[(g.season == season) & (g.gametype == "regular")]
	first = e.groupby(["gid", "pitteam"]).pitcher.transform("first")
	e["rel"] = (e.pitcher != first).astype(int)
	off = tpb.side_lines(e, ["gid", "batteam"])
	off.index.names = ["gid", "team"]
	dfn = tpb.side_lines(e, ["gid", "pitteam"]).add_prefix("a_")
	dfn.index.names = ["gid", "team"]
	pen = tpb.side_lines(e[e.rel == 1], ["gid", "pitteam"])[["pa", "ab", "h", "tb", "hr", "walk", "hbp", "k"]].add_prefix("p_")
	pen.index.names = ["gid", "team"]
	pen_runs = e[e.rel == 1].groupby(["gid", "pitteam"]).runs.sum().rename("p_runs")
	pen_runs.index.names = ["gid", "team"]
	e = e.assign(sb=e.sb2 + e.sb3 + e.sbh, cs=e.cs2 + e.cs3 + e.csh, wpx=e.wp + e.pb + e.bk)
	ext = ["sb", "cs", "gdp", "roe", "wpx", "dre", "dwe"]
	eo = e.groupby(["gid", "batteam"])[ext].sum()
	eo.index.names = ["gid", "team"]
	ed = e.groupby(["gid", "pitteam"])[ext].sum().add_prefix("a_")
	ed.index.names = ["gid", "team"]
	x = off.join(dfn, how="outer").join(eo, how="left").join(ed, how="left").join(pen, how="left").join(pen_runs, how="left").fillna(0).reset_index()
	x["season"] = season
	gix = gs.set_index("gid")
	home = gix.hometeam.reindex(x.gid).to_numpy() == x.team.to_numpy()
	x["opp"] = np.where(home, gix.visteam.reindex(x.gid).to_numpy(), gix.hometeam.reindex(x.gid).to_numpy())
	x["rs"] = np.where(home, gix.hruns.reindex(x.gid).to_numpy(), gix.vruns.reindex(x.gid).to_numpy())
	x["ra"] = np.where(home, gix.vruns.reindex(x.gid).to_numpy(), gix.hruns.reindex(x.gid).to_numpy())
	x["win"] = (x.rs > x.ra).astype(float) + 0.5 * (x.rs == x.ra)
	x["home"] = home.astype(int)
	x["date"] = gix.date.reindex(x.gid).to_numpy()
	x["number"] = gix.number.reindex(x.gid).to_numpy()
	x["pf"] = pfg.reindex(x.gid).to_numpy()
	x = x.sort_values(["season", "team", "date", "number", "gid"]).reset_index(drop=True)
	x["gnum"] = x.groupby(["season", "team"]).cumcount() + 1
	x["odd"] = x.gnum % 2
	x.to_parquet(run / "team_game.parquet", index=False)
	log["target park factor vs WAR park factor, largest game gap"] = float((x.pf.to_numpy() - gpf.reindex(x.gid).to_numpy()).__abs__().max())
	(run / "pipeline.json").write_text(json.dumps(log, indent="\t") + "\n")
	print(json.dumps({k: v for k, v in log.items() if not k.startswith(("run exp", "event w", "park f"))}, indent=1))


if __name__ == "__main__":
	main()
