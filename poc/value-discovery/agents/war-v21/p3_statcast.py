"""WAR v2.1, stage 3 (correction 3): park adjustment of fielder play under the Statcast rule.

Copied from war-v2's `s3_statcast.bip` (agents/war-v2/s3_statcast.py; the method and the stage
table are play-validate-bip's, the park step adv-bip's), with the park step made switchable:

  none     fielder play in full, no park part removed (what adv-bip warned against)
  season   v2's rule: park rate per ball from VISITING defences in that season only, shrunk
  pooled   v2.1: the same rate from visiting defences pooled over 2024 and 2025 (adv-bip:
           "park effects especially need several seasons"), shrunk with the pooled counts

The park part taken off the fielders stays with the pitcher (his run-park term already covers
the park), so it is booked once. Conserving per ball: fielders' credit = pitcher's give-up.
Writes scratch/sc_{fld,pit}_<mode>_<season>.parquet and results/park.json.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/p3_statcast.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
V2S = HERE.parent / "war-v2" / "scratch"
SCR = HERE / "scratch"
YEARS = (2024, 2025)


def load(year: int) -> pd.DataFrame:
	d = pd.read_parquet(V2S / f"stages_{year}.parquet")
	return d[d.inpark].reset_index(drop=True)


def rf_of(d: pd.DataFrame) -> np.ndarray:
	return (d.made.to_numpy().astype(float) - d.p.to_numpy()) * (d.vh - d.vo).to_numpy()


def shrunk_rate(home: np.ndarray, rf: np.ndarray, vis: np.ndarray) -> tuple[pd.Series, float, dict]:
	g = pd.DataFrame({"home": home[vis], "rf": rf[vis]}).groupby("home").rf.agg(["mean", "size"])
	s2 = float(np.var(rf[vis]))
	grand = float(rf[vis].mean())
	tau2 = max(float(np.var(g["mean"])) - float((s2 / g["size"]).mean()), 0.0)
	rate = grand + (g["mean"] - grand) * tau2 / (tau2 + s2 / g["size"])
	return rate, grand, {"true SD per ball": round(tau2 ** 0.5, 5), "chance SD per ball": round(float((s2 / g["size"]).mean()) ** 0.5, 5), "most hurt": rate.idxmin(), "most helped": rate.idxmax()}


def credit(d: pd.DataFrame, park: np.ndarray, year: int, mode: str) -> dict:
	"""war-v2's variant-B allocation, then the park part removed; writes the two tables."""
	delta = (d.vh - d.vo).to_numpy()
	made = d.made.to_numpy().astype(float)
	p = d.p.to_numpy()
	rf = (made - p) * delta
	pj = d[[f"p{j}" for j in range(1, 10)]].to_numpy()
	firstf = d.firstf.fillna(0).astype(int).to_numpy()
	madej = np.zeros_like(pj)
	for j in range(1, 10):
		madej[:, j - 1] = (made == 1) & (firstf == j)
	no_ff = (made == 1) & (madej.sum(axis=1) == 0)
	share = pj / np.where(pj.sum(axis=1) > 0, pj.sum(axis=1), 1.0)[:, None]
	share = np.where((pj.sum(axis=1) > 0)[:, None], share, np.full_like(pj, 1 / 9.0))
	madej[no_ff] = share[no_ff]
	credB = (madej * (1 - p)[:, None] - (1 - made)[:, None] * pj) * delta[:, None]
	credB += (rf - credB.sum(axis=1))[:, None] * share
	adj = rf - park
	adj -= adj.mean()
	credB += (adj - rf)[:, None] * share
	assert np.abs(credB.sum(axis=1) - adj).max() < 1e-9
	parts = []
	for j in range(1, 10):
		who = d.pitcher if j == 1 else d[f"f{j}"]
		parts.append(pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": who, "pos": j, "sc_fld": credB[:, j - 1]}))
	fl = pd.concat(parts).groupby(["gid", "team", "player", "pos"], sort=False).sc_fld.sum().reset_index()
	fl.to_parquet(SCR / f"sc_fld_{mode}_{year}.parquet", index=False)
	pt = pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": d.pitcher, "sc_give": adj, "sc_n": 1}).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	pt.to_parquet(SCR / f"sc_pit_{mode}_{year}.parquet", index=False)
	ts = pd.Series(adj).groupby(d.pitteam.to_numpy()).sum()
	pk = pd.Series(park - park.mean()).groupby(d.pitteam.to_numpy()).sum()
	return {"team-season SD of fielder play (runs)": round(float(ts.std()), 2), "team-season SD of the park part removed (runs)": round(float(pk.std()), 2)}


def main() -> None:
	SCR.mkdir(exist_ok=True)
	D = {y: load(y) for y in YEARS}
	out = {}
	# pooled visiting-defence rates
	home = np.concatenate([D[y].gid.str[:3].to_numpy() for y in YEARS])
	rf = np.concatenate([rf_of(D[y]) for y in YEARS])
	vis = np.concatenate([D[y].pitteam.to_numpy() != D[y].gid.str[:3].to_numpy() for y in YEARS])
	prate, pgrand, pinfo = shrunk_rate(home, rf, vis)
	out["pooled 2024-25 park rate"] = pinfo
	rates = {}
	for y in YEARS:
		d = D[y]
		h = d.gid.str[:3].to_numpy()
		r = rf_of(d)
		v = d.pitteam.to_numpy() != h
		srate, sgrand, sinfo = shrunk_rate(h, r, v)
		rates[y] = srate
		out[f"{y} season park rate"] = sinfo
		out[f"{y} none"] = credit(d, np.zeros(len(d)), y, "none")
		out[f"{y} season"] = credit(d, pd.Series(h).map(srate).fillna(sgrand).to_numpy(), y, "season")
		out[f"{y} pooled"] = credit(d, pd.Series(h).map(prate).fillna(pgrand).to_numpy(), y, "pooled")
		# season mode must equal war-v2's own table
		mine = pd.read_parquet(SCR / f"sc_pit_season_{y}.parquet").sc_give.sum(), pd.read_parquet(SCR / f"sc_fld_season_{y}.parquet")
		v2f = pd.read_parquet(V2S / f"sc_fld_{y}.parquet")
		m = mine[1].merge(v2f, on=["gid", "team", "player", "pos"], suffixes=("", "_v2"))
		out[f"{y} season mode vs war-v2's own table, largest abs per row (runs)"] = float((m.sc_fld - m.sc_fld_v2).abs().max())
		assert len(m) == len(v2f) and out[f"{y} season mode vs war-v2's own table, largest abs per row (runs)"] < 1e-9
	# year-to-year agreement of the single-season rates (how much of a one-season park rate is noise)
	a, b = rates[2024].align(rates[2025], join="inner")
	out["single-season park rates, 2024 vs 2025 correlation over parks"] = round(float(np.corrcoef(a, b)[0, 1]), 3)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "park.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
