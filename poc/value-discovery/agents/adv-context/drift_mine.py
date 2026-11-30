import pandas as pd, numpy as np
rng=np.random.default_rng(11)
g=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/games.parquet")
g=g[g.season!=2020].copy()
g["w"]=(g.rs>g.ra)+0.5*(g.rs==g.ra); g["w9"]=(g.rs9>g.ra9)+0.5*(g.rs9==g.ra9)
def U(a,b):
    n=len(a); d=a[:,None]-b[None,:]
    s=(d>0).sum()+0.5*(d==0).sum(); dd=a-b; s-=(dd>0).sum()+0.5*(dd==0).sum()
    return s/(n*(n-1))
rows=[]
for (y,t),d in g.groupby(["season","team"]):
    n=len(d); a=d.rs9.values.astype(float); b=d.ra9.values.astype(float)
    rows.append(dict(season=y,team=t,G=n,W=d.w.sum(),W9=d.w9.sum(),RS=d.rs.sum(),RA=d.ra.sum(),RS9=a.sum(),RA9=b.sum(),
        U=n*U(a,b),hr=d.hrr.sum(),vr=a.var(ddof=1),mr=a.mean(),cov=np.cov(a,b)[0,1],nx=d.ext.sum()))
T=pd.DataFrame(rows)
def pp(rs,ra,n): x=((rs+ra)/n)**0.287; return n*rs**x/(rs**x+ra**x)
T["E0"]=pp(T.RS,T.RA,T.G); T["E0b"]=pp(T.RS9,T.RA9,T.G); T["x"]=T.E0-T.G/2; T["pre"]=T.season<=2014
T.to_parquet("poc/value-discovery/agents/adv-context/scratch/ts.parquet")
cols=["E0b","U","W9","W"]
def sl(d,c): return (d.x*(d[c]-d.G/2)).sum()/(d.x**2).sum()
pre,post=T[T.pre],T[~T.pre]; print(len(pre),len(post))
res={c:(sl(pre,c),sl(post,c)) for c in cols}
for c in cols: print(c,"%.3f %.3f"%res[c])
chain=["E0b","U","W9","W"]; prev=(1,1); 
print("total drift",res["W"][1]-res["W"][0])
steps=[]
prevv=(1.0,1.0)
for c in chain:
    st=(res[c][1]-prevv[1])-(res[c][0]-prevv[0]); print("step ->",c,"%.4f"%st); prevv=res[c]
# bootstrap
def drift_parts(pre,post):
    out=[]
    pv=(1.0,1.0)
    for c in chain:
        r=(sl(pre,c),sl(post,c)); out.append((r[1]-pv[1])-(r[0]-pv[0])); pv=r
    return np.array(out)
B=np.array([drift_parts(pre.sample(len(pre),replace=True,random_state=int(rng.integers(1e9))),post.sample(len(post),replace=True,random_state=int(rng.integers(1e9)))) for _ in range(1000)])
for i,c in enumerate(chain): print(c,np.percentile(B[:,i],[2.5,97.5]).round(3))
print("total",np.percentile(B.sum(1),[2.5,97.5]).round(3))
# lumpiness trends
S=T.groupby("season").agg(vm=("vr","mean"),mr=("mr","mean"),cov=("cov","mean"),hr=("hr","sum"),rs=("RS9","sum")); S["disp"]=S.vm/S.mr; S["hrshare"]=S.hr/T.groupby("season").RS.sum()
print(S.round(3).to_string())
print("era means: disp pre",S.disp[S.index<=2014].mean(),"post",S.disp[S.index>2014].mean(),"cov pre",S["cov"][S.index<=2014].mean(),S["cov"][S.index>2014].mean())
