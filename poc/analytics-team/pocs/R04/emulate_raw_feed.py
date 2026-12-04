"""Rebuild a DEVELOPMENT season (Savant 2023 or 2024) as raw Stats API live feeds, so judge.py's 2026 branch
(raw_feed.py -> r04.load_raw) can be dry-run end to end without opening 2026.

Writes one <game_pk>.json.gz per game with only the fields raw_feed.rows_from_raw_feed reads, then a DONE file:
gamePk; gameData.game.type ("R"), datetime.officialDate, venue.id; per plate appearance about.atBatIndex
(= at_bat_number - 1), isComplete, inning, isTopInning; matchup batter, pitcher, batSide, pitchHand; result.eventType;
per pitch isPitch, pitchNumber, details.call.code (Savant description -> Stats API code, the map C04's emulator uses),
details.type.code, pitchData.zone / coordinates.pX,pZ / strikeZoneTop,Bottom, `count` AFTER the pitch (= the next
pitch's Savant count; the last pitch repeats its own), and on the last pitch hitData (launch speed and angle,
totalDistance = hit_distance_sc, coordinates = hc_x, hc_y). Values are Savant's unchanged, so the dry run must
reproduce the Savant branch's numbers for that season exactly (judge.py prints both when asked).

Run: python3 poc/analytics-team/pocs/R04/emulate_raw_feed.py 2024
Writes poc/analytics-team/pocs/R04/scratch/raw_emul_<season>/ (git-ignored).
"""
import gzip, json, os, sys
import numpy as np, pandas as pd

SEASON = int(sys.argv[1])
assert SEASON in (2023, 2024), "development seasons only"
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
CALL = {"ball": "B", "blocked_ball": "*B", "pitchout": "P", "called_strike": "C", "swinging_strike": "S",
        "swinging_strike_blocked": "W", "foul_tip": "T", "missed_bunt": "M", "foul": "F", "foul_bunt": "L",
        "bunt_foul_tip": "R", "hit_into_play": "X", "hit_by_pitch": "H"}   # as in pocs/C04/emulate_statsapi.py
cols = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "inning", "inning_topbot", "batter", "pitcher",
        "stand", "p_throws", "pitch_type", "description", "events", "balls", "strikes", "zone", "plate_x", "plate_z", "sz_top",
        "sz_bot", "launch_speed", "launch_angle", "hit_distance_sc", "hc_x", "hc_y", "home_team"]
s = pd.read_parquet(f"{SAV}{SEASON}.parquet", columns=cols)
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"raw_emul_{SEASON}")
os.makedirs(out, exist_ok=True)


def num(x):
    return None if pd.isna(x) else float(x)


for pk, g in s.groupby("game_pk", sort=True):
    plays = []
    for ab, p in g.groupby("at_bat_number", sort=True):
        r0 = p.iloc[0]; rl = p.iloc[-1]
        b, k = p.balls.to_numpy(), p.strikes.to_numpy()
        evs = []
        for i, r in enumerate(p.itertuples()):
            j = min(i + 1, len(p) - 1)
            e = {"isPitch": True, "pitchNumber": int(r.pitch_number), "count": {"balls": int(b[j]), "strikes": int(k[j])},
                 "details": {"call": {"code": CALL.get(r.description)}, "type": {"code": None if pd.isna(r.pitch_type) else r.pitch_type}},
                 "pitchData": {"zone": num(r.zone), "strikeZoneTop": num(r.sz_top), "strikeZoneBottom": num(r.sz_bot),
                               "coordinates": {"pX": num(r.plate_x), "pZ": num(r.plate_z)}}}
            if i == len(p) - 1 and r.description == "hit_into_play":
                e["hitData"] = {"launchSpeed": num(r.launch_speed), "launchAngle": num(r.launch_angle),
                                "totalDistance": num(r.hit_distance_sc), "coordinates": {"coordX": num(r.hc_x), "coordY": num(r.hc_y)}}
            evs.append(e)
        ev = rl.events if isinstance(rl.events, str) and rl.events else None
        plays.append({"about": {"atBatIndex": int(ab) - 1, "isComplete": True, "inning": int(r0.inning), "isTopInning": r0.inning_topbot == "Top"},
                      "matchup": {"batter": {"id": int(r0.batter)}, "pitcher": {"id": int(r0.pitcher)}, "batSide": {"code": r0.stand},
                                  "pitchHand": {"code": r0.p_throws}},
                      "result": {"eventType": ev}, "playEvents": evs})
    feed = {"gamePk": int(pk), "gameData": {"game": {"type": "R"}, "datetime": {"officialDate": str(g.game_date.iloc[0])[:10]},
                                          "venue": {"id": str(g.home_team.iloc[0])}},
            "liveData": {"plays": {"allPlays": plays}}}
    with gzip.open(os.path.join(out, f"{pk}.json.gz"), "wt") as f: json.dump(feed, f)
open(os.path.join(out, "DONE"), "w").close()
print("wrote", s.game_pk.nunique(), "games to", out)
