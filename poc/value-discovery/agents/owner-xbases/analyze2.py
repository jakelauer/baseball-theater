"""Step 4: slot weights (which base, is the base ahead open), who else moves when a fast runner is on,
the batter's outcome with a fast runner on (fixed effects), bad-defence events vs runner speed, home/road team check.

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/analyze2.py
Quality measures (never the same data as the outcome):
  q  (1998-2014): the runner's own clean-advancement bases per opportunity in his OTHER seasons <= 2014, shrunk, in SD units
  sp (2016-2025, no 2020): Statcast sprint speed, ft/s (an independent measurement)
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/owner-xbases")
from lib import D, load_rr, add_derived, sprint, demean2, cluster_slope  # noqa: E402

pd.set_option("display.width", 250)
SLOTS = ["1_open", "1_blocked", "2_open", "2_blocked", "3"]
TARGETS = ["own_clean", "own_bad", "own_stl", "lead_clean", "trail_clean", "bat_clean", "oth_bad", "oth_stl", "batout", "xbc"]


def quality_q(rr):
	ps = rr[rr.season <= 2014].groupby(["pid", "season"]).agg(s=("own_clean_b", "sum"), n=("opp", "sum")).reset_index()
	tot = ps.groupby("pid")[["s", "n"]].transform("sum")
	ps["q"] = (tot.s - ps.s) / (tot.n - ps.n + 200.0)
	ps.loc[(tot.n - ps.n) < 100, "q"] = np.nan
	return ps[["pid", "season", "q"]]


def slopes(g, xcol, label):
	"""g: one row per (pid, season, slotcat) with sums of targets and n = opps. Slope of per-opportunity outcome on x, clustered by player."""
	rows = []
	for sc in SLOTS:
		a = g[(g.slotcat == sc) & g[xcol].notna() & (g.n > 0)]
		x = a[xcol].values
		n = a.n.values.astype(float)
		xc = x - np.average(x, weights=n)
		sxx = np.sum(n * xc * xc)
		cl = pd.factorize(a.pid)[0]
		for t in TARGETS:
			for u in ("r", "b"):
				if t == "batout" and u == "b":
					continue
				S = a[f"{t}_{u}"].values.astype(float)
				b = np.sum(xc * S) / sxx
				e = S - n * (S.sum() / n.sum()) - b * n * xc
				se = np.sqrt(np.sum(np.bincount(cl, xc * e) ** 2)) / sxx
				rows.append(dict(quality=label, slot=sc, target=t, unit=u, per100=100 * b, lo=100 * (b - 1.96 * se), hi=100 * (b + 1.96 * se), opps=int(n.sum()), players=len(np.unique(cl))))
	return pd.DataFrame(rows)


def fast_slow(g, xcol, label):
	rows = []
	rng = np.random.default_rng(11)
	for sc in SLOTS:
		a = g[(g.slotcat == sc) & g[xcol].notna() & (g.n > 0)].sort_values(xcol)
		cw = np.cumsum(a.n.values) / a.n.sum()
		a = a.assign(grp=np.where(cw <= .25, "slow", np.where(cw > .75, "fast", "mid")))
		for t in ("own_clean", "own_bad", "oth_bad", "bat_clean", "lead_clean", "trail_clean", "batout", "xbc"):
			k = f"{t}_r" if t == "batout" else f"{t}_b"
			f, s = a[a.grp == "fast"], a[a.grp == "slow"]
			d = 100 * (f[k].sum() / f.n.sum() - s[k].sum() / s.n.sum())
			bs = []
			for _ in range(200):
				fi, si = rng.integers(0, len(f), len(f)), rng.integers(0, len(s), len(s))
				bs.append(100 * (f[k].values[fi].sum() / f.n.values[fi].sum() - s[k].values[si].sum() / s.n.values[si].sum()))
			rows.append(dict(quality=label, slot=sc, target=k, fast_per100=100 * f[k].sum() / f.n.sum(), slow_per100=100 * s[k].sum() / s.n.sum(), diff=d, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
	return pd.DataFrame(rows)


def fe_batter(rr, xcol, label):
	"""Outcome of the plate appearance vs the runner's quality, removing batter-season and pitcher-season fixed effects."""
	rows = []
	for sc in SLOTS:
		a = rr[(rr.slotcat == sc) & (rr.opp == 1) & rr[xcol].notna()]
		g1 = pd.factorize(a.batter.astype(np.int64) * 10000 + a.season)[0]
		g2 = pd.factorize(a.pitcher.astype(np.int64) * 10000 + a.season)[0]
		x = demean2(a[xcol].values, g1, g2)
		cl = pd.factorize(a.pid)[0]
		ev = a.ev.astype(str)
		ys = {"batout_runs": a.ev_val.values, "K": (ev == "K").values, "BB": (ev == "BB").values, "single": ev.str.startswith("1B").values, "XBH": ev.isin(["2B", "3B", "HR"]).values,
			"error_or_wp_on_play": (a.bad == 1).values, "bad_def_bases_all": (a.own_bad_b + a.oth_bad_b).values, "own_bad_b": a.own_bad_b.values, "bat_clean_b": a.bat_clean_b.values}
		for nm, y in ys.items():
			b, se = cluster_slope(x, demean2(np.asarray(y, float), g1, g2), cl)
			rows.append(dict(quality=label, slot=sc, outcome=nm, per100=100 * b, lo=100 * (b - 1.96 * se), hi=100 * (b + 1.96 * se), n=len(a)))
	return pd.DataFrame(rows)


