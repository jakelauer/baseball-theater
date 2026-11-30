"""Splits A and B: batter versus runner.

A. Advancement residual: on a plate appearance with runners on and no error charged, the play's
   value minus the usual value of that event in that base-out state (extra bases taken, runners
   thrown out, double plays beaten). The owner's runner-presence idea is the runner side of it:
   the team's gain beyond the usual while he is on base.
   Allocations: share s (0, .25, .5, .75, 1) to the runners (split equally among them), 1-s to the
   batter; "slot": s = 1 with the prior study's base/base-ahead-open weights
   [read: poc/war/results/r1_presence_slot_weights.json]; "joint": the joint model's share.
B. Forced errors: (i) reached on error: the batter's gain over the out a clean play would have
   been; (ii) the residual of any play where a fielder was charged an error, shared by the
   runners on (the batter's own if nobody was on). Allocations: share s of it to the player
   involved, 1-s spread over the whole lineup by plate appearances (a "fielder-only event" for
   the offence: luck the team got, not something he caused). Both conserve the team total.

Tests: T1 movers vs stayers; T2 joint model (batter effect + runner effect + team-season context
on single-runner plays) and invariance slopes (batter's credit on the speed of the runners he
happened to have, runner's credit on the batters behind him); T3 roster projection. Fit/choose on
1998-2014, score 2015-2025, 2020 dropped as a scored season.
Run: python3 -I poc/value-discovery/agents/follow-value/split_ab.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402

SHARES = [0.0, 0.25, 0.5, 0.75, 1.0]


# ------------------------------------------------------------------ A
def a_tables(a: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	"""Centred raw sums per batter-season-team and runner-season-team, and team-season totals."""
	mu = a.groupby("season").ysh.sum() / a.groupby("season").w.sum()  # league residual per play
	mur = a.groupby("season").ysh.sum() / a.groupby("season").cnt.sum()  # per runner-opportunity
	a = a.assign(yb=a.ysh - a.w * a.season.map(mu), yr=a.ysh - a.cnt * a.season.map(mur), ys=a.yslot - a.cnt * a.season.map(mur))
	bat = a.groupby(["season", "team", "batter"]).agg(v=("yb", "sum"), n=("w", "sum")).reset_index().rename(columns={"batter": "player"})
	run = a.groupby(["season", "team", "runner"]).agg(v=("yr", "sum"), vs=("ys", "sum"), n=("cnt", "sum")).reset_index().rename(columns={"runner": "player"})
	team = a.groupby(["season", "team"]).agg(v=("yb", "sum"), n=("w", "sum"))
	return bat, run, team


def a_credit(bat: pd.DataFrame, run: pd.DataFrame, alloc: str, s_joint: float) -> pd.DataFrame:
	"""Each player's combined A credit (as batter and as runner) per season-team."""
	if alloc == "slot":
		s, col = 1.0, "vs"
	else:
		s, col = (s_joint if alloc == "joint" else float(alloc[2:])), "v"
	b = bat.assign(c=(1 - s) * bat.v, nb=bat.n, nr=0.0)[["season", "team", "player", "c", "nb", "nr"]]
	r = run.assign(c=s * run[col], nb=0.0, nr=run.n)[["season", "team", "player", "c", "nb", "nr"]]
	return pd.concat([b, r]).groupby(["season", "team", "player"]).sum().reset_index()


def a_joint(a: pd.DataFrame, period: tuple[int, int]) -> dict:
	d = a[(a.season >= period[0]) & (a.season <= period[1]) & (a.season != 2020) & (a.n_single > 0)]
	mu = d.groupby("season").y_single.sum() / d.groupby("season").n_single.sum()
	cells = d.groupby(["half", "season", "team", "batter", "runner"]).agg(v=("y_single", "sum"), n=("n_single", "sum")).reset_index()
	cells["y"] = cells.v / cells.n - cells.season.map(mu)
	cells["ts"] = cells.season.astype(str) + cells.team
	out = {}
	for label, blocks in (("context", [["batter"], ["runner"], ["ts"]]), ("no_context", [["batter"], ["runner"]])):
		est = {}
		for h in (0, 1):
			c = cells[cells.half == h]
			effs = lib.fit_additive(c, blocks, "y", "n")
			est[h] = (effs[0], effs[1], c.groupby("batter").n.sum(), c.groupby("runner").n.sum())
		vb = lib.half_cov(est[0][0], est[1][0], est[0][2], est[1][2], 150, seed=41)
		vr = lib.half_cov(est[0][1], est[1][1], est[0][3], est[1][3], 150, seed=42)
		out[label] = {"batter": vb, "runner": vr, "runner_share": lib.share(vr, vb)}
	out["runner_share"] = out["context"]["runner_share"]
	out["plays"] = int(cells.n.sum())
	return out


