"""Part 1: component, handedness and direction park factors, and a per-PA park term.

Run from the worktree root:  python3 poc/value-discovery/agents/context-v2/park.py

Definitions (all per season t, park = a home team's main site, pooled over t-1..t+1 while the
main site is unchanged, as the prior study did):
  home sample  plate appearances in games at the park;
  road sample  plate appearances in the home team's road games.
  "opp" factors use only the OTHER teams' batting in both samples (visitors at the park, home
  teams against this team on the road), so a hitter's own results never enter the factor
  that is used to test him. "all" factors use every plate appearance (production version).
Event factor f[e, side] = (home rate / road rate), corrected for the park being absent from
the road schedule (f = raw * N / (N - 1 + raw), N = 30), then shrunk in logs toward 1 with a
weight sigma^2 / (sigma^2 + noise); sigma^2 (the true spread of park effects) is estimated on
1998-2014 only as var(log raw) - mean(noise), noise = 1/n_home + 1/n_road (Poisson).
Events: 1B, 2B, 3B, HR, BB (unintentional), K, ROE. HBP and IBB get no factor.

Variants of the per-PA park term T (runs the park added to this plate appearance):
  v1   one scalar factor per park: additive run value per PA, same machinery (the analogue
       of the prior study's single run factor);
  v1h  scalar factor per park and batter side;
  v2L  component factors by side, applied to the LEAGUE event mix for this matchup;
  v2   component factors by side, applied to the matchup's own event mix (batter's and
       pitcher's event rates combined by odds ratio around the league rate for that
       batter-side/pitcher-hand cell, each shrunk with 200 PA of league rate);
  v3   as v2 for walks and strikeouts, but balls in play and home runs are valued by
       DIRECTION (pull / centre / opposite field, from Retrosheet `loc`): an additive factor
       on the value of a batted ball hit that way, times the matchup's chance of putting a
       ball in play that way (batter's own spray, shrunk with 100 batted balls).
  prior the prior study's runs-per-game factor (all games, 10% regression), for reference.
Every term is centred so the PA-weighted league mean is zero each season. It is booked
once: -T on the batter, +T on the pitcher of the same plate appearance (identical number,
so the batting and pitching sides of the league stay equal).
"""
from __future__ import annotations

import json
import pathlib
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
TRAIN_END = 2014
N_TEAMS = 30
EVS = [1, 2, 3, 4, 5, 7, 8]
EVN = {0: "out", 1: "1B", 2: "2B", 3: "3B", 4: "HR", 5: "BB", 6: "HBP", 7: "K", 8: "ROE", 9: "IBB"}
N0_PA, N0_BIP = 200.0, 100.0
RNG = np.random.default_rng(20261130)


def load() -> pd.DataFrame:
	pa = pd.read_parquet(SCRATCH / "pa.parquet", columns=["season", "gid", "date", "site", "home", "batteam", "pitteam", "batter", "pitcher", "bh", "ph", "isp", "ev", "lw", "fdir", "starter"])
	for c in ("home", "batteam", "pitteam", "site", "bh", "ph", "batter", "pitcher"):
		pa[c] = pa[c].astype(str)
	main = pa.groupby(["season", "home"]).site.agg(lambda s: s.value_counts().index[0]).rename("main_site")
	pa = pa.join(main, on=["season", "home"])
	pa["main"] = pa.site == pa.main_site
	pa["vis"] = np.where(pa.batteam == pa.home, pa.pitteam, pa.batteam)
	pa["hb"] = pa.batteam == pa.home
	# batting value relative to the batter's type (pitchers batting vs pitchers), per season
	pa["v"] = (pa.lw - pa.groupby(["season", "isp"]).lw.transform("mean")).astype(np.float32)
	# pull / centre / opposite field relative to the side the batter hit from
	pa["pdir"] = np.where(pa.fdir == 0, 0, np.where(pa.fdir == 2, 2, np.where((pa.fdir == 1) == (pa.bh == "R"), 1, 3))).astype(np.int8)
	pa["bipd"] = (pa.ev.isin([0, 1, 2, 3, 4, 8]) & (pa.pdir > 0))
	return pa


def pool3(t: pd.DataFrame, main: pd.Series, k: int = 1) -> pd.DataFrame:
	"""Sum a (season, team, ...) table over seasons t-k..t+k where the team kept its main site."""
	keys = list(t.index.names)
	base = t.reset_index()
	frames = []
	for d in range(-k, k + 1):
		x = base.copy()
		x["src_site"] = pd.MultiIndex.from_arrays([x.season, x.team]).map(main).to_numpy()
		x["season"] = x.season - d
		x["dst_site"] = pd.MultiIndex.from_arrays([x.season, x.team]).map(main).to_numpy()
		frames.append(x[x.src_site == x.dst_site])
	return pd.concat(frames).drop(columns=["src_site", "dst_site"]).groupby(keys).sum()


def samples(pa: pd.DataFrame, kind: str) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Home-park and road plate appearances, keyed by the park's team."""
	h = pa[(pa.main & (pa.batteam != pa.home)) if kind == "opp" else pa.main].assign(team=lambda d: d.home)
	if kind == "opp":
		r = pa[pa.hb].assign(team=lambda d: d.pitteam)  # home teams batting against this team on the road
	else:
		r = pa.assign(team=lambda d: d.vis)
	return h, r


