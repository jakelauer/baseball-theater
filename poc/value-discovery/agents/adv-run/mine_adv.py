import numpy as np, pandas as pd
from mine_common import *
d=load(); sp=speed()
d=d[d.season!=2020].reset_index(drop=True)
def dest(df,b):
    rid=df.batter if b=="b" else df[f"br{b}_pre"]
    out=np.full(len(df),-1);has=rid.notna().to_numpy();out[has]=0
    for base in (1,2,3): out[has&(df[f"br{base}_post"]==rid).to_numpy()]=base
    col="run_b" if b=="b" else f"run{b}"
    out[has&(df[col]==rid).to_numpy()]=4
    return out
rows=[]
for k,(m,b) in {"1B_r1":((d.single==1)&d.br1_pre.notna(),"1"),"1B_r2":((d.single==1)&d.br2_pre.notna(),"2"),"2B_r1":((d.double==1)&d.br1_pre.notna(),"1")}.items():
    x=d[m].copy();x["opp"]=k;x["runner"]=x[f"br{b}_pre"];x["rdest"]=dest(x,b)
    x["oth"]=[[r for r in rr if isinstance(r,str) and r!=f] for rr,f in zip(x[["br1_pre","br2_pre","br3_pre"]].to_numpy(),x.runner)]
    rows.append(x)
o=pd.concat(rows,ignore_index=True)
o["L"]=o.dre-o.groupby(["season","opp","st"]).dre.transform("mean")
msp=sp.groupby(level="season").mean()
K=lambda ids:pd.MultiIndex.from_arrays([ids,o.season])
o["rs"]=sp.reindex(K(o.runner)).to_numpy();o["bs"]=sp.reindex(K(o.batter)).to_numpy()
print("opps",len(o),"runner speed matched",o.rs.notna().mean(),"batter speed matched",o.bs.notna().mean())
# alternative proxy: player's mean speed over all measured seasons (less noisy)
spm=sp.groupby(level="pid").mean()
o["rs_c"]=o.runner.map(spm).to_numpy();o["bs_c"]=o.batter.map(spm).to_numpy()
for c in ["rs","bs","rs_c","bs_c"]:
    o[c+"_m"]=o[c].isna().astype(float)
    mu=o.groupby("season")[c].transform("mean") if c in("rs","bs") else o[c].mean()
    o[c]=o[c].fillna(mu)-(o.groupby("season")[c].transform("mean") if c in("rs","bs") else o[c].mean())
def onehot(df,cols,minn=30):
    ms=[]
    for c in cols:
        v=df[c].astype(str);vc=v.value_counts();v=v.where(v.map(vc)>=minn,"_r");lv=v.value_counts().index[1:]
        ms.append((v.to_numpy()[:,None]==np.array(lv)[None,:]).astype(float))
    return np.hstack(ms)
o["loc"]=o["loc"].fillna("na")
ball_full=onehot(o,["loc","hittype","opp"])
o["loc_c"]=o["loc"].str[:2]   # coarse: drop modifiers? first two chars (zone)
ball_coarse=onehot(o,["loc_c","hittype","opp"])
def run(proxy,ball,label,minn=60):
    rsn,bsn=(("rs","bs") if proxy=="obs" else ("rs_c","bs_c"))
    parts={"runner":np.c_[o[rsn],o[rsn+"_m"]],"bspd":np.c_[o[bsn],o[bsn+"_m"]],"ball":ball,"outs":onehot(o,["outs_pre"],1)}
    X=np.hstack([np.ones((len(o),1))]+list(parts.values()))
    idx=np.cumsum([1]+[p.shape[1] for p in parts.values()]);names=list(parts)
    fit=o.season.isin([2017,2019,2021,2023,2025]).to_numpy()
    b=np.linalg.solve(X[fit].T@X[fit]+1e-8*np.eye(X.shape[1]),X[fit].T@o.L.to_numpy()[fit])
    comp={n:X[:,idx[i]:idx[i+1]]@b[idx[i]:idx[i+1]] for i,n in enumerate(names)}
    # play-level share on even seasons
    ev=o.season.isin([2016,2018,2022,2024]).to_numpy()
    yh=comp["runner"]+comp["bspd"]+comp["ball"]+comp["outs"]
    sh={n:np.cov(comp[n][ev],yh[ev])[0,1]/np.var(yh[ev]) for n in names}
    print(f"[{label}] play-level shares even seasons",{k:round(v,3) for k,v in sh.items()},"runner/(runner+batter)",round(sh["runner"]/(sh["runner"]+sh["bspd"]+sh["ball"]),3),"coef runner",round(b[idx[0]],4))
    o["a"]=comp["runner"];o["bb"]=comp["bspd"]+comp["ball"]
    o["sysall"]=o.a+o.bb
    run_=o.groupby(["runner","season"]).agg(n=("L","size"),sysr=("sysall","sum"),a=("a","sum"))
    bat=o.groupby(["batter","season"]).agg(nb=("L","size"),sysb=("sysall","sum"),bb=("bb","sum"))
    run_.index.names=["p","season"];bat.index.names=["p","season"]
    P=run_.join(bat,how="outer").fillna(0);P["n_tot"]=P.n+P.nb
    P["true"]=P.a+P.bb
    grid=np.round(np.arange(0,1.0001,0.05),2)
    out={}
    for thr in (30,60,100,150):
        r=P[P.n_tot>=thr]
        M=np.array([np.mean((s*r.sysr+(1-s)*r.sysb-r.true)**2) for s in grid])
        out[thr]=(grid[M.argmin()],len(r),round(float(np.sqrt(M[grid==0.5][0])),2))
    print("   best s by min opportunities (best s, n, RMS at .5):",out)
    # career pooling (sum over seasons): same criterion at career scale
    C=P.groupby(level="p")[["sysr","sysb","true","n_tot"]].sum();C=C[C.n_tot>=300]
    M=np.array([np.mean((s*C.sysr+(1-s)*C.sysb-C.true)**2) for s in grid])
    print("   career-pooled best s",grid[M.argmin()],"n players",len(C))
    # per-opportunity scale: each play its own unit (n=1)
    M=np.array([np.mean((s*o.sysall-o.a-0*o.bb)**2) for s in grid]) # not meaningful; skip
    return P
P=run("obs",ball_full,"observed speed, full loc")
P=run("career",ball_full,"career-mean speed proxy, full loc")
P=run("obs",ball_coarse,"observed speed, coarse loc")
P=run("career",ball_coarse,"career speed, coarse loc")
# sprint speed reliability: year-to-year corr
s=sp.unstack("season");print("speed year-to-year r (2018,2019):",s[2018].corr(s[2019]),"2022-2023",s[2022].corr(s[2023]),"2016-2025",s[2016].corr(s[2025]))
# who has a sprint speed? opportunity-weighted share w/o speed as runner
print("share of runner opps without speed",o.rs_m.mean())
nos=o[o.rs_m==1];ws=o[o.rs_m==0]
print("mean L no-speed runners",nos.L.mean(),"with",ws.L.mean(),"n",len(nos),len(ws))
