"""Shared loading for the game-ledger lab agent. Read-only on $WARDATA; writes only under this folder."""
import pathlib
import numpy as np
import pandas as pd

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
EV = WARDATA / "events"
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
SCR = HERE / "scratch"
OUT.mkdir(exist_ok=True)
SCR.mkdir(exist_ok=True)
YEARS = [y for y in range(1998, 2026)]
RUNS_PER_WIN = 10.0
PHI = 0.5  # fielders' share of the ball-in-play pot: the season WAR default (assemble.py DEFAULT_PHI)
GROUND_THROUGH = {7: ((5, 0.4), (6, 0.6)), 8: ((6, 0.5), (4, 0.5)), 9: ((4, 0.6), (3, 0.4))}


def load_year(y, cols=None):
    return pd.read_parquet(EV / f"{y}.parquet", columns=cols)