def shrink_log(raw: pd.Series, noise: pd.Series, train: np.ndarray) -> tuple[pd.Series, float]:
	lr = np.log(raw)
	s2 = max(float(lr[train].var() - noise[train].mean()), 1e-6)
	return np.exp(lr * s2 / (s2 + noise)), s2


def shrink_add(raw: pd.Series, noise: pd.Series, train: np.ndarray) -> tuple[pd.Series, float]:
	s2 = max(float(raw[train].var() - noise[train].mean()), 1e-9)
	return raw * s2 / (s2 + noise), s2


def factors(pa: pd.DataFrame, kind: str) -> dict:
	main = pa.groupby(["season", "home"]).main_site.first()
	main.index.names = ["season", "team"]
	h, r = samples(pa, kind)
	out, info = {}, {}
	# component factors by side
	cnt, raw_c = {}, {}
	for nm, d in (("h", h), ("r", r)):
		c = d.groupby(["season", "team", "bh"]).ev.value_counts().unstack(fill_value=0)
		c = c.reindex(columns=range(10), fill_value=0)
		c["n"] = c.sum(axis=1)
		raw_c[nm] = c
		cnt[nm] = pool3(c, main)
	out["compH"] = hier_comp(raw_c, main, info)
	idx = cnt["h"].index.intersection(cnt["r"].index)
	H, R = cnt["h"].loc[idx], cnt["r"].loc[idx]
	train = (idx.get_level_values("season") <= TRAIN_END)
	comp = pd.DataFrame(index=idx)
	for e in EVS:
		raw = ((H[e] + 0.5) / H.n) / ((R[e] + 0.5) / R.n)
		full = raw * N_TEAMS / (N_TEAMS - 1 + raw)
		noise = 1 / (H[e] + 0.5) + 1 / (R[e] + 0.5)
		for side in ("L", "R"):
			m = idx.get_level_values("bh") == side
			f, s2 = shrink_log(full[m], noise[m], train[m])
			comp.loc[m, e] = f
			info[f"{EVN[e]} {side}: true sd of log factor (3-yr), training"] = round(float(np.sqrt(s2)), 4)
	out["comp"] = comp
	# scalar additive factors on value per PA, overall and by side
	for tag, keys in (("v1", ["season", "team"]), ("v1h", ["season", "team", "bh"])):
		st = {}
		for nm, d in (("h", h), ("r", r)):
			g = d.assign(v2=d.v.astype(float) ** 2).groupby(keys).agg(s=("v", "sum"), ss=("v2", "sum"), n=("v", "size"))
			st[nm] = pool3(g, main)
		ix = st["h"].index.intersection(st["r"].index)
		Hs, Rs = st["h"].loc[ix], st["r"].loc[ix]
		raw = (Hs.s / Hs.n - Rs.s / Rs.n) * (N_TEAMS - 1) / N_TEAMS
		var = (Hs.ss + Rs.ss) / (Hs.n + Rs.n)
		noise = var / Hs.n + var / Rs.n
		tr = ix.get_level_values("season") <= TRAIN_END
		f, s2 = shrink_add(raw, noise, tr)
		out[tag] = f
		info[f"{tag}: true sd of park run value per PA (3-yr), training"] = round(float(np.sqrt(s2)), 5)
	out["dir"] = direction(h, r, main, info, 1, "")
	out["dirw"] = direction(h, r, main, info, 3, " (7-yr window)")
	out["info"] = info
	return out


def hier_comp(raw_c: dict, main: pd.Series, info: dict, k: int = 3) -> pd.DataFrame:
	"""Component factors by side, shrunk in two levels: the park's both-sides factor for each
	event toward 1, then each side's deviation from it toward 0, over a 7-season window
	(same main site). Each level's true spread is estimated on 1998-2014."""
	H = pool3(raw_c["h"], main, k)
	R = pool3(raw_c["r"], main, k)
	idx = H.index.intersection(R.index)
	H, R = H.loc[idx], R.loc[idx]
	both_i = idx.droplevel("bh")
	HB, RB = H.groupby(level=["season", "team"]).sum(), R.groupby(level=["season", "team"]).sum()
	trb = HB.index.get_level_values("season") <= TRAIN_END
	tr = idx.get_level_values("season") <= TRAIN_END
	comp = pd.DataFrame(index=idx)
	for e in EVS:
		rb = ((HB[e] + 0.5) / HB.n) / ((RB[e] + 0.5) / RB.n)
		fb = rb * N_TEAMS / (N_TEAMS - 1 + rb)
		nb = 1 / (HB[e] + 0.5) + 1 / (RB[e] + 0.5)
		fbs, s2b = shrink_log(fb, nb, trb)
		rh = ((H[e] + 0.5) / H.n) / ((R[e] + 0.5) / R.n)
		fh = rh * N_TEAMS / (N_TEAMS - 1 + rh)
		dev = np.log(fh) - np.log(fb.reindex(both_i).to_numpy())
		nd = (1 / (H[e] + 0.5) + 1 / (R[e] + 0.5)) - nb.reindex(both_i).to_numpy()
		s2d = max(float(dev[tr].var() - nd[tr].mean()), 1e-6)
		comp[e] = np.exp(np.log(fbs.reindex(both_i).to_numpy()) + dev * s2d / (s2d + nd))
		info[f"hier {EVN[e]}: true sd of both-sides log factor / of side deviation (7-yr), training"] = [round(float(np.sqrt(s2b)), 4), round(float(np.sqrt(s2d)), 4)]
	return comp


