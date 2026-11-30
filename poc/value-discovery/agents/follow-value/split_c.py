"""Split C: pitcher versus fielders on balls in play (the "pot").

pot = run value a ball in play saved beyond the usual for its batted-ball type in that base-out
state (defence's view), centred on the league-season mean [read: poc/war/credit.py].

Allocations, as the prior study builds them [read: poc/war/assemble.py lines 250-256]: the team's
fielders get phi x the team's pot (spread among them by their plays-made rating `tz` plus an even
share of the rest by balls in play while on the field); each pitcher keeps his own pot minus
phi x (his balls in play x the team's pot rate), i.e. his difference from his staff in full plus
(1-phi) of the team's level. Compared: phi = 0, 0.1 .. 1; the prior 0.465; the joint model's phi;
and phi by batted-ball type (ground balls, flies, liners; bunts use the ground-ball phi).

Tests
  T2 joint model: pot of each ball = pitcher + the seven fielders behind him (each a career-in-
     period player-at-position effect) + park, odd games vs even games. phi* = V(team defence) /
     (V(team defence) + V(pitcher)), the same ratio phi.py estimates from team totals
     [read: poc/war/phi.py], but from players who changed teams and partners.
  T2 slopes: pitcher's credited rate on his own staff-mates' pot rate that season (the defence
     behind him measured on OTHER pitchers' balls in play), and the change in it for movers;
     the team fielders' credit and each fielder's rating on his staff's quality in other seasons.
  T1 pitchers' credited rate per ball in play and fielders' tz per chance, movers vs stayers.
  T3 the team's pot rate predicted from its players' credited rates of the season before.
Run: python3 -I poc/value-discovery/agents/follow-value/split_c.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
GRID = [round(x, 1) for x in np.linspace(0, 1, 11)]
FPOS = ["f3", "f4", "f5", "f6", "f7", "f8", "f9"]
PRIOR_PHI = 0.465  # [read: poc/war/results/phi.json]


def load() -> pd.DataFrame:
	parts = [pd.read_parquet(lib.SCR / f"C_bip_{y}.parquet") for y in range(1998, 2026)]
	c = pd.concat(parts, ignore_index=True)
	c["pot"] = c.pot - c.groupby("season").pot.transform("mean")
	for col in ["pitteam", "pitcher", "bbt", "park"] + ["f2"] + FPOS:
		c[col] = c[col].astype("category")
	return c


def joint(c: pd.DataFrame, period: tuple[int, int], bbt: list[str] | None = None) -> dict:
	"""Pitcher + 7 fielders + park, career-in-period; returns variance pieces and phi*."""
	d = c[(c.season >= period[0]) & (c.season <= period[1]) & (c.season != 2020)]
	if bbt is not None:
		d = d[d.bbt.isin(bbt)]
	d = d[["season", "half", "pitteam", "pitcher", "park", "pot"] + FPOS].copy()
	# fielder ids are player-at-position, so a third baseman's effect is not his first-base effect
	for f in FPOS:
		d[f] = d[f].astype(str) + "@" + f
	d["one"] = 1.0
	est = {}
	for h in (0, 1):
		x = d[d.half == h]
		effs = lib.fit_additive(x, [["pitcher"], ["park"]] + [[f] for f in FPOS], "pot", "one", damp=20.0)
		est[h] = effs
	# pitcher variance
	n = {h: d[d.half == h].groupby("pitcher", observed=True).size() for h in (0, 1)}
	vp = lib.half_cov(est[0][0], est[1][0], n[0], n[1], 150, seed=21)
	# team defence: each team-season's mean over all its balls in play of the sum of its fielders' effects
	dsum = {}
	for h in (0, 1):
		tot = np.zeros(len(d))
		for k, f in enumerate(FPOS):
			tot += d[f].map(est[h][2 + k]).fillna(0.0).to_numpy()
		dsum[h] = tot
	g = pd.DataFrame({"season": d.season.to_numpy(), "team": d.pitteam.astype(str).to_numpy(), "a": dsum[0], "b": dsum[1]})
	tg = g.groupby(["season", "team"]).agg(a=("a", "mean"), b=("b", "mean"), n=("a", "size"))
	vd = lib.half_cov(tg.a, tg.b, tg.n, tg.n, 500, seed=22)
	# staff-level pitcher variance (team's BIP-weighted pitcher mean), for comparison with team defence
	pa = {h: d.pitcher.map(est[h][0]).astype(float).fillna(0.0).to_numpy() for h in (0, 1)}
	gs = pd.DataFrame({"season": d.season.to_numpy(), "team": d.pitteam.astype(str).to_numpy(), "a": pa[0], "b": pa[1]}).groupby(["season", "team"]).agg(a=("a", "mean"), b=("b", "mean"), n=("a", "size"))
	vstaff = lib.half_cov(gs.a, gs.b, gs.n, gs.n, 500, seed=23)
	npark = {h: d[d.half == h].groupby("park", observed=True).size() for h in (0, 1)}
	vpark = lib.half_cov(est[0][1], est[1][1], npark[0], npark[1], 1000, seed=24)
	return {"bip": int(len(d)), "pitcher_per_bip": vp, "team_defence_per_bip": vd, "staff_mean_per_bip": vstaff, "park": vpark,
		"phi_star": lib.share(vd, vp), "phi_star_staff_level": lib.share(vd, vstaff)}


def fielders() -> pd.DataFrame:
	f = pd.read_parquet(WAR / "credit" / "fld.parquet", columns=["season", "team", "player", "pos", "tz", "chances", "bip_on"])
	f = f[f.pos >= 3]
	return f.groupby(["season", "team", "player", "pos"], observed=True)[["tz", "chances", "bip_on"]].sum().reset_index()


def pitcher_bbt(c: pd.DataFrame) -> pd.DataFrame:
	c = c.assign(b=np.where(c.bbt.astype(str) == "B", "G", c.bbt.astype(str)))
	g = c.groupby(["season", "pitteam", "pitcher", "b"], observed=True).agg(pot=("pot", "sum"), n=("pot", "size")).reset_index().rename(columns={"pitteam": "team", "pitcher": "player"})
	g["team"], g["player"] = g.team.astype(str), g.player.astype(str)
	return g


def credits(pb: pd.DataFrame, fl: pd.DataFrame, phi: dict[str, float]) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Credited pot per pitcher-season-team and per fielder-season-team-position under phi by type."""
	pb = pb.copy()
	pb["team"] = pb.team.astype(str)
	t = pb.groupby(["season", "team", "b"]).agg(T=("pot", "sum"), N=("n", "sum"))
	pb = pb.join(t, on=["season", "team", "b"])
	pb["phi"] = pb.b.map(phi)
	pb["c"] = pb.pot - pb.phi * pb.n * pb["T"] / pb.N
	pit = pb.groupby(["season", "team", "player"]).agg(c=("c", "sum"), n=("n", "sum"), raw=("pot", "sum")).reset_index()
	tt = pb.drop_duplicates(["season", "team", "b"])
	team_f = (tt.phi * tt["T"]).groupby([tt.season, tt.team]).sum().rename("FT")
	team_pot = tt.groupby(["season", "team"])["T"].sum().rename("PT")
	fl = fl.copy()
	fl["team"] = fl.team.astype(str)
	tf = fl.groupby(["season", "team"]).agg(t_tz=("tz", "sum"), t_on=("bip_on", "sum"))
	fl = fl.join(tf, on=["season", "team"]).join(team_f, on=["season", "team"]).join(team_pot, on=["season", "team"])
	share = fl.bip_on / fl.t_on
	phim = float(np.mean(list(phi.values())))
	fl["c"] = fl.FT * share + phim * (fl.tz - fl.t_tz * share)
	fl["slack_rate"] = (fl.PT - fl.t_tz) * share
	return pit, fl


