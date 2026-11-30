"""Idea 3: holding runners buys double plays.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/hold.py
Trait H (per pitcher-season): steal attempts of second per chance (runner on first, second open) minus what those runners attempt against everyone else.
Predictor: the pitcher's H from his OTHER seasons, so the same plays are never on both sides.
Outcomes with a runner on first: double play on a ground ball under two outs; first-to-third on a single; scoring from first on a double.
Specification fixed on 1998-2014; the same specification is then fitted on 2015-2025 (bootstrap over pitchers). Savant 2023-2025 adds ball quality and sprint speed."""
import sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/r3-test-choices")
from lib import *
import json

out = {}
cols = ["season", "gid", "seq", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand", "pitches", "pa", "ground", "bunt", "gdp", "sb2", "cs2", "outs_pre", "br1_pre", "br2_pre", "br3_pre",
	"br3_post", "single", "double", "run1", "brout1", "runs", "rte", "s_pre", "s_post"]
d = add_re(load(cols))
on1 = d.br1_pre.notna() & d.br2_pre.isna()
d["att"] = ((d.sb2 == 1) | (d.cs2 == 1)).astype(float) * on1
d["opp"] = (on1 & ((d.pa == 1) | (d.att == 1))).astype(float)
o = d[d.opp == 1][["season", "pitcher", "br1_pre", "att"]].rename(columns={"br1_pre": "runner"})
lg = o.groupby("season").att.mean().rename("lg")
r = o.groupby(["season", "runner"]).att.agg(["sum", "count"]).rename(columns={"sum": "ra", "count": "ro"}).reset_index()
rp = o.groupby(["season", "runner", "pitcher"]).att.agg(["sum", "count"]).rename(columns={"sum": "a", "count": "n"}).reset_index()
rp = rp.merge(r, on=["season", "runner"]).merge(lg, on="season")
KR = 20.0
rp["exp"] = rp.n * (rp.ra - rp.a + KR * rp.lg) / (rp.ro - rp.n + KR)
ps = rp.groupby(["season", "pitcher"]).agg(att=("a", "sum"), exp=("exp", "sum"), opp=("n", "sum")).reset_index()
ps["H"] = (ps.att - ps.exp) / ps.opp
tot = ps.groupby("pitcher").agg(A=("att", "sum"), E=("exp", "sum"), O=("opp", "sum")).reset_index()
ps = ps.merge(tot, on="pitcher")
ps["H_other"] = np.where(ps.O - ps.opp >= 150, (ps.A - ps.att - (ps.E - ps.exp)) / (ps.O - ps.opp).clip(lower=1), np.nan)
q = ps[(ps.opp >= 100) & ps.H_other.notna()]
out["trait"] = {"pitcher-seasons with 100+ chances and 150+ chances in other seasons": int(len(q)), "sd of H (same season)": round(float(q.H.std()), 4), "sd of H from other seasons": round(float(q.H_other.std()), 4),
	"r same season vs other seasons": round(corr(q.H, q.H_other), 3), "league attempt rate per chance": round(float(o.att.mean()), 4)}
print(out["trait"], flush=True)
# speed proxy for batter and runner: the player's season attempt rate as a runner on first, shrunk
r["spd"] = (r.ra + KR * r.season.map(lg)) / (r.ro + KR) - r.season.map(lg)
spd = r[["season", "runner", "spd"]]

