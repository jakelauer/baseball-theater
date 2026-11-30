"""Idea 2, physical check: do hitters and pitchers change what they physically do when the game is decided?

Savant pitch files 2023-2025 (regular season). No result of the PA is used for the behaviour measures; they
are the player's own physical actions, measured independently of any credit:
  hitters: swing rate on pitches in the zone, chase rate (swings outside it), bat speed on swings (2024-25,
           Savant's bat tracking), exit velocity on balls in play;
  pitchers: release speed, zone rate.
States (batting-team view, before the pitch): ahead 6+ in innings 7+, behind 6+ in innings 7+, close (|diff| <= 2)
in innings 7+, and everything else (the baseline). Pitches thrown by position players (pitcher-season mean
release speed under 80 mph) are dropped. Within-player OLS: y and controls demeaned inside batter-season (or
pitcher-season); controls for hitters: the pitch's release speed and the count (12 dummies); for pitchers:
the count. Standard errors clustered by game (sandwich).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/coast_sc.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
RES = HERE / "results"
SAV = HERE.parent.parent / "data" / "savant_pitch"
SWING = {"swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play", "foul_bunt", "missed_bunt", "bunt_foul_tip"}
COLS = ["game_pk", "game_type", "game_year", "batter", "pitcher", "inning", "bat_score_diff", "description", "zone", "release_speed", "bat_speed", "launch_speed", "type", "balls", "strikes"]


def within(y: np.ndarray, D: np.ndarray, C: np.ndarray, grp: np.ndarray, clus: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
	"""OLS of y on state dummies D and controls C after demeaning inside grp; clustered SEs for D."""
	X = np.column_stack([D, C]).astype(float)
	gi = pd.factorize(grp)[0]
	n = np.bincount(gi)
	dm = lambda v: v - (np.bincount(gi, v) / n)[gi]
	yd = dm(y.astype(float))
	Xd = np.column_stack([dm(X[:, j]) for j in range(X.shape[1])])
	XtX = Xd.T @ Xd
	b = np.linalg.solve(XtX, Xd.T @ yd)
	e = yd - Xd @ b
	ci = pd.factorize(clus)[0]
	S = np.column_stack([np.bincount(ci, Xd[:, j] * e) for j in range(Xd.shape[1])])
	inv = np.linalg.inv(XtX)
	V = inv @ (S.T @ S) @ inv
	k = D.shape[1]
	return b[:k], np.sqrt(np.diag(V)[:k])


def main() -> None:
	d = pd.concat([pd.read_parquet(SAV / f"{y}.parquet", columns=COLS) for y in (2023, 2024, 2025)], ignore_index=True)
	d = d[(d.game_type == "R") & d.bat_score_diff.notna()]
	ps = d.groupby(["game_year", "pitcher"]).release_speed.transform("mean")
	d = d[ps >= 80].reset_index(drop=True)
	late = d.inning >= 7
	diff = d.bat_score_diff
	states = {"ahead 6+, inn 7+": late & (diff >= 6), "behind 6+, inn 7+": late & (diff <= -6), "close (|diff|<=2), inn 7+": late & (diff.abs() <= 2)}
	D = np.column_stack([m.to_numpy() for m in states.values()]).astype(float)
	cnt = pd.get_dummies(d.balls.clip(0, 3).astype(int).astype(str) + "-" + d.strikes.clip(0, 2).astype(int).astype(str), drop_first=True).to_numpy(float)
	swing = d.description.isin(SWING).to_numpy()
	inz = d.zone.between(1, 9).to_numpy()
	bip = (d.type == "X").to_numpy()
	out = {"pitches (regular season, position-player pitching dropped)": int(len(d)), "pitches in each state": {k: int(m.sum()) for k, m in states.items()}}
	bs = (d.game_year.astype(str) + "_" + d.batter.astype(str)).to_numpy()
	pst = (d.game_year.astype(str) + "_" + d.pitcher.astype(str)).to_numpy()
	gk = d.game_pk.to_numpy()
	rs = d.release_speed.fillna(d.release_speed.mean()).to_numpy()[:, None]
	meas = {
		"hitter: zone swing rate": (swing.astype(float), inz, np.column_stack([rs, cnt]), bs),
		"hitter: chase rate (swing outside zone)": (swing.astype(float), ~inz & d.zone.notna().to_numpy(), np.column_stack([rs, cnt]), bs),
		"hitter: bat speed on swings, mph (2024-25)": (d.bat_speed.to_numpy(), swing & d.bat_speed.notna().to_numpy(), np.column_stack([rs, cnt]), bs),
		"hitter: exit velocity on balls in play, mph": (d.launch_speed.to_numpy(), bip & d.launch_speed.notna().to_numpy(), np.column_stack([rs, cnt]), bs),
		"pitcher: release speed, mph (state from the BATTING side, so 'behind 6+' = pitcher ahead 6+)": (d.release_speed.to_numpy(), d.release_speed.notna().to_numpy(), cnt, pst),
		"pitcher: zone rate": (inz.astype(float), d.zone.notna().to_numpy(), cnt, pst),
	}
	res = {}
	for name, (y, m, C, g) in meas.items():
		b, se = within(y[m], D[m], C[m], g[m], gk[m])
		res[name] = {k: [round(float(b[i]), 4), round(float(b[i] - 1.96 * se[i]), 4), round(float(b[i] + 1.96 * se[i]), 4)] for i, k in enumerate(states)}
		res[name]["n"] = int(m.sum())
		print(name, res[name], flush=True)
	out["within-player differences vs the same player's other pitches [est, 95%]"] = res
	(RES / "coast_sc.json").write_text(json.dumps(out, indent="\t") + "\n")


if __name__ == "__main__":
	main()