def home_road(rr):
	"""Is 'bad-defence bases while our men are on' a team trait that shows up at home AND on the road (same team, same season)?"""
	gids = pd.read_parquet(f"{D}/scratch/gids.parquet").gid.values
	teams = pd.read_parquet(f"{D}/scratch/teams.parquet").team.values
	home = pd.Series(gids).str[:3].values[rr.gid.values] == teams[rr.team.values]
	t = rr[["season", "team", "half", "own_bad_b", "own_clean_b", "own_stl_b", "opp"]].assign(home=home)
	# count each play once: use the lead runner's row only for team totals of bad-defence bases
	g = t.groupby(["season", "team", "home"]).agg(bad=("own_bad_b", "sum"), clean=("own_clean_b", "sum"), stl=("own_stl_b", "sum"), n=("opp", "sum")).reset_index()
	h, r = g[g.home], g[~g.home]
	m = h.merge(r, on=["season", "team"], suffixes=("_h", "_r"))
	hh = t.groupby(["season", "team", "half"]).agg(bad=("own_bad_b", "sum"), clean=("own_clean_b", "sum"), stl=("own_stl_b", "sum"), n=("opp", "sum")).reset_index()
	mm = hh[hh.half == 0].merge(hh[hh.half == 1], on=["season", "team"], suffixes=("_h", "_r"))
	out = []
	for k in ("bad", "clean", "stl"):
		out.append(dict(bucket=k, r_home_vs_road=np.corrcoef(m[k + "_h"] / m.n_h, m[k + "_r"] / m.n_r)[0, 1], r_odd_vs_even_games=np.corrcoef(mm[k + "_h"] / mm.n_h, mm[k + "_r"] / mm.n_r)[0, 1],
			mean_home_per100=100 * m[k + "_h"].sum() / m.n_h.sum(), mean_road_per100=100 * m[k + "_r"].sum() / m.n_r.sum(), team_seasons=len(m),
			sd_team_season_bases=(m[k + "_h"] + m[k + "_r"]).std()))
	return pd.DataFrame(out)


