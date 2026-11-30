"""Two follow-ups: (a) do the same managers recur among the biggest-miss team-seasons (the owner's outlier method)?
(b) the conservation design in numbers: the size of each transfer from players to a manager line, and the team total before and after.
Needs results/decision_families.csv from analyze.py 2.  Writes results/summary_extra.json, results/transfer_sizes.csv.
Run from the worktree root: python3 poc/value-discovery/agents/manager/extra.py
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
	os.environ.setdefault(_v, "1")  # one core: the machine is shared
import json
import warnings

import numpy as np
import pandas as pd

import lib

warnings.simplefilter("ignore")
RNG = np.random.default_rng(20261201)
OUT = {}
FROM = {"ibb": "pitchers (walk and what follows are in their runs allowed)", "leave_in": "starter and the relievers not used", "plat_rel": "relievers",
		"steal": "runners (steal and caught-stealing runs)", "bunt": "batters (bunt outcomes are in their batting runs)", "ph": "pinch hitter / hitter replaced",
		"lineup": "hitters (extra or fewer plate appearances)", "plat_bat": "hitters (platoon-advantaged plate appearances)", "pen_align": "nobody (leverage is outside a context-neutral WAR)"}


def recur(T, col, label, q=0.10, n=2000):
	"""Pairs of top-tail (and bottom-tail) team-seasons that share `label`, against labels shuffled within three eras."""
	y = T[col].to_numpy()
	lab = T[label].to_numpy()
	era = np.digitize(T.season.to_numpy(), [2007, 2016])
	res = {}
	for side, mask in (("top", y >= np.quantile(y, 1 - q)), ("bottom", y <= np.quantile(y, q))):
		def pairs_(l):
			c = pd.Series(l[mask]).value_counts().to_numpy()
			return int((c * (c - 1) // 2).sum())
		obs = pairs_(lab)
		null = []
		for _ in range(n):
			l = lab.copy()
			for e in range(3):
				k = np.where(era == e)[0]
				l[k] = l[RNG.permutation(k)]
			null.append(pairs_(l))
		vc = pd.Series(lab[mask]).value_counts()
		res[side] = dict(n_team_seasons=int(mask.sum()), shared_pairs=obs, chance_mean=round(float(np.mean(null)), 1), chance_95=float(np.percentile(null, 95)), p=round(float(np.mean(np.array(null) >= obs)), 3),
						 most=[f"{k} ({v})" for k, v in vc[vc >= 3].items()][:6])
	return res


def main() -> None:
	T, _ = lib.load(100)
	OUT["outlier_recurrence"] = {f"{c} by {l}": recur(T, c, l) for c in ("A_raw", "E_raw", "L1_raw") for l in ("mgr", "fr")}
	# (b) transfers
	F = pd.read_csv(lib.RES / "decision_families.csv").set_index("family")
	D = T[T.season >= 2015].copy()
	rows, tot = [], np.zeros(len(D))
	for f in lib.VALUED:
		share = float(np.clip(F.coef_manager[f], 0, 1))
		line = D[f].to_numpy() / lib.RPW  # wins above the league-typical choice, this team-season
		mgr_line = share * line
		klass = "wins nobody holds" if f == "pen_align" else "moves from players"
		if klass == "moves from players":
			tot += mgr_line
		rows.append(dict(family=f, klass=klass, comes_out_of=FROM[f], decision_value_sd_wins=round(float(line.std()), 2), share_that_follows_manager=round(share, 2),
						 manager_line_sd_wins=round(float(mgr_line.std()), 2), manager_line_max_abs_wins=round(float(np.abs(mgr_line).max()), 2)))
	pd.DataFrame(rows).to_csv(lib.RES / "transfer_sizes.csv", index=False)
	g = D.g.to_numpy()
	rms = lambda x: round(float(np.sqrt(np.average(x ** 2, weights=g))), 3)
	cred_before = D.cred.to_numpy()
	cred_after = (D.cred.to_numpy() - tot) + tot  # players give up `tot`, the manager line receives it
	pen = D.pen_align.to_numpy() / lib.RPW
	OUT["conservation"] = dict(test_team_seasons=int(len(D)), moved_to_manager_sd_wins=round(float(tot.std()), 2), moved_to_manager_max_abs=round(float(np.abs(tot).max()), 2),
							   largest_change_in_any_team_total=float(np.abs(cred_after - cred_before).max()),
							   leverage_line_added_on_top={"rms actual-minus-credited before / after adding leverage matching at face value": [rms(D.A_raw.to_numpy()), rms(D.A_raw.to_numpy() - pen)],
														   "rms run-distribution step before / after": [rms(D.L1_raw.to_numpy()), rms(D.L1_raw.to_numpy() - pen)], "leverage_line_sd_wins": round(float(pen.std()), 2)})
	# (c) the one out-of-sample "hit" in part 3 (decisions vs neutral-expected-minus-credited) re-run with roster quality removed first
	W = T[T.season >= 1999].copy()
	tr, te = (W.season <= 2014).to_numpy(), (W.season >= 2015).to_numpy()
	b = lib.ols((W.cred[tr] - 81).to_numpy(), W.E[tr].to_numpy(), W.g[tr].to_numpy())
	W["E_adj"] = W.E - b[0] - b[1] * (W.cred - 81)
	gg = W.g.to_numpy()
	res = {}
	for nm, cols in (("total", ["total"]), ("nine families", lib.VALUED), ("nine families without starter-left-in", [f for f in lib.VALUED if f != "leave_in"])):
		X = W[cols].to_numpy() / lib.RPW
		for tgt in ("E", "E_adj"):
			y = W[tgt].to_numpy()
			bb = lib.ols(X[tr], y[tr], gg[tr])
			pred = bb[0] + X @ bb[1:]
			idx = np.where(te)[0]
			r2 = lambda k: 1 - np.sum(gg[k] * (y[k] - pred[k]) ** 2) / np.sum(gg[k] * y[k] ** 2)
			bs = [r2(idx[RNG.integers(0, len(idx), len(idx))]) for _ in range(2000)]
			res[f"{tgt} ~ {nm}"] = [round(float(r2(idx)), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	res["r(total decision value, credited wins)"] = lib.corr_ci(W.total, W.cred, nb=500)
	res["r(starter-left-in value, credited wins)"] = lib.corr_ci(W.leave_in, W.cred, nb=500)
	OUT["E_regression_with_roster_removed (test r2, 95%)"] = res
	json.dump(OUT, open(lib.RES / "summary_extra.json", "w"), indent=1, default=float)
	print(json.dumps(OUT, indent=1, default=float))
	print(pd.DataFrame(rows).to_string())


if __name__ == "__main__":
	main()
