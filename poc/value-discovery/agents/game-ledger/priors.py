"""Per-player-season aggregates of neutral linear weight (lw) used as ex-ante quality priors; and per-year decision frames.
lw = season-mean run expectancy change of the event type (context-neutral batting/pitching value of one PA outcome)."""
import zipfile
import numpy as np
import pandas as pd
from common import *

COLS = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "pa", "ev", "ev0", "s_pre", "dre", "li", "iw", "outs_pre",
        "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "di", "br1_pre", "br2_pre", "br3_pre", "runs", "date"]


def load_raw_extra(y):
    z = zipfile.ZipFile(WARDATA / f"retrosheet/{y}plays.zip")
    r = pd.read_csv(z.open(f"{y}plays.csv"), usecols=["gid", "batter", "gametype", "bunt", "bathand", "pithand"], low_memory=False)
    r = r[r.gametype == "regular"].reset_index(drop=True)
    return r


def load_frame(y):
    d = load_year(y, COLS).reset_index(drop=True)
    r = load_raw_extra(y)
    assert len(r) == len(d) and (r.gid.to_numpy() == d.gid.to_numpy()).all() and (r.batter.to_numpy() == d.batter.to_numpy()).all()
    d["bunt"] = r.bunt.to_numpy()
    d["bathand"] = r.bathand.to_numpy()
    d["pithand"] = r.pithand.to_numpy()
    pa = d.pa == 1
    d["lw"] = np.where(pa, d.groupby("ev0").dre.transform(lambda s: s[pa[s.index]].mean()), 0.0)
    d["tto"] = 0
    d.loc[pa, "tto"] = d[pa].groupby(["gid", "pitcher", "batter"]).cumcount() + 1
    first_p = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
    d["starter"] = (d.pitcher == first_p)
    return d


def build_player_tables():
    bats, pits = [], []
    for y in YEARS:
        d = load_year(y, ["season", "gid", "batter", "pitcher", "pitteam", "bat_f", "pa", "ev0", "dre"])
        pa = d[d.pa == 1].copy()
        pa["lw"] = pa.groupby("ev0").dre.transform("mean")
        first_p = d.groupby(["gid", "pitteam"]).pitcher.first().rename("fp")
        pa = pa.join(first_p, on=["gid", "pitteam"])
        pa["is_start"] = pa.pitcher == pa.fp
        b = pa.groupby("batter").agg(n=("lw", "size"), s=("lw", "sum"), pit_share=("bat_f", lambda x: float((x == 1).mean()))).reset_index()
        b["season"] = y
        p = pa.groupby("pitcher").agg(n=("lw", "size"), s=("lw", "sum"), start_share=("is_start", "mean")).reset_index()
        p["season"] = y
        bats.append(b)
        pits.append(p)
    B, P = pd.concat(bats), pd.concat(pits)
    B.to_parquet(SCR / "bat_prior.parquet")
    P.to_parquet(SCR / "pit_prior.parquet")
    return B, P


def prior_year(y):
    return y - 2 if y == 2021 else y - 1


def quality_maps(y, B, P, kb=250, kp=400):
    """Shrunk prior-season mean lw per PA (absolute scale), by player id. Returns (bat dict, pit dict, class means)."""
    py = prior_year(y)
    b = B[B.season == py]
    p = P[P.season == py]
    bm_pit = (b[b.pit_share > .5].s.sum() / max(b[b.pit_share > .5].n.sum(), 1))
    bm_pos = (b[b.pit_share <= .5].s.sum() / max(b[b.pit_share <= .5].n.sum(), 1))
    pm_st = p[p.start_share > .5].s.sum() / max(p[p.start_share > .5].n.sum(), 1)
    pm_rl = p[p.start_share <= .5].s.sum() / max(p[p.start_share <= .5].n.sum(), 1)
    bcls = np.where(b.pit_share > .5, bm_pit, bm_pos)
    bq = pd.Series((b.s.to_numpy() + kb * bcls) / (b.n.to_numpy() + kb), index=b.batter.to_numpy())
    pcls = np.where(p.start_share > .5, pm_st, pm_rl)
    pq = pd.Series((p.s.to_numpy() + kp * pcls) / (p.n.to_numpy() + kp), index=p.pitcher.to_numpy())
    return bq, pq, {"bm_pit": bm_pit, "bm_pos": bm_pos, "pm_st": pm_st, "pm_rl": pm_rl}


if __name__ == "__main__":
    B, P = build_player_tables()
    print(B.shape, P.shape)
