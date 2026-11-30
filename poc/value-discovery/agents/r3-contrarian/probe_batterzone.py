"""Probe: do umpires give particular batters a friendlier zone (a gift the batter's
"eye runs" currently keep)? Savant 2025 called pitches. Expected call = mean call in a
cell of (stand, plate_x, height-normalised plate_z, count group). Batter residual =
called strikes above expected per 100 takes. Reliability by odd/even game_pk."""
import pandas as pd, numpy as np
c=["description","plate_x","plate_z","sz_top","sz_bot","stand","batter","game_pk","balls","strikes","game_type","umpire","fielder_2","pitcher"]
d=pd.read_parquet("poc/value-discovery/data/savant_pitch/2025.parquet",columns=c)
d=d[(d.game_type=="R")&d.description.isin(["called_strike","ball","blocked_ball"])].dropna(subset=["plate_x","plate_z","sz_top","sz_bot"])
d["cs"]=(d.description=="called_strike").astype(float)
d["zn"]=(d.plate_z-d.sz_bot)/(d.sz_top-d.sz_bot)
d["cnt"]=np.select([d.strikes==2,d.balls==3],["2s","3b"],"x")
d["cell"]=d.stand+d.cnt+(d.plate_x/0.1).round().astype(int).astype(str)+"_"+(d.zn/0.05).round().astype(int).astype(str)
d["exp"]=d.groupby("cell").cs.transform("mean")
d["r"]=d.cs-d.exp
# only the "shadow" where calls are uncertain carry information
sh=d[(d.exp>0.1)&(d.exp<0.9)]
print("called pitches",len(d),"shadow",len(sh))
sh=sh.assign(odd=sh.game_pk%2)
b=sh.groupby(["batter","odd"]).r.agg(["mean","size"]).unstack()
b=b[(b["size"][0]>=80)&(b["size"][1]>=80)]
r=np.corrcoef(b["mean"][0],b["mean"][1])[0,1]
print("batters",len(b),"odd/even r of shadow called-strike residual %.3f"%r, "SD per batter (pp) %.2f"%(100*b["mean"].mean(axis=1).std()))
# same for catcher as a benchmark (known framing)
cc=sh.groupby(["fielder_2","odd"]).r.agg(["mean","size"]).unstack()
cc=cc[(cc["size"][0]>=300)&(cc["size"][1]>=300)]
print("catchers",len(cc),"odd/even r %.3f"%np.corrcoef(cc["mean"][0],cc["mean"][1])[0,1])
# is it height (rulebook-zone mis-set) or something else? batter's mean zone height
h=d.groupby("batter").apply(lambda g:(g.sz_top-g.sz_bot).mean())
bb=b["mean"].mean(axis=1).to_frame("res").join(h.rename("zh"))
print("corr batter residual with his zone height %.3f"%bb.corr().iloc[0,1])