def a_invariance(a: pd.DataFrame, bat: pd.DataFrame, run: pd.DataFrame) -> dict:
	"""Batter's raw residual per play on the quality of the runners he had (runner quality from
	OTHER seasons, or Statcast sprint speed); runner's on the quality of the batters behind him."""
	out = {}
	rq = run.groupby(["season", "player"])[["v", "n"]].sum()
	tot = rq.groupby(level="player").transform("sum")
	q_run = ((tot.v - rq.v) / (tot.n - rq.n).where(tot.n - rq.n >= 300)).rename("q")
	bq = bat.groupby(["season", "player"])[["v", "n"]].sum()
	tot = bq.groupby(level="player").transform("sum")
	q_bat = ((tot.v - bq.v) / (tot.n - bq.n).where(tot.n - bq.n >= 300)).rename("q")
	speed = lib.sprint_speed().rename("q")
	for label, qual, side, other, wcol in (("batter_on_runner_quality_other_seasons", q_run, "batter", "runner", "w"),
			("batter_on_runner_sprint_speed", speed, "batter", "runner", "w"),
			("runner_on_batter_quality_other_seasons", q_bat, "runner", "batter", "cnt")):
		x = a.join(qual, on=["season", other]).dropna(subset=["q"])
		x = x[x.season != 2020]
		expo = (x.q * x[wcol]).groupby([x.season, x.team, x[side]]).sum() / x[wcol].groupby([x.season, x.team, x[side]]).sum()
		own = (bat if side == "batter" else run).set_index(["season", "team", "player"])
		own.index = own.index.set_names(["season", "team", side])
		m = own.join(expo.rename("Q"), how="inner")
		m = m[m.n >= 150]
		yv, xv, w = (m.v / m.n).to_numpy(), m.Q.to_numpy(), m.n.to_numpy()
		r = lib.rng(43)
		bs = [lib.wcov(xv[i], yv[i], w[i]) / lib.wcov(xv[i], xv[i], w[i]) for i in (r.integers(0, len(m), len(m)) for _ in range(500))]
		sdq = float(np.sqrt(lib.wcov(xv, xv, w)))
		out[label] = {"raw_slope": lib.wcov(xv, yv, w) / lib.wcov(xv, xv, w), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))],
			"sd_of_exposure": sdq, "player_seasons": int(len(m)),
			"note": "credited slope under runner share s = (1-s) x raw for the batter, s x raw for the runner"}
	# own-speed check: does a runner's own residual rate track his own sprint speed?
	m = run.groupby(["season", "player"])[["v", "n"]].sum().join(speed, how="inner")
	m = m[m.n >= 150]
	out["runner_own_rate_on_own_speed"] = {"slope": lib.wcov(m.q.to_numpy(), (m.v / m.n).to_numpy(), m.n.to_numpy()) / lib.wcov(m.q.to_numpy(), m.q.to_numpy(), m.n.to_numpy()),
		"corr": lib.wcorr(m.q.to_numpy(), (m.v / m.n).to_numpy(), m.n.to_numpy()), "n": int(len(m))}
	m = bat.groupby(["season", "player"])[["v", "n"]].sum().join(speed, how="inner")
	m = m[m.n >= 150]
	out["batter_own_rate_on_own_speed"] = {"slope": lib.wcov(m.q.to_numpy(), (m.v / m.n).to_numpy(), m.n.to_numpy()) / lib.wcov(m.q.to_numpy(), m.q.to_numpy(), m.n.to_numpy()),
		"corr": lib.wcorr(m.q.to_numpy(), (m.v / m.n).to_numpy(), m.n.to_numpy()), "n": int(len(m))}
	return out


