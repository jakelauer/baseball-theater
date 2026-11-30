"""Follow-up to probe_batterzone.py: same batter residual with a model that knows both
absolute height AND normalised height (cells on plate_z and zn jointly), and removes
the catcher's framing (catcher mean residual subtracted). If reliability survives, the
batter-specific zone is not just our normalisation choice."""
import pandas as pd, numpy as np
c=["description","plate_x","plate_z","sz_top","sz_bot","stand","batter","game_pk","balls","strikes","game_type","fielder_2"]
d=pd.read_parquet("poc/value-discovery/data/savant_pitch/2025.parquet",columns=c)
d=d[(d.game_type=="R")&d.description.isin(["called_strike","ball","blocked_ball"])].dropna(subset=["plate_x","plate_z","sz_top","sz_bot"])
d["cs"]=(d.description=="called_strike").astype(float)
d["zn"]=(d.plate_z-d.sz_bot)/(d.sz_top-d.sz_bot)
d["zh"]=pd.qcut(d.sz_top-d.sz_bot,4,labels=False).astype(str)
d["cnt"]=np.select([d.strikes==2,d.balls==3],["2s","3b"],"x")
d["cell"]=d.stand+d.cnt+d.zh+(d.plate_x/0.1).round().astype(int).astype(str)+"_"+(d.plate_z/0.1).round().astype(int).astype(str)
d["exp"]=d.groupby("cell").cs.transform("mean")
d["r"]=d.cs-d.exp
sh=d[(d.exp>0.1)&(d.exp<0.9)].copy()
sh["r"]=sh.r-sh.groupby("fielder_2").r.transform("mean")
sh["odd"]=sh.game_pk%2
b=sh.groupby(["batter","odd"]).r.agg(["mean","size"]).unstack()
b=b[(b["size"][0]>=80)&(b["size"][1]>=80)]
print("shadow",len(sh),"batters",len(b),"odd/even r %.3f"%np.corrcoef(b["mean"][0],b["mean"][1])[0,1],"SD pp %.2f"%(100*b["mean"].mean(axis=1).std()))
h=d.groupby("batter").apply(lambda g:(g.sz_top-g.sz_bot).mean())
bb=b["mean"].mean(axis=1).to_frame("res").join(h.rename("zh"))
print("corr with zone height %.3f"%bb.corr().iloc[0,1])
print("shadow takes per qualifying batter (season):", int(b["size"].sum(axis=1).median()))
