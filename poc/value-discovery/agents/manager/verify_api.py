"""Spot-check the typed-in 2017-2025 managers against the public MLB Stats API (team coaches on a date).
36 requests, 3.5 s apart: the incoming manager after each of the 21 mid-season changes (checked on Sept 20 of
that season, Sept 28 for changes in the last week) and 15 full-season rows drawn at random (seed 7), checked on July 1.
Writes scratch/api_check.csv.  Run from the worktree root: python3 poc/value-discovery/agents/manager/verify_api.py
"""
import json
import pathlib
import random
import time
import unicodedata
import urllib.request

import pandas as pd

import managers as mg

SCR = pathlib.Path(__file__).resolve().parent / "scratch"
TID = dict(ANA=108, ARI=109, BAL=110, BOS=111, CHN=112, CIN=113, CLE=114, COL=115, DET=116, HOU=117, KCA=118, LAN=119, WAS=120, NYN=121, OAK=133, ATH=133,
           PIT=134, SDN=135, SEA=136, SFN=137, SLN=138, TBA=139, TEX=140, TOR=141, MIN=142, PHI=143, ATL=144, CHA=145, MIA=146, NYA=147, MIL=158)
UA = {"User-Agent": "BaseballTheater (+https://baseball.theater/about)"}


def norm(s: str) -> str:
	s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
	return "".join(ch for ch in s if ch.isalpha())[-6:]  # compare on the end of the surname


def main() -> None:
	random.seed(7)
	checks = []
	for (y, t), rows in mg.SPLIT.items():
		late = rows[0][1] + rows[0][2] > 150 or y == 2020
		checks.append((y, t, rows[-1][0], f"09/{'28' if late else '20'}/{y}" if y != 2020 else "09/26/2020"))
	full = [(y, t, n) for t, d in mg.FULL.items() for y, n in d.items() if y != 2020]
	for y, t, n in random.sample(full, 15):
		checks.append((y, t, n, f"07/01/{y}"))
	out = []
	for y, t, name, date in checks:
		url = f"https://statsapi.mlb.com/api/v1/teams/{TID[t]}/coaches?season={y}&date={date}"
		try:
			d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
			got = [r["person"]["fullName"] for r in d.get("roster", []) if r.get("jobId") in ("MNGR", "NTRM")]
		except Exception as e:  # noqa: BLE001
			got = [f"ERROR {e}"]
		out.append(dict(season=y, team=t, typed=name, date=date, api="; ".join(got), match=any(norm(name) == norm(g) for g in got)))
		print(out[-1], flush=True)
		time.sleep(3.5)
	pd.DataFrame(out).to_csv(SCR / "api_check.csv", index=False)
	print("matched", sum(o["match"] for o in out), "of", len(out))


if __name__ == "__main__":
	main()
