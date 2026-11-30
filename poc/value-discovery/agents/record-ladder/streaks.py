"""Honest streak meter (I16). Run from the worktree root. Seeded. Writes results/streaks.json and results/streaks_2025.md.

Team win/loss streaks: null = each game is an independent coin with the team's own rate.
  Variant A: constant p = the team's season win share (exact probabilities by dynamic programming).
  Variant B: p per game from log5 on the two teams' Pythagorean shares plus 4% home edge (simulated, 1000 sims).
Hitting streaks: null = each game with an at-bat is a hit with p = 1-(1-BA)^AB using the batter's own season BA (simulated).
Official rule used: a game without an at-bat (walks, sacrifices only) neither extends nor breaks the streak.
"""
import json, pathlib, sys, zipfile
import numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import ladder as L
RNG = np.random.default_rng(16)
WD = L.WD; RES = L.RES
out = {}

# ---------- team streaks ----------
tg = pd.read_parquet(HERE / "scratch/team_game.parquet").sort_values(["season", "team", "date", "number"])
tt = pd.read_parquet(WD / "team_targets.parquet").set_index(["season", "team"])
tg["wp"] = tg.apply(lambda r: 0, axis=1) if False else 0.0

def longest(a):
	"""longest run of ones in a 1-D bool array"""
	best = cur = 0
	for x in a:
		cur = cur + 1 if x else 0
		best = max(best, cur)
	return best

def longest_sim(M):
	"""M: sims x games bool. longest run of True per sim"""
	cur = np.zeros(M.shape[0], int); best = cur.copy()
	for j in range(M.shape[1]):
		cur = np.where(M[:, j], cur + 1, 0); best = np.maximum(best, cur)
	return best

def p_run_at_least(n, p, k):
	"""exact P(a run of >=k successes in n Bernoulli(p) trials), DP over current run length"""
	st = np.zeros(k); st[0] = 1.0; hit = 0.0
	for _ in range(n):
		new = np.zeros(k); new[0] = (1 - p) * st.sum()
		new[1:] = p * st[:-1]; hit += p * st[-1]; st = new
	return hit

rows = []
for (y, t), d in tg.groupby(["season", "team"]):
	w = d.win.to_numpy() > 0.5
	rows.append({"season": y, "team": t, "n": len(d), "p": w.mean(), "W": longest(w), "Ls": longest(~w),
		"runs": 1 + int((w[1:] != w[:-1]).sum()), "lag1": float(np.corrcoef(w[1:], w[:-1])[0, 1])})
ts = pd.DataFrame(rows)
KS = [5, 7, 9, 11, 13, 15]
tab = []
for k in KS:
	pe = np.array([p_run_at_least(int(r.n), r.p, k) for r in ts.itertuples()])      # wins streak >= k
	pl = np.array([p_run_at_least(int(r.n), 1 - r.p, k) for r in ts.itertuples()])  # losing streak >= k
	ow, ol = (ts.W >= k).sum(), (ts.Ls >= k).sum()
	# is the observed count consistent? Poisson-binomial SD of count
	sd = float(np.sqrt((pe * (1 - pe)).sum())); sdl = float(np.sqrt((pl * (1 - pl)).sum()))
	tab.append({"k": k, "win_streak_team_seasons_observed": int(ow), "expected": round(float(pe.sum()), 1), "sd": round(sd, 1), "z": round((ow - pe.sum()) / sd, 2),
		"loss_streak_observed": int(ol), "loss_expected": round(float(pl.sum()), 1), "loss_sd": round(sdl, 1), "loss_z": round((ol - pl.sum()) / sdl, 2)})
