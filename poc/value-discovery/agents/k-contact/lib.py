"""Shared paths and helpers for the k-contact agent (strikeout hitters versus contact hitters)."""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
RES = HERE / "results"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SEED = 20261130
YEARS = list(range(1998, 2026))
FIT = [y for y in YEARS if y <= 2014]
TEST = [y for y in YEARS if y >= 2015 and y != 2020]
ERAS = {"1998-2014": (1998, 2014), "2015-2022": (2015, 2022), "2023-2025": (2023, 2025)}
BASES = ["---", "1--", "-2-", "12-", "--3", "1-3", "-23", "123"]  # bases bitmask 0..7 (bit0 = first)


def era_of(season) -> np.ndarray:
	s = np.asarray(season)
	return np.where(s <= 2014, "1998-2014", np.where(s <= 2022, "2015-2022", "2023-2025"))


def state_name(s: int) -> str:
	return f"{BASES[s // 3]} {s % 3} out"


def ci(x, lo=2.5, hi=97.5) -> list[float]:
	x = np.asarray(x, dtype=float)
	x = x[np.isfinite(x)]
	return [round(float(np.percentile(x, lo)), 4), round(float(np.percentile(x, hi)), 4)]


def load_pa(years=YEARS, cols=None) -> pd.DataFrame:
	return pd.concat([pd.read_parquet(SCR / f"pa_{y}.parquet", columns=cols) for y in years], ignore_index=True)


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
	return np.linalg.lstsq(X, y, rcond=None)[0]


def corr(a, b) -> float:
	a, b = np.asarray(a, float), np.asarray(b, float)
	m = np.isfinite(a) & np.isfinite(b)
	return float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 2 else float("nan")
