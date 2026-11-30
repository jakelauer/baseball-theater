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


def pool3(t: pd.DataFrame, main: pd.Series) -> pd.DataFrame:
	"""Sum a (season, team, ...) table over seasons t-1..t+1 where the team kept its main site."""
	keys = list(t.index.names)
	base = t.reset_index()
	frames = []
	for d in (-1, 0, 1):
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
	cnt = {}
	for nm, d in (("h", h), ("r", r)):
		c = d.groupby(["season", "team", "bh"]).ev.value_counts().unstack(fill_value=0)
		c = c.reindex(columns=range(10), fill_value=0)
		c["n"] = c.sum(axis=1)
		cnt[nm] = pool3(c, main)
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
	# directional additive factors on value per batted ball, by side and pull/centre/opposite
	st = {}
	for nm, d in (("h", h), ("r", r)):
		b = d[d.bipd]
		g = b.assign(v2=b.v.astype(float) ** 2).groupby(["season", "team", "bh", "pdir"]).agg(s=("v", "sum"), ss=("v2", "sum"), n=("v", "size"))
		st[nm] = pool3(g, main)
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
			info[f"direction {side} {['', 'pull', 'centre', 'opposite'][pd_]}: true sd of park value per batted ball, training"] = round(float(np.sqrt(s2)), 4)
	out["dir"] = dfac
	out["info"] = info
	return out


def ratios(pa: pd.DataFrame, who: str, cell: pd.DataFrame, scope: str) -> pd.DataFrame:
	"""Each player's event rates as a ratio to what the league did in the same cells
	(batter side x pitcher hand x pitcher-batting), shrunk with N0_PA of league rate.
	scope 'own': his season; 'other': his career minus this season (no own-season data)."""
	exp = cell.reindex(pd.MultiIndex.from_arrays([pa.season, pa.bh, pa.ph, pa.isp])).to_numpy()
	E = pd.DataFrame(exp, columns=cell.columns, index=pa.index)
	E = E.astype(np.float32)
	O = pd.get_dummies(pa.ev).reindex(columns=cell.columns, fill_value=0).astype(np.float32)
	key = [pa.season, pa[who]]
	Es, Os = E.groupby(key).sum(), O.groupby(key).sum()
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
	"""Per-PA park term for every variant (runs added by the park; centred per season)."""
	lw = pa.groupby(["season", "ev"]).lw.first().unstack()
	cell = pa.groupby(["season", "bh", "ph", "isp"]).ev.value_counts(normalize=True).unstack(fill_value=0).reindex(columns=range(10), fill_value=0)
	rb, rp = ratios(pa, "batter", cell, scope), ratios(pa, "pitcher", cell, scope)
	L = cell.reindex(pd.MultiIndex.from_arrays([pa.season, pa.bh, pa.ph, pa.isp])).to_numpy()
	Rb = rb.reindex(pd.MultiIndex.from_arrays([pa.season, pa.batter])).to_numpy()
	Rp = rp.reindex(pd.MultiIndex.from_arrays([pa.season, pa.pitcher])).to_numpy()
	P = L * Rb * Rp
	P[:, 0] = 0
	s = P.sum(axis=1)
	over = s > 0.95
	P[over] *= (0.95 / s[over])[:, None]
	P[:, 0] = 1 - P.sum(axis=1)
	key = pd.MultiIndex.from_arrays([pa.season, pa.home, pa.bh])
	comp = fac["comp"].reindex(key).to_numpy()  # columns EVS
	comp = np.where(pa.main.to_numpy()[:, None], np.nan_to_num(comp, nan=1.0), 1.0)
	LWs = lw.reindex(pa.season).to_numpy()
	gain = LWs - LWs[:, [0]]  # value of the event over an out in play
	ev_col = {e: i for i, e in enumerate(EVS)}
	T = pd.DataFrame(index=pa.index)
	for tag, Pm in (("v2L", L), ("v2", P)):
		T[tag] = sum(Pm[:, e] * (comp[:, ev_col[e]] - 1) * gain[:, e] for e in EVS)
	# v3: walks and strikeouts as v2; batted balls (incl. HR, ROE) by direction
	sp = spray(pa, scope).reindex(pd.MultiIndex.from_arrays([pa.season, pa.batter, pa.bh])).to_numpy()
	lgsp = pa[pa.bipd].groupby(["season", "bh"]).pdir.value_counts(normalize=True).unstack().reindex(pd.MultiIndex.from_arrays([pa.season, pa.bh])).to_numpy()
	sp = np.where(np.isnan(sp), lgsp, sp)
	p_bip = P[:, [0, 1, 2, 3, 4, 8]].sum(axis=1)
	dirf = np.column_stack([fac["dir"].reindex(pd.MultiIndex.from_arrays([pa.season, pa.home, pa.bh, np.full(len(pa), d)])).fillna(0).to_numpy() for d in (1, 2, 3)])
	dirf = np.where(pa.main.to_numpy()[:, None], dirf, 0.0)
	T["v3"] = sum(P[:, e] * (comp[:, ev_col[e]] - 1) * gain[:, e] for e in (5, 7)) + p_bip * (sp * dirf).sum(axis=1)
	T["v1"] = np.where(pa.main, fac["v1"].reindex(pd.MultiIndex.from_arrays([pa.season, pa.home])).fillna(0).to_numpy(), 0.0)
	T["v1h"] = np.where(pa.main, fac["v1h"].reindex(key).fillna(0).to_numpy(), 0.0)
	for c in T.columns:
		T[c] = T[c] - T[c].groupby(pa.season).transform("mean")
	return T.astype(np.float32)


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
	for k in T.columns:
		dx = (j[k + "_n"] - j[k]).to_numpy()
		out[k] = {"slope of value change on park-term change": round(wslope(dx, dy, w.to_numpy()), 3),
			"variance of value change removed, per mille": round(1000 * (wrss(dy, w.to_numpy()) - wrss(dy - dx, w.to_numpy())) / wrss(dy, w.to_numpy()), 2)}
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
	del To
	# --- production version: all-PA factors, own-season mixes
	fa = factors(pa, "all")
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
		sz[role] = {"sd of season park term, runs": s.std().round(2).to_dict(), "sd of v2 minus v1": round(float((s.park_v2 - s.park_v1).std()), 2), "sd of v3 minus v1": round(float((s.park_v3 - s.park_v1).std()), 2), "sd of v2 minus prior": round(float((s.park_v2 - s.park_prior).std()), 2)}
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