g = d[(d.pa == 1) & d.br1_pre.notna()].copy(); del d
g = g.merge(ps[["season", "pitcher", "H", "H_other", "opp"]].rename(columns={"opp": "hopp"}), on=["season", "pitcher"], how="left")
g = g.merge(spd.rename(columns={"runner": "br1_pre", "spd": "spd_r"}), on=["season", "br1_pre"], how="left").merge(spd.rename(columns={"runner": "batter", "spd": "spd_b"}), on=["season", "batter"], how="left")
g[["spd_r", "spd_b"]] = g[["spd_r", "spd_b"]].fillna(0.0)
g["going"] = g.pitches.fillna("").astype(str).str.contains(r">[A-Z]$").astype(float)
g["o1"] = (g.outs_pre == 1).astype(float); g["on2"] = g.br2_pre.notna().astype(float); g["on3"] = g.br3_pre.notna().astype(float)
g["same"] = (g.bathand == g.pithand).astype(float); g["lhb"] = (g.bathand == "L").astype(float); g["lhp"] = (g.pithand == "L").astype(float)
g["first3"] = ((g.br3_post == g.br1_pre) | g.run1.notna()).astype(float); g["scores1"] = g.run1.notna().astype(float)

def wlogit(X, y, w, it=25):
	b = np.zeros(X.shape[1])
	for _ in range(it):
		p = 1 / (1 + np.exp(-(X @ b))); gr = X.T @ (w * (y - p)); Hm = (X * (w * p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(len(b))
		st = np.linalg.solve(Hm, gr); b += st
		if np.abs(st).max() < 1e-7: break
	return b

def fit(df, y, xs, hcol="H_other", nb=200, logit=True):
	"""Coefficient on the hold trait with a pitcher-clustered bootstrap; also the average change in probability per unit of H."""
	df = df[df[hcol].notna()]
	X = np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in xs] + [df[hcol].to_numpy(float)]); yy = df[y].to_numpy(float)
	pk = pd.factorize(df.pitcher)[0]; npit = pk.max() + 1
	def f(i):
		w = np.bincount(i, minlength=npit)[pk].astype(float)
		if logit:
			b = wlogit(X, yy, w); p = 1 / (1 + np.exp(-(X @ b))); return b[-1] * float((w * p * (1 - p)).sum() / w.sum())
		return np.linalg.lstsq(X * np.sqrt(w)[:, None], yy * np.sqrt(w), rcond=None)[0][-1]
	return boot_stat(f, npit, nb) + [int(len(df)), int(npit)]

base = ["o1", "on2", "on3", "same", "lhb", "lhp", "spd_r", "spd_b"]
dpg = g[(g.ground == 1) & (g.bunt == 0) & (g.outs_pre < 2)]
sg = g[(g.single == 1) & g.br2_pre.isna()]; db = g[(g.double == 1)]
R = {}
for nm, m in [("fit 1998-2014", lambda x: x.season <= 2014), ("test 2015-2025 ex 2020", lambda x: (x.season >= 2015) & (x.season != 2020))]:
	R[nm] = {"double play per grounder: effect per unit of H (attempts per chance), no 'runner going' control": fit(dpg[m(dpg)], "gdp", base),
		"double play per grounder: with 'runner going on the pitch' in the model": fit(dpg[m(dpg)], "gdp", base + ["going"]),
		"double play per grounder: runner not going only": fit(dpg[m(dpg) & (dpg.going == 0)], "gdp", base),
		"runner going on the pitch (grounders): effect per unit of H": fit(dpg[m(dpg)], "going", base),
		"first to third (or home) on a single: effect per unit of H": fit(sg[m(sg)], "first3", ["o1", "on3", "lhb", "lhp", "spd_r"], logit=False),
		"scores from first on a double: effect per unit of H": fit(db[m(db)], "scores1", ["o1", "on2", "on3", "lhb", "lhp", "spd_r"], logit=False)}
	e = dpg[m(dpg)]
	R[nm]["double play rate on these grounders / with runner going / not going"] = [round(float(e.gdp.mean()), 4), round(float(e[e.going == 1].gdp.mean()), 4), round(float(e[e.going == 0].gdp.mean()), 4), "share going", round(float(e.going.mean()), 4)]
	print(nm, json.dumps(R[nm])[:1500], flush=True)
out["retrosheet"] = R

