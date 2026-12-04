"""Fallback, NOT RUN in development: fetch each regular-season game's plate umpire (MLBAM id) from the MLB Stats API.

Why: lib/fetch_statsapi_season.py writes `ump=None` for every row, so the 2026 extract's `ump` column is probably empty.
The judge (zone.load_statsapi) stops with a message when `ump` is under 90% filled; the lead then runs this, with the
lab's download rules (one request per 3.5 s, BT User-Agent, no owner details), and passes the CSV with --umps.

Schedule with hydrate=officials, one request per calendar month (about 7 requests). Games whose schedule entry has no
"Home Plate" official fall back to that game's boxscore (one request each). Output: scratch/plate_umps_<season>.csv
with columns game_pk, ump. The officials block format ("officialType": "Home Plate", "official": {"id"}) was checked
on two 2024 game feeds (round2/scratch/data/feeds/745083, 746870); the schedule hydrate is [memory].

Usage (from the worktree root): python3 poc/analytics-team/pocs/C11/fetch_plate_umps.py 2026
"""
import calendar
import csv
import gzip
import json
import os
import sys
import time
import urllib.request

UA = "BaseballTheater (+https://baseball.theater/about)"
GAP = 3.5
_last = [0.0]


def get(url):
    wait = GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        _last[0] = time.time()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw)


def plate(officials):
    for o in officials or []:
        if o.get("officialType") == "Home Plate":
            return o.get("official", {}).get("id")
    return None


def main(season):
    out = {}
    missing = []
    for m in range(3, 11):
        last = calendar.monthrange(season, m)[1]
        s = get(f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&gameType=R&startDate={season}-{m:02d}-01"
                f"&endDate={season}-{m:02d}-{last}&hydrate=officials")
        for d in s.get("dates", []):
            for g in d.get("games", []):
                if g.get("status", {}).get("codedGameState") != "F":
                    continue
                u = plate(g.get("officials"))
                if u:
                    out[g["gamePk"]] = u
                else:
                    missing.append(g["gamePk"])
        print(season, m, "games so far", len(out), "missing", len(missing), flush=True)
    for pk in missing:
        b = get(f"https://statsapi.mlb.com/api/v1/game/{pk}/boxscore")
        u = plate(b.get("officials"))
        if u:
            out[pk] = u
    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"plate_umps_{season}.csv")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["game_pk", "ump"])
        w.writerows(sorted(out.items()))
    print("wrote", dest, len(out), "games")


if __name__ == "__main__":
    main(int(sys.argv[1]))
