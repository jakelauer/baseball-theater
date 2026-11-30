"""Record ladder (run from worktree root): actual -> Pythagorean -> BaseRuns -> neutral, per team-season.

Reads team_game.parquet (copied into scratch from a sibling agent's per-team-game build of Retrosheet 1998-2025:
runs, batting line for and against, bullpen line, park factor) and $WARDATA/team_targets.parquet.
Writes results/ladder_team_season.csv, results/ladder_summary.json and results/ladder_2025.csv.
All randomness seeded. No credit is moved here: this file is descriptive.
"""
from __future__ import annotations
import json, pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WD = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RES = HERE / "results"; RES.mkdir(exist_ok=True)
RNG = np.random.default_rng(20251130)
TRAIN_END = 2014


def baseruns(h, tb, hr, bb, ab, m):
	a = h + bb - hr
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * bb)
	return a * b / (b + ab - h) + hr


def pyth_pct(rs, ra, g):
	"""PythagenPat win fraction, exponent from runs per game."""
	x = ((rs + ra) / g) ** 0.287
	return rs ** x / (rs ** x + ra ** x)


def load():
	tg = pd.read_parquet(HERE / "scratch/team_game.parquet")
	tg["bb"] = tg.walk + tg.hbp; tg["a_bb"] = tg.a_walk + tg.a_hbp
	tt = pd.read_parquet(WD / "team_targets.parquet")
	return tg, tt


def multipliers(tg):
	"""Per-season BaseRuns multiplier so league BaseRuns = league runs (same idea as the prior study)."""
	m = {}
	for y, d in tg.groupby("season"):
		s = d[["h", "tb", "hr", "bb", "ab", "rs"]].sum()
		lo, hi = 0.5, 2.0
		for _ in range(50):
			mid = (lo + hi) / 2
			if baseruns(s.h, s.tb, s.hr, s.bb, s.ab, mid) < s.rs: lo = mid
			else: hi = mid
		m[y] = (lo + hi) / 2
	return m


def rungs(d: pd.DataFrame, m: pd.Series, ctx: pd.DataFrame | None = None) -> pd.DataFrame:
	"""One row per (season, team) from a set of team-games. Wins are WINS (not per 162): g * fraction.
	P0 actual; P1 Pythagorean on real runs; P2o BaseRuns offence + real runs allowed; P2 BaseRuns both sides;
	N neutral (BaseRuns with the season's park and schedule factors removed; factors from the full season)."""
	k = ["season", "team"]
	s = d.groupby(k)[["ab", "h", "tb", "hr", "bb", "a_ab", "a_h", "a_tb", "a_hr", "a_bb", "rs", "ra", "win"]].sum()
	s["g"] = d.groupby(k).size()
	mm = s.index.get_level_values(0).map(m).to_numpy()
	s["bsr_rs"] = baseruns(s.h, s.tb, s.hr, s.bb, s.ab, mm)
	s["bsr_ra"] = baseruns(s.a_h, s.a_tb, s.a_hr, s.a_bb, s.a_ab, mm)
	# league-season scaling so BaseRuns totals equal real runs within the set of games
	sc = s.groupby(level=0).rs.transform("sum") / s.groupby(level=0).bsr_rs.transform("sum")
	sc2 = s.groupby(level=0).ra.transform("sum") / s.groupby(level=0).bsr_ra.transform("sum")
	s["bsr_rs"] *= sc; s["bsr_ra"] *= sc2
	P = lambda a, b: s.g * pyth_pct(a, b, s.g)
	s["P0"] = s.win
	s["P1"] = P(s.rs, s.ra)
	s["P2o"] = P(s.bsr_rs, s.ra)
	s["P2"] = P(s.bsr_rs, s.bsr_ra)
	if ctx is not None:
		c = ctx.reindex(s.index)
		s["N"] = P(s.bsr_rs * c.c_rs, s.bsr_ra * c.c_ra)
	else:
		s["N"] = np.nan
	s["L1"] = s.P0 - s.P1       # run-distribution luck: runs bunched in blowouts / close wins (what Pythagorean misses)
	s["L2o"] = s.P1 - s.P2o     # offence sequencing / clustering
	s["L2d"] = s.P2o - s.P2     # defence sequencing / clustering
	s["L2"] = s.L2o + s.L2d     # = Pythagorean - BaseRuns
	s["L3"] = s.P2 - s.N        # park + schedule (context, NOT luck)
	return s.reset_index()


def corr(a, b):
	a, b = np.asarray(a, float), np.asarray(b, float)
	ok = ~(np.isnan(a) | np.isnan(b))
	return float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 3 else np.nan


def boot_ci(x, y, n=1000):
	x, y = np.asarray(x, float), np.asarray(y, float)
	ok = ~(np.isnan(x) | np.isnan(y)); x, y = x[ok], y[ok]
	r = []
	for _ in range(n):
		i = RNG.integers(0, len(x), len(x)); r.append(np.corrcoef(x[i], y[i])[0, 1])
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(float(np.percentile(r, 2.5)), 3), round(float(np.percentile(r, 97.5)), 3)]


