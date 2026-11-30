"""Variant: add the FIELDING team-season (pitching coach / manager policy) as a sixth
crossed factor in the attempt and runs models (train 1998-2014), to see how much of
the catcher's deterrence is team policy. Writes out/steal_team.txt."""
import json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/steal_team.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
COLS = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s", "fteam": "pt_s"}
MIN = {"runner": 40, "pitcher": 80, "catcher": 300, "batter": 80, "bteam": 400, "fteam": 400}
for era, ys in [("train", TRAIN), ("test", TEST)]:
	sub = d[d.season.isin(ys)].reset_index(drop=True)
	for y in ["att", "rv"]:
		vc = varcomp(sub, y, None, {k: (c, 1) for k, c in COLS.items()}, CTX, MIN)
		s, ci = share(vc["pitcher"], vc["catcher"])
		P(f"[{era} {y}] with fielding team-season factor: " + ", ".join(f"{k} tau={np.sqrt(max(v[0],0)):.5f} (r={v[1]:.2f})" for k, v in vc.items())
		  + f"; pitcher share {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}]")
