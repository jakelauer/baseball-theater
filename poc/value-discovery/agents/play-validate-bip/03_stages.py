"""Step 3: the physical stages of every batted ball, cross-fitted (a ball never informs its own expectation).

For each batted ball (in play or home run) with run value v (the season linear weight of what happened):

  q   contact quality     E[v | exit velocity, launch angle]
  s   plus direction      E[v | exit velocity, launch angle, spray angle, batter side]
  p_j out made by fielder j (j = 1..9), same inputs as s, balls that stayed in the park only;
      p = sum_j p_j is the chance of an out. vh / vo: the value of similar balls that fell / were caught.

All are nearest-neighbour averages (k similar balls) taken ONLY from the other four game-folds, so
they are out-of-sample for every ball. Folds are whole games (seeded). No fielder positions are
used: this is the "from the ball alone" difficulty model, weaker than Statcast's own OAA, which
knows where each fielder started.

Run: python3 poc/value-discovery/agents/play-validate-bip/03_stages.py [season]
Writes scratch/stages_<season>.parquet and prints out-of-fold fit for each choice of k.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
SEED = 20261130
NFOLD = 5
# One unit of distance = 2 mph of exit velocity = 3 degrees of launch angle = 4 degrees of spray.
SC_EV, SC_LA, SC_SP = 2.0, 3.0, 4.0
K_Q_GRID = (50, 100, 200, 400)
K_S_GRID = (25, 50, 100)


def knn_mean(x: np.ndarray, y: np.ndarray, fold: np.ndarray, k: int, group: np.ndarray | None = None, train: np.ndarray | None = None) -> np.ndarray:
	"""Out-of-fold k-nearest-neighbour mean of each column of y. `group` restricts neighbours to the same
	group; `train` restricts which balls may serve as neighbours (every ball still gets a value)."""
	y = y.reshape(len(y), -1)
	train = np.ones(len(x), bool) if train is None else train
	out = np.full(y.shape, np.nan)
	groups = [None] if group is None else list(np.unique(group))
	for g in groups:
		gm = np.ones(len(x), bool) if g is None else group == g
		for f in range(NFOLD):
			tr = gm & (fold != f) & train
			te = gm & (fold == f)
			if not te.any():
				continue
			tree = cKDTree(x[tr])
			_, idx = tree.query(x[te], k=k)
			out[te] = y[tr][idx].mean(axis=1)
	return out


def main(year: int) -> None:
	b = pd.read_parquet(SCR / f"bip_{year}.parquet")
	n0 = len(b)
	b = b[b.launch_speed.notna() & b.launch_angle.notna() & b.hc_x.notna() & b.hc_y.notna()].reset_index(drop=True)
	print(f"{year}: {len(b)} of {n0} matched batted balls have the full physical record")
	rng = np.random.default_rng(SEED)
	games = np.sort(b.gid.unique())
	gfold = pd.Series(rng.integers(0, NFOLD, len(games)), index=games)
	fold = b.gid.map(gfold).to_numpy()
	v = b.lw.to_numpy()
	x2 = np.column_stack([b.launch_speed / SC_EV, b.launch_angle / SC_LA])
	x3 = np.column_stack([x2, b.spray / SC_SP])
	stand = b.stand.to_numpy()

	base = float(np.mean((v - v.mean()) ** 2))
	print(f"  variance of v (runs^2 per ball): {base:.4f}")
	best_q, best_mse = None, 9.9
	for k in K_Q_GRID:
		q = knn_mean(x2, v, fold, k)[:, 0]
		mse = float(np.mean((v - q) ** 2))
		print(f"  q with k={k}: out-of-fold R2 {1 - mse / base:.4f}")
		if mse < best_mse:
			best_q, best_mse, kq = q, mse, k
	best_s, best_mse_s = None, 9.9
	for k in K_S_GRID:
		s = knn_mean(x3, v, fold, k, group=stand)[:, 0]
		mse = float(np.mean((v - s) ** 2))
		print(f"  s with k={k}: out-of-fold R2 {1 - mse / base:.4f}")
		if mse < best_mse_s:
			best_s, best_mse_s, ks = s, mse, k
	print(f"  chosen k: q {kq}, s {ks} (chosen by out-of-fold squared error; a nuisance setting, not a tested hypothesis)")
	# comparison: Savant's own xwOBA, and the batted-ball TYPE average the prior study used
	xw = b.estimated_woba_using_speedangle.to_numpy()
	ok = np.isfinite(xw)
	slope, icpt = np.polyfit(xw[ok], v[ok], 1)
	print(f"  Savant xwOBA (linear map to runs, slope {slope:.3f}): R2 {1 - np.mean((v[ok] - (icpt + slope * xw[ok])) ** 2) / np.mean((v[ok] - v[ok].mean()) ** 2):.4f}; corr(q, xwOBA) {np.corrcoef(best_q[ok], xw[ok])[0, 1]:.4f}")
	t = np.where(b.ev0 == "HR", v, b.lw_bbt.to_numpy())
	print(f"  type average as the prior rule uses it (HR known): R2 {1 - np.mean((v - t) ** 2) / base:.4f}")
	inpark = (b.ev0 != "HR").to_numpy()
	vi = v[inpark]
	print(f"  in-park balls only: type average R2 {1 - np.mean((vi - b.lw_bbt.to_numpy()[inpark]) ** 2) / np.var(vi):.4f}; q R2 {1 - np.mean((vi - best_q[inpark]) ** 2) / np.var(vi):.4f} (q does not know the ball stayed in)")

	# fielder model, fitted on balls that stayed in the park, evaluated for every ball (for a home run:
	# "what would a ball like this have been worth had it stayed in")
	made = ((b.single + b.double + b.triple + b.roe) == 0).to_numpy() & inpark
	firstf = b.firstf.fillna(0).astype(int).to_numpy()
	who = np.zeros((len(b), 9))
	for j in range(1, 10):
		who[:, j - 1] = made & (firstf == j)
	cols = np.column_stack([who, made.astype(float), v * made, v * (~made)])
	res = knn_mean(x3, cols, fold, ks, group=stand, train=inpark)
	p = res[:, 9]
	pj = res[:, :9]
	pj = pj * (p / np.where(pj.sum(axis=1) > 0, pj.sum(axis=1), 1.0))[:, None]  # outs with no first fielder recorded: spread pro rata
	vo = np.where(p > 0, res[:, 10] / np.where(p > 0, p, 1), np.nan)
	vh = np.where(p < 1, res[:, 11] / np.where(p < 1, 1 - p, 1), np.nan)
	# where every neighbour was an out (or a hit), fall back to the in-park average for the missing side
	vo = np.where(np.isfinite(vo), vo, v[made].mean())
	vh = np.where(np.isfinite(vh), vh, v[inpark & ~made].mean())
	q_in = knn_mean(x2, v, fold, kq, train=inpark)[:, 0]  # contact quality given the ball stayed in the park
	ph = knn_mean(x3, (~inpark).astype(float), fold, ks, group=stand)[:, 0]  # chance a ball like this leaves the park
	print(f"  in-park contact table q_in: R2 {1 - np.mean((vi - q_in[inpark]) ** 2) / np.var(vi):.4f}; with direction (p*vo+(1-p)*vh): R2 {1 - np.mean((vi - (p * vo + (1 - p) * vh)[inpark]) ** 2) / np.var(vi):.4f}")
	brier0 = np.mean((made[inpark] - made[inpark].mean()) ** 2)
	bt = b.bbt.to_numpy()[inpark]
	cell = pd.Series(made[inpark].astype(float)).groupby(bt).transform("mean").to_numpy()
	print(f"  out model (in-park): out rate {made[inpark].mean():.4f}; Brier skill vs constant {1 - np.mean((made[inpark] - p[inpark]) ** 2) / brier0:.4f}; batted-ball type alone {1 - np.mean((made[inpark] - cell) ** 2) / brier0:.4f}")

	out = b[["season", "gid", "date", "row", "game_pk", "at_bat_number", "pitteam", "batteam", "pitcher", "batter", "stand", "bbt", "bb_type", "ev0", "firstf", "lw", "lw_bbt",
		"launch_speed", "launch_angle", "spray", "hit_location", "estimated_woba_using_speedangle", "roe"] + [f"e{i}" for i in range(1, 10)] + [f"f{i}" for i in range(2, 10)]].copy()
	out["fold"] = fold
	out["t"] = t
	out["q"] = best_q
	out["q_in"] = q_in
	out["ph"] = ph
	out["s"] = best_s
	out["xw_runs"] = icpt + slope * xw
	out["inpark"] = inpark
	out["made"] = made
	out["p"] = p
	out["vo"] = vo
	out["vh"] = vh
	for j in range(1, 10):
		out[f"p{j}"] = pj[:, j - 1]
	out.to_parquet(SCR / f"stages_{year}.parquet", index=False)
	print("  wrote", len(out))


if __name__ == "__main__":
	main(int(sys.argv[1]) if len(sys.argv) > 1 else 2025)
