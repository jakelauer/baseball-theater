"""Era check, part 1: on-deck hitter quality under the DH.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/era-check/ondeck_dh.py
Input: the slim per-season play tables built by r3-test-choices (read-only; poc/value-discovery/agents/r3-test-choices/build.py).
Groups: NOW = 2022-2025 (universal DH); ALDH = 1998-2021 (2020 out) team-games with no pitcher in the batting lineup;
NLP = 1998-2021 (2020 out) team-games with the pitcher batting (reference, historical).
On-deck quality = the lineup card's next hitter's PRIOR-season linear-weights rate per PA (intentional walks and sacrifice bunts out),
shrunk with K = 200 PA toward his class mean (pitchers / non-pitchers / no prior season), relative to that prior season's league mean.
A same-season leave-this-game-out version is reported as a check. Nothing is tuned; K was declared before any run."""
import json, sys
import numpy as np, pandas as pd

AG = "poc/value-discovery/agents/era-check"
SRC = "poc/value-discovery/agents/r3-test-choices/scratch"
REG = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register"
SEED = 20261130
K = 200.0
YEARS = list(range(1997 + 1, 2026))
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "score_v", "score_h", "batter", "pitcher", "lp", "bat_f", "pitches", "pa", "single", "double", "triple", "hr", "sh",
	"hbp", "walk", "k", "roe", "iw", "runs", "season", "hkey", "rte", "s_pre", "s_post", "od_id", "od_pit", "od2_id"]
