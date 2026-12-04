"""Rebuild a DEVELOPMENT season's hit coordinates in the raw Stats API live-feed shape, so judge.py's raw-feed path
(rematch.raw_hit_coords) can be dry-run end to end without opening 2026.

Writes one <game_pk>.json.gz per game with only the fields the parser reads:
liveData.plays.allPlays[].about.atBatIndex (= Savant at_bat_number - 1, as C04's Stats API emulator numbers at_bat)
and playEvents[] (one isPitch event per pitch; the PA's in-play pitch carries hitData.coordinates.coordX/coordY =
Savant hc_x/hc_y), then a DONE file.
Run: python3 poc/analytics-team/pocs/R01/emulate_raw_feed.py 2024
Writes poc/analytics-team/pocs/R01/scratch/raw_emul_<season>/ (git-ignored).
"""
import gzip, json, os, sys
import pandas as pd

SEASON = int(sys.argv[1])
assert SEASON in (2023, 2024), "development seasons only"
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
s = pd.read_parquet(f"{SAV}{SEASON}.parquet", columns=["game_type", "game_pk", "at_bat_number", "pitch_number", "hc_x", "hc_y"])
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"])
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"raw_emul_{SEASON}")
os.makedirs(out, exist_ok=True)
for pk, g in s.groupby("game_pk", sort=True):
    plays = []
    for ab, p in g.groupby("at_bat_number", sort=True):
        evs = []
        for r in p.itertuples():
            e = {"isPitch": True, "pitchNumber": int(r.pitch_number)}
            if pd.notna(r.hc_x) and pd.notna(r.hc_y): e["hitData"] = {"coordinates": {"coordX": float(r.hc_x), "coordY": float(r.hc_y)}}
            evs.append(e)
        plays.append({"about": {"atBatIndex": int(ab) - 1}, "playEvents": evs})
    with gzip.open(os.path.join(out, f"{pk}.json.gz"), "wt") as f: json.dump({"gamePk": int(pk), "liveData": {"plays": {"allPlays": plays}}}, f)
open(os.path.join(out, "DONE"), "w").close()
print("wrote", s.game_pk.nunique(), "games to", out)
