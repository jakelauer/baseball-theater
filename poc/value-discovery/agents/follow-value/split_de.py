"""Splits D and E: pitcher versus catcher.

Components (defence's view, runs saved; each centred on the league-season rate per opportunity):
  steal   stolen bases + caught stealing (not on a pitch that was a plate appearance), per
          opportunity = a plate appearance with a runner on first or second and the base ahead open
  pko     pickoffs (same opportunity)
  run     steal + pko together
  wpb     wild pitches + passed balls (not on steal plays), per plate appearance with a runner on
  kbb     strikeouts, walks, hit batters (linear-weight value), per plate appearance vs non-pitchers,
          intentional walks excluded

Allocations compared (all conserving: they only move credit between the pitcher and catcher of the
same play):
  s=0..1  a constant share s to the catcher, 1-s to the pitcher
  label   wpb only: wild pitches to the pitcher, passed balls to the catcher (the scorer's call;
          the prior study's choice) [read: poc/war/credit.py]
  wowy_k  "with or without you": the catcher gets k x (rate of the cell - the same pitcher's rate
          with his OTHER catchers that season) x opportunities, the pitcher keeps the rest
  joint   the constant share the joint model says (V_catcher / (V_catcher + V_pitcher)),
          estimated on 1998-2014 only

Tests: T1 mover/stayer (raw rate per role), T2 joint-model shares + invariance slopes, T3 roster
projection (team's rate next season from its players' credited rates last season), fit <=2014,
scored 2015-2025 (team-seasons of 2020 dropped).
Run: python3 -I poc/value-discovery/agents/follow-value/split_de.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402

COMP = {"steal": (["v_sbcs"], "opp_st", 100), "pko": (["v_pko"], "opp_st", 100), "run": (["v_sbcs", "v_pko"], "opp_st", 100),
	"wpb": (["v_wp", "v_pb"], "opp_on", 150), "kbb": (["v_kbb"], "pa_kbb", 250)}
GRID = [round(x, 1) for x in np.linspace(0, 1, 11)]


def centred(e: pd.DataFrame, vals: list[str], opp: str) -> pd.DataFrame:
	x = e[["season", "half", "team", "pitcher", "catcher"]].copy()
	x["v"] = e[vals].sum(axis=1)
	x["n"] = e[opp].astype(float)
	lg = x.groupby("season").v.sum() / x.groupby("season").n.sum()
	x["v"] = x.v - x.n * x.season.map(lg)
	if vals == ["v_wp", "v_pb"]:
		for c in ("v_wp", "v_pb"):
			lgc = e.groupby("season")[c].sum() / x.groupby("season").n.sum()
			x[c] = e[c] - x.n * x.season.map(lgc)
	return x[x.n > 0]


def joint(x: pd.DataFrame, period: tuple[int, int], nmin: float) -> dict:
	"""Career-in-period pitcher and catcher effects, odd games vs even games.

	Primary model adds a team-season block (park, schedule, league, coaching): context the owner
	wants removed must not be credited to whichever player stayed longest in it (a catcher who
	stays ten years in one park would otherwise soak up the park). `no_context` is the plain
	pitcher + catcher model, kept to show how much the context block matters."""
	d = x[(x.season >= period[0]) & (x.season <= period[1]) & (x.season != 2020)]
	cells = d.groupby(["half", "season", "team", "pitcher", "catcher"]).agg(v=("v", "sum"), n=("n", "sum")).reset_index()
	cells["ts"] = cells.season.astype(str) + cells.team
	cells["y"] = cells.v / cells.n
	out = {}
	for label, blocks in (("context", [["pitcher"], ["catcher"], ["ts"]]), ("no_context", [["pitcher"], ["catcher"]])):
		est = {}
		for h in (0, 1):
			c = cells[cells.half == h]
			effs = lib.fit_additive(c, blocks, "y", "n")
			est[h] = (effs[0], effs[1], c.groupby("pitcher").n.sum(), c.groupby("catcher").n.sum())
		vp = lib.half_cov(est[0][0], est[1][0], est[0][2], est[1][2], nmin, seed=11)
		vc = lib.half_cov(est[0][1], est[1][1], est[0][3], est[1][3], nmin * 3, seed=12)
		out[label] = {"pitcher": vp, "catcher": vc, "catcher_share": lib.share(vc, vp)}
	out["catcher_share"] = out["context"]["catcher_share"]
	return out


def season_rates(x: pd.DataFrame, who: str, col: str = "v") -> pd.DataFrame:
	g = x.groupby(["season", who]).agg(v=(col, "sum"), n=("n", "sum")).reset_index()
	g["team"] = pd.MultiIndex.from_arrays([g.season, g[who]]).map(lib.main_team(x.rename(columns={}), who, "n"))
	g["x"] = g.v / g.n
	return g.rename(columns={who: "player"})


def wowy(x: pd.DataFrame) -> pd.Series:
	"""Per cell (season, team, pitcher, catcher): (cell rate - pitcher's rate with his other
	catchers that season on that team) x cell opportunities. 0 when he had only one catcher."""
	g = x.groupby(["season", "team", "pitcher", "catcher"]).agg(v=("v", "sum"), n=("n", "sum"))
	tot = g.groupby(["season", "team", "pitcher"]).transform("sum")
	on = tot.n - g.n
	other = (tot.v - g.v) / on.where(on > 0)
	dev = (g.v - g.n * other).where(on >= 30, 0.0).fillna(0.0)
	return dev


def credited(x: pd.DataFrame, alloc: str, joint_s: float) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Credited value per (season, team, player) for pitchers and catchers under one allocation."""
	g = x.groupby(["season", "team", "pitcher", "catcher"]).agg(v=("v", "sum"), n=("n", "sum"))
	if alloc.startswith("s=") or alloc == "joint":
		s = joint_s if alloc == "joint" else float(alloc[2:])
		cat = g.v * s
	elif alloc.startswith("wowy"):
		cat = float(alloc.split("_")[1]) * wowy(x)
	elif alloc == "label":
		gl = x.groupby(["season", "team", "pitcher", "catcher"]).v_pb.sum()
		cat = gl
	pit = g.v - cat
	gp = pd.DataFrame({"c": pit, "n": g.n}).groupby(level=["season", "team", "pitcher"]).sum().reset_index().rename(columns={"pitcher": "player"})
	gc = pd.DataFrame({"c": cat, "n": g.n}).groupby(level=["season", "team", "catcher"]).sum().reset_index().rename(columns={"catcher": "player"})
	return gp, gc


