"""series-pitchers: build team-game, series and lag tables.

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/series-pitchers/build.py

Inputs (read-only):
  - agents/adv-drain/scratch/ev.parquet, pg.parquet: adv-drain's independent rebuild of Retrosheet
    1998-2025 regular-season events and pitcher-games (pitch counts from the `pitches` string;
    missing 1998-99 strings filled with the season mean for the PA result). Provenance:
    agents/adv-drain/build.py and tables.py. Reused instead of re-parsing the raw zips.
  - $WARDATA/retrosheet/gameinfo.zip (site, final score), allplayers.zip (games by position).
Outputs: scratch/tg.parquet (one row per batting team per game), scratch/series.parquet.
"""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
ADV = Path("poc/value-discovery/agents/adv-drain/scratch")
OUT = Path("poc/value-discovery/agents/series-pitchers/scratch")


def position_players():
    """Players who are not pitchers by trade: over 1998-2025 they played more games at a
    non-pitching fielding position (or DH) than they pitched, and pitched under 40 games.
    Two-way players with real pitching careers (Ohtani, Kieschnick) are excluded by hand below."""
    with zipfile.ZipFile(WARDATA / "retrosheet" / "allplayers.zip") as z:
        a = pd.read_csv(z.open("allplayers.csv"), low_memory=False)
    a = a[(a.season >= 1990) & (a.season <= 2025)]
    pos = ["g_c", "g_1b", "g_2b", "g_3b", "g_ss", "g_lf", "g_cf", "g_rf", "g_dh"]
    c = a.groupby("id")[["g_p", "g_sp"] + pos].sum()
    c["fld"] = c[pos].sum(axis=1)
    pp = c[(c.fld > c.g_p) & (c.g_p < 40) & (c.g_sp < 5)]
    return set(pp.index) - {"ohtas001", "kiesb001", "lorem001", "ankir001"}


