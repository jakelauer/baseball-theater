"""Player-level tests. Team wins cannot say who on the team earned them, so these tests ask
different questions of each system's individual numbers:

P1  split-half reliability: is a player's rating in half his games like his rating in the
    other half? (ours only -- it needs game-level data). Signal versus luck, per component.
P2  season-to-season correlation of WAR rates (rWAR, fWAR, ours).
P3  how much the systems disagree about the same player-season.
P4  fielding: our plays-made ratings against Baseball-Reference's fielding runs; and how
    much of a team's summed fielding rating (B-R's, Statcast OAA) shows up in what its
    balls in play actually cost.
P5  the defence adjustment for pitchers, tested on pitchers who changed teams.
P6  an empirical replacement level.
P7  uncertainty: the standard error of one player-season.
P8  Statcast expected stats (xwOBA) against outcomes (wOBA) as predictors.

Held-out seasons are 2015-2023 (2020 excluded) unless a table says otherwise.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import DATA, RES, Baselines, build, load_kappa, load_phi

TEST = [y for y in range(2015, 2024) if y != 2020]
RNG = np.random.default_rng(23)


def corr_ci(x: np.ndarray, y: np.ndarray, n: int = 1000) -> tuple[float, float, float]:
	idx = RNG.integers(0, len(x), (n, len(x)))
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
	return float(np.corrcoef(x, y)[0, 1]), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def p1_split_half(b: Baselines) -> pd.DataFrame:
	g = b.g[b.g.season.isin(TEST)].reset_index(drop=True)
	odd, even = set(g.gid[::2]), set(g.gid[1::2])
	a, c = build(b, odd), build(b, even)
	m = a.merge(c, on=["season", "team", "player"], suffixes=("_a", "_b"))
	groups = {
		"position players (200+ PA in each half)": (m[(m.pa_a >= 200) & (m.pa_b >= 200)], "pa", [
			("neutral batting (linear weights)", "bat_lw_raa"), ("context batting (RE24 expected)", "bat_ctx_raa"), ("baserunning", "br_raa"),
			("fielding, plays made (full)", "tz_adj"), ("fielding, as credited", "fld_ctx"), ("timing term", "clutch_bat"),
			("WAR neutral", "war_pos_lw"), ("WAR context", "war_pos_ctx"), ("WAR context + 0.5 timing", "war_pos_t50"), ("WAR context + 1.0 timing", "war_pos_t100")]),
		"starting pitchers (250+ BF in each half, 80%+ as starter)": (m[(m.bf_a >= 250) & (m.bf_b >= 250) & (m.sp_outs_a + m.sp_outs_b >= 0.8 * (m.outs_a + m.outs_b))], "bf", [
			("FIP events only", "pit_fip"), ("+ batted-ball type", "type_def_raa"), ("ball-in-play pot", "pot_raa"), ("all runs, no defence removed", "pit_re"),
			("all runs minus full plays-made fielding", "pit_ra"), ("as credited (PHI share)", "pit_ctx"), ("timing term", "clutch_pit"),
			("WAR FIP", "war_pit_fip"), ("WAR context", "war_pit_ctx"), ("WAR context + 0.5 timing", "war_pit_t50"), ("WAR context + 1.0 timing", "war_pit_t100")]),
		"relievers (90+ BF in each half, no starts)": (m[(m.bf_a >= 90) & (m.bf_b >= 90) & (m.sp_outs_a + m.sp_outs_b == 0)], "bf", [
			("FIP events only", "pit_fip"), ("as credited (PHI share)", "pit_ctx"), ("timing term", "clutch_pit"),
			("WAR context", "war_pit_ctx"), ("WAR context + reliever leverage", "war_pit_lev"), ("WAR context + 0.5 timing", "war_pit_t50"), ("WAR context + 1.0 timing", "war_pit_t100")]),
	}
	rows = []
	for gname, (d, pt, comps) in groups.items():
		for label, col in comps:
			x, y = (d[col + "_a"] / d[pt + "_a"]).to_numpy(), (d[col + "_b"] / d[pt + "_b"]).to_numpy()
			r, lo, hi = corr_ci(x, y)
			rows.append({"group": gname, "component": label, "n": len(d), "half_r": round(r, 3), "lo": round(lo, 3), "hi": round(hi, 3), "full_season_reliability": round(2 * r / (1 + r), 3)})
	return pd.DataFrame(rows)


def _yoy(df: pd.DataFrame, war: str, pt: str, min_pt: float, per: float) -> tuple[float, float, float, int]:
	py = df.groupby(["pid", "season"])[[war, pt]].sum().reset_index()
	py = py[py[pt] >= min_pt]
	py["rate"] = py[war] / py[pt] * per
	m = py.merge(py.assign(season=py.season - 1), on=["pid", "season"], suffixes=("", "_next"))
	m = m[m.season.isin(TEST) & (m.season + 1).isin(TEST)]
	r, lo, hi = corr_ci(m.rate.to_numpy(), m.rate_next.to_numpy())
	return r, lo, hi, len(m)


def p2_year_to_year(ps: pd.DataFrame) -> pd.DataFrame:
	ours = ps.rename(columns={"player": "pid"})
	r, f = sources.rwar(), sources.fwar()
	rows = []
	for label, df, war in (("rWAR", r, "war_pos"), ("fWAR", f, "war_pos"), ("ours: neutral", ours, "war_pos_lw"), ("ours: context", ours, "war_pos_ctx"),
		("ours: context + 0.5 timing", ours, "war_pos_t50"), ("ours: context + 1.0 timing", ours, "war_pos_t100")):
		c, lo, hi, n = _yoy(df, war, "pa", 400, 600)
		rows.append({"group": "position players, 400+ PA both seasons, WAR per 600 PA", "system": label, "r": round(c, 3), "lo": round(lo, 3), "hi": round(hi, 3), "n": n})
	for label, df, war, pt in (("rWAR", r, "war_pit", "ipouts"), ("fWAR", f, "war_pit", "ipouts"), ("fWAR RA9-WAR", f, "ra9_pit", "ipouts"), ("ours: FIP", ours, "war_pit_fip", "outs"),
		("ours: runs minus full fielding", ours, "war_pit_ra", "outs"), ("ours: context", ours, "war_pit_ctx", "outs"), ("ours: context + 0.5 timing", ours, "war_pit_t50", "outs"), ("ours: context + 1.0 timing", ours, "war_pit_t100", "outs")):
		c, lo, hi, n = _yoy(df, war, pt, 360, 600)
		rows.append({"group": "pitchers, 120+ IP both seasons, WAR per 200 IP", "system": label, "r": round(c, 3), "lo": round(lo, 3), "hi": round(hi, 3), "n": n})
	return pd.DataFrame(rows)


def joined(ps: pd.DataFrame) -> pd.DataFrame:
	"""One row per player-season with every system's WAR (ids joined through the Chadwick register)."""
	reg = sources.register().set_index("key_retro").key_bbref
	o = ps.assign(pid=ps.player.map(reg)).dropna(subset=["pid"])
	o = o.groupby(["pid", "season"])[["pa", "outs", "fld_outs", "war_pos_lw", "war_pos_ctx", "war_pos_t50", "war_pit_fip", "war_pit_ra", "war_pit_ctx", "war_pit_t50", "tz_adj", "fld_ctx", "off_ctx", "off_lw", "br_raa", "posadj"]].sum().reset_index()
	r = sources.rwar().groupby(["pid", "season"])[["war_pos", "war_pit", "runs_field", "runs_bat", "runs_br", "runs_dp", "runs_position"]].sum().add_prefix("r_").reset_index()
	f = sources.fwar().groupby(["pid", "season"])[["war_pos", "war_pit", "ra9_pit"]].sum().add_prefix("f_").reset_index()
	return o.merge(r, on=["pid", "season"], how="left").merge(f, on=["pid", "season"], how="left")


