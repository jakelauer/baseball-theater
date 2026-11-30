"""adv-series: how many extra pitches does the most patient regular see in a season, and how many
of them come from relievers? Raw Retrosheet, own pitch counter. Run from the worktree root."""
from pathlib import Path
import numpy as np, pandas as pd
W = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet")
PITCH = set("BCFHIKLMOPQRSTUVXY")
for y in [2005, 2015, 2019, 2023, 2024, 2025]:
    d = pd.read_csv(W / f"{y}plays.zip", usecols=["gid", "pitteam", "pitcher", "batter", "pitches", "pa", "gametype"], low_memory=False)
    d = d[(d.gametype == "regular") & (d.pa == 1)].reset_index(drop=True)
    d["np"] = d.pitches.map(lambda s: sum(c in PITCH for c in s) if isinstance(s, str) else np.nan)
    first = d.drop_duplicates(["gid", "pitteam"])[["gid", "pitteam", "pitcher"]].rename(columns={"pitcher": "st"})
    d = d.merge(first, on=["gid", "pitteam"])
    d["pen"] = d.pitcher != d.st
    lg = d.np.mean(); lgpen = d.loc[d.pen, "np"].mean()
    b = d.groupby("batter").agg(pa=("pa", "size"), np=("np", "sum"), pen_pa=("pen", "sum"))
    b = b[b.pa >= 502]
    b["extra"] = b.np - b.pa * lg
    top = b.sort_values("extra").iloc[-1]
    print(y, f"lg P/PA {lg:.3f}; qualified n={len(b)}; most extra pitches {top.extra:.0f} on {top.pa:.0f} PA; his PA vs relievers share {top.pen_pa / top.pa:.2f}; "
          f"90th pct extra {b.extra.quantile(.9):.0f}")
