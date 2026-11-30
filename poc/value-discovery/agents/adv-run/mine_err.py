import numpy as np, pandas as pd, sys
from mine_common import *
d=load(); sp=speed()
g=d[(d.bip==1)&(d.hittype=="G")&(d.season!=2020)].copy()
print("grounders",len(g),"bunt share",g.bunt.mean(), "roe rate bunts",g[g.bunt==1].roe.mean(),"nonbunts",g[g.bunt==0].roe.mean())
g["bs"]=sp.reindex(pd.MultiIndex.from_arrays([g.batter,g.season])).to_numpy()
print("speed match among grounders",g.bs.notna().mean())
print("batters w/o speed: roe", g[g.bs.isna()].roe.mean(),"with", g[g.bs.notna()].roe.mean())
g=g[g.bs.notna()].reset_index(drop=True)
g["tier"]=np.digitize(g.bs,[26,27,28,29])
def fe_resid(df,y,ctrl_cols,fid_col,iters=6):
    # alternating projections: residualise on categorical controls (joint, via one-hot lstsq) then fielder-season FE
    cat=df[ctrl_cols].astype(str).agg("|".join,axis=1) if False else None
    return None
# controls: loc, firstf, st, season, bathand; fielder-season fixed effect by alternating demeaning
g["fid"]=np.select([g.firstf==p for p in range(1,10)],[g.pitcher if p==1 else g[f"f{p}"] for p in range(1,10)],None)
g["fkey"]=g.fid.astype(str)+"_"+g.season.astype(str)
def demean(v,key): 
    return v-pd.Series(v).groupby(key).transform("mean").to_numpy()
def onehot(df,cols,minn=30):
    ms=[]
    for c in cols:
        v=df[c].astype(str); vc=v.value_counts(); v=v.where(v.map(vc)>=minn,"_r")
        lv=v.value_counts().index[1:]
        ms.append((v.to_numpy()[:,None]==np.array(lv)[None,:]).astype(np.float32))
    return np.hstack(ms)
def run(g,label,fe=True,bunt_ctrl=True):
    C=onehot(g,["loc","firstf","st","season","bathand"]+(["bunt"] if bunt_ctrl else []))
    C=np.c_[np.ones(len(g),dtype=np.float32),C]
    T=np.stack([(g.tier==i).astype(float) for i in (0,1,3,4)],1)
    y=g.roe.to_numpy().astype(float)
    Z=np.c_[y,T]
    G=np.linalg.cholesky((C.T@C).astype(np.float64)+1e-6*np.eye(C.shape[1]))
    sol=lambda M: np.linalg.solve(G.T,np.linalg.solve(G,C.T@M))
    A=sol(Z)
    R=Z-C@A
    if fe:
        key=g.fkey.to_numpy()
        for _ in range(3):
            R=np.column_stack([demean(R[:,j],key) for j in range(R.shape[1])])
            A=sol(R); R=R-C@A
    yr,Tr=R[:,0],R[:,1:]
    cl=(g.batter+g.season.astype(str)).to_numpy()
    u,inv=np.unique(cl,return_inverse=True)
    TT=np.zeros((len(u),4,4));Ty=np.zeros((len(u),4))
    np.add.at(TT,inv,Tr[:,:,None]*Tr[:,None,:]);np.add.at(Ty,inv,Tr*yr[:,None])
    est=np.linalg.solve(TT.sum(0),Ty.sum(0))
    rng=np.random.default_rng(5);bs=[]
    for _ in range(300):
        w=np.bincount(rng.integers(0,len(u),len(u)),minlength=len(u)).astype(float)
        bs.append(np.linalg.solve(np.tensordot(w,TT,1),w@Ty))
    bs=np.array(bs)
    print(label,"n",len(g),"effects <26,26-27,28-29,>=29 vs 27-28 (pp):",np.round(est*100,2),"CI >=29",np.round(np.percentile(bs[:,3],[2.5,97.5])*100,2))
    # slope per ft/s
    sc=(g.bs-g.groupby("season").bs.transform("mean")).to_numpy()
    Z2=np.c_[y,sc]; 
    A=sol(Z2);R2=Z2-C@A
    if fe:
        for _ in range(3):
            R2=np.column_stack([demean(R2[:,j],key) for j in range(2)]);A=sol(R2);R2=R2-C@A
    b=(R2[:,0]@R2[:,1])/(R2[:,1]@R2[:,1])
    # cluster bootstrap slope
    xy=np.zeros(len(u));xx=np.zeros(len(u));np.add.at(xy,inv,R2[:,0]*R2[:,1]);np.add.at(xx,inv,R2[:,1]**2)
    bl=[]
    for _ in range(300):
        w=np.bincount(rng.integers(0,len(u),len(u)),minlength=len(u));bl.append((w@xy)/(w@xx))
    print("   slope pp per ft/s",round(b*100,3),np.round(np.percentile(bl,[2.5,97.5])*100,3))
    return b
for lab,gg in (("A all grounders, fielder-season FE",g),):
    run(gg,lab+" + bunt ctrl",True,True)
nb=g[g.bunt==0].reset_index(drop=True)
run(nb,"B no bunts, fielder-season FE",True,False)
run(nb,"C no bunts, NO fielder FE (position+loc only)",False,False)
# D: no bunts, further restrict to plays with no runner on and with sh==0
nb2=nb[nb.sh==0].reset_index(drop=True)
run(nb2,"D no bunts/sh",True,False)
# raw rates by tier
print(g.groupby("tier").roe.agg(["mean","size"]))
print(nb.groupby("tier").roe.agg(["mean","size"]))