def main():
    ev = pd.read_parquet(ADV / "ev.parquet", columns=["season", "gid", "day", "gnum", "inning", "batteam", "pitteam", "batter",
                                                      "pitcher", "lp", "pa", "np", "runs", "lw", "is_st", "ord", "res"])
    ev["res"] = ev.res.astype(str)
    ev["bb"] = ev.res.isin(["BB", "HBP"]).astype(float)
    ev["so"] = (ev.res == "K").astype(float)
    for c in ["gid", "batteam", "pitteam", "batter", "pitcher"]:
        ev[c] = ev[c].astype(str)
    ev["np"] = ev.np.fillna(0)
    pp = position_players()
    ev["pos_p"] = ev.pitcher.isin(pp)
    print("events", len(ev), "position-player pitchers appearing", ev.loc[ev.pos_p, "pitcher"].nunique(), flush=True)

    # ---- lineup traits, measured in the hitter's OTHER games that season (leave the game out) ----
    pa = ev[ev.pa == 1]
    bg = pa.groupby(["season", "batter", "gid"], sort=False).agg(n=("pa", "size"), np=("np", "sum"), lw=("lw", "sum"), bb=("bb", "sum"), so=("so", "sum")).reset_index()
    tot = bg.groupby(["season", "batter"])[["n", "np", "lw", "bb", "so"]].transform("sum")
    lg = pa.groupby("season").agg(lg_np=("np", "mean"), lg_lw=("lw", "mean"), lg_bb=("bb", "mean"), lg_so=("so", "mean"))
    bg = bg.join(lg, on="season")
    K = 100.0  # shrink toward the league mean with 100 PA of prior weight
    on, onp, olw = tot.n - bg.n, tot.np - bg.np, tot.lw - bg.lw
    bg["pat_oos"] = (onp + K * bg.lg_np) / (on + K) - bg.lg_np
    bg["q_oos"] = (olw + K * bg.lg_lw) / (on + K) - bg.lg_lw
    bg["bb_oos"] = (tot.bb - bg.bb + K * bg.lg_bb) / (on + K) - bg.lg_bb   # walk + hit-by-pitch rate in his other games
    bg["so_oos"] = (tot.so - bg.so + K * bg.lg_so) / (on + K) - bg.lg_so   # strikeout rate in his other games
    first = pa[pa.lp.between(1, 9)].drop_duplicates(["gid", "batteam", "lp"])[["season", "gid", "batteam", "batter"]]
    first = first.merge(bg[["season", "batter", "gid", "pat_oos", "q_oos", "bb_oos", "so_oos"]], on=["season", "batter", "gid"])
    lineup = first.groupby(["gid", "batteam"]).agg(lu_pat=("pat_oos", "mean"), lu_q=("q_oos", "mean"), lu_bb=("bb_oos", "mean"), lu_so=("so_oos", "mean"), lu_n=("batter", "size")).reset_index()

    # ---- starter quality in his other games that season (linear-weight runs per batter, shrunk) ----
    sg = pa[pa.is_st].groupby(["season", "pitcher", "gid"], sort=False).agg(n=("pa", "size"), lw=("lw", "sum")).reset_index()
    st = sg.groupby(["season", "pitcher"])[["n", "lw"]].transform("sum")
    sg["st_q"] = (st.lw - sg.lw) / (st.n - sg.n + 200.0)  # centred lw, so the prior mean is 0
    sg = sg.rename(columns={"pitcher": "st_pitcher"})[["gid", "st_pitcher", "st_q"]]

    # ---- one row per batting team per game ----
    ev["late"] = ev.inning >= 7
    ev["r_st"] = ev.runs * ev.is_st
    ev["r_late"] = ev.runs * (ev.inning >= 7)
    ev["r_79"] = ev.runs * ev.inning.between(7, 9)
    ev["r_13"] = ev.runs * (ev.inning <= 3)
    ev["r_46"] = ev.runs * ev.inning.between(4, 6)
    ev["np_st"] = ev.np * ev.is_st
    ev["pa_st"] = ev.pa * ev.is_st
    ev["np_pos"] = ev.np * ev.pos_p
    ev["np9"] = ev.np * (ev.inning <= 9)
    ev["pa9"] = ev.pa * (ev.inning <= 9)
    g = ev.groupby(["gid", "batteam"], sort=False)
    tg = g.agg(season=("season", "first"), day=("day", "first"), gnum=("gnum", "first"), opp=("pitteam", "first"),
               rs=("runs", "sum"), pa=("pa", "sum"), np_seen=("np", "sum"), np_st=("np_st", "sum"), pa_st=("pa_st", "sum"),
               r_st=("r_st", "sum"), r_late=("r_late", "sum"), r_79=("r_79", "sum"), r_13=("r_13", "sum"), r_46=("r_46", "sum"),
               np_pos=("np_pos", "sum"), np9=("np9", "sum"), pa9=("pa9", "sum"), inn=("inning", "max")).reset_index()
    tg = tg.rename(columns={"batteam": "team"})
    pg = ev.groupby(["gid", "batteam", "pitcher"], sort=False).agg(np=("np", "sum"), is_st=("is_st", "first"), pos_p=("pos_p", "first"),
                                                                  ord0=("ord", "min"), inn_in=("inning", "min")).reset_index()
    pg = pg.rename(columns={"batteam": "team"})
    cnt = pg.groupby(["gid", "team"]).agg(n_pit=("pitcher", "size"), n_pos=("pos_p", "sum")).reset_index()
    stp = pg[pg.is_st][["gid", "team", "pitcher"]].rename(columns={"pitcher": "st_pitcher"})
    # starter's exit inning = the inning the first reliever came in (NaN for a complete game)
    rel1 = pg[~pg.is_st].sort_values("ord0").drop_duplicates(["gid", "team"])[["gid", "team", "inn_in"]].rename(columns={"inn_in": "st_exit_inn"})
    tg = tg.merge(cnt, on=["gid", "team"]).merge(stp, on=["gid", "team"], how="left").merge(rel1, on=["gid", "team"], how="left")
    tg = tg.merge(sg, on=["gid", "st_pitcher"], how="left").merge(lineup.rename(columns={"batteam": "team"}), on=["gid", "team"], how="left")
    tg["st_q"] = tg.st_q.fillna(0.0)  # quality of the OPPOSING starter this team faced
    tg["pen_np"] = tg.np_seen - tg.np_st  # opposing bullpen pitches this team saw
    tg["n_rel"] = tg.n_pit - 1
    tg["ppa"] = tg.np_seen / tg.pa

    with zipfile.ZipFile(WARDATA / "retrosheet" / "gameinfo.zip") as z:
        gi = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "site", "vruns", "hruns", "gametype", "season"], low_memory=False)
    gi = gi[(gi.season >= 1998) & (gi.gametype == "regular")].drop_duplicates("gid")
    tg = tg.merge(gi[["gid", "hometeam", "site", "vruns", "hruns"]], on="gid", how="left")
    tg["home"] = (tg.team == tg.hometeam).astype(int)
    tg["rs_f"] = np.where(tg.home == 1, tg.hruns, tg.vruns)
    tg["ra_f"] = np.where(tg.home == 1, tg.vruns, tg.hruns)
    print("score mismatch events vs gameinfo:", int((tg.rs != tg.rs_f).sum()), "of", len(tg))
    tg["win"] = np.where(tg.rs_f > tg.ra_f, 1.0, np.where(tg.rs_f < tg.ra_f, 0.0, np.nan))
    tg["margin"] = tg.rs_f - tg.ra_f

    # ---- series: consecutive games (in the team's own schedule) against the same club at the same park ----
    tg = tg.sort_values(["team", "season", "day", "gnum", "gid"]).reset_index(drop=True)
    grp = tg.groupby(["team", "season"], sort=False)
    new = (tg.opp != grp.opp.shift()) | (tg.site != grp.site.shift()) | ((tg.day - grp.day.shift()) > 4)
    tg["sid"] = new.cumsum()
    tg["k"] = tg.groupby("sid").cumcount() + 1
    tg["slen"] = tg.groupby("sid").gid.transform("size")
    tg["ts"] = tg.team + tg.season.astype(str)
    tg["os"] = tg.opp + tg.season.astype(str)

    # the opponent's own row for the same game (what the opposing lineup did to THIS team's pitchers)
    o = tg[["gid", "team", "pen_np", "n_rel", "n_pit", "np_seen", "np_st", "pa_st", "st_q", "lu_pat", "lu_q", "sid", "inn"]].rename(
        columns={"team": "opp", "pen_np": "own_pen_np", "n_rel": "own_n_rel", "n_pit": "own_n_pit", "np_seen": "own_np", "np_st": "own_st_np",
                 "pa_st": "own_st_bf", "st_q": "own_st_q", "lu_pat": "opp_lu_pat", "lu_q": "opp_lu_q", "sid": "opp_sid", "inn": "opp_inn"})
    tg = tg.merge(o, on=["gid", "opp"], how="left")
    tg.to_parquet(OUT / "tg.parquet", index=False)
    print("team-games", len(tg), "series", tg.sid.nunique(), "series length dist", tg.drop_duplicates("sid").slen.value_counts().sort_index().to_dict())

    # ---- per series: distinct opposing pitchers, appearances, pitches ----
    pg = pg.merge(tg[["gid", "team", "sid"]], on=["gid", "team"])
    d = pg.groupby("sid").agg(distinct_pit=("pitcher", "nunique"), apps=("pitcher", "size")).reset_index()
    pgn = pg[~pg.pos_p]
    d2 = pgn.groupby("sid").agg(distinct_pit_nopos=("pitcher", "nunique"), apps_nopos=("pitcher", "size")).reset_index()
    rl = pg[~pg.is_st].groupby("sid").agg(distinct_rel=("pitcher", "nunique")).reset_index()
    s = tg.groupby("sid").agg(team=("team", "first"), opp=("opp", "first"), season=("season", "first"), home=("home", "first"), g=("gid", "size"),
                              w=("win", "sum"), gd=("win", "count"), np_seen=("np_seen", "sum"), pa=("pa", "sum"), rs=("rs_f", "sum"),
                              ra=("ra_f", "sum"), extras=("inn", lambda x: int((x > 9).sum())), np9=("np9", "sum"), pa9=("pa9", "sum"),
                              lu_pat=("lu_pat", "mean"), lu_q=("lu_q", "mean"), day0=("day", "min")).reset_index()
    s = s.merge(d, on="sid").merge(d2, on="sid", how="left").merge(rl, on="sid", how="left")
    s.to_parquet(OUT / "series.parquet", index=False)
    pg[["gid", "team", "pitcher", "np", "is_st", "pos_p", "sid"]].to_parquet(OUT / "pg.parquet", index=False)
    print("done")


if __name__ == "__main__":
    main()