def project(team: pd.DataFrame, credit_fn, allocs: list[str]) -> pd.DataFrame:
	"""T3: team rate this season vs what last season's credited per-opportunity rates predict,
	using this season's opportunities of each player in each role."""
	t = team.copy()
	t["actual"] = t.v / t.n
	for al in allocs:
		cr, pt = credit_fn(al)
		r = cr.groupby(["season", "player"])[["c", "o"]].sum()
		r = (r.c / r.o.where(r.o > 0)).rename("r").reset_index()
		r["season"] += 1
		q = pt.merge(r, on=["season", "player"], how="left").fillna({"r": 0.0})
		t[al] = (q.r * q.o).groupby([q.season, q.team]).sum().reindex(t.index).fillna(0.0) / t.n
	t = lib.add_prev(t.reset_index())
	return t[t.season != 2020]


def run_a() -> dict:
	a = pd.read_parquet(lib.SCR / "A_pairs.parquet")
	bat, run, team = a_tables(a)
	res = {"plays_with_runners_on": int(a.w.sum())}
	jt, jte = a_joint(a, lib.TRAIN), a_joint(a, lib.TEST)
	res["joint_train"], res["joint_test"] = jt, jte
	s_j = float(np.clip(jt["runner_share"]["share"], 0, 1))
	print("A joint runner share train", jt["runner_share"], "no-context", jt["no_context"]["runner_share"], "test", jte["runner_share"], flush=True)
	allocs = [f"s={s}" for s in SHARES] + ["slot", "joint"]
	# T1: role rates and combined credit
	res["T1_batter_role_raw"] = lib.mover_stayer(_rates(bat, "v", "n"), 150)
	res["T1_runner_role_raw"] = lib.mover_stayer(_rates(run, "v", "n"), 150)
	res["T1_runner_role_slot"] = lib.mover_stayer(_rates(run, "vs", "n"), 150)
	res["T1_combined"] = {}
	for al in allocs:
		cr = a_credit(bat, run, al, s_j)
		cr["o"] = cr.nb + cr.nr
		res["T1_combined"][al] = lib.mover_stayer(_rates(cr, "c", "o"), 250)
	# T2 slopes
	res["T2_invariance"] = a_invariance(a, bat, run)

	# T3: each player's role rates projected separately (batter part with his runners-on PAs,
	# runner part with his times on base), so the projection uses this season's roles
	def credit_fn(al: str):
		s, col = (1.0, "vs") if al == "slot" else ((s_j if al == "joint" else float(al[2:])), "v")
		b = bat.assign(c=(1 - s) * bat.v, o=bat.n, player=bat.player + "|b")
		r = run.assign(c=s * run[col], o=run.n, player=run.player + "|r")
		cr = pd.concat([b, r])[["season", "team", "player", "c", "o"]]
		return cr, cr[["season", "team", "player", "o"]]
	t = project(team, credit_fn, allocs)
	res["T3_train"] = lib.roster_projection_score(t[t.season <= lib.TRAIN[1]], allocs, ref="s=0.5")
	res["T3_train_best"] = max(allocs, key=lambda x: res["T3_train"][x]["partial"])
	res["T3_test"] = lib.roster_projection_score(t[t.season >= lib.TEST[0]], allocs, ref="s=0.5")
	print("A T3 best train", res["T3_train_best"], {x: round(res["T3_test"][x]["partial"], 3) for x in allocs}, flush=True)
	return res


def _rates(df: pd.DataFrame, v: str, n: str) -> pd.DataFrame:
	g = df.groupby(["season", "player"])[[v, n]].sum().reset_index()
	g["team"] = pd.MultiIndex.from_arrays([g.season, g.player]).map(lib.main_team(df, "player", n))
	g["x"] = g[v] / g[n]
	return g.rename(columns={n: "n"})[["season", "player", "team", "n", "x"]]


