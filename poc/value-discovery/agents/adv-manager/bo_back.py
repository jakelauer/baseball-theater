import numpy as np, pandas as pd
D="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/"
B=pd.read_parquet(D+"B.parquet"); X=pd.read_parquet(D+"X.parquet")
B=B.merge(X,on=["mlbam","season"],how="left")
def w(s): 
    t=B[B.season==s].set_index("mlbam"); return t
a,b,c=w(2023),w(2024),w(2025)
rng=np.random.default_rng(5)
def run(pa01,pa2,thr,xthr,mode="mean"):
    idx=a.index.intersection(b.index).intersection(c.index)
    m=pd.DataFrame({"r0":a.rate[idx],"r1":b.rate[idx],"r2":c.rate[idx],"pa0":a.pa[idx],"pa1":b.pa[idx],"pa2":c.pa[idx],"dx":b.xw[idx]-a.xw[idx]}).dropna()
    m=m[(m.pa0>=pa01)&(m.pa1>=pa01)&(m.pa2>=pa2)]
    g=m[(m.r1-m.r0)>=thr].copy(); g["kept"]=(g.r2-g.r0)/(g.r1-g.r0); g["bk"]=g.dx>=xthr
    f=lambda q: q.kept.mean() if mode=="mean" else (q.r2-q.r0).sum()/(q.r1-q.r0).sum()
    d=f(g[g.bk])-f(g[~g.bk])
    bs=[]
    for _ in range(2000):
        k=g.iloc[rng.integers(0,len(g),len(g))]
        if k.bk.nunique()==2: bs.append(f(k[k.bk])-f(k[~k.bk]))
    return len(g),int(g.bk.sum()),round(f(g[g.bk]),2),round(f(g[~g.bk]),2),round(d,2),np.percentile(bs,[2.5,97.5]).round(2)
for pa01,pa2 in ((300,100),(300,200),(300,300),(250,150)):
    for mode in ("mean","pooled"):
        print(pa01,pa2,mode,run(pa01,pa2,8,0.015,mode))
# sensitivity: backing threshold & does backing add beyond gain size & regression: simple regression of kept change on dx and gain
idx=a.index.intersection(b.index).intersection(c.index)
m=pd.DataFrame({"r0":a.rate[idx],"r1":b.rate[idx],"r2":c.rate[idx],"pa0":a.pa[idx],"pa1":b.pa[idx],"pa2":c.pa[idx],"dx":b.xw[idx]-a.xw[idx]}).dropna(); m=m[(m.pa0>=300)&(m.pa1>=300)&(m.pa2>=200)]
m["g"]=m.r1-m.r0; m["d2"]=m.r2-m.r1
A=np.c_[np.ones(len(m)),m.g,m.dx]; co=np.linalg.lstsq(A,m.d2,rcond=None)[0]; print("pop: d2 ~ g + dx",len(m),co.round(2))
for xt in (0.0,0.01,0.015,0.02,0.03): print("xthr",xt,run(300,200,8,xt,"mean"))
