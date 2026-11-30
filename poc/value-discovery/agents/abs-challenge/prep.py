"""Join 2026 called pitches (Savant CSV export) to the challenge table; rebuild the umpire's ORIGINAL call,
the ABS verdict from pitch location, and each team's challenges remaining before every pitch.
Writes scratch/called2026.parquet. Also writes slim called-pitch files for 2024 and 2025 from the lead's data."""
import glob, pathlib, numpy as np, pandas as pd
H = pathlib.Path(__file__).resolve().parent
from lib import edge_dist

import sys
OLD = len(sys.argv) > 1 and sys.argv[1] == 'old'   # 'old' = only rebuild the 2024/2025 slim files
if not OLD:
    d = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(H / "scratch/called2026/*.parquet")))], ignore_index=True)
    d = d.dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot"]).copy()
    d["final_strike"] = (d.description == "called_strike").astype(int)
    c = pd.read_parquet(H / "scratch/challenges2026.parquet")
    abs_games = set(c.game_pk)
    ch = c[c.chal == 1]
    m = d[["game_pk", "at_bat_number", "pitch_number", "batter", "pitcher", "balls", "strikes", "plate_x", "plate_z"]].merge(
        ch[["play_id", "game_pk", "player_at_bat", "pitcher", "pre_ball_count", "pre_strike_count", "plate_X", "plate_Z"]],
        left_on=["game_pk", "batter", "pitcher", "balls", "strikes"], right_on=["game_pk", "player_at_bat", "pitcher", "pre_ball_count", "pre_strike_count"])
    m["dd"] = (m.plate_x - m.plate_X).abs() + (m.plate_z - m.plate_Z).abs()
    m = m[m.dd < 0.02].sort_values("dd").drop_duplicates("play_id").drop_duplicates(["game_pk", "at_bat_number", "pitch_number"])
    print("challenges", len(ch), "matched to a called pitch", len(m))
    d = d.merge(m[["game_pk", "at_bat_number", "pitch_number", "play_id"]], how="left", on=["game_pk", "at_bat_number", "pitch_number"])
    d = d.merge(ch[["play_id", "ot", "role", "challenging_player_id", "edge_dist_calc", "sz_challenge_overturned_runs", "sz_challenge_prob"]], how="left", on="play_id")
    d["chal"] = d.play_id.notna().astype(int); d["ot"] = d.ot.fillna(0).astype(int)
    d["orig_strike"] = np.where(d.ot == 1, 1 - d.final_strike, d.final_strike)
    d["edge"] = edge_dist(d.plate_x.values, d.plate_z.values, d.sz_top.values, d.sz_bot.values)
    d["abs_strike"] = (d.edge < 0).astype(int)
    x = d[d.chal == 1]
    print("edge distance vs Savant's: corr", round(np.corrcoef(x.edge, x.edge_dist_calc)[0, 1], 4), "median abs diff (in)", round((x.edge - x.edge_dist_calc).abs().median(), 3))
    print("ABS verdict from location agrees with the challenge outcome:", round(((x.orig_strike != x.abs_strike) == (x.ot == 1)).mean(), 4))
    d["wrong"] = (d.orig_strike != d.abs_strike).astype(int)
    d["abs_game"] = d.game_pk.isin(abs_games)
    top = d.inning_topbot == "Top"
    d["bat_team"] = np.where(top, d.away_team, d.home_team); d["fld_team"] = np.where(top, d.home_team, d.away_team)
    d["agg_team"] = np.where(d.orig_strike == 1, d.bat_team, d.fld_team)      # the team the call went against
    d["side"] = np.where(d.orig_strike == 1, "batter", "defence")
    # challenges remaining before each pitch, per team: start 2, lose one on a failed challenge;
    # in extra innings a team that starts the inning with none gets one [read: mlb.com/news/abs-challenge-system-mlb-2026]
    d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    rem = np.zeros(len(d), dtype=np.int8)
    g = d.game_pk.values; inn = d.inning.values; ag = d.agg_team.values; ch_ = d.chal.values; ot_ = d.ot.values
    home = d.home_team.values; away = d.away_team.values
    state = {}; cur = None; last_inn = {}
    for i in range(len(d)):
        if g[i] != cur:
            cur = g[i]; state = {home[i]: 2, away[i]: 2}; cur_inn = 0
        if inn[i] != cur_inn:
            cur_inn = inn[i]
            if cur_inn >= 10:
                for t in state:
                    if state[t] == 0: state[t] = 1
        rem[i] = state[ag[i]]
        if ch_[i] and not ot_[i]: state[ag[i]] = max(0, state[ag[i]] - 1)
    d["rem"] = rem
    print("challenges made with 0 remaining by our count (should be ~0):", int(((d.chal == 1) & (d.rem == 0)).sum()))
    # check against Savant's own list of unchallenged wrong calls (it lists them only when a challenge was available)
    sav = c[c.chal == 0]
    mine = d[(d.wrong == 1) & (d.chal == 0) & (d.rem > 0) & d.abs_game]
    print("unchallenged wrong calls with a challenge available: Savant", len(sav), "ours", len(mine))
    d.to_parquet(H / "scratch/called2026.parquet")
    print(d.shape, d.game_pk.nunique(), "games;", int(d.abs_game.sum()), "called pitches in ABS games")

SRC = H.parent.parent / "data" / "savant_pitch"
for yr in ((2024, 2025) if OLD else ()):
    cols = ["game_date", "game_pk", "at_bat_number", "pitch_number", "batter", "pitcher", "fielder_2", "stand", "description", "balls", "strikes",
            "plate_x", "plate_z", "sz_top", "sz_bot", "delta_run_exp", "zone", "inning", "inning_topbot", "home_team", "away_team"]
    y = pd.read_parquet(SRC / f"{yr}.parquet", columns=cols)
    sw = y[["batter", "zone", "description"]].copy()
    sw["oz"] = sw.zone >= 11; sw["swing"] = sw.description.isin(["swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play", "foul_bunt", "missed_bunt", "bunt_foul_tip"])
    sw["take_iz_strike"] = (~sw.oz) & (sw.description == "called_strike")
    b = sw.groupby("batter").agg(n=("oz", "size"), oz=("oz", "sum"), chase=("swing", lambda s: 0), iz_take=("take_iz_strike", "sum"))
    b["chase"] = sw[sw.oz].groupby("batter").swing.mean(); b["iz_swing"] = sw[~sw.oz].groupby("batter").swing.mean()
    b.to_parquet(H / f"scratch/batter_swing_{yr}.parquet")
    y = y[y.description.isin(["ball", "blocked_ball", "called_strike"])].dropna(subset=["plate_x", "plate_z"]).copy()
    y["orig_strike"] = (y.description == "called_strike").astype(int); y["game_date"] = y.game_date.astype(str).str[:10]
    y.to_parquet(H / f"scratch/called{yr}.parquet"); print(yr, len(y))
