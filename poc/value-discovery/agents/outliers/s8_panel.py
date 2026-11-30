"""Outliers step 8: the "biggest misses" panel, the share of each list's gap the named pieces explain,
and the deadline check on the one non-mechanical trait that survived the population test for Gap A
(WAR earned by players who also played elsewhere that season).

Deadline check: if teams that are unlucky early sell their players (selection), the movers' WAR goes
with a negative gap BEFORE the trade deadline and not after. If movers cost wins (a real effect), the
gap is after. Pre = games on or before 31 July, post = after. Gap per part = actual - credited, per 162.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s8_panel.py
Writes results/panel.csv, results/panel.json
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "war-v2"))
import v2  # noqa: E402

SCR, RES = HERE / "scratch", HERE / "results"
KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)


def boot_r(a, b, nb=1000):
	ok = np.isfinite(a) & np.isfinite(b)
	a, b = a[ok], b[ok]
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(nb))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	m = pd.read_parquet(SCR / "merged_est.parquet")
	L = pd.read_csv(RES / "lists.csv")
	nx = m[KEY + ["gapA", "gapE"]].copy()
	nx["season"] -= 1
	m = m.merge(nx, on=KEY, how="left", suffixes=("", "_next"))
	m.loc[m.season == 2019, ["gapA_next", "gapE_next"]] = np.nan
	rows = []
	for lst in L.list.unique():
		gap = lst.split("_")[0]
		for _, r in L[L.list == lst].iterrows():
			x = m[(m.season == r.season) & (m.team == r.team)].iloc[0]
			row = {"list": lst, "rank": r["rank"], "season": int(x.season), "team": x.team, "W-L": f"{int(x.wins)}-{int(round(x.g - x.wins))}", "credited": round(x.pred, 1), "actual": round(x.real, 1), "expected_N2x": round(x.N2x, 1),
				"gap": round(x[gap], 1), "one_run": f"{int(x.w_one)}-{int(x.g_one - x.w_one)}", "luck": round(x.L_luck, 1), "sequencing": round(x.L_seq, 1), "park_sched": round(x.L_ctx, 1), "gapE": round(x.gapE, 1),
				"est_pricing": round(x.EST, 1), "runner_leftover": round(x.O_adv, 1), "def_dp_mirror": round(x.D_dp, 1), "sched_shrink": round(x.sched_gap, 1), "unexplained_E": round(x.final_resid, 1), "next_gap": None if pd.isna(x[gap + "_next"]) else round(x[gap + "_next"], 1)}
			rows.append(row)
	P = pd.DataFrame(rows)
	P.to_csv(RES / "panel.csv", index=False)
	js = {}
	for lst in L.list.unique():
		k = P[P.list == lst]
		gap = lst.split("_")[0]
		if gap == "gapA":
			js[lst] = {"mean gap": round(k.gap.mean(), 2), "mean luck (actual - Pythagorean)": round(k.luck.mean(), 2), "mean sequencing": round(k.sequencing.mean(), 2), "mean park/schedule": round(k.park_sched.mean(), 2), "mean gapE": round(k.gapE.mean(), 2),
				"share luck": round(k.luck.mean() / k.gap.mean(), 2), "share luck + sequencing": round((k.luck.mean() + k.sequencing.mean()) / k.gap.mean(), 2), "mean next-season gap": round(k.next_gap.mean(), 2)}
		else:
			js[lst] = {"mean gap": round(k.gap.mean(), 2), "mean pricing (BaseRuns+ vs linear weights)": round(k.est_pricing.mean(), 2), "mean runner leftover": round(k.runner_leftover.mean(), 2), "mean defensive DP mirror": round(k.def_dp_mirror.mean(), 2),
				"mean schedule shrink": round(k.sched_shrink.mean(), 2), "mean unexplained (after the step-7 model)": round(k.unexplained_E.mean(), 2), "mean next-season gap": round(k.next_gap.mean(), 2)}
	# deadline check
	gw = pd.read_parquet(SCR / "team_game_war.parquet")
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet", columns=["gid", "team", "season", "date", "win"])
	gw = gw.merge(tg, on=["gid", "team", "season"])
	gw["post"] = (gw.date % 10000) > 731
	part = gw.groupby(KEY + ["post"]).agg(g=("win", "size"), w=("win", "sum"), war=("war", "sum")).reset_index()
	part["gap"] = (part.w - ((0.5 - v2.REP_WINPCT) * part.g + part.war)) * 162 / part.g
	pv = part.pivot_table(index=KEY, columns="post", values="gap")
	pv.columns = ["gap_pre", "gap_post"]
	mm = m[m.season != 2020].merge(pv.reset_index(), on=KEY)
	js["deadline check: corr(movers' WAR, gap before 1 Aug) and (after) [r, lo, hi], 810 team-seasons"] = [boot_r(mm.movers_war.to_numpy(float), mm.gap_pre.to_numpy()), boot_r(mm.movers_war.to_numpy(float), mm.gap_post.to_numpy())]
	js["same with team quality partialled out (residuals of each on quality)"] = []
	for c in ("gap_pre", "gap_post"):
		X = np.column_stack([np.ones(len(mm)), mm.quality])
		ok = mm.movers_war.notna().to_numpy()
		ra = mm[c].to_numpy() - X @ np.linalg.lstsq(X, mm[c].to_numpy(), rcond=None)[0]
		rb = mm.movers_war.fillna(0).to_numpy() - X @ np.linalg.lstsq(X, mm.movers_war.fillna(0).to_numpy(), rcond=None)[0]
		js["same with team quality partialled out (residuals of each on quality)"].append(boot_r(rb[ok], ra[ok]))
	(RES / "panel.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(P[P["rank"] <= 6].to_string(index=False))
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