out["team_streaks_variantA_constant_p"] = tab
# number-of-runs (Wald-Wolfowitz) and lag-1 autocorrelation vs null
ex_runs = 1 + 2 * (ts.n - 1) * ts.p * (1 - ts.p) * 1.0     # approximate expected number of runs under independence
sd_runs = np.sqrt(2 * ts.n * ts.p * (1 - ts.p) * (2 * ts.n * ts.p * (1 - ts.p) - 1) / (ts.n - 1)) if False else np.sqrt(2 * (ts.n - 1) * ts.p * (1 - ts.p) * (1 - 2 * ts.p * (1 - ts.p)) + 1e-9)
z = (ts.runs - ex_runs) / sd_runs
out["number_of_runs_test"] = {"mean_z_over_team_seasons": round(float(z.mean()), 3), "se_of_mean_z_under_null": round(float(1 / np.sqrt(len(ts))), 3), "share_beyond_1.96": round(float((z.abs() > 1.96).mean()), 3), "note": "approximate normal null for the number of W/L runs; z<0 = streakier than chance"}
out["mean_lag1_autocorrelation_of_results"] = {"observed": round(float(ts.lag1.mean()), 4), "under_null_about": round(float(-1 / (ts.n.mean() - 1)), 4), "se": round(float(ts.lag1.std() / np.sqrt(len(ts))), 4)}
# variant B: log5 + home edge
pyth = (tt.w_pyth / tt.g).to_dict()
tg["pt"] = [pyth[(s, t)] for s, t in zip(tg.season, tg.team)]; tg["po"] = [pyth[(s, t)] for s, t in zip(tg.season, tg.opp)]
a, b = tg.pt, tg.po; tg["p5"] = (a * (1 - b)) / (a * (1 - b) + b * (1 - a))
tg["p5"] = np.clip(tg.p5 + 0.04 * np.where(tg.home == 1, 1, -1) * 0.5 * 2 / 2, 0.02, 0.98)
# recentre each team-season so the mean game probability equals its actual share (uses the luck, to test only the order)
tabB = {k: [0.0, 0.0, 0] for k in KS}
tg["tag"] = list(zip(tg.season, tg.team))
for (y, t), d in tg.groupby("tag"):
	p = d.p5.to_numpy(); p = np.clip(p + (d.win.mean() - p.mean()), 0.02, 0.98)
	M = RNG.random((1000, len(p))) < p
	lw, ll = longest_sim(M), longest_sim(~M)
	for k in KS:
		tabB[k][0] += (lw >= k).mean(); tabB[k][1] += (ll >= k).mean()
out["team_streaks_variantB_log5_home_recentred_expected_counts"] = {str(k): {"win_expected": round(v[0], 1), "loss_expected": round(v[1], 1)} for k, v in tabB.items()}

# ---------- 2025 team streak table ----------
t25 = ts[ts.season == 2025].copy()
t25["P_win_streak_ge_obs_this_season"] = [p_run_at_least(int(r.n), r.p, int(r.W)) for r in t25.itertuples()]
t25["P_loss_streak_ge_obs_this_season"] = [p_run_at_least(int(r.n), 1 - r.p, int(r.Ls)) for r in t25.itertuples()]
# a 30-team league has 30 chances: P(at least one team that long) = 1-prod(1-P)
out["2025_longest_win_streaks"] = [(r.team, int(r.W), round(float(r.P_win_streak_ge_obs_this_season), 3)) for r in t25.sort_values("W", ascending=False).head(5).itertuples()]
out["2025_longest_loss_streaks"] = [(r.team, int(r.Ls), round(float(r.P_loss_streak_ge_obs_this_season), 3)) for r in t25.sort_values("Ls", ascending=False).head(5).itertuples()]
out["2025_league_chance_someone_has_win_streak_ge_observed_max"] = round(float(1 - np.prod(1 - t25.sort_values("W", ascending=False).P_win_streak_ge_obs_this_season.to_numpy())), 3)

# ---------- hitting streaks ----------
frames = []
for y in range(1998, 2026):
	with zipfile.ZipFile(WD / "retrosheet" / f"{y}plays.zip") as z:
		p = pd.read_csv(z.open(f"{y}plays.csv"), usecols=["gid", "batter", "pa", "ab", "single", "double", "triple", "hr", "date", "gametype"], low_memory=False)
	p = p[(p.gametype == "regular") & (p.pa == 1)]
	p["hit"] = p.single + p.double + p.triple + p.hr
	g = p.groupby(["batter", "gid"], as_index=False).agg(ab=("ab", "sum"), h=("hit", "sum"), date=("date", "first"))
	g["season"] = y; frames.append(g[g.ab > 0])     # only games with an at-bat count
bg = pd.concat(frames).sort_values(["season", "batter", "date", "gid"])
print("hitter-games", len(bg))
agg = bg.groupby(["season", "batter"]).agg(G=("ab", "size"), AB=("ab", "sum"), H=("h", "sum")).reset_index()
agg["ba"] = agg.H / agg.AB
q = agg[agg.AB >= 300].copy()
res = []
games = {k: (d.ab.to_numpy(), d.h.to_numpy() > 0) for k, d in bg.groupby(["season", "batter"])}
NS = 300
KH = [10, 15, 20, 25, 30]
for r in q.itertuples():
	ab, hit = games[(r.season, r.batter)]
	obs = longest(hit)
	p = 1 - (1 - r.ba) ** ab
	M = RNG.random((NS, len(ab))) < p
	sim = longest_sim(M)
	res.append((r.season, r.batter, r.ba, len(ab), obs, *[(sim >= k).mean() for k in KH], sim.mean()))
