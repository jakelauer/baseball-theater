"""Does deadline-ledger's Q1 hitter result (ours carries over better than rWAR stints) come from shared
arithmetic? The outcome (batting + running runs per PA) is literally ours' batting component. Compare,
for the same movers, ours' full rate with ours' batting-only rate and with ours minus batting (fielding,
position): if the non-batting parts only add noise to this outcome, any system with a bigger or
differently-built non-batting part (rWAR: DRS fielding, its own positional terms and run values) loses
for reasons unrelated to attribution.

Run from the worktree root:  python3 -I poc/value-discovery/agents/adv-roster/q1_hitter_check.py
Inputs (read-only): deadline-ledger/scratch/full.parquet (per season-team-player build) and pg.parquet.
"""
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path.cwd()
DL = ROOT / "poc/value-discovery/agents/deadline-ledger/scratch"
f = pd.read_parquet(DL / "full.parquet", columns=["season", "team", "player", "pa", "bat_lw_raa", "br_raa", "war_pos_seq", "rep_pos"])
pg = pd.read_parquet(DL / "pg.parquet", columns=["season", "team", "player", "date"])
st = pg.groupby(["season", "player", "team"]).date.agg(["min", "max"]).reset_index()
n = st.groupby(["season", "player"]).team.transform("size")
st = st[n == 2].sort_values(["season", "player", "min"])
a, b = st.groupby(["season", "player"]).head(1), st.groupby(["season", "player"]).tail(1)
m = a.merge(b, on=["season", "player"], suffixes=("1", "2"))
m = m[m.max1 < m.min2]
fi = f.set_index(["season", "team", "player"])
s1 = fi.reindex(pd.MultiIndex.from_arrays([m.season, m.team1, m.player])).reset_index(drop=True)
s2 = fi.reindex(pd.MultiIndex.from_arrays([m.season, m.team2, m.player])).reset_index(drop=True)
ok = (s1.pa >= 150) & (s2.pa >= 150)
s1, s2 = s1[ok], s2[ok]
y = (s2.bat_lw_raa + s2.br_raa) / s2.pa
rates = {"ours full (war_pos_seq)": s1.war_pos_seq / (s1.pa + 200), "ours batting+running only": (s1.bat_lw_raa + s1.br_raa) / (s1.pa + 200),
	"ours minus batting (fielding, position, replacement)": (s1.war_pos_seq - (s1.bat_lw_raa + s1.br_raa) / 10.0) / (s1.pa + 200)}
rng = np.random.default_rng(5)
idx = rng.integers(0, len(y), (2000, len(y)))
out = {"n_movers": int(ok.sum())}
base = None
for k, x in rates.items():
	x, yy = x.to_numpy(), y.to_numpy()
	r = float(np.corrcoef(x, yy)[0, 1])
	bs = np.array([np.corrcoef(x[i], yy[i])[0, 1] for i in idx])
	out[k] = [round(r, 3)] + list(np.percentile(bs, [2.5, 97.5]).round(3))
	if base is None:
		base = bs
	else:
		out[k + " minus ours full"] = list(np.percentile(bs - base, [2.5, 50, 97.5]).round(3))
print(json.dumps(out, indent=1))
(ROOT / "poc/value-discovery/agents/adv-roster/results/q1_hitter_check.json").write_text(json.dumps(out, indent="\t") + "\n")
