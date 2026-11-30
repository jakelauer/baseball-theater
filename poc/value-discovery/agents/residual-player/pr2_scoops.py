"""P-R2b: do first basemen change how often infielders are charged with throwing errors?

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr2_scoops.py

Chance = a ground ball (not a bunt) fielded first by the third baseman, shortstop or second baseman, that
ends either in a plain throw-out at first (fielding sequence "<f>3") or in a throwing error on the throw to
first charged to that fielder (event "E<f>/TH1..." or "E<f>/TH/..."), or in a receiving error charged to the
first baseman ("<f>E3..."). Outcome y = 1 for the thrower's throwing error.
The scorer charges a bad throw to the thrower; a first baseman who scoops more bad throws turns some of them
into outs, so his skill shows up as fewer errors charged to the men throwing to him. Nothing in our credit
gives him that today: it sits on the throwers.
Model: linear-probability crossed effects (season mean, thrower-season, first-baseman-season), fitted by
alternating shrunk means; shrinkage from method-of-moments signal variance. Reliability by odd/even game
dates (separately fitted), year to year (first basemen with 150+ chances both seasons), and year to year for
first basemen who changed teams (new throwers): the stability assumption applies there and is stated.
Run value of a throwing error versus the out: mean run-expectancy change of the same plays, per season.
"""
import sys
from pathlib import Path
import zipfile
import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = Path("poc/value-discovery/agents/residual-player")
RNG = np.random.default_rng(7)
VARIANT_TEAM_FE = len(sys.argv) > 1 and sys.argv[1] == "teamfe"
TAG = "_teamfe" if VARIANT_TEAM_FE else ""
rows = []
for y in range(1998, 2026):
	ev = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=["gid", "date", "dre", "pitteam", "f3", "f4", "f5", "f6", "site"])
	with zipfile.ZipFile(WARDATA / "retrosheet" / f"{y}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			r = pd.read_csv(f, usecols=["gid", "event", "ground", "bunt", "firstf", "fseq", "gametype"], dtype={"fseq": str, "event": str}, low_memory=False, encoding="latin-1")
	r = r[r.gametype == "regular"].reset_index(drop=True)
	assert len(r) == len(ev)
	ev["event"] = r.event.values; ev["ground"] = r.ground.values; ev["bunt"] = r.bunt.values
	ev["firstf"] = pd.to_numeric(r.firstf, errors="coerce").values; ev["fseq"] = r.fseq.fillna("").values
	g = ev[(ev.ground == 1) & (ev.bunt == 0) & ev.firstf.isin([4, 5, 6])].copy()
	f = g.firstf.astype(int).astype(str)
	evs = g.event.astype(str)
	out = (g.fseq == f + "3") & ~evs.str.contains("E", regex=False)
	te = (evs.str.slice(0, 2) == "E" + f) & (evs.str.slice(2, 7).isin(["/TH1/", "/TH/G"]) | evs.str.slice(2, 6).eq("/TH1"))
	re3 = evs.str.slice(0, 3) == f + "E3"
	g = g[out | te | re3].copy()
	g["y_th"] = te[g.index].astype(int); g["y_e3"] = re3[g.index].astype(int)
	g["thrower"] = np.select([g.firstf == 4, g.firstf == 5, g.firstf == 6], [g.f4, g.f5, g.f6])
	g["fb"] = g.f3; g["season"] = y; g["pos"] = g.firstf.astype(int)
	rows.append(g[["season", "gid", "date", "site", "pitteam", "thrower", "fb", "pos", "y_th", "y_e3", "dre"]])
	print(y, len(g), round(g.y_th.mean(), 4), round(g.y_e3.mean(), 4), flush=True)
c = pd.concat(rows, ignore_index=True)
c = c[c.season != 2020].reset_index(drop=True)
# keep only seasons whose stringers coded throwing errors ('/TH'): rate of TH errors per chance >= 0.9%
rate = c.groupby("season").y_th.mean()
GOOD = rate[rate >= 0.009].index
print("seasons kept:", list(GOOD))
c = c[c.season.isin(GOOD)].reset_index(drop=True)
# run value of a throwing error versus the out, same plays, per season
rv = c.groupby(["season", "y_th"]).dre.mean().unstack()
c["rv"] = c.season.map(rv[1] - rv[0])
print("run value of throwing error vs out: mean %.3f" % (rv[1] - rv[0]).mean())


def fit(t, iters=12, team_fe=VARIANT_TEAM_FE):
	"""Crossed shrunk effects: y = season-position mean + thrower-season + home scorer (site-season)
	+ first-baseman-season (+ unshrunk team-season effect in the strict variant, so a first baseman is
	compared only with his own team's other first basemen, and with the plays of his other teams)."""
	y = t.y_th.to_numpy().astype(float)
	base = t.groupby(["season", "pos"]).y_th.transform("mean").to_numpy()
	keys = {"thr": ((t.season.astype(str) + t.thrower.astype(str)).to_numpy(), KT),
			"site": ((t.season.astype(str) + t.site.astype(str)).to_numpy(), KS),
			"fb": ((t.season.astype(str) + t.fb.astype(str)).to_numpy(), KF)}
	if team_fe:
		keys["team"] = ((t.season.astype(str) + t.pitteam.astype(str)).to_numpy(), 0.0)
	eff = {k: np.zeros(len(t)) for k in keys}
	for _ in range(iters):
		for k, (key, kk) in keys.items():
			res = y - base - sum(v for kk2, v in eff.items() if kk2 != k)
			g = pd.Series(res).groupby(key)
			eff[k] = g.transform("sum").to_numpy() / (g.transform("size").to_numpy() + kk)
	e = pd.DataFrame({"season": t.season.values, "fb": t.fb.values, "team": t.pitteam.values, "eff": eff["fb"], "rv": t.rv.values})
	fbs = e.groupby(["season", "fb"]).agg(eff=("eff", "first"), n=("eff", "size"), team=("team", "first"), nteam=("team", "nunique"), rv=("rv", "mean"))
	th = pd.DataFrame({"season": t.season.values, "thr": t.thrower.values, "eff": eff["thr"]}).groupby(["season", "thr"]).agg(eff=("eff", "first"), n=("eff", "size"))
	return fbs.reset_index(), th.reset_index()


def tau2(t, key):
	y = t.y_th.to_numpy() - t.groupby(["season", "pos"]).y_th.transform("mean").to_numpy()
	g = pd.DataFrame({"y": y, "k": key}).groupby("k").y.agg(["mean", "size"])
	g = g[g["size"] >= 100]
	s2 = np.mean(y ** 2)
	return max(np.average(g["mean"] ** 2, weights=g["size"]) - s2 / g["size"].mean(), 1e-8), s2


t2f, s2 = tau2(c, (c.season.astype(str) + c.fb.astype(str)).to_numpy())
t2t, _ = tau2(c, (c.season.astype(str) + c.thrower.astype(str)).to_numpy())
t2s, _ = tau2(c, (c.season.astype(str) + c.site.astype(str)).to_numpy())
KF, KT, KS = s2 / t2f, s2 / t2t, s2 / t2s
print("site (scorer) signal SD %.4f k %.0f" % (t2s ** .5, KS))
print("raw signal SD per chance: 1B %.4f  thrower %.4f ; k 1B %.0f thrower %.0f" % (t2f ** .5, t2t ** .5, KF, KT))
fbs, th = fit(c)


def r_b(x, y, cl, B=1000):
	r = np.corrcoef(x, y)[0, 1]
	u, inv = np.unique(cl, return_inverse=True)
	bs = []
	for _ in range(B):
		pick = RNG.integers(0, len(u), len(u)); w = np.bincount(pick, minlength=len(u))[inv]
		mx, my = np.average(x, weights=w), np.average(y, weights=w)
		bs.append(np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2)))
	return r, np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(x)