def p3_agreement(j: pd.DataFrame) -> pd.DataFrame:
	rows = []
	j = j[j.season.isin(TEST)]
	pos = j[j.pa >= 400].dropna(subset=["r_war_pos", "f_war_pos"])
	pit = j[j.outs >= 360].dropna(subset=["r_war_pit", "f_war_pit"])
	for gname, d, pairs in (
		("position players, 400+ PA", pos, [("rWAR", "r_war_pos", "fWAR", "f_war_pos"), ("ours neutral", "war_pos_lw", "rWAR", "r_war_pos"), ("ours neutral", "war_pos_lw", "fWAR", "f_war_pos"),
			("ours context", "war_pos_ctx", "rWAR", "r_war_pos"), ("ours context", "war_pos_ctx", "fWAR", "f_war_pos"), ("ours context+0.5 timing", "war_pos_t50", "rWAR", "r_war_pos"), ("ours context+0.5 timing", "war_pos_t50", "fWAR", "f_war_pos")]),
		("pitchers, 120+ IP", pit, [("rWAR", "r_war_pit", "fWAR", "f_war_pit"), ("ours FIP", "war_pit_fip", "fWAR", "f_war_pit"), ("ours runs minus full fielding", "war_pit_ra", "rWAR", "r_war_pit"),
			("ours context", "war_pit_ctx", "rWAR", "r_war_pit"), ("ours context", "war_pit_ctx", "fWAR", "f_war_pit"), ("ours context", "war_pit_ctx", "fWAR RA9", "f_ra9_pit"), ("ours context+0.5 timing", "war_pit_t50", "rWAR", "r_war_pit")]),
	):
		for a, ca, c, cc in pairs:
			rows.append({"group": gname, "a": a, "b": c, "n": len(d), "corr": round(float(np.corrcoef(d[ca], d[cc])[0, 1]), 3), "rms_difference_wins": round(float(np.sqrt(((d[ca] - d[cc]) ** 2).mean())), 2),
				"mean_a": round(float(d[ca].mean()), 2), "mean_b": round(float(d[cc].mean()), 2)})
	return pd.DataFrame(rows)


