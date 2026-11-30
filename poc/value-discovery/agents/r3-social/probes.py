"""Tiny exploratory probes for the r3-social ideation assignment.

Run from the worktree root, one probe at a time (each is under a minute, one core):
    nice -n 19 python3 poc/value-discovery/agents/r3-social/probes.py <probe>
Probes: reachback, protect, signs, tandem, punt, lead, infieldin, retaliate, garbage, scorer, eighth

These are looks, not tests: no held-out discipline beyond what each prints, no intervals
unless printed. They read the prior study's processed events (read-only).
"""
import sys

import numpy as np
import pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events/"
LW = {"single": 0.47, "double": 0.77, "triple": 1.04, "hr": 1.40, "walk": 0.31, "hbp": 0.34}  # [memory] round linear weights


def load(years, cols):
	"""Concatenate the given seasons of the events table, keeping only `cols`."""
	return pd.concat([pd.read_parquet(f"{W}{y}.parquet", columns=cols) for y in years], ignore_index=True)


def value(d):
	"""Run value of a plate appearance from round linear weights, outs at -0.27 (roughly zero-mean)."""
	v = np.full(len(d), -0.27)
	for k, w in LW.items():
		v = np.where(d[k].to_numpy() == 1, w, v)
	return v


def boot_diff(a, b, n=400, seed=7):
	"""Bootstrap 95% interval for mean(a) - mean(b), resampling rows (not clustered: a look only)."""
	rng = np.random.default_rng(seed)
	a, b = np.asarray(a, float), np.asarray(b, float)
	ds = [a[rng.integers(0, len(a), len(a))].mean() - b[rng.integers(0, len(b), len(b))].mean() for _ in range(n)]
	return np.percentile(ds, [2.5, 97.5])


def signs():
	"""Runner on second only vs runner on first only, before and after PitchCom (2022)."""
	d = load(range(2015, 2026), ["season", "pa", "k", "walk", "iw", "hbp", "single", "double", "triple", "hr", "wp", "pb", "br1_pre", "br2_pre", "br3_pre", "outs_pre"])
	d = d[d.season != 2020]
	r1 = d.br1_pre.notna() & d.br2_pre.isna() & d.br3_pre.isna()
	r2 = d.br1_pre.isna() & d.br2_pre.notna() & d.br3_pre.isna()
	d["val"] = value(d)
	d["era"] = np.where(d.season >= 2022, "2022-25 PitchCom", "2015-21 signs")
	for nm, m in [("R1 only", r1), ("R2 only", r2)]:
		x = d[m & (d.pa == 1) & (d.iw == 0)]
		g = x.groupby("era").agg(n=("k", "size"), k=("k", "mean"), bb=("walk", "mean"), hr=("hr", "mean"), val=("val", "mean"))
		y = d[m]
		g["wp_pb_per_event"] = y.groupby("era").apply(lambda t: (t.wp + t.pb).mean())
		print(nm)
		print(g.round(4).to_string())
	x = d[(d.pa == 1) & (d.iw == 0) & (r1 | r2)].copy()
	x["r2"] = r2[x.index]
	t = x.groupby(["season", "r2"]).val.mean().unstack()
	print("val(R2 only) - val(R1 only) by season:")
	print((t[True] - t[False]).round(4).to_string())
	k = x.groupby(["season", "r2"]).k.mean().unstack()
	print("K rate (R2 only) - (R1 only) by season:")
	print((k[True] - k[False]).round(4).to_string())


def tandem():
	"""Do relievers get the platoon edge more often when they follow a starter of the other hand?"""
	d = load(range(2010, 2026), ["season", "gid", "pitteam", "pitcher", "pithand", "bathand", "pa", "iw", "single", "double", "triple", "hr", "walk", "hbp", "inning"])
	d = d[d.pa == 1]
	first = d.groupby(["gid", "pitteam"], sort=False).agg(sp=("pitcher", "first"), sphand=("pithand", "first")).reset_index()
	d = d.merge(first, on=["gid", "pitteam"])
	d["val"] = value(d)
	r = d[(d.pitcher != d.sp)].copy()
	r["edge"] = (r.bathand == r.pithand).astype(float)  # pitcher has the platoon edge; switch hitters never give it
	r["opp"] = r.pithand != r.sphand
	r["era"] = np.where(r.season >= 2020, "2020-25", "2010-19")
	g = r.groupby(["era", "pithand", "opp"]).agg(n=("edge", "size"), edge=("edge", "mean"), val=("val", "mean"))
	print(g.round(4).to_string())
	# first reliever only, first 3 batters (where the starter's lineup still stands)
	r["ord"] = r.groupby(["gid", "pitteam"]).cumcount()
	f = r[r.ord < 6]
	print("first six batters after the starter leaves:")
	print(f.groupby(["era", "pithand", "opp"]).agg(n=("edge", "size"), edge=("edge", "mean"), val=("val", "mean")).round(4).to_string())


