"""R1 (across seasons) and R2 (across the trade deadline) for every attribution variant, in wins.

Run from the worktree root after build_tables.py:
  python3 poc/value-discovery/agents/roster-change/run_wins.py

Ballasts are chosen on destination seasons <= 2014; every slope, partial R-squared and error in the
tables is from the held-out seasons (2015-2025 without 2020; R1 also drops 2021, whose rates would come
from the 60-game 2020 season) unless a column says "all seasons". Intervals: 95% bootstrap over team-seasons,
the same resampled team-seasons for every variant so differences are paired.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from lib import GRID, REF, RES, TRAIN_END, VARIANTS, boot_idx, choose_k, ci, demean, fmt, load, ols, pieces, reg_stats

TARGETS = {"w_neutral": "neutral BaseRuns expected wins (primary)", "w_raw": "raw BaseRuns expected wins", "w_nreal": "neutral PythagenPat on real runs"}


def setup(design: str, min_arr: float = 0.0):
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
	cols = {c: "pa" for c, _ in VARIANTS.values()} | {c: "outs" for _, c in VARIANTS.values()}
	P = pieces(src, dst, t_src.g, t_dst.g, cols, min_arr)
	y = t_dst.index.get_level_values(0).to_numpy()
	train = y <= TRAIN_END
	test = (y > TRAIN_END) & ~np.isin(y, drop)
	return P, t_src, t_dst, train, test


def run(design: str, min_arr: float = 0.0, tag: str = "") -> dict:
	P, t_src, t_dst, train, test = setup(design, min_arr)
	allrows = train | test
	nop = demean(P["nop"]).to_numpy()
	res = {"design": design, "min source PA+BF for an arrival": min_arr, "team-seasons": {"train": int(train.sum()), "test": int(test.sum())},
		"mean share of destination playing time": P["n"][test].mean().round(3).to_dict()}
	idx_t, idx_a = boot_idx(int(test.sum()), 11), boot_idx(int(allrows.sum()), 12)
	tables = {}
	for target, tlabel in TARGETS.items():
		Y = demean(t_dst[target])
		dY = demean(t_dst[target] - t_src[target])
		ks, X, XC = {}, {}, {}
		for name, (cp, cq) in VARIANTS.items():
			# ballast chosen on the primary target only, then reused for the sensitivity targets
			kp, kq = (choose_k(P, cp, demean(t_dst["w_neutral"]), train), choose_k(P, cq, demean(t_dst["w_neutral"]), train))
			if name.startswith("control:"):
				kp, kq = ks[REF]
			ks[name] = (kp, kq)
			L = demean(P["L"][(cp, kp)] + P["L"][(cq, kq)])
			Pr = demean(P["P"][(cp, kp)] + P["P"][(cq, kq)])
			X[name] = np.column_stack([L.stay, L.arr, nop])  # levels: stay, arr, nop_pa, nop_outs
			XC[name] = np.column_stack([L.stay - Pr.stay, L.arr, -Pr.dep, nop])  # changes: stayers' PT change, arrivals, departures
		y_t, y_a, dy_t = Y.to_numpy()[test], Y.to_numpy()[allrows], dY.to_numpy()[test]
		boots, rows = {}, []
		for name in VARIANTS:
			x_t, x_a, x_tr = X[name][test], X[name][allrows], X[name][train]
			b, pr2 = reg_stats(x_t, y_t, 1)
			bs = np.array([np.r_[(r := reg_stats(x_t[i], y_t[i], 1))[0][:2], r[1]] for i in idx_t])
			ba = reg_stats(x_a, y_a, 1)[0]
			bsa = np.array([reg_stats(x_a[i], y_a[i], 1)[0][:2] for i in idx_a])
			# out of sample: coefficients from training seasons, error on held-out seasons, with and without the arrivals piece
			A = lambda x: np.column_stack([np.ones(len(x)), x])
			e_full = (y_t - A(x_t) @ ols(A(x_tr), Y.to_numpy()[train])) ** 2
			x0 = lambda x: np.delete(x, 1, axis=1)
			e_red = (y_t - A(x0(x_t)) @ ols(A(x0(x_tr)), Y.to_numpy()[train])) ** 2
			# change design
			c_t = XC[name][test]
			cm = np.column_stack([c_t[:, 0], c_t[:, 1] + c_t[:, 2], c_t[:, 3:]])  # arrivals minus departures as one piece
			bc, pr2c = reg_stats(cm, dy_t, 1)
			bsc = np.array([np.r_[(r := reg_stats(cm[i], dy_t[i], 1))[0][:2], r[1]] for i in idx_t])
			bsep = reg_stats(c_t, dy_t, 1)[0]
			bssep = np.array([reg_stats(c_t[i], dy_t[i], 1)[0][:3] for i in idx_t])
			boots[name] = {"b": bs, "ba": bsa, "e_full": e_full, "e_red": e_red, "bc": bsc, "pt": (b, pr2, ba, bc, pr2c)}
			rows.append({"variant": name, "k_pos": ks[name][0], "k_pit": ks[name][1],
				"sd_arrivals_piece_wins": round(float(x_t[:, 1].std()), 2), "sd_stayers_piece_wins": round(float(x_t[:, 0].std()), 2),
				"slope_stayers": fmt(b[0], bs[:, 0]), "slope_arrivals": fmt(b[1], bs[:, 1]),
				"arrivals_minus_stayers_slope": fmt(b[1] - b[0], bs[:, 1] - bs[:, 0]),
				"partial_r2_arrivals": fmt(pr2, bs[:, 2], 3),
				"slope_arrivals_all_seasons": fmt(ba[1], bsa[:, 1]), "slope_stayers_all_seasons": fmt(ba[0], bsa[:, 0]),
				"oos_rmse": round(float(np.sqrt(e_full.mean())), 2), "oos_rmse_without_arrivals_piece": round(float(np.sqrt(e_red.mean())), 2),
				"change_slope_stayers_pt": fmt(bc[0], bsc[:, 0]), "change_slope_arr_minus_dep": fmt(bc[1], bsc[:, 1]), "change_partial_r2_arr_minus_dep": fmt(pr2c, bsc[:, 2], 3),
				"change_slope_arrivals_alone": fmt(bsep[1], bssep[:, 1]), "change_slope_departures_alone": fmt(bsep[2], bssep[:, 2]),
				"sd_arr_minus_dep_piece_wins": round(float(cm[:, 1].std()), 2)})
		# paired differences against the reference version, and the encompassing test
		ref = boots[REF]
		rmse_b = lambda e: np.sqrt(e[idx_t].mean(axis=1))
		for row in rows:
			n = row["variant"]
			if n == REF:
				continue
			o = boots[n]
			row["slope_arrivals_minus_ref"] = fmt(o["pt"][0][1] - ref["pt"][0][1], o["b"][:, 1] - ref["b"][:, 1])
			row["partial_r2_minus_ref"] = fmt(o["pt"][1] - ref["pt"][1], o["b"][:, 2] - ref["b"][:, 2], 3)
			row["oos_rmse_minus_ref"] = fmt(float(np.sqrt(o["e_full"].mean()) - np.sqrt(ref["e_full"].mean())), rmse_b(o["e_full"]) - rmse_b(ref["e_full"]), 3)
			row["change_slope_minus_ref"] = fmt(o["pt"][3][1] - ref["pt"][3][1], o["bc"][:, 1] - ref["bc"][:, 1])
			# encompassing: y ~ ref pieces + (this variant's piece - ref's piece). 0 = ref's credit is right, 1 = this variant's is.
			for lab, rowsel, idx, yy in (("test", test, idx_t, y_t), ("all_seasons", allrows, idx_a, y_a)):
				D = X[n][rowsel][:, :2] - X[REF][rowsel][:, :2]
				Z = np.column_stack([X[REF][rowsel], D])
				j = Z.shape[1] - 1
				pt = reg_stats(Z, yy, j)[0][j]
				bb = np.array([reg_stats(Z[i], yy[i], j)[0][j] for i in idx])
				row[f"encompass_arrivals_{lab}"] = fmt(pt, bb)
				if lab == "test":
					row["sd_arrivals_difference_wins"] = round(float(D[:, 1].std()), 2)
		tab = pd.DataFrame(rows)
		tab.to_csv(RES / f"{design.lower()}{tag}__{target}.csv", index=False)
		tables[target] = tab
		# plain-language numbers for the reference version: one predicted change, one slope, one typical error
		cref = XC[REF]
		tot = cref[:, 0] + cref[:, 1] + cref[:, 2]
		A1 = lambda x: np.column_stack([np.ones(len(x)), x])
		dyt = dY.to_numpy()
		b_tr = ols(A1(np.column_stack([tot, nop])[train]), dyt[train])
		pred = A1(np.column_stack([tot, nop])[test]) @ b_tr
		b_te = ols(A1(np.column_stack([tot, nop])[test]), dyt[test])
		res.setdefault("plain", {})[target] = {
			"sd of the actual change, wins per 162": round(float(dyt[test].std()), 2),
			"sd of predicted change (raw sum of pieces)": round(float(tot[test].std()), 2),
			"slope of actual change on predicted change, held-out": round(float(b_te[1]), 2),
			"slope fitted on training seasons": round(float(b_tr[1]), 2),
			"typical error (RMSE) of the training-fitted prediction, held-out": round(float(np.sqrt(((dyt[test] - pred) ** 2).mean())), 2),
			"R2 of that prediction, held-out": round(float(1 - ((dyt[test] - pred) ** 2).sum() / ((dyt[test] - dyt[test].mean()) ** 2).sum()), 3),
			"correlation of the arrivals-minus-departures piece with the actual change": round(float(np.corrcoef(cref[test][:, 1] + cref[test][:, 2], dyt[test])[0, 1]), 3),
		}
	res["ballasts"] = {n: list(map(int, v)) for n, v in ks.items()}
	(RES / f"{design.lower()}{tag}__summary.json").write_text(json.dumps(res, indent="\t") + "\n")
	return tables, res


if __name__ == "__main__":
	RES.mkdir(exist_ok=True)
	pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 60)
	jobs = [("R1", 0.0, ""), ("R2", 0.0, ""), ("R2", 100.0, "_min100")]
	for design, m, tag in jobs:
		if len(sys.argv) > 1 and design not in sys.argv[1:]:
			continue
		tables, res = run(design, m, tag)
		print("=" * 20, design, tag, json.dumps({k: v for k, v in res.items() if k != "ballasts"}, indent=1))
		for t, tab in tables.items():
			print("--", design, tag, t)
			print(tab.drop(columns=["k_pos", "k_pit"]).T.to_string())
