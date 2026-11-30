"""residual-team step 1: per team-game v2 WAR and the target ladder -> residual tables.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/base.py
Reads (read-only): war-v2's stage rows and library, target-principles' team-game table and ladder code.
Writes scratch/tg.parquet (one row per team-game: target inputs + v2 WAR pieces),
       scratch/ts.parquet (team-season residuals), scratch/half.parquet (same by odd/even games).

Residual identity, wins per 162 (exact):
  real - pred = L1 (real - Pythag) + L2o + L2d (Pythag - BaseRuns+) + Lctx (BaseRuns+ - neutral) + R1x (neutral N2x - pred)
pred = a .2942 team + the v2 WAR earned in that team's games (per game rows, so per stint by construction).
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
sys.path.insert(0, str(AG / "war-v2"))
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402

KEY = ["season", "team"]


def resid(T: pd.DataFrame, w: pd.DataFrame) -> pd.DataFrame:
	"""Join targets with v2 sums and form the residual layers (wins per 162)."""
	out = T.join(w)
	g = out.g
	out["pred"] = (0.5 - v2.REP_WINPCT) * 162 + out.war * 162 / g
	out["waa162"] = out.waa * 162 / g
	out["R1x"] = out.N2x - out.pred
	out["R10"] = out.N0 - out.pred
	out["R2"] = out.real - out.pred
	out["L2"] = out.L2o + out.L2d
	out["Lctx0"] = out.P0 - out.N0
	# runs view: neutral BaseRuns+ runs above league average per 162, both sides, against v2's credited runs
	return out


def main() -> None:
	SCR.mkdir(exist_ok=True)
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	R = v2.Rows()
	cfg = v2.v2cfg()
	tab = v2.build(R, cfg, by=("season", "team", "gid"), parts=True)
	keep = ["season", "team", "gid", "pa", "bf", "outs", "sp_outs", "rp_outs", "off", "pit", "fld", "posadj", "rep", "waa", "war", "raa", "o_bat", "o_dp", "o_advb", "o_run", "p_give", "f_range", "f_cat"]
	tab = tab[keep].rename(columns={"pa": "v_pa", "bf": "v_bf", "outs": "v_outs", "o_run": "o_runv"})
	# replacement-level-free check: every team-game hands out the same replacement wins
	assert abs(tab.rep.mean() - v2.REP_PER_TEAM_GAME) < 1e-9, tab.rep.describe()
	n0 = len(tg)
	tg = tg.merge(tab.drop(columns=["season"]), on=["gid", "team"], how="left", validate="one_to_one")
	assert len(tg) == n0 and tg.war.notna().all()
	outs = pd.read_parquet(AG / "war-v2" / "scratch" / "team_game_outs.parquet")[["gid", "team", "outs_bat", "outs_pit", "d_hi"]]
	tg = tg.merge(outs, on=["gid", "team"], how="left")
	tg.to_parquet(SCR / "tg.parquet")
	lg = tp.League(tg)
	sums = ["waa", "war", "rep", "off", "pit", "fld", "posadj", "raa", "o_bat", "o_dp", "o_advb", "o_runv", "p_give", "f_range", "f_cat", "d_hi", "outs_bat", "outs_pit", "sp_outs", "rp_outs"]
	for keys, name in ((KEY, "ts"), (KEY + ["odd"], "half")):
		T = tp.targets(tg, lg, keys)
		w = tg.groupby(keys)[sums].sum()
		out = resid(T, w)
		# neutral run totals (same park/schedule divisors as the targets)
		t2 = tg.join(lg.opp_rating, on=["season", "team", "opp"])
		a = t2.groupby(keys)[["pf", "o_rs", "o_ra"]].mean()
		lgpg = out.index.get_level_values("season").map(lg.lg_pg).to_numpy()
		out["adj_o"] = (a.pf * a.o_ra).to_numpy() / lgpg
		out["adj_d"] = (a.pf * a.o_rs).to_numpy() / lgpg
		out["lgpg"] = lgpg
		out.reset_index().to_parquet(SCR / f"{name}.parquet")
	ts = pd.read_parquet(SCR / "ts.parquet")
	m = (ts.season >= 2015) & (ts.season != 2020)
	rm = lambda x: float(np.sqrt(np.mean(x ** 2)))
	print("check vs war-v2 RESULT (2015-2025 ex 2020): RMSE N2x %.3f (2.02)  N0 %.3f (2.85)  real %.3f (4.90)" % (rm(ts.R1x[m]), rm(ts.R10[m]), rm(ts.R2[m])))
	print("identity max err:", float((ts.R2 - (ts.L1 + ts.L2o + ts.L2d + ts.Lctx + ts.R1x)).abs().max()))


if __name__ == "__main__":
	main()
