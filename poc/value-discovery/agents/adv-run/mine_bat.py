import numpy as np, pandas as pd
from mine_common import *
SV=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/play-validate-run/scratch/savant")
R=reg()
def board(name,idcol):
    xs=[]
    for y in YEARS:
        f=SV/f"{name}_{y}.csv"
        if f.stat().st_size>300:
            x=pd.read_csv(f,encoding="utf-8-sig");x["season"]=y;xs.append(x)
    x=pd.concat(xs);n0=len(x)
    x["m"]=pd.to_numeric(x[idcol],errors="coerce")
    x=x.dropna(subset=["m"]);x["m"]=x.m.astype(int)
    x=x.merge(R[["key_retro","m"]],on="m",how="left")
    print(name,"rows",n0,"match to retro id",round(x.key_retro.notna().mean(),4),"unmatched",x[x.key_retro.isna()].shape[0])
    return x.dropna(subset=["key_retro"]).rename(columns={"key_retro":"pid"})
blk=board("blocking","player_id");pop=board("poptime","entity_id");prg=board("prg","player_id");arm=board("arm","player_id")
d=load([2018,2019,2021,2022,2023,2024,2025])
c=d.groupby(["f2","season"]).agg(pb=("pb","sum"),wp=("wp","sum"),np_=("pb","size"))
b=blk.assign(pitches=pd.to_numeric(blk.pitches),n=pd.to_numeric(blk.n_pbwp),x=pd.to_numeric(blk.x_pbwp)).drop_duplicates(["pid","season"]).set_index(["pid","season"])
b=b[b.pitches>=1500]
c.index.names=["pid","season"]
j=c.join(b[["pitches","n","x"]],how="inner")
print("catcher-seasons",len(j),"Retro rows pitches vs savant pitches corr",np.corrcoef(j.np_,j.pitches)[0,1],"retro PB+WP vs savant n",np.corrcoef(j.pb+j.wp,j.n)[0,1],"mean diff",((j.pb+j.wp)-j.n).mean())
# Retrosheet f2 coverage: catcher-seasons with >=1500 PA-events in Retro but absent from blocking board
big=c[c.np_>=1500*0.25]  # event rows ~ 1/4 pitches
print("retro catcher-seasons with many events",len(big),"found in board",big.index.isin(b.index).mean())
j["cpart"]=(j.n-j.x)/j.pitches*1000;j["ppart"]=j.x/j.pitches*1000
print("mean events/season PB",j.pb.mean(),"WP",j.wp.mean(),"PB share of events",j.pb.sum()/(j.pb.sum()+j.wp.sum()))
for s in (0,0.5,1):
    ch=(j.pb+s*j.wp)/j.pitches*1000
    X=np.c_[np.ones(len(j)),j.cpart,j.ppart];bb=np.linalg.lstsq(X,ch,rcond=None)[0]
    print("s",s,"slopes cpart,ppart",np.round(bb[1:],3),"corr cpart",round(np.corrcoef(ch,j.cpart)[0,1],3),"corr ppart",round(np.corrcoef(ch,j.ppart)[0,1],3))
# identity check: s=1 charge is n/pitches*1000 = cpart+ppart exactly?
print("identity max |(pb+wp)/pitch*1000 - (cpart+ppart)|", np.abs((j.pb+j.wp)/j.pitches*1000-(j.cpart+j.ppart)).max())
# expected slope if PB were a random 14.5% thinning of ALL events: ratio test
share=j.pb.sum()/(j.pb.sum()+j.wp.sum())
print("random-thinning benchmark slope =",round(share,3),"(vs their 0.22 on cpart and 0.14 on ppart)")
# noise: SD of cpart in runs vs Poisson noise
print("SD of (n-x) events",np.std(j.n-j.x),"Poisson noise SD sqrt(mean n)",np.sqrt(j.n.mean()),"=> signal SD",np.sqrt(max(np.var(j.n-j.x)-j.n.mean(),0)))
# odd/even-season repeatability of catcher part per 1000 pitches
u=j.reset_index().pivot(index="pid",columns="season",values="cpart")
pairs=[(2018,2019),(2021,2022),(2022,2023),(2023,2024),(2024,2025)]
rs=[u[a].corr(u[b2]) for a,b2 in pairs];print("year-to-year r of catcher part",np.round(rs,2))
