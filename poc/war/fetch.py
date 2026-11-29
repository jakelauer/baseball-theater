"""Download the public source files this study uses into poc/war/data/ (git-ignored).

Nothing downloaded here is committed: the repository is public and the files belong to
their publishers. Every request is sequential, sends one fixed User-Agent, and sleeps
between requests (Baseball-Reference's robots.txt asks for a 3 second crawl delay; we use
at least that everywhere).

Sources, and why each is allowed:
  * Retrosheet parsed play-by-play CSVs (/downloads/, not disallowed by its robots.txt;
    its notice permits any use with attribution -- see REPORT.md).
  * Baseball-Reference's published WAR data files (/data/war_daily_*.txt, the files its
    own WAR explainer links for download; one request per file).
  * Neil Paine's public JEFFBAGWELL file on GitHub (the only reachable source of
    FanGraphs WAR: fangraphs.com answers this client with a Cloudflare challenge, which
    we do not work around).
  * Baseball Savant leaderboard CSVs (optional, `--savant`): small per-season files.

Usage: python3 fetch.py [--from 1998] [--to 2025] [--savant]
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import time
import urllib.request

UA = "BaseballTheater (+https://baseball.theater/about)"
DATA = pathlib.Path(__file__).resolve().parent / "data"
DELAY_SECONDS = 3.5


def fetch(url: str, dest: pathlib.Path) -> bool:
	"""Fetch one URL to dest unless it is already there. Returns False on a refusal."""
	if dest.exists() and dest.stat().st_size > 0:
		return True
	dest.parent.mkdir(parents=True, exist_ok=True)
	req = urllib.request.Request(url, headers={"User-Agent": UA})
	try:
		with urllib.request.urlopen(req, timeout=180) as resp:
			body = resp.read()
	except Exception as err:  # a refusal is recorded, never retried around
		print(f"REFUSED {url}: {err}", file=sys.stderr)
		time.sleep(DELAY_SECONDS)
		return False
	dest.write_bytes(body)
	print(f"ok {url} -> {dest.name} ({len(body):,} bytes)")
	time.sleep(DELAY_SECONDS)
	return True


def main() -> None:
	ap = argparse.ArgumentParser()
	ap.add_argument("--from", dest="first", type=int, default=1998)
	ap.add_argument("--to", dest="last", type=int, default=2025)
	ap.add_argument("--savant", action="store_true")
	args = ap.parse_args()

	for year in range(args.first, args.last + 1):
		fetch(f"https://www.retrosheet.org/downloads/plays/{year}plays.zip", DATA / "retrosheet" / f"{year}plays.zip")
	for name in ("gameinfo", "allplayers", "biodata"):
		fetch(f"https://www.retrosheet.org/downloads/{name}.zip", DATA / "retrosheet" / f"{name}.zip")

	for name in ("war_daily_bat.txt", "war_daily_pitch.txt"):
		fetch(f"https://www.baseball-reference.com/data/{name}", DATA / "bbref" / name)

	fetch(
		"https://raw.githubusercontent.com/NeilPaine538/MLB-WAR-data-historical/master/jeffbagwell_war_historical_2023.csv",
		DATA / "jeffbagwell" / "jeffbagwell_war_historical_2023.csv",
	)
	# Chadwick register: maps Retrosheet ids to Baseball-Reference and MLBAM ids.
	for shard in "0123456789abcdef":
		fetch(f"https://raw.githubusercontent.com/chadwickbureau/register/master/data/people-{shard}.csv", DATA / "register" / f"people-{shard}.csv")

	if args.savant:
		base = "https://baseballsavant.mlb.com/leaderboard"
		for year in range(2016, args.last + 1):
			fetch(f"{base}/expected_statistics?type=batter&year={year}&position=&team=&min=1&csv=true", DATA / "savant" / f"xstats_batter_{year}.csv")
			fetch(f"{base}/expected_statistics?type=pitcher&year={year}&position=&team=&min=1&csv=true", DATA / "savant" / f"xstats_pitcher_{year}.csv")
			fetch(f"{base}/sprint_speed?year={year}&position=&team=&min=0&csv=true", DATA / "savant" / f"sprint_{year}.csv")
			fetch(f"{base}/outs_above_average?type=Fielder&startYear={year}&endYear={year}&split=no&team=&range=year&min=1&pos=&roles=&viz=hide&csv=true", DATA / "savant" / f"oaa_{year}.csv")


if __name__ == "__main__":
	main()