if __name__ == "__main__":
	import gc
	need = ["season", "gid", "half", "team", "pid", "batter", "pitcher", "slot", "slotcat", "opp", "ev", "bad", "ev_val"] + [f"{p}{c}_{u}" for u in ("r", "b") for p in ("", "lead_", "trail_", "bat_") for c in ("clean", "bad")] \
		+ [f"{p}stl_{u}" for u in ("r", "b") for p in ("", "lead_", "trail_")]
	rr = load_rr(need)
	rr = rr[rr.season != 2020].reset_index(drop=True)
	for u in ("r", "b"):
		rr.rename(columns={f"clean_{u}": f"own_clean_{u}", f"bad_{u}": f"own_bad_{u}", f"stl_{u}": f"own_stl_{u}"}, inplace=True)
		rr[f"oth_bad_{u}"] = rr[f"lead_bad_{u}"] + rr[f"trail_bad_{u}"] + rr[f"bat_bad_{u}"]
		rr[f"oth_stl_{u}"] = rr[f"lead_stl_{u}"] + rr[f"trail_stl_{u}"]
		rr[f"xbc_{u}"] = rr[f"own_clean_{u}"] + rr[f"own_bad_{u}"] + rr[f"own_stl_{u}"] + rr[f"lead_clean_{u}"] + rr[f"trail_clean_{u}"] + rr[f"bat_clean_{u}"] + rr[f"oth_bad_{u}"] + rr[f"oth_stl_{u}"]
		rr.drop(columns=[f"lead_bad_{u}", f"trail_bad_{u}", f"bat_bad_{u}", f"lead_stl_{u}", f"trail_stl_{u}"], inplace=True)
	rr["batout_r"] = np.where(rr.opp == 1, rr.ev_val, 0).astype(np.float32)
	rr["batout_b"] = np.float32(0)
	gc.collect()
	key = rr.pid.values.astype(np.int64) * 10000 + rr.season.values
	qq = quality_q(rr)
	rr["q"] = pd.Series(qq.q.values, index=qq.pid.values.astype(np.int64) * 10000 + qq.season.values).reindex(key).values.astype(np.float32)
	qsd = rr.loc[rr.opp == 1, "q"].std()
	rr["q"] = rr.q / qsd
	sp = sprint()
	rr["sp"] = pd.Series(sp.sprint_speed.values, index=sp.pid.values.astype(np.int64) * 10000 + sp.season.values).reindex(key).values.astype(np.float32)
	rr["sp_fit"] = rr.sp.where(rr.season <= 2021)   # pre-declared: estimate on 2016-2021, confirm on 2022-2025
	rr["sp_conf"] = rr.sp.where(rr.season >= 2022)
	del key
	gc.collect()
	cols = [f"{t}_{u}" for t in TARGETS for u in ("r", "b")]
	g = rr.groupby(["pid", "season", "slotcat"], observed=True)[cols + ["opp"]].sum().rename(columns={"opp": "n"}).reset_index()
	g = g.merge(rr[["pid", "season", "q", "sp", "sp_fit", "sp_conf"]].drop_duplicates(["pid", "season"]), on=["pid", "season"], how="left")
	with open(f"{D}/results/analyze2.txt", "w") as f:
		f.write(f"q SD (bases per opp) = {qsd:.4f}; sprint SD (opp-weighted) = {rr.loc[rr.opp == 1, 'sp'].std():.3f} ft/s\n")
		s = pd.concat([slopes(g, "q", "q per 1 SD, 1998-2014"), slopes(g, "sp_fit", "sprint per ft/s, 2016-2021"), slopes(g, "sp_conf", "sprint per ft/s, 2022-2025"), slopes(g, "sp", "sprint per ft/s, 2016-2025")])
		s.to_csv(f"{D}/results/slot_slopes.csv", index=False)
		for lab, a in s.groupby("quality", sort=False):
			for u in ("b", "r"):
				p = a[a.unit == u]
				txt = p.assign(cell=p.per100.round(2).astype(str) + " [" + p.lo.round(2).astype(str) + "," + p.hi.round(2).astype(str) + "]").pivot(index="target", columns="slot", values="cell").reindex(TARGETS)[SLOTS]
				f.write(f"\n## Slopes per 100 opportunities, {lab}, unit={u}\n{txt.to_string()}\n")
		fs = pd.concat([fast_slow(g, "q", "q quartiles 1998-2014"), fast_slow(g, "sp", "sprint quartiles 2016-2025")])
		fs.to_csv(f"{D}/results/fast_slow.csv", index=False)
		f.write("\n## Fast vs slow quartile, per 100 opportunities (bases; batout in runs)\n" + fs.round(2).to_string(index=False) + "\n")
		fe = pd.concat([fe_batter(rr[rr.season <= 2014], "q", "q per SD 1998-2014"), fe_batter(rr, "sp_fit", "sprint/ft/s 2016-2021"), fe_batter(rr, "sp_conf", "sprint/ft/s 2022-2025"), fe_batter(rr, "sp", "sprint/ft/s 2016-2025")])
		fe.to_csv(f"{D}/results/fe_batter.csv", index=False)
		f.write("\n## Plate-appearance outcome vs runner quality, batter-season and pitcher-season fixed effects, per 100 PA\n" + fe.round(3).to_string(index=False) + "\n")
		f.write("\n## Team check: bucket rates per opportunity, same team-season, home vs road and odd vs even games\n" + home_road(rr).round(3).to_string(index=False) + "\n")
	print(open(f"{D}/results/analyze2.txt").read())
