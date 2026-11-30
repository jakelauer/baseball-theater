"""Collect (a) team-season opportunity counts for manager-style decision RATES (odd/even games) and (b) starter PA aggregates by times-through-order,
for the P8 leave-in test. Writes scratch/team_opp.parquet and scratch/start_tto.parquet."""
import numpy as np
import pandas as pd
from common import *
from priors import load_frame, quality_maps, prior_year
from decisions import add_lw, B, P

opp, stt = [], []
for y in range(1999, 2026):
    d = add_lw(load_frame(y))
    bq, pq, cm = quality_maps(y, B, P)
    pa = d[d.pa == 1].copy()
    gi = pd.concat([d[["gid", "batteam"]].rename(columns={"batteam": "team"}), d[["gid", "pitteam"]].rename(columns={"pitteam": "team"})]).drop_duplicates()
    gi["g_idx"] = gi.groupby("team").gid.rank(method="first").astype(int)
    gi = gi.set_index(["gid", "team"]).g_idx.to_dict()
    pa["odd"] = [gi[(a, b)] % 2 for a, b in zip(pa.gid, pa.batteam)]
    pa["odd_p"] = [gi[(a, b)] % 2 for a, b in zip(pa.gid, pa.pitteam)]
    r1, r2, r3 = pa.br1_pre.notna(), pa.br2_pre.notna(), pa.br3_pre.notna()
    pa["bunt_chance"] = (pa.outs_pre == 0) & (r1 | r2) & ~r3 & (pa.bat_f != 1)
    pa["steal_chance"] = r1 & ~r2
    pa["ibb_chance"] = ~r1 & (r2 | r3) & (pa.outs_pre < 2)
    pa["is_bunt"] = pa.bunt == 1
    pa["is_ibb"] = pa.iw == 1
    pa["is_steal"] = 0
    a = pa.groupby(["batteam", "odd"]).agg(pa=("pa", "size"), bunt_chance=("bunt_chance", "sum"), bunt=("is_bunt", lambda s: 0), steal_chance=("steal_chance", "sum")).reset_index()
    a["bunts"] = pa.assign(x=pa.is_bunt & pa.bunt_chance).groupby(["batteam", "odd"]).x.sum().to_numpy()
    st = d[(d.pa == 0)]
    lead = ((st.sb2 + st.cs2 + st.sb3 + st.cs3 + st.sbh + st.csh) > 0)
    st_att = st[lead].assign(odd=[gi[(g, t)] % 2 for g, t in zip(st[lead].gid, st[lead].batteam)]).groupby(["batteam", "odd"]).size()
    a = a.set_index(["batteam", "odd"]).join(st_att.rename("steal_att")).fillna({"steal_att": 0})
    a["ibb_chance"] = pa.groupby(["batteam", "odd"]).ibb_chance.sum()
    a["ibb"] = pa.assign(x=pa.is_ibb).groupby(["batteam", "odd"]).x.sum()
    a = a.reset_index().rename(columns={"batteam": "team"})
    a["season"] = y
    opp.append(a.drop(columns=["bunt"]))
    # defence side: starter PAs and tto>=3 PAs by pitching team parity
    s = pa[pa.starter].copy()
    s["qb"] = s.batter.map(bq).fillna(s.bat_f.eq(1).map({True: cm["bm_pit"], False: cm["bm_pos"]}))
    s["adj"] = s.lw - (s.qb - pa.batter.map(bq).fillna(cm["bm_pos"]).mean())
    s["t"] = s.tto.clip(upper=3)
    g = s.groupby(["pitcher", "pitteam", "odd_p", "t"]).agg(n=("adj", "size"), adj=("adj", "sum")).reset_index()
    g["season"] = y
    starts = s.groupby(["pitcher", "pitteam", "odd_p"]).gid.nunique().rename("starts").reset_index()
    stt.append(g.merge(starts, on=["pitcher", "pitteam", "odd_p"]))
    print(y, flush=True)
pd.concat(opp).to_parquet(SCR / "team_opp.parquet")
pd.concat(stt).to_parquet(SCR / "start_tto.parquet")