def build():
	"""Read the slim plays, add run values, quality and groups; cache the PA table in scratch."""
	rates, pas, gsums = [], [], []
	for y in YEARS:
		d = pd.read_parquet(f"{SRC}/plays_{y}.parquet", columns=COLS)
		d["od_pit"] = d.od_pit.astype(bool)
		tg = d.gid.astype(str) + d.batteam.astype(str)
		d["dh"] = ~d.groupby(tg).od_pit.transform("max")                       # no pitcher in this batting lineup in this game
		re = d.groupby(["dh", "s_pre"]).rte.mean()                            # lineup-blind table, by season and game type
		d["re_pre"] = re.reindex(pd.MultiIndex.from_arrays([d.dh, d.s_pre])).to_numpy()
		d["re_post"] = np.where(d.s_post == 24, 0.0, re.reindex(pd.MultiIndex.from_arrays([d.dh, d.s_post.clip(upper=23)])).to_numpy())
		d["dre"] = d.runs + d.re_post - d.re_pre
		cs = d.groupby("hkey").dre.cumsum().to_numpy(); tot = d.groupby("hkey").dre.transform("sum").to_numpy()
		P = d[d.pa == 1].copy()
		ip = np.flatnonzero(d.pa.to_numpy() == 1)
		P["cs"] = cs[ip]; P["after"] = tot[ip] - cs[ip]
		same = (P.hkey.shift(-1) == P.hkey).to_numpy()
		P["next_own"] = np.where(same, P.cs.shift(-1) - P.cs, P.after)      # through the end of the next hitter's PA (events between included)
		P["later"] = P.after - P.next_own
		# linear weights (season, all games): mean RE24 by result class, intentional walks and sac bunts out
		cl = np.select([P.iw == 1, P.sh == 1, P.walk == 1, P.hbp == 1, P.single == 1, P.double == 1, P.triple == 1, P.hr == 1, P.roe == 1, P.k == 1], ["iw", "sh", "bb", "hbp", "1b", "2b", "3b", "hr", "roe", "k"], "out")
		P["cl"] = cl
		lw = P.groupby("cl").dre.mean()
		P["w"] = P.cl.map(lw).to_numpy(); P.loc[P.cl.isin(["iw", "sh"]), "w"] = np.nan
		P["n"] = P.w.notna().astype(float); P["wz"] = P.w.fillna(0.0)
		bs = P.groupby("batter").agg(S=("wz", "sum"), N=("n", "sum"), npit=("bat_f", lambda s: (s == 1).sum()), npa=("pa", "sum")).reset_index()
		bs["pit"] = bs.npit > 0.5 * bs.npa; bs["season"] = y; bs["lg"] = P.wz.sum() / P.n.sum()
		rates.append(bs)
		g = P.groupby(["gid", "batter"]).agg(Sg=("wz", "sum"), Ng=("n", "sum")).reset_index(); g["season"] = y
		gsums.append(g)
		letters = P.pitches.fillna("").str.replace(r"[^A-Z]", "", regex=True)
		P["fp"] = ((P.walk == 1) & (P.iw == 0) & (letters.str.len() == 4) & letters.str.fullmatch(r"[BVP]{4}")).astype(np.int8)
		P["ubb"] = ((P.walk == 1) & (P.iw == 0)).astype(np.int8)
		P["diff"] = np.where(P.top_bot == 0, P.score_v - P.score_h, P.score_h - P.score_v)
		P["tskey"] = (y * 100 + pd.factorize(P.batteam)[0])
		keep = P[["season", "gid", "batteam", "pitteam", "tskey", "inning", "diff", "lp", "bat_f", "s_pre", "s_post", "after", "next_own", "later", "dre", "iw", "fp", "ubb", "walk", "dh", "od_pit", "batter", "pitcher", "od_id", "od2_id"]].copy()
		pas.append(keep)
		print(y, len(keep), round(float(keep.dh.mean()), 3), flush=True)
		del d, P

	R = pd.concat(rates, ignore_index=True)
	G = pd.concat(gsums, ignore_index=True)
	P = pd.concat(pas, ignore_index=True)
	del pas, gsums

	# ---- prior-season shrunk quality, and same-season leave-game-out quality
	R["cls"] = np.where(R.pit, "pit", "hit")
	cm = R.groupby(["season", "cls"]).apply(lambda g: g.S.sum() / g.N.sum(), include_groups=False).rename("mu").reset_index()
	prev = R[["season", "batter"]].assign(season=R.season + 1, had=True)
	R2 = R.merge(prev, on=["season", "batter"], how="left"); R2["new"] = R2.had.isna()
	newmu = R2[R2.new & ~R2.pit].groupby("season").apply(lambda g: g.S.sum() / g.N.sum(), include_groups=False).rename("mu_new")   # first-season non-pitchers
	Rp = R.merge(cm, on=["season", "cls"])
	Rp["qprior"] = (Rp.S + K * Rp.mu) / (Rp.N + K) - Rp.lg
	Rp = Rp[["season", "batter", "qprior", "pit"]].assign(season=Rp.season + 1)          # becomes next season's prior
	lgs = R.groupby("season").lg.first()
	pitmu = cm[cm.cls == "pit"].set_index("season").mu


	def prior_q(col):
		t = P[["season", col]].merge(Rp.rename(columns={"batter": col}), on=["season", col], how="left")
		q = t.qprior.to_numpy().copy()
		miss = np.isnan(q)
		# no prior season: first-season mean of last season (pitchers: last season's pitcher mean), relative to last season's league
		ps = P.season.to_numpy() - 1
		fill = np.where(P.od_pit.to_numpy() if col == "od_id" else False, pd.Series(ps).map(pitmu).to_numpy(), pd.Series(ps).map(newmu).to_numpy()) - pd.Series(ps).map(lgs).to_numpy()
		q[miss] = fill[miss]
		return q, miss


	P["q_od"], P["od_new"] = prior_q("od_id")
	P["q_od2"], _ = prior_q("od2_id")
	P["q_b"], _ = prior_q("batter")
	t = P[["season", "gid", "od_id"]].merge(R[["season", "batter", "S", "N", "lg", "cls"]].rename(columns={"batter": "od_id"}), on=["season", "od_id"], how="left")
	t = t.merge(G.rename(columns={"batter": "od_id"}), on=["season", "gid", "od_id"], how="left").merge(cm, on=["season", "cls"], how="left")
	t[["Sg", "Ng"]] = t[["Sg", "Ng"]].fillna(0.0)
	P["q_od_lgo"] = ((t.S - t.Sg + K * t.mu) / (t.N - t.Ng + K) - t.lg).to_numpy()
	del t, G
	bp = R[R.pit][["season", "batter"]].assign(bp=True)
	P = P.merge(bp, on=["season", "batter"], how="left"); P["bat_pit"] = P.bp.fillna(False).astype(bool); P = P.drop(columns="bp")
	P["grp"] = np.select([P.season >= 2022, (P.season <= 2021) & (P.season != 2020) & P.dh, (P.season <= 2021) & (P.season != 2020) & ~P.dh], ["NOW", "ALDH", "NLP"], "other")
	P = P[P.grp != "other"].reset_index(drop=True)
	P.to_parquet(f"{AG}/scratch/pa.parquet")
	print("PA rows", len(P), P.grp.value_counts().to_dict(), flush=True)
	return P