# quartiles as r3-social's probe did (same-season H, 2010-2025 ex 2020) and with other-season H
pq_ = dpg[(dpg.season >= 2010) & (dpg.season != 2020) & dpg.H_other.notna()]
ag = pq_.groupby(["season", "pitcher", "pithand"]).agg(n=("gdp", "size"), dp=("gdp", "mean"), H=("H", "first"), Ho=("H_other", "first")).reset_index(); ag = ag[ag.n >= 40]
Q = {}
for hand in ("R", "L"):
	a = ag[ag.pithand == hand]
	for col in ("H", "Ho"):
		qs = pd.qcut(a[col], 4, labels=False)
		Q[f"{hand}HP by quartile of {'same-season' if col == 'H' else 'other-season'} H: double plays per grounder (low H = holds well)"] = [round(float(np.average(a[qs == k].dp, weights=a[qs == k].n)), 4) for k in range(4)] + [int(len(a))]
out["quartiles"] = Q
print(Q, flush=True)

# value in runs: per pitcher-season, the hold effect on his double-play grounders x the run value of a double play against the same grounder without one
dp_val = float(dpg[dpg.gdp == 1].dre.mean() - dpg[dpg.gdp == 0].dre.mean())
beta = np.mean([R[k]["double play per grounder: effect per unit of H (attempts per chance), no 'runner going' control"][0] for k in R])
pv = dpg.groupby(["season", "pitcher"]).agg(n=("gdp", "size"), H=("H", "first"), hopp=("hopp", "first")).reset_index()
pv = pv[pv.hopp >= 100]
pv["runs_saved"] = beta * pv.H * pv.n * (-dp_val)             # extra double plays (beta * H * grounders; beta and a good H are both negative) x runs a double play takes from the offence
V = {"run value of a double play against no double play on these grounders (offence)": round(dp_val, 3), "effect used (average of the two periods)": round(float(beta), 4),
	"pitcher-seasons (100+ chances)": int(len(pv)), "sd runs per pitcher-season": round(float(pv.runs_saved.std()), 3), "largest": round(float(pv.runs_saved.max()), 2), "smallest": round(float(pv.runs_saved.min()), 2),
	"sd among 150+ double-play grounders (heavy-use starters)": round(float(pv[pv.n >= 150].runs_saved.std()), 3)}
big = pv[pv.season == 2025].sort_values("runs_saved")
V["2025 most runs saved by the hold (top 3) / most given up (bottom 3)"] = [big.tail(3)[["pitcher", "n", "H", "runs_saved"]].round(3).to_dict("records"), big.head(3)[["pitcher", "n", "H", "runs_saved"]].round(3).to_dict("records")]
out["value"] = V
print(V, flush=True)

# follows the pitcher? double plays per grounder above expectation (no hold term), adjacent seasons, pitchers who stayed against pitchers who changed clubs
X = np.column_stack([np.ones(len(dpg))] + [dpg[c].to_numpy(float) for c in base]); b0 = wlogit(X, dpg.gdp.to_numpy(float), np.ones(len(dpg)))
dpg = dpg.assign(res=dpg.gdp - 1 / (1 + np.exp(-(X @ b0))))
pr = dpg.groupby(["season", "pitcher"]).agg(res=("res", "mean"), n=("res", "size"), team=("pitteam", lambda s_: s_.mode().iloc[0]), nteam=("pitteam", "nunique")).reset_index()
pr = pr[(pr.n >= 60) & (pr.nteam == 1)]; b_ = pr.copy(); b_["season"] -= 1
mm = pr.merge(b_, on=["pitcher", "season"], suffixes=("", "_n")); mm = mm[~mm.season.isin([2019, 2020])]
def rci(x):
	a, b2 = x.res.to_numpy(), x.res_n.to_numpy(); return boot_stat(lambda i: corr(a[i], b2[i]), len(x), 1000) + [int(len(x))]
out["double plays per grounder above expectation, year to year (60+ grounders, one club each year)"] = {"stayed": rci(mm[mm.team == mm.team_n]), "changed clubs": rci(mm[mm.team != mm.team_n])}
print(out["double plays per grounder above expectation, year to year (60+ grounders, one club each year)"], flush=True)

