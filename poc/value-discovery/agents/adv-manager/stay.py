import numpy as np, pandas as pd
from vc import load
T=load()
key={}
for i,r in T.iterrows(): key.setdefault((r.fr,r.season),[]).append(i)
pairs=[]
for i,r in T.iterrows():
    nxt=r.season+1 if r.season!=2019 else 2021
    for j in key.get((r.fr,nxt),[]): pairs.append((i,j,T.mgr[i]==T.mgr[j],r.fr))
P=pd.DataFrame(pairs,columns=["i","j","same","fr"]); print(len(P),P.same.sum())
rng=np.random.default_rng(1)
for col in ["A","E"]:
    y=T[col].to_numpy(); x0=y[P.i]; x1=y[P.j]; s=P.same.to_numpy()
    f=lambda k: np.corrcoef(x0[k&s],x1[k&s])[0,1]-np.corrcoef(x0[k&~s],x1[k&~s])[0,1]
    allk=np.ones(len(P),bool); d=f(allk)
    cl=P.fr.to_numpy(); u=pd.unique(cl); grp={c:np.where(cl==c)[0] for c in u}
    bs=[]
    for _ in range(1500):
        idx=np.concatenate([grp[c] for c in rng.choice(u,len(u))]); k=np.zeros(len(P),bool); 
        # resample with replacement of rows by cluster
        xs0,xs1,ss=x0[idx],x1[idx],s[idx]; bs.append(np.corrcoef(xs0[ss],xs1[ss])[0,1]-np.corrcoef(xs0[~ss],xs1[~ss])[0,1])
    print(col,"r stay",round(np.corrcoef(x0[s],x1[s])[0,1],3),"r succ",round(np.corrcoef(x0[~s],x1[~s])[0,1],3),"diff",round(d,3),np.percentile(bs,[2.5,97.5]).round(2))
