"""adv-drain step 1: event table with my own RE24 / linear weights, pitcher-games, team-games.

Run from the worktree root:  python3 poc/value-discovery/agents/adv-drain/tables.py
Reads scratch/pa_<year>.parquet (build.py).  Writes scratch/ev.parquet, scratch/pg.parquet, scratch/tg.parquet.
Independent of pitch-drain / count-ledger code: own pitch counting, own run expectancy, own lags.
"""
from pathlib import Path

import numpy as np
import pandas as pd

S = Path("poc/value-discovery/agents/adv-drain/scratch")


def season(y):
    d = pd.read_parquet(S / f"pa_{y}.parquet")
    d["runs"] = d.runs.fillna(0).astype(np.int8)
    d["hi"] = (d.gid + "_" + d.inning.astype(str) + "_" + d.top_bot.astype(str))
    # runs from this event to end of half-inning
    d["ror"] = d.iloc[::-1].groupby("hi", sort=False).runs.cumsum().iloc[::-1]
    d["st"] = d.base.astype(int) * 3 + d.outs_pre.clip(0, 2).astype(int)
    re = d.groupby("st").ror.mean()
    d["re_pre"] = d.st.map(re)
    nxt = d.groupby("hi", sort=False).re_pre.shift(-1).fillna(0.0)
    d["re24"] = (d.runs + nxt - d.re_pre).astype(np.float32)
    pa = d.pa == 1
    lw = d[pa].groupby("res").re24.mean()
    d["lw"] = np.where(pa, d.res.map(lw), 0.0).astype(np.float32)
    d.loc[pa, "lw"] -= d.loc[pa, "lw"].mean()  # centred: average PA = 0
    # pitches: PA rows (fill missing with season mean by result); inning-ending non-PA events keep their own pitches
    m = d[pa].groupby("res").np_mine.transform("mean")
    d.loc[pa, "np_mine"] = d.loc[pa, "np_mine"].fillna(m)
    end_nonpa = (~pa) & (d.outs_post == 3)
    d["np"] = np.where(pa, d.np_mine, np.where(end_nonpa, d.np_mine.fillna(0), 0.0)).astype(np.float32)
    d["outs"] = (d.outs_post - d.outs_pre).astype(np.int8)
    d["day"] = (pd.to_datetime(d.date.astype(str), format="%Y%m%d") - pd.Timestamp("1970-01-01")).dt.days.astype(np.int32)
    d["home"] = d.gid.str[:3]
    keep = ["season", "gid", "gnum", "day", "inning", "top_bot", "home", "batteam", "pitteam", "batter", "pitcher", "lp", "bathand", "pithand",
            "pa", "res", "np", "outs", "runs", "re24", "lw", "score_v", "score_h"]
    return d[keep]


def main():
    ev = pd.concat([season(y) for y in range(1998, 2026)], ignore_index=True)
    for c in ("gid", "home", "batteam", "pitteam", "batter", "pitcher", "res", "bathand", "pithand"):
        ev[c] = ev[c].astype("category")
    ev["ord"] = np.arange(len(ev), dtype=np.int64)
    first = ev.groupby(["gid", "pitteam"], observed=True).pitcher.transform("first")
    ev["is_st"] = (ev.pitcher.astype(str) == first.astype(str)).to_numpy()
    ev.to_parquet(S / "ev.parquet", index=False)
    print("events", len(ev), "PA", int(ev.pa.sum()))

    pg = ev.groupby(["gid", "pitteam", "pitcher"], observed=True, sort=False).agg(
        season=("season", "first"), day=("day", "first"), gnum=("gnum", "first"), home=("home", "first"), opp=("batteam", "first"),
        bf=("pa", "sum"), np=("np", "sum"), outs=("outs", "sum"), runs=("runs", "sum"), re24=("re24", "sum"), lw=("lw", "sum"),
        is_st=("is_st", "first"), ord=("ord", "first")).reset_index()
    for c in ("gid", "pitteam", "pitcher", "home", "opp"):
        pg[c] = pg[c].astype(str)
    pg.to_parquet(S / "pg.parquet", index=False)
    print("pitcher-games", len(pg))

    g = pg.groupby(["gid", "pitteam"])
    tg = g.agg(season=("season", "first"), day=("day", "first"), gnum=("gnum", "first"), home=("home", "first"), opp=("opp", "first"),
               ra=("runs", "sum"), re_all=("re24", "sum"), bf_all=("bf", "sum"), np_all=("np", "sum")).reset_index()
    st = pg[pg.is_st].set_index(["gid", "pitteam"])[["pitcher", "bf", "np", "outs", "re24"]].add_prefix("st_")
    pen = pg[~pg.is_st].groupby(["gid", "pitteam"]).agg(pen_bf=("bf", "sum"), pen_np=("np", "sum"), pen_re=("re24", "sum"), pen_lw=("lw", "sum"),
                                                       pen_runs=("runs", "sum"), pen_outs=("outs", "sum"))
    tg = tg.join(st, on=["gid", "pitteam"]).join(pen, on=["gid", "pitteam"])
    for c in pen.columns:
        tg[c] = tg[c].fillna(0)
    inn = ev.groupby("gid", observed=True).inning.max()
    tg["extras"] = (tg.gid.map(inn.rename(index=str)) > 9).astype(float)
    rs = tg.set_index(["gid", "opp"]).ra  # runs scored by team = runs allowed by opponent
    tg["rs"] = rs.reindex(pd.MultiIndex.from_arrays([tg.gid, tg.pitteam])).to_numpy()
    tg.to_parquet(S / "tg.parquet", index=False)
    print("team-games", len(tg), tg.groupby(tg.season <= 2014)[["ra", "pen_np", "st_outs"]].mean())


if __name__ == "__main__":
    main()