def p4_fielding(b: Baselines, ps: pd.DataFrame, j: pd.DataFrame) -> dict:
	out = {}
	d = j[(j.season >= 2003) & (j.fld_outs >= 2700)].dropna(subset=["r_runs_field"])
	out["player_corr_ours_vs_bref_fielding_runs_2003_on"] = {"n": int(len(d)), "corr": round(float(np.corrcoef(d.tz_adj, d.r_runs_field)[0, 1]), 3)}
	nxt = d.assign(season=d.season - 1)
	m = d.merge(nxt, on=["pid", "season"], suffixes=("", "_next"))
	out["year_to_year_corr_900_innings_both"] = {"n": int(len(m)), "ours_plays_made": round(float(np.corrcoef(m.tz_adj / m.fld_outs, m.tz_adj_next / m.fld_outs_next)[0, 1]), 3),
		"bref_fielding_runs": round(float(np.corrcoef(m.r_runs_field / m.fld_outs, m.r_runs_field_next / m.fld_outs_next)[0, 1]), 3)}

	# Team level: what a team's balls in play actually cost (the pot) against summed fielding ratings.
	team = ps.groupby(["season", "team"]).agg(pot=("pot_raa", "sum"), tz=("tz_adj", "sum")).reset_index()
	rf = sources.rwar().groupby(["season", "team"]).runs_field.sum().rename("bref_field").reset_index()
	team = team.merge(rf, on=["season", "team"], how="left")
	reg = sources.register()
	mlbam = reg.dropna(subset=["key_mlbam"]).set_index("key_mlbam").key_retro
	oaa_parts = []
	for f in sorted((DATA / "savant").glob("oaa_*.csv")):
		o = pd.read_csv(f)
		o["season"] = int(f.stem.split("_")[1])
		oaa_parts.append(o[["player_id", "season", "fielding_runs_prevented", "outs_above_average"]])
	if oaa_parts:
		oaa = pd.concat(oaa_parts)
		oaa["player"] = oaa.player_id.map(mlbam)
		share = ps[["season", "team", "player", "fld_outs"]].copy()
		share["w"] = share.fld_outs / share.groupby(["season", "player"]).fld_outs.transform("sum")
		x = share.merge(oaa, on=["season", "player"])
		x["oaa_runs"] = pd.to_numeric(x.fielding_runs_prevented, errors="coerce") * x.w
		team = team.merge(x.groupby(["season", "team"]).oaa_runs.sum().reset_index(), on=["season", "team"], how="left")
		out["oaa_rows_matched_share"] = round(float(oaa.player.notna().mean()), 3)

	def slope(d: pd.DataFrame, col: str) -> dict:
		d = d.dropna(subset=[col])
		x, y = d[col].to_numpy(), d.pot.to_numpy()
		idx = RNG.integers(0, len(x), (2000, len(x)))
		bs = [np.polyfit(x[i], y[i], 1)[0] for i in idx]
		return {"n": int(len(d)), "slope": round(float(np.polyfit(x, y, 1)[0]), 3), "lo": round(float(np.percentile(bs, 2.5)), 3), "hi": round(float(np.percentile(bs, 97.5)), 3),
			"corr": round(float(np.corrcoef(x, y)[0, 1]), 3), "sd_metric": round(float(x.std()), 1), "sd_pot": round(float(y.std()), 1)}

	t03 = team[(team.season >= 2003) & (team.season != 2020)]
	out["team_pot_on_bref_fielding_2003_2025"] = slope(t03, "bref_field")
	out["team_pot_on_bref_fielding_2016_2025"] = slope(t03[t03.season >= 2016], "bref_field")
	if "oaa_runs" in team:
		out["team_pot_on_statcast_oaa_runs_2016_2025"] = slope(t03[t03.season >= 2016], "oaa_runs")
	out["team_pot_on_our_plays_made_2003_2025 (same balls, not independent)"] = slope(t03, "tz")
	team.to_csv(DATA / "p4_team_fielding.csv", index=False, float_format="%.1f")
	return out


