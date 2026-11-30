"""Player-level discriminator for the pitcher ball-in-play seam: year-to-year carry-over of D (what ours
gives a pitcher beyond FIP-type credit) for pitchers who stayed with the same club vs changed clubs.
World A (D is the pitcher's): both carry over alike. World B (D's persistent part is his fielders'):
changed-club carry-over ~0. Same generator and calibration as stability_sim.py; 10 draws per world.

Run from the worktree root:  python3 -I poc/value-discovery/agents/adv-roster/sim_discriminator.py
"""
import json
import os
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path.cwd() / "poc/value-discovery/agents/adv-roster"))
import stability_sim as S  # noqa: E402

ps, tg = S.load()
cal, real = S.calibrate(ps)
r1 = S.R1(ps, tg)
rows = r1.rows
players = rows.player.unique()
pid = pd.Index(players).get_indexer(rows.player)
pa, outs = rows.pa.to_numpy(float), rows.outs.to_numpy(float)
tkey = [rows.season, rows.team]
tsum = lambda v: pd.Series(v).groupby(tkey).transform("sum").to_numpy()
out_sh = outs / np.maximum(tsum(outs), 1)
rng = np.random.default_rng(S.SEED + 1)
res = {"real": {k: v for k, v in real.items() if k.startswith("D")}}
for world in ("A", "B"):
	vals = []
	for _ in range(10):
		cen_pt = r1.real.outs.to_numpy()
		if world == "A":
			cc = pd.Series(r1.real.D.to_numpy() - cen_pt * r1.real.season.map(r1.lgrate["D"]).to_numpy()).groupby(rows.player.to_numpy()).sum().reindex(players).to_numpy()
			pt = pd.Series(cen_pt).groupby(rows.player.to_numpy()).sum().reindex(players).to_numpy()
			vt, s2 = cal["D"]["var_t"], cal["D"]["sigma2"]
			pv = 1 / (1 / vt + pt / s2)
			t = pv * cc / s2 + rng.normal(0, 1, len(players)) * np.sqrt(pv)
			D = outs * t[pid] + rng.normal(0, 1, len(outs)) * np.sqrt(s2 * outs)
		else:
			var_u = cal["D"]["var_t"] * np.mean(tsum(outs ** 2)) / np.mean(tsum(pa ** 2))
			u = rng.normal(0, np.sqrt(var_u), len(players))[pid]
			D = out_sh * tsum(pa * u) + rng.normal(0, 1, len(outs)) * np.sqrt(cal["D"]["sigma2"] * outs)
		syn = ps[["season", "team", "fr", "player", "pa", "outs"]].copy()
		syn["H"], syn["F"], syn["D"] = 0.0, 0.0, D
		syn["H"] = rng.normal(0, 1, len(syn)) * 1e-3  # unused components, kept non-degenerate
		syn["F"] = rng.normal(0, 1, len(syn)) * 1e-3
		_, disc = S.calibrate(syn)
		vals.append((disc["D same team"]["yty_r"], disc["D changed team"]["yty_r"]))
	v = np.array(vals)
	res[world] = {"same team r mean": round(float(v[:, 0].mean()), 3), "changed team r mean": round(float(v[:, 1].mean()), 3),
		"changed range": [round(float(v[:, 1].min()), 3), round(float(v[:, 1].max()), 3)]}
print(json.dumps(res, indent=1))
(pathlib.Path.cwd() / "poc/value-discovery/agents/adv-roster/results/sim_discriminator.json").write_text(json.dumps(res, indent="\t") + "\n")