import os
P = pd.read_parquet(f"{AG}/scratch/pa.parquet") if os.path.exists(f"{AG}/scratch/pa.parquet") else build()
P = P[P.season >= 1999].reset_index(drop=True)   # 1998 has no prior season (1997 is not in the data): its on-deck quality is undefined, so it is dropped (bug fix on resume)
rng = np.random.default_rng(SEED)
out = {"K": K, "groups": P.grp.value_counts().to_dict(), "share_od_no_prior": P.groupby("grp").od_new.mean().round(3).to_dict()}


def demean(df, cols, by):
	g = df.groupby(by)
	return {c: (df[c] - g[c].transform("mean")).to_numpy() for c in cols}


def slope_boot(x, y, cl, B=400, extra=None):
	"""OLS slope of y on x (both already demeaned), optional second regressor; cluster bootstrap over cl."""
	k = pd.factorize(cl)[0]; nk = k.max() + 1
	X = np.column_stack([x] + ([extra] if extra is not None else []))
	XX = np.zeros((nk, X.shape[1], X.shape[1])); XY = np.zeros((nk, X.shape[1]))
	for a in range(X.shape[1]):
		XY[:, a] = np.bincount(k, X[:, a] * y, nk)
		for b in range(X.shape[1]):
			XX[:, a, b] = np.bincount(k, X[:, a] * X[:, b], nk)
	f = lambda i: np.linalg.solve(XX[i].sum(0), XY[i].sum(0))[0]
	bs = [f(rng.integers(0, nk, nk)) for _ in range(B)]
	return [float(f(np.arange(nk))), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def mean_boot(v, cl, B=400):
	k = pd.factorize(cl)[0]; nk = k.max() + 1
	s = np.bincount(k, v, nk); n = np.bincount(k, None, nk)
	bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, nk, nk)) for _ in range(B)]
	return [float(s.sum() / n.sum()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), int(len(v))]


r5 = lambda v: [round(x, 5) if isinstance(x, float) else x for x in v]

# ---- (a) state left vs the table, dose-response in on-deck quality
A = {}
for grp in ["NOW", "ALDH", "NLP"]:
	g = P[(P.grp == grp) & (P.s_post < 24) & ~P.bat_pit].copy()
	if grp == "NLP":
		g = g[~g.od_pit]                       # hitter on deck in pitcher-batting games (the pitcher-on-deck contrast is reported below)
	sd = float(g.q_od.std()); A[grp] = {"pa": int(len(g)), "sd_q_od (runs per PA)": round(sd, 4)}
	dm = demean(g, ["after", "next_own", "later", "q_od", "q_od2", "q_od_lgo"], [g.season, g.s_post])
	for yv in ["after", "next_own", "later"]:
		b = slope_boot(dm["q_od"], dm[yv], g.tskey)
		A[grp][f"{yv}: runs per PA per +1 SD on-deck quality"] = r5([v * sd for v in b])
	A[grp]["later, controlling for the hitter after next: per +1 SD"] = r5([v * sd for v in slope_boot(dm["q_od"], dm["later"], g.tskey, extra=dm["q_od2"])])
	b2 = slope_boot(dm["q_od"], dm["after"], g.tskey, extra=dm["q_od2"])
	A[grp]["after, controlling for the hitter after next: per +1 SD"] = r5([v * sd for v in b2])
	ok = np.isfinite(dm["q_od_lgo"])
	sdl = float(np.nanstd(g.q_od_lgo))
	A[grp]["after, same-season leave-game-out quality: per +1 SD"] = r5([v * sdl for v in slope_boot(dm["q_od_lgo"][ok], dm["after"][ok], g.tskey.to_numpy()[ok])])
	dec = pd.qcut(g.q_od.rank(method="first"), 10, labels=False).to_numpy()
	A[grp]["deciles (weakest first): mean on-deck quality, mean runs after minus table (state-demeaned)"] = [[round(float(g.q_od.to_numpy()[dec == i].mean()), 4), round(float(dm["after"][dec == i].mean()), 4)] for i in range(10)]
	for yv in ["after", "next_own", "later"]:
		A[grp][f"weakest decile, {yv}, minus all (runs per PA)"] = r5(mean_boot(dm[yv][dec == 0], g.tskey.to_numpy()[dec == 0]))
