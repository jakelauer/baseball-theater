"""field-vs-pitch: shared helpers.

`rows()` loads war-v21's Rows21 (war-v2's row tables plus v2.1's pieces, unchanged) and attaches this
agent's Statcast fielder tables for 2023-2025 (s1_statcast.py, park rate pooled over the three seasons)
as park mode "pooled3", scaled copies of it ("pooled3x<w>": fielders get w x the measured fielder play,
the pitcher gives up the same w x), and sets the Statcast seasons to 2023-2025.

`cfg(...)` is v2.1's configuration with:
  sc   True  = the Statcast fielder rule (2023-2025) and framing (2024-2025, the seasons zone-model fitted)
  w    Statcast weighting of fielder play (1 = v2.1's rule)
  phi  is set on the Rows object (`set_phi`), because build21 reads it from the season constants; it
       scales both the pitcher's give-up and the fielders' credit, so every value conserves.

v2.2 = v2.1 + leverage-weight's W3-full (per-PA opponent quality), whose per-stint difference from v2.1
does not depend on phi or w (it touches only the batting event and the schedule term). `w3_delta()`
returns it per stint (wins) from leverage-weight's own graded table.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
RES = HERE / "results"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SC3 = (2023, 2024, 2025)
W_GRID = (0.5, 0.75, 1.0, 1.25, 1.5)
PHI_GRID = (0.0, 0.25, 0.465, 0.75, 1.0)
SEED = 20261130
sys.path.insert(0, str(AG / "war-v21"))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

K = ["gid", "team", "player"]


def rows(seasons: list[int] | None = None, wgrid: tuple[float, ...] = (1.0,)) -> v21.Rows21:
	R = v21.Rows21(seasons)
	fs = [(SCR / f"sc_fld_pooled3_{y}.parquet", SCR / f"sc_pit_pooled3_{y}.parquet") for y in SC3 if seasons is None or y in seasons]
	x = pd.concat([pd.read_parquet(a) for a, _ in fs], ignore_index=True)
	gp = pd.concat([pd.read_parquet(b) for _, b in fs], ignore_index=True).rename(columns={"sc_give": "scg_pooled3"})[K + ["scg_pooled3"]]
	own = x[x.pos == 1].rename(columns={"sc_fld": "sco_pooled3"})[K + ["sco_pooled3"]]
	n0 = len(R.pit)
	R.pit = R.pit.merge(gp, on=K, how="left").merge(own, on=K, how="left")
	assert len(R.pit) == n0
	n0 = len(R.fld)
	R.fld = R.fld.merge(x[x.pos > 1].rename(columns={"sc_fld": "scf_pooled3"}), on=K + ["pos"], how="left")
	assert len(R.fld) == n0
	R.pit[["scg_pooled3", "sco_pooled3"]] = R.pit[["scg_pooled3", "sco_pooled3"]].fillna(0.0)
	R.fld["scf_pooled3"] = R.fld.scf_pooled3.fillna(0.0)
	R.sc_unplaced3 = float(x.sc_fld.sum() - R.pit.sco_pooled3.sum() - R.fld.scf_pooled3.sum()) if seasons is None else 0.0
	for w in wgrid:
		if w != 1.0:
			R.pit[f"scg_pooled3x{w}"] = w * R.pit.scg_pooled3
			R.pit[f"sco_pooled3x{w}"] = w * R.pit.sco_pooled3
			R.fld[f"scf_pooled3x{w}"] = w * R.fld.scf_pooled3
	R.sc_seasons = SC3
	R.phi0 = float(R.c.phi.iloc[0])
	return R


def set_phi(R: v21.Rows21, phi: float) -> None:
	R.c["phi"] = phi


def cfg(sc: bool = False, w: float = 1.0) -> dict:
	if not sc:
		return v21.v21cfg()
	return v21.v21cfg(bip="statcast", framing=True, park="pooled3" if w == 1.0 else f"pooled3x{w}")


def w3_delta() -> pd.Series:
	st = pd.read_parquet(AG / "leverage-weight" / "scratch" / "stint.parquet", columns=["season", "team", "player", "v2.1", "W3full"])
	return (st.W3full - st["v2.1"]).set_axis(pd.MultiIndex.from_frame(st[["season", "team", "player"]]))


def boot_ci(f, n: int, draws: int = 1000, seed: int = SEED, groups: np.ndarray | None = None) -> tuple[float, float]:
	"""95% percentile interval of f(index array) over bootstrap resamples of n units (or of `groups`)."""
	rng = np.random.default_rng(seed)
	if groups is None:
		vals = [f(rng.integers(0, n, n)) for _ in range(draws)]
	else:
		ug = np.unique(groups)
		pos = {g: np.flatnonzero(groups == g) for g in ug}
		vals = [f(np.concatenate([pos[g] for g in rng.choice(ug, len(ug))])) for _ in range(draws)]
	vals = np.asarray(vals, float)
	vals = vals[np.isfinite(vals)]
	return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def corr(a: np.ndarray, b: np.ndarray, w: np.ndarray | None = None) -> float:
	if w is None:
		return float(np.corrcoef(a, b)[0, 1])
	w = w / w.sum()
	ma, mb = (w * a).sum(), (w * b).sum()
	return float((w * (a - ma) * (b - mb)).sum() / np.sqrt((w * (a - ma) ** 2).sum() * (w * (b - mb) ** 2).sum()))


def register() -> pd.DataFrame:
	import glob
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro", "name_first", "name_last"], dtype=str) for f in sorted(glob.glob(str(WARDATA / "register" / "people-*.csv")))])
	return reg[reg.key_retro.notna() & reg.key_mlbam.notna()].drop_duplicates("key_retro").set_index("key_retro")