def projection(c: pd.DataFrame, pb: pd.DataFrame, fl: pd.DataFrame, allocs: dict[str, dict]) -> pd.DataFrame:
	team = c.groupby(["season", "pitteam"], observed=True).agg(v=("pot", "sum"), n=("pot", "size")).reset_index().rename(columns={"pitteam": "team"})
	team["team"] = team.team.astype(str)
	team = team.set_index(["season", "team"])
	team["actual"] = team.v / team.n
	pt_p = pb.groupby(["season", "team", "player"], observed=True).n.sum().reset_index()
	pt_p["team"] = pt_p.team.astype(str)
	pt_f = fl.groupby(["season", "team", "player", "pos"]).bip_on.sum().reset_index()
	for name, phi in allocs.items():
		pit, fcr = credits(pb, fl, phi)
		rp = pit.groupby(["season", "player"])[["c", "n"]].sum()
		rp = (rp.c / rp.n).rename("r").reset_index()
		rp["season"] += 1
		q = pt_p.merge(rp, on=["season", "player"], how="left").fillna({"r": 0.0})
		proj = (q.r * q.n).groupby([q.season, q.team]).sum()
		rf = fcr.groupby(["season", "player", "pos"])[["c", "bip_on"]].sum()
		rf = (rf.c / rf.bip_on).rename("r").reset_index()
		rf["season"] += 1
		qf = pt_f.merge(rf, on=["season", "player", "pos"], how="left").fillna({"r": 0.0})
		projf = (qf.r * qf.bip_on).groupby([qf.season, qf.team]).sum()
		# fielders' bip_on also counts balls put in play by pitchers batting; rescale to the pot's count
		on = pt_f.groupby(["season", "team"]).bip_on.sum() / 7.0
		team[name] = (proj.reindex(team.index).fillna(0.0) + (projf.reindex(team.index).fillna(0.0) * team.n / on.reindex(team.index))) / team.n
	team = lib.add_prev(team.reset_index())
	return team[team.season != 2020]


