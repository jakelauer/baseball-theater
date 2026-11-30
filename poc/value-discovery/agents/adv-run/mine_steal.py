import numpy as np, pandas as pd
from mine_common import *
SV=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/play-validate-run/scratch/savant")
R=reg().rename(columns={"key_retro":"pid"})
def board(name,idc):
    xs=[]
    for y in YEARS:
        f=SV/f"{name}_{y}.csv"
        if f.stat().st_size>300:
            x=pd.read_csv(f,encoding="utf-8-sig");x["season"]=y;xs.append(x)
    x=pd.concat(xs);x["m"]=pd.to_numeric(x[idc]).astype(int);return x.merge(R[["pid","m"]],on="m")
pop=board("poptime","entity_id");pop=pop[pd.to_numeric(pop.pop_2b_sba_count)>=5].drop_duplicates(["pid","season"]).set_index(["pid","season"])
prg=board("prg","player_id").drop_duplicates(["pid","season"]).set_index(["pid","season"])
sp=speed()
d=load();d=d[d.season!=2020]
a=d[d.event.str.match(r"^(SB2|CS2)")&d.br1_pre.notna()&~d.event.str.contains("SB3|SBH|CS3|CSH",regex=True)].copy()
print("pure 2B attempts",len(a))
K=lambda c:pd.MultiIndex.from_arrays([a[c],a.season])
a["rs"]=sp.reindex(K("br1_pre")).to_numpy()
a["pop2"]=pd.to_numeric(pop.pop_2b_sba).reindex(K("f2")).to_numpy()
a["l1"]=pd.to_numeric(prg.r_primary_lead).reindex(K("pitcher")).to_numpy()
a["l2"]=pd.to_numeric(prg.r_secondary_lead_sbx).reindex(K("pitcher")).to_numpy()
print("join rates: speed",a.rs.notna().mean(),"pop",a.pop2.notna().mean(),"leads",a.l1.notna().mean(),"l2",a.l2.notna().mean())
a=a.dropna(subset=["rs","pop2","l1","l2"]).copy();print("n",len(a))
for c in ["rs","pop2","l1","l2"]: a[c]=a[c]-a.groupby("season")[c].transform("mean")
y=a.dre.to_numpy();X=np.c_[np.ones(len(a)),a.pop2,a.l1,a.l2,a.rs]
fit=a.season.isin([2017,2019,2021,2023,2025]).to_numpy();ev=~fit
b=np.linalg.lstsq(X[fit],y[fit],rcond=None)[0];print("coef pop,l1,l2,rs",np.round(b[1:],4))
cc=X[:,1:2]*b[1];pp=X[:,2:4]@b[2:4];rr=X[:,4:5]*b[4];yh=cc[:,0]+pp+rr[:,0]
sh=lambda c,rows:np.cov(c[rows],yh[rows])[0,1]/np.var(yh[rows])
sc,sp_=sh(cc[:,0],ev),sh(pp,ev);print("test shares catcher,pitcher",sc,sp_,"catcher share of battery",sc/(sc+sp_))
ball=np.linalg.lstsq(X,y,rcond=None)[0]
a["c_hat"]=X[:,1]*ball[1];a["p_hat"]=X[:,2:4]@ball[2:4];a["sys"]=a.c_hat+a.p_hat
cat=a.groupby(["f2","season"]).agg(n=("dre","size"),sys=("sys","sum"),c=("c_hat","sum"));cat=cat[cat.n>=20]
pit=a.groupby(["pitcher","season"]).agg(n=("dre","size"),sys=("sys","sum"),p=("p_hat","sum"));pit=pit[pit.n>=10]
for c_ in (0,0.25,0.35,0.5,0.65,0.75,1):
    e=np.r_[(c_*cat.sys-cat.c).to_numpy(),((1-c_)*pit.sys-pit.p).to_numpy()]
    print("c=",c_,"RMS",round(np.sqrt(np.mean(e**2)),3))
