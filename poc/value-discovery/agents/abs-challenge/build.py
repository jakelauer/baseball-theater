"""Build one row per challenge-relevant pitch for the 2026 MLB regular season from the 30 Savant drawer files:
every challenge, plus every wrong call left unchallenged while a challenge was available ("available overturn")."""
import json, glob, pandas as pd, numpy as np, pathlib
H = pathlib.Path(__file__).resolve().parent
rows = []
for f in sorted(glob.glob(str(H / "scratch/raw/svc_catching-team_2026_mlb_regular_*.json"))):
    rows += json.load(open(f))["data"]
d = pd.DataFrame(rows)
print("rows", len(d), "unique play", d.play_id.nunique())
d = d.drop_duplicates("play_id").copy()
d["date"] = d.game_date.str[:10]
d["chal"] = d.is_challengeABS_review.astype(int); d["ot"] = d.is_challengeABS_overturned.astype(int)
d["orig_strike"] = d.original_isStrike_ump.astype(int)
d["side"] = np.where(d.orig_strike == 1, "batter", "defence")   # who may challenge this call
cp = d.challenging_player_id
d["role"] = np.select([d.chal == 0, cp == d.player_at_bat, cp == d.fielder_2, cp == d.pitcher], ["none", "batter", "catcher", "pitcher"], "unknown")
d["chal_team"] = np.where(d.side == "batter", d.bat_team_id, d.fld_team_id)
keep = ["play_id","game_pk","date","event_inning","outs","pre_ball_count","pre_strike_count","bat_score","fld_score","player_at_bat","batter_name_flipped","bat_side",
        "pitcher","pitcher_name_flipped","fielder_2","catcher_name_flipped","bat_team_id","fld_team_id","bat_team_abbr","fld_team_abbr","chal_team","side","role","challenging_player_id",
        "chal","ot","orig_strike","plate_X","plate_Z","strikeZoneTop","strikeZoneBottom","edge_dist_calc","sz_challenge_prob","is_challengeABS_reasonable_attempt",
        "sz_challenge_runs","sz_challenge_overturned_runs","sz_challenge_lost_runs","sz_challenge_runs_cost","sz_challenge_runs_available","is_strikeout_overturn","is_walk_overturn","is_strike3_removed","is_ball4_added"]
d = d[keep]
d.to_parquet(H / "scratch/challenges2026.parquet")
c = d[d.chal == 1]
print("challenges", len(c), "overturned", c.ot.sum(), round(c.ot.mean(), 4))
print(c.groupby("role").ot.agg(["size", "sum", "mean"]))
print("unchallenged wrong calls", (d.chal == 0).sum(), d[d.chal == 0].groupby("side").size().to_dict())
print(d.groupby(["side", "chal"])[["sz_challenge_runs_available", "sz_challenge_overturned_runs", "sz_challenge_lost_runs", "sz_challenge_runs_cost"]].sum().round(1))
print("games", d.game_pk.nunique(), d.date.min(), d.date.max())