def punt():
	"""Do teams field weaker lineups against better starters (same hand)?"""
	d = load(range(2010, 2026), ["season", "gid", "batteam", "pitteam", "batter", "pitcher", "pithand", "lp", "pa", "iw", "single", "double", "triple", "hr", "walk", "hbp", "bat_f"])
	d = d[(d.pa == 1) & (d.season != 2020)]
	d["val"] = value(d)
	bq = d.groupby(["season", "batter"]).agg(bv=("val", "mean"), bn=("val", "size")).reset_index()
	pq = d.groupby(["season", "pitcher"]).agg(pv=("val", "mean"), pn=("val", "size")).reset_index()
	first = d.drop_duplicates(["gid", "batteam", "lp"])  # the starting nine: first batter seen in each slot
	sp = d.groupby(["gid", "pitteam"], sort=False).agg(sp=("pitcher", "first"), sphand=("pithand", "first")).reset_index()
	first = first[first.bat_f != 1].merge(bq, on=["season", "batter"])
	# regular = top nine of his team by PA that season
	tp = d.groupby(["season", "batteam", "batter"]).size().rename("tpa").reset_index()
	tp["rk"] = tp.groupby(["season", "batteam"]).tpa.rank(ascending=False, method="first")
	first = first.merge(tp, on=["season", "batteam", "batter"])
	lu = first.groupby(["season", "gid", "batteam", "pitteam"]).agg(regs=("rk", lambda s: (s <= 9).sum()), q=("bv", "mean"), n=("bv", "size")).reset_index()
	lu = lu.merge(sp, on=["gid", "pitteam"]).merge(pq.rename(columns={"pitcher": "sp"}), on=["season", "sp"])
	lu = lu[lu.pn >= 300]
	lu["pq"] = lu.groupby("season").pv.rank(pct=True)
	lu["tier"] = pd.cut(lu.pq, [0, 0.2, 0.8, 1.0], labels=["ace (best 20%)", "middle", "worst 20%"])
	for c in ["regs", "q"]:
		lu[c + "_dm"] = lu[c] - lu.groupby(["season", "batteam", "sphand"])[c].transform("mean")
	print(lu.groupby(["sphand", "tier"], observed=True).agg(n=("regs", "size"), regulars_vs_usual=("regs_dm", "mean"), lineup_quality_vs_usual=("q_dm", "mean")).round(4).to_string())
	a, b = lu[lu.tier == "ace (best 20%)"], lu[lu.tier == "worst 20%"]
	print("ace minus worst, regulars started:", round(a.regs_dm.mean() - b.regs_dm.mean(), 4), boot_diff(a.regs_dm, b.regs_dm).round(4))
	print("ace minus worst, lineup quality (runs/PA):", round(a.q_dm.mean() - b.q_dm.mean(), 5), boot_diff(a.q_dm, b.q_dm).round(5))


def lead():
	"""Pitchers who suppress steal attempts: do they also get more double plays on grounders?"""
	d = load(range(2010, 2026), ["season", "pitcher", "pithand", "pa", "bip", "bbt", "gdp", "sb2", "cs2", "pko1", "br1_pre", "br2_pre", "br3_pre", "outs_pre", "outs_post", "single", "roe"])
	d = d[d.season != 2020]
	r1 = d.br1_pre.notna() & d.br2_pre.isna()
	opp = d[r1 & (d.pa == 1)]
	att = d[r1].assign(a=lambda t: t.sb2 + t.cs2).groupby(["season", "pitcher"]).a.sum()
	n = opp.groupby(["season", "pitcher"]).size()
	g = d[r1 & (d.outs_pre < 2) & (d.bbt == "G") & (d.bip == 1)]
	dp = g.groupby(["season", "pitcher"]).agg(gb=("gdp", "size"), dp=("gdp", "mean"), reach=("single", "mean"))
	t = pd.concat([att.rename("att"), n.rename("n"), dp], axis=1).dropna()
	t["hand"] = d.drop_duplicates("pitcher").set_index("pitcher").pithand.reindex(t.index.get_level_values("pitcher")).to_numpy()
	t = t[(t.n >= 120) & (t.gb >= 40)]
	t["rate"] = t.att / t.n
	for h, x in t.groupby("hand"):
		q = pd.qcut(x.rate, 4, labels=["fewest attempts", "q2", "q3", "most attempts"])
		print(h, "n pitcher-seasons", len(x), "corr(att rate, DP per grounder) =", round(np.corrcoef(x.rate, x.dp)[0, 1], 3))
		print(x.groupby(q, observed=True).apply(lambda s: pd.Series({"att_rate": s.att.sum() / s.n.sum(), "dp_per_gb": np.average(s.dp, weights=s.gb), "single_per_gb": np.average(s.reach, weights=s.gb), "gb": s.gb.sum()})).round(4).to_string())