def p5_defence_adjustment(b: Baselines, ps: pd.DataFrame) -> pd.DataFrame:
	"""For pitchers who changed teams between seasons: which version of this season's
	rating best matches next season's raw runs prevented (no defence removed) behind a
	different defence? A defence adjustment that removes the right amount should win."""
	d = ps[ps.bf >= 1].copy()
	d["team_rate"] = (d.t_pot / d.t_bip.replace(0, np.nan)).fillna(0.0)
	shares = (0.0, 0.25, load_phi(), 0.75, 1.0)
	for s in shares:
		d[f"adj_{s}"] = d.ctx_base_raa + d.pot_raa - s * d.bip * d.team_rate
	cols = [f"adj_{s}" for s in shares] + ["pit_ra", "pit_fip", "pit_re", "bf"]
	main = d.sort_values("bf").groupby(["season", "player"]).team.last().rename("main_team").reset_index()
	py = d.groupby(["season", "player"])[cols].sum().reset_index().merge(main, on=["season", "player"])
	m = py.merge(py.assign(season=py.season - 1), on=["season", "player"], suffixes=("", "_next"))
	m = m[(m.bf >= 300) & (m.bf_next >= 300)]
	rows = []
	for label, sel in (("changed teams", m.main_team != m.main_team_next), ("stayed", m.main_team == m.main_team_next)):
		g = m[sel]
		y = (g.pit_re_next / g.bf_next).to_numpy()
		names = {**{f"adj_{s}": f"runs with {s:.2f} x team pot rate removed" + (" (as credited)" if s == load_phi() else "") for s in shares}, "pit_ra": "runs minus full plays-made fielding", "pit_fip": "FIP events only"}
		for col, name in names.items():
			r, lo, hi = corr_ci((g[col] / g.bf).to_numpy(), y)
			rows.append({"pitchers": label, "n": len(g), "this_season_rating": name, "corr_with_next_season_raw_runs_prevented": round(r, 3), "lo": round(lo, 3), "hi": round(hi, 3)})
	# Baseball-Reference's own adjustment, in its own numbers.
	r = sources.rwar()
	r = r[r.ipouts > 0].copy()
	# B-R: runs above average = (xRA - the pitcher's share of team fielding runs) x park - RA, so adding the share back undoes it.
	r["raa_nodef"] = r.raa_pit + r.def_runs.fillna(0)
	main = r.sort_values("ipouts").groupby(["season", "pid"]).team.last().rename("main_team").reset_index()
	py = r.groupby(["season", "pid"])[["raa_pit", "raa_nodef", "ipouts"]].sum().reset_index().merge(main, on=["season", "pid"])
	m = py.merge(py.assign(season=py.season - 1), on=["season", "pid"], suffixes=("", "_next"))
	m = m[(m.ipouts >= 240) & (m.ipouts_next >= 240) & (m.season >= 2003)]
	for label, sel in (("changed teams", m.main_team != m.main_team_next), ("stayed", m.main_team == m.main_team_next)):
		g = m[sel]
		y = (g.raa_nodef_next / g.ipouts_next).to_numpy()
		for col, name in (("raa_nodef", "B-R runs above average, defence adjustment taken back out"), ("raa_pit", "B-R runs above average (with its DRS-based defence adjustment)")):
			c, lo, hi = corr_ci((g[col] / g.ipouts).to_numpy(), y)
			rows.append({"pitchers": label, "n": len(g), "this_season_rating": name, "corr_with_next_season_raw_runs_prevented": round(c, 3), "lo": round(lo, 3), "hi": round(hi, 3)})
	return pd.DataFrame(rows)


