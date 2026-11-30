import numpy as np, pandas as pd
from mine_common import *
d=load();sp=speed();d=d[(d.season!=2020)]
g=d[(d.bip==1)&(d.hittype=="G")].copy()
g["bs"]=sp.reindex(pd.MultiIndex.from_arrays([g.batter,g.season])).to_numpy();g=g[g.bs.notna()]
g["out"]=((g.roe==0)&(g.outs_post>g.outs_pre)|(g.gdp==1)).astype(int)
# run value of ROE vs an out, same season+state
m=g[(g.roe==1)|(g.outs_post>g.outs_pre)].groupby(["season","st","roe"]).dre.mean().unstack("roe")
dv=(m[1]-m[0]).rename("dv");g=g.join(dv,on=["season","st"])
print("mean dv ROE-vs-out",g.dv.mean())
slope=0.00164  # my own estimate pp->prob per ft/s
g["sc"]=g.bs-g.groupby("season").bs.transform("mean")
g["runs"]=slope*g.sc*g.dv
ps=g.groupby(["batter","season"]).agg(n=("runs","size"),runs=("runs","sum"),spd=("bs","first"))
ps=ps[ps.n>=100];f=ps[ps.spd>=29]
print("fast regulars",len(f),"mean grounders",f.n.mean(),"ROE runs/season",f.runs.mean(),"SD among regulars",ps.runs.std())
# direct non-model check: observed ROE counts per grounder, tier>=29 vs 27-28 regulars
for lab,lo,hi in (("<26",0,26),("27-28",27,28),(">=29",29,99)):
    t=g[(g.bs>=lo)&(g.bs<hi)];print(lab,"ROE rate",round(t.roe.mean(),4),"n",len(t))
# raw difference to 27-28 times dv, per 158 grounders
r29=g[g.bs>=29].roe.mean();r28=g[(g.bs>=27)&(g.bs<28)].roe.mean()
print("raw excess ROE/grounder (>=29 vs 27-28)",r29-r28,"x158 x 0.76 =",(r29-r28)*158*0.76,"runs; vs mean of all",(r29-g.roe.mean())*158*0.76)