def direction(h: pd.DataFrame, r: pd.DataFrame, main: pd.Series, info: dict, k: int, tag: str) -> pd.Series:
	"""Directional additive factors on value per batted ball, by side and pull/centre/opposite."""
	st = {}
	for nm, d in (("h", h), ("r", r)):
		b = d[d.bipd]
		g = b.assign(v2=b.v.astype(float) ** 2).groupby(["season", "team", "bh", "pdir"]).agg(s=("v", "sum"), ss=("v2", "sum"), n=("v", "size"))
		st[nm] = pool3(g, main, k)
	ix = st["h"].index.intersection(st["r"].index)
	Hs, Rs = st["h"].loc[ix], st["r"].loc[ix]
	raw = (Hs.s / Hs.n - Rs.s / Rs.n) * (N_TEAMS - 1) / N_TEAMS
	var = (Hs.ss + Rs.ss) / (Hs.n + Rs.n)
	noise = var / Hs.n + var / Rs.n
	dfac = pd.Series(index=ix, dtype=float)
	for side in ("L", "R"):
		for pd_ in (1, 2, 3):
			m = (ix.get_level_values("bh") == side) & (ix.get_level_values("pdir") == pd_)
			tr = m & (ix.get_level_values("season") <= TRAIN_END)
			s2 = max(float(raw[tr].var() - noise[tr].mean()), 1e-9)
			dfac[m] = raw[m] * s2 / (s2 + noise[m])
			info[f"direction{tag} {side} {['', 'pull', 'centre', 'opposite'][pd_]}: true sd of park value per batted ball, training"] = round(float(np.sqrt(s2)), 4)
	return dfac


def ratios(pa: pd.DataFrame, who: str, cell: pd.DataFrame, scope: str) -> pd.DataFrame:
	"""Each player's event rates as a ratio to what the league did in the same cells
	(batter side x pitcher hand x pitcher-batting), shrunk with N0_PA of league rate.
	scope 'own': his season; 'other': his career minus this season (no own-season data)."""
	es, os_ = [], []
	for _, q in pa.groupby("season"):
		E = pd.DataFrame(cell.reindex(pd.MultiIndex.from_arrays([q.season, q.bh, q.ph, q.isp])).to_numpy(np.float32), columns=cell.columns, index=q.index)
		O = pd.get_dummies(q.ev).reindex(columns=cell.columns, fill_value=0).astype(np.float32)
		key = [q.season, q[who]]
		es.append(E.groupby(key).sum())
		os_.append(O.groupby(key).sum())
	Es, Os = pd.concat(es), pd.concat(os_)
	if scope == "other":
		pl = Es.index.get_level_values(1)
		Es = Es.groupby(pl).transform("sum") - Es
		Os = Os.groupby(pl).transform("sum") - Os
	n_e = Es.sum(axis=1)
	k = Es.div(n_e.replace(0, np.nan), axis=0).fillna(0) * N0_PA
	rt = (Os + k) / (Es + k)
	return rt.fillna(1.0)


def spray(pa: pd.DataFrame, scope: str) -> pd.DataFrame:
	"""Batter's share of his directed batted balls going pull / centre / opposite, shrunk to
	the league by side with N0_BIP batted balls."""
	b = pa[pa.bipd]
	lg = b.groupby(["season", "bh"]).pdir.value_counts(normalize=True).unstack()
	c = b.groupby(["season", "batter", "bh"]).pdir.value_counts().unstack(fill_value=0).reindex(columns=[1, 2, 3], fill_value=0)
	if scope == "other":
		grp = [c.index.get_level_values("batter"), c.index.get_level_values("bh")]
		c = c.groupby(grp).transform("sum") - c
	n = c.sum(axis=1)
	prior = lg.reindex(pd.MultiIndex.from_arrays([c.index.get_level_values("season"), c.index.get_level_values("bh")])).to_numpy()
	sh = (c.to_numpy() + N0_BIP * prior) / (n.to_numpy()[:, None] + N0_BIP)
	return pd.DataFrame(sh, index=c.index, columns=[1, 2, 3])


