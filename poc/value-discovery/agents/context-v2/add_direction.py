"""Step 1b: add the hit direction (Retrosheet `loc`) to the plate-appearance table.

Run from the worktree root:  python3 -I poc/value-discovery/agents/context-v2/add_direction.py

Matches raw Retrosheet plays to scratch/pa.parquet by game and plate-appearance order,
checks the batter id agrees on every matched row, and adds `fdir`: the field a ball in play
(or home run) went to, coded 0 none / unknown, 1 left side, 2 centre, 3 right side, from the
leading fielder digits of `loc` (left: 5, 56, 6, 7, 78, 15; centre: 1, 2, 8, 13, 23, 25 and
other battery codes; right: 3, 34, 4, 9, 89). Writes the fill rate by season to loc_fill.csv.
"""
from __future__ import annotations

import zipfile

import numpy as np
import pandas as pd

from build_pa import SCRATCH, WARDATA, HERE

LEFT = {"5", "56", "6", "7", "78", "15", "57", "16"}
RIGHT = {"3", "34", "4", "9", "89", "14", "36"}


def code(loc: pd.Series) -> np.ndarray:
	d = loc.astype("string").str.extract(r"^(\d+)")[0]
	out = np.where(d.isna(), 0, np.where(d.isin(LEFT), 1, np.where(d.isin(RIGHT), 3, 2)))
	return out.astype(np.int8)


def main() -> None:
	pa = pd.read_parquet(SCRATCH / "pa.parquet")
	pa["k"] = pa.groupby("gid", observed=True).cumcount()
	fdir = np.zeros(len(pa), dtype=np.int8)
	fill = []
	for y in range(1998, 2026):
		with zipfile.ZipFile(WARDATA / "retrosheet" / f"{y}plays.zip") as z:
			r = pd.read_csv(z.open(z.namelist()[0]), usecols=["gid", "batter", "pa", "bip", "hr", "loc", "gametype"], low_memory=False)
		r = r[(r.gametype == "regular") & (r.pa == 1)].copy()
		r["k"] = r.groupby("gid").cumcount()
		r["fdir"] = np.where((r.bip == 1) | (r.hr == 1), code(r["loc"]), 0)
		m = pa.season == y
		sub = pa.loc[m, ["gid", "k", "batter"]].reset_index()
		sub["gid"] = sub.gid.astype(str)
		j = sub.merge(r[["gid", "k", "batter", "fdir"]], on=["gid", "k"], how="left", suffixes=("", "_r"))
		ok = j.batter.astype(str) == j.batter_r.astype(str)
		fdir[j["index"][ok].to_numpy()] = j.fdir[ok].to_numpy()
		b = r[(r.bip == 1) | (r.hr == 1)]
		fill.append({"season": y, "pa_matched_share": round(float(ok.mean()), 5), "bip_hr": len(b), "loc_fill_rate": round(float((b.fdir > 0).mean()), 4)})
		print(fill[-1], flush=True)
	pa["fdir"] = fdir
	pa.drop(columns="k").to_parquet(SCRATCH / "pa.parquet", index=False)
	pd.DataFrame(fill).to_csv(HERE / "loc_fill.csv", index=False)


if __name__ == "__main__":
	main()
