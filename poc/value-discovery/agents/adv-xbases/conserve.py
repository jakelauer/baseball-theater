"""Independent conservation check of the recommended credit rule on plate-appearance plays with a man on base.
Credit rule (target): batter gets the cell-average value of his batting event (event class x bases x outs) + own leftover; each runner gets his leftover valued by base/outs.
Check: does (cell mean dre + sum of runners' & batter's leftover credits) reproduce the play's actual run-expectancy change (dre)?
Fit the leftover-value weights on 2016-2019, evaluate 2021-2025 (held out). Unassigned remainder = what the rule leaves with nobody."""
import zipfile, numpy as np, pandas as pd
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"; O="poc/value-discovery/agents/adv-xbases"
C=["gid","inning","top_bot","batteam","pa","single","double","triple","hr","walk","hbp","iw","k","xi","bip","hittype","e1","e2","e3","e4","e5","e6","e7","e8","e9","wp","pb","bk",
   "outs_pre","outs_post","br1_pre","br2_pre","br3_pre","br1_post","br2_post","br3_post","lob_id1","lob_id2","lob_id3","run_b","run1","run2","run3","batter","gametype","runs"]
fr=[]
for y in [2016,2017,2018,2019,2021,2022,2023,2024,2025]:
    d=pd.read_csv(zipfile.ZipFile(f"{W}/retrosheet/{y}plays.zip").open(f"{y}plays.csv"),usecols=C,encoding="latin-1",low_memory=False)
    d=d[d.gametype=="regular"].reset_index(drop=True)
    e=pd.read_parquet(f"{W}/events/{y}.parquet",columns=["gid","batter","dre"]); assert (e.gid.values==d.gid.values).all() and (e.batter.values==d.batter.values).all()
    d["dre"]=e.dre.values; d["season"]=y
    d=d[(d.pa==1)&(d.br1_pre.notna()|d.br2_pre.notna()|d.br3_pre.notna())].copy()
    ht=d.hittype.fillna("U").astype(str).str[:1]
    ev=np.select([d.hr==1,d.triple==1,d.double==1,d.single==1,d.k==1,d.iw==1,d.walk==1,d.hbp==1,d.xi==1],["HR","3B","2B",("1B"+ht).values,"K","IW","BB","HBP","XI"],default=("OUT"+ht).values)
    ev=pd.Series(ev,index=d.index)
    d["cell"]=ev.astype(str)+"|"+((d.br1_pre.notna())*1+(d.br2_pre.notna())*2+(d.br3_pre.notna())*4).astype(str)+"|"+d.outs_pre.astype(str)
    feats={}
    for b in (1,2,3):
        pid=d[f"br{b}_pre"]; has=pid.notna()
        sc=d[f"run{b}"].notna()
        lob=(pid==d.lob_id1)|(pid==d.lob_id2)|(pid==d.lob_id3)
        dest=np.where(sc,4,np.where(pid==d.br3_post,3,np.where(pid==d.br2_post,2,np.where(pid==d.br1_post,1,np.where(lob,b,0)))))
        gain=np.where(has&(dest>0),np.maximum(dest-b,0),0); out=(has&(dest==0)).astype(int)
        d[f"g{b}"]=gain; d[f"o{b}"]=out
    sc=d.run_b.notna(); dest=np.where(sc,4,np.where(d.batter==d.br3_post,3,np.where(d.batter==d.br2_post,2,np.where(d.batter==d.br1_post,1,np.where((d.batter==d.lob_id1)|(d.batter==d.lob_id2)|(d.batter==d.lob_id3),1,0)))))
    d["gb"]=np.where(dest>0,dest-0,0); d["ob"]=(dest==0).astype(int)
    fr.append(d)
d=pd.concat(fr,ignore_index=True)
cols=[c for c in ["g1","o1","g2","o2","g3","o3","gb","ob"]]
# leftover = actual - cell mean (cell means from fit seasons only, then applied to all)
fit=d.season<=2019
cm=d[fit].groupby("cell").agg(m=("dre","mean"),**{c:(c,"mean") for c in cols})
d=d.join(cm,on="cell",rsuffix="_m"); d=d[d.m.notna()]
d["left"]=d.dre-d.m
for c in cols: d["L"+c]=d[c]-d[c+"_m"]
# features: leftover gain/out per origin base x outs_pre
F=[];names=[]
for b,(g,o) in {1:("g1","o1"),2:("g2","o2"),3:("g3","o3")}.items():
    for k in range(3):
        mk=(d.outs_pre==k).values
        F.append(d["L"+g].values*mk); names.append(f"g{b}o{k}")
        F.append(d["L"+o].values*mk); names.append(f"o{b}o{k}")
for k in range(3):
    mk=(d.outs_pre==k).values; F.append(d.Lgb.values*mk); F.append(d.Lob.values*mk); names+= [f"gbo{k}",f"obo{k}"]
X=np.column_stack(F); fm=(d.season<=2019).values
beta=np.linalg.lstsq(X[fm],d.left.values[fm],rcond=None)[0]
pred=X@beta
for lab,msk in (("fit 2016-19",fm),("HELD-OUT 2021-25",~fm)):
    y=d.left.values[msk]; p=pred[msk]; print(lab,"n",msk.sum(),"R2 of leftover value explained by leftover bases/outs:",round(1-((y-p)**2).sum()/(y**2).sum(),3),"leftover SD",y.std().round(4),"unassigned SD",(y-p).std().round(4))
d["unass"]=d.left-pred
# team-season sum of unassigned remainder, held out
h=d[~fm]; t=h.groupby(["season","batteam"]).unass.sum()
print("team-season SUM of what rule leaves with nobody (runs), held-out: mean",t.mean().round(2),"SD",t.std().round(2),"n",len(t), "| team-season sum of actual leftover SD",h.groupby(["season","batteam"]).left.sum().std().round(2))
print("mean unassigned per PA held out",h.unass.mean())
print("identity check: leftover sums to ~0 by cell in fit seasons:",d[fm].groupby("cell").left.sum().abs().max())
f=d[fm]; t2=f.groupby(["season","batteam"]).unass.sum()
print("IN-SAMPLE (fit seasons) team-season sum of unassigned remainder: mean",t2.mean().round(2),"SD",t2.std().round(2),"n",len(t2))
print("held-out, mean removed: SD",t.std().round(2))
print("regression weights (runs per leftover base/out):",dict(zip(names,beta.round(3))))
print("---debug---")
g=f.groupby(["season","batteam"]); dd=pd.DataFrame({"n":g.size(),"u":g.unass.sum(),"l":g.left.sum(),"ub":g.unass.apply(lambda s:s.abs().max())})
print(dd.describe().round(2)); print("per-play unass sd",f.unass.std(),"expected team-sum sd if indep",f.unass.std()*np.sqrt(dd.n.mean()))
print(dd.sort_values("u").head(3)); print(f.unass.describe())