def main():
	tg, tt = load()
	m = pd.Series(multipliers(tg))
	tt = tt.set_index(["season", "team"])
	ctx = pd.DataFrame({"c_rs": tt.third_rs / tt.bsr_rs, "c_ra": tt.third_ra / tt.bsr_ra})
	full = rungs(tg, m, ctx)
	# agreement with the prior study's rungs (they normalise each season to g/2)
	chk = full.merge(tt.reset_index()[["season", "team", "w_pyth", "w_bsr", "w_third"]], on=["season", "team"])
	out = {"n_team_seasons": int(len(full)), "teams_per_season_2020_g": int(full[full.season == 2020].g.median())}
	out["identity_check_max_abs_diff_vs_prior_rungs_wins"] = {"pyth": round(float((chk.P1 - chk.w_pyth).abs().max()), 2), "bsr": round(float((chk.P2 - chk.w_bsr).abs().max()), 2), "third": round(float((chk.N - chk.w_third).abs().max()), 2)}
	# per-162 scale for spread
	for c in ["L1", "L2o", "L2d", "L2", "L3"]: full[c + "_162"] = full[c] * 162 / full.g
	full["gap_total_162"] = (full.P0 - full.N) * 162 / full.g
	full["gap_total_check"] = full.L1 + full.L2 + full.L3 - (full.P0 - full.N)  # identity: steps add to the whole
	out["identity_steps_sum_max_abs_error_wins"] = float(full.gap_total_check.abs().max())
	full162 = full[full.season != 2020]
	out["step_sd_wins_per162_excl2020"] = {c: round(float(full162[c + "_162"].std()), 2) for c in ["L1", "L2o", "L2d", "L2", "L3", "gap_total"]}
	out["step_mean_wins_per162_excl2020"] = {c: round(float(full162[c + "_162"].mean()), 2) for c in ["L1", "L2o", "L2d", "L2", "L3"]}
	out["share_of_actual_minus_neutral_variance"] = {c: round(float(np.cov(full162[c + "_162"], full162.gap_total_162)[0, 1] / full162.gap_total_162.var()), 3) for c in ["L1", "L2", "L3"]}
	# reliability: odd/even games within the season, same factors (context is season-level so L3 split reliability is mechanical)
	od = rungs(tg[tg.odd == 1], m, ctx).set_index(["season", "team"]); ev = rungs(tg[tg.odd == 0], m, ctx).set_index(["season", "team"])
	rel = {}
	for c in ["L1", "L2o", "L2d", "L2", "L3"]:
		a = (od[c] / od.g).reindex(full.set_index(["season", "team"]).index); b = (ev[c] / ev.g).reindex(a.index)
		keep = (a.index.get_level_values(0) != 2020)
		ci = boot_ci(a[keep], b[keep])
		rel[c] = {"odd_even_r": ci[0], "ci": ci[1:], "spearman_brown_full_season": round(2 * ci[0] / (1 + ci[0]), 3)}
	# year to year (adjacent seasons, same franchise code, neither 2020; 2021 allowed but flagged by sample)
	f = full.set_index(["season", "team"]); yy = {}
	for c in ["L1", "L2o", "L2d", "L2", "L3"]:
		x = f[c + "_162"]; nxt = x.rename("n"); nxt.index = pd.MultiIndex.from_arrays([nxt.index.get_level_values(0) - 1, nxt.index.get_level_values(1)])
		j = pd.concat([x, nxt], axis=1, join="inner").reset_index(); j = j[(j.season != 2020) & (j.season != 2019) & (j.season != 2021)] if False else j[~j.season.isin([2019, 2020])]
		ci = boot_ci(j[c + "_162"], j.n); yy[c] = {"yoy_r": ci[0], "ci": ci[1:], "pairs": int(len(j))}
	out["reliability_odd_even"] = rel; out["reliability_year_to_year"] = yy
	# mean abs and uncertainty band: bootstrap games within each team-season (seeded). SE of each rung and step in wins/162
	tgi = tg.copy(); keys = tgi.groupby(["season", "team"]).indices
	boot = []
	B = 60
	for b in range(B):
		idx = np.concatenate([RNG.choice(v, len(v)) for v in keys.values()])
		r = rungs(tgi.iloc[idx], m, ctx)[["season", "team", "P0", "P1", "P2", "N", "L1", "L2", "L3", "g"]]
		boot.append(r.set_index(["season", "team"]))
	bs = pd.concat(boot, keys=range(B), names=["b"])
	se = bs.groupby(["season", "team"])[["P0", "P1", "P2", "N", "L1", "L2", "L3"]].std()
	g = full.set_index(["season", "team"]).g
	se162 = se.mul(162 / g, axis=0)
	out["game_bootstrap_se_wins_per162_mean_excl2020"] = {c: round(float(se162[c][se162.index.get_level_values(0) != 2020].mean()), 2) for c in se162.columns}
	full = full.merge(se162.add_suffix("_se162").reset_index(), on=["season", "team"])
	# the 2025 ladder
	l25 = full[full.season == 2025].copy()
	cols = ["team", "g", "P0", "P1", "P2", "N", "L1", "L2o", "L2d", "L2", "L3", "L1_se162", "L2_se162"]
	l25[cols].round(2).to_csv(RES / "ladder_2025.csv", index=False)
	full.round(4).to_csv(RES / "ladder_team_season.csv", index=False)
	ext = {}
	for c in ["L1", "L2o", "L2d", "L2", "L3"]:
		s = l25.sort_values(c)
		ext[c] = {"most_unlucky_or_lowest": [(r.team, round(float(r[c]), 1)) for _, r in s.head(3).iterrows()], "luckiest_or_highest": [(r.team, round(float(r[c]), 1)) for _, r in s.tail(3).iloc[::-1].iterrows()]}
	out["extremes_2025_wins"] = ext
	s = l25.sort_values("P0"); out["2025_all_teams_P0_P1_P2_N"] = {r.team: [int(r.P0), round(r.P1, 1), round(r.P2, 1), round(r.N, 1)] for _, r in l25.iterrows()}
	(RES / "ladder_summary.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps({k: v for k, v in out.items() if k != "2025_all_teams_P0_P1_P2_N"}, indent=1, default=float))


if __name__ == "__main__":
	main()