g = P[(P.grp == "NLP") & (P.s_post < 24) & ~P.bat_pit]
dm = demean(g, ["after", "next_own", "later"], [g.season, g.s_post])
A["NLP pitcher on deck vs hitter (state-demeaned difference)"] = {yv: round(float(dm[yv][g.od_pit.to_numpy()].mean() - dm[yv][~g.od_pit.to_numpy()].mean()), 4) for yv in ["after", "next_own", "later"]}
out["a_state_left"] = A
print(json.dumps(A, indent=0)[:3000], flush=True)

# ---- (b) intentional walks and four-pitch walks, same hitter, different on-deck hitter (within batter-season)
bc = P.s_pre.to_numpy() % 8; oc = P.s_pre.to_numpy() // 8
P["open1"] = np.isin(bc, [2, 4, 6])
B_ = {}
coefs = {}
for grp in ["NOW", "ALDH", "NLP"]:
	g = P[(P.grp == grp) & P.open1 & ~P.bat_pit & (P.bat_f != 1)].copy()
	ctl = []
	b_ = g.s_pre.to_numpy() % 8; o_ = g.s_pre.to_numpy() // 8
	for bb in (2, 4, 6):
		for oo in (0, 1, 2):
			if not (bb == 2 and oo == 0): ctl.append(((b_ == bb) & (o_ == oo)).astype(float))
	late = (g.inning >= 7).to_numpy().astype(float); dd = g["diff"].to_numpy()
	ctl += [late, (np.abs(dd) <= 1) * late, (dd >= 3).astype(float), (dd <= -3).astype(float)]
	key = pd.factorize(g.season.astype(str) + g.batter.astype(str))[0]
	gg = pd.DataFrame({"k": key})
	def wd(v):
		return v - gg.assign(v=v).groupby("k").v.transform("mean").to_numpy()
	Xc = np.column_stack([wd(c) for c in ctl])
	regs = [g.q_od.to_numpy()] + ([g.od_pit.to_numpy().astype(float)] if grp == "NLP" else [])
	if grp == "NLP":
		regs[0] = np.where(g.od_pit, 0.0, g.q_od.to_numpy())          # quality among hitters; the pitcher gets his own indicator
	Xr = np.column_stack([wd(r) for r in regs])
	X = np.column_stack([Xr, Xc])
	sd = float(g.q_od[~g.od_pit].std()) if grp == "NLP" else float(g.q_od.std())
	B_[grp] = {"pa (1B open, runner on 2B/3B)": int(len(g)), "batter-seasons": int(pd.Series(key).nunique()), "sd_q_od": round(sd, 4)}
	kcl = pd.factorize(g.batter)[0]; nk = kcl.max() + 1
	for yv in ["iw", "fp", "ubb"]:
		yy = wd(g[yv].to_numpy().astype(float))
		XX = np.einsum("ni,nj->nij", X, X); XY = X * yy[:, None]
		XXk = np.zeros((nk,) + XX.shape[1:]); XYk = np.zeros((nk, X.shape[1]))
		np.add.at(XXk, kcl, XX); np.add.at(XYk, kcl, XY)
		del XX
		f = lambda i: np.linalg.solve(XXk[i].sum(0), XYk[i].sum(0))
		b0 = f(np.arange(nk)); bs = np.array([f(rng.integers(0, nk, nk)) for _ in range(300)])
		coefs[(grp, yv)] = b0
		B_[grp][f"{yv} rate: mean per 100 PA"] = round(float(g[yv].mean() * 100), 3)
		B_[grp][f"{yv} per 100 PA per -1 SD on-deck quality"] = [round(float(-b0[0] * sd * 100), 3), round(float(np.percentile(-bs[:, 0] * sd * 100, 2.5)), 3), round(float(np.percentile(-bs[:, 0] * sd * 100, 97.5)), 3)]
		if grp == "NLP":
			B_[grp][f"{yv} per 100 PA, pitcher on deck vs average hitter on deck"] = [round(float(b0[1] * 100), 3), round(float(np.percentile(bs[:, 1] * 100, 2.5)), 3), round(float(np.percentile(bs[:, 1] * 100, 97.5)), 3)]
		hh = g[~g.od_pit] if grp == "NLP" else g
		yh = yy[~g.od_pit.to_numpy()] if grp == "NLP" else yy
		dec = pd.qcut(hh.q_od.rank(method="first"), 10, labels=False).to_numpy()
		B_[grp][f"{yv} within-hitter per 100 PA by on-deck decile (weakest first)"] = [round(float(yh[dec == i].mean() * 100), 3) for i in range(10)]
		B_[grp][f"{yv} weakest decile minus deciles 5-6 (per 100 PA)"] = round(float((yh[dec == 0].mean() - yh[(dec == 4) | (dec == 5)].mean()) * 100), 3)
	del XXk