def infieldin():
	"""Grounders with a runner on third and under two outs: hit rate by how much the run matters."""
	d = load(range(2010, 2026), ["season", "bip", "bbt", "single", "double", "roe", "br1_pre", "br3_pre", "outs_pre", "score_v", "score_h", "inning", "top_bot", "runs"])
	g = d[(d.bip == 1) & (d.bbt == "G") & (d.outs_pre < 2)].copy()
	g["hit"] = ((g.single + g.double) > 0).astype(float)
	g["reach"] = ((g.single + g.double + g.roe) > 0).astype(float)
	m = (g.score_v - g.score_h).abs()
	g["margin"] = pd.cut(m, [-1, 1, 3, 30], labels=["0-1", "2-3", "4+"])
	g["r3"] = np.where(g.br3_pre.notna(), "runner on 3rd", "no runner on 3rd")
	g["late"] = np.where(g.inning >= 7, "7th+", "1-6")
	print(g.groupby(["r3", "late", "margin"], observed=True).agg(n=("hit", "size"), hit=("hit", "mean"), reach=("reach", "mean"), runs=("runs", "mean")).round(4).to_string())
	a = g[(g.r3 == "runner on 3rd") & (g.margin == "0-1") & (g.late == "7th+")].hit
	b = g[(g.r3 == "runner on 3rd") & (g.margin == "4+")].hit
	c = g[(g.r3 != "runner on 3rd") & (g.margin == "0-1") & (g.late == "7th+")].hit
	e = g[(g.r3 != "runner on 3rd") & (g.margin == "4+")].hit
	print("diff-in-diff hit rate (R3 close-late minus R3 blowout) minus same without R3:", round((a.mean() - b.mean()) - (c.mean() - e.mean()), 4), "R3 leg CI", boot_diff(a, b).round(4), "no-R3 leg CI", boot_diff(c, e).round(4))


def retaliate():
	"""After a team's pitcher hits a batter, are that team's own batters hit more often later in the game?"""
	d = load(range(1998, 2026), ["season", "gid", "batteam", "pitteam", "pa", "hbp"])
	d = d[d.pa == 1].reset_index(drop=True)
	# hits suffered so far by each side, before this PA
	d["own_hit_before"] = d.groupby(["gid", "batteam"]).hbp.cumsum() - d.hbp  # my side's batters already hit
	d["g_before"] = d.groupby("gid").hbp.cumsum() - d.hbp
	d["we_hit_them"] = d.g_before - d.own_hit_before  # my side's pitchers already hit one of theirs
	d["state"] = np.select([(d.we_hit_them > 0) & (d.own_hit_before == 0), (d.we_hit_them == 0) & (d.own_hit_before > 0), (d.we_hit_them > 0) & (d.own_hit_before > 0)], ["our pitcher hit them first (retaliation window)", "only our batters hit so far (their wildness)", "both"], "none yet")
	d["era"] = pd.cut(d.season, [1997, 2009, 2019, 2025], labels=["1998-2009", "2010-19", "2020-25"])
	print((d.groupby(["era", "state"], observed=True).hbp.agg(["size", "mean"]).assign(per1000=lambda t: 1000 * t["mean"]).drop(columns="mean")).round(2).to_string())
	# within-game placebo: the PA count matters (later innings, relievers), so compare at the same game PA index
	d["idx"] = d.groupby("gid").cumcount() // 10
	base = d[d.state == "none yet"].groupby(["season", "idx"]).hbp.mean().rename("base")
	x = d.join(base, on=["season", "idx"])
	print("excess over same-point-in-game no-HBP-yet baseline, per 1000 PA:")
	print((1000 * (x.hbp - x.base)).groupby(x.state).agg(["size", "mean", "sem"]).round(3).to_string())


