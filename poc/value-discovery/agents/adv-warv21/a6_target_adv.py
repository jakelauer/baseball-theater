"""Adversary check 6: grade v1/v2/v2.1/BR against N2x + advancement counts (weights learned on 1998-2014 only)."""
import sys, pathlib, numpy as np, pandas as pd
WT=pathlib.Path(".").resolve(); AG=WT/"poc/value-discovery/agents"; SC=AG/"adv-warv21/scratch"
src=open(AG/"adv-warv21/a3_grade.py").read().split("# ---------------- WAR predictions")[0]
sys.path.insert(0,str(AG/"war-v21")); sys.path.insert(0,str(AG/"war-v2"))
exec(src.replace('print("my N0','pass #print("my N0'))
P=pd.read_parquet(SC/"preds.parquet"); xg=pd.read_parquet(SC/"xbt_game.parquet")
tgm=tg[["gid","team","season"]].merge(xg,on=["gid","team"],how="left")
o=tgm.groupby(["season","team"])[["xbt","oob"]].sum()
# allowed: the opponents' counts in games vs this team
a=xg.rename(columns={"team":"opp","opp":"team","xbt":"a_xbt","oob":"a_oob"})[["gid","team","a_xbt","a_oob"]]
tga=tg[["gid","team","season"]].merge(a,on=["gid","team"],how="left")
al=tga.groupby(["season","team"])[["a_xbt","a_oob"]].sum()
ts2=ts.join(o).join(al)
for c in ("xbt","oob","a_xbt","a_oob"): ts2[c+"_pg"]=ts2[c]/ts2.g
season=ts2.index.get_level_values(0).to_numpy(); train=season<=2014; test=(season>=2015)&(season!=2020)
# weights: real runs per game minus BaseRuns+ runs per game, on counts per game; offence and allowed pooled, season-demeaned
def side(rs,plus,x,o_,mask):
    y=(rs/ts2.g-plus/ts2.g); dm=lambda s: s-s.groupby(level=0).transform("mean")
    return dm(y)[mask], dm(x)[mask], dm(o_)[mask]
Y=[];X=[]
for rs,plus,xx,oo in ((ts2.rs,ts2.o_plus,ts2.xbt_pg,ts2.oob_pg),(ts2.ra,ts2.d_plus,ts2.a_xbt_pg,ts2.a_oob_pg)):
    y,xa,xb=side(rs,plus,xx,oo,train); Y.append(y.to_numpy()); X.append(np.column_stack([xa.to_numpy(),xb.to_numpy()]))
Y=np.concatenate(Y); X=np.vstack(X)
coef,res,_,_=np.linalg.lstsq(X,Y,rcond=None); print("learned run weights (1998-2014): per extra base taken %.3f runs, per runner out on a hit %.3f runs"%tuple(coef))
r2=1-((Y-X@coef)**2).sum()/((Y-Y.mean())**2).sum(); print("   share of the real-minus-BaseRuns+ run gap explained by the two counts: %.3f"%r2)
# build augmented BaseRuns+ runs: season-demeaned count deviations added (so league total unchanged)
dm=lambda s: s-s.groupby(level=0).transform("mean")
add_o=coef[0]*dm(ts2.xbt_pg)+coef[1]*dm(ts2.oob_pg); add_d=coef[0]*dm(ts2.a_xbt_pg)+coef[1]*dm(ts2.a_oob_pg)
o_aug=ts2.o_plus+add_o*ts2.g; d_aug=ts2.d_plus+add_d*ts2.g
T["N2x_adv"]=pyth(o_aug/adj_o, d_aug/adj_d, ts.g)
rm=lambda e: float(np.sqrt(np.mean(e**2))); rng=np.random.default_rng(11)
print("SD of the advancement term in team wins (2015-25): %.2f" % (T.N2x_adv-T.N2x)[test].std())
for lab,m in (("2015-25 (weights from 1998-2014: clean)",test),("1998-2014 (weights fitted here: in-sample)",train)):
    for t in ("N2x","N2x_adv","N0"):
        print(lab,"target",t," v2 %.3f  v2.1 %.3f  BR %.3f"%tuple(rm((P[s]-T[t]).to_numpy()[m]) for s in ("v2","v2.1","BR")))
    for t in ("N2x","N2x_adv"):
        ea=(P["v2.1"]-T[t]).to_numpy()[m]; eb=(P["v2"]-T[t]).to_numpy()[m]
        bs=[rm(ea[i])-rm(eb[i]) for i in (rng.integers(0,len(ea),len(ea)) for _ in range(2000))]
        print("   v2.1 - v2 vs",t,": %.3f (%.3f, %.3f)"%(rm(ea)-rm(eb),np.percentile(bs,2.5),np.percentile(bs,97.5)))
# how much of the mirror does the advancement-count term explain? corr of (N2x_adv - N2x) with the mirror
mir=(P["v2.1"]-P["v2"]); print("corr(advancement-count term, mirror) 2015-25: %.3f ; 1998-2014: %.3f"%(np.corrcoef((T.N2x_adv-T.N2x)[test],mir[test])[0,1],np.corrcoef((T.N2x_adv-T.N2x)[train],mir[train])[0,1]))
