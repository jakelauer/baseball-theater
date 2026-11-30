"""Adversarial re-derivation of r3-test-choices' intentional-walk numbers with independent code.
Source: the prior study's processed events ($WARDATA/events/<year>.parquet; its own season RE table `re_pre`, `dre`),
NOT r3-test-choices' scratch tables. Run from the worktree root:
  nice -n 19 python3 poc/value-discovery/agents/adv-r3tests/ibb_check.py
Builds:
 1. per-walk table credit (dre of the intentional walk);
 2. three counterfactuals for "his own bat in that state":
    K_rate  : his season RE24 per non-IBB PA (no state scaling; the naive version)
    K_mix   : his season outcome mix (non-IBB PAs) priced at the league's value of each outcome in THAT season and base-out state
    K_sit   : what he actually earned when pitched to in the same kind of spot (first base open, runner in scoring
              position, same season), measured above the league's state means: includes being pitched around
 3. what happens after the walk (runs to the end of the inning above the pre-walk table), split by later hitters;
 4. the conservation identity: per half inning, the sum of dre equals runs scored minus the table value at the start;
 5. the 2022 universal-DH difference in differences for slot-8 ordered walks (AL vs NL batting team), bootstrap over hitters;
    rule-based version (treated = games where the batting team's pitcher batted);
 6. 2022-2025 sizes (what remains after the DH)."""
import json, pathlib
import numpy as np, pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path("poc/value-discovery/agents/adv-r3tests/results"); OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(20261130)
NL = {"ARI", "ATL", "CHN", "CIN", "COL", "LAN", "MIA", "FLO", "MIL", "NYN", "PHI", "PIT", "SDN", "SFN", "SLN", "WAS", "MON"}
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "pa", "iw", "walk", "hbp", "k", "single", "double", "triple", "hr", "roe", "gdp",
	"s_pre", "s_post", "dre", "re_pre", "runs"]
fr = []
for y in range(1998, 2026):
	d = pd.read_parquet(W / "events" / f"{y}.parquet", columns=COLS)
	d["season"] = y; d["row"] = np.arange(len(d))
	for c in ["gid", "batteam", "pitteam", "batter", "pitcher"]:
		d[c] = d[c].astype("category")
	fr.append(d)
d = pd.concat(fr, ignore_index=True); del fr
for c in ["gid", "batteam", "pitteam", "batter", "pitcher"]:
	d[c] = d[c].astype(str).astype("category")
d["hi"] = pd.factorize(d.season.astype(str) + d.gid.astype(str) + "_" + d.inning.astype(str) + "_" + d.top_bot.astype(str))[0]
res = {}
# ---- 4. conservation identity of the table (per half inning: sum dre = runs - RE(start))
hs = d.groupby("hi").agg(sdre=("dre", "sum"), runs=("runs", "sum"), re0=("re_pre", "first"))
gap = hs.sdre - (hs.runs - hs.re0)
res["identity: per half inning sum(dre) - (runs - RE at start): mean, max abs, share |gap|>1e-6"] = [float(gap.mean()), float(gap.abs().max()), float((gap.abs() > 1e-6).mean())]
# ---- classes and state values
P = d[d.pa == 1].copy()
cls = np.select([P.hr == 1, P.triple == 1, P.double == 1, P.single == 1, P.iw == 1, P.walk == 1, P.hbp == 1, P.roe == 1, P.k == 1, P.gdp == 1],
	["hr", "3b", "2b", "1b", "iw", "bb", "hbp", "roe", "k", "gdp"], "out")