def garbage():
	"""Do results in lopsided games differ from what the same batters and pitchers do in close games?"""
	d = load(range(2015, 2026), ["season", "batter", "pitcher", "pa", "iw", "single", "double", "triple", "hr", "walk", "hbp", "k", "score_v", "score_h", "top_bot", "inning", "bat_f"])
	d = d[(d.pa == 1) & (d.season != 2020) & (d.bat_f != 1)].copy()
	d["val"] = value(d)
	bat = np.where(d.top_bot == 0, d.score_v - d.score_h, d.score_h - d.score_v)
	d["m"] = pd.cut(bat, [-40, -6, -3, 2, 5, 40], labels=["batting team down 6+", "down 3-5", "within 2", "up 3-5", "up 6+"])
	close = d[d.m == "within 2"]
	lg = close.groupby("season").val.mean().rename("lg")
	# shrunken close-game rates (200 PA of league average) so thin players do not drive it
	b = close.groupby(["season", "batter"]).val.agg(["sum", "size"]).join(lg, on="season")
	b["bq"] = (b["sum"] + 200 * b.lg) / (b["size"] + 200) - b.lg
	p = close.groupby(["season", "pitcher"]).val.agg(["sum", "size"]).join(lg, on="season")
	p["pq"] = (p["sum"] + 200 * p.lg) / (p["size"] + 200) - p.lg
	d = d.join(b.bq, on=["season", "batter"]).join(p.pq, on=["season", "pitcher"]).join(lg, on="season").fillna({"bq": 0, "pq": 0})
	d["exp"] = d.lg + d.bq + d.pq
	d["res"] = d.val - d.exp
	g = d.groupby("m", observed=True).agg(n=("val", "size"), val=("val", "mean"), expected=("exp", "mean"), resid=("res", "mean"), se=("res", "sem"), k=("k", "mean"), bb=("walk", "mean"), hr=("hr", "mean"))
	print(g.round(4).to_string())
	print("note: the 'within 2' row is in-sample for the rates (resid ~0 by construction, shrinkage aside)")


def scorer():
	"""Hit or error? Share of batter-reaches on grounders scored as an error, home vs visiting batter."""
	d = load(range(1998, 2026), ["season", "bip", "bbt", "single", "roe", "top_bot", "site", "batteam"])
	g = d[(d.bip == 1) & (d.bbt == "G")].copy()
	g["home_bat"] = g.top_bot == 1
	g["era"] = pd.cut(g.season, [1997, 2007, 2015, 2025], labels=["1998-2007", "2008-15", "2016-25"])
	t = g.groupby(["era", "home_bat"], observed=True).agg(n=("roe", "size"), single=("single", "mean"), roe=("roe", "mean"))
	t["err_share_of_reaches"] = t.roe / (t.roe + t.single)
	t["reach"] = t.roe + t.single
	print(t.round(4).to_string())
	# by park: spread of the scorer's error share beyond chance
	s = g[g.season >= 2010].groupby(["season", "site"]).agg(n=("roe", "size"), roe=("roe", "sum"), single=("single", "sum"))
	s = s[s.n >= 1500]
	s["share"] = s.roe / (s.roe + s.single)
	p = s.roe.sum() / (s.roe + s.single).sum()
	chance = np.sqrt((p * (1 - p) / (s.roe + s.single)).mean())
	print("park-seasons", len(s), "mean error share", round(p, 4), "observed SD", round(s.share.std(), 4), "chance SD", round(chance, 4))
	u = s.share.unstack("site")
	c = [np.corrcoef(u.loc[y].dropna().reindex(u.loc[y + 1].dropna().index).dropna(), u.loc[y + 1].dropna().reindex(u.loc[y].dropna().index).dropna())[0, 1] for y in u.index[:-1] if y + 1 in u.index]
	print("year-to-year r of a park's error share (mean over adjacent seasons):", round(float(np.nanmean(c)), 3))


