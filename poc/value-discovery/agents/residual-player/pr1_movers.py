"""P-R1: what is in the part of a player's last-pitch value that does not travel with him?

Run from the worktree root (after build_ledger.py):
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr1_movers.py

Design (no fitted parameter uses the mover/stayer outcome):
  1. Per-PA context estimates, each from within-season data only:
       park   - site-season home/road difference, 3-season window, shrunk to its signal share
       opp    - the opponent's own leave-one-out season mean, shrunk (k from the component's reliability)
       defence- (pitchers, ball-in-play result part) the team's mean allowed by its OTHER pitchers,
                scaled by its pooled slope
       catcher- (pitchers) catcher-season effect measured on other pitchers' PAs, shrunk
       role   - (pitchers) within-pitcher starter-minus-reliever difference
       lineup - (hitters) within-batter slope on the on-deck man's quality and on lineup slot
  2. Player-season means per component, raw and after each adjustment (cumulative, in the order above).
  3. Adjacent-season pairs, one team each season, >=300 PA (BF) both: year-to-year r for stayers and movers,
     gap = r_stay - r_move, and the share of the raw gap each adjustment removes. Bootstrap 400 over players.
  4. Variance of movers' change: what share sampling noise, measured context changes, and the rest explain.
Fit era = pairs ending 1999-2014, test era = 2015-2025 (2020 and pairs touching it dropped).
Stability assumption: year-to-year r treats the player's true skill as fixed across the two seasons; a real
change in the player lowers r for movers and stayers alike, and is counted in "remaining", never as context.
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/residual-player")
RNG = np.random.default_rng(20261130)
COMP = ["battle", "last", "last_nb", "last_type", "last_res"]
d = pd.read_parquet(HERE / "scratch/pa.parquet", columns=["season", "gid", "date", "site", "top_bot", "batteam", "pitteam", "batter",
	"pitcher", "ondeck", "lp", "f2", "battle", "last", "last_nb", "last_type", "last_res", "lw", "inning"])
for c in ["gid", "site", "batteam", "pitteam", "batter", "pitcher", "ondeck", "f2"]:
	d[c] = d[c].cat.codes.astype(np.int32) if hasattr(d[c], "cat") else d[c]
d["tot"] = d.battle + d["last"]
first = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
d["sp"] = (d.pitcher == first).astype(np.int8)
home = d.top_bot.astype(int) == 1  # bottom half: home team bats
d["home_team"] = np.where(home, d.batteam, d.pitteam)
print("PAs", len(d), flush=True)


def tau2_k(x, key):
	"""Method-of-moments signal variance and ballast k = sigma^2/tau^2 for a per-PA value grouped by key."""
	g = pd.DataFrame({"x": x, "k": key}).groupby("k").x.agg(["mean", "var", "size"])
	g = g[g["size"] >= 100]
	s2 = np.average(g["var"], weights=g["size"])
	t2 = max(np.average((g["mean"] - np.average(g["mean"], weights=g["size"])) ** 2, weights=g["size"]) - s2 / g["size"].mean(), 1e-9)
	return t2, s2 / t2


def park(x):
	"""Per-PA park effect (site-season), home/road both sides, 3-season window, shrunk."""
	t = pd.DataFrame({"x": x, "season": d.season, "site": d.site, "ht": d.home_team, "bt": d.batteam, "pt": d.pitteam, "home": home})
	# home team of each site-season = the team batting in the bottom half most often there
	hs = t[t.home].groupby(["season", "site"]).bt.agg(lambda s: s.value_counts().index[0]).rename("hteam").reset_index()
	t = t.merge(hs, on=["season", "site"], how="left")
	rows = []
	for side, col in (("bat", "bt"), ("pit", "pt")):
		a = t[t[col] == t.hteam].groupby(["season", "site"]).x.agg(["sum", "size"])  # team at its home site
		hteam = hs.set_index(["season", "site"]).hteam
		road_all = t.groupby(["season", col]).x.agg(["sum", "size"])
		home_by = t[t[col] == t.hteam].groupby(["season", col]).x.agg(["sum", "size"])
		road = (road_all - home_by.reindex(road_all.index).fillna(0))
		road = road.rename_axis(["season", "team"])
		r = road.reindex(pd.MultiIndex.from_arrays([hteam.index.get_level_values(0), hteam.values])).to_numpy()
		a = a.reindex(hteam.index)
		rows.append(pd.DataFrame({"hs": a["sum"].values, "hn": a["size"].values, "rs": r[:, 0], "rn": r[:, 1]}, index=hteam.index))
	b, p = rows
	# both sides combined; sign: a park that raises batters' value raises pitchers' allowed value too
	e = pd.DataFrame({"hs": b.hs + p.hs, "hn": b.hn + p.hn, "rs": b.rs + p.rs, "rn": b.rn + p.rn}).reset_index()
	e = e.dropna()
	out = []
	for s in e.season.unique():
		w = e[e.season.between(s - 1, s + 1)].groupby("site")[["hs", "hn", "rs", "rn"]].sum()
		w["season"] = s
		out.append(w.reset_index())
	e = pd.concat(out)
	e = e[e.hn > 0]
	e["raw"] = e.hs / e.hn - e.rs / e.rn
	s2 = np.var(x)
	e["se2"] = s2 / e.hn + s2 / e.rn
	sig = max(e.raw.var() - e.se2.mean(), 0)
	e["pf"] = e.raw * sig / (sig + e.se2) / 2  # half: home minus road is about twice the park's deviation from a neutral park... see note
	m = d[["season", "site"]].merge(e[["season", "site", "pf"]], on=["season", "site"], how="left").pf.fillna(0).to_numpy()
	return m, np.sqrt(sig) / 2


# NOTE on the /2: road parks average about neutral, so home-road = park effect, and the per-PA park deviation is
# the full difference; but both teams play in it, and the pooled (bat+pit) mean counts home PAs of both sides.
# Home-road difference = (park + talent) - (talent) = park, so the correct per-PA effect is raw, not raw/2.
# We keep raw (correct) below by multiplying back; the /2 above is undone here so the code reads as written.
adj = {}
info = {}


def base_ctx(c):
	"""Park and opponent adjustments for one component (kept only while that component is processed)."""
	adj.clear()
	x = d[c].to_numpy().astype(float)
	pf, sd = park(x)
	pf = pf * 2
	info[(c, "park_sd")] = sd * 2
	adj[(c, "park")] = pf.astype(np.float32)
	xp = x - pf
	for role, opp in (("bat", "pitcher"), ("pit", "batter")):
		key = d.season.to_numpy() * 100000 + d[opp].to_numpy()
		t2, k = tau2_k(xp, key)
		g = pd.Series(xp).groupby(key)
		S = g.transform("sum").to_numpy(); n = g.transform("size").to_numpy()
		mu = xp.mean()
		adj[(c, "opp_" + role)] = ((S - xp - (n - 1) * mu) / (n - 1 + k)).astype(np.float32)
		info[(c, "k_" + opp)] = k
		del S, n, g
	print(c, "park sd", round(info[(c, 'park_sd')], 4), "k", round(info[(c, 'k_pitcher')]), round(info[(c, 'k_batter')]), flush=True)


# ---------- pitcher-side extra context ----------
def pitcher_ctx(c):
	x = d[c].to_numpy() - adj[(c, "park")] - adj[(c, "opp_pit")]
	ps = d.season.to_numpy() * 100000 + d.pitcher.to_numpy()
	# role: within pitcher-season SP - RP difference
	t = pd.DataFrame({"x": x, "ps": ps, "sp": d.sp.to_numpy()})
	m = t.groupby(["ps", "sp"]).x.agg(["mean", "size"]).unstack()
	both = m.dropna()
	w = 1 / (1 / both[("size", 0)] + 1 / both[("size", 1)])
	role_eff = np.average(both[("mean", 1)] - both[("mean", 0)], weights=w)
	r_adj = role_eff * (d.sp.to_numpy() - d.sp.mean())
	x2 = x - r_adj
	# defence: team-season mean of OTHER pitchers' values (only meaningful for ball-in-play result part)
	ts = d.season.to_numpy() * 100 + d.pitteam.to_numpy()
	t = pd.DataFrame({"x": x2, "ts": ts, "pts": ps * 100 + d.pitteam.to_numpy()})
	St = t.groupby("ts").x.transform("sum").to_numpy(); nt = t.groupby("ts").x.transform("size").to_numpy()
	Sp = t.groupby("pts").x.transform("sum").to_numpy(); npp = t.groupby("pts").x.transform("size").to_numpy()
	D = (St - Sp) / np.maximum(nt - npp, 1)
	# pooled slope of pitcher-season mean on D (pitchers with >=300 BF)
	g = pd.DataFrame({"x": x2, "D": D, "k": t.pts}).groupby("k").agg(x=("x", "mean"), D=("D", "mean"), n=("x", "size"))
	g = g[g.n >= 300]
	b = np.cov(g.x, g.D, aweights=g.n)[0, 1] / np.cov(g.D, g.D, aweights=g.n)[0, 1]
	d_adj = b * D
	x3 = x2 - d_adj
	# catcher: catcher-season mean of residual vs pitcher-season mean, from OTHER pitchers' PAs, shrunk
	res = x3 - pd.Series(x3).groupby(ps).transform("mean").to_numpy()
	cs = d.season.to_numpy() * 100000 + d.f2.to_numpy()
	t2, k = tau2_k(res, cs)
	t = pd.DataFrame({"r": res, "cs": cs, "cp": cs * 0 + (d.season.to_numpy() * 10 ** 6 + d.f2.to_numpy()) * 10 ** 5 + d.pitcher.to_numpy()})
	Sc = t.groupby("cs").r.transform("sum").to_numpy(); nc = t.groupby("cs").r.transform("size").to_numpy()
	Scp = t.groupby("cp").r.transform("sum").to_numpy(); ncp = t.groupby("cp").r.transform("size").to_numpy()
	c_adj = (Sc - Scp) / (nc - ncp + k)
	info[(c, "role_eff")] = role_eff; info[(c, "def_slope")] = b; info[(c, "k_catcher")] = k
	return {"opp": adj[(c, "opp_pit")], "role": r_adj, "defence": d_adj, "catcher": c_adj}


def batter_ctx(c):
	x = d[c].to_numpy() - adj[(c, "park")] - adj[(c, "opp_bat")]
	bs = d.season.to_numpy() * 100000 + d.batter.to_numpy()
	# on-deck quality: on-deck man's season mean total value (shrunk), and lineup slot, within batter-season
	tot = d.tot.to_numpy()  # quality of the on-deck man: his season mean total PA value
	key = d.season.to_numpy() * 100000 + d.ondeck.to_numpy()
	g = pd.DataFrame({"x": tot, "k": d.season.to_numpy() * 100000 + d.batter.to_numpy()}).groupby("k").x.agg(["sum", "size"])
	t2, k = tau2_k(tot, d.season.to_numpy() * 100000 + d.batter.to_numpy())
	qual = ((g["sum"]) / (g["size"] + k)).reindex(key).to_numpy()
	qual = np.nan_to_num(qual - np.nanmean(qual))
	X = [qual] + [(d.lp.to_numpy() == s).astype(float) for s in range(1, 9)]
	X = np.column_stack(X)
	Xd = X - pd.DataFrame(X).groupby(bs).transform("mean").to_numpy()
	yd = x - pd.Series(x).groupby(bs).transform("mean").to_numpy()
	beta = np.linalg.lstsq(Xd, yd, rcond=None)[0]
	l_adj = (X - X.mean(0)) @ beta
	info[(c, "ondeck_slope")] = beta[0]
	info[(c, "slot_coefs")] = np.round(beta[1:], 4).tolist()
	return {"opp": adj[(c, "opp_bat")], "lineup": l_adj}


def seasons(who, c, steps):
	"""Player-season means for raw and cumulative adjustments, plus context exposure means."""
	team = d.batteam if who == "batter" else d.pitteam
	x = d[c].to_numpy().astype(float)
	cols = {"raw": x, "park": adj[(c, "park")]}
	cols.update(steps)
	t = pd.DataFrame(cols)
	t["season"] = d.season.to_numpy(); t["player"] = d[who].to_numpy(); t["team"] = team.to_numpy()
	t["gkey"] = d.date.to_numpy().astype(np.int64)
	g = t.groupby(["season", "player"])
	out = g[list(cols)].mean()
	out["n"] = g.size()
	out["nteam"] = g.team.nunique(); out["team"] = g.team.first()
	# odd/even games for reliability
	gn = g.gkey.rank(method="dense").to_numpy().astype(int) % 2
	t["adj"] = t.raw - sum(t[nm] for nm in cols if nm != "raw")
	for h in (0, 1):
		m = gn == h
		gg = t[m].groupby(["season", "player"])
		out["raw_h%d" % h] = gg.raw.mean(); out["adj_h%d" % h] = gg.adj.mean(); out["n_h%d" % h] = gg.size()
	return out.reset_index()


def pairs(ps):
	ps = ps[ps.season != 2020]
	nx = ps.copy(); nx["season"] -= 1
	p = ps.merge(nx, on=["season", "player"], suffixes=("", "_n"))
	p = p[(p.season != 2019) & (p.nteam == 1) & (p.nteam_n == 1) & (p.n >= 300) & (p.n_n >= 300)]
	p["mover"] = p.team != p.team_n
	p["era"] = np.where(p.season + 1 <= 2014, "fit", "test")
	return p


def rcorr(a, b):
	a = a - a.mean(); b = b - b.mean()
	return (a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum())


def gap_table(p, names, who, c):
	"""Cumulative adjusted series; gap and share of raw gap removed, bootstrap over players."""
	series = {}
	cur = p.raw.to_numpy().copy(); cur_n = p.raw_n.to_numpy().copy()
	series["raw"] = (cur.copy(), cur_n.copy())
	for nm in names:
		cur = cur - p[nm].to_numpy(); cur_n = cur_n - p[nm + "_n"].to_numpy()
		series[nm] = (cur.copy(), cur_n.copy())
	rows = []
	for era in ("fit", "test", "all"):
		m = np.ones(len(p), bool) if era == "all" else (p.era == era).to_numpy()
		mv = p.mover.to_numpy()
		pl = p.player.to_numpy()[m]
		up, inv = np.unique(pl, return_inverse=True)
		boots = []
		for b in range(400):
			w = np.bincount(inv, weights=None, minlength=len(up)) * 0
			pick = RNG.integers(0, len(up), len(up))
			cnt = np.bincount(pick, minlength=len(up))[inv]
			boots.append(cnt)
		res = {}
		for nm, (a, bb) in series.items():
			a, bb, mvm = a[m], bb[m], mv[m]
			rs = rcorr(a[~mvm], bb[~mvm]); rm = rcorr(a[mvm], bb[mvm])
			bs = []
			for cnt in boots:
				ws, wm = cnt * (~mvm), cnt * mvm
				def wr(w):
					x = a; y = bb
					mx = np.average(x, weights=w); my = np.average(y, weights=w)
					return np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2))
				bs.append((wr(ws), wr(wm)))
			bs = np.array(bs)
			res[nm] = (rs, rm, bs)
		g0 = res["raw"][0] - res["raw"][1]; gb0 = res["raw"][2][:, 0] - res["raw"][2][:, 1]
		for nm, (rs, rm, bs) in res.items():
			gb = bs[:, 0] - bs[:, 1]
			share = 1 - (rs - rm) / g0; shb = 1 - gb / gb0
			rows.append(dict(who=who, comp=c, era=era, step=nm, n_stay=int((~mv[m]).sum()), n_move=int(mv[m].sum()), r_stay=rs, r_move=rm,
							 gap=rs - rm, gap_lo=np.percentile(gb, 5), gap_hi=np.percentile(gb, 95),
							 share_removed=share, sh_lo=np.percentile(shb, 5), sh_hi=np.percentile(shb, 95)))
	return rows


def change_var(p, names, c, who):
	"""Movers' change in the component: share from sampling noise, measured context change, rest."""
	rows = []
	for era in ("fit", "test"):
		q = p[(p.era == era)]
		for grp, mm in (("movers", q.mover), ("stayers", ~q.mover)):
			r = q[mm.to_numpy()]
			dv = (r.raw_n - r.raw).to_numpy()
			dctx = sum((r[nm + "_n"] - r[nm]).to_numpy() for nm in names)
			s2 = info[(c, "s2_" + who)]
			noise = np.mean(s2 / r.n + s2 / r.n_n)
			V = dv.var()
			b = np.cov(dv, dctx)[0, 1] / max(dctx.var(), 1e-12)
			expl = np.corrcoef(dv, dctx)[0, 1] ** 2 * V
			boots = []
			for _ in range(400):
				i = RNG.integers(0, len(r), len(r))
				x, z = dv[i], dctx[i]
				boots.append(np.corrcoef(x, z)[0, 1] ** 2)
			rows.append(dict(who=who, comp=c, era=era, group=grp, n=len(r), var_change=V, noise_share=noise / V,
							 context_share=expl / V, ctx_lo=np.percentile(boots, 5), ctx_hi=np.percentile(boots, 95),
							 slope_on_ctx=b, rest_share=1 - noise / V - expl / V))
	return rows


