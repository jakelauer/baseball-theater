"""Wasted runs, one-run games and bullpen vs the luck steps (run from the worktree root, after ladder.py and build_events.py).

Variants tried (all declared here, 5 in total): wasted runs with margin threshold T=4 (pre-declared primary),
T=2, T=6, and the win-probability version (runs while the batting team's win probability <= 5% or >= 95%);
plus one-run-game excess as a 5th separate quantity. Fit <=2014, test 2015-2025, 2020 excluded.
Writes results/wasted.json
"""
import json, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladder as L

HERE = L.HERE; RES = L.RES; RNG = np.random.default_rng(7)
tg, tt = L.load()
tg = tg[tg.season != 2020].copy()
we = pd.read_parquet(HERE / "scratch/wasted_we.parquet")
tg = tg.merge(we, on=["gid", "team"], how="left").fillna({"wr_for": 0, "wr_against": 0})
m = tg.rs - tg.ra
for T in (2, 4, 6):
	tg[f"w{T}_for"] = np.maximum(m - T, 0)      # runs scored beyond the margin the win needed
	tg[f"w{T}_ag"] = np.maximum(-m - T, 0)      # runs the opponent scored beyond that, in games the team lost big
tg["w_we_for"], tg["w_we_ag"] = tg.wr_for, tg.wr_against
tg["one"] = (m.abs() == 1)
tg["one_win"] = tg.one & (m > 0)

def team_table(d):
	k = ["season", "team"]
	r = L.rungs(d, pd.Series(L.multipliers(tg)), None)
	a = d.groupby(k).agg(g=("win", "size"), rs=("rs", "sum"), ra=("ra", "sum"), one=("one", "sum"), one_win=("one_win", "sum"),
		**{c: (c, "sum") for c in ["w2_for", "w2_ag", "w4_for", "w4_ag", "w6_for", "w6_ag", "w_we_for", "w_we_ag"]})
	a = a.join(r.set_index(k)[["P0", "P1", "L1", "L2"]])
	a["gap"] = a.P0 - a.P1                                   # actual wins minus Pythagorean, in wins (this half's games)
	a["pyth_pct"] = a.P1 / a.g
	for v in ("w2", "w4", "w6", "w_we"):
		# net wasted: runs wasted on offence minus runs wasted on defence, per game. Positive = conversion should be worse than Pythagorean
		a[v] = (a[f"{v}_for"] - a[f"{v}_ag"]) / a.g
	a["one_excess"] = a.one_win - a.one / 2          # one-run wins above a coin flip, in games
	return a.reset_index()

full = team_table(tg)
odd, even = team_table(tg[tg.odd == 1]), team_table(tg[tg.odd == 0])
out = {"n_team_seasons_excl2020": int(len(full)), "variants_tried": "wasted T=2,4,6, win-probability version, one-run excess (5)"}
out["mean_wasted_runs_per_team_game"] = {"T=4": round(float((full.w4_for / full.g).mean()), 3), "win-prob": round(float((full.w_we_for / full.g).mean()), 3)}
tr, te = full.season <= 2014, full.season >= 2015