def eighth():
	"""Same hitter batting 8th in front of the pitcher vs batting 7th (pitcher-hits games only)."""
	d = load(range(2005, 2022), ["season", "gid", "batteam", "batter", "lp", "bat_f", "pa", "walk", "iw", "k", "single", "double", "triple", "hr", "hbp"])
	d = d[(d.pa == 1) & (d.season != 2020)].copy()
	pg = d[(d.lp == 9) & (d.bat_f == 1)][["gid", "batteam"]].drop_duplicates()  # games where the pitcher batted ninth
	d = d.merge(pg, on=["gid", "batteam"])
	d["val"] = value(d)
	d["ubb"] = d.walk - d.iw
	x = d[d.lp.isin([7, 8])]
	t = x.groupby(["season", "batter", "lp"]).agg(n=("pa", "size"), ubb=("ubb", "mean"), iw=("iw", "mean"), k=("k", "mean"), val=("val", "mean"), hr=("hr", "mean")).unstack("lp")
	t = t[(t[("n", 7)] >= 60) & (t[("n", 8)] >= 60)]
	w = np.minimum(t[("n", 7)], t[("n", 8)])
	print("batter-seasons with 60+ PA in both slots:", len(t))
	rng = np.random.default_rng(3)
	for c in ["ubb", "iw", "k", "hr", "val"]:
		diff = (t[(c, 8)] - t[(c, 7)]).to_numpy()
		ww = w.to_numpy()
		bs = [np.average(diff[i], weights=ww[i]) for i in (rng.integers(0, len(diff), len(diff)) for _ in range(500))]
		print(f"{c}: 8th minus 7th = {np.average(diff, weights=ww):+.4f}  95% [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}]  (7th level {np.average(t[(c, 7)], weights=ww):.4f})")


def protect():
	"""Savant 2025: does the pitch a hitter sees depend on who is on deck? Within-hitter slopes."""
	c = ["game_pk", "at_bat_number", "pitch_number", "batter", "inning_topbot", "zone", "pitch_type", "on_1b", "on_2b", "on_3b", "outs_when_up", "woba_value", "woba_denom", "events", "game_type"]
	d = pd.read_parquet("poc/value-discovery/data/savant_pitch/2025.parquet", columns=c)
	d = d[d.game_type == "R"]
	pa = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).groupby(["game_pk", "at_bat_number"], sort=False).agg(batter=("batter", "first"), side=("inning_topbot", "first"), w=("woba_value", "last"), wd=("woba_denom", "last"), ev=("events", "last")).reset_index()
	pa = pa.sort_values(["game_pk", "side", "at_bat_number"])
	pa["ondeck"] = pa.groupby(["game_pk", "side"]).batter.shift(-1)
	q = pa.groupby("batter").agg(ws=("w", "sum"), n=("wd", "sum"))
	lg = q.ws.sum() / q.n.sum()
	q["q"] = (q.ws + 150 * lg) / (q.n + 150)
	pa["odq"] = pa.ondeck.map(q.q)
	pa["bq"] = pa.batter.map(q.q)
	d = d.merge(pa[["game_pk", "at_bat_number", "odq", "bq", "ev"]], on=["game_pk", "at_bat_number"]).dropna(subset=["odq", "zone"])
	d["inzone"] = (d.zone <= 9).astype(float)
	d["fb"] = d.pitch_type.isin(["FF", "SI", "FC"]).astype(float)
	d["open"] = d.on_1b.isna() & (d.on_2b.notna() | d.on_3b.notna())
	print("pitches", len(d), "SD of on-deck quality (wOBA)", round(d.odq.std(), 4), "corr(batter q, on-deck q)", round(np.corrcoef(d.bq, d.odq)[0, 1], 3))
	rng = np.random.default_rng(5)
	for nm, x in [("all pitches", d), ("first base open, runner in scoring position", d[d.open]), ("bases empty", d[d.on_1b.isna() & d.on_2b.isna() & d.on_3b.isna()])]:
		for y in ["inzone", "fb"]:
			yy = x[y] - x.groupby("batter")[y].transform("mean")
			xx = x.odq - x.groupby("batter").odq.transform("mean")
			b = (xx * yy).sum() / (xx * xx).sum()
			g = pd.DataFrame({"xy": xx * yy, "xx": xx * xx, "b": x.batter}).groupby("b").sum()
			bs = []
			for _ in range(300):
				i = rng.integers(0, len(g), len(g))
				bs.append(g.xy.to_numpy()[i].sum() / g.xx.to_numpy()[i].sum())
			print(f"{nm}: {y} change per +.050 wOBA on deck = {0.05 * b:+.4f} [{0.05 * np.percentile(bs, 2.5):+.4f}, {0.05 * np.percentile(bs, 97.5):+.4f}] (n {len(x)}, level {x[y].mean():.3f})")
	# PA-level: walks and value by on-deck quality, within hitter
	pa = pa.dropna(subset=["odq"])
	pa = pa[pa.ev != "intent_walk"]
	pa["bb"] = (pa.ev == "walk").astype(float)
	pa["k"] = pa.ev.isin(["strikeout", "strikeout_double_play"]).astype(float)
	for y in ["bb", "k", "w"]:
		z = pa.dropna(subset=[y])
		yy = z[y] - z.groupby("batter")[y].transform("mean")
		xx = z.odq - z.groupby("batter").odq.transform("mean")
		g = pd.DataFrame({"xy": xx * yy, "xx": xx * xx, "b": z.batter}).groupby("b").sum()
		bs = []
		for _ in range(300):
			i = rng.integers(0, len(g), len(g))
			bs.append(g.xy.to_numpy()[i].sum() / g.xx.to_numpy()[i].sum())
		print(f"PA level, {y} per +.050 wOBA on deck = {0.05 * g.xy.sum() / g.xx.sum():+.4f} [{0.05 * np.percentile(bs, 2.5):+.4f}, {0.05 * np.percentile(bs, 97.5):+.4f}] (n {len(z)})")