P["cls"] = cls
P["pitbat"] = P.bat_f == 1
v = P.groupby(["season", "s_pre", "cls"]).dre.mean().rename("v").reset_index()
# hitter-season outcome mix on non-IBB PAs (pitchers batting included as themselves)
ni = P[P.iw == 0]
mix = ni.groupby(["season", "batter", "cls"], observed=True).size().rename("n").reset_index()
tot = mix.groupby(["season", "batter"]).n.transform("sum"); mix["p"] = mix.n / tot
rate = ni.groupby(["season", "batter"], observed=True).agg(rate=("dre", "mean"), npa=("dre", "size")).reset_index()
# league state means of dre on non-IBB PAs (to measure situational value above the state)
smean = ni.groupby(["season", "s_pre"]).dre.mean().rename("smu").reset_index()
ni = ni.merge(smean, on=["season", "s_pre"]); ni["above"] = ni.dre - ni.smu
open_risp = ni.s_pre.isin([b * 3 + o for b in (2, 4, 6) for o in (0, 1, 2)])
sit = ni[open_risp].groupby(["season", "batter"], observed=True).agg(sit=("above", "mean"), nsit=("above", "size")).reset_index()
allabove = ni.groupby(["season", "batter"], observed=True).above.mean().rename("rate_state").reset_index()
I = P[P.iw == 1][["season", "gid", "hi", "row", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "s_pre", "dre", "re_pre"]].copy()
I = I.merge(rate, on=["season", "batter"], how="left").merge(sit, on=["season", "batter"], how="left").merge(allabove, on=["season", "batter"], how="left")
# K_mix: his mix priced in this state
mm = I[["season", "batter", "s_pre"]].drop_duplicates().merge(mix[["season", "batter", "cls", "p"]], on=["season", "batter"]).merge(v, on=["season", "s_pre", "cls"], how="left")
mm["pv"] = mm.p * mm.v.fillna(0)
kmix = mm.groupby(["season", "batter", "s_pre"], observed=True).pv.sum().rename("K_mix").reset_index()
# the league's average of the same pricing in that state (should be ~0: what an average hitter earns)
lgmix = ni.groupby(["season", "cls"]).size().rename("n").reset_index(); lgmix["p"] = lgmix.n / lgmix.groupby("season").n.transform("sum")
I = I.merge(kmix, on=["season", "batter", "s_pre"], how="left")
I["K_rate"] = I.rate.fillna(0); I["K_mix"] = I.K_mix.fillna(0)
# K_sit, shrunk toward his state-adjusted overall rate with 50 situational PAs (declared, not tuned)
I["K_sit"] = ((I.sit.fillna(0) * I.nsit.fillna(0) + I.rate_state.fillna(0) * 50) / (I.nsit.fillna(0) + 50))
# ---- 3. what happens after the walk
d["cs"] = d.groupby("hi").dre.cumsum()
tot_h = d.groupby("hi").dre.sum()
key = d.set_index(["season", "row"]).cs
I["cs"] = key.reindex(pd.MultiIndex.from_arrays([I.season, I.row])).to_numpy()
I["after"] = I.hi.map(tot_h).to_numpy() - I.cs      # sum of dre on every later play of the inning
I["realized"] = I.dre + I.after                      # runs from the walk on, above the pre-walk table
# next hitter's class: pitcher batting next (actual next PA of this team in this half inning or the lineup slot)
P = P.sort_values(["season", "row"])
P["next_pit"] = P.groupby("hi").pitbat.shift(-1)
I = I.merge(P[P.iw == 1][["season", "row", "next_pit"]], on=["season", "row"], how="left")
I["era"] = np.select([I.season <= 2014, (I.season >= 2015) & (I.season <= 2021) & (I.season != 2020), I.season >= 2022], ["fit 1998-2014", "test 2015-2021 ex 2020", "2022-2025"], "2020")


def bmean(x, n=1000):
	x = np.asarray(x, float); x = x[np.isfinite(x)]
	b = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
	return [round(float(x.mean()), 4), round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4), int(len(x))]


R3 = {}
for e, g in I.groupby("era"):
	if e == "2020":
		continue
	R3[e] = {"walks": int(len(g)), "credit": bmean(g.dre), "K_rate": bmean(g.K_rate), "K_mix": bmean(g.K_mix), "K_sit": bmean(g.K_sit),
		"gift vs K_mix": bmean(g.dre - g.K_mix), "gift vs K_sit": bmean(g.dre - g.K_sit),
		"later plays of inning (sum dre)": bmean(g.after), "realized": bmean(g.realized),
		"realized, next PA by pitcher": bmean(g[g.next_pit == True].realized), "realized, next PA by non-pitcher": bmean(g[g.next_pit == False].realized),
		"share next PA by pitcher": round(float((g.next_pit == True).mean()), 3)}
	# feared hitters: hitters with 10+ IBB in the season
	nib = g.groupby(["season", "batter"], observed=True).dre.transform("size")
	f = g[nib >= 10]
	R3[e]["hitters with 10+ IBB: walks, credit, K_mix, K_sit, gift vs K_mix, gift vs K_sit"] = [int(len(f))] + [round(float(f[c].mean()), 4) for c in ("dre", "K_mix", "K_sit")] + [round(float((f.dre - f.K_mix).mean()), 4), round(float((f.dre - f.K_sit).mean()), 4)]
res["per-walk ledger"] = R3
# hitter-season gift sizes
hs_ = I.assign(g_mix=I.dre - I.K_mix, g_sit=I.dre - I.K_sit).groupby(["season", "batter"], observed=True).agg(ibb=("dre", "size"), credit=("dre", "sum"), g_mix=("g_mix", "sum"), g_sit=("g_sit", "sum"), kmix=("K_mix", "sum")).reset_index()
hs_ = rate[rate.npa >= 300][["season", "batter"]].merge(hs_, on=["season", "batter"], how="left").fillna(0)
S = {}
for lab, m in (("fit 1998-2014", hs_.season <= 2014), ("test 2015-2025 ex 2020", (hs_.season >= 2015) & (hs_.season != 2020)), ("2022-2025", hs_.season >= 2022)):
	g = hs_[m]
	S[lab] = {"hitters 300+ PA": int(len(g)), "SD gift (K_mix), runs": round(float(g.g_mix.std()), 3), "SD gift (K_sit)": round(float(g.g_sit.std()), 3), "max gift K_mix": round(float(g.g_mix.max()), 2), "max gift K_sit": round(float(g.g_sit.max()), 2)}
