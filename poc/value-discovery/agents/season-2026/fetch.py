"""Polite fetcher for the season-2026 agent (public MLB sources only, per lab/COMMON.md).

At most one request START per 3.5 s across every invocation (a lock on a timestamp file;
two invocations, Savant days and game feeds, run side by side and share it), the lab's
User-Agent on every request, every request logged to scratch/requests.log, nothing retried
after a 4xx, and a long back-off on any 429/5xx (never worked around). Raw bodies are stored
gzipped in the git-ignored scratch/raw/ and never committed.

What it gets, in this order (resumable; a file already saved is skipped):
  1. MLB Stats API schedule, regular season, 2026 and 2025 (one request each).
  2. Baseball Savant pitch-level export (statcast_search/csv), 2026, one request per game day
     (the lab's lab/fetch_savant_pitches.py method). 2025 is already on disk in data/savant_pitch.
  3. Savant season leaderboards for 2026: sprint speed, outs above average, expected stats.
  4. MLB Stats API game feed (api/v1.1/game/<pk>/feed/live), every completed 2026 regular-season
     game, then every 2025 one (2025 is for the validation against Retrosheet).

robots.txt: baseballsavant.mlb.com "User-agent: * / Disallow:" (lab/fetch_savant_pitches.py,
read 2026-11-30); statsapi.mlb.com has none (404) [read: agents/abs-challenge/INVENTORY.md].

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/fetch.py [stage ...]
stages: sched savant boards feeds2026 feeds2025 (default: all, in that order)
"""
from __future__ import annotations

import fcntl
import gzip
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

UA = "BaseballTheater (+https://baseball.theater/about)"
HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RAW = SCR / "raw"
STAMP = SCR / "last_request"
LOG = SCR / "requests.log"
GAP = 3.5


def get(url: str, dest: pathlib.Path, timeout: int = 180) -> tuple[bool, object]:
	"""Fetch url to dest (gzipped). Returns (ok, status). Skips when dest exists."""
	if dest.exists():
		return True, "cached"
	dest.parent.mkdir(parents=True, exist_ok=True)
	for attempt in range(3):
		# the lock spaces request STARTS at least GAP seconds apart across every process; the body is
		# read after the lock is released, so a slow download does not hold up the next request's slot
		with open(str(STAMP) + ".lock", "w") as lk:
			fcntl.flock(lk, fcntl.LOCK_EX)
			last = float(STAMP.read_text()) if STAMP.exists() else 0.0
			wait = GAP - (time.time() - last)
			if wait > 0:
				time.sleep(wait)
			STAMP.write_text(str(time.time()))
		req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
		body, status, enc = None, None, ""
		try:
			with urllib.request.urlopen(req, timeout=timeout) as r:
				body, status, enc = r.read(), r.status, (r.headers.get("Content-Encoding") or "")
		except urllib.error.HTTPError as e:
			status = e.code
		except Exception as e:  # network trouble: logged, backed off below
			status = "ERR " + repr(e)[:80]
		with open(LOG, "a") as lg:
			lg.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{status}\t{len(body) if body else 0}\t{url}\n")
		if status == 200 and body is not None:
			data = body if enc == "gzip" else gzip.compress(body)
			tmp = dest.with_suffix(dest.suffix + ".part")
			tmp.write_bytes(data)
			tmp.rename(dest)
			return True, status
		if isinstance(status, int) and 400 <= status < 500 and status != 429:
			return False, status  # never retry a 4xx
		time.sleep(60 * (attempt + 1) * (5 if status == 429 else 1))  # back off; never hammer
	return False, status


def schedule(season: int) -> list[dict]:
	f = RAW / f"schedule_{season}.json.gz"
	get(f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={season}&gameType=R", f)
	d = json.loads(gzip.decompress(f.read_bytes()))
	out, seen = [], set()
	for day in d["dates"]:
		for g in day["games"]:
			st = g["status"]
			if st.get("abstractGameState") != "Final" or st.get("detailedState") in ("Postponed", "Cancelled", "Suspended"):
				continue
			if g["gamePk"] in seen:
				continue
			seen.add(g["gamePk"])
			out.append({"pk": g["gamePk"], "date": g.get("officialDate", day["date"]), "status": st.get("detailedState")})
	return out


def main() -> None:
	args = [a for a in sys.argv[1:] if not a.startswith("--budget=")]
	budget = [float(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--budget=")]
	t_end = time.time() + budget[0] if budget else float("inf")  # stop cleanly after this many seconds
	stages = args or ["sched", "savant", "boards", "feeds2026", "feeds2025"]
	SCR.mkdir(exist_ok=True)
	g26 = schedule(2026)
	g25 = schedule(2025)
	print("completed regular-season games: 2026", len(g26), "| 2025", len(g25), flush=True)
	if "savant" in stages:
		days = sorted({g["date"] for g in g26})
		for i, day in enumerate(days):
			url = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfGT=R%7C&hfSea=2026%7C&player_type=pitcher&game_date_gt="
				+ day + "&game_date_lt=" + day + "&type=details")
			ok, st = get(url, RAW / "savant2026" / f"{day}.csv.gz")
			if not ok:
				print("FAILED savant", day, st, flush=True)
			if i % 20 == 0:
				print("savant", day, st, flush=True)
	if "boards" in stages:
		base = "https://baseballsavant.mlb.com/leaderboard"
		for name, url in (
			("sprint_2026", f"{base}/sprint_speed?year=2026&position=&team=&min=0&csv=true"),
			("oaa_2026", f"{base}/outs_above_average?type=Fielder&startYear=2026&endYear=2026&split=no&team=&range=year&min=1&pos=&roles=&viz=hide&csv=true"),
			("xstats_pitcher_2026", f"{base}/expected_statistics?type=pitcher&year=2026&position=&team=&min=1&csv=true"),
			("xstats_batter_2026", f"{base}/expected_statistics?type=batter&year=2026&position=&team=&min=1&csv=true"),
		):
			print(name, get(url, RAW / "boards" / f"{name}.csv.gz"), flush=True)
	# 2025 is fetched in a seeded random order, so that if it has to stop early the games on disk are a
	# random sample of the season (for the validation), not its first months
	import random
	random.Random(20261130).shuffle(g25)
	for season, games in ((2026, g26), (2025, g25)):
		if f"feeds{season}" not in stages:
			continue
		n_fail = 0
		for i, g in enumerate(games):
			if time.time() > t_end:
				print("time budget reached; stopping cleanly", flush=True)
				return
			ok, st = get(f"https://statsapi.mlb.com/api/v1.1/game/{g['pk']}/feed/live", RAW / f"feeds{season}" / f"{g['pk']}.json.gz")
			if not ok:
				n_fail += 1
				print("FAILED feed", season, g["pk"], st, flush=True)
			if i % 100 == 0:
				print("feeds", season, i, len(games), st, flush=True)
		print("feeds", season, "done; failed", n_fail, flush=True)


if __name__ == "__main__":
	main()
