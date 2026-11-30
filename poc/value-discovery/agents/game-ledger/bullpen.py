"""Bullpen leverage alignment (I5). For each reliever appearance: leverage index at entry (li), batters faced, and quality from the PRIOR season only.
Alignment (runs) = sum over appearances of (li_entry - 1) * (team_avg_quality - q) * BF, q = shrunk prior-season lw allowed per PA (lower = better).
Counterfactual: reshuffle the team-season's quality labels among its appearance slots 1000x (seeded); the 0-1 score is the percentile of the actual
among shuffles. Win value = (actual - shuffle mean) / RUNS_PER_WIN, in leverage-weighted runs (a run in leverage li is worth li x an average run).
Run: python3 bullpen.py"""
import numpy as np
import pandas as pd
from common import *
from priors import quality_maps, prior_year

B = pd.read_parquet(SCR / "bat_prior.parquet")
P = pd.read_parquet(SCR / "pit_prior.parquet")
rng = np.random.default_rng(20251130)


def appearances(y):
    d = load_year(y, ["gid", "pitteam", "pitcher", "pa", "li", "inning", "top_bot", "date"])
    d = d.reset_index(drop=True)
    first = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
    d["rel"] = d.pitcher != first
    r = d[d.rel]
    # appearance = a (game, pitcher) run of events; take leverage at the first event of the stint (re-entry is rare, treated as one appearance)
    a = r.groupby(["gid", "pitteam", "pitcher"], sort=False).agg(li=("li", "first"), bf=("pa", "sum"), inning=("inning", "first")).reset_index()
    a["season"] = y
    gidx = d[["gid", "pitteam"]].drop_duplicates()
    gidx["g_idx"] = gidx.groupby("pitteam").gid.rank(method="first").astype(int)
    a = a.merge(gidx, on=["gid", "pitteam"])
    return a[a.bf > 0]


def score(li, bf, q, n_shuf=1000):
    qbar = np.average(q, weights=bf)
    w = (li - 1) * bf
    actual = float(np.sum(w * (qbar - q)))  # negative q (better pitcher) at high leverage -> positive
    sh = np.empty(n_shuf)
    for i in range(n_shuf):
        sh[i] = np.sum(w * (qbar - q[rng.permutation(len(q))]))
    return actual, float(sh.mean()), float((sh < actual).mean() + 0.5 * (sh == actual).mean()), float(sh.std())


rows = []
APP = []
for y in range(1999, 2026):
    a = appearances(y)
    bq, pq, cm = quality_maps(y, B, P)
    a["q"] = a.pitcher.map(pq).fillna(cm["pm_rl"])
    a["has_prior"] = a.pitcher.isin(pq.index)
    APP.append(a)
    for team, g in a.groupby("pitteam"):
        li, bf, q = g.li.to_numpy(), g.bf.to_numpy().astype(float), g.q.to_numpy()
        act, mu, pct, sd = score(li, bf, q)
        # odd/even game halves (split-half reliability of the descriptive score)
        out = {"season": y, "team": team, "n_app": len(g), "bf": bf.sum(), "actual_runs": act, "shuffle_mean": mu, "shuffle_sd": sd, "pct": pct, "net_runs": act - mu,
               "net_wins": (act - mu) / RUNS_PER_WIN, "share_prior": float(g.has_prior.mean())}
        for nm, par in (("odd", 1), ("even", 0)):
            h = g[g.g_idx % 2 == par]
            if len(h) >= 20:
                li_h, bf_h, q_h = h.li.to_numpy(), h.bf.to_numpy().astype(float), h.q.to_numpy()
                # keep the same team-season bullpen average quality in both halves so the halves are comparable
                qbar = np.average(q, weights=bf)
                out["net_" + nm] = float(np.sum((li_h - 1) * bf_h * (qbar - q_h)) - np.sum((li_h - 1) * bf_h * (qbar - np.average(q_h, weights=bf_h))))  # actual minus 'qualities spread flat' baseline
                out["raw_" + nm] = float(np.sum((li_h - 1) * bf_h * (qbar - q_h)))
        rows.append(out)
pd.concat(APP).to_parquet(SCR / "bullpen_apps.parquet")
R = pd.DataFrame(rows)
R.to_csv(SCR / "bullpen_team_seasons.csv", index=False)
print(R.groupby("season").size().sum(), R[["net_wins", "pct"]].describe().round(3))
