"""Download Baseball Savant's public pitch-level CSV export (statcast_search/csv), one day
per request, politely (3.5 s between requests), into git-ignored data/savant_pitch/.
One parquet per season. Resumable: a day already saved is skipped.

Usage: python3 fetch_savant_pitches.py 2025 2024 2023
robots.txt for baseballsavant.mlb.com was read on 2026-11-30: "User-agent: * / Disallow:" (nothing disallowed).
"""
import sys, time, io, datetime as dt, pathlib, urllib.request
import pandas as pd

UA = "BaseballTheater (+https://baseball.theater/about)"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "savant_pitch"
RAW = OUT / "raw"
RAW.mkdir(parents=True, exist_ok=True)
SEASON = {2021: ("04-01", "10-03"), 2022: ("04-07", "10-05"), 2023: ("03-30", "10-01"),
          2024: ("03-20", "09-30"), 2025: ("03-18", "09-28")}

def get(day: str, season: int) -> bytes:
    url = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfGT=R%7C&hfSea=" + str(season)
           + "%7C&player_type=pitcher&game_date_gt=" + day + "&game_date_lt=" + day + "&type=details")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

for season in map(int, sys.argv[1:]):
    a, b = SEASON[season]
    d = dt.date.fromisoformat(f"{season}-{a}"); end = dt.date.fromisoformat(f"{season}-{b}")
    while d <= end:
        f = RAW / f"{d}.parquet"
        if not f.exists():
            for attempt in range(3):
                try:
                    raw = get(str(d), season); break
                except Exception as e:  # back off, never hammer
                    print("retry", d, e, flush=True); time.sleep(30 * (attempt + 1)); raw = None
            time.sleep(3.5)
            if raw is None:
                print("FAILED", d, flush=True); d += dt.timedelta(days=1); continue
            df = pd.read_csv(io.BytesIO(raw), low_memory=False) if len(raw) > 10 else pd.DataFrame()
            if len(df) >= 24990: print("WARNING possibly truncated", d, len(df), flush=True)
            df.to_parquet(f, compression="zstd")
            print(d, len(df), flush=True)
        d += dt.timedelta(days=1)
    parts = [pd.read_parquet(p) for p in sorted(RAW.glob(f"{season}-*.parquet"))]
    parts = [p for p in parts if len(p)]
    allp = pd.concat(parts, ignore_index=True)
    for c in allp.columns:
        if allp[c].dtype == object: allp[c] = allp[c].astype("string")
    allp.to_parquet(OUT / f"{season}.parquet", compression="zstd")
    print("SEASON", season, len(allp), flush=True)
