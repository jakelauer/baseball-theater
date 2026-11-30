"""P-R1, part 3: does a pitch-mix change at a move (coaching/usage) explain movers' change in last-pitch value?

Run from the worktree root after pr1_movers.py and pr4a_catcher_anatomy.py:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr1c_mix_link.py

Pitchers with 500+ Savant pitches in both 2024 and 2025 and one team each season (mix change = share of
pitches re-allocated between pitch types). Joined to the 2024->2025 pairs of pr1 (300+ BF both seasons).
Tests: (a) movers change mix more than stayers; (b) among movers, corr(mix change, |change in last-pitch
value|) and the share of movers' change variance that mix change explains, vs stayers. Small n: an
exploratory check, labelled so. Stability assumption: none beyond the pairing itself.
"""
import glob
from pathlib import Path
import numpy as np
import pandas as pd

WAR = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = Path("poc/value-discovery/agents/residual-player")
RNG = np.random.default_rng(17)
cats = pd.read_parquet(HERE / "scratch/pa.parquet", columns=["pitcher"], filters=[("season", "==", 2025)]).pitcher.cat.categories
reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
mix = pd.read_parquet(HERE / "scratch/mix_change.parquet")
mix["retro"] = mix.index.map(reg)
rows = []
for comp in ("last", "last_nb", "last_res", "battle"):
	p = pd.read_parquet(HERE / f"scratch/pairs_pitcher_{comp}.parquet")
	p = p[p.season == 2024].copy()
	p["retro"] = np.asarray(cats)[p.player.to_numpy()]
	q = p.merge(mix, on="retro", how="inner")
	q["dv"] = q.raw_n - q.raw
	for grp, m in (("movers", q.mover_x if "mover_x" in q else q.mover), ("stayers", ~(q.mover_x if "mover_x" in q else q.mover))):
		r = q[m.to_numpy()]
		x, z = r.mix_change.to_numpy(), np.abs(r.dv.to_numpy())
		bs = [np.corrcoef(x[i], z[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(2000))]
		rows.append(dict(comp=comp, group=grp, n=len(r), r_mix_absdelta=np.corrcoef(x, z)[0, 1], lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
						 share_var_absdelta=np.corrcoef(x, z)[0, 1] ** 2))
t = pd.DataFrame(rows)
t.round(3).to_csv(HERE / "results/pr1_mix_link.csv", index=False)
print(t.round(3).to_string())