out["b_walks"] = B_
print(json.dumps(B_, indent=0)[:4000], flush=True)

# ---- (c) credit at stake per hitter and pitcher
C = {}
# gift of a walk in state s: walk RE24 minus mean RE24 of a pitched-to PA (non-IBB) in that state, by group
P["gift"] = 0.0
for grp in ["NOW", "ALDH", "NLP"]:
	m = (P.grp == grp).to_numpy()
	g = P[m]
	wv = g[g.walk == 1].groupby("s_pre").dre.mean(); pv = g[(g.iw == 0) & ~g.bat_pit].groupby("s_pre").dre.mean()
	P.loc[m, "gift"] = (g.s_pre.map(wv) - g.s_pre.map(pv)).to_numpy()
# on-deck part of the walk credit: expected extra (or fewer) intentional and four-pitch walks relative to an average on-deck hitter, times the gift
P["od_walk"] = 0.0; P["od_walk_pit"] = 0.0
for grp in ["NOW", "ALDH", "NLP"]:
	m = ((P.grp == grp) & P.open1 & ~P.bat_pit & (P.bat_f != 1)).to_numpy()
	qv = P.q_od.to_numpy()[m]
	if grp == "NLP":
		qv = np.where(P.od_pit.to_numpy()[m], 0.0, qv)
	ex = (coefs[(grp, "iw")][0] + coefs[(grp, "fp")][0]) * qv   # extra walks vs an average on-deck hitter (negative coef: weak on-deck -> more walks)
	P.loc[m, "od_walk"] = (ex * P.gift.to_numpy()[m])
	if grp == "NLP":
		P.loc[m, "od_walk_pit"] = (coefs[(grp, "iw")][1] + coefs[(grp, "fp")][1]) * P.od_pit.to_numpy()[m] * P.gift.to_numpy()[m]
# outcome channel beyond the next hitter's own PA (the 'later' part), from (a)'s pooled slope by group
for grp in ["NOW", "ALDH", "NLP"]:
	g = P[(P.grp == grp) & (P.s_post < 24) & ~P.bat_pit]
	if grp == "NLP": g = g[~g.od_pit]
	dm = demean(g, ["later", "after", "q_od"], [g.season, g.s_post])
	bl = float((dm["q_od"] * dm["later"]).sum() / (dm["q_od"] ** 2).sum()); ba = float((dm["q_od"] * dm["after"]).sum() / (dm["q_od"] ** 2).sum())
	m = ((P.grp == grp) & (P.s_post < 24)).to_numpy()
	P.loc[m, "od_later"] = bl * np.where(P.od_pit.to_numpy()[m], 0.0, P.q_od.to_numpy()[m]); P.loc[m, "od_after"] = ba * np.where(P.od_pit.to_numpy()[m], 0.0, P.q_od.to_numpy()[m])
	C[f"{grp} pooled slopes (runs per PA per unit quality): later, after"] = [round(bl, 3), round(ba, 3)]
P[["od_later", "od_after"]] = P[["od_later", "od_after"]].fillna(0.0)
hs = P.groupby(["season", "batter"]).agg(npa=("iw", "size"), od_walk=("od_walk", "sum"), od_walk_pit=("od_walk_pit", "sum"), od_later=("od_later", "sum"), od_after=("od_after", "sum"),
	ibb=("iw", "sum"), pa_pit_next=("od_pit", "sum"), nl=("grp", lambda s: (s == "NLP").mean()), bat_pit=("bat_pit", "max")).reset_index()
hs = hs[~hs.bat_pit]
# the blind table pays the hitter the walk; the aware rule takes back the on-deck part: his credit changes by +od_walk (od_walk < 0 means weak on-deck gave him walks)
hs["walk_total"] = hs.od_walk + hs.od_walk_pit
reg = hs[hs.npa >= 300]
for nm, m in [("2022-2025", reg.season >= 2022), ("2025", reg.season == 2025), ("1998-2021 mostly AL/DH games", (reg.season <= 2021) & (reg.nl < 0.5)), ("1998-2021 mostly NL games", (reg.season <= 2021) & (reg.nl >= 0.5))]:
	g = reg[m]
	C[nm] = {"hitters 300+ PA": int(len(g)), "sd walk channel (runs/season)": round(float(g.walk_total.std()), 3), "min / max walk channel": [round(float(g.walk_total.min()), 2), round(float(g.walk_total.max()), 2)],
		"sd beyond-next-PA channel": round(float(g.od_later.std()), 3), "sd whole state-left channel (next hitter's own PA included; NOT a proposed move)": round(float(g.od_after.std()), 3)}
