"""Probe: role tax. Do pinch hitters face systematically better pitchers than regulars
(a context the team-level schedule adjustment cannot see)? Pitcher quality = his season
mean run value allowed per PA, leaving out the PA itself. Retrosheet 2010-2019."""
import pandas as pd, numpy as np
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events"
res=[]
for y in range(2010,2020):
    d=pd.read_parquet(f"{W}/{y}.parquet",columns=["pitcher","bat_f","pa","dre","pitteam"])
    d=d[d.pa==1].copy()
    s=d.groupby("pitcher").dre.agg(["sum","size"])
    d=d.join(s,on="pitcher")
    d["pq"]=(d["sum"]-d.dre)/(d["size"]-1)   # leave-one-out pitcher quality
    d=d[d["size"]>=50]
    d["ph"]=(d.bat_f==11)
    res.append(d.groupby("ph").pq.agg(["mean","size"]).assign(y=y))
r=pd.concat(res).reset_index()
print(pd.read_parquet(f"{W}/2015.parquet",columns=["bat_f"]).bat_f.value_counts().sort_index().to_dict())
t=r.groupby("ph").apply(lambda g:(g["mean"]*g["size"]).sum()/g["size"].sum())
n=r.groupby("ph")["size"].sum()
print("mean pitcher quality faced (runs/PA allowed, + = worse pitcher):",t.round(4).to_dict(),n.to_dict())
print("per year PH minus non-PH:", (r[r.ph].set_index("y")["mean"]-r[~r.ph].set_index("y")["mean"]).round(4).to_dict())
