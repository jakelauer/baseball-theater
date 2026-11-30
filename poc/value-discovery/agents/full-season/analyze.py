"""Stage 2 of the full-season team-accounting test: every table in RESULT.md.

Reads scratch/team.parquet (build.py) and writes only aggregate error metrics to results/.
No per-player or per-team published WAR value is written anywhere.

Predicted wins for a team-season = replacement-team wins + the WAR its players earned in
its own games (stint rows summed), per 162 games. Fit seasons 1998-2014, test seasons
2015-2025 without 2020. Run from the worktree root:
  python3 -I poc/value-discovery/agents/full-season/analyze.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RES = HERE / "results"
RES.mkdir(exist_ok=True)
RNG = np.random.default_rng(20261130)
NBOOT = 2000
REPW = 0.5 - 1000 / 4860  # replacement team's win share (.2942); both sites use .294
KAPPA = json.loads((HERE.parents[3] / "poc" / "war" / "results" / "kappa.json").read_text())["kappa"]
FRANCHISE = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}

OURS = "Ours, sequencing-neutral, park+schedule"
SYSTEMS = {  # name -> (WAR columns to sum, games column, last season available)
	OURS: (["war_seq_sa"], "g", 2025),
	"Ours, sequencing-neutral, park only": (["war_seq_ns"], "g", 2025),
	"Ours, RE24 (base-out context), park+schedule": (["war_ctx_sa"], "g", 2025),
	"Replica of FanGraphs' design, park+schedule": (["war_fip_sa"], "g", 2025),
	"Replica of Baseball-Reference's design, park+schedule": (["war_ra_sa"], "g", 2025),
	"`war_neutral` column of player_season (FanGraphs-design replica on our win scale, park only)": (["war_neutral_ns"], "g", 2025),
	"Baseball-Reference, published, per stint": (["rb_WAR", "rp_WAR"], "g_site", 2025),
	"DIAGNOSTIC, our edit, not a published number: Baseball-Reference minus its AL/NL replacement difference": (["rb_WAR", "rp_WAR"], "g_site", 2025),
	"FanGraphs, second-hand: pitching direct, position players reconstructed": (["f_pos", "f_pit"], "g_site", 2023),
	"FanGraphs pitching direct + two-site average for position players (no reconstruction)": (["f_avgpos", "f_pit"], "g_site", 2023),
}
BR = "Baseball-Reference, published, per stint"
BR_EDIT = "DIAGNOSTIC, our edit, not a published number: Baseball-Reference minus its AL/NL replacement difference"
AL = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"}
FG = "FanGraphs, second-hand: pitching direct, position players reconstructed"
TARGETS = {"neutral": "Neutral expected wins (BaseRuns, park and schedule removed)", "bsr": "Raw BaseRuns wins", "pyth": "PythagenPat on real runs", "third": "Third-order style"}


def pyth(rs, ra, g):
	"""PythagenPat expected wins per 162 games."""
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


def rmse(x) -> float:
	return float(np.sqrt(np.mean(np.asarray(x) ** 2)))


def load() -> pd.DataFrame:
	t = pd.read_parquet(HERE / "scratch" / "team.parquet")
	tt = pd.read_parquet(WAR / "team_targets.parquet")[["season", "team", "w_third", "w_bsr"]]
	t = t.merge(tt, on=["season", "team"])
	t["real"] = 162 * t.w / t.g
	t["pyth"] = pyth(t.rs, t.ra, t.g)
	t["bsr"] = pyth(t.B_rs, t.B_ra, t.g)
	t["park_only"] = pyth(t.B_rs - t.park_b, t.B_ra - t.park_p, t.g)
	t["N_rs"], t["N_ra"] = t.B_rs - t.park_b + t.sched_b, t.B_ra - t.park_p - t.sched_p
	t["neutral"] = pyth(t.N_rs, t.N_ra, t.g)
	t["third"] = t.w_third * 162 / t.g
	t["bsr_file"] = t.w_bsr * 162 / t.g
	for name, (cols, g, _last) in SYSTEMS.items():
		t[name] = REPW * 162 + t[cols].sum(axis=1, skipna=False) * 162 / t[g]
	t["fr"] = t.team.map(FRANCHISE).fillna(t.team)
	t["al"] = t.team.isin(AL) | ((t.team == "HOU") & (t.season >= 2013))
	# B-R sets replacement level by league. Its team replacement wins, beyond the flat share, split into the league-season mean and the rest.
	t["br_rep"] = (t.rb_WAR_rep + t.rp_WAR_rep - (0.5 - REPW) * t.g_site) * 162 / t.g_site
	t["br_rep_league"] = t.groupby(["season", "al"]).br_rep.transform("mean")
	t[BR_EDIT] = t[BR] - t.br_rep_league
	return t


def eras(t: pd.DataFrame) -> dict[str, np.ndarray]:
	s = t.season
	return {"fit 1998-2014": (s <= 2014).to_numpy(), "test 2015-2025 (no 2020)": ((s >= 2015) & (s != 2020)).to_numpy(),
		"test 2015-2023 (no 2020)": ((s >= 2015) & (s != 2020) & (s <= 2023)).to_numpy(), "2020 only (60 games)": (s == 2020).to_numpy(),
		"all 1998-2025 (no 2020)": (s != 2020).to_numpy()}


def boot_diff(e1: np.ndarray, e2: np.ndarray) -> str:
	"""RMSE(e1) - RMSE(e2) with a 95% paired bootstrap interval over team-seasons."""
	idx = RNG.integers(0, len(e1), (NBOOT, len(e1)))
	d = np.sqrt((e1[idx] ** 2).mean(axis=1)) - np.sqrt((e2[idx] ** 2).mean(axis=1))
	return f"{rmse(e1) - rmse(e2):+.2f} ({np.percentile(d, 2.5):+.2f}, {np.percentile(d, 97.5):+.2f})"


def table_rmse(t: pd.DataFrame) -> pd.DataFrame:
	"""T1: typical miss per team-season against each expected-wins target, published scale and calibrated."""
	E = eras(t)
	fit = E["fit 1998-2014"]
	rows = []
	for tk, tl in TARGETS.items():
		y = t[tk].to_numpy()
		errs = {}
		for name in SYSTEMS:
			p = t[name].to_numpy()
			b1, b0 = np.polyfit(p[fit], y[fit], 1)
			errs[name] = (p - y, b0 + b1 * p - y, b0, b1)
		for era in ("test 2015-2025 (no 2020)", "test 2015-2023 (no 2020)", "fit 1998-2014", "2020 only (60 games)"):
			m = E[era]
			for name, (_c, _g, last) in SYSTEMS.items():
				if np.isnan(errs[name][0][m]).any():
					continue
				raw, cal, b0, b1 = errs[name]
				row = {"target": tl, "seasons": era, "system": name, "team_seasons": int(m.sum()), "rmse_published_scale": round(rmse(raw[m]), 2), "mean_error": round(float(raw[m].mean()), 2),
					"sd_error": round(float(raw[m].std()), 2), "rmse_calibrated": round(rmse(cal[m]), 2), "fitted_intercept": round(float(b0), 2), "fitted_slope": round(float(b1), 3)}
				if name != OURS:
					row["published_minus_ours"] = boot_diff(raw[m], errs[OURS][0][m])
					row["calibrated_minus_ours"] = boot_diff(cal[m], errs[OURS][1][m])
				rows.append(row)
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t1_rmse_vs_expected_wins.csv", index=False)
	return tab


def decompose(t: pd.DataFrame) -> pd.DataFrame:
	"""T2: where each system's team-total error against the neutral target comes from.

	A chain of predictions in which one thing changes at a time; the steps add up exactly to
	(system's wins - neutral expected wins). One ordering of the steps; with another the
	sizes would shift a little. Wins per 162.
	"""
	g, rpw = t.g, t.rpw
	Lg = g * t.rpg / 2
	rinn = t.groupby("season").rs.transform("sum") / (t.groupby("season").outs_def.transform("sum") / 3)
	ib, idf = t.outs_bat / 3 * rinn, t.outs_def / 3 * rinn  # league-average runs in the innings the team batted / fielded
	T = t.neutral
	out = {}

	def ours(name: str, tag: str, off: str, deff: list[str], cons: list[str], conv: float, seq_split: bool) -> None:
		c = lambda x: t[f"{x}_{tag}"]
		o, d, dc = c(off), sum(c(x) for x in deff), sum(c(x) for x in cons)
		P0 = t[name]
		rep = (c("rep_pos") + c("rep_pit") - (0.5 - REPW) * g) * 162 / g
		pos = conv * c("posadj") / rpw * 162 / g
		P1 = P0 - rep - pos
		P2 = pyth(Lg + o, Lg - d, g)
		P3 = pyth(Lg + o, Lg - dc, g)
		P4 = pyth(ib + o, idf - dc, g)
		sb, sp = (t.sched_b, t.sched_p) if tag == "ns" else (0.0, 0.0)
		P5 = pyth(ib + o + sb, idf - dc - sp, g)
		steps = {"(d) replacement shares uneven across teams": rep, "(d) positional adjustment not summing to zero in the team": pos, "(c) runs-to-wins conversion": P1 - P2,
			"(b) leak: credited defence runs that match no team total": P2 - P3, "(d) innings baseline (good home teams bat fewer innings)": P3 - P4, "(e) park": 0 * P0, "(f) schedule (missing or different)": P4 - P5}
		if seq_split:
			P5r = pyth(t.rs - t.park_b + t.sched_b, t.ra - t.park_p - t.sched_p, g)
			steps["(a) counting: RE24 total vs real runs (baselines, pitchers batting)"] = P5 - P5r
			steps["(a) counting: sequencing (real runs vs BaseRuns), both sides"] = P5r - T
		else:
			P5n = pyth(ib + o + sb - c("br_raa"), idf - dc - sp, g)
			steps["(a) counting: own baserunning credited, absent from BaseRuns"] = P5 - P5n
			steps["(a) counting: rest (event values vs BaseRuns; errors, double plays, steals allowed)"] = P5n - T
		out[name] = (steps, P0 - T)

	ours(OURS, "sa", "off_lw", ["fld_seq", "pit_seq"], ["lw_def_raa", "cat_raa"], KAPPA, False)
	ours("Ours, sequencing-neutral, park only", "ns", "off_lw", ["fld_seq", "pit_seq"], ["lw_def_raa", "cat_raa"], KAPPA, False)
	ours("Ours, RE24 (base-out context), park+schedule", "sa", "off_ctx", ["fld_ctx", "pit_ctx"], ["ctx_base_raa", "pot_raa", "cat_raa"], KAPPA, True)
	ours("Replica of FanGraphs' design, park+schedule", "sa", "off_lw", ["fld_full", "pit_fip"], ["lw_def_raa", "cat_raa"], 1.0, False)
	# the B-R design keeps defensive sequencing: its conserving total is the RE24 defence
	name = "Replica of Baseball-Reference's design, park+schedule"
	c = lambda x: t[f"{x}_sa"]
	o, d = c("off_lw"), c("fld_full") + c("pit_ra")
	rep = (c("rep_pos") + c("rep_pit") - (0.5 - REPW) * g) * 162 / g
	pos = c("posadj") / rpw * 162 / g
	P1 = t[name] - rep - pos
	P2 = pyth(Lg + o, Lg - d, g)
	P4 = pyth(ib + o, idf - d, g)
	dseq = c("lw_def_raa") + c("cat_raa")  # the same defence at average event values (pitchers judged against the same batter mix, so the swap is clean)
	P5 = pyth(ib + o, idf - dseq, g)
	P6 = pyth(ib + o - c("br_raa"), idf - dseq, g)
	out[name] = ({"(d) replacement shares uneven across teams": rep, "(d) positional adjustment not summing to zero in the team": pos, "(c) runs-to-wins conversion": P1 - P2,
		"(b) leak: credited defence runs that match no team total": 0 * P1, "(d) innings baseline (good home teams bat fewer innings)": P2 - P4, "(e) park": 0 * P1, "(f) schedule (missing or different)": 0 * P1,
		"(a) counting: sequencing (real runs vs BaseRuns), defence only": P4 - P5,
		"(a) counting: own baserunning credited, absent from BaseRuns": P5 - P6,
		"(a) counting: rest (event values vs BaseRuns; errors, double plays, steals allowed)": P6 - t.neutral}, t[name] - T)

	# --- published Baseball-Reference, from the sub-totals in its own files
	G = t.g_site
	LgS = G * t.rpg / 2
	P0 = t[BR]
	rep = (t.rb_WAR_rep + t.rp_WAR_rep - (0.5 - REPW) * G) * 162 / G
	adj = t.rp_WAA_adj * 162 / G
	P1 = 81 + (t.rb_WAA + t.rp_WAA) * 162 / G
	off = t.rb_runs_bat + t.rb_runs_br + t.rb_runs_dp + t.rb_runs_position_p
	dfn = t.rp_runs_above_avg + t.rb_field_eff
	dcons = t.rp_runs_above_avg + t.rp_xRA_def_pitcher
	P1b = pyth(LgS + off + t.rb_runs_position, LgS - dfn, G)
	P2 = pyth(LgS + off, LgS - dfn, G)
	P3 = pyth(LgS + off, LgS - dcons, G)
	P4 = pyth(LgS + off, LgS - dcons - (t.ra - t.B_ra), G)  # same, with the runs really allowed swapped for BaseRuns allowed
	out[BR] = ({"(d) replacement level set by league (AL vs NL)": t.br_rep_league, "(d) replacement shares uneven across teams": rep - t.br_rep_league, "(d) league constant added to pitchers (WAA_adj)": adj, "rounding in the published file (WAR vs its own parts)": P0 - P1 - rep - adj, "(d) positional adjustment not summing to zero in the team": P1b - P2,
		"(c) runs-to-wins conversion": P1 - P1b, "(b) leak: credited defence runs that match no team total": P2 - P3,
		"(a) counting: sequencing (real runs vs BaseRuns), defence only": P3 - P4,
		"(a,d,e,f) everything else: its batting runs vs BaseRuns, its park and opponent factors vs ours, innings baseline, tiebreak games": P4 - T}, P0 - T)

	E = eras(t)
	rows = []
	for name, (steps, total) in out.items():
		chk = float((sum(steps.values()) - total).abs().max())
		assert chk < 1e-8, (name, chk)
		for era in ("all 1998-2025 (no 2020)", "test 2015-2025 (no 2020)"):
			m = E[era]
			tot = total[m]
			rows.append({"system": name, "seasons": era, "step": "TOTAL: system wins minus neutral expected wins", "mean": round(float(tot.mean()), 2), "sd": round(float(tot.std()), 2), "rms": round(rmse(tot), 2), "share_of_error_variance": 1.0})
			for k, v in steps.items():
				v = v[m]
				rows.append({"system": name, "seasons": era, "step": k, "mean": round(float(v.mean()), 2), "sd": round(float(v.std()), 2), "rms": round(rmse(v), 2),
					"share_of_error_variance": round(float(np.cov(v, tot)[0, 1] / tot.var()), 3), "rmse_if_this_step_alone_were_zero": round(rmse(tot - v), 2)})
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t2_error_decomposition.csv", index=False)
	# where does the over-spread of our totals come from? slope of the target on each stage of our chain
	c = lambda x: t[f"{x}_sa"]
	o, dc = c("off_lw"), c("lw_def_raa") + c("cat_raa")
	rep = (c("rep_pos") + c("rep_pit") - (0.5 - REPW) * g) * 162 / g
	stages = {"as built": t[OURS], "flat replacement share for every team": t[OURS] - rep, "and PythagenPat instead of a linear runs-to-wins rate": pyth(Lg + o, Lg - dc, g),
		"and league-average runs for the innings really batted and fielded": pyth(ib + o, idf - dc, g), "and no baserunning credit": pyth(ib + o - c("br_raa"), idf - dc, g)}
	sp = {}
	for era in ("fit 1998-2014", "test 2015-2025 (no 2020)"):
		m = E[era]
		sp[era] = {k: {"sd_predicted": round(float(v[m].std()), 2), "slope_neutral_target_on_it": round(float(np.polyfit(v[m], T[m], 1)[0]), 3), "slope_real_wins_on_it": round(float(np.polyfit(v[m], t.real[m], 1)[0]), 3),
			"rmse_vs_neutral": round(rmse((v - T)[m]), 2)} for k, v in stages.items()}
		sp[era]["sd of the neutral target / of real wins"] = [round(float(T[m].std()), 2), round(float(t.real[m].std()), 2)]
	(RES / "t6_spread_of_our_totals.json").write_text(json.dumps(sp, indent="\t") + "\n")
	print(json.dumps(sp, indent=1))
	# AL minus NL mean error by era, every system
	lg = []
	for name, (_c, _g, last) in SYSTEMS.items():
		for lab, mm in (("1998-2012", t.season <= 2012), ("2013-2019", (t.season >= 2013) & (t.season <= 2019)), ("2021-2025", (t.season >= 2021) & (t.season <= last))):
			if mm.sum() == 0:
				continue
			e = (t[name] - T)[mm]
			lg.append({"system": name, "seasons": lab, "AL_minus_NL_mean_error_vs_neutral": round(float(e[t.al[mm]].mean() - e[~t.al[mm]].mean()), 2), "AL_minus_NL_mean_error_vs_real_wins": round(float((t[name] - t.real)[mm][t.al[mm]].mean() - (t[name] - t.real)[mm][~t.al[mm]].mean()), 2)})
	lg = pd.DataFrame(lg)
	lg.to_csv(RES / "t7_league_gap.csv", index=False)
	print(lg.to_string(index=False))
	return tab


def leaks(t: pd.DataFrame) -> dict:
	"""Leak sizes in runs per team-season (credited defence runs minus the team quantity they should sum to)."""
	m = (t.season != 2020).to_numpy()
	sd = lambda x: [round(float(x[m].mean()), 2), round(float(x[m].std()), 2)]
	c = lambda x: t[f"{x}_sa"]
	br_eff = t.rb_field_eff - t.rp_xRA_def_pitcher
	br_fld = t.rb_runs_field - t.rp_xRA_def_pitcher
	out = {
		"units": "runs per team-season, [mean, sd], 1998-2025 without 2020",
		"ours sequencing-neutral: fielders + pitchers + catchers minus the team's defensive event value": sd(c("fld_seq") + c("pit_seq") - c("lw_def_raa") - c("cat_raa")),
		"ours RE24: same against the team's RE24 defence": sd(c("fld_ctx") + c("pit_ctx") - c("ctx_base_raa") - c("pot_raa") - c("cat_raa")),
		"replica of B-R's design: same against the team's RE24 defence": sd(c("fld_full") + c("pit_ra") - c("ctx_base_raa") - c("pot_raa") - c("cat_raa")),
		"replica of FanGraphs' design: FIP + fielding rating minus the team's defensive event value": sd(c("fld_full") + c("pit_fip") - c("lw_def_raa") - c("cat_raa")),
		"B-R published: fielding runs inside WAR (all fielding columns) minus defence removed from pitchers": sd(br_eff),
		"B-R published: the runs_field column alone minus defence removed from pitchers": sd(br_fld),
		"B-R published, 2003-2025: all fielding columns / runs_field alone (sd)": [round(float(br_eff[m & (t.season >= 2003)].std()), 2), round(float(br_fld[m & (t.season >= 2003)].std()), 2)],
		"B-R published, by era, all fielding columns [mean, sd]": {"1998-2012": [round(float(br_eff[(t.season <= 2012)].mean()), 2), round(float(br_eff[(t.season <= 2012)].std()), 2)],
			"2013-2025 no 2020": [round(float(br_eff[m & (t.season >= 2013)].mean()), 2), round(float(br_eff[m & (t.season >= 2013)].std()), 2)]},
		"B-R published: correlation of fielding given with defence removed": round(float(np.corrcoef(t.rb_field_eff[m], t.rp_xRA_def_pitcher[m])[0, 1]), 3),
		"FanGraphs published": "not measurable: the second-hand file has no FanGraphs run sub-totals",
		"side facts (sd, runs per team-season)": {"park term, batting side": round(float(t.park_b[m].std()), 1), "park term, pitching side": round(float(t.park_p[m].std()), 1), "park, net effect on run differential": round(float((t.park_b - t.park_p)[m].std()), 1),
			"schedule, net effect on run differential": round(float((t.sched_b + t.sched_p)[m].std()), 1), "offensive sequencing (real runs - BaseRuns)": round(float((t.rs - t.B_rs)[m].std()), 1),
			"defensive sequencing": round(float((t.B_ra - t.ra)[m].std()), 1), "sequencing, net": round(float(((t.rs - t.ra) - (t.B_rs - t.B_ra))[m].std()), 1),
			"team baserunning credit (ours)": round(float(c("br_raa")[m].std()), 1), "team ball-in-play result beyond batted-ball type (ours)": round(float(t.t_res_sa[m].std()), 1),
			"B-R pitcher park runs vs our pitching park term: correlation, slope": [round(float(np.corrcoef(t.rp_park_runs[m], t.park_p[m])[0, 1]), 3), round(float(np.polyfit(t.park_p[m], t.rp_park_runs[m], 1)[0]), 2)]},
	}
	lgrate = t.groupby("season").rp_RA.transform("sum") / t.groupby("season").rp_IPouts.transform("sum")
	opp = t.rp_xRA - lgrate * t.rp_IPouts
	lgm = opp - opp.groupby([t.season, t.team.isin(["ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"]) | ((t.team == "HOU") & (t.season >= 2013))]).transform("mean")
	out["side facts (sd, runs per team-season)"]["B-R opponent adjustment for pitchers (within league) vs our pitching schedule term: sd, sd, correlation"] = [round(float(lgm[m].std()), 1), round(float(t.sched_p[m].std()), 1), round(float(np.corrcoef(lgm[m], t.sched_p[m])[0, 1]), 3)]
	return out


def regress(t: pd.DataFrame) -> pd.DataFrame:
	"""T3: the same test for every system, published ones included, with no sub-totals needed.

	Regress each system's error against the neutral target, in runs, on things the neutral
	target leaves out (sequencing, park, schedule) or contains (ball-in-play results, the
	innings a team really batted). The slopes say what each system counts at team level.
	"""
	rinn = t.groupby("season").rs.transform("sum") / (t.groupby("season").outs_def.transform("sum") / 3)
	X = pd.DataFrame({"offensive sequencing (real runs scored - BaseRuns)": t.rs - t.B_rs, "defensive sequencing (BaseRuns allowed - real)": t.B_ra - t.ra,
		"ball-in-play results beyond batted-ball type (defence)": t.t_res_sa, "fielding rating without locations (ours, team sum)": t.t_tz_sa,
		"schedule term (net)": t.sched_b + t.sched_p, "park term (net)": t.park_b - t.park_p, "park term (average of batting and pitching sides)": (t.park_b + t.park_p) / 2, "extra innings batted vs fielded (runs)": (t.outs_bat - t.outs_def) / 3 * rinn,
		"team baserunning credit (ours)": t.br_raa_sa})
	rows = []
	for name, (_c, _g, last) in SYSTEMS.items():
		m = ((t.season != 2020) & (t.season <= last)).to_numpy()
		y = ((t[name] - t.neutral) * t.rpw).to_numpy()[m]
		A = np.column_stack([np.ones(m.sum()), X.to_numpy()[m]])
		beta = np.linalg.lstsq(A, y, rcond=None)[0]
		idx = RNG.integers(0, len(y), (1000, len(y)))
		bs = np.array([np.linalg.lstsq(A[i], y[i], rcond=None)[0] for i in idx])
		res = y - A @ beta
		row = {"system": name, "team_seasons": int(m.sum()), "sd_error_runs": round(float(y.std()), 1), "sd_unexplained_runs": round(float(res.std()), 1)}
		for j, k in enumerate(X.columns, start=1):
			row[k] = f"{beta[j]:+.2f} ({np.percentile(bs[:, j], 2.5):+.2f}, {np.percentile(bs[:, j], 97.5):+.2f})"
		rows.append(row)
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t3_what_each_system_counts.csv", index=False)
	return tab


def real_wins(t: pd.DataFrame) -> pd.DataFrame:
	"""T4: real wins, pooled only. Binned calibration of predicted wins, single seasons."""
	E = eras(t)
	preds = {**{k: k for k in SYSTEMS}, **{f"TARGET ITSELF: {v}": k for k, v in TARGETS.items()}}
	rows = []
	for era in ("test 2015-2025 (no 2020)", "test 2015-2023 (no 2020)", "all 1998-2025 (no 2020)", "fit 1998-2014"):
		m0 = E[era]
		for label, col in preds.items():
			m = m0 & t[col].notna().to_numpy()
			if m.sum() < m0.sum():
				if era != "all 1998-2025 (no 2020)":
					continue
				m = m & (t.season <= 2023).to_numpy()
			p, y = t[col].to_numpy()[m], t.real.to_numpy()[m]
			slope = np.polyfit(p, y, 1)[0]
			idx = RNG.integers(0, len(p), (NBOOT, len(p)))
			bs = [np.polyfit(p[i], y[i], 1)[0] for i in idx]
			bins = pd.qcut(pd.Series(p), 10, labels=False).to_numpy()
			gap = pd.Series(p - y).groupby(bins).mean()
			rows.append({"seasons": era if m.sum() == m0.sum() else "all 1998-2023 (no 2020)", "predictor": label, "team_seasons": int(m.sum()), "slope_real_on_predicted": round(float(slope), 3),
				"slope_lo": round(float(np.percentile(bs, 2.5)), 3), "slope_hi": round(float(np.percentile(bs, 97.5)), 3), "bin_mean_error_wins": round(rmse(gap), 2), "top_bin_gap": round(float(gap.iloc[-1]), 2),
				"bottom_bin_gap": round(float(gap.iloc[0]), 2), "sd_predicted": round(float(p.std()), 2), "sd_real": round(float(y.std()), 2), "pooled_rmse_vs_real_wins": round(rmse(p - y), 2)})
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t4_real_wins_pooled_calibration.csv", index=False)
	return tab


def windows(t: pd.DataFrame) -> pd.DataFrame:
	"""T5: real wins over 1-, 3- and 5-year franchise windows (non-overlapping, 2020 skipped), with the noise floor."""
	W = {1: {"fit": [[s] for s in range(1998, 2015)], "test": [[s] for s in range(2015, 2026) if s != 2020]},
		3: {"fit": [[1998, 1999, 2000], [2001, 2002, 2003], [2004, 2005, 2006], [2007, 2008, 2009], [2010, 2011, 2012]], "test": [[2015, 2016, 2017], [2018, 2019, 2021], [2022, 2023, 2024]]},
		5: {"fit": [[1998, 1999, 2000, 2001, 2002], [2003, 2004, 2005, 2006, 2007], [2008, 2009, 2010, 2011, 2012]], "test": [[2015, 2016, 2017, 2018, 2019], [2021, 2022, 2023, 2024, 2025]]}}
	preds = {**{k: k for k in SYSTEMS}, **{f"TARGET ITSELF: {v}": k for k, v in TARGETS.items()}}
	cols = list(dict.fromkeys(preds.values())) + ["real"]
	rows = []
	for k, sets in W.items():
		agg = {}
		for part, wins in sets.items():
			frames = []
			for i, ws in enumerate(wins):
				d = t[t.season.isin(ws)].groupby("fr")[cols].mean()  # NaN if any season is missing a system
				d["n"] = t[t.season.isin(ws)].groupby("fr").size()
				d["last"] = max(ws)
				frames.append(d[d.n == len(ws)])
			agg[part] = pd.concat(frames).reset_index()
		te, fi = agg["test"], agg["fit"]
		p_real = te.real / 162
		floor = float(np.sqrt((162 * p_real * (1 - p_real)).mean() / k))
		for label, col in preds.items():
			last = SYSTEMS[label][2] if label in SYSTEMS else 2025
			d = te[te["last"] <= last]
			if d[col].isna().any() or len(d) == 0:
				continue
			fi = agg["fit"]
			b1, b0 = np.polyfit(fi[col], fi.real, 1)
			raw, cal = (d[col] - d.real).to_numpy(), (b0 + b1 * d[col] - d.real).to_numpy()
			row = {"window_years": k, "predictor": label, "test_windows": len(d), "rmse_published_scale": round(rmse(raw), 2), "rmse_calibrated_on_fit_windows": round(rmse(cal), 2), "slope_real_on_predicted": round(float(np.polyfit(d[col], d.real, 1)[0]), 3),
				"noise_floor_coin_flip_games": round(floor, 2)}
			if label != OURS:
				o = d[OURS]
				ob1, ob0 = np.polyfit(fi[OURS], fi.real, 1)
				oraw, ocal = (o - d.real).to_numpy(), (ob0 + ob1 * o - d.real).to_numpy()
				row["published_minus_ours"] = boot_diff(raw, oraw)
				row["calibrated_minus_ours"] = boot_diff(cal, ocal)
			rows.append(row)
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t5_real_wins_windows.csv", index=False)
	return tab


def main() -> None:
	pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 90); pd.set_option("display.max_rows", 500)
	t = load()
	print("team-seasons", len(t), "| raw BaseRuns here vs the file's w_bsr: rms diff", round(rmse((t.bsr - t.bsr_file)[t.season != 2020]), 3), "| neutral vs adjust.neutral_targets: max abs", round(float((t.neutral - t.chk_neutral).abs().max()), 3))
	t1 = table_rmse(t)
	print(t1[t1.seasons.str.startswith("test")].drop(columns=["fitted_intercept"]).to_string(index=False))
	print(t1[~t1.seasons.str.startswith("test")][["target", "seasons", "system", "team_seasons", "rmse_published_scale", "mean_error", "rmse_calibrated"]].to_string(index=False))
	t2 = decompose(t)
	print(t2.to_string(index=False))
	lk = leaks(t)
	print(json.dumps(lk, indent=1))
	t3 = regress(t)
	print(t3.T.to_string())
	t4 = real_wins(t)
	print(t4.to_string(index=False))
	t5 = windows(t)
	print(t5.to_string(index=False))
	(RES / "summary.json").write_text(json.dumps({"seed": 20261130, "bootstrap_draws": NBOOT, "kappa": KAPPA, "replacement_team_win_share": REPW, "leaks_and_side_facts": lk,
		"targets_vs_each_other_rmse_test_2015_2025_no_2020": {f"{a} vs {b}": round(rmse((t[a] - t[b])[eras(t)["test 2015-2025 (no 2020)"]]), 2) for a in ("real", "pyth", "bsr", "park_only", "neutral", "third") for b in ("pyth", "bsr", "park_only", "neutral", "third") if a < b or a == "real"}}, indent="\t") + "\n")


if __name__ == "__main__":
	main()
