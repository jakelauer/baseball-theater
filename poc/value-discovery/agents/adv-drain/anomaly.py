"""adv-drain: the 'open anomaly'. Does a patient hitter make his TEAMMATES better (any channel), beyond pitch counts?

With/without design inside each (team-season, regular hitter h): games h plays (2+ PA) vs games he does not bat,
while on the club (between his first and last game for it). Outcome = his teammates' (everyone but h) run value
in the game, each PA adjusted by that batter's PRIOR-season rate (no same-season leave-out mechanics).
Pooled: Y ~ D + D*patience_h + D*quality_h (both h's PRIOR-season traits) + controls, FE (team-season x h).
Controls: opposing starter's prior-season RE24/BF and hand (and hand x h's side: platoon rest days), home, park.

Run from the worktree root: python3 poc/value-discovery/agents/adv-drain/anomaly.py
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-drain")
from lib import S, fe, show  # noqa: E402


def main():
    ev = pd.read_parquet(f"{S}/ev.parquet", columns=["season", "gid", "day", "home", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand",
                                                      "pa", "res", "np", "lw", "re24", "is_st"])
    p = ev[ev.pa == 1].copy()
    del ev
    for c in ("gid", "home", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand", "res"):
        p[c] = p[c].astype(str)
    p["npc"] = p.np - p.groupby("season").np.transform("mean")
    p.loc[p.res == "IW", "npc"] = 0.0
    # prior-season hitter traits
    h = p.groupby(["season", "batter"]).agg(n=("npc", "size"), z=("npc", "sum"), q=("lw", "sum"))
    pr = pd.DataFrame({"pz": h.z / (h.n + 60), "pq": h.q / (h.n + 300)})
    pr.index = pr.index.set_levels(pr.index.levels[0] + 1, level=0)
    j = pr.reindex(pd.MultiIndex.from_arrays([p.season, p.batter]))
    p["b_pq"] = j.pq.fillna(-0.01).to_numpy()  # unknown prior: a little below average (rookies / call-ups)
    p["adj"] = p.lw - p.b_pq
    # prior-season pitcher quality (RE24 per BF, shrunk) for opposing starters
    pq = p.groupby(["season", "pitcher"]).agg(n=("re24", "size"), r=("re24", "sum"))
    pp = (pq.r / (pq.n + 300)).rename("sq")
    pp.index = pp.index.set_levels(pp.index.levels[0] + 1, level=0)
    # team-game frame
    tgm = p.groupby(["gid", "batteam"]).agg(season=("season", "first"), day=("day", "first"), home=("home", "first"), adj_all=("adj", "sum"), n_all=("adj", "size")).reset_index()
    stp = p[p.is_st].groupby(["gid", "batteam"]).agg(sp=("pitcher", "first"), sph=("pithand", "first"))
    tgm = tgm.join(stp, on=["gid", "batteam"])
    tgm["sq"] = pp.reindex(pd.MultiIndex.from_arrays([tgm.season, tgm.sp])).fillna(0.0).to_numpy()
    tgm["is_home"] = (tgm.home == tgm.batteam).astype(float)
    tgm["lhp"] = (tgm.sph == "L").astype(float)
    gr = p.groupby("gid").lw.size()
    # per hitter-game
    hg = p.groupby(["gid", "batteam", "batter"]).agg(npa=("adj", "size"), adj=("adj", "sum"), side=("bathand", lambda s: s.mode().iloc[0])).reset_index()
    hs = hg.groupby(["batteam", "batter"]).size()  # placeholder to keep memory small
    del hs
    hg = hg.merge(tgm[["gid", "batteam", "season", "day"]], on=["gid", "batteam"])
    span = hg.groupby(["season", "batteam", "batter"]).agg(d0=("day", "min"), d1=("day", "max"), pa=("npa", "sum"), side=("side", lambda s: s.mode().iloc[0]))
    reg = span[span.pa >= 300].reset_index()
    jj = pr.reindex(pd.MultiIndex.from_arrays([reg.season, reg.batter]))
    reg["hz"], reg["hq"] = jj.pz.to_numpy(), jj.pq.to_numpy()
    reg = reg.dropna(subset=["hz"])
    print("regular hitter-team-seasons with a prior season:", len(reg))
    rows = []
    hgi = hg.set_index(["gid", "batteam", "batter"])
    for (season, team), r in reg.groupby(["season", "batteam"]):
        g = tgm[(tgm.season == season) & (tgm.batteam == team)]
        for _, x in r.iterrows():
            gg = g[(g.day >= x.d0) & (g.day <= x.d1)]
            key = pd.MultiIndex.from_arrays([gg.gid, gg.batteam, np.repeat(x.batter, len(gg))])
            m = hgi.reindex(key)
            npa = m.npa.fillna(0).to_numpy()
            own = m.adj.fillna(0).to_numpy()
            rows.append(pd.DataFrame({"gid": gg.gid.to_numpy(), "season": season, "team": team, "h": x.batter, "hz": x.hz, "hq": x.hq,
                                      "hL": float(x.side == "L"), "npa_h": npa, "y": gg.adj_all.to_numpy() - own, "ny": gg.n_all.to_numpy() - npa,
                                      "sq": gg.sq.to_numpy(), "lhp": gg.lhp.to_numpy(), "is_home": gg.is_home.to_numpy()}))
    d = pd.concat(rows, ignore_index=True)
    d = d[(d.npa_h == 0) | (d.npa_h >= 2)]
    d["D"] = (d.npa_h >= 2).astype(float)
    d["Dz"] = d.D * (d.hz - d.hz.mean())
    d["Dq"] = d.D * (d.hq - d.hq.mean())
    d["plat"] = d.lhp * d.hL  # lefty starter vs left-side regular
    d["Dplat"] = d.D * d.plat
    d["yr"] = d.y / d.ny
    d["fe"] = d.season.astype(str) + d.team + d.h
    d["cl"] = d.season.astype(str) + d.team
    d["era"] = np.where(d.season <= 2014, "fit", np.where(d.season == 2020, "x2020", "test"))
    print("rows", len(d), "share of games he sat", round(1 - d.D.mean(), 3), "SD patience", round(d.hz.std(), 3))
    out = []
    xs = ["D", "Dz", "Dq", "sq", "lhp", "plat", "Dplat", "is_home"]
    for e in ("fit", "test"):
        q = d[d.era == e]
        r = fe(q, "y", xs, ["fe"], "cl"); show(f"{e} teammates' adjusted runs per game", r, ["D", "Dz", "Dq"]); r["era"], r["y"] = e, "y"; out.append(r)
        r = fe(q, "yr", xs, ["fe"], "cl", w="ny"); show(f"{e} teammates' adjusted runs per PA", r, ["D", "Dz", "Dq"]); r["era"], r["y"] = e, "yr"; out.append(r)
        r = fe(q, "ny", xs, ["fe"], "cl"); show(f"{e} teammates' PAs per game", r, ["D", "Dz", "Dq"]); r["era"], r["y"] = e, "ny"; out.append(r)
    pd.concat(out).to_csv("poc/value-discovery/agents/adv-drain/results/anomaly.csv", index=False)
    print("prediction if pitch-drain's trait coefficient (+0.031 runs per later-teammate block per PA of h, per +1 pitch/PA) were real:",
          "Dz ~ +0.031 x 4.2 PA = +0.13 runs per game per +1 pitch/PA")


if __name__ == "__main__":
    main()