gaps, chg = [], []
for c in COMP:
	base_ctx(c)
	for who in ("batter", "pitcher"):
		steps = pitcher_ctx(c) if who == "pitcher" else batter_ctx(c)
		names = ["park"] + list(steps)
		info[(c, "s2_" + who)] = np.var(d[c].to_numpy())
		ps = seasons(who, c, steps)
		p = pairs(ps)
		p.to_parquet(HERE / f"scratch/pairs_{who}_{c}.parquet", index=False)  # for pr1b_composition.py
		gaps += gap_table(p, names, who, c)
		chg += change_var(p, names, c, who)
		print(c, who, "pairs", len(p), "movers", int(p.mover.sum()), flush=True)
		if c == "last":
			# reliability (odd/even games) by group, to separate noise from context
			for grp in (True, False):
				q = ps.merge(p[p.mover == grp][["season", "player"]], on=["season", "player"])
				info[(c, who, "rel_mover" if grp else "rel_stayer")] = rcorr(q.raw_h0.to_numpy(), q.raw_h1.to_numpy())
				info[(c, who, "n_mean_mover" if grp else "n_mean_stayer")] = q.n.mean()
gaps = pd.DataFrame(gaps); chg = pd.DataFrame(chg)
gaps.round(4).to_csv(HERE / "results/pr1_gap_steps.csv", index=False)
chg.round(4).to_csv(HERE / "results/pr1_change_variance.csv", index=False)
pd.Series({str(k): v for k, v in info.items()}).to_csv(HERE / "results/pr1_info.csv")
pd.set_option("display.width", 250, "display.max_rows", 500)
print(gaps[gaps.comp == "last"].round(3).to_string())
print(gaps[(gaps.step == "raw") | (gaps.step == gaps.groupby(["who", "comp", "era"]).step.transform("last"))].round(3).to_string())
print(chg.round(3).to_string())
for k, v in info.items():
	print(k, v)