def invariance(pb: pd.DataFrame, fl: pd.DataFrame, allocs: dict[str, dict]) -> dict:
	out = {}
	base_pit, _ = credits(pb, fl, {"G": 0.0, "F": 0.0, "L": 0.0})
	t = base_pit.groupby(["season", "team"])[["raw", "n"]].sum()
	bp = base_pit.join(t.rename(columns={"raw": "TR", "n": "TN"}), on=["season", "team"])
	bp["D_other"] = (bp.TR - bp.raw) / (bp.TN - bp.n)
	bp = bp[(bp.n >= 150) & (bp.season != 2020)]
	# pitchers' quality in other seasons (raw pot rate, all teams), for the mirror test
	g = base_pit.groupby(["season", "player"])[["raw", "n"]].sum()
	tot = g.groupby(level="player").transform("sum")
	qual = ((tot.raw - g.raw) / (tot.n - g.n).where(tot.n - g.n >= 300)).rename("q").reset_index()
	staff = base_pit.merge(qual, on=["season", "player"]).dropna(subset=["q"])
	staff_q = ((staff.q * staff.n).groupby([staff.season, staff.team]).sum() / staff.n.groupby([staff.season, staff.team]).sum()).rename("SQ")
	res_p, res_pm, res_f = {}, {}, {}
	r = lib.rng(31)
	for name, phi in allocs.items():
		pit, fcr = credits(pb, fl, phi)
		m = pit.set_index(["season", "team", "player"]).c.rename("cr")
		x = bp.join(m, on=["season", "team", "player"])
		yv, xv, w = (x.cr / x.n).to_numpy(), x.D_other.to_numpy(), x.n.to_numpy()
		bs = [lib.wcov(xv[i], yv[i], w[i]) / lib.wcov(xv[i], xv[i], w[i]) for i in (r.integers(0, len(x), len(x)) for _ in range(300))]
		res_p[name] = {"slope": lib.wcov(xv, yv, w) / lib.wcov(xv, xv, w), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "n": int(len(x))}
		# movers: change in credited rate on change in the defence behind (main team each season)
		mt = x.sort_values("n").groupby(["season", "player"]).tail(1)[["season", "player", "team", "cr", "n", "D_other"]]
		nx = mt.assign(season=mt.season - 1)
		pr = mt.merge(nx, on=["season", "player"], suffixes=("", "_1"))
		pr = pr[pr.team != pr.team_1]
		dy = (pr.cr_1 / pr.n_1 - pr.cr / pr.n).to_numpy()
		dx = (pr.D_other_1 - pr.D_other).to_numpy()
		ww = np.sqrt(pr.n * pr.n_1).to_numpy()
		bs = [lib.wcov(dx[i], dy[i], ww[i]) / lib.wcov(dx[i], dx[i], ww[i]) for i in (r.integers(0, len(pr), len(pr)) for _ in range(300))]
		res_pm[name] = {"slope": lib.wcov(dx, dy, ww) / lib.wcov(dx, dx, ww), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "n": int(len(pr))}
		# mirror: team fielders' total credit per ball in play on their staff's quality in other seasons
		ft = fcr.groupby(["season", "team"]).agg(c=("c", "sum"))
		ft = ft.join(t.n.rename("N")).join(staff_q).dropna()
		ft = ft[ft.index.get_level_values("season") != 2020]
		yv, xv, w = (ft.c / ft.N).to_numpy(), ft.SQ.to_numpy(), ft.N.to_numpy()
		bs = [lib.wcov(xv[i], yv[i], w[i]) / lib.wcov(xv[i], xv[i], w[i]) for i in (r.integers(0, len(ft), len(ft)) for _ in range(300))]
		res_f[name] = {"slope": lib.wcov(xv, yv, w) / lib.wcov(xv, xv, w), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "n": int(len(ft))}
	out["pitcher_credit_on_defence_behind_him_same_season"] = res_p
	out["movers_change_in_pitcher_credit_on_change_in_defence"] = res_pm
	out["team_fielder_credit_on_staff_quality_other_seasons"] = res_f
	# individual fielders' rating (no phi involved) on their staff's quality
	f = fl.copy()
	f["team"] = f.team.astype(str)
	f = f.join(staff_q, on=["season", "team"]).dropna(subset=["SQ"])
	f = f[(f.chances >= 150) & (f.season != 2020)]
	tf = f.groupby(["season", "team"]).agg(t_tz=("tz", "sum"), t_on=("bip_on", "sum"))
	out["fielder_tz_per_chance_on_staff_quality"] = {
		"slope": lib.wcov(f.SQ.to_numpy(), (f.tz / f.chances).to_numpy(), f.chances.to_numpy()) / lib.wcov(f.SQ.to_numpy(), f.SQ.to_numpy(), f.chances.to_numpy()), "n": int(len(f))}
	return out


