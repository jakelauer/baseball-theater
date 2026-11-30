"""Pitch drain, step 0: compact per-event cache with pitch counts.

Run from the worktree root:  python3 poc/value-discovery/agents/pitch-drain/build.py
Writes scratch/ev_<year>.parquet (one row per Retrosheet event, regular season).

Pitch count of a plate appearance = number of pitch characters in Retrosheet's `pitches`
string (pickoff throws and markers '1','2','3','+','*','.','>','N' are not pitches; same
grammar as agents/count-ledger/build.py, which checked it against Retrosheet's own
balls/strikes fields: 99%+ of PAs agree from 2000 on).  The PA row holds the whole PA.
A PA with no string (6% of 1998, 1.6% of 1999) gets pitches = NaN here and is filled
with the season mean for that event type in common.load().
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = Path("poc/value-discovery/agents/pitch-drain/scratch")
SKIP = set("123+*.>N")
EVCOLS = ["gid", "date", "site", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "pa", "ev0",
		  "outs_pre", "outs_post", "runs", "dre", "li", "extra", "score_v", "score_h", "we_pre_bat", "dwe"]


def npitch(s) -> float:
	if not isinstance(s, str) or not s:
		return np.nan
	return float(sum(1 for ch in s if ch not in SKIP))


def build_year(year: int):
	ev = pd.read_parquet(WARDATA / "events" / f"{year}.parquet", columns=EVCOLS)
	with zipfile.ZipFile(WARDATA / "retrosheet" / f"{year}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			raw = pd.read_csv(f, usecols=["gid", "pitches", "gametype"], low_memory=False, encoding="latin-1")
	raw = raw[raw.gametype == "regular"].reset_index(drop=True)
	assert len(raw) == len(ev) and (raw.gid.values == ev.gid.values).all()
	ev["np"] = np.array([npitch(s) for s in raw.pitches.to_numpy()], np.float32)
	ev.loc[ev.pa == 0, "np"] = 0.0  # pitches of a non-PA event are repeated in the PA row's string
	ev["season"] = np.int16(year)
	ev["outs"] = (ev.outs_post - ev.outs_pre).astype(np.int8)
	# pitching team's lead before the event
	lead_h = ev.score_h - ev.score_v
	ev["plead"] = np.where(ev.top_bot == 0, lead_h, -lead_h).astype(np.int8)
	ev["lw"] = ev.groupby("ev0").dre.transform("mean").where(ev.pa == 1, 0.0).astype(np.float32)
	for c in ("dre", "li", "we_pre_bat", "dwe"):
		ev[c] = ev[c].astype(np.float32)
	for c in ("inning", "top_bot", "lp", "pa", "runs"):
		ev[c] = ev[c].fillna(0).astype(np.int8)
	ev = ev.drop(columns=["outs_pre", "outs_post", "score_v", "score_h"])
	ev.to_parquet(SCR / f"ev_{year}.parquet", index=False)
	p = ev[ev.pa == 1]
	sys.stderr.write(f"{year} events={len(ev)} pa={len(p)} missing_np={p.np.isna().mean():.4f} np/pa={p.np.mean():.3f}\n")


if __name__ == "__main__":
	SCR.mkdir(exist_ok=True)
	for y in range(1998, 2026):
		build_year(y)
