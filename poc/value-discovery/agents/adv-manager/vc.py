"""Independent variance-component + mover code for the manager check (written fresh; reads only stints.parquet as data)."""
import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
import numpy as np, pandas as pd
from scipy import linalg, optimize
STINTS="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/manager/scratch/stints.parquet"
FR={"MON":"WAS","FLO":"MIA","ATH":"OAK"}

def load():
    T=pd.read_parquet(STINTS)
    T=T[(T.season!=2020)&(T.g>=100)].reset_index(drop=True)
    T["fr"]=T.team.replace(FR)
    for c in ["A","E","L1","L2"]:
        T[c]=T[c]-T.groupby("season")[c].transform(lambda x: np.average(x,weights=T.loc[x.index,"g"]))
    T["blk"]=T.fr+"_"+((T.season-1998)//7).astype(str)
    return T

def kern(T,names):
    return [(T[n].to_numpy()[:,None]==T[n].to_numpy()[None,:]).astype(float) for n in names]

def nll(lv,y,Ks,wn,fixed=None):
    v=np.exp(lv)
    if fixed is not None: v=np.insert(v,fixed[0],fixed[1])
    S=sum(vk*K for vk,K in zip(v[:-1],Ks))+np.diag(v[-1]*wn)
    try: c=linalg.cho_factor(S,lower=True,check_finite=False)
    except Exception: return 1e12
    a=linalg.cho_solve(c,y,check_finite=False)
    return 0.5*(2*np.log(np.diag(c[0])).sum()+y@a)

def fit(y,Ks,wn,fixed=None,start=None):
    k=len(Ks)+1-(0 if fixed is None else 1)
    best=None
    starts=[start] if start is not None else [np.log(np.r_[np.full(len(Ks),0.5),np.var(y)*0.8])[:k], np.log(np.r_[np.full(len(Ks),2.0),np.var(y)*0.5])[:k]]
    for s in starts:
        r=optimize.minimize(nll,s,args=(y,Ks,wn,fixed),method="L-BFGS-B",bounds=[(-14,6)]*k)
        if best is None or r.fun<best.fun: best=r
    return np.exp(best.x),best.fun

if __name__=="__main__":
    import time
    T=load(); print(len(T),T.mgr.nunique())
    wn=162.0/T.g.to_numpy()
    for col in ["A","E"]:
        y=T[col].to_numpy()
        for names in (["mgr","fr","blk"],["mgr","fr"],["mgr"]):
            Ks=kern(T,names); t=time.time()
            v,f=fit(y,Ks,wn)
            v0,f0=fit(y,Ks,wn,fixed=(0,1e-10),start=np.log(np.maximum(v[1:],1e-4)))
            print(col,names,"sd",np.sqrt(v).round(2),"LR",round(2*(f0-min(f,f0)),2),"t",round(time.time()-t,1))