def ols(X, y):
	X = np.column_stack([np.ones(len(X)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; return b
def pred(b, X): return np.column_stack([np.ones(len(X)), X]) @ b
res = {}
for v in ("w2", "w4", "w6", "w_we"):
	r = {}
	# within-season explanation (same games): gap on net wasted, controlling for team strength
	b = ols(full.loc[tr, [v, "pyth_pct"]].to_numpy(), (full.gap / full.g)[tr].to_numpy())
	p = pred(b, full.loc[te, [v, "pyth_pct"]].to_numpy()); y = (full.gap / full.g)[te].to_numpy()
	b0 = ols(full.loc[tr, ["pyth_pct"]].to_numpy(), (full.gap / full.g)[tr].to_numpy()); p0 = pred(b0, full.loc[te, ["pyth_pct"]].to_numpy())
	rm = lambda e: float(np.sqrt(np.mean(e ** 2)) * 162)
	idx = [RNG.integers(0, te.sum(), te.sum()) for _ in range(500)]
	r2 = [np.corrcoef(p[i], y[i])[0, 1] for i in idx]
	r["same_games_heldout_r"] = [round(float(np.corrcoef(p, y)[0, 1]), 3), round(float(np.percentile(r2, 2.5)), 3), round(float(np.percentile(r2, 97.5)), 3)]
	r["rmse_actual_minus_pyth_wins_per162_strength_only_vs_with_wasted_heldout"] = [round(rm(y - p0), 2), round(rm(y - p), 2)]
	r["fit_coefficients_[intercept, per run/game wasted, pyth_pct]"] = [round(float(x), 3) for x in b]
	r["wins_per162_lost_per_1_net_wasted_run_per_game"] = round(float(b[1]) * 162, 1)
	# reliability: does it repeat?
	a, e = odd[v].to_numpy(), even[v].to_numpy(); r["odd_even_r_of_wasted"] = L.boot_ci(a, e, 500)
	# do odd-game wasted runs predict even-game gap (other games, so not arithmetic)?
	r["odd_wasted_to_even_gap_r"] = L.boot_ci(odd[v].to_numpy(), (even.gap / even.g).to_numpy(), 500)
	f = full.set_index(["season", "team"]); x = f[v]; nx = x.copy(); nx.index = pd.MultiIndex.from_arrays([nx.index.get_level_values(0) - 1, nx.index.get_level_values(1)])
	j = pd.concat([x, nx.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
	r["year_to_year_r"] = L.boot_ci(j[v], j.n, 500)
	res[v] = r
out["wasted_runs"] = res
# the gap itself: does actual minus Pythagorean repeat? (the question 'is any of the first step skill')
gp = {}
a, e = odd.set_index(["season", "team"]), even.set_index(["season", "team"])
gp["gap_odd_even_r"] = L.boot_ci((a.gap / a.g).to_numpy(), (e.gap / e.g).reindex(a.index).to_numpy(), 1000)
f = full.set_index(["season", "team"]); x = (f.gap / f.g); nx = x.copy(); nx.index = pd.MultiIndex.from_arrays([nx.index.get_level_values(0) - 1, nx.index.get_level_values(1)])
j = pd.concat([x.rename("x"), nx.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
gp["gap_year_to_year_r"] = L.boot_ci(j.x, j.n, 1000)
# one-run games: record vs a coin flip, and vs the team's own strength
f["one_win_pct"] = f.one_win / f.one
gp["one_run_win_pct_sd_observed_vs_binomial"] = [round(float(f.one_win_pct.std()), 4), round(float(np.sqrt(0.25 / f.one).mean()), 4)]
gp["one_run_excess_odd_even_r"] = L.boot_ci(odd.one_excess.to_numpy(), even.one_excess.to_numpy(), 500)
xx = f.one_excess; nxx = xx.copy(); nxx.index = pd.MultiIndex.from_arrays([nxx.index.get_level_values(0) - 1, nxx.index.get_level_values(1)])
j = pd.concat([xx.rename("x"), nxx.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
gp["one_run_excess_year_to_year_r"] = L.boot_ci(j.x, j.n, 500)
gp["one_run_excess_vs_gap_same_season_r"] = L.boot_ci(f.one_excess.to_numpy(), f.gap.to_numpy(), 500)
# bullpen quality: bullpen BaseRuns allowed per PA vs league that season (lower = better)
mm = pd.Series(L.multipliers(tg))
pb = tg.groupby(["season", "team"])[["p_pa", "p_ab", "p_h", "p_tb", "p_hr", "p_walk", "p_hbp"]].sum()
pb["rpa"] = L.baseruns(pb.p_h, pb.p_tb, pb.p_hr, pb.p_walk + pb.p_hbp, pb.p_ab, pb.index.get_level_values(0).map(mm).to_numpy()) / pb.p_pa
pb["pen"] = -(pb.rpa - pb.groupby(level=0).rpa.transform("mean"))     # positive = better than league, runs per PA
f = f.join(pb[["pen"]])
gp["bullpen_quality_vs_gap_same_season_r"] = L.boot_ci(f.pen.to_numpy(), f.gap.to_numpy(), 500)
gp["bullpen_quality_vs_gap_partial_r_controlling_team_strength"] = None
def resid(y, X):
	X = np.column_stack([np.ones(len(X)), X]); return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
gp["bullpen_quality_vs_gap_partial_r_controlling_team_strength"] = L.boot_ci(resid(f.pen.to_numpy(), f.pyth_pct.to_numpy()), resid(f.gap.to_numpy(), f.pyth_pct.to_numpy()), 500)
gp["bullpen_quality_vs_one_run_excess_r"] = L.boot_ci(f.pen.to_numpy(), f.one_excess.to_numpy(), 500)
# bullpen quality repeats? (the thing that would make part of the gap skill)
xx = f.pen; nxx = xx.copy(); nxx.index = pd.MultiIndex.from_arrays([nxx.index.get_level_values(0) - 1, nxx.index.get_level_values(1)])
j = pd.concat([xx.rename("x"), nxx.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
gp["bullpen_quality_year_to_year_r"] = L.boot_ci(j.x, j.n, 500)
# next-season gap predicted by this-season bullpen quality
xg = (f.gap / f.g); ng = xg.copy(); ng.index = pd.MultiIndex.from_arrays([ng.index.get_level_values(0) - 1, ng.index.get_level_values(1)])
j = pd.concat([f.pen.rename("x"), ng.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
gp["bullpen_quality_this_year_to_next_year_gap_r"] = L.boot_ci(j.x, j.n, 500)
out["gap_skill_checks"] = gp
(RES / "wasted.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
print(json.dumps(out, indent=1, default=float))