# ---- Savant 2023-2025: ball quality and sprint speed in the model
sc = ["game_type", "game_year", "events", "bb_type", "on_1b", "on_2b", "on_3b", "outs_when_up", "launch_speed", "launch_angle", "hc_x", "hc_y", "batter", "pitcher", "stand", "p_throws"]
s = pd.concat([pd.read_parquet(f"poc/value-discovery/data/savant_pitch/{y}.parquet", columns=sc) for y in (2023, 2024, 2025)], ignore_index=True)
s = s[(s.game_type == "R") & s.events.notna() & (s.bb_type == "ground_ball") & s.on_1b.notna() & (s.outs_when_up < 2) & s.launch_speed.notna() & s.hc_x.notna()].copy()
s["dp"] = s.events.isin(["grounded_into_double_play", "double_play"]).astype(float)
ppl = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], low_memory=False) for f in glob.glob(W + "/register/people-*.csv")]).dropna()
ppl["key_mlbam"] = ppl.key_mlbam.astype("int64")
hs = ps[ps.season.isin([2023, 2024, 2025])][["season", "pitcher", "H_other", "H"]].merge(ppl, left_on="pitcher", right_on="key_retro")[["season", "key_mlbam", "H_other", "H"]].rename(columns={"season": "game_year", "key_mlbam": "pitcher"})
s["pitcher"] = s.pitcher.astype("int64"); s = s.merge(hs, on=["game_year", "pitcher"], how="left")
sp = pd.concat([pd.read_csv(f"{W}/savant/sprint_{y}.csv", usecols=["player_id", "sprint_speed"]).assign(game_year=y) for y in (2023, 2024, 2025)])
s["on_1b"] = s.on_1b.astype("int64"); s["batter"] = s.batter.astype("int64")
s = s.merge(sp.rename(columns={"player_id": "on_1b", "sprint_speed": "sr"}), on=["game_year", "on_1b"], how="left").merge(sp.rename(columns={"player_id": "batter", "sprint_speed": "sb"}), on=["game_year", "batter"], how="left")
s["sr"] = (s.sr - 27).fillna(0); s["sb"] = (s.sb - 27).fillna(0); s["ev"] = (s.launch_speed - 88) / 10; s["ev2"] = s.ev ** 2
ang = np.degrees(np.arctan2(s.hc_x - 125.42, 198.27 - s.hc_y)); s["mid"] = (np.abs(ang) < 15).astype(float); s["pull3b"] = (ang < -15).astype(float)
s["o1"] = (s.outs_when_up == 1).astype(float); s["on2"] = s.on_2b.notna().astype(float); s["on3"] = s.on_3b.notna().astype(float); s["lhb"] = (s.stand == "L").astype(float); s["lhp"] = (s.p_throws == "L").astype(float)
SV = {"grounders": int(len(s)), "with a pitcher hold trait from other seasons": int(s.H_other.notna().sum()), "double-play rate": round(float(s.dp.mean()), 4)}
SV["effect per unit of H, state and hands only"] = fit(s, "dp", ["o1", "on2", "on3", "lhb", "lhp"])
SV["effect per unit of H, adding exit speed, direction, batter and runner sprint speed"] = fit(s, "dp", ["o1", "on2", "on3", "lhb", "lhp", "ev", "ev2", "mid", "pull3b", "sr", "sb"])
# is the hold trait tied to the kind of grounder the pitcher gets? (the confound the probe could not see)
sa = s[s.H_other.notna()].groupby("pitcher").agg(H=("H_other", "mean"), ev=("launch_speed", "mean"), mid=("mid", "mean"), n=("dp", "size")); sa = sa[sa.n >= 60]
SV["pitchers with 60+ such grounders: r of H with mean exit speed / share up the middle"] = [round(corr(sa.H, sa.ev), 3), round(corr(sa.H, sa.mid), 3), int(len(sa))]
out["savant"] = SV
print(SV, flush=True)
dump("hold", out)
