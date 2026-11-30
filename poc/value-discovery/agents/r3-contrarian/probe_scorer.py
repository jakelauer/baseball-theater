"""Probe: does the (home-team-employed) official scorer give home batters hits where
road batters get errors, on the same batted ball? Savant 2024-2025, infield-located
balls that ended as single or field_error. Exploratory; no held-out test."""
import pandas as pd, numpy as np
cols=["events","inning_topbot","launch_speed","launch_angle","hit_location","game_type","bb_type"]
fr=[]
for y in (2024,2025):
    d=pd.read_parquet(f"poc/value-discovery/data/savant_pitch/{y}.parquet",columns=cols)
    d=d[(d.game_type=="R")&d.events.isin(["single","field_error"])&d.hit_location.isin([1,2,3,4,5,6])]
    d["y"]=y; fr.append(d)
d=pd.concat(fr)
d["home"]=(d.inning_topbot=="Bot").astype(int)
d["err"]=(d.events=="field_error").astype(int)
d["evb"]=pd.cut(d.launch_speed,[0,60,75,85,95,200]); d["lab"]=pd.cut(d.launch_angle,[-90,-10,0,10,20,90])
d["cell"]=d.evb.astype(str)+d.lab.astype(str)+d.hit_location.astype(str)+d.bb_type.astype(str)
print(len(d), "balls; raw error share home %.4f road %.4f"%(d[d.home==1].err.mean(),d[d.home==0].err.mean()))
# within-cell difference (stratified, weight by cell size)
g=d.groupby(["cell","home"]).err.agg(["mean","size"]).unstack()
g=g.dropna(); w=g["size"].sum(axis=1)
diff=((g["mean"][1]-g["mean"][0])*w).sum()/w.sum()
rng=np.random.default_rng(7); bs=[]
cells=d.cell.values
for b in range(200):
    s=d.sample(frac=1,replace=True,random_state=int(rng.integers(1e9)))
    gg=s.groupby(["cell","home"]).err.agg(["mean","size"]).unstack().dropna(); ww=gg["size"].sum(axis=1)
    bs.append(((gg["mean"][1]-gg["mean"][0])*ww).sum()/ww.sum())
print("stratified home-minus-road error share %.4f  (95%% %.4f, %.4f)"%(diff,*np.percentile(bs,[2.5,97.5])))
print("per season:", d.groupby(["y","home"]).err.mean().unstack().round(4).to_dict())
