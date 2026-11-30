import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
import glob, numpy as np, pandas as pd
R="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/"
SV="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
PG="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/breakouts/scratch/pg.parquet"
reg=pd.concat([pd.read_csv(f,usecols=["key_retro","key_mlbam"],dtype=str) for f in glob.glob(R+"people-*.csv")]).dropna().drop_duplicates()
reg["mlbam"]=reg.key_mlbam.astype(float).astype(int); xw=reg.drop_duplicates("key_retro").set_index("key_retro").mlbam
print("xwalk",len(xw))
pit=[];bat=[]
for y in (2023,2024,2025):
    d=pd.read_parquet(SV+f"{y}.parquet",columns=["pitcher","batter","game_type","pitch_type","release_speed","type","events","estimated_woba_using_speedangle","launch_speed","description"])
    d=d[d.game_type=="R"]
    f=d[d.pitch_type.isin(["FF","SI"])&d.release_speed.notna()]
    g=f.groupby("pitcher").agg(fbv=("release_speed","mean"),nf=("release_speed","size")); g["npitch"]=d.groupby("pitcher").size().reindex(g.index); g["season"]=y; pit.append(g.reset_index().rename(columns={"pitcher":"mlbam"}))
    # batter contact quality on batted balls
    c=d[(d.type=="X")&d.estimated_woba_using_speedangle.notna()]
    h=c.groupby("batter").agg(xw=("estimated_woba_using_speedangle","mean"),nb=("type","size")); h["season"]=y; bat.append(h.reset_index().rename(columns={"batter":"mlbam"}))
V=pd.concat(pit); X=pd.concat(bat)
pg=pd.read_parquet(PG,columns=["season","player","pa","outs","sp_outs","off","pit"]); pg=pg[pg.season>=2023]
pg["mlbam"]=pg.player.map(xw)
print("pg mlbam match",pg.mlbam.notna().mean())
P=pg[pg.outs>0].groupby(["mlbam","season"]).agg(outs=("outs","sum"),pit=("pit","sum"),sp=("sp_outs","sum")).reset_index()
P["rate"]=540*P.pit/P.outs; P["spshare"]=P.sp/P.outs
B=pg[pg.pa>0].groupby(["mlbam","season"]).agg(pa=("pa","sum"),off=("off","sum")).reset_index(); B["rate"]=600*B.off/B.pa
P.to_parquet("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/P.parquet"); B.to_parquet("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/B.parquet"); V.to_parquet("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/V.parquet"); X.to_parquet("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/X.parquet")
def ols(x,y):
    A=np.c_[np.ones(len(x)),x]; return np.linalg.lstsq(A,y,rcond=None)[0][1]
def boot(x,y,nb=2000,seed=1):
    rng=np.random.default_rng(seed); b=[ols(x[k],y[k]) for k in (rng.integers(0,len(x),len(x)) for _ in range(nb))]; return np.percentile(b,[2.5,97.5])
for s0,s1 in ((2023,2024),(2024,2025)):
    a=P[P.season==s0].merge(V[V.season==s0],on="mlbam"); b=P[P.season==s1].merge(V[V.season==s1],on="mlbam")
    m=a.merge(b,on="mlbam",suffixes=("0","1")); m=m[(m.outs0>=180)&(m.outs1>=180)&(m.npitch0>=400)&(m.npitch1>=400)]
    m["dv"]=m.fbv1-m.fbv0; m["dr"]=m.rate1-m.rate0
    # sign: pit credit = runs above average (positive good)? check by corr(rate, fbv)
    sd=m.dv.std()
    s=ols(m.dv.values,m.dr.values); lo,hi=boot(m.dv.values,m.dr.values)
    print(s0,s1,"n",len(m),"sd dv",round(sd,2),"slope/mph",round(s,2),"per SD",round(s*sd,2),(round(lo*sd,2),round(hi*sd,2)),"corr level fbv-rate",round(np.corrcoef(a.fbv,a.rate)[0,1],2))
    for nm,msk in (("starters",(m.spshare0>.5)&(m.spshare1>.5)),("relievers",(m.spshare0<.1)&(m.spshare1<.1)),("role-changers",((m.spshare0>.5)!=(m.spshare1>.5)))):
        q=m[msk]
        if len(q)>20: 
            s=ols(q.dv.values,q.dr.values); lo,hi=boot(q.dv.values,q.dr.values); print("   ",nm,len(q),"per mph",round(s,2),(round(lo,2),round(hi,2)))
