import numpy as np, pandas as pd
O="poc/value-discovery/agents/adv-xbases"
r=pd.read_parquet(f"{O}/scratch/onbase.parquet"); sp=pd.read_parquet(f"{O}/scratch/sp.parquet").dropna(subset=["retro","sprint"])
# dedupe team PA table (a PA with 2 runners appears twice)
tp=r.drop_duplicates(["paid"])[["paid","season","team","gift"]]
T=tp.groupby(["season","team"]).agg(tn=("gift","size"),tg=("gift","sum"))
ps=r.groupby(["pid","season","team"]).agg(n=("gift","size"),g=("gift","sum")).reset_index()
# player's PAs with him on (deduped within him: a PA counts once for him)
ps=ps.join(T,on=["season","team"])
# mates' rate = team PAs not involving him; his PAs are subset of team PAs (each PA once for him)
ps["mate"]=(ps.tg-ps.g)/(ps.tn-ps.n).clip(lower=1)
ps["rate"]=ps.g/ps.n
main=ps.sort_values("n",ascending=False).drop_duplicates(["pid","season"])
main=main[main.n>=150]
nxt=main.copy(); nxt["season"]-=1
p=main.merge(nxt,on=["pid","season"],suffixes=("0","1"))
p=p[p.season.isin([2016,2017,2018,2021,2022,2023,2024])]
p["mover"]=p.team0!=p.team1
print("pairs",len(p),"movers",p.mover.sum(),"stayers",(~p.mover).sum())
def fit(q,cols,y="rate1"):
    X=np.column_stack([np.ones(len(q))]+[q[c].values for c in cols]); w=np.sqrt(q.n1.values)
    b=np.linalg.lstsq(X*w[:,None],q[y].values*w,rcond=None)[0]; return b
def boot(q,cols,n=500,seed=1):
    rng=np.random.default_rng(seed); u=q.pid.unique(); gr={k:v.index.values for k,v in q.groupby("pid")}; out=[]
    for _ in range(n):
        idx=np.concatenate([gr[k] for k in rng.choice(u,len(u))]); out.append(fit(q.loc[idx].reset_index(drop=True),cols))
    return np.percentile(out,[2.5,97.5],axis=0)
for nm,q in (("stayers",p[~p.mover]),("movers",p[p.mover])):
    q=q.reset_index(drop=True)
    if nm=="stayers":
        b=fit(q,["rate0"]); ci=boot(q,["rate0"]); print(nm,"own-old slope",b[1].round(3),ci[:,1].round(3))
    else:
        b=fit(q,["rate0","mate1"]); ci=boot(q,["rate0","mate1"]); print(nm,"own-old",b[1].round(3),ci[:,1].round(3),"new mates",b[2].round(3),ci[:,2].round(3))
        b1=fit(q,["rate0"]);ci1=boot(q,["rate0"]); print(nm,"own-old only",b1[1].round(3),ci1[:,1].round(3))
# --- power: if true runner effect = linear in sprint speed (league slope), what slope would the mover test see?
s=sp.groupby(["retro","season"]).sprint.first()
main=main.join(s.rename("sprint"),on=["pid","season"])
m=main[main.sprint.notna()]
print("player-seasons with n>=150 and sprint",len(m),"of",len(main))
# observed relation of rate to sprint (player-season, weighted)
X=np.column_stack([np.ones(len(m)),m.sprint]); w=np.sqrt(m.n.values); bb=np.linalg.lstsq(X*w[:,None],m.rate.values*w,rcond=None)[0]
print("rate ~ sprint slope per ft/s (per opp, all bases)",bb[1],"mean rate",m.rate.mean(),"sd sprint",m.sprint.std())
noise=(m.rate.mean()*(1-m.rate.mean())/m.n).mean(); print("avg binomial noise var",noise,"obs var",m.rate.var(),"var explained by speed (if all true)",(bb[1]*m.sprint.std())**2)
# simulation: true rate_i = mean + bb1*(sprint_i - mean sprint) carried to both seasons (same sprint) ; binomial noise; team mate effect none.
rng=np.random.default_rng(0); pp=p.merge(s.rename("sp0"),left_on=["pid","season"],right_index=True).dropna(subset=["sp0"])
sl=[]
for _ in range(300):
    tr=m.rate.mean()+bb[1]*(pp.sp0-m.sprint.mean())
    tr=tr.clip(0.001,0.5)
    q=pp.copy(); q["rate0"]=rng.binomial(q.n0.values,tr)/q.n0.values; q["rate1"]=rng.binomial(q.n1.values,tr)/q.n1.values; q=q[q.mover].reset_index(drop=True)
    sl.append(fit(q,["rate0"])[1])
print("SIMULATED mover slope if effect were ALL the runner's speed effect (carried identically): mean",np.mean(sl).round(3),"sd",np.std(sl).round(3))
# also max possible: the observed stayer slope
