"""Why our WAR over-spreads teams against real wins, and conserving runs-to-wins fixes.

Run from the worktree root after build.py:
    python3 -I poc/value-discovery/agents/win-curve/calib.py

Inputs (read-only): the prior study's player_season.parquet (per player per team stint),
team_targets.parquet, credit/{bat,pit}.parquet (per player-game), adjust_splits.parquet
(its other-half test frames). Our own: scratch/team_game.parquet, scratch/wpr.parquet.

Every team total here is a sum over (season, team, player) stint rows or over that
team's own games, so a traded player's value counts only for the team he earned it with.

Sections (results/ files):
  D  decomposition of the over-spread: slope of each intermediate team quantity on
     credited wins above average C/rpw, train (1998-2014) and test (2015-2025 ex 2020).
  N  noise budget: team-level estimation noise in C and the slope a perfect but noisy
     ledger would show; simulated envelope for a perfectly calibrated system.
  V  conversion variants fitted on <=2014, scored on the test seasons: pooled real-win
     calibration (slope, ten-bin error, top/bottom bin gap) and reconstruction of
     neutral expected wins (full season, and the prior's other-half protocol).
  R  replacement-wins fix: per-game shares so each team's replacement wins are exactly
     REP x games; teammate-invariance check.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
S = HERE / "scratch"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(12)
TRAIN_END = 2014
TEST = [y for y in range(2015, 2026) if y != 2020]
REP = 1000 / 4860  # wins above replacement per team-game (prior study's convention)
REP_POS_G = 1000 * 0.57 / 4860
REP_PIT_G = 1000 * 0.43 / 4860
SP_REP, RP_REP = 0.12, 0.03
KAPPA = 0.9299  # prior study's fitted scale (poc/war/results/kappa.json)
NBOOT = 2000


# ---------------------------------------------------------------- data
def team_frame() -> pd.DataFrame:
	ps = pd.read_parquet(W / "player_season.parquet", columns=["season", "team", "player", "raa_pos_seq", "pit_seq", "off_lw", "fld_seq", "posadj", "rep_pos", "rep_pit"])
	c = ps.groupby(["season", "team"])[["raa_pos_seq", "pit_seq", "off_lw", "fld_seq", "posadj", "rep_pos", "rep_pit"]].sum()
	tt = pd.read_parquet(W / "team_targets.parquet").set_index(["season", "team"])
	tg = pd.read_parquet(S / "team_game.parquet")
	hi = tg.groupby(["season", "team"])[["hi_bat", "hi_pit", "pa", "bf"]].sum()
	d = tt.join(c).join(hi)
	d["C"] = d.raa_pos_seq + d.pit_seq  # credited runs above average (sequencing-neutral, unscaled)
	d["C_off"] = d.off_lw
	d["C_def"] = d.C - d.C_off
	season = d.index.get_level_values("season")
	lg = tg.groupby("season")
	rpg = lg.rs.sum() * 2 / lg.size()  # runs per game, both teams
	d["rpg"] = season.map(rpg)
	d["rpw"] = 2 * d.rpg / d.rpg ** 0.287  # PythagenPat runs per win at the league average (prior study)
	d["r_hi"] = season.map(lg.rs.sum() / lg.hi_bat.sum())  # league runs per half inning
	d["hpg"] = season.map(lg.hi_bat.sum() / lg.size())  # half innings batted per team-game
	d["wd"] = d.w - d.g / 2
	d["rd"] = d.rs - d.ra
	d["repx"] = d.rep_pos + d.rep_pit - REP * d.g  # replacement wins beyond REP per game
	d["pw"] = d.w_pyth * d.g / 162 - d.g / 2 if d.w_pyth.max() > 1.5 else d.w_pyth * d.g - d.g / 2
	d["bw"] = d.w_bsr * d.g / 162 - d.g / 2 if d.w_bsr.max() > 1.5 else d.w_bsr * d.g - d.g / 2
	d["dhi"] = d.hi_pit - d.hi_bat
	wpr = pd.read_parquet(S / "wpr.parquet")
	d["wpr"] = season.map(wpr.wpr_game)
	d["s_blow"] = season.map(blowout_slope(tg))
	# neutral (park- and schedule-removed) BaseRuns expected wins: the prior's other-half frames hold it
	# for each half; the full-season value is approximated by the mean of the two halves over splits.
	sp = pd.read_parquet(W / "adjust_splits.parquet", columns=["season", "team", "bsr_neutral", "split", "dir"])
	d["nw"] = sp.groupby(["season", "team"]).bsr_neutral.mean().reindex(d.index) * d.g / 162 - d.g / 2
	return d


def blowout_slope(tg: pd.DataFrame) -> pd.Series:
	"""Per season: slope, across teams, of net margin-wasted runs per game (max(m-4,0) in wins
	minus the same in losses) on run differential per game. Uses runs only, never wins."""
	tg = tg[tg.tie == 0]
	m = tg.rs - tg.ra
	tg = tg.assign(nw=np.where(m >= 5, m - 4, 0) - np.where(-m >= 5, -m - 4, 0), rd=m)
	t = tg.groupby(["season", "team"])[["nw", "rd"]].mean()
	return t.groupby(level="season").apply(lambda x: np.polyfit(x.rd, x.nw, 1)[0])


def rep_fix() -> tuple[pd.Series, pd.DataFrame]:
	"""Replacement wins by per-game shares: in each team-game the team's hitters share
	REP_POS_G by their share of its non-pitcher PA, its pitchers REP_PIT_G by their share of
	its role-weighted outs (0.12 per 9 starter innings, 0.03 reliever, the prior's levels).
	Each team's total is then exactly REP x games. Returns team totals and player-stint rows."""
	b = pd.read_parquet(W / "credit" / "bat.parquet", columns=["gid", "team", "player", "pa", "pa_p", "season"])
	b["pa_np"] = np.where(b.pa_p > b.pa / 2, 0, b.pa)
	tot = b.groupby(["gid", "team"]).pa_np.transform("sum")
	b["rep_new"] = REP_POS_G * b.pa_np / tot.replace(0, np.nan)
	p = pd.read_parquet(W / "credit" / "pit.parquet", columns=["gid", "team", "player", "outs", "starter", "season"])
	p["wt"] = p.outs * np.where(p.starter == 1, SP_REP, RP_REP)
	tw = p.groupby(["gid", "team"]).wt.transform("sum")
	p["rep_new"] = REP_PIT_G * p.wt / tw.replace(0, np.nan)
	pos = b.groupby(["season", "team", "player"]).agg(rep_new=("rep_new", "sum"), pa_np=("pa_np", "sum"))
	pit = p.groupby(["season", "team", "player"]).agg(rep_new=("rep_new", "sum"), outs=("outs", "sum"))
	team = pos.rep_new.groupby(["season", "team"]).sum() + pit.rep_new.groupby(["season", "team"]).sum()
	return team, pd.concat({"pos": pos, "pit": pit})


# ---------------------------------------------------------------- scoring helpers
def slope(x: np.ndarray, y: np.ndarray) -> float:
	return float(np.polyfit(x, y, 1)[0])


def boot_slope(x: np.ndarray, y: np.ndarray) -> list[float]:
	idx = RNG.integers(0, len(x), (NBOOT, len(x)))
	bs = [slope(x[i], y[i]) for i in idx]
	return [round(slope(x, y), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def calib(pred162: pd.Series, real162: pd.Series) -> dict:
	"""Pooled calibration of predicted vs real wins per 162: slope, ten-bin error, end-bin gaps."""
	p, y = pred162.to_numpy(), real162.to_numpy()
	bins = pd.qcut(pred162, 10, labels=False).to_numpy()
	gap = pd.Series(p).groupby(bins).mean() - pd.Series(y).groupby(bins).mean()
	idx = RNG.integers(0, len(p), (NBOOT, len(p)))
	tops = []
	for i in idx[:500]:
		bb = pd.qcut(pd.Series(p[i]), 10, labels=False, duplicates="drop").to_numpy()
		g = pd.Series(p[i]).groupby(bb).mean() - pd.Series(y[i]).groupby(bb).mean()
		tops.append(g.iloc[-1])
	s = boot_slope(p, y)
	return {"slope": s[0], "slope_ci": s[1:], "bin_rmse": round(float(np.sqrt((gap ** 2).mean())), 2), "top_bin_gap": round(float(gap.iloc[-1]), 2),
		"top_bin_gap_ci": [round(float(np.percentile(tops, 2.5)), 2), round(float(np.percentile(tops, 97.5)), 2)], "bottom_bin_gap": round(float(gap.iloc[0]), 2), "sd_pred": round(float(p.std()), 2)}


# ---------------------------------------------------------------- D: decomposition
def decompose(d: pd.DataFrame) -> list[dict]:
	"""Slope of each team quantity (in wins) on X = C/rpw. The step from one row to the next is
	the share of spread lost (or added) at that step."""
	rows = []
	season = d.index.get_level_values("season")
	for lab, m in (("1998-2014", season <= TRAIN_END), ("2015-2025 ex 2020", pd.Index(season).isin(TEST))):
		x = d[m]
		X = (x.C / x.rpw).to_numpy()
		steps = [
			("predicted as summed (credited WAA + replacement wins beyond REP x games)", x.C / x.rpw + x.repx),
			("credited wins above average C/rpw (reference = 1)", x.C / x.rpw),
			("credited runs less league runs per half inning x (innings pitched - innings batted)", (x.C - x.r_hi * x.dhi) / x.rpw),
			("real run differential / rpw", x.rd / x.rpw),
			("BaseRuns run differential / rpw (raw, not neutral)", (x.bsr_rs - x.bsr_ra) / x.rpw),
			("PythagenPat wins above .500 from real runs", x.pw),
			("BaseRuns + PythagenPat expected wins (raw)", x.bw),
			("neutral BaseRuns expected wins (owner's target)", x.nw),
			("real wins above .500", x.wd),
		]
		for name, v in steps:
			ok = np.isfinite(v.to_numpy())
			s = boot_slope(X[ok], v.to_numpy()[ok])
			rows.append({"seasons": lab, "n": int(ok.sum()), "quantity": name, "slope_on_credited": s[0], "ci": s[1:]})
	return rows


# ---------------------------------------------------------------- N: noise budget
def noise_budget(d: pd.DataFrame) -> dict:
	"""How much of the slope < 1 could estimation noise in team credited runs explain?

	A reflective team total C is arithmetic on the team's own events. The parts of C that are
	estimates rather than counts, at team level, are: the park term (pitchers credited and
	hitters debited the same game factor, so it nearly cancels), positional adjustment (zero per
	league), the fielder/pitcher split of the ball-in-play pot (zero-sum inside a team). Their
	team-level variance is the only errors-in-variables noise. Luck (sequencing, run-to-win
	conversion) sits on the real-wins side and does not attenuate a slope.
	"""
	season = d.index.get_level_values("season")
	out = {}
	x = d[pd.Index(season).isin(TEST)]
	X = (x.C / x.rpw).to_numpy()
	var_x = X.var()
	posadj_var = (x.posadj / x.rpw).var()
	# park net on a team: rpa*(pf-1)*(BF-PA); bound it with |pf-1| <= 0.15 and the real BF-PA
	rpa = x.rs.sum() / x.pa.sum()
	park_bound_sd = float((0.15 * rpa * (x.bf - x.pa) / x.rpw).std())
	noise_var = posadj_var + park_bound_sd ** 2
	out["test_var_credited_wins"] = round(float(var_x), 1)
	out["team_level_noise_sd_wins_upper_bound"] = round(float(np.sqrt(noise_var)), 3)
	out["expected_slope_from_noise_alone"] = round(float(var_x / (var_x + noise_var)), 4)
	# Envelope: a perfectly calibrated system (E[real | pred] = pred) with real-world luck around it.
	# Luck = residual SD of real wins on PythagenPat wins (test), which is what a perfect run-based
	# system leaves. Simulate 300 team-seasons with the observed spread of predictions.
	luck = float(np.std(x.wd - x.pw))
	sims = []
	for _ in range(2000):
		p = RNG.choice(X, len(X))
		y = p + RNG.normal(0, luck, len(X))
		sims.append(slope(p * 162 / 162, y))
	out["luck_sd_wins"] = round(luck, 2)
	out["perfect_system_slope_95pct_range_300_team_seasons"] = [round(float(np.percentile(sims, 2.5)), 3), round(float(np.percentile(sims, 97.5)), 3)]
	# What attenuation WOULD look like if WAR were read as a talent estimate (it is not): a
	# half-season's credited wins vs the other half's real wins is attenuated by talent noise.
	sp = pd.read_parquet(W / "adjust_splits.parquet", columns=["season", "team", "real", "bsr_neutral", "ours: sequencing-neutral, schedule-adjusted|pos|25", "ours: sequencing-neutral, schedule-adjusted|pit|25", "split", "dir"])
	sp = sp[sp.season.isin(TEST)]
	pr = sp["ours: sequencing-neutral, schedule-adjusted|pos|25"] + sp["ours: sequencing-neutral, schedule-adjusted|pit|25"]
	out["for_contrast_other_half_projection_slope_real_on_projected_k25"] = round(slope(pr.to_numpy(), sp.real.to_numpy()), 3)
	return out


# ---------------------------------------------------------------- V: variants
def we_drift(d: pd.DataFrame) -> pd.Series:
	"""Season's Markov win-expectancy wins per run x PythagenPat runs per win, relative to its
	1998-2014 mean: below 1 when a run buys fewer wins than PythagenPat says (lumpier scoring)."""
	season = d.index.get_level_values("season")
	r = d.wpr * d.rpw
	return r / r[season <= TRAIN_END].groupby(level="season").first().mean()


def fit_through_origin(x: np.ndarray, y: np.ndarray) -> float:
	return float((x * y).sum() / (x * x).sum())


def variants(d: pd.DataFrame, rep_team: pd.Series) -> tuple[pd.DataFrame, dict]:
	season = d.index.get_level_values("season")
	train = season <= TRAIN_END
	tr = d[train]
	params: dict = {}
	# innings slope b: extra half innings pitched over batted per win above .500 (train only)
	b = slope(tr.wd.to_numpy(), tr.dhi.to_numpy())
	params["b_innings_per_win"] = round(b, 3)
	# M12 per-inning PythagenPat: W% = o^x/(o^x+a^x) with o, a per-inning credited rates; x = alpha * rpg^.287
	o = tr.r_hi + tr.C_off / tr.hi_bat
	a = tr.r_hi - tr.C_def / tr.hi_pit
	grid = np.linspace(0.6, 1.4, 801)
	err = [(((o ** (al * tr.rpg ** 0.287)) / (o ** (al * tr.rpg ** 0.287) + a ** (al * tr.rpg ** 0.287)) - tr.w / tr.g) ** 2).sum() for al in grid]
	alpha = float(grid[int(np.argmin(err))])
	params["alpha_per_inning_pythagenpat"] = alpha
	d["rep_fix_x"] = rep_team.reindex(d.index) - REP * d.g  # should be 0
	conv = {
		"K0 as built: 0.93 / rpw": KAPPA / d.rpw,
		"K1 no scale: 1 / rpw (PythagenPat)": 1 / d.rpw,
		"K3 innings-aware: 1 / (rpw + runs per half inning x b)": 1 / (d.rpw + d.r_hi * b),
		"K4a win-expectancy model's wins per run (no fit)": d.wpr,
		"K5 per-inning PythagenPat, fitted exponent (M12)": alpha / d.rpw,
		# K8 (added after the first scoring pass; post hoc): K3, times the season's win-expectancy
		# wins per run relative to its 1998-2014 mean. Not wins-free: summed WPA per game is the
		# game's result, so the slope uses the season's game outcomes, pooled league-wide.
		"K8 innings-aware x win-expectancy drift (post hoc)": 1 / (d.rpw + d.r_hi * b) * we_drift(d),
	}
	# fitted levels on train for K4b and K6, separately for each replacement scheme
	out = {}
	for rep_name, rx in (("old replacement", d.repx), ("replacement per game share", d.rep_fix_x.fillna(0.0))):
		cv = dict(conv)
		y = (tr.wd - rx[train]).to_numpy()
		l4 = fit_through_origin((tr.wpr * tr.C).to_numpy(), y)
		cv["K4b win-expectancy wins per run, level fitted <=2014"] = l4 * d.wpr
		l6 = fit_through_origin(((1 - tr.s_blow) * tr.C / tr.rpw).to_numpy(), y)
		cv["K6 blowout-aware: (1 - season blowout share of run diff) / rpw, level fitted <=2014"] = l6 * (1 - d.s_blow) / d.rpw
		l7 = fit_through_origin((tr.C / (tr.rpw + tr.r_hi * b)).to_numpy(), y)
		params[f"K7 level ({rep_name})"] = round(l7, 4)
		cv["K7 innings-aware, residual level fitted <=2014"] = l7 / (d.rpw + d.r_hi * b)
		# K9 (post hoc): the same innings-aware form, its level fitted on <=2014 against the owner's
		# neutral expected wins instead of real wins
		ok = tr.nw.notna().to_numpy()
		l9 = fit_through_origin((tr.C / (tr.rpw + tr.r_hi * b)).to_numpy()[ok], (tr.nw - rx[train]).to_numpy()[ok])
		params[f"K9 level ({rep_name})"] = round(l9, 4)
		cv["K9 innings-aware, level fitted <=2014 on the neutral target (post hoc)"] = l9 / (d.rpw + d.r_hi * b)
		params[f"K4b level ({rep_name})"] = round(l4, 3)
		params[f"K6 level ({rep_name})"] = round(l6, 4)
		# K2 rolling scale on the eight previous seasons (the prior's report-4.5 refit)
		roll = {}
		for yr in sorted(set(season)):
			m = (season < yr) & (season >= yr - 8) & (season != 2020)
			roll[yr] = fit_through_origin((d.C / d.rpw)[m].to_numpy(), (d.wd - rx)[m].to_numpy()) if m.sum() >= 90 else KAPPA
		cv["K2 scale refitted yearly on previous 8 seasons"] = pd.Series(season.map(roll), index=d.index) / d.rpw
		for name, c in cv.items():
			out[(rep_name, name)] = 0.5 * d.g + c * d.C + rx  # predicted wins
	pred = pd.DataFrame(out)
	return pred, params


def score_variants(d: pd.DataFrame, pred: pd.DataFrame) -> list[dict]:
	season = d.index.get_level_values("season")
	rows = []
	for lab, seas in (("2015-2025 ex 2020", TEST), ("2015-2023 (prior's window)", [s for s in TEST if s <= 2023]), ("1998-2014 (train)", list(range(1998, 2015)))):
		m = pd.Index(season).isin(seas)
		real = d.w[m] * 162 / d.g[m]
		nw = (d.nw[m] + d.g[m] / 2) * 162 / d.g[m]
		for col in pred.columns:
			p = pred[col][m] * 162 / d.g[m]
			r = {"seasons": lab, "replacement": col[0], "conversion": col[1], "n": int(m.sum())}
			r.update(calib(p, real))
			ok = nw.notna()
			r["rmse_vs_neutral_expected_wins"] = round(float(np.sqrt(((p - nw)[ok] ** 2).mean())), 2)
			r["slope_neutral_target_on_pred"] = round(slope(p[ok].to_numpy(), nw[ok].to_numpy()), 3)
			rows.append(r)
	return rows


def other_half(d: pd.DataFrame, factors: dict[str, pd.Series]) -> list[dict]:
	"""The prior's other-half test (poc/war/adjust.py score()), neutral target, ours sequencing-
	neutral schedule-adjusted, with each variant's per-season conversion applied as a factor
	relative to the as-built 0.93/rpw (to the whole projected column: replacement wins included,
	an approximation). Fitted intercept + two slopes on train, as in the prior; a constant scale is
	absorbed by construction, so only a conversion's season-to-season movement can change scores."""
	f = pd.read_parquet(W / "adjust_splits.parquet")
	name = "ours: sequencing-neutral, schedule-adjusted"
	grid = (25, 50, 100, 200, 400, 800)
	train, test = (f.season <= TRAIN_END).to_numpy(), f.season.isin(TEST).to_numpy()
	y = f.bsr_neutral.to_numpy()
	errs = {}
	ex = d[["repx"]].assign(pos=d.rep_pos - d.groupby(level="season").rep_pos.transform("sum") / d.groupby(level="season").g.transform("sum") * d.g,
		pit=d.rep_pit - d.groupby(level="season").rep_pit.transform("sum") / d.groupby(level="season").g.transform("sum") * d.g)
	key = pd.MultiIndex.from_arrays([f.season, f.team])
	for vname, spec in factors.items():
		fac, tfac, repsub = (spec, None, False) if isinstance(spec, pd.Series) else (tuple(spec) + (False,))[:3]
		k = f.season.map(fac.groupby(level="season").first()).to_numpy()
		y = f.bsr_neutral.to_numpy() if tfac is None else 81 + (f.bsr_neutral.to_numpy() - 81) * f.season.map(tfac.groupby(level="season").first()).to_numpy()
		cols = {part: {g: f[f"{name}|{part}|{g}"].to_numpy() * k for g in grid} for part in ("pos", "pit")}
		if repsub:  # remove each team's replacement wins beyond REP x games, per 162, from the projection
			for part in ("pos", "pit"):
				adj = (ex[part] * 162 / d.g).reindex(key).fillna(0.0).to_numpy()
				cols[part] = {g: v - adj for g, v in cols[part].items()}
		best = [max((np.corrcoef(cols[part][g][train], y[train])[0, 1], g) for g in grid)[1] for part in ("pos", "pit")]
		X = np.column_stack([np.ones(len(f)), cols["pos"][best[0]], cols["pit"][best[1]]])
		beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
		errs[vname] = (X @ beta - y) ** 2
	e = pd.DataFrame(errs)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
	arr = e.to_numpy()
	idx = RNG.integers(0, len(arr), (NBOOT, len(arr)))
	bs = np.sqrt(arr[idx].mean(axis=1))
	pt = np.sqrt(arr.mean(axis=0))
	base = list(errs).index("K0 as built: 0.93 / rpw")
	rows = []
	for j, vname in enumerate(errs):
		dd = bs[:, j] - bs[:, base]
		rows.append({"conversion": vname, "rmse_wins_per_162": round(float(pt[j]), 3), "minus_as_built": f"{pt[j] - pt[base]:+.3f} ({np.percentile(dd, 2.5):+.3f}, {np.percentile(dd, 97.5):+.3f})", "team_seasons": len(arr)})
	return rows


def yardstick(d: pd.DataFrame, pred: pd.DataFrame, b: float) -> dict:
	"""Put the same runs-to-wins drift into the owner's target. The neutral target's wins above
	.500 (PythagenPat on neutral BaseRuns runs) are multiplied by the season's drift factor
	(the K8 factor relative to K3), the linear counterpart of a season-specific exponent.
	Then: does the target itself line up better with real wins pooled, and how well does each
	WAR conversion reconstruct the old and the new target?"""
	season = d.index.get_level_values("season")
	m = pd.Index(season).isin(TEST) & d.nw.notna().to_numpy()
	f = we_drift(d)
	tgt_old = d.nw
	tgt_new = d.nw * f
	out = {}
	tr = (season <= TRAIN_END) & d.nw.notna().to_numpy()
	out["train real wins on PythagenPat neutral target: slope"] = boot_slope((tgt_old[tr] * 162 / d.g[tr]).to_numpy(), (d.wd[tr] * 162 / d.g[tr]).to_numpy())
	out["train real wins on PythagenPat wins from real runs: slope"] = boot_slope((d.pw[tr] * 162 / d.g[tr]).to_numpy(), (d.wd[tr] * 162 / d.g[tr]).to_numpy())
	out["test real wins on PythagenPat wins from real runs: slope"] = boot_slope((d.pw[m] * 162 / d.g[m]).to_numpy(), (d.wd[m] * 162 / d.g[m]).to_numpy())
	for lab, t in (("PythagenPat neutral target", tgt_old), ("neutral target x win-expectancy drift", tgt_new)):
		out[f"real wins on {lab}: slope"] = boot_slope((t[m] * 162 / d.g[m]).to_numpy(), (d.wd[m] * 162 / d.g[m]).to_numpy())
		out[f"real wins on {lab}: calibration"] = calib((t[m] + d.g[m] / 2) * 162 / d.g[m], d.w[m] * 162 / d.g[m])
	for col in [("replacement per game share", "K3 innings-aware: 1 / (rpw + runs per half inning x b)"), ("replacement per game share", "K8 innings-aware x win-expectancy drift (post hoc)"), ("old replacement", "K0 as built: 0.93 / rpw")]:
		p = (pred[col] - d.g / 2)[m] * 162 / d.g[m]
		for lab, t in (("old target", tgt_old), ("new target", tgt_new)):
			out[f"rmse {col[0]} | {col[1]} vs {lab}"] = round(float(np.sqrt(((p - t[m] * 162 / d.g[m]) ** 2).mean())), 2)
	return out


# ---------------------------------------------------------------- R: replacement fix, player level
def rep_player_checks(players: pd.DataFrame) -> dict:
	"""Teammate dependence introduced by per-game-share replacement wins. Old scheme: every
	hitter gets the same replacement wins per non-pitcher PA in a season (fully portable). New:
	per PA it varies with how many PA his team's lineup gets per game. Measure the spread of the
	new rate around the old one, and for players with two stints in a season how much it moves."""
	ps = pd.read_parquet(W / "player_season.parquet", columns=["season", "team", "player", "rep_pos", "rep_pit", "pa_np", "outs"]).set_index(["season", "team", "player"])
	out = {}
	for part, old, n, minn in (("pos", "rep_pos", "pa_np", 300), ("pit", "rep_pit", "outs", 300)):
		x = players.loc[part].join(ps[[old]], how="inner")
		x = x[x[n] >= minn]
		ratio = x.rep_new / x[old]
		out[f"{part}_ratio_new_over_old_sd"] = round(float(ratio.std()), 4)
		out[f"{part}_ratio_new_over_old_p5_p95"] = [round(float(ratio.quantile(0.05)), 3), round(float(ratio.quantile(0.95)), 3)]
		out[f"{part}_sd_of_change_wins_per_stint"] = round(float((x.rep_new - x[old]).std()), 3)
		out[f"{part}_stints_n"] = len(x)
	return out


def main() -> None:
	d = team_frame()
	d = d[d.index.get_level_values("season") != 2020].copy()  # 2020 left out everywhere (60 games, regional schedule)
	rep_team, rep_players = rep_fix()
	res: dict = {}
	res["decomposition"] = decompose(d)
	res["noise_budget"] = noise_budget(d)
	pred, params = variants(d, rep_team)
	res["fitted_on_1998_2014"] = params
	res["replacement_fix_team_max_abs_beyond_REP_x_games"] = round(float((rep_team.reindex(d.index) - REP * d.g).abs().max()), 6)
	res["replacement_player_checks"] = rep_player_checks(rep_players)
	rows = score_variants(d, pred)
	pd.DataFrame(rows).to_csv(RES / "calibration_variants.csv", index=False)
	b = params["b_innings_per_win"]
	fac = {
		"K0 as built: 0.93 / rpw": pd.Series(1.0, index=d.index),
		"K3 innings-aware": d.rpw / (d.rpw + d.r_hi * b) / KAPPA,
		"K4a win-expectancy wins per run": d.wpr * d.rpw / KAPPA,
		"K6 blowout-aware": (1 - d.s_blow) / KAPPA,
		"K2 rolling 8-season scale": (pred[("old replacement", "K2 scale refitted yearly on previous 8 seasons")] - 0.5 * d.g - d.repx) / d.C * d.rpw / KAPPA,
	}
	fac["K8 innings-aware x win-expectancy drift"] = d.rpw / (d.rpw + d.r_hi * b) * we_drift(d) / KAPPA
	fac["K8, same drift also applied to the target (NOT comparable: different, less spread target)"] = (fac["K8 innings-aware x win-expectancy drift"], we_drift(d))
	fac["K3 + replacement per game share (approximate)"] = (fac["K3 innings-aware"], None, True)
	res["other_half_neutral_target"] = other_half(d, fac)
	res["yardstick"] = yardstick(d, pred, b)
	res["season_constants"] = d.groupby(level="season")[["rpw", "r_hi", "wpr", "s_blow"]].first().round(4).reset_index().to_dict(orient="records")
	(RES / "calib.json").write_text(json.dumps(res, indent="\t", default=str) + "\n")
	pd.set_option("display.width", 250)
	pd.set_option("display.max_colwidth", 70)
	print(pd.DataFrame(res["decomposition"]).to_string())
	print(json.dumps(res["noise_budget"], indent=1))
	print(json.dumps(params, indent=1))
	t = pd.DataFrame(rows)
	print(t[t.seasons == "2015-2025 ex 2020"][["replacement", "conversion", "slope", "slope_ci", "bin_rmse", "top_bin_gap", "bottom_bin_gap", "rmse_vs_neutral_expected_wins", "slope_neutral_target_on_pred"]].to_string())
	print(t[t.seasons != "2015-2025 ex 2020"][["seasons", "replacement", "conversion", "slope", "bin_rmse", "top_bin_gap", "rmse_vs_neutral_expected_wins"]].to_string())
	print(pd.DataFrame(res["other_half_neutral_target"]).to_string())
	print(json.dumps(res["replacement_player_checks"], indent=1), res["replacement_fix_team_max_abs_beyond_REP_x_games"])


if __name__ == "__main__":
	main()