def terms(pa: pd.DataFrame, fac: dict, scope: str) -> pd.DataFrame:
	"""Per-PA park term for every variant (runs added by the park; centred per season).
	Computed one season at a time to keep memory small."""
	lw = pa.groupby(["season", "ev"]).lw.first().unstack()
	cell = pa.groupby(["season", "bh", "ph", "isp"]).ev.value_counts(normalize=True).unstack(fill_value=0).reindex(columns=range(10), fill_value=0)
	rb, rp = ratios(pa, "batter", cell, scope), ratios(pa, "pitcher", cell, scope)
	spr = spray(pa, scope)
	lgsp_t = pa[pa.bipd].groupby(["season", "bh"]).pdir.value_counts(normalize=True).unstack()
	ev_col = {e: i for i, e in enumerate(EVS)}
	cols = ["v2L", "v2", "v2h", "v3", "v3h", "v1", "v1h"]
	T = pd.DataFrame(0.0, index=pa.index, columns=cols, dtype=np.float32)
	for season, q in pa.groupby("season"):
		L = cell.reindex(pd.MultiIndex.from_arrays([q.season, q.bh, q.ph, q.isp])).to_numpy()
		P = L * rb.reindex(pd.MultiIndex.from_arrays([q.season, q.batter])).to_numpy() * rp.reindex(pd.MultiIndex.from_arrays([q.season, q.pitcher])).to_numpy()
		P[:, 0] = 0
		ssum = P.sum(axis=1)
		over = ssum > 0.95
		P[over] *= (0.95 / ssum[over])[:, None]
		P[:, 0] = 1 - P.sum(axis=1)
		key = pd.MultiIndex.from_arrays([q.season, q.home, q.bh])
		mainv = q.main.to_numpy()[:, None]
		comp = np.where(mainv, np.nan_to_num(fac["comp"].reindex(key).to_numpy(), nan=1.0), 1.0)
		compH = np.where(mainv, np.nan_to_num(fac["compH"].reindex(key).to_numpy(), nan=1.0), 1.0)
		lws = lw.loc[season].to_numpy()
		gain = lws - lws[0]
		out = {}
		out["v2L"] = sum(L[:, e] * (comp[:, ev_col[e]] - 1) * gain[e] for e in EVS)
		out["v2"] = sum(P[:, e] * (comp[:, ev_col[e]] - 1) * gain[e] for e in EVS)
		out["v2h"] = sum(P[:, e] * (compH[:, ev_col[e]] - 1) * gain[e] for e in EVS)
		sp = spr.reindex(pd.MultiIndex.from_arrays([q.season, q.batter, q.bh])).to_numpy()
		lgsp = lgsp_t.reindex(pd.MultiIndex.from_arrays([q.season, q.bh])).to_numpy()
		sp = np.where(np.isnan(sp), lgsp, sp)
		p_bip = P[:, [0, 1, 2, 3, 4, 8]].sum(axis=1)
		for tag, dk, cm in (("v3", "dir", comp), ("v3h", "dirw", compH)):
			dirf = np.column_stack([fac[dk].reindex(pd.MultiIndex.from_arrays([q.season, q.home, q.bh, np.full(len(q), d)])).fillna(0).to_numpy() for d in (1, 2, 3)])
			dirf = np.where(mainv, dirf, 0.0)
			out[tag] = sum(P[:, e] * (cm[:, ev_col[e]] - 1) * gain[e] for e in (5, 7)) + p_bip * (sp * dirf).sum(axis=1)
		out["v1"] = np.where(q.main, fac["v1"].reindex(pd.MultiIndex.from_arrays([q.season, q.home])).fillna(0).to_numpy(), 0.0)
		out["v1h"] = np.where(q.main, fac["v1h"].reindex(key).fillna(0).to_numpy(), 0.0)
		for c in cols:
			x = np.asarray(out[c], dtype=float)
			T.loc[q.index, c] = (x - x.mean()).astype(np.float32)
	return T


def prior_term(pa: pd.DataFrame) -> np.ndarray:
	"""The prior study's run park factor (all games, runs per game, 3 seasons, 10% regression)."""
	g = pd.read_parquet(SCRATCH / "games.parquet")
	g = g.assign(runs=g.vruns + g.hruns)
	main_site = g.groupby(["season", "hometeam"]).site.agg(lambda s: s.value_counts().index[0])
	home = g.groupby(["season", "hometeam"]).runs.agg(["sum", "size"])
	road = g.groupby(["season", "visteam"]).runs.agg(["sum", "size"])
	pf = {}
	for (season, team) in home.index:
		hs = hn = rs = rn = 0.0
		for y in (season - 1, season, season + 1):
			if (y, team) in home.index and main_site.get((y, team)) == main_site[(season, team)]:
				hs += home.loc[(y, team), "sum"]; hn += home.loc[(y, team), "size"]
				rs += road.loc[(y, team), "sum"]; rn += road.loc[(y, team), "size"]
		raw = (hs / hn) / (rs / rn)
		pf[(season, team)] = 1 + 0.9 * (raw * 30 / (29 + raw) - 1)
	pf = pd.Series(pf)
	rpa = (g.groupby("season").runs.sum() / pa.groupby("season").size())
	f = pf.reindex(pd.MultiIndex.from_arrays([pa.season, pa.home])).to_numpy()
	t = np.where(pa.main, (f - 1) * pa.season.map(rpa).to_numpy(), 0.0)
	return t - pd.Series(t).groupby(pa.season.to_numpy()).transform("mean").to_numpy()


def wslope(x, y, w):
	xm, ym = np.average(x, weights=w), np.average(y, weights=w)
	return float((w * (x - xm) * (y - ym)).sum() / (w * (x - xm) ** 2).sum())


def wrss(y, w):
	return float((w * (y - np.average(y, weights=w)) ** 2).sum())


