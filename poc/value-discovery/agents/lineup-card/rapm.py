"""Stage 3: the lineup card as an ESTIMATOR (protocol P2 use (b); ideas M7 / M19).

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/rapm.py

Ridge regression ("adjusted plus-minus") of a team's game result on who STARTED, with a dummy for every
team-season so only within-team day-to-day changes count. Each starter's stand-in is a column too, so the
regular and his replacement are solved together (with-or-without-you that controls for the replacement).

Three models per season, effects in runs per game started:
  off   target = sequencing-neutral, park- and schedule-adjusted offence;  columns = the nine starting batters
  def   target = the same for run prevention;                               columns = starting pitcher + 8 starting fielders by position
  bip   target = the ball-in-play residual only;                            same columns as def
Penalties: a base value per role (from rough variance arithmetic) times one multiplier chosen on 1998-2014
by out-of-fold fit. Scored on 2015-2025 with the same referee as stage 2.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import linalg

from lib import NFOLD, PHI, RES, SC, SEASONS, Boot, Credit, Data, demean, fmt, prior_mean, rate, sp_expbf, x_bat, x_fld, x_sp

MULT = (0.3, 1.0, 3.0, 10.0)
BASE = {"off": {"bat": 600.0}, "def": {"sp": 20.0, "fld": 1000.0}, "bip": {"sp": 200.0, "fld": 1500.0}}
WAR = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"


def season_design(d: Data, s: int, rows: np.ndarray):
	"""Dense designs for one season. Returns (Xoff, off_keys, Xdef, def_keys, role_def, FE)."""
	n = len(rows)
	ts_u, ts_i = np.unique(d.gts[rows], return_inverse=True)
	FE = np.zeros((n, len(ts_u))); FE[np.arange(n), ts_i] = 1.0
	B, BP = d.B[rows], d.BPOS[rows]
	bat_u, bat_i = np.unique(B, return_inverse=True); bat_i = bat_i.reshape(B.shape)
	w = d.expPA[s] / d.expPA[s].mean()
	Xo = np.zeros((n, len(bat_u)))
	for j in range(9):
		ok = BP[:, j] != 1  # a pitcher batting is not a lineup choice; leave him out
		np.add.at(Xo, (np.arange(n)[ok], bat_i[ok, j]), w[j])
	sp_u, sp_i = np.unique(d.SP[rows], return_inverse=True)
	fkey = d.F[rows] * 10 + np.arange(2, 10)[None, :]
	f_u, f_i = np.unique(fkey, return_inverse=True); f_i = f_i.reshape(fkey.shape)
	Xd = np.zeros((n, len(sp_u) + len(f_u)))
	Xd[np.arange(n), sp_i] = 1.0
	for j in range(8):
		Xd[np.arange(n), len(sp_u) + f_i[:, j]] = 1.0
	role = np.r_[np.zeros(len(sp_u), dtype=int), np.ones(len(f_u), dtype=int)]
	dkeys = pd.DataFrame({"role": np.where(role == 0, "sp", "fld"), "p": np.r_[sp_u, f_u // 10], "pos": np.r_[np.ones(len(sp_u), dtype=int), f_u % 10]})
	return Xo, bat_u, Xd, dkeys, role, FE


def solve(A: np.ndarray, b: np.ndarray, pen: np.ndarray) -> np.ndarray:
	return linalg.solve(A + np.diag(pen), b, assume_a="pos")


def main() -> None:
	d = Data()
	g = d.g
	meta = json.loads((RES / "referee_meta.json").read_text())
	a_off, a_def = meta["schedule_coef"]["off"], meta["schedule_coef"]["def"]
	y_off = g.y_off.to_numpy() - a_off * d.lgPA[d.gs] * g.opp_def_rate.to_numpy()
	y_def = g.y_def.to_numpy() - a_def * d.lgBF[d.gs] * g.opp_off_rate.to_numpy()
	y_bip = g.y_bip.to_numpy()
	tgt = {"off": y_off, "def": y_def, "bip": y_bip}
	n = len(g)
	xo = {k: np.zeros((n, len(MULT))) for k in ("off", "def", "bip")}       # out-of-fold predictions per multiplier
	xparts = {k: np.zeros((n, len(MULT), 2)) for k in ("def", "bip")}       # split into starter / fielders
	xcat = np.zeros((n, len(MULT)))                                         # catcher part of the def model
	eff = []  # effects per (season, kind, key, multiplier) for full / even / odd fits
	par = g.parity.to_numpy()
	for s, year in enumerate(SEASONS):
		rows = np.where(d.gs == s)[0]
		Xo, bat_u, Xd, dkeys, role, FE = season_design(d, s, rows)
		fold, pr = d.gfold[rows], par[rows]
		nfe = FE.shape[1]
		for kind, X in (("off", Xo), ("defbip", Xd)):
			Z = np.hstack([X, FE])
			p = X.shape[1]
			kinds = ["off"] if kind == "off" else ["def", "bip"]
			# additive pieces by (fold, parity): any subset's normal equations are sums of these
			AF, bF = {}, {k: {} for k in kinds}
			for f in range(NFOLD):
				for q in (0, 1):
					m = (fold == f) & (pr == q)
					AF[(f, q)] = Z[m].T @ Z[m]
					for k in kinds:
						bF[k][(f, q)] = Z[m].T @ tgt[k][rows][m]
			Aall = sum(AF.values())
			subsets = {("oof", f): [(ff, q) for ff in range(NFOLD) if ff != f for q in (0, 1)] for f in range(NFOLD)}
			subsets[("full", 0)] = list(AF)
			subsets[("par", 0)] = [(f, 0) for f in range(NFOLD)]
			subsets[("par", 1)] = [(f, 1) for f in range(NFOLD)]
			for (what, idx), cells in subsets.items():
				A = Aall if what == "full" else sum(AF[c] for c in cells)
				for k in kinds:
					b = sum(bF[k][c] for c in cells)
					for mi, mult in enumerate(MULT):
						if k == "off":
							pen = np.r_[np.full(p, BASE["off"]["bat"] * mult), np.full(nfe, 1e-6)]
						else:
							pen = np.r_[np.where(role == 0, BASE[k]["sp"], BASE[k]["fld"]) * mult, np.full(nfe, 1e-6)]
						th = solve(A, b, pen)[:p]
						if what == "oof":
							m = fold == idx
							xo[k][rows[m], mi] = X[m] @ th
							if k != "off":
								xparts[k][rows[m], mi, 0] = X[m][:, role == 0] @ th[role == 0]
								xparts[k][rows[m], mi, 1] = X[m][:, role == 1] @ th[role == 1]
								if k == "def":
									c2 = (dkeys.pos == 2).to_numpy()
									xcat[rows[m], mi] = X[m][:, c2] @ th[c2]
						else:
							if k == "off":
								e = pd.DataFrame({"role": "bat", "p": bat_u, "pos": 0, "theta": th})
							else:
								e = dkeys.assign(theta=th)
							e["season"], e["kind"], e["fit"], e["mult"] = year, k, what + str(idx), mult
							eff.append(e)
		print(year, "done", Xo.shape, Xd.shape, flush=True)
	eff = pd.concat(eff, ignore_index=True)
	eff.to_parquet(SC / "rapm_effects.parquet", index=False)
	np.savez_compressed(SC / "rapm_oof.npz", off=xo["off"], deff=xo["def"], bip=xo["bip"], defparts=xparts["def"], bipparts=xparts["bip"], cat=xcat)
	print("saved", flush=True)


if __name__ == "__main__":
	main()