hs = pd.DataFrame(res, columns=["season", "batter", "ba", "G", "obs", *[f"p{k}" for k in KH], "sim_mean"])
tabH = []
for k in KH:
	o = (hs.obs >= k).astype(float); e = hs[f"p{k}"]
	d = o - e; bs = [d.to_numpy()[RNG.integers(0, len(d), len(d))].mean() for _ in range(500)]
	tabH.append({"k": k, "share_obs": round(float(o.mean()), 4), "share_expected": round(float(e.mean()), 4), "diff": round(float(d.mean()), 4), "ci": [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]})
out["hitting_streaks"] = {"player_seasons_300plus_AB": int(len(hs)), "table": tabH, "mean_longest_observed": round(float(hs.obs.mean()), 2), "mean_longest_simulated": round(float(hs.sim_mean.mean()), 2),
	"note": "BA used in the null is the season BA, which includes the streak itself, so the null is slightly generous to streaks"}
# real streakiness at the player level: within-player split (odd/even seasons not needed): correlation of (obs - sim_mean) in consecutive seasons
hs["ex"] = hs.obs - hs.sim_mean
a = hs.set_index(["season", "batter"]).ex; b = a.copy(); b.index = pd.MultiIndex.from_arrays([b.index.get_level_values(0) - 1, b.index.get_level_values(1)])
j = pd.concat([a.rename("x"), b.rename("n")], axis=1, join="inner").dropna()
bs = [np.corrcoef(j.x.to_numpy()[i], j.n.to_numpy()[i])[0, 1] for i in (RNG.integers(0, len(j), len(j)) for _ in range(500))]
out["hitting_streak_excess_year_to_year_r"] = [round(float(np.corrcoef(j.x, j.n)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3), int(len(j))]
# empirical 'happens to X% of hitters this good': by BA band
hs["band"] = pd.cut(hs.ba, [0, .24, .26, .28, .30, 1])
bandtab = {}
for bnd, d in hs.groupby("band", observed=True):
	bandtab[str(bnd)] = {"n": int(len(d)), **{f"obs_share_streak>={k}": round(float((d.obs >= k).mean()), 3) for k in (10, 15, 20)}, **{f"sim_share>={k}": round(float(d[f"p{k}"].mean()), 3) for k in (10, 15, 20)}}
out["by_ba_band"] = bandtab
# 2025 sanity check list
ppl = pd.concat([pd.read_csv(f, usecols=["key_retro", "name_first", "name_last"], low_memory=False) for f in sorted((WD / "register").glob("people-*.csv"))]).dropna(subset=["key_retro"]).drop_duplicates("key_retro").set_index("key_retro")
nm = lambda i: (str(ppl.name_first.get(i, "")) + " " + str(ppl.name_last.get(i, i))).strip()
h25 = hs[hs.season == 2025].sort_values("obs", ascending=False).head(10)
out["2025_top10_hitting_streaks"] = [(nm(r.batter), int(r.obs), round(float(r.ba), 3), int(r.G), round(float(getattr(r, f"p{min(KH, key=lambda k: abs(k - r.obs))}")), 3)) for r in h25.itertuples()]
# exact-ish P for the actual length: re-simulate with 5000 sims
top = []
for r in h25.itertuples():
	ab, hit = games[(2025, r.batter)]; p = 1 - (1 - r.ba) ** ab
	sim = longest_sim(RNG.random((5000, len(ab))) < p)
	# league-wide: among all 300+ AB hitters in 2025, expected number to reach this length
	top.append({"player": nm(r.batter), "streak": int(r.obs), "BA": round(float(r.ba), 3), "games_with_AB": int(r.G), "P_this_hitter_has_streak_ge_this_in_a_season": round(float((sim >= r.obs).mean()), 4)})
out["2025_top10_hitting_streaks"] = top
out["2025_hitters_300plus_AB"] = int((hs.season == 2025).sum())
(RES / "streaks.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
print(json.dumps(out, indent=1, default=float)[:6000])
