"""adv-drain: independent rebuild of plate appearances and pitcher-games from raw Retrosheet.

Run from the worktree root:  python3 poc/value-discovery/agents/adv-drain/build.py
Writes scratch/pa_<year>.parquet (one row per event, PA flag) for 1998-2025 regular season.
Pitch count is my own count of pitch characters in the `pitches` string (not the file's nump):
pitch codes A B C F H I K L M N? O P Q R S T U V X Y; N (no pitch) and markers
(. > * + digits 1-3 pickoffs, ` ~ etc.) are not pitches.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = Path("poc/value-discovery/agents/adv-drain/scratch")
PITCH = set("ABCFHIKLMOPQRSTUVXY")
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "pitches", "nump", "pa", "outs_pre", "outs_post",
        "br1_pre", "br2_pre", "br3_pre", "runs", "date", "gametype", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k",
        "lp", "bathand", "pithand", "score_v", "score_h"]


def npitch(s):
    if not isinstance(s, str) or s == "":
        return np.nan
    return sum(c in PITCH for c in s)


def main():
    for y in range(1998, 2026):
        with zipfile.ZipFile(WARDATA / "retrosheet" / f"{y}plays.zip") as z:
            name = [n for n in z.namelist() if n.endswith(".csv")][0]
            d = pd.read_csv(z.open(name), usecols=COLS, dtype={"pitches": str, "br1_pre": str, "br2_pre": str, "br3_pre": str}, low_memory=False)
        d = d[d.gametype == "regular"].copy()
        d["np_mine"] = d.pitches.map(npitch).astype("float32")
        d.loc[d.pa != 1, "np_mine"] = np.where(d.loc[d.pa != 1, "np_mine"].notna(), d.loc[d.pa != 1, "np_mine"], 0)
        d["base"] = (d.br1_pre.notna().astype(np.int8) + 2 * d.br2_pre.notna() + 4 * d.br3_pre.notna()).astype(np.int8)
        res = np.select([d.hr == 1, d.triple == 1, d.double == 1, d.single == 1, d.iw == 1, d.walk == 1, d.hbp == 1, d.k == 1],
                        ["HR", "3B", "2B", "1B", "IW", "BB", "HBP", "K"], "OUT_OTHER")
        d["res"] = np.where(d.pa == 1, res, "NOPA")
        d["season"] = y
        d["gnum"] = d.gid.str[-1].astype(np.int8)
        keep = ["season", "gid", "gnum", "date", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bathand", "pithand",
                "pa", "res", "np_mine", "nump", "outs_pre", "outs_post", "base", "runs", "score_v", "score_h"]
        d = d[keep]
        d.to_parquet(OUT / f"pa_{y}.parquet", index=False)
        p = d[d.pa == 1]
        agree = (p.np_mine == p.nump).mean()
        print(y, len(d), "PA", len(p), "missing pitch str", round(p.np_mine.isna().mean(), 4), "agree with nump", round(agree, 4), flush=True)


if __name__ == "__main__":
    main()
