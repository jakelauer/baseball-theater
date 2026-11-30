"""Residuals per manager-stint (a manager's games with one club in one season).

For each stint, in wins per 162 games, same games only:
  cred   a replacement team + the v2 WAR earned in those games (war-v2's own code, final configuration)
  real, P0 (PythagenPat on real runs), P2x (BaseRuns+), N2x (BaseRuns+ with park and schedule removed): target-principles' code
  A  = real - cred     actual wins the credited total misses
  E  = N2x - cred      neutral expected wins the credited total misses
  L1 = real - P0       run-distribution step;  L2 = P0 - P2x  sequencing step;  Lctx = P2x - N2x  park and schedule
  (A = L1 + L2 + Lctx + E exactly)
Output: scratch/stints.parquet, scratch/team_game_res.parquet (per team-game pieces for odd/even splits)
Run from the worktree root: python3 poc/value-discovery/agents/manager/resid.py
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
	os.environ.setdefault(_v, "1")  # one core: the machine is shared
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
sys.path.insert(0, str(AG / "war-v2"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402


def main() -> None:
	M = pd.read_parquet(SCR / "manager_games.parquet")
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	n0 = len(tg)
	tg = tg.merge(M[["gid", "team", "mgr", "mstint", "inseason"]], on=["gid", "team"], how="left")
	assert len(tg) == n0 and tg.mstint.notna().all()
	lg = tp.League(tg)
	keys = ["season", "team", "mstint"]
	T = tp.targets(tg, lg, keys)[["g", "real", "P0", "P2x", "N2x", "N0"]]
	tg["odd"] = (tg.groupby(["season", "team"]).cumcount() % 2).astype(int) if "gnum" not in tg else (tg.gnum % 2).astype(int)
	Th = tp.targets(tg, lg, keys + ["odd"])[["g", "real", "P0", "P2x", "N2x"]]
	# v2 WAR per team-game
	R = v2.Rows()
	cfg = v2.ladder()[-1][1]
	w = v2.build(R, cfg, by=("season", "team", "gid"))[["season", "team", "gid", "war", "waa", "rep", "off", "pit", "fld"]]
	del R
	w = w.merge(tg[["gid", "team", "mstint", "odd"]], on=["gid", "team"], how="left")
	assert w.mstint.notna().all()
	base = (0.5 - v2.REP_WINPCT) * 162

	def cred(keys_):
		s = w.groupby(keys_).war.sum()
		return s

	T["cred"] = base + cred(keys).reindex(T.index) * 162 / T.g
	Th["cred"] = base + cred(keys + ["odd"]).reindex(Th.index) * 162 / Th.g
	for X in (T, Th):
		X["A"] = X.real - X.cred
		X["E"] = X.N2x - X.cred
		X["L1"] = X.real - X.P0
		X["L2"] = X.P0 - X.P2x
		X["Lctx"] = X.P2x - X.N2x
		assert np.allclose(X.A, X.L1 + X.L2 + X.Lctx + X.E)
	info = M.groupby("mstint").agg(mgr=("mgr", "first"), inseason=("inseason", "first"), src=("src", "first"))
	T = T.reset_index().join(info, on="mstint")
	T.to_parquet(SCR / "stints.parquet", index=False)
	Th.reset_index().to_parquet(SCR / "stints_half.parquet", index=False)
	w.to_parquet(SCR / "team_game_war.parquet", index=False)
	full = T[(T.g >= 150)]
	print("stints", len(T), "full-season stints", len(full))
	print(full[["A", "E", "L1", "L2", "Lctx"]].std().round(2).to_dict())
	print(full[full.season >= 2015][["A", "E"]].pow(2).mean().pow(0.5).round(2).to_dict(), "(RMS 2015+, compare war-v2 4.90 / 2.02)")


if __name__ == "__main__":
	main()