res["hitter-season sizes"] = S
j25 = hs_[(hs_.season == 2025) & (hs_.batter == "judga001")]
res["Judge 2025: ibb, credit, his own (K_mix), gift K_mix, gift K_sit"] = j25[["ibb", "credit", "kmix", "g_mix", "g_sit"]].round(2).to_dict("records")
top = hs_.sort_values("g_mix", ascending=False).head(3)
res["largest gift seasons (K_mix): season, batter, ibb, gift"] = top[["season", "batter", "ibb", "g_mix"]].round(2).to_dict("records")
# team sizes by era
tm = I.groupby(["season", "pitteam"], observed=True).agg(ibb=("dre", "size"), credit=("dre", "sum"), realized=("realized", "sum")).reset_index()
res["team-season mean: ordered, table cost, realized"] = {lab: [round(float(tm[m][c].mean()), 2) for c in ("ibb", "credit", "realized")] for lab, m in (("fit", tm.season <= 2014), ("2015-2021", (tm.season >= 2015) & (tm.season <= 2021) & (tm.season != 2020)), ("2022-2025", tm.season >= 2022))}
# ---- 5. DiD, slot 8 (and placebo slot 6), hitters only (pitchers batting excluded)
P["nlteam"] = P.batteam.astype(str).isin(NL) | ((P.batteam.astype(str) == "HOU") & (P.season <= 2012))
gp = P.groupby(["season", "gid", "batteam"], observed=True).pitbat.transform("max")
P["pitgame"] = gp.astype(bool)


def did(slot, pre, post, treat_col):
	g = P[(P.lp == slot) & P.season.isin(pre + post) & ~P.pitbat]
	g = g.assign(post=g.season.isin(post))
	u = g.groupby(["batter", treat_col, "post"], observed=True).agg(s=("iw", "sum"), n=("iw", "size")).reset_index()
	ids = pd.factorize(u.batter)[0]; nb = ids.max() + 1
	cell = (u[treat_col].astype(int) * 2 + u.post.astype(int)).to_numpy()
	Sx = np.zeros((nb, 4)); Nx = np.zeros((nb, 4))
	np.add.at(Sx, (ids, cell), u.s.to_numpy()); np.add.at(Nx, (ids, cell), u.n.to_numpy())
	f = lambda i: (lambda r: (r[3] - r[2]) - (r[1] - r[0]))(Sx[i].sum(0) / Nx[i].sum(0))
	bs = [f(rng.integers(0, nb, nb)) for _ in range(1000)]
	r = Sx.sum(0) / Nx.sum(0)
	return {"ctrl pre, ctrl post, treat pre, treat post": [round(float(x), 5) for x in r], "did": round(float(f(np.arange(nb))), 5), "ci": [round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)], "pa": [int(x) for x in Nx.sum(0)]}


F = {}
for lab, pre, post in (("2021 vs 2022", [2021], [2022]), ("2018-19+21 vs 2022-23", [2018, 2019, 2021], [2022, 2023])):
	for slot in (8, 6, 9):
		F[f"{lab} | slot {slot} | by batting team's league"] = did(slot, pre, post, "nlteam")
	F[f"{lab} | slot 8 | rule-based (pitcher batted for that team in the game, pre)"] = None
res["did"] = F
# rule-based: treat = hitters' PAs in games where their team's pitcher batted, pre-period only; post the NL team's games
P["treat_rb"] = np.where(P.season >= 2022, P.nlteam, P.pitgame)
for lab, pre, post in (("2021 vs 2022", [2021], [2022]),):
	F[f"{lab} | slot 8 | rule-based (pitcher batted for that team in the game, pre)"] = did(8, pre, post, "treat_rb")
F = {k: v for k, v in F.items() if v is not None}
res["did"] = F
# slot-8 IBB per 100 PA by era, hitters only
s8 = P[(P.lp == 8) & ~P.pitbat]
res["slot 8 ordered walks per 100 PA (hitters): NL / AL by season 2018-2025"] = {int(y): [round(float(100 * g[g.nlteam].iw.mean()), 3), round(float(100 * g[~g.nlteam].iw.mean()), 3)] for y, g in s8[s8.season >= 2018].groupby("season")}
(OUT / "ibb_check.json").write_text(json.dumps(res, indent=1, default=str))
print(json.dumps(res, indent=1, default=str))
