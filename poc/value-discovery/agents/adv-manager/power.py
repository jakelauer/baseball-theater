import json,time,numpy as np,pandas as pd
from vc import load,kern,fit
from mov import move_index,mover_xy
T=load(); wn=162.0/T.g.to_numpy(); n=len(T); mi=move_index(T)
Ks3=kern(T,["mgr","fr","blk"]); 
def codes(c): return pd.factorize(T[c])[0]
cm,cf,cb=codes("mgr"),codes("fr"),codes("blk")
PAR={"A":dict(fr=.78,blk=1.22,e=4.36,sig=[0.0,0.75,1.5]),"E":dict(fr=.56,blk=.71,e=1.83,sig=[0.0,0.35,0.7])}
out={}
rng=np.random.default_rng(2024)
NS=30
for col,p in PAR.items():
    for sm in p["sig"]:
        res=[]; t=time.time()
        for s in range(NS):
            y=(rng.normal(0,sm,cm.max()+1)[cm]+rng.normal(0,p["fr"],cf.max()+1)[cf]+rng.normal(0,p["blk"],cb.max()+1)[cb]+rng.normal(0,p["e"],n)*np.sqrt(wn))
            y=y-y.mean()
            st=np.log([max(sm,.3)**2,p["fr"]**2,p["blk"]**2,p["e"]**2])
            v,f=fit(y,Ks3,wn,start=st)
            v0,f0=fit(y,Ks3,wn,fixed=(0,1e-10),start=st[1:])
            lr=max(2*(f0-min(f,f0)),0)
            o,nw=mover_xy(T,y,mi)
            res.append(dict(sd=float(np.sqrt(v[0])),lr=float(lr),mr=float(np.corrcoef(o,nw)[0,1]),mcov=float(np.cov(o,nw)[0,1])))
        d=pd.DataFrame(res)
        r=dict(col=col,sm=sm,n=NS,power_lrt05=float((d.lr>2.71).mean()),mean_sd=float(d.sd.mean()),mean_mover_r=float(d.mr.mean()),
               power_mover_r=float((d.mr>0.2).mean()),sd_mover_r=float(d.mr.std()),mean_mcov=float(d.mcov.mean()),secs=round(time.time()-t))
        print(r,flush=True); out[f"{col}_{sm}"]=r
        json.dump(out,open("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/adv-manager/scratch/power.json","w"),indent=1)
