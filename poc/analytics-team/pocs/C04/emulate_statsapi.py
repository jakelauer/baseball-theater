"""Rebuild a DEVELOPMENT season (2023 or 2024 Savant) in the 2026 Stats API extract's format, so the judge's
Stats API branch (retreat._statsapi) can be dry-run end to end without opening 2026.

Mirrors lib/fetch_statsapi_season.py's columns: per pitch, the play's eventType repeated on every row, post-play
runners on1..on3, outs after the play (outs_end), rbi, the call code, launch speed and angle; at_bat 0-based.
Stand-ins (Savant has no such fields): post-play runners and outs = the next PA's start state in the same
half-inning (3 outs if the half ends); rbi = runs scored in the PA (real RBI misses unearned runs, see PREREG).
No spray and no run value are written, as in 2026.
Run: python3 poc/analytics-team/pocs/C04/emulate_statsapi.py 2024
Writes poc/analytics-team/pocs/C04/scratch/statsapi_emul_<season>/all.parquet (git-ignored).
"""
import os, sys
import numpy as np, pandas as pd

SEASON = int(sys.argv[1])
assert SEASON in (2023, 2024), "development seasons only"
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
CALL = {"ball": "B", "blocked_ball": "*B", "pitchout": "P", "called_strike": "C", "swinging_strike": "S",
        "swinging_strike_blocked": "W", "foul_tip": "T", "missed_bunt": "M", "foul": "F", "foul_bunt": "L",
        "bunt_foul_tip": "R", "hit_into_play": "X", "hit_by_pitch": "H"}
cols = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "pitcher", "batter", "stand", "p_throws",
        "balls", "strikes", "pitch_type", "description", "events", "launch_speed", "launch_angle", "outs_when_up",
        "on_1b", "on_2b", "on_3b", "inning", "inning_topbot", "home_team", "bat_score", "post_bat_score"]
s = pd.read_parquet(f"{SAV}{SEASON}.parquet", columns=cols)
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
first = s.drop_duplicates(["game_pk", "at_bat_number"], keep="first").set_index(["game_pk", "at_bat_number"])
lastr = s.drop_duplicates(["game_pk", "at_bat_number"], keep="last").set_index(["game_pk", "at_bat_number"])
# the literal first and last row of each PA (groupby.first would skip nulls and misplace runners who moved mid-PA)
P = pd.DataFrame({"inning": first.inning, "topbot": first.inning_topbot, "outs0": first.outs_when_up,
                  "on1": first.on_1b, "on2": first.on_2b, "on3": first.on_3b, "ev": lastr.events,
                  "b0": first.bat_score, "b1": lastr.post_bat_score}).reset_index()
half = [P.game_pk, P.inning, P.topbot]
nxt = P.groupby(half)[["outs0", "on1", "on2", "on3"]].shift(-1)
P["outs_end"] = nxt.outs0.fillna(3).astype(int)
for c in ("on1", "on2", "on3"): P["p" + c] = np.where(nxt.outs0.notna(), nxt[c], np.nan)
P["rbi"] = (P.b1 - P.b0).clip(lower=0)
s = s.merge(P[["game_pk", "at_bat_number", "ev", "outs_end", "pon1", "pon2", "pon3", "rbi"]], on=["game_pk", "at_bat_number"])
last = s.groupby(["game_pk", "at_bat_number"]).pitch_number.transform("max") == s.pitch_number
out = pd.DataFrame({
    "game_pk": s.game_pk, "game_date": pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d"), "venue": s.home_team,
    "at_bat": s.at_bat_number - 1, "inning": s.inning, "top": s.inning_topbot == "Top", "batter": s.batter,
    "pitcher": s.pitcher, "stand": s.stand, "p_throws": s.p_throws, "event": s.ev, "rbi": s.rbi,
    "on1": s.pon1, "on2": s.pon2, "on3": s.pon3, "outs_end": s.outs_end, "ump": None, "pitch_n": s.pitch_number,
    "last": last, "balls": s.balls, "strikes": s.strikes, "pitch_type": s.pitch_type,
    "call": s.description.map(CALL), "ls": s.launch_speed.where(s.description == "hit_into_play"),
    "la": s.launch_angle.where(s.description == "hit_into_play")})
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"statsapi_emul_{SEASON}")
os.makedirs(d, exist_ok=True)
out.to_parquet(os.path.join(d, "all.parquet"))
print("wrote", len(out), "pitch rows,", out.game_pk.nunique(), "games to", d)
