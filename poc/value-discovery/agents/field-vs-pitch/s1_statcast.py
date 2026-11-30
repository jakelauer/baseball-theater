"""field-vs-pitch, stage 1: the Statcast fielder rule for 2023-2025, and a per-ball ledger of run prevention.

(1) Fielder credit. The arithmetic is war-v21's p3_statcast.credit (itself war-v2's s3_statcast.bip),
    copied: fielder play RF = (out made - chance of an out) x (value of a hit - value of an out),
    allocated per fielder by play-validate-bip's variant B, the park part removed first. The park
    rate per ball is measured on VISITING defences pooled over 2023-2025 (v2.1 pools 2024-25; a
    third season is the natural extension, adv-bip: "park effects especially need several seasons").
    The pitcher gives up exactly the fielders' credit; conserving per ball.
    Writes scratch/sc_{fld,pit}_pooled3_<season>.parquet (same layout as war-v21's tables).

(2) Per-ball ledger for the run-prevention split (question 2). For every tracked ball in play (home
    runs are in part (a), with strikeouts, walks and hit batters), from the defence's side (+ = runs saved):
        contact    -(q_in - mean in-park value)       what the exit velocity and launch angle were worth
        direction  -(p*vo + (1-p)*vh - q_in)          what the spray angle (and batter side) added
        fielders   RF minus the park part (as booked)  outs made against the chance of an out
        park       the park part of RF
        detail     -(value - (vo if out else vh))      which hit or which out it was, beyond out/not-out
    The five add up to -(value - mean in-park value) per ball, asserted.
    Writes scratch/ball_<season>.parquet.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/s1_statcast.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR = HERE / "scratch"
YEARS = (2023, 2024, 2025)


def stages(y: int) -> pd.DataFrame:
	f = SCR / f"stages_{y}.parquet"
	if not f.exists():
		f = AG / "war-v2" / "scratch" / f"stages_{y}.parquet"
	d = pd.read_parquet(f)
	return d[d.inpark].reset_index(drop=True)


def rf_of(d: pd.DataFrame) -> np.ndarray:
	return (d.made.to_numpy().astype(float) - d.p.to_numpy()) * (d.vh - d.vo).to_numpy()


def shrunk_rate(home: np.ndarray, rf: np.ndarray, vis: np.ndarray) -> tuple[pd.Series, float]:
	"""Copied from war-v21 p3_statcast.shrunk_rate (adv-bip's method)."""
	g = pd.DataFrame({"home": home[vis], "rf": rf[vis]}).groupby("home").rf.agg(["mean", "size"])
	s2 = float(np.var(rf[vis]))
	grand = float(rf[vis].mean())
	tau2 = max(float(np.var(g["mean"])) - float((s2 / g["size"]).mean()), 0.0)
	rate = grand + (g["mean"] - grand) * tau2 / (tau2 + s2 / g["size"])
	return rate, grand


def credit(d: pd.DataFrame, park: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
	"""Copied from war-v21 p3_statcast.credit: variant-B allocation, then the park part removed."""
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
	return credB, adj


def main() -> None:
	SCR.mkdir(exist_ok=True)
	D = {y: stages(y) for y in YEARS}
	home = np.concatenate([D[y].gid.str[:3].to_numpy() for y in YEARS])
	rf = np.concatenate([rf_of(D[y]) for y in YEARS])
	vis = np.concatenate([D[y].pitteam.to_numpy() != D[y].gid.str[:3].to_numpy() for y in YEARS])
	prate, pgrand = shrunk_rate(home, rf, vis)
	info = {"balls in play per season": {y: int(len(D[y])) for y in YEARS}}
	for y in YEARS:
		d = D[y]
		h = d.gid.str[:3].to_numpy()
		park = pd.Series(h).map(prate).fillna(pgrand).to_numpy()
		credB, adj = credit(d, park)
		parts = []
		for j in range(1, 10):
			who = d.pitcher if j == 1 else d[f"f{j}"]
			parts.append(pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": who, "pos": j, "sc_fld": credB[:, j - 1]}))
		fl = pd.concat(parts).groupby(["gid", "team", "player", "pos"], sort=False).sc_fld.sum().reset_index()
		fl.to_parquet(SCR / f"sc_fld_pooled3_{y}.parquet", index=False)
		pt = pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": d.pitcher, "sc_give": adj, "sc_n": 1}).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
		pt.to_parquet(SCR / f"sc_pit_pooled3_{y}.parquet", index=False)
		# ---- per-ball ledger (defence's side, + = runs saved)
		v = d.lw.to_numpy()
		mu = v.mean()
		p, vo, vh = d.p.to_numpy(), d.vo.to_numpy(), d.vh.to_numpy()
		made = d.made.to_numpy()
		sdir = p * vo + (1 - p) * vh
		raw = rf_of(d)
		b = pd.DataFrame({"season": y, "row": d.row, "gid": d.gid, "pitteam": d.pitteam, "batteam": d.batteam, "pitcher": d.pitcher, "batter": d.batter, "bbt": d.bbt,
			"contact": -(d.q_in.to_numpy() - mu), "direction": -(sdir - d.q_in.to_numpy()), "fielders": adj, "park": raw - adj,
			"detail": -(v - np.where(made, vo, vh)), "total": -(v - mu), "p": p, "made": made, "delta": vh - vo})
		chk = b[["contact", "direction", "fielders", "park", "detail"]].sum(axis=1) - b.total
		assert np.abs(chk).max() < 1e-9, float(np.abs(chk).max())
		for j in range(1, 10):
			b[f"c{j}"] = credB[:, j - 1]
		for j in range(2, 10):
			b[f"f{j}"] = d[f"f{j}"].to_numpy()
		b.to_parquet(SCR / f"ball_{y}.parquet", index=False)
		ts = b.groupby("pitteam")[["contact", "direction", "fielders", "park", "detail", "total"]].sum()
		info[f"{y} team-season SD (runs)"] = {c: round(float(ts[c].std()), 2) for c in ts.columns}
	# agreement with v2.1's own pooled-2024-25 fielder tables (2024-25)
	for y in (2024, 2025):
		a = pd.read_parquet(SCR / f"sc_fld_pooled3_{y}.parquet")
		w = pd.read_parquet(AG / "war-v21" / "scratch" / f"sc_fld_pooled_{y}.parquet")
		m = a.merge(w, on=["gid", "team", "player", "pos"], suffixes=("", "_v21"))
		s = m.groupby(["player", "pos"])[["sc_fld", "sc_fld_v21"]].sum()
		info[f"{y}: player-position sums, 3-season pool vs v2.1's 2-season pool"] = {"corr": round(float(np.corrcoef(s.sc_fld, s.sc_fld_v21)[0, 1]), 4), "SD of difference (runs)": round(float((s.sc_fld - s.sc_fld_v21).std()), 3)}
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "s1_statcast.json").write_text(json.dumps(info, indent="\t", default=str) + "\n")
	print(json.dumps(info, indent=1, default=str))


if __name__ == "__main__":
	main()
