"""Independent re-derivation of the 'missing defensive mirror' (residual-team T1, outliers O12/O13).

Own definitions, written from the war-v2 SPEC text, not from its code:
  leftover of a plate appearance = dre - mean(dre | season, event, base-out state)
  dp piece = mean(dre | season, event, state, gdp flag) - mean(dre | season, event, state), on states with a runner
  adv piece = rest of the leftover with runners on;  alone = leftover with bases empty
  state-sequencing = mean(dre | season, event, state) - mean(dre | season, event)   (what a linear weight ignores)
Per team-season: offence sums (own PAs) and defence sums (opponents' PAs against the team).
Writes scratch/mirror_ts.parquet. Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-residual/a_mirror.py
"""
import pathlib
import numpy as np, pandas as pd
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
OUT = pathlib.Path(__file__).resolve().parent / "scratch"
rows = []
for y in range(1998, 2026):
	d = pd.read_parquet(EV / f"{y}.parquet", columns=["pa", "ev", "s_pre", "gdp", "dre", "batteam", "pitteam", "br1_pre", "br2_pre", "br3_pre", "runs"])
	allruns = d.groupby("batteam").runs.sum()
	d = d[d.pa == 1].copy()
	on = d[["br1_pre", "br2_pre", "br3_pre"]].notna().any(axis=1).to_numpy()
	m_es = d.groupby(["ev", "s_pre"]).dre.transform("mean")
	m_e = d.groupby("ev").dre.transform("mean")
	m_esg = d.groupby(["ev", "s_pre", "gdp"]).dre.transform("mean")
	left = d.dre - m_es
	dp = np.where(on, m_esg - m_es, 0.0)
	d["left"] = left; d["dp"] = dp; d["adv"] = np.where(on, left - dp, 0.0); d["alone"] = np.where(on, 0.0, left)
	d["seq"] = m_es - m_e; d["lw"] = m_e
	cols = ["left", "dp", "adv", "alone", "seq", "lw", "dre"]
	o = d.groupby("batteam")[cols].sum().add_prefix("o_")
	a = d.groupby("pitteam")[cols].sum().add_prefix("d_")
	t = o.join(a); t["season"] = y; t["rs_pbp"] = allruns
	t.index.name = "team"; rows.append(t.reset_index())
	print(y, "league leftover sum %.2e" % d.left.sum(), flush=True)
ts = pd.concat(rows, ignore_index=True)
ts.to_parquet(OUT / "mirror_ts.parquet", index=False)
print(ts[["o_left", "o_dp", "o_adv", "o_alone"]].std())