def main() -> None:
	c = load()
	cache = lib.SCR / "c_joint.pkl"
	if cache.exists():
		res = pd.read_pickle(cache)
	else:
		res = {"joint_train": joint(c, lib.TRAIN), "joint_test": joint(c, lib.TEST)}
		for b, types in (("G", ["G", "B"]), ("F", ["F"]), ("L", ["L"])):
			res[f"joint_train_{b}"] = joint(c, lib.TRAIN, types)
			res[f"joint_test_{b}"] = joint(c, lib.TEST, types)
		pd.to_pickle(res, cache)
	jt = res["joint_train"]
	for k in [k for k in res if k.startswith("joint")]:
		print(k, "phi* (vs pitcher)", res[k]["phi_star"], "| phi* (vs staff mean)", res[k]["phi_star_staff_level"], flush=True)
	# The allocation keeps each pitcher's difference from his staff in full and splits only the
	# team's level between staff and fielders, so the share that matches it is the staff-level one.
	key = "phi_star_staff_level"
	phib = {b: float(np.clip(res[f"joint_train_{b}"][key]["share"], 0, 1)) for b in ("G", "F", "L")}
	pb = pitcher_bbt(c)
	fl = fielders()
	del c
	allocs = {f"phi={p}": {"G": p, "F": p, "L": p} for p in GRID}
	allocs["prior_0.465"] = {"G": PRIOR_PHI, "F": PRIOR_PHI, "L": PRIOR_PHI}
	pj = float(np.clip(jt[key]["share"], 0, 1))
	allocs["joint"] = {"G": pj, "F": pj, "L": pj}
	pp = float(np.clip(jt["phi_star"]["share"], 0, 1))
	allocs["joint_vs_pitcher"] = {"G": pp, "F": pp, "L": pp}
	allocs["joint_by_type"] = phib
	res["phi_by_type_used"] = phib
	# T1 pitchers: credited rate per BIP, movers vs stayers
	res["T1_pitcher"] = {}
	for name in ["phi=0.0", "phi=0.2", "phi=0.4", "phi=0.6", "phi=0.8", "phi=1.0", "prior_0.465", "joint", "joint_by_type"]:
		pit, _ = credits(pb, fl, allocs[name])
		r = pit.groupby(["season", "player"])[["c", "n"]].sum().reset_index()
		r["team"] = pd.MultiIndex.from_arrays([r.season, r.player]).map(lib.main_team(pit, "player", "n"))
		r["x"] = r.c / r.n
		res["T1_pitcher"][name] = lib.mover_stayer(r, 250)
	# raw pot, road games only (no home park), for the share that travels
	cc = load()
	road = cc[~cc.home].groupby(["season", "pitteam", "pitcher"], observed=True).agg(v=("pot", "sum"), n=("pot", "size")).reset_index().rename(columns={"pitteam": "team", "pitcher": "player"})
	del cc
	road["team"], road["player"] = road.team.astype(str), road.player.astype(str)
	rr = road.groupby(["season", "player"])[["v", "n"]].sum().reset_index()
	rr["team"] = pd.MultiIndex.from_arrays([rr.season, rr.player]).map(lib.main_team(road, "player", "n"))
	rr["x"] = rr.v / rr.n
	res["T1_pitcher_raw_road"] = lib.mover_stayer(rr, 150)
	# T1 fielders: tz per chance (centred by position-season), and tz + even share of the slack
	f = fl.copy()
	f["x"] = f.tz / f.chances
	f["x"] -= (f.groupby(["season", "pos"]).tz.transform("sum") / f.groupby(["season", "pos"]).chances.transform("sum"))
	f = f.sort_values("chances").groupby(["season", "player"]).tail(1)
	fr = f.rename(columns={"chances": "n"})[["season", "player", "team", "n", "x"]]
	res["T1_fielder_tz"] = lib.mover_stayer(fr, 200)
	_, fc = credits(pb, fl, {"G": 1.0, "F": 1.0, "L": 1.0})
	fc = fc.sort_values("bip_on").groupby(["season", "player"]).tail(1)
	fc["x"] = fc.c / fc.bip_on
	res["T1_fielder_full_credit_phi1"] = lib.mover_stayer(fc.rename(columns={"bip_on": "n"})[["season", "player", "team", "n", "x"]], 1500)
	# T3
	team = projection(pd.concat([pd.read_parquet(lib.SCR / f"C_bip_{y}.parquet", columns=["season", "pitteam", "pot"]) for y in range(1998, 2026)]).assign(
		pot=lambda d: d.pot - d.groupby("season").pot.transform("mean")), pb, fl, allocs)
	tr = team[team.season <= lib.TRAIN[1]]
	te = team[team.season >= lib.TEST[0]]
	res["T3_train"] = lib.roster_projection_score(tr, list(allocs), ref="prior_0.465")
	res["T3_train_best"] = max(allocs, key=lambda a: res["T3_train"][a]["partial"])
	res["T3_test"] = lib.roster_projection_score(te, list(allocs), ref="prior_0.465")
	print("T3 best train", res["T3_train_best"], {a: round(res["T3_test"][a]["partial"], 3) for a in allocs}, flush=True)
	res["T2_slopes"] = invariance(pb, fl, {k: allocs[k] for k in ["phi=0.0", "phi=0.2", "phi=0.4", "phi=0.6", "phi=0.8", "phi=1.0", "prior_0.465", "joint", "joint_by_type"]})
	lib.save("c_pitcher_fielders", res)


if __name__ == "__main__":
	main()
