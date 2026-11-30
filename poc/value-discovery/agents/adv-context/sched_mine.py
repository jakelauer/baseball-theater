import pandas as pd, numpy as np
rng=np.random.default_rng(8)
D=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/pa.parquet")
D=D[(D.season>=2015)&(D.season!=2020)].copy()
# park-adjust crudely: subtract mean val at the site-season (league-centred); includes extra noise but removes park for all variants alike
D["val"]=D.val-D.groupby(["site","season"]).val.transform("mean")
K=300
res={}
rowsL=[]
for y,d in D.groupby("season"):
    d=d.copy()
    # pitcher totals over season (value to the batter side)
    ps=d.groupby("pitcher").val.agg(["sum","count"]).rename(columns={"sum":"S","count":"N"})
    pb=d.groupby(["pitcher","batter"]).val.agg(["sum","count"]).rename(columns={"sum":"Sb","count":"Nb"})
    pt=d.groupby(["pitcher","batteam"]).val.agg(["sum","count"]).rename(columns={"sum":"St","count":"Nt"})
    x=d.groupby(["batter","batteam","pitcher"]).size().rename("n").reset_index()
    x=x.join(ps,on="pitcher").join(pb,on=["pitcher","batter"]).join(pt,on=["pitcher","batteam"])
    pg=d.groupby(["pitcher","gid"]).val.agg(["sum","count"]).rename(columns={"sum":"Sg","count":"Ng"})
    bg=d.groupby(["batter","batteam","pitcher","gid"]).size().rename("k").reset_index().join(pg,on=["pitcher","gid"])
    gg=bg.groupby(["batter","batteam","pitcher"])[["Sg","Ng"]].sum().rename(columns={"Sg":"Sgm","Ng":"Ngm"})
    x=x.join(gg,on=["batter","batteam","pitcher"])
    m=d.val.mean()
    for name,(S,N) in {"leaky":(x.S-x.Sb,x.N-x.Nb),"clean_team":(x.S-x.St,x.N-x.Nt),"clean_game":(x.S-x.Sgm,x.N-x.Ngm)}.items():
        x[name]=np.where(N>0,(S-m*N)/(N+K),0.0)    # shrunk excess per PA allowed by this pitcher, excluding the named PAs
    g=x.groupby(["batter","batteam"]).apply(lambda t: pd.Series(dict(leaky=np.average(t.leaky,weights=t.n),clean=np.average(t.clean_team,weights=t.n),cgame=np.average(t.clean_game,weights=t.n),n=t.n.sum())),include_groups=False).reset_index()
    bv=d.groupby(["batter","batteam"]).val.mean().rename("v").reset_index()
    g=g.merge(bv,on=["batter","batteam"]); g["season"]=y
    rowsL.append(g)
G=pd.concat(rowsL,ignore_index=True); G=G[G.n>=100].reset_index(drop=True)
for c in ["leaky","clean","cgame","v"]: G[c]=G[c]-G.groupby("season")[c].transform(lambda s: np.average(s.values,weights=G.n.values[s.index]))
def slope(idx,c):
    w=G.n.values[idx]; return np.sum(w*G.v.values[idx]*G[c].values[idx])/np.sum(w*G[c].values[idx]**2)
n=len(G); print("batter stints",n)
for c in ["leaky","clean","cgame"]:
    bs=[slope(rng.integers(0,n,n),c) for _ in range(300)]
    print(c,"slope of batter value on opposing-pitcher term %.2f"%slope(np.arange(n),c),np.percentile(bs,[2.5,97.5]).round(2))
print("corr(leaky,clean)",np.corrcoef(G.leaky,G.clean)[0,1],"SD leaky",G.leaky.std(),"SD clean",G.clean.std())
