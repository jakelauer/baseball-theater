"""R3: offence and defence separately, component by component, and position players against pitchers.

Run from the worktree root after build_tables.py:
  python3 poc/value-discovery/agents/roster-change/run_sides.py [R1] [R2]

Everything is in runs per 162 team games. The team's neutral BaseRuns runs scored (offence) or runs saved
(defence: minus runs allowed) in the destination games is regressed on stayers' and arrivals' pieces of
each credit component, with playing-time controls. A coefficient near 1 on an ARRIVALS' component means
a run of that credit, earned with another club, showed up as about a run for the new club. A component
that scores well for stayers and poorly for arrivals is credit that belonged to the old club, not the player.

Components
  offence   r_bat      batting events at average value (plus double plays)
            r_br       baserunning: extra bases taken, steals, advances on errors
            r_batctx   what the base-out situation (RE24) adds to the batter's credit
            r_ballgap  the credit that moves from runners to the batter if the batter keeps the whole play
  pitchers  p_nonbip   strikeouts, walks, hit batters, homers, wild pitches, ball-in-play type
            p_own      his own ball-in-play results relative to his team's rate
            p_team     his team's ball-in-play result rate x his balls in play (pitchers keep 1 - phi of this)
  fielders  f_tz       his own plays-made rating (fielders get phi of this)
            f_slack    the rest of the team's ball-in-play result, shared out by playing time (fielders get phi of this)
            f_cat      catcher: steals, passed balls
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from lib import RES, RUN_COMPS, VARIANTS, boot_idx, choose_k, demean, fmt, pieces
from run_wins import boot, setup

OFF = ["r_bat", "r_br", "r_batctx", "r_ballgap"]
DEF = ["p_nonbip", "p_own", "p_team", "f_tz", "f_slack", "f_cat"]
ROLE = ["ours: sequencing-neutral (phi 0.465)", "ours: context (RE24)", "FanGraphs-design replica", "B-R-design replica",
	"seq, phi = 0 (pitchers keep the pot; fielders get nothing)", "seq, phi = 1 (fielders get the whole pot)", "seq, full plays-made fielding", "NEGATIVE CONTROL: team smear"]


def run(design: str) -> pd.DataFrame:
	cols = dict(RUN_COMPS)
	for n in ROLE:
		cols[VARIANTS[n][0]], cols[VARIANTS[n][1]] = "pa", "outs"
	P, t_src, t_dst, train, test = setup(design, cols)
	allrows = train | test
	pt = demean(P["pt"])
	C = pt[["arr_pa", "arr_outs", "nop_pa", "nop_outs"]].to_numpy()
	idx_t, idx_a = boot_idx(int(test.sum()), 21), boot_idx(int(allrows.sum()), 22)
	rows = []
	for side, comps, ytrain, targets in (("offence", OFF, "y_off", ("y_off", "y_off_real", "y_off_raw")), ("defence", DEF, "y_def", ("y_def", "y_def_real", "y_def_raw"))):
		yk = demean(t_dst[ytrain])
		ks = {c: choose_k(P, c, yk, train) for c in comps}
		Ls = {c: demean(P["L"][(c, ks[c])]) for c in comps}
		X = np.column_stack([Ls[c].stay for c in comps] + [Ls[c].arr for c in comps] + [C])
		n = len(comps)
		for target in targets:
			Y = demean(t_dst[target]).to_numpy()
			b, _, d = boot(X[test], Y[test], idx_t, 0)
			ba, _, da = boot(X[allrows], Y[allrows], idx_a, 0)
			for i, c in enumerate(comps):
				rows.append({"design": design, "side": side, "target": target, "component": c, "ballast": ks[c],
					"sd_stayers_piece_runs": round(float(X[test][:, i].std()), 1), "sd_arrivals_piece_runs": round(float(X[test][:, n + i].std()), 1),
					"test__stayers": fmt(b[i], d[:, i]), "test__arrivals": fmt(b[n + i], d[:, n + i]), "test__arrivals_minus_stayers": fmt(b[n + i] - b[i], d[:, n + i] - d[:, i]),
					"all__stayers": fmt(ba[i], da[:, i]), "all__arrivals": fmt(ba[n + i], da[:, n + i]), "all__arrivals_minus_stayers": fmt(ba[n + i] - ba[i], da[:, n + i] - da[:, i])})
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / f"r3_{design.lower()}__components.csv", index=False)
	# by role, in wins: position players' credit and pitchers' credit as separate pieces
	rows = []
	yk = demean(t_dst["w_neutral"])
	for name in ROLE:
		cp, cq = VARIANTS[name]
		kp, kq = choose_k(P, cp, yk, train), choose_k(P, cq, yk, train)
		lp, lq = demean(P["L"][(cp, kp)]), demean(P["L"][(cq, kq)])
		X = np.column_stack([lp.stay, lq.stay, lp.arr, lq.arr, C])
		for target in ("w_neutral", "w_nreal"):
			Y = demean(t_dst[target]).to_numpy()
			row = {"design": design, "target": target, "variant": name, "k_pos": kp, "k_pit": kq, "sd_arr_pos": round(float(X[test][:, 2].std()), 2), "sd_arr_pit": round(float(X[test][:, 3].std()), 2)}
			for lab, sel, idx in (("test", test, idx_t), ("all", allrows, idx_a)):
				b, _, d = boot(X[sel], Y[sel], idx, 2)
				_, r2q, dq = boot(X[sel], Y[sel], idx, 3)
				row |= {f"{lab}__stay_pos": fmt(b[0], d[:, 0]), f"{lab}__arr_pos": fmt(b[2], d[:, 2]), f"{lab}__stay_pit": fmt(b[1], d[:, 1]), f"{lab}__arr_pit": fmt(b[3], d[:, 3]),
					f"{lab}__partial_r2_arr_pos": fmt(_ if False else reg(X[sel], Y[sel], 2), d[:, -1], 3), f"{lab}__partial_r2_arr_pit": fmt(r2q, dq[:, -1], 3)}
			rows.append(row)
	role = pd.DataFrame(rows)
	role.to_csv(RES / f"r3_{design.lower()}__roles.csv", index=False)
	return tab, role


def reg(X: np.ndarray, y: np.ndarray, j: int) -> float:
	from lib import reg_stats
	return reg_stats(X, y, j)[1]


if __name__ == "__main__":
	pd.set_option("display.width", 330); pd.set_option("display.max_colwidth", 44); pd.set_option("display.max_columns", 40)
	for design in ("R1", "R2"):
		if len(sys.argv) > 1 and design not in sys.argv[1:]:
			continue
		tab, role = run(design)
		print(tab.to_string(index=False)); print(role.T.to_string(), flush=True)