out = {}
# split-half by game-date parity, fitted separately
c["half"] = (pd.to_datetime(c.date.astype(str)).dt.dayofyear % 2).to_numpy()
fa, _ = fit(c[c.half == 0].reset_index(drop=True)); fb_, _ = fit(c[c.half == 1].reset_index(drop=True))
m = fa.merge(fb_, on=["season", "fb"], suffixes=("_a", "_b"))
for era, q in (("fit", m[m.season <= 2014]), ("test", m[m.season >= 2015])):  # fit 2000-2014, test 2016-2025 (coded seasons)
	q = q[(q.n_a >= 150) & (q.n_b >= 150)]
	out["split_half_1B_" + era] = r_b(q.eff_a.to_numpy(), q.eff_b.to_numpy(), q.fb.to_numpy())
# throwers' split-half for comparison
# year to year, all and movers
nx = fbs.copy(); nx["season"] -= 1
p = fbs.merge(nx, on=["season", "fb"], suffixes=("", "_n"))
p = p[(p.n >= 300) & (p.n_n >= 300)]  # only seasons both kept and adjacent survive the merge
for era, q in (("fit", p[p.season + 1 <= 2014]), ("test", p[p.season + 1 >= 2015])):
	out["y2y_1B_" + era] = r_b(q.eff.to_numpy(), q.eff_n.to_numpy(), q.fb.to_numpy())
