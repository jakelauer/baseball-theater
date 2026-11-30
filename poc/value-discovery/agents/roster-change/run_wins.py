"""R1 (across seasons) and R2 (across the trade deadline) for every attribution variant, in wins.

Run from the worktree root after build_tables.py:
  python3 poc/value-discovery/agents/roster-change/run_wins.py [R1] [R2]

Level design (the clean one). Team result in the destination games, per 162, regressed on
  stayers' piece, arrivals' piece, and playing-time controls (PA and outs of arrivals and of no-prior players).
The controls matter: who gets playing time is itself news about who is good, so without them even a
"WAR" that gives every player his old team's average looks informative. With them, the arrivals' piece
must say WHICH arrivals were good, from games played for other teams.

Change design (the assignment's wording). Change in the team's result regressed on stayers' playing-time
change, arrivals minus departures, and the same controls. Departures' and stayers' rates were earned in
the very games that make up last season's result, so only the level design is free of shared arithmetic.

Ballasts are chosen on destination seasons <= 2014; every slope, partial R-squared and error is from the
held-out seasons (2015-2025 without 2020; R1 also drops 2021, whose rates would come from the 60-game
2020 season) unless a column says "all". Intervals: 95% bootstrap over team-seasons, the same resampled
team-seasons for every variant, so differences are paired.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from lib import REF, RES, TRAIN_END, VARIANTS, boot_idx, choose_k, demean, fmt, load, ols, pieces, reg_stats

TARGETS = {"w_neutral": "neutral BaseRuns expected wins (primary)", "w_raw": "raw BaseRuns expected wins", "w_nreal": "neutral PythagenPat on real runs"}
SMEAR = "NEGATIVE CONTROL: team smear"


def setup(design: str, cols: dict[str, str], min_arr: float = 0.0):
	if design == "R1":
		ps, tg = load("full")
		src, dst = ps.assign(skey=ps.season + 1), ps.assign(skey=ps.season)
		src, dst = src[src.skey <= 2025], dst[dst.skey >= 1999]
		t_dst = tg[tg.season >= 1999].assign(skey=lambda d: d.season).set_index(["skey", "fr"]).sort_index()
		t_src = tg.assign(skey=tg.season + 1).set_index(["skey", "fr"]).reindex(t_dst.index)
		drop = (2020, 2021)
	else:
		(pre, tpre), (post, tpost) = load("pre"), load("post")
		src, dst = pre.assign(skey=pre.season), post.assign(skey=post.season)
		t_dst = tpost.assign(skey=tpost.season).set_index(["skey", "fr"]).sort_index()
		t_src = tpre.assign(skey=tpre.season).set_index(["skey", "fr"]).reindex(t_dst.index)
		drop = (2020,)
	P = pieces(src, dst, t_src.g, t_dst.g, cols, min_arr)
	y = t_dst.index.get_level_values(0).to_numpy()
	train = y <= TRAIN_END
	test = (y > TRAIN_END) & ~np.isin(y, drop)
	return P, t_src, t_dst, train, test


def boot(X: np.ndarray, y: np.ndarray, idx: np.ndarray, j: int) -> tuple[np.ndarray, float, np.ndarray]:
	"""Point coefficients, partial R2 of column j, and bootstrap draws [coefficients..., partial R2]."""
	b, r2 = reg_stats(X, y, j)
	draws = np.array([np.r_[(r := reg_stats(X[i], y[i], j))[0], r[1]] for i in idx])
	return b, r2, draws


def run(design: str, min_arr: float = 0.0, tag: str = "") -> tuple[dict, dict]:
	cols = {}
	for cp, cq in VARIANTS.values():
		cols[cp], cols[cq] = "pa", "outs"
		if not cp.startswith(("smear", "mix")):
			cols |= {cp + "_tm": "pa", cp + "_own": "pa", cq + "_tm": "outs", cq + "_own": "outs"}
	P, t_src, t_dst, train, test = setup(design, cols, min_arr)
	allrows = train | test
	pt = demean(P["pt"])
	C_lvl = pt[["arr_pa", "arr_outs", "nop_pa", "nop_outs"]].to_numpy()
	C_chg = pt[["arr_pa", "arr_outs", "dep_pa", "dep_outs", "nop_pa", "nop_outs"]].to_numpy()
	res = {"design": design, "min source PA+BF for an arrival": min_arr, "team-seasons": {"train": int(train.sum()), "test": int(test.sum())},
		"mean share of destination playing time, held-out": P["n"][test].mean().round(3).to_dict()}
	idx_t, idx_a = boot_idx(int(test.sum()), 11), boot_idx(int(allrows.sum()), 12)
	y_k = demean(t_dst["w_neutral"])  # ballasts are chosen against the primary target only
	ks = {}
	for name, (cp, cq) in VARIANTS.items():
		ks[name] = ks[REF] if name.startswith("control:") else (choose_k(P, cp, y_k, train), choose_k(P, cq, y_k, train))
	L = lambda cp, cq, k: demean(P["L"][(cp, k[0])] + P["L"][(cq, k[1])])
	Pv = lambda cp, cq, k: demean(P["P"][(cp, k[0])] + P["P"][(cq, k[1])])
	A = lambda x: np.column_stack([np.ones(len(x)), x])
	tables = {}
	for target in TARGETS:
		Y, dY = demean(t_dst[target]).to_numpy(), demean(t_dst[target] - t_src[target]).to_numpy()
		keep, rows = {}, []
		for name, (cp, cq) in VARIANTS.items():
			l, p = L(cp, cq, ks[name]), Pv(cp, cq, ks[name])
			X = np.column_stack([l.stay, l.arr, C_lvl])
			b, r2, d = boot(X[test], Y[test], idx_t, 1)
			ba, _, da = boot(X[allrows], Y[allrows], idx_a, 1)
			X0 = np.column_stack([l.stay, l.arr, pt[["nop_pa", "nop_outs"]].to_numpy()])  # no playing-time control for arrivals
			b0, r20, d0 = boot(X0[test], Y[test], idx_t, 1)
			# out of sample: coefficients from training seasons, error on held-out seasons, with and without the arrivals piece
			e_full = (Y[test] - A(X[test]) @ ols(A(X[train]), Y[train])) ** 2
			Xr = np.delete(X, 1, axis=1)
			e_red = (Y[test] - A(Xr[test]) @ ols(A(Xr[train]), Y[train])) ** 2
			XC = np.column_stack([l.stay - p.stay, l.arr - p.dep, C_chg])
			bc, r2c, dc = boot(XC[test], dY[test], idx_t, 1)
			XS = np.column_stack([l.stay - p.stay, l.arr, -p.dep, C_chg])
			bs_, _, ds = boot(XS[test], dY[test], idx_t, 1)
			keep[name] = {"X": X, "b": b, "r2": r2, "d": d, "e": e_full, "bc": bc, "r2c": r2c, "dc": dc}
			row = {"variant": name, "k_pos": ks[name][0], "k_pit": ks[name][1],
				"sd_arrivals_piece": round(float(X[test][:, 1].std()), 2), "sd_stayers_piece": round(float(X[test][:, 0].std()), 2),
				"slope_stayers": fmt(b[0], d[:, 0]), "slope_arrivals": fmt(b[1], d[:, 1]), "arrivals_minus_stayers": fmt(b[1] - b[0], d[:, 1] - d[:, 0]),
				"partial_r2_arrivals": fmt(r2, d[:, -1], 3),
				"all__slope_stayers": fmt(ba[0], da[:, 0]), "all__slope_arrivals": fmt(ba[1], da[:, 1]), "all__arrivals_minus_stayers": fmt(ba[1] - ba[0], da[:, 1] - da[:, 0]),
				"nocontrol__slope_arrivals": fmt(b0[1], d0[:, 1]), "nocontrol__partial_r2_arrivals": fmt(r20, d0[:, -1], 3),
				"oos_rmse": round(float(np.sqrt(e_full.mean())), 2), "oos_rmse_drop_arrivals_piece": round(float(np.sqrt(e_red.mean())), 2),
				"oos_gain_from_arrivals_piece": fmt(float(np.sqrt(e_red.mean()) - np.sqrt(e_full.mean())), np.sqrt(e_red[idx_t].mean(axis=1)) - np.sqrt(e_full[idx_t].mean(axis=1)), 3),
				"chg__sd_arr_minus_dep_piece": round(float(XC[test][:, 1].std()), 2),
				"chg__slope_stayers_pt": fmt(bc[0], dc[:, 0]), "chg__slope_arr_minus_dep": fmt(bc[1], dc[:, 1]), "chg__partial_r2_arr_minus_dep": fmt(r2c, dc[:, -1], 3),
				"chg__slope_arrivals_alone": fmt(bs_[1], ds[:, 1]), "chg__slope_departures_alone": fmt(bs_[2], ds[:, 2])}
			# the part of an arrival's credit he shared with his old teammates, against the part that was his alone
			if not cp.startswith(("smear", "mix")):
				tm, own = L(cp + "_tm", cq + "_tm", ks[name]), L(cp + "_own", cq + "_own", ks[name])
				XT = np.column_stack([l.stay, tm.arr, own.arr, C_lvl])
				for lab, sel, idx in (("", test, idx_t), ("all__", allrows, idx_a)):
					bt, _, dt = boot(XT[sel], Y[sel], idx, 1)
					row[lab + "slope_arr_shared_with_old_team"] = fmt(bt[1], dt[:, 1])
					row[lab + "slope_arr_own"] = fmt(bt[2], dt[:, 2])
					row[lab + "shared_minus_own"] = fmt(bt[1] - bt[2], dt[:, 1] - dt[:, 2])
				row["sd_arr_shared_piece"], row["sd_arr_own_piece"] = round(float(XT[test][:, 1].std()), 2), round(float(XT[test][:, 2].std()), 2)
			rows.append(row)
		ref = keep[REF]
		rm = lambda e: np.sqrt(e[idx_t].mean(axis=1))
		for row in rows:
			n = row["variant"]
			if n == REF:
				continue
			o = keep[n]
			row["partial_r2_minus_ref"] = fmt(o["r2"] - ref["r2"], o["d"][:, -1] - ref["d"][:, -1], 3)
			row["oos_rmse_minus_ref"] = fmt(float(np.sqrt(o["e"].mean()) - np.sqrt(ref["e"].mean())), rm(o["e"]) - rm(ref["e"]), 3)
			row["chg__partial_r2_minus_ref"] = fmt(o["r2c"] - ref["r2c"], o["dc"][:, -1] - ref["dc"][:, -1], 3)
			# encompassing, both versions at the reference ballasts: y ~ ref pieces + (this variant's arrivals piece - ref's).
			# 0 = the reference's credit for arrivals is right, 1 = this variant's is.
			cp, cq = VARIANTS[n]
			alt = L(cp, cq, ks[REF])
			rl = L(*VARIANTS[REF], ks[REF])
			Z = np.column_stack([ref["X"], alt.arr - rl.arr, alt.stay - rl.stay])
			j = ref["X"].shape[1]
			for lab, sel, idx in (("test", test, idx_t), ("all", allrows, idx_a)):
				bz, _, dz = boot(Z[sel], Y[sel], idx, j)
				row[f"encompass_arrivals_{lab}"] = fmt(bz[j], dz[:, j])
			row["sd_arrivals_difference"] = round(float(Z[test][:, j].std()), 2)
		tab = pd.DataFrame(rows)
		tab.to_csv(RES / f"{design.lower()}{tag}__{target}.csv", index=False)
		tables[target] = tab
		# plain-language numbers for the reference version
		l, p = L(*VARIANTS[REF], ks[REF]), Pv(*VARIANTS[REF], ks[REF])
		swap = (l.arr - p.dep).to_numpy()  # players who came, minus players who left, each at his measured rate
		tot = (l.stay - p.stay).to_numpy() + swap
		out = {"sd of the actual change in the target, wins per 162": round(float(dY[test].std()), 2)}
		for lab, x in (("whole predicted change (stayers' playing time + arrivals - departures)", tot), ("arrivals minus departures only", swap)):
			Xp = np.column_stack([x, pt[["nop_pa", "nop_outs"]].to_numpy()])
			b_tr = ols(A(Xp[train]), dY[train])
			pred = A(Xp[test]) @ b_tr
			out[lab] = {"sd of the piece, wins": round(float(x[test].std()), 2),
				"slope, held-out seasons": round(float(ols(A(Xp[test]), dY[test])[1]), 2), "slope, training seasons": round(float(b_tr[1]), 2),
				"correlation with the actual change, held-out": round(float(np.corrcoef(x[test], dY[test])[0, 1]), 3),
				"typical error of the training-fitted prediction, held-out (RMSE, wins)": round(float(np.sqrt(((dY[test] - pred) ** 2).mean())), 2)}
		res.setdefault("plain", {})[target] = out
	res["ballasts"] = {n: list(map(int, v)) for n, v in ks.items()}
	(RES / f"{design.lower()}{tag}__summary.json").write_text(json.dumps(res, indent="\t") + "\n")
	return tables, res


if __name__ == "__main__":
	RES.mkdir(exist_ok=True)
	for design, m, tag in [("R1", 0.0, ""), ("R2", 0.0, ""), ("R2", 100.0, "_min100")]:
		if len(sys.argv) > 1 and design not in sys.argv[1:]:
			continue
		tables, res = run(design, m, tag)
		print("=" * 20, design, tag, json.dumps({k: v for k, v in res.items() if k != "ballasts"}, indent=1), flush=True)