def projection(x: pd.DataFrame, allocs: list[str], joint_s: float) -> pd.DataFrame:
	"""T3: team-season actual rate vs the rate its players' credited rates of the year before predict."""
	team = x.groupby(["season", "team"]).agg(v=("v", "sum"), n=("n", "sum"))
	team["actual"] = team.v / team.n
	pt_p = x.groupby(["season", "team", "pitcher"]).n.sum().reset_index().rename(columns={"pitcher": "player"})
	pt_c = x.groupby(["season", "team", "catcher"]).n.sum().reset_index().rename(columns={"catcher": "player"})
	for a in allocs:
		gp, gc = credited(x, a, joint_s)
		proj = 0.0
		for gr, pt in ((gp, pt_p), (gc, pt_c)):
			r = gr.groupby(["season", "player"])[["c", "n"]].sum()
			rate = (r.c / r.n).rename("r").reset_index()
			rate["season"] += 1
			q = pt.merge(rate, on=["season", "player"], how="left").fillna({"r": 0.0})
			proj = proj + (q.r * q.n).groupby([q.season, q.team]).sum()
		team[a] = proj.reindex(team.index).fillna(0.0) / team.n
	team = lib.add_prev(team.reset_index())
	return team[team.season != 2020]


def invariance(x: pd.DataFrame, allocs: list[str], joint_s: float) -> dict:
	"""T2 slopes. Pitcher's credited rate on the quality of his catchers measured in OTHER seasons
	(all their pitchers); catcher's credited rate on his pitchers' quality in other seasons."""
	out = {}
	qual = {}
	# pitcher quality: his raw rate in other seasons (raw pitcher rates travel: T1). Catcher
	# quality: his with-or-without-you deviation in other seasons, because a catcher's raw rate is
	# mostly his staff's (T1: it does not travel for kbb and wpb).
	wv = wowy(x).rename("v").reset_index()
	wv["n"] = x.groupby(["season", "team", "pitcher", "catcher"]).n.sum().to_numpy()
	for who, src in (("pitcher", x), ("catcher", wv)):
		g = src.groupby(["season", who]).agg(v=("v", "sum"), n=("n", "sum"))
		tot = g.groupby(level=who).transform("sum")
		on = tot.n - g.n
		qual[who] = ((tot.v - g.v) / on.where(on >= 200)).rename("q")
	cells = x.groupby(["season", "team", "pitcher", "catcher"]).n.sum().reset_index()
	for side, other in (("pitcher", "catcher"), ("catcher", "pitcher")):
		c = cells.join(qual[other], on=["season", other]).dropna(subset=["q"])
		expo = (c.q * c.n).groupby([c.season, c.team, c[side]]).sum() / c.n.groupby([c.season, c.team, c[side]]).sum()
		expo = expo.rename("Q")
		res = {}
		for a in allocs:
			gp, gc = credited(x, a, joint_s)
			gr = (gp if side == "pitcher" else gc).set_index(["season", "team", "player"])
			gr.index = gr.index.set_names(["season", "team", side])
			m = gr.join(expo, how="inner")
			m = m[(m.n >= COMP_NMIN[0]) & (m.index.get_level_values("season") != 2020)]
			yv, xv, w = (m.c / m.n).to_numpy(), m.Q.to_numpy(), m.n.to_numpy()
			b = lib.wcov(xv, yv, w) / lib.wcov(xv, xv, w)
			r = lib.rng(5)
			bs = []
			for _ in range(300):
				i = r.integers(0, len(m), len(m))
				bs.append(lib.wcov(xv[i], yv[i], w[i]) / lib.wcov(xv[i], xv[i], w[i]))
			res[a] = {"slope": b, "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "n": int(len(m))}
		out[f"{side}_credit_on_{other}_quality"] = res
	return out


COMP_NMIN = [100]


def main() -> None:
	e = pd.read_parquet(lib.SCR / "DE_battery.parquet")
	results = {}
	for name, (vals, opp, nmin) in COMP.items():
		COMP_NMIN[0] = nmin
		x = centred(e, vals, opp)
		res = {"opportunity": opp, "league_sd_note": "rates are runs per opportunity"}
		# T2 identification: joint model, train and test separately
		jt = joint(x, lib.TRAIN, nmin)
		jtest = joint(x, lib.TEST, nmin)
		res["joint_train"] = jt
		res["joint_test"] = jtest
		s_star = jt["catcher_share"]["share"]
		# T1: raw rate per role, movers vs stayers
		res["T1_pitcher_raw"] = lib.mover_stayer(season_rates(x, "pitcher"), nmin)
		res["T1_catcher_raw"] = lib.mover_stayer(season_rates(x, "catcher"), nmin * 3)
		allocs = [f"s={s}" for s in GRID] + ["wowy_0.5", "wowy_1", "joint"] + (["label"] if name == "wpb" else [])
		# T1 on the catcher's WOWY credit (does a catcher's with/without effect travel?)
		wv = wowy(x).rename("v").reset_index()
		wv["n"] = x.groupby(["season", "team", "pitcher", "catcher"]).n.sum().to_numpy()
		res["T1_catcher_wowy"] = lib.mover_stayer(season_rates(wv, "catcher"), nmin * 3)
		# T3 roster projection
		team = projection(x, allocs, s_star)
		tr = team[team.season <= lib.TRAIN[1]]
		te = team[team.season >= lib.TEST[0]]
		res["T3_train"] = lib.roster_projection_score(tr, allocs, ref="s=0.5")
		best = max(allocs, key=lambda a: res["T3_train"][a]["partial"])
		res["T3_train_best"] = best
		res["T3_train_best_partial"] = max(allocs, key=lambda a: res["T3_train"][a]["partial"])
		res["T3_test"] = lib.roster_projection_score(te, allocs, ref="s=0.5")
		res["T2_invariance"] = invariance(x, ["s=0.0", "s=0.5", "s=1.0", "wowy_1", "joint"] + (["label"] if name == "wpb" else []), s_star)
		results[name] = res
		print(name, "joint catcher share train %.3f %s test %.3f (no context: %.3f)" % (s_star, jt["catcher_share"]["ci90"], jtest["catcher_share"]["share"], jt["no_context"]["catcher_share"]["share"]),
			"| T3 best(train) %s test corr %.3f vs s=.5 %.3f" % (best, res["T3_test"][best]["corr"], res["T3_test"]["s=0.5"]["corr"]), flush=True)
	lib.save("de_pitcher_catcher", results)


if __name__ == "__main__":
	main()
