"""Idea 2: the infield-in exchange (a defensive choice the batter and the runner on third are credited / charged for).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/infield.py
Part 1, Retrosheet 1998-2025: ground balls with under two outs, runner on third or not, by a state proxy for 'infield in' (7th inning or later, margin of one run or less).
Part 2, Savant 2023-2025: the measured alignment flag (if_fielding_alignment == 'Strategic') on the same plays, with exit speed and runner sprint speed.
Part 3: how much credit an alignment-blind baseline misplaces per player-season, and who holds it."""
import sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/r3-test-choices")
from lib import *
import json

out = {}
cols = ["season", "gid", "inning", "score_v", "score_h", "batter", "pa", "ground", "bunt", "single", "double", "triple", "outs_pre", "br1_pre", "br2_pre", "br3_pre", "run3", "brout3", "runs", "rte", "s_pre", "s_post", "gdp"]
d = add_re(load(cols))
g = d[(d.pa == 1) & (d.ground == 1) & (d.bunt == 0) & (d.outs_pre < 2)].copy(); del d
g["r3"] = g.br3_pre.notna(); g["hit"] = (g.single + g.double + g.triple > 0).astype(float)
g["score3"] = g.run3.notna().astype(float); g["out3"] = (g.brout3 > 0).astype(float)
mar = (g.score_v - g.score_h).abs()
g["sit"] = np.where((g.inning >= 7) & (mar <= 1), "close_late", np.where(mar >= 4, "blowout", "other"))
R = {}
for nm, m in [("fit 1998-2014", g.season <= 2014), ("test 2015-2025 ex 2020", (g.season >= 2015) & (g.season != 2020))]:
	e = g[m]; R[nm] = {}
	for r3 in (True, False):
		for sit in ("close_late", "blowout"):
			x = e[(e.r3 == r3) & (e.sit == sit)]
			R[nm][f"runner on third={r3} | {sit}"] = {"n": int(len(x)), "hit rate": round(float(x.hit.mean()), 4), "runner scores": round(float(x.score3.mean()), 4) if r3 else None,
				"runner out at home": round(float(x.out3.mean()), 4) if r3 else None, "double play": round(float(x.gdp.mean()), 4), "RE24 of the play": round(float(x.dre.mean()), 4)}
	def did(col):
		a = [e[(e.r3 == r) & (e.sit == s_)][col].to_numpy() for r in (True, False) for s_ in ("close_late", "blowout")]
		rng = np.random.default_rng(SEED); f = lambda v: (v[0].mean() - v[1].mean()) - (v[2].mean() - v[3].mean())
		bs = [f([v[rng.integers(0, len(v), len(v))] for v in a]) for _ in range(500)]
		return [round(float(f(a)), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
	R[nm]["difference in differences (close-late minus blowout, runner on third minus not)"] = {"hit rate": did("hit"), "RE24 of the play": did("dre"), "double play": did("gdp")}
	x = e[e.r3]; a = x[x.sit == "close_late"].score3.to_numpy(); b = x[x.sit == "blowout"].score3.to_numpy()
	rng = np.random.default_rng(SEED)
	bs = [a[rng.integers(0, len(a), len(a))].mean() - b[rng.integers(0, len(b), len(b))].mean() for _ in range(500)]
	R[nm]["runner scores, close-late minus blowout"] = [round(float(a.mean() - b.mean()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
	R[nm]["such grounders per season (runner on third, under two outs): all / close-late"] = [round(len(x) / e.season.nunique(), 0), round((x.sit == "close_late").sum() / e.season.nunique(), 0)]
out["retrosheet_proxy"] = R
print(json.dumps(R, indent=0)[:3000], flush=True)

# ---- Savant: measured alignment
sc = ["game_type", "game_year", "game_pk", "events", "bb_type", "if_fielding_alignment", "on_3b", "on_2b", "on_1b", "outs_when_up", "inning", "bat_score", "fld_score", "post_bat_score", "launch_speed", "launch_angle",
	"estimated_ba_using_speedangle", "delta_run_exp", "batter", "hc_x", "hc_y", "home_team", "away_team", "inning_topbot"]
s = pd.concat([pd.read_parquet(f"poc/value-discovery/data/savant_pitch/{y}.parquet", columns=sc) for y in (2023, 2024, 2025)], ignore_index=True)
s = s[(s.game_type == "R") & s.events.notna() & (s.bb_type == "ground_ball") & (s.outs_when_up < 2) & s.if_fielding_alignment.notna()].copy()
s["r3"] = s.on_3b.notna(); s["strat"] = (s.if_fielding_alignment == "Strategic").astype(float)
s["hit"] = s.events.isin(["single", "double", "triple"]).astype(float)
s["scored"] = ((s.post_bat_score - s.bat_score) >= 1).astype(float)
s["cl"] = (s.inning >= 7) & ((s.bat_score - s.fld_score).abs() <= 1)
s["dp"] = s.events.isin(["grounded_into_double_play", "double_play"]).astype(float)
S = {"share 'Strategic' by situation": {f"runner on third={r} close-late={c}": [round(float(x.strat.mean()), 3), int(len(x))] for (r, c), x in s.groupby(["r3", "cl"])}}
s["on1"] = s.on_1b.notna().astype(float); s["on2"] = s.on_2b.notna().astype(float)
t = s[s.r3].copy()
ppl = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "name_last", "name_first"], low_memory=False) for f in glob.glob(W + "/register/people-*.csv")]).dropna(subset=["key_mlbam"])
spd = pd.concat([pd.read_csv(f"{W}/savant/sprint_{y}.csv", usecols=["player_id", "sprint_speed"]).assign(game_year=y) for y in (2023, 2024, 2025)]).rename(columns={"player_id": "on_3b"})
t["on_3b"] = t.on_3b.astype("int64"); t = t.merge(spd, on=["game_year", "on_3b"], how="left")
t["spd"] = (t.sprint_speed - 27.0).fillna(0.0); t["ev"] = ((t.launch_speed - 85.0) / 10).fillna(0.0); t["xba"] = t.estimated_ba_using_speedangle.fillna(t.estimated_ba_using_speedangle.mean())
S["runner on third, under two outs, grounders 2023-2025"] = {a: {"n": int(len(x)), "hit rate": round(float(x.hit.mean()), 4), "expected hit rate from speed and angle": round(float(x.xba.mean()), 4), "runner scores": round(float(x.scored.mean()), 4),
	"double play": round(float(x.dp.mean()), 4), "run value (Savant)": round(float(x.delta_run_exp.mean()), 4), "exit speed": round(float(x.launch_speed.mean()), 1)} for a, x in t.groupby("if_fielding_alignment")}
S["same, no runner on first (no double play in order)"] = {a: {"n": int(len(x)), "hit rate": round(float(x.hit.mean()), 4), "expected hit rate from speed and angle": round(float(x.xba.mean()), 4), "runner scores": round(float(x.scored.mean()), 4),
	"run value (Savant)": round(float(x.delta_run_exp.mean()), 4)} for a, x in t[t.on1 == 0].groupby("if_fielding_alignment")}
ts = t[t.if_fielding_alignment != "Infield shade"]
def ols(y, Xc):
	X = np.column_stack([np.ones(len(ts))] + [ts[c_].to_numpy(float) for c_ in Xc]); yy = ts[y].to_numpy(float)
	gk = pd.factorize(ts.game_pk)[0]; ng = gk.max() + 1
	def f(i):
		w = np.bincount(i, minlength=ng)[gk].astype(float)
		return np.linalg.lstsq(X * np.sqrt(w)[:, None], yy * np.sqrt(w), rcond=None)[0][1]
	return boot_stat(f, ng, 300)
S["effect of 'Strategic' against 'Standard' (runner on third, under two outs), game-clustered bootstrap"] = {
	"hit rate, raw": ols("hit", ["strat"]), "hit rate, given expected hit rate, outs, runners on first and second, close-late": ols("hit", ["strat", "xba", "outs_when_up", "on1", "on2", "cl"]),
	"runner scores, raw": ols("scored", ["strat"]), "runner scores, given exit speed, runner sprint speed, outs, runners on first and second, close-late": ols("scored", ["strat", "ev", "spd", "outs_when_up", "on1", "on2", "cl"]),
	"run value, raw": ols("delta_run_exp", ["strat"]), "run value, given exit speed, outs, runners on first and second, close-late": ols("delta_run_exp", ["strat", "ev", "outs_when_up", "on1", "on2", "cl"])}
X = np.column_stack([np.ones(len(ts)), ts.strat, ts.ev, ts.spd, ts.outs_when_up, ts.cl.astype(float), ts.on1, ts.on2]); bb = np.linalg.lstsq(X, ts.scored.to_numpy(float), rcond=None)[0]
S["runner scores: per ft/s of his sprint speed (same model)"] = round(float(bb[3]), 4)
out["savant"] = S
print(json.dumps(S, indent=0)[:3500], flush=True)

# ---- sizes: credit an alignment-blind baseline misplaces. For each grounder with a runner on third and under two outs: expected result given alignment minus expected result blind.
t["k"] = t.outs_when_up.astype(int) * 4 + t.on1.astype(int) * 2 + t.on2.astype(int)   # outs and the other runners: the alignment is compared inside the same base-out state
for v in ["scored", "hit", "delta_run_exp"]:
	t["a_" + v] = t.groupby(["k", "if_fielding_alignment"])[v].transform("mean") - t.groupby("k")[v].transform("mean")
# runner on third: an aligned baseline expects fewer scores with the infield in, so a blind one debits him by this many runs (score vs hold ~ the run itself)
run_val = float(t[t.scored == 1].delta_run_exp.mean() - t[t.scored == 0].delta_run_exp.mean())
t["runner_misplaced"] = -t.a_scored * run_val * 0.85          # 0.85 = the lab's runner share of advancement beyond the usual
t["batter_misplaced"] = -(t.a_delta_run_exp) - t.runner_misplaced  # the rest of the alignment's effect on the play sits with the batter
rs = t.groupby(["game_year", "on_3b"]).agg(n=("scored", "size"), mis=("runner_misplaced", "sum"), strat=("strat", "mean"), sc=("scored", "mean")).reset_index()
bs_ = t.groupby(["game_year", "batter"]).agg(n=("scored", "size"), mis=("batter_misplaced", "sum")).reset_index()
Z = {"grounders with runner on third and under two outs per season": round(len(t) / 3, 0), "value of scoring against not, on these plays (runs)": round(run_val, 3),
	"runner-seasons": int(len(rs)), "sd of misplaced runner credit (runs/season)": round(float(rs.mis.std()), 3), "max abs": round(float(rs.mis.abs().max()), 2), "mean chances for runners with any": round(float(rs.n.mean()), 1),
	"sd of misplaced batter credit (runs/season)": round(float(bs_.mis.std()), 3), "max abs batter": round(float(bs_.mis.abs().max()), 2),
	"league total moved per season (sum of absolute play shifts, runs)": round(float(t.a_delta_run_exp.abs().sum() / 3), 1)}
# player-level check: runner-seasons with 8+ chances: does the runner's score rate fall with his share of chances played infield-in?
r8 = rs[rs.n >= 8]
Z["runner-seasons with 8+ chances: r of score rate with share of chances played infield-in"] = [round(corr(r8.sc, r8.strat), 3), int(len(r8))]
nm = ppl.assign(name=ppl.name_first.astype(str) + " " + ppl.name_last.astype(str))[["key_mlbam", "name"]]
r25 = rs[rs.game_year == 2025].merge(nm, left_on="on_3b", right_on="key_mlbam", how="left").sort_values("mis")
Z["2025 runners most under-credited by a blind baseline (top 3) and most over-credited (bottom 3)"] = [r25.tail(3)[["name", "n", "strat", "mis"]].round(3).to_dict("records"), r25.head(3)[["name", "n", "strat", "mis"]].round(3).to_dict("records")]
# team (manager) line: run expectancy the defence gives up by choosing the alignment, per fielding team-season (it buys win probability, not runs)
t["fteam"] = np.where(t.inning_topbot == "Top", t.home_team, t.away_team)
tm = t.groupby(["game_year", "fteam"]).agg(n=("strat", "size"), strat=("strat", "sum"), given=("a_delta_run_exp", "sum")).reset_index()
Z["fielding team-season: mean infield-in grounders, mean run expectancy given up by the alignment choice (runs), sd"] = [round(float(tm.strat.mean()), 1), round(float(tm.given.mean()), 2), round(float(tm.given.std()), 2)]
a_ = tm.copy(); a_["game_year"] -= 1; mm = tm.merge(a_, on=["game_year", "fteam"], suffixes=("", "_n")); tm["rate"] = tm.strat / tm.n
a_ = tm.copy(); a_["game_year"] -= 1; mm = tm.merge(a_, on=["game_year", "fteam"], suffixes=("", "_n"))
Z["year-to-year r of a team's infield-in share on these plays"] = [round(corr(mm.rate, mm.rate_n), 3), int(len(mm))]
out["sizes"] = Z
print(json.dumps(Z, indent=0), flush=True)
dump("infield", out)