def p6_replacement(b: Baselines, ps: pd.DataFrame) -> dict:
	"""Empirical replacement level: how do the players who are not established major
	leaguers actually perform when they play? Pool = player-seasons whose owner had little
	playing time in BOTH the season before and the season after (so the pool is not chosen
	by how he did this season). Compared with the convention's implied level."""
	kappa = load_kappa()
	py = ps.groupby(["season", "player"]).agg(pa=("pa_np", "sum"), raa=("raa_pos_ctx", "sum"), sp_outs=("sp_outs", "sum"), rp_outs=("rp_outs", "sum"), outs=("outs", "sum"), pit=("pit_ctx", "sum"), rep_pos=("rep_pos", "sum"), rep_pit=("rep_pit", "sum")).reset_index()
	prev = py[["season", "player", "pa", "outs"]].assign(season=py.season + 1).rename(columns={"pa": "pa_prev", "outs": "outs_prev"})
	nxt = py[["season", "player", "pa", "outs"]].assign(season=py.season - 1).rename(columns={"pa": "pa_next", "outs": "outs_next"})
	x = py.merge(prev, on=["season", "player"], how="left").merge(nxt, on=["season", "player"], how="left").fillna({"pa_prev": 0, "pa_next": 0, "outs_prev": 0, "outs_next": 0})
	x = x[(x.season >= 1999) & (x.season <= 2024) & (x.season != 2020) & ~x.season.isin([2019, 2021])]
	rpw = x.season.map(b.rpw)
	out = {}

	def level(d: pd.DataFrame, num: str, den: str, per: float, rpw_s: pd.Series) -> dict:
		w = (d[num] * kappa / rpw_s.loc[d.index])
		seasons = d.season.unique()
		by = pd.DataFrame({"w": w, "den": d[den], "season": d.season}).groupby("season").sum()
		est = by.w.sum() / by.den.sum() * per
		bs = []
		for _ in range(1000):
			pick = by.loc[RNG.choice(seasons, len(seasons))]
			bs.append(pick.w.sum() / pick.den.sum() * per)
		return {"wins_vs_average": round(float(est), 2), "lo": round(float(np.percentile(bs, 2.5)), 2), "hi": round(float(np.percentile(bs, 97.5)), 2), "player_seasons": int(len(d)), "playing_time": int(d[den].sum())}

	pos = x[(x.pa >= 1) & (x.pa_prev < 150) & (x.pa_next < 150) & (x.outs < 30)]
	out["position players, wins vs average per 600 PA (pool: under 150 PA the season before and after)"] = level(pos, "raa", "pa", 600, rpw)
	conv_pos = -(py.rep_pos.sum() / py.pa.sum()) * 600
	out["position players, convention (57% of 1,000 WAR)"] = round(float(conv_pos), 2)
	pit_pool = x[(x.outs >= 1) & (x.outs_prev < 90) & (x.outs_next < 90)]
	sp = pit_pool[pit_pool.sp_outs >= 0.8 * pit_pool.outs]
	rp = pit_pool[pit_pool.sp_outs <= 0.2 * pit_pool.outs]
	out["starters, wins vs average per 200 IP (pool: under 30 IP the season before and after)"] = level(sp, "pit", "outs", 600, rpw)
	out["relievers, wins vs average per 200 IP (same pool rule)"] = level(rp, "pit", "outs", 600, rpw)
	tot = ps[["sp_outs", "rp_outs", "rep_pit"]].sum()
	scale = tot.rep_pit / (0.12 * tot.sp_outs / 27 + 0.03 * tot.rp_outs / 27)
	out["starters, convention (FanGraphs .380, scaled to 43% of 1,000 WAR)"] = round(float(-0.12 * scale * 600 / 27), 2)
	out["relievers, convention (FanGraphs .470, same scaling)"] = round(float(-0.03 * scale * 600 / 27), 2)
	# sensitivity of the pool rule
	for cut in (50, 100, 250):
		pos_c = x[(x.pa >= 1) & (x.pa_prev < cut) & (x.pa_next < cut) & (x.outs < 30)]
		out[f"position players, pool cut {cut} PA"] = level(pos_c, "raa", "pa", 600, rpw)
	# The rule above looks at next season too, and a bad season costs a fringe player his next
	# job, so it leans low. Looking only backwards leans high (it lets in rookies on the rise).
	# The truth is bracketed by the two.
	pos_b = x[(x.pa >= 1) & (x.pa_prev < 150) & (x.outs < 30)]
	out["position players, pool by the season BEFORE only (upper bracket)"] = level(pos_b, "raa", "pa", 600, rpw)
	pit_b = x[(x.outs >= 1) & (x.outs_prev < 90)]
	out["starters, pool by the season before only (upper bracket)"] = level(pit_b[pit_b.sp_outs >= 0.8 * pit_b.outs], "pit", "outs", 600, rpw)
	out["relievers, pool by the season before only (upper bracket)"] = level(pit_b[pit_b.sp_outs <= 0.2 * pit_b.outs], "pit", "outs", 600, rpw)
	return out


