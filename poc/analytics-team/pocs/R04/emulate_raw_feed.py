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


def col(p, c):
    """Column as a Python list with NaN -> None (per game, so no per-value pandas calls)."""
    v = p[c].to_numpy(object)
    return [None if (x is None or (isinstance(x, float) and np.isnan(x))) else x for x in v]


NUMS = ("zone", "sz_top", "sz_bot", "plate_x", "plate_z", "launch_speed", "launch_angle", "hit_distance_sc", "hc_x", "hc_y")
for c in NUMS: s[c] = s[c].astype("float64")
for c in ("pitch_type", "description", "events", "stand", "p_throws", "inning_topbot"): s[c] = s[c].astype(object)
for pk, g in s.groupby("game_pk", sort=True):
    L = {c: col(g, c) for c in NUMS + ("pitch_type", "description", "events")}
    ab_ = g.at_bat_number.to_numpy(); pn = g.pitch_number.to_numpy(); bb = g.balls.to_numpy(); kk = g.strikes.to_numpy()
    inn = g.inning.to_numpy(); top = (g.inning_topbot == "Top").to_numpy(); bat = g.batter.to_numpy(); pit = g.pitcher.to_numpy()
    st = g.stand.to_numpy(); pt = g.p_throws.to_numpy()
    starts = np.flatnonzero(np.r_[True, ab_[1:] != ab_[:-1]]); ends = np.r_[starts[1:], len(g)]
    plays = []
    for i0, i1 in zip(starts, ends):
        evs = []
        for i in range(i0, i1):
            j = min(i + 1, i1 - 1)
            e = {"isPitch": True, "pitchNumber": int(pn[i]), "count": {"balls": int(bb[j]), "strikes": int(kk[j])},
                 "details": {"call": {"code": CALL.get(L["description"][i])}, "type": {"code": L["pitch_type"][i]}},
                 "pitchData": {"zone": L["zone"][i], "strikeZoneTop": L["sz_top"][i], "strikeZoneBottom": L["sz_bot"][i],
                               "coordinates": {"pX": L["plate_x"][i], "pZ": L["plate_z"][i]}}}
            if i == i1 - 1 and L["description"][i] == "hit_into_play":
                e["hitData"] = {"launchSpeed": L["launch_speed"][i], "launchAngle": L["launch_angle"][i],
                                "totalDistance": L["hit_distance_sc"][i], "coordinates": {"coordX": L["hc_x"][i], "coordY": L["hc_y"][i]}}
            evs.append(e)
        ev = L["events"][i1 - 1] or None
        plays.append({"about": {"atBatIndex": int(ab_[i0]) - 1, "isComplete": True, "inning": int(inn[i0]), "isTopInning": bool(top[i0])},
                      "matchup": {"batter": {"id": int(bat[i0])}, "pitcher": {"id": int(pit[i0])}, "batSide": {"code": st[i0]},
                                  "pitchHand": {"code": pt[i0]}},
                      "result": {"eventType": ev}, "playEvents": evs})
    feed = {"gamePk": int(pk), "gameData": {"game": {"type": "R"}, "datetime": {"officialDate": str(g.game_date.iloc[0])[:10]},
                                          "venue": {"id": str(g.home_team.iloc[0])}},
            "liveData": {"plays": {"allPlays": plays}}}
    with gzip.open(os.path.join(out, f"{pk}.json.gz"), "wt", compresslevel=1) as f: json.dump(feed, f)
open(os.path.join(out, "DONE"), "w").close()
print("wrote", s.game_pk.nunique(), "games to", out)
