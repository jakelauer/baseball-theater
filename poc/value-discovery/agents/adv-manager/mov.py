import numpy as np, pandas as pd
from vc import load
def move_index(T,span=3):
    T=T.sort_values(["season","inseason"]); out=[]
    for m,d in T.groupby("mgr"):
        fr=d.fr.to_numpy(); idx=d.index.to_numpy()
        starts=[0]+[i for i in range(1,len(d)) if fr[i]!=fr[i-1]]+[len(d)]
        bl=[idx[a:b] for a,b in zip(starts[:-1],starts[1:])]
        for a,b in zip(bl[:-1],bl[1:]): out.append((m,a[-span:],b[:span]))
    return out
def mover_xy(T,y,mi):
    g=T.g.to_numpy(); o=[];n=[]
    for m,a,b in mi:
        o.append(np.average(y[a],weights=g[a])); n.append(np.average(y[b],weights=g[b]))
    return np.array(o),np.array(n)
if __name__=="__main__":
    T=load(); mi=move_index(T); print("moves",len(mi),"managers",len({m for m,_,_ in mi}))
    rng=np.random.default_rng(0)
    for c in ["A","E","L1","L2"]:
        y=T[c].to_numpy(); o,n=mover_xy(T,y,mi); r=np.corrcoef(o,n)[0,1]
        mg=np.array([m for m,_,_ in mi]); u=pd.unique(mg); grp=[np.where(mg==k)[0] for k in u]
        bs=[]
        for _ in range(2000):
            k=np.concatenate([grp[i] for i in rng.integers(0,len(grp),len(grp))]); bs.append(np.corrcoef(o[k],n[k])[0,1])
        print(c,"r",round(r,3),np.percentile(bs,[2.5,97.5]).round(2),"cov",round(np.cov(o,n)[0,1],3),"sd old",o.std().round(2),"sd new",n.std().round(2))
    # first-vs-last mover confound: did he leave by firing? club gap before vs after, regression to mean
