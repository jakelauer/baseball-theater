"""Build one plate-appearance table, 1998-2025, for the familiarity and mop-up tests.

Run from the worktree root:
    python3 poc/value-discovery/agents/r2-familiarity/build.py
Reads the prior study's processed plays ($WARDATA/events, read-only) and writes
scratch/pa.parquet (git-ignored). One row per plate appearance, in true chronological order
(games sorted by date, then the double-header digit in the game id, then play order).

Columns added here (all computed from plays BEFORE the current one, so nothing leaks forward):
  sp           1 if the pitcher started this game for his team
  tto          times this batter has already faced this pitcher in this game (0 = first trip)
  look         for a starter's PA: this is his k-th start against this batting club this season
  days_prev    days since his previous start against this club (NaN on a first look)
  start_no     his n-th start of the season (fatigue / calendar control)
  prior_s      this batter's PAs against this pitcher earlier this season, before today's game
  prior_c      the same over all seasons since 1998 (left-censored before 2003; used from 2003)
  app_look     for a reliever: his k-th appearance against this club this season
  ppp          1 if the pitcher is a position player pitching (definition in RESULT.md, N4)
"""
import numpy as np
import pandas as pd
from pathlib import Path

W = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
OUT = Path("poc/value-discovery/agents/r2-familiarity/scratch")
OUT.mkdir(parents=True, exist_ok=True)
COLS = ["season", "gid", "date", "site", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f",
        "pa", "dre", "we_pre_bat", "score_v", "score_h", "k", "walk", "iw", "hbp", "hr", "single", "double", "triple", "runs"]

parts = []
for y in range(1998, 2026):
    d = pd.read_parquet(W / f"{y}.parquet", columns=COLS)
    d["seq"] = np.arange(len(d))
    # position-player flag needs non-PA rows too? No: PA rows suffice (bat_f is the batter's position).
    pa = d[d["pa"] == 1].copy()
    npos = pa[pa["bat_f"].between(2, 10)].groupby("batter").size()  # PAs while playing a non-pitcher position or DH
    bf = pa.groupby("pitcher").size()
    pos_p = set(bf.index[(bf < 60).to_numpy() & (npos.reindex(bf.index).fillna(0) >= 30).to_numpy()])
    pa["ppp"] = pa["pitcher"].isin(pos_p).astype(np.int8)
    parts.append(pa)
    print(y, len(pa), "ppp pitchers", len(pos_p), "ppp BF", int(pa["ppp"].sum()), flush=True)

P = pd.concat(parts, ignore_index=True)
del parts
P["dh"] = P["gid"].str[-1].astype(int)
P = P.sort_values(["date", "dh", "gid", "seq"], kind="stable").reset_index(drop=True)
P["ord"] = np.arange(len(P))
for c in ["batter", "pitcher", "batteam", "pitteam", "site", "gid"]:
    P[c] = P[c].astype("category")
P["home_bat"] = (P["top_bot"] == 1).astype(np.int8)
P["dt"] = pd.to_datetime(P["date"].astype(str), format="%Y%m%d")
P["month"] = P["dt"].dt.month.clip(4, 9).astype(np.int8)  # March -> April, October -> September

# starter: first pitcher of each team in each game
first = P.groupby(["gid", "pitteam"], observed=True, sort=False)["pitcher"].transform("first")
P["sp"] = (P["pitcher"].astype(str) == first.astype(str)).astype(np.int8)

# times through the order within the game
P["tto"] = P.groupby(["gid", "pitcher", "batter"], observed=True, sort=False).cumcount().astype(np.int16)

# pitcher-game appearances, ordered in time
g = P.groupby(["season", "gid", "pitcher", "batteam"], observed=True, sort=False).agg(
    ord=("ord", "min"), dt=("dt", "first"), sp=("sp", "max")).reset_index().sort_values("ord")
g["look_any"] = g.groupby(["season", "pitcher", "batteam"], observed=True).cumcount() + 1
s = g[g["sp"] == 1].copy()
s["look"] = s.groupby(["season", "pitcher", "batteam"], observed=True).cumcount() + 1
s["start_no"] = s.groupby(["season", "pitcher"], observed=True).cumcount() + 1
s["days_prev"] = (s["dt"] - s.groupby(["season", "pitcher", "batteam"], observed=True)["dt"].shift()).dt.days
s["days_rest"] = (s["dt"] - s.groupby(["season", "pitcher"], observed=True)["dt"].shift()).dt.days
key = ["season", "gid", "pitcher", "batteam"]
P = P.merge(s[key + ["look", "start_no", "days_prev", "days_rest"]], on=key, how="left")
P = P.merge(g[key + ["look_any"]].rename(columns={"look_any": "app_look"}), on=key, how="left")

# batter-vs-pitcher prior PAs, before today's game. Count all PAs, then subtract today's.
P = P.sort_values("ord").reset_index(drop=True)
cum_c = P.groupby(["batter", "pitcher"], observed=True, sort=False).cumcount()
cum_s = P.groupby(["season", "batter", "pitcher"], observed=True, sort=False).cumcount()
P["prior_c"] = (cum_c - P["tto"]).astype(np.int32)
P["prior_s"] = (cum_s - P["tto"]).astype(np.int32)
# the batter's PAs in the starter's earlier meetings with this club this season (for "hitters vs scouting")
P = P.drop(columns=["seq", "dt"])
P.to_parquet(OUT / "pa.parquet", index=False)
print("rows", len(P), "cols", list(P.columns))
