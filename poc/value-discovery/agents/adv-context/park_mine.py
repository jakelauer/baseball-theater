import pandas as pd, numpy as np
rng=np.random.default_rng(3)
D=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/pa.parquet")
D=D[D.season!=2020]
# long table: each PA belongs to hometeam's HOME sample and awayteam's ROAD sample
A=D[["season","hometeam","batteam","batter","val"]].rename(columns={"hometeam":"team"}); A["kind"]=1
B=D[["season","awayteam","batteam","batter","val"]].rename(columns={"awayteam":"team"}); B["kind"]=0
L=pd.concat([A,B],ignore_index=True); L["own"]=(L.batteam==L.team)
def agg(keys,df): 
    g=df.groupby(keys).val.agg(["sum","count"]).reset_index(); return g
tot=agg(["team","season","kind"],L).rename(columns={"sum":"S","count":"N"})
ownt=agg(["team","season","kind"],L[L.own]).rename(columns={"sum":"So","count":"No"})
per=agg(["team","season","kind","batter"],L).rename(columns={"sum":"Sp","count":"Np"})
tot=tot.merge(ownt,how="left",on=["team","season","kind"]).fillna(0)
# stints in test seasons, batting for team T
st=D[D.season>=2015].groupby(["batter","batteam","season"]).apply(lambda d: pd.Series(dict(nh=d.home.sum(),nr=(~d.home).sum(),gh=d.val[d.home].mean(),gr=d.val[~d.home].mean()))).reset_index()
st=st[(st.nh>=150)&(st.nr>=150)].copy(); st["gap"]=st.gh-st.gr; st["w"]=1/(1/st.nh+1/st.nr)
print("stints",len(st))
def window(df,keycols,valcols,seas_col="season"):
    res=None
    for off in (-1,0,1):
        x=df.copy(); x["season"]=x["season"]-off   # row from season s+off contributes to target season s
        res=x if res is None else pd.concat([res,x])
    return res.groupby(keycols)[valcols].sum().reset_index()
# window totals per (team, target season, kind)
wt=window(tot,["team","season","kind"],["S","N","So","No"])
def factor(S,N,So,No,mode):
    pass
res={}
rows=[]
for mode in ["all_in","all_out","opp"]:
    T=wt.pivot(index=["team","season"],columns="kind",values=["S","N","So","No"])
    T.columns=[f"{a}{b}" for a,b in T.columns]; T=T.reset_index()
    X=st.rename(columns={"batteam":"team"}).merge(T,on=["team","season"],how="left")
    if mode=="all_in": Sh,Nh,Sr,Nr=X.S1,X.N1,X.S0,X.N0
    elif mode=="opp": Sh,Nh,Sr,Nr=X.S1-X.So1,X.N1-X.No1,X.S0-X.So0,X.N0-X.No0
    else:
        P=window(per,["team","season","kind","batter"],["Sp","Np"])
        Pp=P.pivot(index=["team","season","batter"],columns="kind",values=["Sp","Np"]); Pp.columns=[f"{a}{b}" for a,b in Pp.columns]; Pp=Pp.reset_index().fillna(0)
        X=X.merge(Pp,on=["team","season","batter"],how="left").fillna({"Sp1":0,"Np1":0,"Sp0":0,"Np0":0})
        Sh,Nh,Sr,Nr=X.S1-X.Sp1,X.N1-X.Np1,X.S0-X.Sp0,X.N0-X.Np0
    X["f"]=(Sh/Nh-Sr/Nr)*30/29      # approx correction for road sample lacking own park
    X["f"]=X.f-np.average(X.f,weights=X.w)
    g=X.gap-np.average(X.gap,weights=X.w)
    # R2 of gap on term w/ unit slope removed: 1 - SS(gap - term)/SS(gap); and fitted-slope R2
    ss0=np.sum(X.w*g**2); ss1=np.sum(X.w*(g-X.f)**2)
    b=np.sum(X.w*g*X.f)/np.sum(X.w*X.f**2); r2=np.sum(X.w*g*X.f)**2/np.sum(X.w*X.f**2)/ss0
    def stat(idx):
        gg=g.values[idx];ff=X.f.values[idx];ww=X.w.values[idx]
        s0=np.sum(ww*(gg-np.average(gg,weights=ww))**2); s1=np.sum(ww*((gg-np.average(gg,weights=ww))-(ff-np.average(ff,weights=ww)))**2)
        return 1-s1/s0
    bs=np.array([stat(rng.integers(0,len(X),len(X))) for _ in range(300)])
    print(f"{mode:7s} n={len(X)} slope={b:.2f} unit-slope removed={1-ss1/ss0:.4f}  CI{np.percentile(bs,[2.5,97.5]).round(4)}  R2(fitted)={r2:.4f}")
    rows.append((mode,X.f.values.copy()))
# paired difference all_in vs all_out bootstrap
fi=dict(rows); 
print("corr f(all_in), f(all_out):",np.corrcoef(fi["all_in"],fi["all_out"])[0,1])
print("share of own PAs in pooled home sample, median (3 seasons):",None)
