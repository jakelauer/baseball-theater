"""Sensitivity analyses and the team ledger.

S1  The fielders' share PHI: team totals do not depend on it at all (it only moves credit
    between a team's pitchers and its fielders), so the question is whether any value
    predicts better. Next-season team wins and pitcher season-to-season correlation by PHI.
S2  KAPPA (the runs-to-wins scale): fitted on different training windows, and the
    held-out team error with and without it.
S3  The position-player share of replacement wins (57% by joint convention; Baseball-
    Reference's own split is 59%).
Ledger: for one season, how each team's real wins break down into replacement wins,
    context-neutral player value, base-out context, timing, and what is left.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import assemble
from assemble import DATA, RES, Baselines, build, team_table
from evaluate_team import REP, TEST, TRAIN_END, project_team

TRAIN = list(range(2001, TRAIN_END + 1))
TEST2 = [y for y in TEST if y >= 2016]


def next_season_rmse(ps: pd.DataFrame, teams: pd.DataFrame, wpos: str, wpit: str, kb: float, kp: float) -> float:
	ours = ps.rename(columns={"player": "pid"})
	tt = teams.set_index(["season", "team"])
	actual = tt.w * 162 / tt.g
	pos = project_team(ours, wpos, "pa", kb).reindex(actual.index)
	pit = project_team(ours, wpit, "outs", kp).reindex(actual.index)
	X = np.column_stack([np.ones(len(actual)), pos, pit])
	season = actual.index.get_level_values("season")
	ok = season.isin(TRAIN) & ~np.isnan(X).any(axis=1)
	beta, *_ = np.linalg.lstsq(X[ok], actual.to_numpy()[ok], rcond=None)
	e = (X @ beta - actual.to_numpy())[season.isin(TEST2)]
	return float(np.sqrt(np.nanmean(e ** 2)))


def pitcher_yoy(ps: pd.DataFrame, col: str) -> float:
	py = ps.groupby(["player", "season"])[[col, "outs"]].sum().reset_index()
	py = py[py.outs >= 360]
	py["rate"] = py[col] / py.outs
	m = py.merge(py.assign(season=py.season - 1), on=["player", "season"], suffixes=("", "_next"))
	m = m[m.season.isin(TEST) & (m.season + 1).isin(TEST)]
	return float(np.corrcoef(m.rate, m.rate_next)[0, 1])


def main() -> None:
	b = Baselines()
	teams = team_table(b)
	settings = json.loads((RES / "t2_settings.json").read_text())["ballast"]["ours: context (RE24)"]
	kb, kp = settings["ballast_pa"], settings["ballast_outs"]
	out: dict = {}

	rows = []
	for phi in (0.0, 0.25, assemble.load_phi(), 0.75, 1.0):
		ps = build(b, phi=phi)
		fl = ps[ps.fld_outs >= 2700]
		rows.append({"phi": phi, "next_season_team_wins_rmse": round(next_season_rmse(ps, teams, "war_pos_ctx", "war_pit_ctx", kb, kp), 3),
			"pitcher_year_to_year_r": round(pitcher_yoy(ps, "war_pit_ctx"), 3), "sd_fielding_runs_regulars": round(float(fl.fld_ctx.std()), 1), "sd_pitcher_war_120ip": round(float(ps[ps.outs >= 360].war_pit_ctx.std()), 2)})
	pd.DataFrame(rows).to_csv(RES / "s1_phi_sensitivity.csv", index=False)
	print(pd.DataFrame(rows).to_string())

	ps1 = build(b, kappa=1.0)
	t = teams.merge(ps1.groupby(["season", "team"])[["waa_pos_ctx", "waa_pit_ctx"]].sum().sum(axis=1).rename("waa").reset_index(), on=["season", "team"])
	y = t.w - t.g / 2

	def fit(mask: pd.Series) -> float:
		return float((t.waa[mask] * y[mask]).sum() / (t.waa[mask] ** 2).sum())

	test = t.season.isin(TEST)
	kap = {"1998-2014 (used)": fit(t.season <= 2014), "1998-2006": fit(t.season <= 2006), "2007-2014": fit((t.season >= 2007) & (t.season <= 2014)), "2015-2025 (held out, for comparison only)": fit(t.season >= 2015)}
	err = lambda k: float(np.sqrt((((k * t.waa[test] + t.g[test] / 2 - t.w[test]) * 162 / t.g[test]) ** 2).mean()))
	out["kappa_by_training_window"] = {k: round(v, 4) for k, v in kap.items()}
	out["held_out_team_rmse_context_war"] = {"kappa = 1 (plain PythagenPat runs per win)": round(err(1.0), 2), "kappa fitted 1998-2014": round(err(kap["1998-2014 (used)"]), 2),
		"kappa fitted 1998-2006": round(err(kap["1998-2006"]), 2), "kappa fitted 2007-2014": round(err(kap["2007-2014"]), 2)}

	base_share = assemble.REP_SHARE_POS
	res = {}
	for share in (0.55, 0.57, 0.59, 0.62):
		assemble.REP_SHARE_POS = share
		ps = build(b)
		res[str(share)] = round(next_season_rmse(ps, teams, "war_pos_ctx", "war_pit_ctx", kb, kp), 3)
	assemble.REP_SHARE_POS = base_share
	out["next_season_rmse_by_position_player_share_of_replacement_wins"] = res
	(RES / "s2_s3_sensitivity.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))

	# Ledger for the most recent season with all three systems.
	tw = pd.read_csv(DATA / "team_season_war.csv")
	for season in (2023, 2025):
		d = tw[tw.season == season].copy()
		d["replacement"] = (0.5 - REP) * d.g
		led = pd.DataFrame({
			"team": d.team, "wins": d.w, "replacement_wins": d.replacement.round(1), "neutral_player_value": d.war_neutral.round(1),
			"plus_balls_in_play_and_base_out_context": (d.war_ctx - d.war_neutral).round(1), "plus_timing": (d.war_t100 - d.war_ctx).round(1),
			"unexplained": (d.w - d.replacement - d.war_t100).round(1), "rWAR_total": d.rWAR.round(1), "fWAR_total": d.fWAR.round(1),
			"rWAR_miss": (d.replacement + d.rWAR - d.w).round(1), "fWAR_miss": (d.replacement + d.fWAR - d.w).round(1), "ours_half_timing_miss": (d.replacement + d.war_t50 - d.w).round(1),
		}).sort_values("wins", ascending=False)
		if season != 2023:  # one season is shown beside the published systems as an illustration; others carry only our columns
			led = led.drop(columns=["rWAR_total", "fWAR_total", "rWAR_miss", "fWAR_miss"])
		led.to_csv(RES / f"team_ledger_{season}.csv", index=False)
		if season == 2023:
			print(led.to_string())
	# How big is each rung of the ladder, across held-out team-seasons (wins per 162)?
	d = tw[tw.season.isin(TEST)]
	out["ledger_sd_wins_per_team_season_2015_2023"] = {
		"neutral player value (vs league mean)": round(float(d.war_neutral.std()), 2), "balls in play + base-out context": round(float((d.war_ctx - d.war_neutral).std()), 2),
		"timing": round(float((d.war_t100 - d.war_ctx).std()), 2), "unexplained": round(float((d.w - (0.5 - REP) * d.g - d.war_t100).std()), 2), "actual wins": round(float(d.w.std()), 2)}
	(RES / "s2_s3_sensitivity.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out["ledger_sd_wins_per_team_season_2015_2023"], indent=1))

	# A sample leaderboard with all three systems and the game-bootstrap standard error.
	import sources
	ps = build(b)
	reg = sources.register().set_index("key_retro").key_bbref
	o = ps[ps.season == 2023].assign(pid=lambda x: x.player.map(reg))
	o = o.groupby("pid")[["pa", "outs", "war_neutral", "war_ctx", "war_t50", "war_t100"]].sum().reset_index()
	r = sources.rwar(); r = r[r.season == 2023].groupby("pid")[["war_pos", "war_pit"]].sum().sum(axis=1).rename("rWAR")
	f = sources.fwar(); f = f[f.season == 2023].groupby("pid")[["war_pos", "war_pit"]].sum().sum(axis=1).rename("fWAR")
	o = o.join(r, on="pid").join(f, on="pid").sort_values("war_t50", ascending=False).head(25)
	o["ip"] = (o.outs / 3).round(0)
	o[["pid", "pa", "ip", "rWAR", "fWAR", "war_neutral", "war_ctx", "war_t50", "war_t100"]].round(1).to_csv(RES / "sample_leaderboard_2023.csv", index=False)
	print(o[["pid", "pa", "ip", "rWAR", "fWAR", "war_neutral", "war_ctx", "war_t50", "war_t100"]].round(1).to_string())


if __name__ == "__main__":
	main()
