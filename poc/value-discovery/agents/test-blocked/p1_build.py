"""P1 stage 1: build the other-half tables under random, chronological and blocked splits.

Run from the worktree root:  python3 poc/value-discovery/agents/test-blocked/p1_build.py [scheme ...]
Schemes: random (6 splits, seed 7), chrono (first/second half by date), block7, block14,
block28 (calendar blocks from opening day, start shifted 0/3/7/10 days).

For every split and both directions (A predicts B, B predicts A) it writes, to scratch/:
  players_<scheme>.parquet  one row per (split, dir, part, season, team, player):
                            pt_A, pt_B (PA for the hitting part, pitcher outs for the
                            pitching part), rep_A (replacement wins in A) and each
                            system's WAR earned in A, for that team stint only.
  teams_<scheme>.parquet    one row per (split, dir, season, team): neutral BaseRuns
                            PythagenPat wins per 162 in A and in B, games, and churn.

Reuses the prior study's code unchanged (poc/war/assemble.py build(), adjust.py
neutral_targets() and schedule logic). One change, required by protocol P1 step 3: the
schedule term's opponent rates are computed from side-A games only (never from B), for
both the WAR built on A and the neutral target of B in that direction. The prior study
used full-season opponent rates (a stated leak).
"""
from __future__ import annotations

import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path.cwd()
sys.path.insert(0, str(ROOT / "poc" / "war"))
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
import assemble  # noqa: E402
import targets  # noqa: E402

assemble.DATA = WARDATA
targets.DATA = WARDATA
import adjust  # noqa: E402

OUT = ROOT / "poc" / "value-discovery" / "agents" / "test-blocked" / "scratch"
SYSTEMS = {  # name -> (build call phi, hitting column, pitching column)
	"fg_design": (None, "war_pos_lw", "war_pit_fip"),
	"br_design": (None, "war_pos_lw", "war_pit_ra"),
	"ours_seq": (None, "war_pos_seq", "war_pit_seq"),
	"ours_ctx": (None, "war_pos_ctx", "war_pit_ctx"),
	"seq_phi0": (0.0, "war_pos_seq", "war_pit_seq"),
	"seq_phi1": (1.0, "war_pos_seq", "war_pit_seq"),
}
SHIFTS = (0, 3, 7, 10)


