"""Manager decision measures per team-game, 1999-2025, from play-by-play only.

Reused (not rebuilt): game-ledger's ex-ante decision grades (bunt, intentional walk, steal attempt, pinch hitter, starter left
in a 3rd+ time through the order; gains in runs against the default choice, player quality from the prior season) and its
reliever appearances (leverage at entry, prior-season quality).  New here:
  platoon (batting)  PA with the platoon advantage (switch hitters always have it), with the pieces needed for the baseline
                     "what the same hitters and the same opposing pitcher mix give if lined up independently"
  platoon (relief)   relievers' same-hand PA minus the league rate for relievers of that hand that season
  lineup order       plate appearances handed to better hitters: sum over slots of (league PA per game in that slot) x
                     (hitter's prior-season runs per PA), minus the same nine in random order; and the best ordering's gain
  defensive subs     position players whose first appearance in the game is in the field in the 7th or later (with a lead)
  starters           the nine who started (long table, for rest-day rates)
Outputs: scratch/game_dec.parquet (one row per team-game), scratch/starters.parquet, scratch/platoon_value.json
Run from the worktree root: python3 poc/value-discovery/agents/manager/dec.py
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
	os.environ.setdefault(_v, "1")  # one core: the machine is shared
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
AG = HERE.parent
GL = AG / "game-ledger"
sys.path.insert(0, str(GL))
from priors import quality_maps  # noqa: E402  (game-ledger's prior-season quality, reused)

EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "bathand", "pithand", "pa", "ev0", "dre", "score_v", "score_h"] + [f"f{i}" for i in range(2, 10)]
TRAIN = range(1999, 2015)
YEARS = range(1999, 2026)


def one_year(y: int, B: pd.DataFrame, P: pd.DataFrame, slot_w: np.ndarray | None):
	d = pd.read_parquet(EV / f"{y}.parquet", columns=COLS).reset_index(drop=True)
	d["i"] = np.arange(len(d))
	pa = d[d.pa == 1].copy()
	pa["lw"] = pa.ev0.map(pa.groupby("ev0").dre.mean())
	bq, pq, cm = quality_maps(y, B, P)
	# ---------- platoon, batting side
	bh, ph = pa.bathand.to_numpy(), pa.pithand.to_numpy()
	pa["adv"] = ((bh == "B") | ((bh == "L") & (ph == "R")) | ((bh == "R") & (ph == "L"))).astype(int)
	for k in "LRB":
		pa["b" + k] = (bh == k).astype(int)
	pa["vL"], pa["vR"] = (ph == "L").astype(int), (ph == "R").astype(int)
	bat = pa.groupby(["gid", "batteam"])[["pa", "adv", "bL", "bR", "bB", "vL", "vR"]].sum().rename(columns={"pa": "n_pa"})
	# value of the advantage: within-hitter difference in linear-weight runs per PA (non-switch hitters)
	ns = pa[pa.bathand != "B"]
	hv = ns.groupby(["batter", "adv"]).lw.agg(["sum", "count"]).unstack(fill_value=0.0)
	n1, n0 = hv[("count", 1)], hv[("count", 0)]
	ok = (n1 > 0) & (n0 > 0)
	wgt = (n1 * n0 / (n1 + n0))[ok]
	diff = (hv[("sum", 1)] / n1 - hv[("sum", 0)] / n0)[ok]
	plat = (float((wgt * diff).sum()), float(wgt.sum()))
	# ---------- platoon, relievers
	first_p = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
	pa["rel"] = (pa.pitcher != first_p[pa.index]).astype(int)
	pa["same"] = ((bh == ph)).astype(int)  # switch hitters never bat same-handed
	r = pa[pa.rel == 1]
	lg_same = r.groupby("pithand").same.mean()
	r = r.assign(same_x=r.same - r.pithand.map(lg_same))
	rel = r.groupby(["gid", "pitteam"]).agg(rel_pa=("pa", "sum"), rel_same_x=("same_x", "sum"))
	sp_bf = pa[pa.rel == 0].groupby(["gid", "pitteam"]).pa.sum().rename("sp_bf")
	# ---------- lineup order
	st = pa.groupby(["gid", "batteam", "lp"]).agg(batter=("batter", "first"), bat_f=("bat_f", "first")).reset_index()
	st["q"] = st.batter.map(bq)
	st["q"] = st.q.fillna(st.bat_f.eq(1).map({True: cm["bm_pit"], False: cm["bm_pos"]}))
	if slot_w is None:
		return None, None, plat, pa.groupby("lp").size().reindex(range(1, 10)).to_numpy(), pa.groupby(["gid", "batteam"]).ngroups
	Q = st.pivot(index=["gid", "batteam"], columns="lp", values="q").reindex(columns=range(1, 10))
	Q = Q.apply(lambda c: c.fillna(Q.mean(axis=1)))
	q = Q.to_numpy()
	act = (q * slot_w).sum(1)
	rnd = q.mean(1) * slot_w.sum()
	best = (-np.sort(-q, axis=1) * slot_w).sum(1)
	lu = pd.DataFrame({"lu_gain": act - rnd, "lu_best": best - rnd, "lu_q": q.mean(1)}, index=Q.index)
	# ---------- defensive substitutions: first appearance in the field, 7th inning or later
	fb = pa.groupby(["gid", "batteam", "batter"]).i.min().rename("ib").rename_axis(["gid", "team", "player"])
	fl = d.melt(id_vars=["gid", "pitteam", "i", "inning", "top_bot", "score_v", "score_h"], value_vars=[f"f{k}" for k in range(2, 10)], value_name="player").dropna(subset=["player"])
	fl = fl.sort_values("i").drop_duplicates(["gid", "pitteam", "player"]).rename(columns={"pitteam": "team", "i": "if_"})
	fl = fl.join(fb, on=["gid", "team", "player"])
	# top_bot 0 = top: the home team is in the field
	lead = np.where(fl.top_bot == 0, fl.score_h - fl.score_v, fl.score_v - fl.score_h)
	sub = fl[(fl.inning >= 7) & (fl.ib.isna() | (fl.ib > fl.if_))].assign(lead=lead[(fl.inning >= 7) & (fl.ib.isna() | (fl.ib > fl.if_))] > 0)
	ds = sub.groupby(["gid", "team"]).agg(dsub=("player", "size"), dsub_lead=("lead", "sum"))
	# ---------- assemble
	bat.index.names = lu.index.names = ["gid", "team"]
	rel.index.names = ["gid", "team"]
	sp_bf.index.names = ["gid", "team"]
	G = bat.join(lu).join(rel).join(sp_bf).join(ds)
	G[["dsub", "dsub_lead", "rel_pa", "rel_same_x"]] = G[["dsub", "dsub_lead", "rel_pa", "rel_same_x"]].fillna(0.0)
	G["season"] = y
	st = st.rename(columns={"batteam": "team"})[["gid", "team", "lp", "batter", "bat_f"]]
	st["season"] = y
	return G.reset_index(), st, plat, None, None


def main() -> None:
	B = pd.read_parquet(GL / "scratch" / "bat_prior.parquet")
	P = pd.read_parquet(GL / "scratch" / "pit_prior.parquet")
	# pass 1 (fit seasons only): league PA per game by lineup slot, and the value of the platoon advantage
	cnt, ng, pv = np.zeros(9), 0, np.zeros(2)
	for y in TRAIN:
		_, _, plat, c, n = one_year(y, B, P, None)
		cnt += c
		ng += n
		pv += plat
	slot_w = cnt / ng
	plat_val = pv[0] / pv[1]
	print("PA per game by slot:", slot_w.round(3), " platoon advantage, runs per PA:", round(plat_val, 4), flush=True)
	GS, ST = [], []
	for y in YEARS:
		G, st, _, _, _ = one_year(y, B, P, slot_w)
		GS.append(G)
		ST.append(st)
		print(y, len(G), flush=True)
	G = pd.concat(GS, ignore_index=True)
	pd.concat(ST, ignore_index=True).to_parquet(SCR / "starters.parquet", index=False)
	del GS, ST
	# game-ledger's graded decisions
	D = pd.read_parquet(GL / "scratch" / "decisions.parquet", columns=["gid", "team", "kind", "gain"])
	D["kind"] = D.kind.replace({"ph_for_regular": "ph", "ph_for_weak": "ph"})
	dg = D.groupby(["gid", "team", "kind"]).gain.agg(["sum", "size"]).unstack(fill_value=0.0)
	dg.columns = [("g_" if a == "sum" else "n_") + k for a, k in dg.columns]
	G = G.merge(dg.reset_index(), on=["gid", "team"], how="left")
	G[list(dg.columns)] = G[list(dg.columns)].fillna(0.0)
	# bullpen leverage matching: (leverage at entry - 1) x BF x (team-season mean quality - his quality); prior-season quality, lower = better
	A = pd.read_parquet(GL / "scratch" / "bullpen_apps.parquet", columns=["gid", "pitteam", "season", "li", "bf", "q"]).rename(columns={"pitteam": "team"})
	A["qbar"] = A.groupby(["season", "team"]).q.transform("mean")
	A["pen_align"] = (A.li - 1) * A.bf * (A.qbar - A.q)
	A["pen_li"] = A.li * A.bf
	ag = A.groupby(["gid", "team"])[["pen_align", "pen_li", "bf"]].sum().rename(columns={"bf": "pen_bf"})
	G = G.merge(ag.reset_index(), on=["gid", "team"], how="left")
	G[["pen_align", "pen_li", "pen_bf"]] = G[["pen_align", "pen_li", "pen_bf"]].fillna(0.0)
	G.to_parquet(SCR / "game_dec.parquet", index=False)
	json.dump({"slot_pa_per_game": slot_w.tolist(), "platoon_runs_per_pa": plat_val, "fit": "1999-2014"}, open(SCR / "platoon_value.json", "w"))
	print(G.shape, G.columns.tolist())


if __name__ == "__main__":
	main()