def home_road(pa: pd.DataFrame, T: pd.DataFrame, role: str, seasons) -> dict:
	"""Same player, same team-stint, same season: does his home-minus-road gap follow the park
	term? 150+ PA (batters faced) at home and on the road. Returns slopes before/after each
	variant and the share of the gap's variance each variant removes, with bootstrap intervals."""
	who, team = ("batter", "batteam") if role == "bat" else ("pitcher", "pitteam")
	sel = pa.season.isin(seasons).to_numpy() & (~pa.isp.to_numpy() if role == "bat" else True)
	d = pd.DataFrame({"season": pa.season[sel], "p": pa[who][sel], "team": pa[team][sel], "home": pa.home[sel] == pa[team][sel], "v": pa.v[sel], "bh": pa.bh[sel]})
	sign = 1 if role == "bat" else 1  # value is from the batter's side; for pitchers it is value allowed
	for c in T.columns:
		d[c] = T[c][sel].to_numpy() * sign
	cols = ["v"] + list(T.columns)
	g = d.groupby(["season", "p", "team", "home"])[cols].agg(["sum"]).droplevel(1, axis=1)
	n = d.groupby(["season", "p", "team", "home"]).size()
	g = g.div(n, axis=0).assign(n=n).unstack("home").dropna()
	g = g[(g[("n", True)] >= 150) & (g[("n", False)] >= 150)]
	w = (1 / (1 / g[("n", True)] + 1 / g[("n", False)])).to_numpy()
	gap = {c: (g[(c, True)] - g[(c, False)]).to_numpy() for c in cols}
	var = list(T.columns)
	res = {"player-stint-seasons": int(len(g))}
	boot = [RNG.integers(0, len(w), len(w)) for _ in range(400)]

	def stat(fn):
		pt = fn(np.arange(len(w)))
		bs = [fn(i) for i in boot]
		return [round(pt, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]

	y = gap["v"]
	res["slope of raw gap on each term (1 = term fully explains the gap)"] = {k: stat(lambda i, k=k: wslope(gap[k][i], y[i], w[i])) for k in var}
	res["after adjusting with v1: slope of what is left on each term"] = {k: stat(lambda i, k=k: wslope(gap[k][i], (y - gap["v1"])[i], w[i])) for k in var}
	res["after adjusting with v2: slope of what is left on each term"] = {k: stat(lambda i, k=k: wslope(gap[k][i], (y - gap["v2"])[i], w[i])) for k in var}
	res["after adjusting with v3: slope of what is left on each term"] = {k: stat(lambda i, k=k: wslope(gap[k][i], (y - gap["v3"])[i], w[i])) for k in var}
	res["after adjusting with prior: slope of what is left on each term"] = {k: stat(lambda i, k=k: wslope(gap[k][i], (y - gap["prior"])[i], w[i])) for k in var}
	# variance removed, as a share of what v1 removes (positive = better than v1)
	base = lambda i: wrss(y[i], w[i])
	red = {k: (lambda i, k=k: (base(i) - wrss((y - gap[k])[i], w[i]))) for k in var}
	res["gap variance removed, per mille of the raw gap variance"] = {k: stat(lambda i, k=k: 1000 * red[k](i) / base(i)) for k in var}
	res["gap variance removed minus v1's, per mille of raw"] = {k: stat(lambda i, k=k: 1000 * (red[k](i) - red["v1"](i)) / base(i)) for k in var if k != "v1"}
	# by batter side (for batters: the side he hit from most; for pitchers: skipped)
	if role == "bat":
		side = d.groupby(["season", "p", "team"]).bh.agg(lambda s: s.value_counts().index[0])
		sd = side.reindex(g.index).to_numpy()
		for s in ("L", "R"):
			m = sd == s
			res[f"side {s}: n"] = int(m.sum())
			res[f"side {s}: residual slope on the v1h-minus-v1 term gap after v1 (handedness left over)"] = round(wslope((gap["v1h"] - gap["v1"])[m], (y - gap["v1"])[m], w[m]), 3)
			res[f"side {s}: residual slope on the prior term after v1 / after v2 / after v3"] = [round(wslope(gap["prior"][m], (y - gap[k])[m], w[m]), 3) for k in ("v1", "v2", "v3")]
			res[f"side {s}: gap variance removed per mille, v1 / v1h / v2 / v3"] = [round(1000 * (wrss(y[m], w[m]) - wrss((y - gap[k])[m], w[m])) / wrss(y[m], w[m]), 2) for k in ("v1", "v1h", "v2", "v3")]
	return res


def gap_table(pa: pd.DataFrame, T: pd.DataFrame, role: str, seasons) -> tuple[pd.DataFrame, np.ndarray, dict]:
	"""Per player-stint-season (150+ PA home and road): weights and home-minus-road gaps."""
	who, team = ("batter", "batteam") if role == "bat" else ("pitcher", "pitteam")
	sel = pa.season.isin(seasons).to_numpy() & (~pa.isp.to_numpy() if role == "bat" else True)
	d = pd.DataFrame({"season": pa.season[sel], "p": pa[who][sel], "team": pa[team][sel], "home": pa.home[sel] == pa[team][sel], "v": pa.v[sel]})
	for c in T.columns:
		d[c] = T[c][sel].to_numpy()
	cols = ["v"] + list(T.columns)
	keys = ["season", "p", "team", "home"]
	g = d.groupby(keys)[cols].mean().assign(n=d.groupby(keys).size()).unstack("home").dropna()
	g = g[(g[("n", True)] >= 150) & (g[("n", False)] >= 150)]
	w = (1 / (1 / g[("n", True)] + 1 / g[("n", False)])).to_numpy()
	return g, w, {c: (g[(c, True)] - g[(c, False)]).to_numpy() for c in cols}


def stacked(pa: pd.DataFrame, T: pd.DataFrame, role: str) -> dict:
	"""Weights for each layer of detail fitted on 1998-2014 home/road gaps, scored on 2015-2025.
	Tells how much of each layer (side, components and player mix, direction) carries real
	information once it is given the weight the training seasons say it deserves."""
	models = {"S1 scalar": lambda x: [x["v1"]], "S2 scalar + side": lambda x: [x["v1"], x["v1h"] - x["v1"]],
		"S3 scalar + side + components/mix (hier.)": lambda x: [x["v1"], x["v1h"] - x["v1"], x["v2h"] - x["v1h"]],
		"S4 S3 + direction (hier.)": lambda x: [x["v1"], x["v1h"] - x["v1"], x["v2h"] - x["v1h"], x["v3h"] - x["v2h"]],
		"S5 components/mix alone (hier.)": lambda x: [x["v2h"]]}
	_, wtr, gtr = gap_table(pa, T, role, range(1998, 2015))
	_, wte, gte = gap_table(pa, T, role, range(2015, 2026))
	out, err = {}, {}
	for nm, f in models.items():
		X = np.column_stack([np.ones(len(wtr))] + f(gtr))
		sw = np.sqrt(wtr)
		b = np.linalg.lstsq(X * sw[:, None], gtr["v"] * sw, rcond=None)[0]
		Xt = np.column_stack([np.ones(len(wte))] + f(gte))
		err[nm] = gte["v"] - Xt[:, 1:] @ b[1:]
		out[nm + ": fitted weights (training)"] = [round(float(x), 3) for x in b[1:]]
	y = gte["v"]
	boot = [RNG.integers(0, len(wte), len(wte)) for _ in range(400)]
	base = lambda i: wrss(y[i], wte[i])
	for nm in models:
		f = lambda i, nm=nm: 1000 * (base(i) - wrss(err[nm][i], wte[i])) / base(i)
		g = lambda i, nm=nm: 1000 * (wrss(err["S1 scalar"][i], wte[i]) - wrss(err[nm][i], wte[i])) / base(i)
		bs, bd = [f(i) for i in boot], [g(i) for i in boot]
		out[nm + ": test gap variance removed, per mille [pt, lo, hi]; gain over S1"] = [round(f(np.arange(len(y))), 2), round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2), round(g(np.arange(len(y))), 2), round(float(np.percentile(bd, 2.5)), 2), round(float(np.percentile(bd, 97.5)), 2)]
	out["test player-stint-seasons"] = int(len(y))
	return out


