import pandas as pd, numpy as np
rng=np.random.default_rng(4)
D=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/pa.parquet"); D=D[D.season!=2020]
LW=np.array([-0.27,0.47,0.77,1.04,1.40,0.31,-0.29,0.45])  # value of each class vs generic out baseline (before season centring)
lgv=np.array([(-0.27+0.74*0)]*1)
# league class mix per season & per-class mean val
D["pk"]=0
def counts(df):
    return pd.crosstab([df.team,df.season,df.kind],df.cls)
A=D[["season","hometeam","batteam","batter","cls"]].rename(columns={"hometeam":"team"}); A["kind"]=1
B=D[["season","awayteam","batteam","batter","cls"]].rename(columns={"awayteam":"team"}); B["kind"]=0
L=pd.concat([A,B],ignore_index=True); L=L[L.batteam!=L.team]   # opp mode: exclude home team's own batting
C=pd.crosstab([L.team,L.season,L.kind],L.cls)
C=C.reset_index()
# window pooled
parts=[]
for off in (-1,0,1):
    x=C.copy(); x["season"]=x.season-off; parts.append(x)
CW=pd.concat(parts).groupby(["team","season","kind"]).sum().reset_index()
H=CW[CW.kind==1].set_index(["team","season"]).drop(columns="kind"); R=CW[CW.kind==0].set_index(["team","season"]).drop(columns="kind")
nh=H.sum(1); nr=R.sum(1)
rateH=H.div(nh,axis=0); rateR=R.div(nr,axis=0)
# per class value (centred by season mean, as in val) : mean val by class overall
mv=D.groupby("cls").val.mean().sort_index().values
base=D.val.mean()
# scalar f: sum_e (rateH-rateR)*mv  (opp mode, no approximate correction; common scale)
f1=((rateH-rateR)*mv).sum(1)
# component version: shrink each event's ratio toward 1 by its own noise/signal (log scale), apply to league mix
lm=D.cls.value_counts(normalize=True).sort_index().values
ratio=(rateH+1e-9)/(rateR+1e-9)
lr=np.log(ratio)
# noise var of log ratio ~ 1/Hcount+1/Rcount; signal var from 1998-style: estimate as var(lr)-mean(noise) over all park-windows (here 2014-2025 pooled; uses all rows incl test => only a shrink scale, flagged)
noise=1/H.clip(lower=1)+1/R.clip(lower=1)
sig=(lr.var()-noise.mean()).clip(lower=1e-6)
shr=sig/(sig+noise)
f2=(((np.exp(lr*shr)-1)*lm)*mv).sum(1)
# scalar shrunk (one shrink, on its own noise)
F=pd.DataFrame({"f1":f1,"f2":f2})
st=D[D.season>=2015].groupby(["batter","batteam","season"]).apply(lambda d: pd.Series(dict(nh=d.home.sum(),nr=(~d.home).sum(),gh=d.val[d.home].mean(),gr=d.val[~d.home].mean()))).reset_index()
st=st[(st.nh>=150)&(st.nr>=150)].copy(); st["gap"]=st.gh-st.gr; st["w"]=1/(1/st.nh+1/st.nr)
X=st.rename(columns={"batteam":"team"}).merge(F.reset_index(),on=["team","season"],how="left").dropna()
print(len(X))
g=X.gap-np.average(X.gap,weights=X.w)
def cen(v): return v-np.average(v,weights=X.w)
def r2(cols,idx=None):
    idx=np.arange(len(X)) if idx is None else idx
    w=X.w.values[idx]; y=g.values[idx]; M=np.column_stack([cen_(X[c].values[idx],w) for c in cols])
    sw=np.sqrt(w); b=np.linalg.lstsq(M*sw[:,None],y*sw,rcond=None)[0]
    res=y-M@b; return 1-np.sum(w*res**2)/np.sum(w*y**2),b
def cen_(v,w): return v-np.average(v,weights=w)
for cols in (["f1"],["f2"],["f1","f2"]):
    print(cols,r2(cols))
d=[];  
for _ in range(300):
    i=rng.integers(0,len(X),len(X)); d.append(r2(["f1","f2"],i)[0]-r2(["f1"],i)[0])
print("in-sample gain of adding independent-shrunk components to scalar (per mille)",1000*np.mean(d),np.percentile(d,[2.5,97.5])*1000)
d2=[]
for _ in range(300):
    i=rng.integers(0,len(X),len(X)); d2.append(r2(["f2"],i)[0]-r2(["f1"],i)[0])
print("components alone minus scalar (per mille)",1000*np.mean(d2),np.percentile(d2,[2.5,97.5])*1000)