def splits(g: pd.DataFrame, scheme: str) -> list[tuple[set, set]]:
	"""Each split is (side 0 games, side 1 games); every game goes wholly to one side."""
	out = []
	if scheme == "random":
		rng = np.random.default_rng(7)
		for _ in range(6):
			pick = g.groupby("season").gid.transform(lambda s: rng.permutation(len(s)) % 2).to_numpy()
			out.append((set(g.gid[pick == 0]), set(g.gid[pick == 1])))
	elif scheme == "chrono":
		# first half / second half of the season's calendar, one shared cut date per season
		d = pd.to_datetime(g.date.astype(str), format="%Y%m%d")
		rank = d.groupby(g.season).rank(method="first") / g.groupby("season").gid.transform("size")
		pick = (rank > 0.5).astype(int).to_numpy()
		out.append((set(g.gid[pick == 0]), set(g.gid[pick == 1])))
	elif scheme.startswith("block"):
		k = int(scheme[5:])
		d = pd.to_datetime(g.date.astype(str), format="%Y%m%d")
		day = (d - d.groupby(g.season).transform("min")).dt.days
		for s in SHIFTS:
			pick = (((day + s) // k) % 2).to_numpy()
			out.append((set(g.gid[pick == 0]), set(g.gid[pick == 1])))
	else:
		raise ValueError(scheme)
	return out


def sched_from(b: assemble.Baselines, gids: set, c_b: float, c_p: float) -> None:
	"""Set bat.sched / pit.sched with each opponent's rate measured only in `gids`
	(excluding the opponent's games against the team being adjusted)."""
	bat, pit = b.bat, b.pit
	rates = {}
	for name, t, val, n in (("off", bat, "off_val", "pa"), ("def", pit, "def_val", "bf")):
		s = t[t.gid.isin(gids)]
		rates[name] = (s.groupby(["season", "team"])[[val, n]].sum(), s.groupby(["season", "team", "opp"])[[val, n]].sum())

	def opp_rate(t: pd.DataFrame, kind: str, val: str, n: str) -> np.ndarray:
		tot, pair = rates[kind]
		k_opp = pd.MultiIndex.from_arrays([t.season, t.opp])
		k_pair = pd.MultiIndex.from_arrays([t.season, t.opp, t.team])
		num = k_opp.map(tot[val]).to_numpy() - k_pair.map(pair[val]).fillna(0).to_numpy()
		den = k_opp.map(tot[n]).to_numpy() - k_pair.map(pair[n]).fillna(0).to_numpy()
		return np.nan_to_num(num / den)

	bat["sched"] = c_b * bat.pa * opp_rate(bat, "def", "def_val", "bf")
	pit["sched"] = c_p * pit.bf * opp_rate(pit, "off", "off_val", "pa")


def pt_table(b: assemble.Baselines, gids: set) -> tuple[pd.Series, pd.Series]:
	bat, pit = b.bat[b.bat.gid.isin(gids)], b.pit[b.pit.gid.isin(gids)]
	return bat.groupby(["season", "team", "player"]).pa.sum(), pit.groupby(["season", "team", "player"]).outs.sum()


def churn(pa: pd.Series, pb: pd.Series) -> pd.Series:
	"""Half the sum over a team's players of |share of the team's playing time in A - in B|."""
	x = pd.concat([pa.rename("a"), pb.rename("b")], axis=1).fillna(0.0)
	x["a"] /= x.a.groupby(level=["season", "team"]).transform("sum")
	x["b"] /= x.b.groupby(level=["season", "team"]).transform("sum")
	return 0.5 * (x.a - x.b).abs().groupby(level=["season", "team"]).sum()


def run(scheme: str, b: assemble.Baselines, comp: pd.DataFrame, c_b: float, c_p: float) -> None:
	t0 = time.time()
	sp = splits(b.g, scheme)
	n_season = b.g.groupby("season").size()
	season_of = b.g.set_index("gid").season
	prow, trow = [], []
	for r, halves in enumerate(sp):
		pts = [pt_table(b, h) for h in halves]
		for d in (0, 1):
			A, B = halves[d], halves[1 - d]
			sched_from(b, A, c_b, c_p)
			adjust.toggle(b, +1)
			built = {}
			for phi in {v[0] for v in SYSTEMS.values()}:
				built[phi] = assemble.build(b, A, phi=phi).set_index(["season", "team", "player"])
			adjust.toggle(b, -1)
			# build() scales replacement wins by the global share of games in A; correct each
			# season to its own share so replacement wins per PA / per out are the same everywhere.
			share_y = season_of[season_of.index.isin(A)].groupby(season_of[season_of.index.isin(A)]).size() / n_season
			fix = share_y / (len(A) / len(b.g))
			tA, tB = adjust.neutral_targets(b, comp, A), adjust.neutral_targets(b, comp, B)
			for part, ptA, ptB, rep in (("pos", pts[d][0], pts[1 - d][0], "rep_pos"), ("pit", pts[d][1], pts[1 - d][1], "rep_pit")):
				x = pd.concat([ptA.rename("pt_A"), ptB.rename("pt_B")], axis=1).fillna(0.0)
				base = built[None]
				c = base[rep].reindex(x.index).fillna(0.0)
				f = x.index.get_level_values("season").map(fix).to_numpy()
				x["rep_A"] = c * f
				for name, (phi, wp, wq) in SYSTEMS.items():
					col = wp if part == "pos" else wq
					x[name] = built[phi][col].reindex(x.index).fillna(0.0) + c * (f - 1)
				x = x.reset_index()
				x["part"], x["split"], x["dir"] = part, r, d
				prow.append(x)
			tt = pd.DataFrame({"T_A": tA.bsr_neutral, "T_B": tB.bsr_neutral, "raw_A": tA.bsr, "raw_B": tB.bsr, "g_A": tA.g, "g_B": tB.g})
			tt["churn_pa"] = churn(pts[d][0], pts[1 - d][0]).reindex(tt.index)
			tt["churn_outs"] = churn(pts[d][1], pts[1 - d][1]).reindex(tt.index)
			tt = tt.reset_index()
			tt["split"], tt["dir"] = r, d
			trow.append(tt)
			print(scheme, "split", r, "dir", d, f"{time.time() - t0:.0f}s", flush=True)
	P = pd.concat(prow, ignore_index=True)
	for c in ["pt_A", "pt_B", "rep_A", *SYSTEMS]:
		P[c] = P[c].astype("float32")
	P.to_parquet(OUT / f"players_{scheme}.parquet", index=False)
	pd.concat(trow, ignore_index=True).to_parquet(OUT / f"teams_{scheme}.parquet", index=False)


if __name__ == "__main__":
	OUT.mkdir(parents=True, exist_ok=True)
	schemes = sys.argv[1:] or ["random", "chrono", "block14", "block7", "block28"]
	base = assemble.Baselines()
	adjust.schedule_terms(base)  # adds opp / off_val / def_val and the training-fitted coefficients
	nz_b, nz_p = base.bat.x_sched != 0, base.pit.x_sched != 0
	cb = float((base.bat.sched[nz_b] / base.bat.x_sched[nz_b]).median())
	cp = float((base.pit.sched[nz_p] / base.pit.x_sched[nz_p]).median())
	print("schedule coefficients", round(cb, 4), round(cp, 4), flush=True)
	comp_all = targets.components(range(1998, 2026))
	for sc in schemes:
		run(sc, base, comp_all, cb, cp)