def p7_uncertainty(b: Baselines, ps: pd.DataFrame, j: pd.DataFrame) -> dict:
	"""Standard error of a player-season from resampling his games (analytic form of the
	game bootstrap): sqrt(games) x the game-to-game standard deviation of his credited
	value. This is 'how different could the same player's season have come out', not
	measurement error; fielding is not in it (see the split-half table for fielding)."""
	kappa, phi = load_kappa(), load_phi()
	bat = b.bat[b.bat.season.isin(TEST)]
	pit = b.pit[b.pit.season.isin(TEST)]
	out = {}
	for lam in (0.0, 0.5, 1.0):
		conv_b = (1 - lam) * kappa / bat.season.map(b.rpw) + lam * bat.season.map(b.wpr)
		xb = (bat.bat_ctx_raa + bat.br_raa) * conv_b + lam * bat.clutch_bat
		gb = pd.DataFrame({"season": bat.season, "player": bat.player, "x": xb, "pa": bat.pa}).groupby(["season", "player"]).agg(n=("x", "size"), sd=("x", "std"), pa=("pa", "sum"))
		gb["se"] = gb.sd * np.sqrt(gb.n)
		conv_p = (1 - lam) * kappa / pit.season.map(b.rpw) + lam * pit.season.map(b.wpr)
		xp = (pit.ctx_base_raa + (1 - phi) * pit.pot_raa) * conv_p + lam * pit.clutch_raw_raa
		gp = pd.DataFrame({"season": pit.season, "player": pit.player, "x": xp, "outs": pit.outs, "st": pit.starter}).groupby(["season", "player"]).agg(n=("x", "size"), sd=("x", "std"), outs=("outs", "sum"), st=("st", "mean"))
		gp["se"] = gp.sd * np.sqrt(gp.n)
		out[f"timing weight {lam}"] = {
			"hitters 500+ PA: median SE (wins)": round(float(gb[gb.pa >= 500].se.median()), 2),
			"starters 150+ IP: median SE (wins)": round(float(gp[(gp.outs >= 450) & (gp.st > 0.8)].se.median()), 2),
			"relievers 50+ IP: median SE (wins)": round(float(gp[(gp.outs >= 150) & (gp.st == 0)].se.median()), 2),
		}
	jj = j[j.season.isin(TEST)]
	pos = jj[jj.pa >= 500].dropna(subset=["r_war_pos", "f_war_pos"])
	pit_ = jj[jj.outs >= 450].dropna(subset=["r_war_pit", "f_war_pit"])
	out["between-system disagreement (model uncertainty)"] = {
		"hitters 500+ PA: SD of rWAR - fWAR": round(float((pos.r_war_pos - pos.f_war_pos).std()), 2),
		"starters 150+ IP: SD of rWAR - fWAR": round(float((pit_.r_war_pit - pit_.f_war_pit).std()), 2),
	}
	return out


