"""series-pitchers part 2(c) check: lineup patience measured in the PRIOR season (a rate carried over, used only as a
predictor, never as credit), so that no arithmetic from this season's games can leak into the predictor.

Run from the worktree root (after build.py and cross.py):
    nice -n 19 python3 poc/value-discovery/agents/series-pitchers/trait.py > poc/value-discovery/agents/series-pitchers/results/trait.log
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/series-pitchers")
import cross  # noqa: E402  (fit / show helpers)

D = Path("poc/value-discovery/agents/series-pitchers")
ADV = Path("poc/value-discovery/agents/adv-drain/scratch")


def main():
    ev = pd.read_parquet(ADV / "ev.parquet", columns=["season", "gid", "batteam", "batter", "lp", "pa", "np", "lw", "res"])
    ev = ev[ev.pa == 1]
    for c in ["gid", "batteam", "batter", "res"]:
        ev[c] = ev[c].astype(str)
    ev["bb"] = ev.res.isin(["BB", "HBP"]).astype(float)
    lg = ev.groupby("season").agg(lg_np=("np", "mean"), lg_lw=("lw", "mean"), lg_bb=("bb", "mean"))
    bs = ev.groupby(["season", "batter"]).agg(n=("pa", "size"), np=("np", "sum"), lw=("lw", "sum"), bb=("bb", "sum")).reset_index().join(lg, on="season")
    K = 100.0
    bs["p_pat"] = (bs.np + K * bs.lg_np) / (bs.n + K) - bs.lg_np
    bs["p_q"] = (bs.lw + K * bs.lg_lw) / (bs.n + K) - bs.lg_lw
    bs["p_bb"] = (bs.bb + K * bs.lg_bb) / (bs.n + K) - bs.lg_bb
    prior = bs[["season", "batter", "p_pat", "p_q", "p_bb"]].assign(season=bs.season + 1)
    first = ev[ev.lp.between(1, 9)].drop_duplicates(["gid", "batteam", "lp"])[["season", "gid", "batteam", "batter"]]
    first = first.merge(prior, on=["season", "batter"], how="left")
    first["has"] = first.p_pat.notna().astype(float)
    first[["p_pat", "p_q", "p_bb"]] = first[["p_pat", "p_q", "p_bb"]].fillna(0.0)  # no prior season: league average
    lu = first.groupby(["gid", "batteam"]).agg(pl_pat=("p_pat", "mean"), pl_q=("p_q", "mean"), pl_bb=("p_bb", "mean"), pl_has=("has", "mean")).reset_index()
    t = pd.read_parquet(D / "scratch/model.parquet")
    t = t.merge(lu.rename(columns={"batteam": "team"}), on=["gid", "team"], how="left")
    t = t.merge(lu.rename(columns={"batteam": "opp", "pl_pat": "o_pl_pat", "pl_q": "o_pl_q", "pl_bb": "o_pl_bb", "pl_has": "o_pl_has"}), on=["gid", "opp"], how="left")
    t = t[(t.season >= 1999) & t.pl_pat.notna() & t.o_pl_pat.notna()].copy()
    t["pl_pat01"] = t.pl_pat * 10.0
    print("prior-season lineup patience: SD", round(t.pl_pat.std(), 4), " corr with same-season leave-game-out patience", round(np.corrcoef(t.pl_pat, t.lu_pat)[0, 1], 3))
    Y = ["win", "rs_f", "np_seen", "pen_np", "n_pit", "pa_st"]
    for era, f in cross.ERAS.items():
        d = t[f(t.season)]
        print(f"\n#### {era}: n = {len(d)} (1998 has no prior season)")
        res = cross.fit(d, Y, ["pl_pat01"], ["home", "st_q", "own_st_q", "pl_q", "pl_has", "o_pl_q", "o_pl_pat", "o_pl_has", "park_x"], fe=True)
        cross.show("T1 prior-season lineup patience (+0.1 P/PA), FE, prior-season quality held", era, len(d), res)
        res = cross.fit(d, Y, ["pl_pat01"], ["home", "st_q", "own_st_q", "pl_q", "pl_bb", "pl_has", "o_pl_q", "o_pl_pat", "o_pl_has", "park_x"], fe=True)
        cross.show("T2 same, prior-season walk rate also held", era, len(d), res)
        res = cross.fit(d, Y, ["pl_pat01"], ["home", "st_q", "own_st_q", "pl_q", "pl_has", "o_pl_q", "o_pl_pat", "o_pl_has", "park_x", "o_rs_x", "o_ra_x"], fe=False)
        cross.show("T3 no fixed effects (between teams too), opponent season quality held", era, len(d), res)
    pd.DataFrame(cross.ROWS).to_csv(D / "results/trait.csv", index=False)


if __name__ == "__main__":
    main()
