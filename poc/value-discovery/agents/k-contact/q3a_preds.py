"""Stage for question 3: per-stint team totals of WAR v2 and v2.1 and the three targets, per team-season.

Reuses, unchanged and read-only: war-v21's `build21` on war-v2's rows (per-stint: rows are player-games
for that team), and target-principles' `ladder.targets` (N2x neutral BaseRuns+, N0 neutral PythagenPat on
real runs). Predicted wins per 162 = a .2942 team + the WAR earned in that team's games.
Provenance: the call sequence is copied from agents/war-v21/grade21.py (main, first lines).

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q3a_preds.py
Writes scratch/team_pred.parquet
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import AG, SCR  # noqa: E402

sys.path.insert(0, str(AG / "war-v21"))
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402
import v21  # noqa: E402
from v21 import v2  # noqa: E402

KEY = ["season", "team"]
tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "N0", "N2x", "N2"]]
del tg
R = v21.Rows21()
T["v2"] = v2.team_pred(v21.build21(R, v21.V2), T.g).reindex(T.index)
T["v21"] = v2.team_pred(v21.build21(R, v21.v21cfg()), T.g).reindex(T.index)
T["conv"] = T.index.get_level_values("season").map(1.0 / (R.c.rpw + R.c.r_hi * R.c.b_struct)).to_numpy()
for c in ("N2x", "N0", "real"):
	T[c + "_162"] = T[c] * 162 / T.g if c == "real" else T[c]
T.reset_index().to_parquet(SCR / "team_pred.parquet", index=False)
m = (T.index.get_level_values("season") >= 2015) & (T.index.get_level_values("season") != 2020)
rm = lambda x: float(np.sqrt((x ** 2).mean()))
for s in ("v2", "v21"):
	print(s, {c: round(rm((T[c] - T[s])[m]), 3) for c in ("N2x", "N0", "real")}, "| real per 162:", round(rm((T.real_162 - T[s])[m]), 3))
print(T.head(3).to_string())