def p8_statcast() -> pd.DataFrame:
	rows = []
	for kind in ("batter", "pitcher"):
		parts = []
		for f in sorted((DATA / "savant").glob(f"xstats_{kind}_*.csv")):
			parts.append(pd.read_csv(f)[["player_id", "year", "pa", "woba", "est_woba"]])
		if not parts:
			continue
		d = pd.concat(parts)
		d = d[(d.year != 2020)]
		m = d.merge(d.assign(year=d.year - 1), on=["player_id", "year"], suffixes=("", "_next"))
		m = m[(m.pa >= 300) & (m.pa_next >= 300)]
		for label, sel in (("train 2016-2018 -> next", m.year <= 2018), ("test 2021-2024 -> next", m.year >= 2021)):
			g = m[sel]
			if len(g) < 30:
				continue
			gtrain = m[m.year <= 2018]
			X = np.column_stack([np.ones(len(gtrain)), gtrain.woba, gtrain.est_woba])
			beta, *_ = np.linalg.lstsq(X, gtrain.woba_next.to_numpy(), rcond=None)
			blend = beta[0] + beta[1] * g.woba + beta[2] * g.est_woba
			rows.append({"who": kind + "s, 300+ PA both seasons", "seasons": label, "n": len(g),
				"r_wOBA_to_next_wOBA": round(float(np.corrcoef(g.woba, g.woba_next)[0, 1]), 3), "r_xwOBA_to_next_wOBA": round(float(np.corrcoef(g.est_woba, g.woba_next)[0, 1]), 3),
				"r_blend_to_next_wOBA": round(float(np.corrcoef(blend, g.woba_next)[0, 1]), 3), "blend_weight_wOBA": round(float(beta[1]), 2), "blend_weight_xwOBA": round(float(beta[2]), 2),
				"r_xwOBA_to_same_season_wOBA": round(float(np.corrcoef(g.est_woba, g.woba)[0, 1]), 3)})
	return pd.DataFrame(rows)


def main() -> None:
	b = Baselines()
	ps = build(b)
	j = joined(ps)
	pd.set_option("display.width", 250)
	import sys
	if len(sys.argv) > 1 and sys.argv[1] == "quick":
		t = p5_defence_adjustment(b, ps); t.to_csv(RES / "p5_defence_adjustment.csv", index=False); print("\nP5\n", t.to_string())
		r = p6_replacement(b, ps); (RES / "p6_replacement.json").write_text(json.dumps(r, indent="\t") + "\n"); print("\nP6\n", json.dumps(r, indent=1))
		return
	t = p1_split_half(b); t.to_csv(RES / "p1_split_half.csv", index=False); print("\nP1\n", t.to_string())
	t = p2_year_to_year(ps); t.to_csv(RES / "p2_year_to_year.csv", index=False); print("\nP2\n", t.to_string())
	t = p3_agreement(j); t.to_csv(RES / "p3_agreement.csv", index=False); print("\nP3\n", t.to_string())
	r = p4_fielding(b, ps, j); (RES / "p4_fielding.json").write_text(json.dumps(r, indent="\t") + "\n"); print("\nP4\n", json.dumps(r, indent=1))
	t = p5_defence_adjustment(b, ps); t.to_csv(RES / "p5_defence_adjustment.csv", index=False); print("\nP5\n", t.to_string())
	r = p6_replacement(b, ps); (RES / "p6_replacement.json").write_text(json.dumps(r, indent="\t") + "\n"); print("\nP6\n", json.dumps(r, indent=1))
	r = p7_uncertainty(b, ps, j); (RES / "p7_uncertainty.json").write_text(json.dumps(r, indent="\t") + "\n"); print("\nP7\n", json.dumps(r, indent=1))
	t = p8_statcast(); t.to_csv(RES / "p8_statcast.csv", index=False); print("\nP8\n", t.to_string())


if __name__ == "__main__":
	main()
