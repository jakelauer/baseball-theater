"""C04 attack: rebuild 2024 (development) Savant in the 2026 Stats API extract's layout, closer to the real fetcher
(poc/analytics/lib/fetch_statsapi_season.py) than the builder's emulate_statsapi.py, with optional perturbations.

Base layout follows the builder's emulator (post-play runners and outs = next PA's start state; rbi = runs in PA).
Fetcher semantics added:
  --final-pitcher   every pitch of a PA credited to the PA's last pitcher (Stats API matchup.pitcher)
  --auto-stale      automatic balls/strikes (pitch-clock calls) are NOT isPitch: dropped, and the next pitch's count
                    is the count after the previous real pitch (the fetcher only updates the count on isPitch events)
Perturbations (what could differ between Savant labels/precision and the Stats API's):
  --la-jitter       launch angle unrounded: la + U(-0.5, 0.5); launch speed + U(-0.05, 0.05)
  --swap P          each FC is relabelled SL, and each SL/ST relabelled FC, with probability P (cross-group noise)
  --pswap Q         a fraction Q of pitchers who throw FC get ALL their FC labelled SL this season (systematic,
                    pitcher-level; last season's Savant norm keeps the old label)
  --untyped U       a random fraction U of pitches lose their pitch type
Seed: EMUL_SEED (default 11).
Run: python3 poc/analytics-team/verify/C04/emulate2026.py <tag> [flags]; writes verify/C04/scratch/emul_<tag>/all.parquet
"""
import argparse, os
import numpy as np, pandas as pd
ap = argparse.ArgumentParser()
ap.add_argument("tag"); ap.add_argument("--season", type=int, default=2024)
ap.add_argument("--final-pitcher", action="store_true"); ap.add_argument("--auto-stale", action="store_true")
ap.add_argument("--la-jitter", action="store_true"); ap.add_argument("--swap", type=float, default=0.0)
ap.add_argument("--pswap", type=float, default=0.0); ap.add_argument("--untyped", type=float, default=0.0)
a = ap.parse_args(); assert a.season in (2023, 2024)
rng = np.random.default_rng(int(os.environ.get("EMUL_SEED", "11")))
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
CALL = {"ball": "B", "blocked_ball": "*B", "pitchout": "P", "called_strike": "C", "swinging_strike": "S",
        "swinging_strike_blocked": "W", "foul_tip": "T", "missed_bunt": "M", "foul": "F", "foul_bunt": "L",
        "bunt_foul_tip": "R", "hit_into_play": "X", "hit_by_pitch": "H", "automatic_ball": "V", "automatic_strike": "A"}
cols = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "pitcher", "batter", "stand", "p_throws",
        "balls", "strikes", "pitch_type", "description", "events", "launch_speed", "launch_angle", "outs_when_up",
        "on_1b", "on_2b", "on_3b", "inning", "inning_topbot", "home_team", "bat_score", "post_bat_score"]
s = pd.read_parquet(f"{SAV}{a.season}.parquet", columns=cols)
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
first = s.drop_duplicates(["game_pk", "at_bat_number"], keep="first").set_index(["game_pk", "at_bat_number"])
lastr = s.drop_duplicates(["game_pk", "at_bat_number"], keep="last").set_index(["game_pk", "at_bat_number"])
P = pd.DataFrame({"inning": first.inning, "topbot": first.inning_topbot, "outs0": first.outs_when_up,
                  "on1": first.on_1b, "on2": first.on_2b, "on3": first.on_3b, "ev": lastr.events,
                  "b0": first.bat_score, "b1": lastr.post_bat_score, "fp": lastr.pitcher}).reset_index()
