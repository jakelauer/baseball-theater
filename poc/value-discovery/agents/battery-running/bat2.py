"""Batter-outcome table keyed on the state at the START of the PA (runner on first,
second open), with the batter's outcome from the PA's final row whatever happened to
the runner in between. (opps.py's bat_opps used the final row's state, which drops
PAs in which the runner stole and so favours short PAs behind fast runners: a
selection bias.) PAs that end with no batter outcome (third out on the bases) are
dropped and counted. Writes scratch/bat_opps2.parquet."""
import numpy as np, pandas as pd
from lib import SCR, load

WAR = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
out = []
for y in range(1998, 2026):
	d = load([y], ["pa_id", "season", "date", "gid", "pa", "br1_pre", "br2_pre", "br3_pre", "batter", "pitcher", "bathand", "pithand",
	               "outs_pre", "inning", "top_bot", "score_v", "score_h", "ground", "bip", "single", "loc", "dre", "k", "walk", "batteam", "pitteam"])
	d["ev0"] = pd.read_parquet(f"{WAR}/events/{y}.parquet", columns=["ev0"]).ev0.values
	f = d.groupby("pa_id").head(1)
	f = f[f.br1_pre.notna() & f.br2_pre.isna()]
	last = d.groupby("pa_id").tail(1)
	last = last[last.pa == 1].set_index("pa_id")
	keep = f.pa_id[f.pa_id.isin(last.index)]
	s = f.set_index("pa_id").loc[keep]
	l = last.loc[keep]
	diff = np.where(s.top_bot == 0, s.score_v - s.score_h, s.score_h - s.score_v)
	t = pd.DataFrame({"season": y, "date": s.date.values, "gid": s.gid.values, "runner": s.br1_pre.values, "batter": l.batter.values,
	                  "pitcher": s.pitcher.values, "bathand": l.bathand.values, "pithand": s.pithand.values, "outs_pre": s.outs_pre.values,
	                  "r3": s.br3_pre.notna().astype(np.int8).values,
	                  "inn_b": np.select([s.inning <= 6, s.inning <= 8], [0, 1], 2), "sc_b": np.clip(diff, -4, 4),
	                  "ev0": l.ev0.values, "ground": l.ground.values, "bip": l.bip.values, "single": l.single.values, "loc": l["loc"].values,
	                  "k": l.k.values, "walk": l.walk.values, "dre": l.dre.values,
	                  "runner_moved": (l.br1_pre.values != s.br1_pre.values)})
	out.append(t)
	print(y, len(f), "kept", len(t), "no batter outcome", len(f) - len(t), flush=True)
pd.concat(out, ignore_index=True).to_parquet(f"{SCR}/bat_opps2.parquet", index=False)
