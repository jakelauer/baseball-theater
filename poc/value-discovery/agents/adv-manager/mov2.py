import numpy as np, pandas as pd
from vc import load
T=load(); T=T.sort_values(["season","inseason"]).reset_index(drop=True)
def moves(span,skip_last):
    out=[]
    for m,d in T.groupby("mgr"):
        fr=d.fr.to_numpy(); idx=d.index.to_numpy()
        st=[0]+[i for i in range(1,len(d)) if fr[i]!=fr[i-1]]+[len(d)]
        bl=[idx[a:b] for a,b in zip(st[:-1],st[1:])]
        for a,b in zip(bl[:-1],bl[1:]):
            a2=a[:-1] if skip_last else a
            a2=a2[-span:]; b2=b[1:][:span] if skip_last else b[:span]  # skip last year at old club AND first year at new (honeymoon/firing luck)
            if len(a2) and len(b2): out.append((m,a2,b2))
    return out
g=T.g.to_numpy()
for col in ["A","E"]:
    y=T[col].to_numpy()
    for span,skip in ((3,False),(3,True),(1,False),(5,False)):
        mv=moves(span,skip); o=np.array([np.average(y[a],weights=g[a]) for _,a,_ in mv]); n=np.array([np.average(y[b],weights=g[b]) for _,_,b in mv])
        mg=np.array([m for m,_,_ in mv]); u=pd.unique(mg); grp=[np.where(mg==k)[0] for k in u]; rng=np.random.default_rng(0)
        bs=[np.corrcoef(o[k],n[k])[0,1] for k in (np.concatenate([grp[i] for i in rng.integers(0,len(grp),len(grp))]) for _ in range(1500))]
        print(col,"span",span,"skip" if skip else "all ","n",len(mv),"r",round(np.corrcoef(o,n)[0,1],3),np.percentile(bs,[2.5,97.5]).round(2),"mean old",o.mean().round(2),"mean new",n.mean().round(2))
# last season before leaving vs rest