def reachback(year="2025"):
	"""Savant: do pitchers throw their four-seamer harder to better hitters? Within pitcher-game-inning."""
	c = ["game_pk", "pitcher", "batter", "inning", "pitch_type", "release_speed", "strikes", "balls", "woba_value", "woba_denom", "game_type", "on_2b", "on_3b", "at_bat_number", "pitch_number", "release_spin_rate"]
	d = pd.read_parquet(f"poc/value-discovery/data/savant_pitch/{year}.parquet", columns=c)
	d = d[d.game_type == "R"]
	last = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).groupby(["game_pk", "at_bat_number"], sort=False).agg(batter=("batter", "first"), w=("woba_value", "last"), wd=("woba_denom", "last"))
	q = last.groupby("batter").agg(ws=("w", "sum"), n=("wd", "sum"))
	lg = q.ws.sum() / q.n.sum()
	q["q"] = (q.ws + 150 * lg) / (q.n + 150)
	f = d[(d.pitch_type == "FF") & d.release_speed.notna()].copy()
	f["bq"] = f.batter.map(q.q)
	f["bn"] = f.batter.map(q.n)
	f = f.dropna(subset=["bq"])
	f["cnt"] = f.balls.astype(int).astype(str) + "-" + f.strikes.astype(int).astype(str)
	f["risp"] = f.on_2b.notna() | f.on_3b.notna()
	key = ["game_pk", "pitcher", "inning"]
	# remove count and scoring-position effects (league means), then compare inside one pitcher's inning
	f["v"] = f.release_speed - f.groupby(["cnt", "risp"]).release_speed.transform("mean")
	f["vd"] = f.v - f.groupby(key).v.transform("mean")
	f["qd"] = f.bq - f.groupby(key).bq.transform("mean")
	g = pd.DataFrame({"xy": f.vd * f.qd, "xx": f.qd * f.qd, "p": f.pitcher}).groupby("p").sum()
	rng = np.random.default_rng(11)
	bs = [g.xy.to_numpy()[i].sum() / g.xx.to_numpy()[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(400))]
	b = g.xy.sum() / g.xx.sum()
	print(f"{year}: four-seamers {len(f)}; mph per +.100 wOBA of hitter (same pitcher, game, inning; count and RISP removed) = {0.1 * b:+.3f} [{0.1 * np.percentile(bs, 2.5):+.3f}, {0.1 * np.percentile(bs, 97.5):+.3f}]")
	f["tier"] = pd.cut(f.bq, [0, 0.29, 0.34, 1], labels=["weak (<.290)", "middle", "strong (>.340)"])
	print(f.groupby("tier", observed=True).agg(n=("vd", "size"), mph_vs_own_inning=("vd", "mean"), se=("vd", "sem")).round(4).to_string())
	# is the reach-back a per-hitter trait? hitter mean residual, odd vs even games (reliability only)
	r = f[f.bn >= 300].assign(odd=lambda t: t.game_pk % 2).groupby(["batter", "odd"]).vd.mean().unstack().dropna()
	print("hitters with 300+ PA:", len(r), "odd/even-game r of mph drawn:", round(np.corrcoef(r[0], r[1])[0, 1], 3), "SD of hitter mean:", round(f[f.bn >= 300].groupby("batter").vd.mean().std(), 3))


if __name__ == "__main__":
	{"reachback": lambda: [reachback("2025"), reachback("2024")], "protect": protect, "signs": signs, "tandem": tandem, "punt": punt, "lead": lead, "infieldin": infieldin, "retaliate": retaliate, "garbage": garbage, "scorer": scorer, "eighth": eighth}[sys.argv[1]]()
