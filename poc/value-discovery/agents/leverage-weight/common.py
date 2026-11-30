"""leverage-weight: shared helpers (paths, per-season plate-appearance table, opponent-quality model).

Everything reads the prior study's processed plays (`$WARDATA/events/<year>.parquet`, read-only) and
war-v2 / war-v21's row tables, never re-downloads anything. Run scripts from the worktree root.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
RES = HERE / "results"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
EV = WARDATA / "events"
YEARS = list(range(1998, 2026))
FIT_END = 2014
CLASSES = ("K", "BB", "HR", "1B", "XB", "O")  # event classes for the odds-ratio (log5) model

PA_COLS = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f", "bathand", "pithand", "pa", "ev0", "dre",
	"k", "walk", "iw", "hbp", "hr", "single", "double", "triple", "li", "we_pre_bat", "score_v", "score_h", "br1_pre", "br2_pre", "br3_pre",
	"f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9"]


def load_season(y: int, cols: list[str] | None = None) -> pd.DataFrame:
	d = pd.read_parquet(EV / f"{y}.parquet", columns=cols or PA_COLS)
	return d.reset_index(drop=True)


def add_lw(d: pd.DataFrame) -> pd.DataFrame:
	"""Season linear weight of each plate appearance's event: mean run-expectancy change of that event
	over the season's plate appearances (exactly the prior study's `lw`, credit.pooled_tables)."""
	pa = d.pa == 1
	lw = d[pa].groupby("ev0").dre.mean()
	d["lw"] = np.where(pa, d.ev0.map(lw).fillna(0.0), 0.0)
	return d


def ev_class(d: pd.DataFrame) -> np.ndarray:
	c = np.full(len(d), "O", dtype=object)
	c[(d.single == 1).to_numpy()] = "1B"
	c[((d.double + d.triple) > 0).to_numpy()] = "XB"
	c[(d.hr == 1).to_numpy()] = "HR"
	c[((d.walk + d.iw + d.hbp) > 0).to_numpy()] = "BB"
	c[(d.k == 1).to_numpy()] = "K"
	return c


def position_pitchers(y: int, d: pd.DataFrame) -> set[str]:
	"""Position players pitching, r2-drift's rule: under 60 batters faced in the season as a pitcher and
	30+ plate appearances as a batter (keeps two-way players such as Ohtani out)."""
	pa = d[d.pa == 1]
	bf = pa.groupby("pitcher").size()
	hp = pa[pa.bat_f != 1].groupby("batter").size()
	return set(bf[bf < 60].index) & set(hp[hp >= 30].index)


def logo_rates(pa: pd.DataFrame, who: str, onehot: np.ndarray, group: np.ndarray, k: float) -> np.ndarray:
	"""Leave-one-game-out class rates for the player in column `who`, shrunk toward his group's season rate
	with `k` plate appearances of prior. onehot: (n, C) indicators. group: per-row group label.
	Returns (n, C) rates that use none of this game's plate appearances."""
	key = pa[who].to_numpy()
	gkey = pa.gid.to_numpy()
	df = pd.DataFrame(onehot, columns=range(onehot.shape[1]))
	df["n"] = 1.0
	df["p"], df["g"] = key, gkey
	tot = df.groupby("p").sum(numeric_only=True)
	gm = df.groupby(["p", "g"]).sum(numeric_only=True)
	T = tot.reindex(key).to_numpy()
	G = gm.reindex(pd.MultiIndex.from_arrays([key, gkey])).to_numpy()
	other = T - G
	gr = pd.DataFrame(onehot).groupby(group).mean()
	prior = gr.reindex(group).to_numpy()
	return (other[:, :-1] + k * prior) / (other[:, -1:] + k)


def logo_mean(pa: pd.DataFrame, who: str, y: np.ndarray, group: np.ndarray, k: float) -> np.ndarray:
	"""Leave-one-game-out mean of y for the player in `who`, shrunk toward his group's season mean."""
	return logo_rates(pa, who, y[:, None], group, k)[:, 0]


def log5(pb: np.ndarray, pp: np.ndarray, plg: np.ndarray) -> np.ndarray:
	"""Odds-ratio (log5) combination of a batter's and a pitcher's class rates against the league's."""
	x = pb * pp / plg
	return x / x.sum(axis=1, keepdims=True)
