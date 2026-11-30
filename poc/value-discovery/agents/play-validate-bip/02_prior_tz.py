"""Step 2: re-derive the prior study's per-PLAY fielder rating (credit.py's location-free
plays-made model, "tz"), which the prior study only stored summed per player-game.

Same logic as poc/war/credit.py lines 185-216, kept per play. Checks itself against the stored
per-game table (credit/fld.parquet): the two must agree to rounding.

Run: python3 poc/value-discovery/agents/play-validate-bip/02_prior_tz.py [season]
Writes scratch/tz_<season>.parquet: one row per (play, charged fielder) with
row (index into events/<season>.parquet), pos, player, w (share of the chance), made, rate, v, tz.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
EV = WARDATA / "events"
SCR = HERE / "scratch"
GROUND_THROUGH = {7: ((5, 0.4), (6, 0.6)), 8: ((6, 0.5), (4, 0.5)), 9: ((4, 0.6), (3, 0.4))}


def main(year: int) -> None:
	# pooled expected value of a ball in play by type and base-out state (credit.pooled_tables)
	cols = ["season", "pa", "bip", "bbt", "s_pre", "dre"]
	allb = pd.concat([pd.read_parquet(EV / f"{y}.parquet", columns=cols).query("pa == 1 and bip == 1") for y in range(1998, 2026)], ignore_index=True)
	e_bip = allb.groupby(["bbt", "s_pre"]).dre.mean().rename("e_bip")
	tmp = allb.join(e_bip, on=["bbt", "s_pre"])
	off_bip = (tmp.dre - tmp.e_bip).groupby([tmp.season, tmp.bbt]).mean().rename("off_bip")
	del allb, tmp

	d = pd.read_parquet(EV / f"{year}.parquet")
	d["row"] = np.arange(len(d))
	d = d.join(e_bip, on=["bbt", "s_pre"]).join(off_bip, on=["season", "bbt"])
	is_bip = (d.pa == 1) & (d.bip == 1)
	d["pot"] = (-(d.dre - (d.e_bip + d.off_bip))).where(is_bip, 0.0)
	b = d[is_bip & d.bbt.isin(["G", "F", "L", "B"]) & (d.bat_f != 1)].copy()
	made = ((b.single + b.double + b.triple + b.roe) == 0).to_numpy()
	firstf = b.firstf.fillna(0).astype(int).to_numpy()
	err = np.column_stack([b[f"e{i}"].to_numpy() for i in range(1, 10)])
	one_err = (err.sum(axis=1) == 1) & (b.roe.to_numpy() == 1)
	err_pos = err.argmax(axis=1) + 1
	ground = b.bbt.isin(["G", "B"]).to_numpy()
	pos_a = np.where(one_err, err_pos, firstf)
	w_a = np.ones(len(b))
	pos_b = np.zeros(len(b), dtype=int)
	w_b = np.zeros(len(b))
	for of, ((p1, x1), (p2, x2)) in GROUND_THROUGH.items():
		m = ~made & ~one_err & ground & (firstf == of)
		pos_a[m], w_a[m], pos_b[m], w_b[m] = p1, x1, p2, x2
	long = pd.concat([
		pd.DataFrame({"i": np.arange(len(b)), "pos": pos_a, "w": w_a, "made": made.astype(float)}),
		pd.DataFrame({"i": np.arange(len(b)), "pos": pos_b, "w": w_b, "made": 0.0})[w_b > 0],
	])
	long = long[long.pos > 0]
	for c in ("row", "gid", "pitteam", "bbt", "bathand", "pot"):
		long[c] = b[c].to_numpy()[long.i.to_numpy()]
	v = (b.pot[made].groupby(b.bbt[made]).mean() - b.pot[~made].groupby(b.bbt[~made]).mean()).rename("v")
	rate = (long.made * long.w).groupby([long.pos, long.bbt, long.bathand]).sum() / long.w.groupby([long.pos, long.bbt, long.bathand]).sum()
	long = long.join(rate.rename("rate"), on=["pos", "bbt", "bathand"]).join(v, on="bbt")
	long["tz"] = long.v * (long.made * long.w - long.rate * long.w)
	fcols = np.column_stack([b.pitcher.to_numpy()] + [b[f"f{p}"].to_numpy() for p in range(2, 10)])
	long["player"] = fcols[long.i.to_numpy(), long.pos.to_numpy() - 1]
	print("run value of an out vs a non-out, by type (prior study's v):", v.round(3).to_dict())

	# self-check against the stored per-game table
	mine = long.groupby(["gid", "player", "pos"]).tz.sum()
	ref = pd.read_parquet(WARDATA / "credit/fld.parquet", columns=["gid", "player", "pos", "tz", "season"]).query("season == @year").groupby(["gid", "player", "pos"]).tz.sum()
	j = pd.concat([mine.rename("mine"), ref.rename("ref")], axis=1).fillna(0.0)
	print("max abs difference from credit/fld.parquet per player-game:", float((j.mine - j.ref).abs().max()), "over", len(j), "rows")
	SCR.mkdir(exist_ok=True)
	long[["row", "gid", "pitteam", "pos", "player", "w", "made", "rate", "v", "tz"]].to_parquet(SCR / f"tz_{year}.parquet", index=False)


if __name__ == "__main__":
	main(int(sys.argv[1]) if len(sys.argv) > 1 else 2025)
