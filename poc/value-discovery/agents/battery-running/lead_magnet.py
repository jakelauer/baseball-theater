"""2025 sanity leaderboards for the runner side: pickoff throws drawn per opportunity
above average (crossed model, 2025 only) and the runner-threat credit moved from the
batters behind him (slope 0.055 runs per PA per unit of threat, the mean of the
train and test estimates in magnet_bat_opps2.txt). Writes out/lead_magnet.txt."""
import json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
SL = 0.055
d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
tr = json.load(open(f"{SCR}/steal_tune_train.json"))["train"]
CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
COLS = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s"}
x = d[d.season == 2025].reset_index(drop=True)
ea = fit(x, "att", None, {k: (c, tr["lam_att"][k]) for k, c in COLS.items()}, CTX)[0]["runner"]
et = fit(x, "thr", None, {k: (c, {"runner": 11, "pitcher": 33, "catcher": 273, "batter": 408, "bteam": 297}[k]) for k, c in COLS.items()}, CTX)[0]["runner"]
b = pd.read_parquet(f"{SCR}/bat_opps2.parquet"); b = b[b.season == 2025]
pas = b.groupby("runner").size()
nm = names()
n = x.groupby("runner").size()
t = pd.DataFrame({"name": n.index.map(nm), "opps": n, "throws_drawn_above_avg_per_opp": et.reindex(n.index).round(3),
                  "threat": ea.reindex(n.index).round(3), "pa_behind": pas.reindex(n.index)}).dropna()
t["threat_credit_runs"] = (SL * t.threat * t.pa_behind).round(2)
t = t[t.opps >= 60]
with open(f"{OUT}/lead_magnet.txt", "w") as f:
	for col in ["throws_drawn_above_avg_per_opp", "threat_credit_runs"]:
		s = t.sort_values(col)
		f.write(f"\n2025 runners by {col} (>= 60 opportunities), top/bottom 10:\n" + pd.concat([s.tail(10)[::-1], s.head(10)]).to_string(index=False) + "\n")
print(open(f"{OUT}/lead_magnet.txt").read())
