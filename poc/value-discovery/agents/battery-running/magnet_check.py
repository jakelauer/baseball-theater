"""Robustness of the runner-threat effect on the batter (train 1998-2014 only):
(a) PAs where the runner stayed on first throughout (no steal, pickoff or advance),
    which removes the 'first base opened up' route, biased against long PAs;
(b) all PAs, intentional walks dropped. Same threat measure and model as magnet.py.
Writes out/magnet_check.txt."""
import json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/magnet_check.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
tr = json.load(open(f"{SCR}/steal_tune_train.json"))["train"]
CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
COLS = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s"}
FA = {k: (c, tr["lam_att"][k]) for k, c in COLS.items()}
sub = d[d.season.isin(TRAIN)].reset_index(drop=True)
odd = odd_day(sub) == 1
th = {1: fit(sub[~odd], "att", None, FA, CTX)[0]["runner"], 0: fit(sub[odd], "att", None, FA, CTX)[0]["runner"]}
b = pd.read_parquet(f"{SCR}/bat_opps2.parquet")
b = b[b.season.isin(TRAIN)].reset_index(drop=True)
b["odd"] = odd_day(b)
b["threat"] = np.where(b.odd == 1, b.runner.map(th[1]), b.runner.map(th[0]))
b["threat"] = b.threat.fillna(0.0)
b["yval"] = b.groupby(["season", "ev0"]).dre.transform("mean")
b["bb"] = (b.walk == 1).astype(float); b["kk"] = (b.k == 1).astype(float)
b["inplay"] = (b.bip == 1).astype(float)
b["hand"] = b.bathand + b.pithand
BF = {"batter": ("batter", 300.0), "pitcher": ("pitcher", 300.0)}
BCTX = ["season", "outs_pre", "r3", "inn_b", "sc_b", "hand"]
def slope(df, y, label, B=300):
	_, fy, _ = fit(df, y, None, BF, BCTX); _, fx, _ = fit(df, "threat", None, BF, BCTX)
	ry = df[y].to_numpy(float) - fy; rx = df.threat.to_numpy(float) - fx
	g = pd.DataFrame({"r": df.runner.values, "xy": rx * ry, "xx": rx * rx}).groupby("r").sum()
	rng = np.random.default_rng(3)
	bs = [g.xy.values[ix].sum() / g.xx.values[ix].sum() for ix in (rng.integers(0, len(g), len(g)) for _ in range(B))]
	P(f"  {label} {y}: slope {g.xy.sum()/g.xx.sum():+.4f} [{np.percentile(bs,2.5):+.4f}, {np.percentile(bs,97.5):+.4f}] n={len(df)}")
P(f"share of PAs where the runner moved: {b.runner_moved.mean():.3f}")
s1 = b[~b.runner_moved].reset_index(drop=True)
for y in ["yval", "bb", "kk", "inplay"]:
	slope(s1, y, "runner stayed on first")
s2 = b[b.ev0 != "IBB"].reset_index(drop=True)
for y in ["yval", "bb"]:
	slope(s2, y, "all PAs, no IBB")
