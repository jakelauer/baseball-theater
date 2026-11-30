"""Probe: weather as an unremoved context. (1) Runs per game vs game temperature within
park-season (Retrosheet gameinfo, 2010-2019). (2) How unevenly is weather spread over
hitter-seasons once park-season is removed (stint timing: April call-ups, September
cups of coffee)? Size = slope x exposure. Exploratory."""
import pandas as pd, numpy as np
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
g=pd.read_csv(f"{W}/retrosheet/gameinfo.zip",usecols=["gid","site","season","temp","vruns","hruns","gametype"],low_memory=False)
g["season"]=pd.to_numeric(g.season,errors="coerce"); g=g[(g.season>=2010)&(g.season<=2019)&(g.gametype=="regular")].copy()
g["temp"]=pd.to_numeric(g.temp,errors="coerce"); g=g[g.temp>0]
g["runs"]=pd.to_numeric(g.vruns)+pd.to_numeric(g.hruns)
g["ps"]=g.site+g.season.astype(int).astype(str)
for c in ["temp","runs"]: g[c+"_d"]=g[c]-g.groupby("ps")[c].transform("mean")
b=np.polyfit(g.temp_d,g.runs_d,1)[0]
rng=np.random.default_rng(3); bs=[np.polyfit(*g.sample(frac=1,replace=True,random_state=int(rng.integers(1e9)))[["temp_d","runs_d"]].values.T,1)[0] for _ in range(100)]
print("games",len(g),"runs per game per degree F within park-season %.4f (95%% %.4f, %.4f)"%(b,*np.percentile(bs,[2.5,97.5])))
# exposure per hitter-season (2015-2019), PA weighted, park-season-demeaned temperature
ex=[]
for y in range(2015,2020):
    e=pd.read_parquet(f"{W}/events/{y}.parquet",columns=["gid","batter","pa"]); e=e[e.pa==1]
    e=e.merge(g[["gid","temp_d"]],on="gid")
    s=e.groupby("batter").agg(pa=("pa","size"),t=("temp_d","mean")); ex.append(s[s.pa>=100].assign(y=y))
ex=pd.concat(ex)
# runs per PA per degree ~ runs per game per degree / ~76 PA per game (both teams)
rpa=b/76
ex["runs"]=ex.t*rpa*ex.pa
print("hitter-seasons >=100 PA",len(ex),"SD of mean demeaned temp %.2f F; SD of weather runs %.2f; 99th pct |runs| %.2f"%(ex.t.std(),ex.runs.std(),ex.runs.abs().quantile(.99)))
print("short stints (100-250 PA): SD temp %.2f, SD runs %.2f"%(ex[ex.pa<250].t.std(),ex[ex.pa<250].runs.std()))
