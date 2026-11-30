"""adv-series: independent rebuild (does NOT use adv-drain's or series-pitchers' tables).

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/adv-series/build.py

Reads raw Retrosheet play-by-play zips (read-only) and writes two scratch tables:
  scratch/pg.parquet  one row per pitcher per game per pitching team (pitches, batters faced,
                      runs charged while he was in, innings entered/left, starter flag)
  scratch/tg.parquet  one row per batting team per game (runs, runs in innings 7+, pitches seen,
                      opposing pitchers used, distinct is added later, opposing starter's line)
Pitch count = letters in the Retrosheet pitch string that are real pitches
(B C F H I K L M O P Q R S T U V X Y), on plate-appearance-ending rows only. Missing strings
(about 6% of 1998 PAs) are filled with the season's mean pitches per PA.
"""
from pathlib import Path

import numpy as np
import pandas as pd

W = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet")
OUT = Path("poc/value-discovery/agents/adv-series/scratch")
OUT.mkdir(parents=True, exist_ok=True)
PITCH = set("BCFHIKLMOPQRSTUVXY")
COLS = ["gid", "inning", "batteam", "pitteam", "site", "pitcher", "pitches", "pa", "runs", "date", "gametype"]


def npitch(s):
    if not isinstance(s, str):
        return np.nan
    return sum(ch in PITCH for ch in s)


pgs, tgs = [], []
for y in range(1998, 2026):
    d = pd.read_csv(W / f"{y}plays.zip", usecols=COLS, low_memory=False)
    d = d[d.gametype == "regular"].reset_index(drop=True)
    d["ord"] = np.arange(len(d))
    d["np"] = np.where(d.pa == 1, d.pitches.map(npitch), 0.0)
    m = d.loc[d.pa == 1, "np"].mean()
    d.loc[(d.pa == 1) & d.np.isna(), "np"] = m
    d["late"] = d.inning >= 7
    d["r_late"] = d.runs * d.late
    # pitcher lines
    g = d.groupby(["gid", "pitteam", "pitcher"], sort=False).agg(np=("np", "sum"), bf=("pa", "sum"), r=("runs", "sum"), o0=("ord", "min"),
                                                               inn0=("inning", "min"), inn1=("inning", "max")).reset_index()
    g["is_st"] = g.groupby(["gid", "pitteam"]).o0.rank(method="first") == 1
    g["season"] = y
    pgs.append(g)
    t = d.groupby(["gid", "batteam"], sort=False).agg(pitteam=("pitteam", "first"), site=("site", "first"), date=("date", "first"),
                                                     rs=("runs", "sum"), r_late=("r_late", "sum"), pa=("pa", "sum"), np_seen=("np", "sum"),
                                                     inn=("inning", "max")).reset_index()
    t["season"] = y
    tgs.append(t)
    print(y, len(d), flush=True)

pg = pd.concat(pgs, ignore_index=True)
tg = pd.concat(tgs, ignore_index=True)
# opposing starter's line and bullpen, attached to the batting team's row
st = pg[pg.is_st][["gid", "pitteam", "pitcher", "np", "bf", "r", "inn1"]].rename(columns={"pitcher": "ost", "np": "ost_np", "bf": "ost_bf", "r": "ost_r", "inn1": "ost_inn"})
cnt = pg.groupby(["gid", "pitteam"]).agg(o_apps=("pitcher", "size"), o_np=("np", "sum")).reset_index()
tg = tg.merge(st, on=["gid", "pitteam"], how="left").merge(cnt, on=["gid", "pitteam"], how="left")
tg["o_pen_np"] = tg.o_np - tg.ost_np
tg["o_rel"] = tg.o_apps - 1
tg["r_pen"] = tg.rs - tg.ost_r  # runs while the opposing bullpen pitched (charged-to-starter convention aside: runs scored on plays with a reliever in)
pg.to_parquet(OUT / "pg.parquet", index=False)
tg.to_parquet(OUT / "tg.parquet", index=False)
print("team-games", len(tg), "pitcher-games", len(pg))
