import numpy as np, pandas as pd
O="poc/value-discovery/agents/adv-xbases"
a=pd.read_parquet(f"{O}/scratch/pa.parquet"); sp=pd.read_parquet(f"{O}/scratch/sp.parquet").dropna()
a=a.merge(sp[["retro","season","sprint"]].rename(columns={"retro":"runner"}),on=["runner","season"],how="left")
print("PAs",len(a),"with sprint",a.sprint.notna().mean().round(4))
a["gift"]=((a.wpb+a.bk+a.err_np+a.err_pa)>0).astype(float)
a["gift_nonsteal"]=((a.wpb+a.bk+a.err_pa)>0).astype(float)   # excludes errors on pickoff/steal throws
a["steal_throw_err"]=(a.err_np>0).astype(float)
a["att_any"]=(a.att>0).astype(float)
print("rates per100: gift",100*a.gift.mean(),"nonsteal",100*a.gift_nonsteal.mean(),"steal-throw err",100*a.steal_throw_err.mean(),"attempt",100*a.att_any.mean())
def code(*cols): 
    return pd.factorize(pd.MultiIndex.from_frame(a[list(cols)]) if len(cols)>1 else a[cols[0]])[0]
def demean(v,groups,it=12):
    v=v.astype(float).copy()
    for _ in range(it):
        for g in groups:
            v-= (np.bincount(g,v)/np.bincount(g))[g]
    return v
def reg(y,fes,extra=None,mask=None,label=""):
    m=a.sprint.notna() if mask is None else (a.sprint.notna()&mask)
    s=a[m]; idx=np.where(m)[0]
    G=[g[idx] for g in fes]
    X=[s.sprint.values]
    if extra is not None: X+= [extra[:,i][idx] for i in range(extra.shape[1])]
    X=np.column_stack(X); X=np.column_stack([demean(X[:,i],[pd.factorize(g)[0] for g in G]) for i in range(X.shape[1])])
    yy=demean(s[y].values if isinstance(y,str) else y[idx],[pd.factorize(g)[0] for g in G])
    cl=pd.factorize(s.runner)[0]
    XtX=np.linalg.inv(X.T@X); b=XtX@X.T@yy; e=yy-X@b
    sc=np.zeros((cl.max()+1,X.shape[1]))
    for j in range(X.shape[1]): sc[:,j]=np.bincount(cl,X[:,j]*e)
    V=XtX@(sc.T@sc)@XtX; se=np.sqrt(V[0,0])
    print(f"{label:62s} slope/100PA={100*b[0]:.3f} [{100*(b[0]-1.96*se):.3f},{100*(b[0]+1.96*se):.3f}] n={len(s)}")
    return b[0],se
bs=code("batter","season"); ps=code("pitcher","season")
FE0=[bs,ps]
for y in ["gift","gift_nonsteal","steal_throw_err"]:
    reg(y,FE0,label=f"{y}: batter-season + pitcher-season FE (target's spec)")
# more controls
ex=np.column_stack([a.outs==1,a.outs==2,a.b3,(a.lead.clip(-5,5)),a.inning.clip(1,10),(a.pithand=="L"),(a.bathand=="L"), a.lp.fillna(5)]).astype(float)
for y in ["gift","gift_nonsteal"]:
    reg(y,FE0+[code("f2","season"),code("site","season")],ex,label=f"{y}: + catcher-season, park-season FE, outs, 3b, score, inning, hands, slot")
# target spec on fit/confirm
reg("gift",FE0,mask=(a.season<=2021),label="gift fit 2016-21")
reg("gift",FE0,mask=(a.season>=2022),label="gift confirm 2022-25")
# runner-level confounds: is sprint speed proxy for other things?  pitcher x batter-team (opposing lineup) FE
reg("gift",[bs,ps,code("batteam","season")],label="gift + batting-team-season FE")
# conditional on steal attempt: gifts among PAs with no attempt
na=(a.att==0)
reg("gift",FE0,mask=na,label="gift among PAs with NO steal/pickoff attempt")
reg("gift_nonsteal",FE0,mask=na,label="gift_nonsteal among PAs with NO attempt")
reg("att_any",FE0,label="attempt (steal/CS/pickoff) rate")
# error per attempt
at=(a.att>0)
reg("steal_throw_err",FE0,mask=at,label="steal-throw error | attempt occurred")
# runner FE absent: add pitch-sequence exposure? use nonsteal wp/pb only
a["wp_only"]=((a.wpb+a.bk)>0).astype(float)
reg("wp_only",FE0,label="WP/PB/BK in PA")
reg("wp_only",FE0,mask=na,label="WP/PB/BK in PA, no attempt")
print("---- coverage / selection ----")
cov=a.groupby("season").sprint.apply(lambda s:s.notna().mean()).round(4); print(cov.to_dict())
miss=a[a.sprint.isna()]; print("missing PAs",len(miss),"distinct runners",miss.runner.nunique(),"PAs per missing runner-season",miss.groupby(["runner","season"]).size().describe()[["mean","50%","max"]].round(1).to_dict())
a=a.merge(sp[["retro","season","competitive_runs"]].rename(columns={"retro":"runner"}).assign(competitive_runs=lambda d:pd.to_numeric(d.competitive_runs,errors="coerce")),on=["runner","season"],how="left")
print("competitive_runs quantiles among joined PAs",a.competitive_runs.quantile([.05,.25,.5,.75]).to_dict())
reg("gift",FE0,mask=(a.competitive_runs>=50),label="gift, runner sprint with >=50 competitive runs")
reg("gift",FE0,mask=(a.competitive_runs<25),label="gift, runner sprint with <25 competitive runs")
# nonlinearity by speed bin (relative to 27)
a["bin"]=pd.cut(a.sprint,[0,25.5,27,28.5,40])
print((100*a.groupby("bin",observed=True)[["gift","gift_nonsteal","att_any"]].mean()).round(2), a.groupby("bin",observed=True).size().to_dict())
reg("err_pa" if False else (a.err_pa>0).astype(float).values*1.0,FE0,label="error on batter's play") if False else None
a["errplay"]=(a.err_pa>0).astype(float)
reg("errplay",FE0,label="error on the batter's own play")
print("sd sprint among PAs",a.sprint.std())