def loo_scalar(pa: pd.DataFrame, fa: dict) -> dict:
	"""How much of the prior study's home/road result came from the player's own games?
	Scalar all-batters factor (v1all) for the hitter's home park, with and without his own
	plate appearances removed from the factor (leave-self-out). 2015-2025 hitters."""
	main = pa.groupby(["season", "home"]).main_site.first()
	main.index.names = ["season", "team"]
	h, r = samples(pa, "all")
	agg = lambda d, keys: d.assign(v2=d.v.astype(float) ** 2).groupby(keys).agg(s=("v", "sum"), ss=("v2", "sum"), n=("v", "size"))
	Hs, Rs = pool3(agg(h, ["season", "team"]), main), pool3(agg(r, ["season", "team"]), main)
	Hb, Rb = pool3(agg(h, ["season", "team", "batter"]), main), pool3(agg(r, ["season", "team", "batter"]), main)
	s2 = fa["info"]["v1: true sd of park run value per PA (3-yr), training"] ** 2
	term = np.where(pa.main, fa["v1"].reindex(pd.MultiIndex.from_arrays([pa.season, pa.home])).fillna(0).to_numpy(), 0.0)
	cs = pd.Series(term).groupby(pa.season.to_numpy()).transform("mean").to_numpy()
	T = pd.DataFrame({"v1all": term - cs}, index=pa.index)
	g, w, gap = gap_table(pa, T, "bat", range(2015, 2026))
	keys = g.index.droplevel("p") if False else g.index
	ix_t = pd.MultiIndex.from_arrays([keys.get_level_values("season"), keys.get_level_values("team")])
	ix_b = pd.MultiIndex.from_arrays([keys.get_level_values("season"), keys.get_level_values("team"), keys.get_level_values("p")])
	def comp(minus: bool) -> np.ndarray:
		hs, hn = Hs.s.reindex(ix_t).to_numpy(), Hs.n.reindex(ix_t).to_numpy()
		rs, rn = Rs.s.reindex(ix_t).to_numpy(), Rs.n.reindex(ix_t).to_numpy()
		if minus:
			hs, hn = hs - Hb.s.reindex(ix_b).fillna(0).to_numpy(), hn - Hb.n.reindex(ix_b).fillna(0).to_numpy()
			rs, rn = rs - Rb.s.reindex(ix_b).fillna(0).to_numpy(), rn - Rb.n.reindex(ix_b).fillna(0).to_numpy()
		var = (Hs.ss.reindex(ix_t).to_numpy() + Rs.ss.reindex(ix_t).to_numpy()) / (Hs.n.reindex(ix_t).to_numpy() + Rs.n.reindex(ix_t).to_numpy())
		raw = (hs / hn - rs / rn) * (N_TEAMS - 1) / N_TEAMS
		noise = var / hn + var / rn
		return raw * s2 / (s2 + noise)
	cs_s = pd.Series(cs).groupby(pa.season.to_numpy()).first()
	c = keys.get_level_values("season").map(cs_s).to_numpy()
	road = g[("v1all", False)].to_numpy()
	x_in, x_out = comp(False) - c - road, comp(True) - c - road
	y = gap["v"]
	out = {"hitter-stint-seasons": int(len(y)), "his share of the pooled home-park sample (median)": round(float(np.median(Hb.n.reindex(ix_b).fillna(0).to_numpy() / Hs.n.reindex(ix_t).to_numpy())), 4)}
	for nm, x in (("own games included", x_in), ("own games left out", x_out)):
		out[nm] = {"slope of raw gap on term": round(wslope(x, y, w), 3), "slope left after adjustment": round(wslope(x, y - x, w), 3), "gap variance removed, per mille": round(1000 * (wrss(y, w) - wrss(y - x, w)) / wrss(y, w), 2)}
	return out