# ------------------------------------------------------------------ B
def run_b() -> dict:
	b = pd.read_parquet(lib.SCR / "B_player.parquet")
	b = b.groupby(["season", "team", "player"])[["roe_gain", "n_roe", "err_res", "n_err", "pa", "n_gb", "on_base_opp"]].sum().reset_index()
	for col, opp in (("roe_gain", "pa"), ("err_res", "pa")):
		lg = b.groupby("season")[col].sum() / b.groupby("season")[opp].sum()
		b[col + "_c"] = b[col] - b[opp] * b.season.map(lg)
	team = b.groupby(["season", "team"]).agg(roe=("roe_gain_c", "sum"), err=("err_res_c", "sum"), n=("pa", "sum"))
	b = b.join(team, on=["season", "team"])
	res = {"roe_events": int(b.n_roe.sum()), "error_plays_player_rows": int(b.n_err.sum())}
	# T1 own rates: ROE gain per PA, error-play residual per (PA + times on base)
	r1 = b.assign(o=b.pa).rename(columns={})
	res["T1_roe_gain_per_pa"] = lib.mover_stayer(_rates(r1, "roe_gain_c", "pa"), 300)
	b["o2"] = b.pa + b.on_base_opp
	lg2 = b.groupby("season").err_res.sum() / b.groupby("season").o2.sum()
	b["err_c2"] = b.err_res - b.o2 * b.season.map(lg2)
	res["T1_error_play_residual_per_opp"] = lib.mover_stayer(_rates(b, "err_c2", "o2"), 400)
	# is ROE a batter trait beyond his ground-ball rate? partial persistence
	gb = b.groupby(["season", "player"])[["n_roe", "n_gb", "pa"]].sum()
	gb = gb[gb.pa >= 300]
	gb["roe_per_gb"] = gb.n_roe / gb.n_gb.where(gb.n_gb > 0)
	gb["team"] = pd.MultiIndex.from_arrays([gb.index.get_level_values(0), gb.index.get_level_values(1)]).map(lib.main_team(b, "player", "pa"))
	gbr = gb.reset_index().dropna(subset=["roe_per_gb"])
	gbr["x"] = gbr.roe_per_gb - gbr.groupby("season").roe_per_gb.transform("mean")
	res["T1_roe_per_ground_ball"] = lib.mover_stayer(gbr.rename(columns={"n_gb": "n"})[["season", "player", "team", "n", "x"]], 100)
	# own speed
	sp = lib.sprint_speed()
	m = b.groupby(["season", "player"])[["roe_gain_c", "err_c2", "pa", "o2"]].sum().join(sp, how="inner")
	m = m[m.pa >= 300]
	res["roe_gain_on_own_sprint_speed_corr"] = lib.wcorr(m.speed.to_numpy(), (m.roe_gain_c / m.pa).to_numpy(), m.pa.to_numpy())
	res["error_residual_on_own_sprint_speed_corr"] = lib.wcorr(m.speed.to_numpy(), (m.err_c2 / m.o2).to_numpy(), m.o2.to_numpy())
	# allocations
	allocs = {"own_1_1": (1, 1), "own_.5_.5": (0.5, 0.5), "own_0_0": (0, 0), "roe_own_err_team": (1, 0), "roe_team_err_own": (0, 1)}

	def credit(al: str) -> pd.DataFrame:
		sr, se = allocs[al]
		c = sr * b.roe_gain_c + (1 - sr) * b.pa * b.roe / b.n + se * b.err_res_c + (1 - se) * b.pa * b.err / b.n
		return b.assign(c=c, o=b.pa)[["season", "team", "player", "c", "o"]]
	res["T1_credit_per_pa"] = {al: lib.mover_stayer(_rates(credit(al), "c", "o"), 300) for al in allocs}
	t = team.assign(v=team.roe + team.err)[["v", "n"]]
	tt = project(t, lambda al: (credit(al), credit(al)[["season", "team", "player", "o"]]), list(allocs))
	res["T3_train"] = lib.roster_projection_score(tt[tt.season <= lib.TRAIN[1]], list(allocs), ref="own_0_0")
	res["T3_test"] = lib.roster_projection_score(tt[tt.season >= lib.TEST[0]], list(allocs), ref="own_0_0")
	res["T3_train_best"] = max(allocs, key=lambda x: res["T3_train"][x]["partial"])
	print("B T3 best train", res["T3_train_best"], {x: round(res["T3_test"][x]["partial"], 3) for x in allocs}, flush=True)
	return res


def main() -> None:
	lib.save("a_batter_runner", run_a())
	lib.save("b_forced_errors", run_b())


if __name__ == "__main__":
	main()
