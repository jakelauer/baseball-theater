"""One pitch table for every lab study, whichever source a season came from.

2023-2025: Baseball Savant's public pitch export, already on this machine from the
value-discovery study (read in place, never copied). 2026: MLB Stats API game feeds
(lib/fetch_statsapi_season.py). Both are reduced to the same columns so a study never
branches on the source. Cached under data/ (git-ignored).
"""
import glob, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
SAVANT = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
W = {"walk": .69, "hit_by_pitch": .72, "single": .89, "double": 1.27, "triple": 1.62, "home_run": 2.10}
PA_OUT = {"field_out", "strikeout", "grounded_into_double_play", "force_out", "sac_fly", "field_error",
          "fielders_choice", "fielders_choice_out", "double_play", "strikeout_double_play", "sac_fly_double_play",
          "triple_play"}
GROUP = {**{k: "FB" for k in ("FF", "SI", "FC", "FA")}, **{k: "BR" for k in ("SL", "ST", "SV", "CU", "KC", "CS")},
         **{k: "OS" for k in ("CH", "FS", "FO", "SC", "KN", "EP")}}
SAV_CLS = {"ball": "ball", "blocked_ball": "ball", "pitchout": "ball", "called_strike": "called",
           "swinging_strike": "whiff", "swinging_strike_blocked": "whiff", "foul_tip": "whiff", "missed_bunt": "whiff",
           "foul": "foul", "foul_bunt": "foul", "bunt_foul_tip": "foul", "hit_into_play": "inplay", "hit_by_pitch": "hbp"}
API_CLS = {"B": "ball", "*B": "ball", "P": "ball", "V": "ball", "I": "ball", "C": "called", "A": "called",
           "S": "whiff", "W": "whiff", "T": "whiff", "M": "whiff", "Q": "whiff", "F": "foul", "L": "foul", "O": "foul",
           "R": "foul", "X": "inplay", "D": "inplay", "E": "inplay", "H": "hbp"}
COLS = ["season", "date", "game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "p_throws", "inning", "bat_home",
        "balls", "strikes", "ptype", "grp", "cls", "speed", "px", "pz", "sz_top", "sz_bot", "ls", "la", "last", "event",
        "is_pa", "woba", "xwoba", "bat_speed", "swing_len", "hc_x", "hc_y", "age_bat", "age_pit", "dre"]


def _finish(d):
    d["grp"] = d.ptype.map(GROUP)
    d["is_pa"] = d["last"] & (d.event.isin(PA_OUT) | d.event.isin(W.keys()))
    d["woba"] = np.where(d.is_pa, d.event.map(W).fillna(0.0), np.nan)
    for c in COLS:
        if c not in d: d[c] = np.nan
    return d[COLS].sort_values(["date", "game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)


def load(season):
    """Unified pitch table for a season (regular season only)."""
    cache = os.path.join(DATA, f"unified_{season}.parquet")
    if os.path.exists(cache): return pd.read_parquet(cache)
    if season <= 2025:
        s = pd.read_parquet(f"{SAVANT}{season}.parquet")
        s = s[s.game_type == "R"]
        d = pd.DataFrame({
            "season": season, "date": pd.to_datetime(s.game_date).dt.strftime("%Y%m%d").astype(int), "game_pk": s.game_pk,
            "at_bat": s.at_bat_number, "pitch_n": s.pitch_number, "batter": s.batter, "pitcher": s.pitcher, "stand": s.stand,
            "p_throws": s.p_throws, "inning": s.inning, "bat_home": (s.inning_topbot == "Bot"), "balls": s.balls,
            "strikes": s.strikes, "ptype": s.pitch_type, "cls": s.description.map(SAV_CLS), "speed": s.release_speed,
            "px": s.plate_x, "pz": s.plate_z, "sz_top": s.sz_top, "sz_bot": s.sz_bot, "ls": s.launch_speed,
            "la": s.launch_angle, "last": s.events.notna() & (s.events != ""), "event": s.events,
            "xwoba": s.estimated_woba_using_speedangle, "bat_speed": s.bat_speed, "swing_len": s.swing_length,
            "hc_x": s.hc_x, "hc_y": s.hc_y, "age_bat": s.age_bat, "age_pit": s.age_pit, "dre": s.delta_run_exp})
    else:
        fs = sorted(glob.glob(os.path.join(DATA, f"statsapi_1_{season}", "*.parquet")))
        s = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
        s = s[s.pitch_n > 0]
        d = pd.DataFrame({
            "season": season, "date": s.game_date.str.replace("-", "").astype(int), "game_pk": s.game_pk, "at_bat": s.at_bat,
            "pitch_n": s.pitch_n, "batter": s.batter, "pitcher": s.pitcher, "stand": s.stand, "p_throws": s.p_throws,
            "inning": s.inning, "bat_home": ~s.top.astype(bool), "balls": s.balls, "strikes": s.strikes, "ptype": s.pitch_type,
            "cls": s.call.map(API_CLS), "speed": s.speed, "px": s.px, "pz": s.pz, "sz_top": s.sz_top, "sz_bot": s.sz_bot,
            "ls": s.ls, "la": s.la, "last": s["last"].astype(bool), "event": s.event})
    d = _finish(d); d.to_parquet(cache); return d