def movers(pa: pd.DataFrame, T: pd.DataFrame) -> dict:
	"""Follows-the-player check: hitters who changed teams between consecutive seasons, 300+ PA
	in each. Change in his whole-season value rate vs change in his season park term. Assumes he
	hit equally well in both seasons (biased toward stable, i.e. predictive, components; the
	park term itself is not a skill, so the bias works the same on every variant)."""
	d = pd.DataFrame({"season": pa.season, "p": pa.batter, "team": pa.batteam, "v": pa.v})
	for c in T.columns:
		d[c] = T[c].to_numpy()
	d = d[~pa.isp.to_numpy()]
	g = d.groupby(["season", "p"]).agg(n=("v", "size"), team=("team", lambda s: s.value_counts().index[0]), **{c: (c, "mean") for c in ["v"] + list(T.columns)})
	g = g[g.n >= 300].reset_index()
	nx = g.assign(season=g.season - 1).set_index(["season", "p"])
	j = g.set_index(["season", "p"]).join(nx, rsuffix="_n", how="inner")
	j = j[(j.team != j.team_n) & (j.index.get_level_values("season") >= 2014)]
	w = 1 / (1 / j.n + 1 / j.n_n)
	dy = (j.v_n - j.v).to_numpy()
	out = {"hitter moves (season pairs 2014-15 .. 2024-25)": int(len(j))}
	ww = w.to_numpy()
	boot = [RNG.integers(0, len(dy), len(dy)) for _ in range(1000)]
	red = lambda dx, i: 1000 * (wrss(dy[i], ww[i]) - wrss((dy - dx)[i], ww[i])) / wrss(dy[i], ww[i])
	dx1 = (j["v1_n"] - j["v1"]).to_numpy()
	for k in T.columns:
		dx = (j[k + "_n"] - j[k]).to_numpy()
		sl = [wslope(dx[i], dy[i], ww[i]) for i in boot]
		gain = [red(dx, i) - red(dx1, i) for i in boot]
		out[k] = {"slope of value change on park-term change [pt, lo, hi]": [round(wslope(dx, dy, ww), 3), round(float(np.percentile(sl, 2.5)), 3), round(float(np.percentile(sl, 97.5)), 3)],
			"variance of value change removed, per mille": round(red(dx, np.arange(len(dy))), 2),
			"minus v1's, per mille [pt, lo, hi]": [round(red(dx, np.arange(len(dy))) - red(dx1, np.arange(len(dy))), 2), round(float(np.percentile(gain, 2.5)), 2), round(float(np.percentile(gain, 97.5)), 2)]}
	return out


def names() -> pd.Series:
	with zipfile.ZipFile(WARDATA / "retrosheet" / "allplayers.zip") as z:
		a = pd.read_csv(z.open(z.namelist()[0]), low_memory=False, encoding="latin-1")
	idc = [c for c in a.columns if c.lower() in ("id", "playerid")][0]
	a = a.drop_duplicates(idc)
	first = [c for c in a.columns if "first" in c.lower()][0]
	last = [c for c in a.columns if "last" in c.lower()][0]
	return (a[first].astype(str) + " " + a[last].astype(str)).set_axis(a[idc])