half = [P.game_pk, P.inning, P.topbot]
nxt = P.groupby(half)[["outs0", "on1", "on2", "on3"]].shift(-1)
P["outs_end"] = nxt.outs0.fillna(3).astype(int)
for c in ("on1", "on2", "on3"): P["p" + c] = np.where(nxt.outs0.notna(), nxt[c], np.nan)
P["rbi"] = (P.b1 - P.b0).clip(lower=0)
s = s.merge(P[["game_pk", "at_bat_number", "ev", "outs_end", "pon1", "pon2", "pon3", "rbi", "fp"]], on=["game_pk", "at_bat_number"])
if a.final_pitcher: s["pitcher"] = s.fp
if a.auto_stale:
    auto = s.description.isin(["automatic_ball", "automatic_strike"])
    print("automatic calls dropped:", int(auto.sum()))
    s = s[~auto].reset_index(drop=True)
    # count before each remaining pitch = count after the previous remaining pitch in the PA (fetcher logic):
    # after-pitch count is the next row's Savant count, unknown for the last pitch (never used)
    g = s.groupby(["game_pk", "at_bat_number"])
    pb, ps_ = g.balls.shift(1), g.strikes.shift(1)
    d0 = s.description
    # approximate the after-pitch count of the previous real pitch from its own call (ball +1, strike +1 below 2, foul)
    prev_desc = g.description.shift(1)
    isb = prev_desc.isin(["ball", "blocked_ball", "pitchout"]); iss = prev_desc.isin(["called_strike", "swinging_strike", "swinging_strike_blocked", "foul_tip", "missed_bunt"])
    isf = prev_desc.isin(["foul", "foul_bunt", "bunt_foul_tip"])
    nb = (pb + isb).clip(upper=3); ns = np.where(iss, ps_ + 1, np.where(isf & (ps_ < 2), ps_ + 1, ps_)).clip(max=2)
    stale = pb.notna() & ((nb != s.balls) | (ns != s.strikes))
    print("pitches whose count changes (stale after a dropped automatic call):", int(stale.sum()))
    s.loc[pb.notna(), "balls"] = nb[pb.notna()].astype(int); s.loc[pb.notna(), "strikes"] = pd.Series(ns, index=s.index)[pb.notna()].astype(int)
    s.loc[pb.isna(), ["balls", "strikes"]] = 0
s["pitch_number"] = s.groupby(["game_pk", "at_bat_number"]).cumcount() + 1
pt = s.pitch_type.copy()
if a.swap > 0:
    u = rng.random(len(s))
    pt = np.where((pt == "FC") & (u < a.swap), "SL", np.where(pt.isin(["SL", "ST"]) & (u < a.swap), "FC", pt))
    pt = pd.Series(pt).where(s.pitch_type.notna(), None)
if a.pswap > 0:
    fcp = s.pitcher[s.pitch_type == "FC"].unique()
    pick = set(rng.choice(fcp, int(round(a.pswap * len(fcp))), replace=False))
    m = s.pitcher.isin(pick) & (pd.Series(pt) == "FC")
    print("pitchers relabelled FC->SL:", len(pick), "of", len(fcp), "pitches:", int(m.sum()))
    pt = pd.Series(pt).where(~m, "SL")
if a.untyped > 0:
    pt = pd.Series(pt).where(rng.random(len(s)) >= a.untyped, None)
ls_, la_ = s.launch_speed.astype(float), s.launch_angle.astype(float)
if a.la_jitter:
    la_ = la_ + rng.uniform(-0.5, 0.5, len(s)); ls_ = (ls_ + rng.uniform(-0.05, 0.05, len(s))).round(2)
last = s.groupby(["game_pk", "at_bat_number"]).pitch_number.transform("max") == s.pitch_number
out = pd.DataFrame({
    "game_pk": s.game_pk, "game_date": pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d"), "venue": s.home_team,
    "at_bat": s.at_bat_number - 1, "inning": s.inning, "top": s.inning_topbot == "Top", "batter": s.batter,
    "pitcher": s.pitcher, "stand": s.stand, "p_throws": s.p_throws, "event": s.ev, "rbi": s.rbi,
    "on1": s.pon1, "on2": s.pon2, "on3": s.pon3, "outs_end": s.outs_end, "ump": None, "pitch_n": s.pitch_number,
    "last": last, "balls": s.balls, "strikes": s.strikes, "pitch_type": pd.Series(pt).to_numpy(),
    "call": s.description.map(CALL), "ls": ls_.where(s.description == "hit_into_play"),
    "la": la_.where(s.description == "hit_into_play")})
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"emul_{a.tag}")
os.makedirs(d, exist_ok=True); out.to_parquet(os.path.join(d, "all.parquet"))
print("wrote", len(out), "rows to", d)