nl8 = reg[(reg.season <= 2021) & (reg.pa_pit_next >= 150)]
# sign fix on resume: od_walk_pit > 0 is walk credit the pitcher on deck handed him (the table pays him; the aware rule takes it back)
C["1998-2021 hitters with 150+ PA ahead of the pitcher"] = {"n": int(len(nl8)), "mean pitcher-on-deck walk gift (runs/season, credit that is not his)": round(float(nl8.od_walk_pit.mean()), 3),
	"p90": round(float(nl8.od_walk_pit.quantile(0.9)), 3), "max": round(float(nl8.od_walk_pit.max()), 3)}
# names
reg_ = pd.concat([pd.read_csv(f"{REG}/people-{i}.csv", usecols=["key_retro", "name_first", "name_last"], dtype=str) for i in "0123456789abcdef" if __import__("os").path.exists(f"{REG}/people-{i}.csv")])
nm_ = (reg_.dropna(subset=["key_retro"]).set_index("key_retro").name_first.fillna("") + " " + reg_.dropna(subset=["key_retro"]).set_index("key_retro").name_last.fillna("")).to_dict()
name = lambda i: nm_.get(i, i)
h25 = reg[reg.season == 2025].sort_values("walk_total")
# sign fix on resume: walk_total > 0 = extra walk credit from weak on-deck hitters (aware rule takes it back); < 0 = walks lost to strong on-deck hitters (given back)
C["2025 hitters most helped by weak on-deck hitters (walk channel, runs the aware rule takes back)"] = [[name(r.batter), int(r.npa), int(r.ibb), round(float(r.walk_total), 2)] for r in h25.tail(5).iloc[::-1].itertuples()]
C["2025 hitters most hurt (strong on-deck hitters; the aware rule gives back)"] = [[name(r.batter), int(r.npa), int(r.ibb), round(float(r.walk_total), 2)] for r in h25.head(3).itertuples()]
top = nl8.sort_values("od_walk_pit", ascending=False).head(6)
C["largest pitcher-on-deck walk gifts 1998-2021"] = [[int(r.season), name(r.batter), int(r.pa_pit_next), int(r.ibb), round(float(r.od_walk_pit), 2)] for r in top.itertuples()]
# pitchers: the table cost of walks a manager ordered (blind RE24 charges the pitcher the walk; the gift part is the order's cost above pitching to him)
I = P[P.iw == 1]
ps = P.groupby(["season", "pitcher"]).size().rename("bf").reset_index().merge(I.groupby(["season", "pitcher"]).agg(ibb=("iw", "sum"), table=("dre", "sum"), gift=("gift", "sum")).reset_index(), on=["season", "pitcher"], how="left").fillna(0)
for nm, m in [("2025", ps.season == 2025), ("2022-2025", ps.season >= 2022), ("1998-2021", ps.season <= 2021)]:
	g = ps[m & (ps.bf >= 250)]
	C[f"pitchers 250+ BF {nm}"] = {"n": int(len(g)), "mean IBB": round(float(g.ibb.mean()), 2), "sd table charge for ordered walks (runs)": round(float(g.table.std()), 3), "sd gift part": round(float(g.gift.std()), 3), "max gift part": round(float(g.gift.max()), 2)}
p25 = ps[(ps.season == 2025) & (ps.bf >= 250)].sort_values("gift", ascending=False)
C["2025 pitchers charged most for ordered walks (gift part, runs)"] = [[name(r.pitcher), int(r.bf), int(r.ibb), round(float(r.gift), 2)] for r in p25.head(5).itertuples()]
yr = P.groupby("season").agg(ibb=("iw", "mean"), fp=("fp", "mean")).mul(100).round(3)
C["IBB and four-pitch walks per 100 PA by season"] = yr.to_dict("index")
out["c_credit"] = C
print(json.dumps(C, indent=0, default=str)[:5000], flush=True)
json.dump(out, open(f"{AG}/results/ondeck_dh.json", "w"), indent=1, default=str)