def main() -> None:
	pa = load()
	print("loaded", len(pa), flush=True)
	res = {}
	# --- test version: other-teams-only factors, mixes from other seasons
	fo = factors(pa, "opp")
	res["factor spread (opp version)"] = fo["info"]
	To = terms(pa, fo, "other")
	To["prior"] = prior_term(pa).astype(np.float32)
	print("test terms built", flush=True)
	test = range(2015, 2026)
	res["hitters home/road test 2015-2025 (opp factors, other-season mixes)"] = home_road(pa, To, "bat", test)
	print("hitters done", flush=True)
	res["hitters home/road test 2015-2025 excluding 2020"] = {k: v for k, v in home_road(pa, To, "bat", [s for s in test if s != 2020]).items() if k.startswith("gap variance") or k == "player-stint-seasons"}
	res["hitters home/road, training seasons 1998-2014 (for reference)"] = {k: v for k, v in home_road(pa, To, "bat", range(1998, 2015)).items() if k.startswith("gap variance") or k.startswith("slope of raw") or k == "player-stint-seasons"}
	res["pitchers home/road test 2015-2025 (value allowed)"] = home_road(pa, To, "pit", test)
	print("pitchers done", flush=True)
	res["movers (follows-the-player), test-version terms"] = movers(pa, To)
	res["stacked layers, hitters (weights fit 1998-2014, scored 2015-2025)"] = stacked(pa, To, "bat")
	res["stacked layers, pitchers"] = stacked(pa, To, "pit")
	print("stacked done", flush=True)
	del To
	# --- production version: all-PA factors, own-season mixes
	fa = factors(pa, "all")
	res["circularity of an all-batters factor: hitters 2015-2025"] = loo_scalar(pa, fa)
	res["factor spread (all version)"] = fa["info"]
	Ta = terms(pa, fa, "own")
	Ta["prior"] = prior_term(pa).astype(np.float32)
	# component factors of a few parks for 2025, for the write-up
	c25 = fa["comp"].xs(2025, level="season").rename(columns=EVN).round(3)
	c25.to_csv(HERE / "park_components_2025.csv")
	d25 = fa["dir"].xs(2025, level="season").unstack(["bh", "pdir"]).round(4)
	d25.to_csv(HERE / "park_direction_2025.csv")
	# per PA term out for the other scripts (batter, pitcher, season, gid)
	keep = pd.DataFrame({"season": pa.season, "gid": pa.gid, "batter": pa.batter, "pitcher": pa.pitcher, "batteam": pa.batteam, "pitteam": pa.pitteam, "isp": pa.isp})
	for c in Ta.columns:
		keep["park_" + c] = Ta[c].to_numpy()
	keep.to_parquet(SCRATCH / "park_terms.parquet", index=False)
	# sizes and movers v1 -> v2 (season sums, runs)
	sz = {}
	for role, who in (("hitters 400+ PA", "batter"), ("pitchers 400+ BF", "pitcher")):
		g = keep[~keep.isp] if who == "batter" else keep
		s = g.groupby(["season", who])[[c for c in keep.columns if c.startswith("park_")]].sum()
		n = g.groupby(["season", who]).size()
		s = s[n >= 400]
		sz[role] = {"sd of season park term, runs": s.std().round(2).to_dict(), "sd of v2 minus v1": round(float((s.park_v2 - s.park_v1).std()), 2), "sd of v2h minus v1": round(float((s.park_v2h - s.park_v1).std()), 2), "sd of v3 minus v1": round(float((s.park_v3 - s.park_v1).std()), 2), "sd of v2 minus prior": round(float((s.park_v2 - s.park_prior).std()), 2)}
		# reliability: odd/even game split of the v2-minus-v1 term
		gg = g.assign(odd=g.gid.str[-4:].astype(int) % 2 if False else (pd.factorize(g.gid)[0] % 2))
		h2 = gg.groupby(["season", who, "odd"])[["park_v2", "park_v1", "park_v3"]].sum().unstack("odd")
		h2 = h2[h2.index.isin(s.index)]
		dd0 = h2[("park_v2", 0)] - h2[("park_v1", 0)]
		dd1 = h2[("park_v2", 1)] - h2[("park_v1", 1)]
		sz[role]["odd/even-game correlation of (v2 - v1)"] = round(float(np.corrcoef(dd0, dd1)[0, 1]), 3)
		dd = (s.park_v2 - s.park_v1).rename("d").reset_index()
		nx = dd.assign(season=dd.season - 1)
		yy = dd.merge(nx, on=["season", who], suffixes=("", "_n"))
		sz[role]["year-to-year correlation of (v2 - v1)"] = round(float(np.corrcoef(yy.d, yy.d_n)[0, 1]), 3)
	res["sizes (production version)"] = sz
	nm = names()
	b25 = keep[(keep.season == 2025) & ~keep.isp].groupby("batter").agg(pa=("park_v1", "size"), team=("batteam", lambda s: "/".join(sorted(set(s)))), v1=("park_v1", "sum"), v2=("park_v2", "sum"), v3=("park_v3", "sum"), prior=("park_prior", "sum"))
	b25 = b25[b25.pa >= 300]
	b25["v2_minus_v1"] = b25.v2 - b25.v1
	b25["name"] = b25.index.map(nm)
	cols = ["name", "team", "pa", "v1", "v2", "v3", "v2_minus_v1"]
	lead = pd.concat([b25.sort_values("v2_minus_v1").head(10), b25.sort_values("v2_minus_v1").tail(10)])[cols].round(2)
	lead.to_csv(HERE / "lb_park_movers_2025_hitters.csv")
	p25 = keep[keep.season == 2025].groupby("pitcher").agg(bf=("park_v1", "size"), team=("pitteam", lambda s: "/".join(sorted(set(s)))), v1=("park_v1", "sum"), v2=("park_v2", "sum"), v3=("park_v3", "sum"))
	p25 = p25[p25.bf >= 300]
	p25["v2_minus_v1"] = p25.v2 - p25.v1
	p25["name"] = p25.index.map(nm)
	pd.concat([p25.sort_values("v2_minus_v1").head(10), p25.sort_values("v2_minus_v1").tail(10)])[["name", "team", "bf", "v1", "v2", "v3", "v2_minus_v1"]].round(2).to_csv(HERE / "lb_park_movers_2025_pitchers.csv")
	(HERE / "park_results.json").write_text(json.dumps(res, indent="\t", default=str) + "\n")
	print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
	main()
