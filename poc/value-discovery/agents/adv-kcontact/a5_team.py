"""adv-kcontact team-style slopes, own regression code and own team K rates (from raw Retrosheet, a1_build.py).
Uses as INPUT the per-stint v2 / v2.1 team totals and the targets (N2x, N0, actual) that k-contact's q3a_preds.py
built with war-v21's and target-principles' code (k-contact/scratch/team_pred.parquet, read-only): the v2
system itself is not rebuilt here. Residual = target - credited wins (per 162). Slopes: wins per SD of
season-centred team K rate (SD from fit-era team-seasons). Bootstrap: 1000 resamples of team-seasons.
2020 excluded. Also: staff slope with alternative quality controls (runs allowed per game, season-centred;
credited wins), and a placebo using v2.1.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a5_team.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
rng = np.random.default_rng(17)
T = pd.read_parquet(HERE.parent / "k-contact" / "scratch" / "team_pred.parquet")
T = T[T.season != 2020].copy()
rows = []
for y in sorted(T.season.unique()):
	d = pd.read_parquet(SCR / f"pa_{y}.parquet", columns=["gid", "batteam", "cls", "runs"])
	d["pitteam"] = d.gid.str[:3]
	# pitteam: the fielding team = home team when the batting team is the visitor; derive from the game id + batting team
	home = d.gid.str[:3]
	# visiting team per game
	vis = d[d.batteam != home].groupby("gid").batteam.first()
	d["fld"] = np.where(d.batteam == home, d.gid.map(vis), home)
	k = (d.cls == "K").astype(float)
	o = d.assign(k=k).groupby("batteam").agg(k_off=("k", "mean"), rs=("runs", "sum"))
	p = d.assign(k=k).groupby("fld").agg(k_def=("k", "mean"), ra=("runs", "sum"))
	t = o.join(p)
	t["season"] = y
	rows.append(t.rename_axis("team").reset_index())
F = pd.concat(rows)
M = T.merge(F, on=["season", "team"], how="left")
print("match rate", M.k_off.notna().mean(), M.k_def.notna().mean(), len(M))
for c in ("k_off", "k_def"):
	M[c + "_c"] = M[c] - M.groupby("season")[c].transform("mean")
M["ra_c"] = (M.ra / M.g) - M.groupby("season").ra.transform(lambda s: s.mean()) / M.g
M["fit"] = M.season <= 2014
for c in ("k_off_c", "k_def_c", "ra_c"):
	M[c] = M[c] / M.loc[M.fit, c].std()
M["v2c"] = M.v2 - 81


def slopes(x, y, X):
	A = np.column_stack([np.ones(len(y))] + X)
	return np.linalg.lstsq(A, y, rcond=None)[0][1:]


out = {"match_rate": float(M.k_off.notna().mean()), "sd_k_off_fit": float((M.k_off - M.groupby("season").k_off.transform("mean"))[M.fit].std())}
for sysn in ("v2", "v21"):
	for tgt in ("N2x", "N0", "real"):
		M["res"] = M[tgt] - M[sysn]
		for era, sel in (("fit 1998-2014", M.fit), ("test 2015-2025", ~M.fit), ("2023-2025", M.season >= 2023)):
			x = M[sel]
			for spec, cols in (("K offence alone", ["k_off_c"]), ("K staff alone", ["k_def_c"]), ("K staff + RA/game", ["k_def_c", "ra_c"]), ("K staff + credited wins", ["k_def_c", "v2c"])):
				if sysn == "v21" and spec != "K offence alone" and spec != "K staff alone":
					continue
				y = x.res.to_numpy()
				Xs = [x[c].to_numpy() for c in cols]
				b = slopes(None, y, Xs)
				bs = []
				for _ in range(1000):
					k = rng.integers(0, len(y), len(y))
					bs.append(slopes(None, y[k], [z[k] for z in Xs])[0])
				out[f"{sysn} | {tgt} | {era} | {spec}"] = [round(float(b[0]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3), int(len(y))]
for k, v in out.items():
	print(k, v)
(HERE / "results" / "a5_team.json").write_text(json.dumps(out, indent=1))