mv = p[(p.nteam == 1) & (p.nteam_n == 1) & (p.team != p.team_n)]
st = p[(p.nteam == 1) & (p.nteam_n == 1) & (p.team == p.team_n)]
out["y2y_1B_movers"] = r_b(mv.eff.to_numpy(), mv.eff_n.to_numpy(), mv.fb.to_numpy())
out["y2y_1B_stayers"] = r_b(st.eff.to_numpy(), st.eff_n.to_numpy(), st.fb.to_numpy())
# own receiving errors vs his scoop effect (is it the same skill?)
e3 = c.groupby(["season", "fb"]).y_e3.mean().rename("e3")
q = fbs.merge(e3.reset_index(), on=["season", "fb"]); q = q[q.n >= 300]
out["r_scoop_vs_own_E3"] = r_b(q.eff.to_numpy(), q.e3.to_numpy(), q.fb.to_numpy())
# size in runs: errors avoided per season x run value; true SD from reliability
reg = fbs[fbs.n >= 300]
rel = out["y2y_1B_test"][0]
sd_runs = np.sqrt(t2f) * reg.n.mean() * reg.rv.mean()
out["true_sd_runs_per_regular_season"] = (sd_runs, np.sqrt(t2f), reg.n.mean(), reg.rv.mean())
# credited spread (after shrinkage) in runs for regulars
reg = reg.assign(runs=-reg.eff * reg.n * reg.rv)
out["shrunk_runs_sd_regulars"] = (reg.runs.std(), reg.runs.min(), reg.runs.max(), len(reg))
# share of throwers' throwing-error credit that belongs to the first baseman: variance share of 1B effect
# in the thrower's charged errors, per regular thrower season
_, th = fit(c)
out["share_of_thrower_error_variance_from_1B"] = t2f / (t2f + t2t)
# placebo: shuffle first basemen within season-team (who played first that game is replaced at random)
sh = c.copy()
sh["fb"] = sh.groupby(["season", "pitteam"]).fb.transform(lambda s: s.sample(frac=1, random_state=3).to_numpy())
pa_, _ = fit(sh[sh.half == 0].reset_index(drop=True)); pb_, _ = fit(sh[sh.half == 1].reset_index(drop=True))
mm = pa_.merge(pb_, on=["season", "fb"], suffixes=("_a", "_b")); mm = mm[(mm.n_a >= 150) & (mm.n_b >= 150)]
out["placebo_split_half_shuffled_within_team"] = r_b(mm.eff_a.to_numpy(), mm.eff_b.to_numpy(), mm.fb.to_numpy(), 300)
for k, v in out.items():
	print(k, np.round(v, 4))
pd.Series({k: str(np.round(v, 4)) for k, v in out.items()}).to_csv(HERE / f"results/pr2_scoops{TAG}.csv")
reg2 = reg.sort_values("runs")
reg2[reg2.season >= 2015][["season", "fb", "team", "n", "runs"]].iloc[np.r_[0:10, -10:0]].round(2).to_csv(HERE / f"results/pr2_scoops_top_bottom10_2015_25{TAG}.csv", index=False)
