# Independent team-game builder from raw Retrosheet plays (regular season only).
import zipfile, pandas as pd, numpy as np, pathlib
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet/"
OUT=pathlib.Path("poc/value-discovery/agents/adv-context/scratch")
rows=[]
for y in range(1998,2026):
    z=zipfile.ZipFile(W+f"{y}plays.zip")
    d=pd.read_csv(z.open(z.namelist()[0]),usecols=["gid","inning","batteam","pitteam","runs","hr","gametype","date","vis_home"])
    d=d[d.gametype=="regular"]
    d["hrruns"]=d.runs*(d.hr==1)   # (runs on HR plays, incl. batter)
    g=d.groupby(["gid","batteam"]).agg(opp=("pitteam","first"),rs=("runs","sum"),mx=("inning","max"),hrr=("hrruns","sum"),home=("vis_home","first")).reset_index()
    # regulation runs
    suf=d.gid.str[-1]
    sched=np.where((y in (2020,2021))&suf.isin(["1","2"]),7,9)
    d["sched"]=sched
    d["r9"]=d.runs*(d.inning<=d.sched)
    r9=d.groupby(["gid","batteam"]).r9.sum().rename("rs9").reset_index()
    sch=d.groupby("gid").sched.first().rename("sched").reset_index()
    g=g.merge(r9,on=["gid","batteam"]).merge(sch,on="gid")
    m=g[["gid","batteam","rs","rs9","mx"]].rename(columns={"batteam":"opp","rs":"ra","rs9":"ra9","mx":"mxo"})
    g=g.merge(m,on=["gid","opp"])
    g["season"]=y; g=g.rename(columns={"batteam":"team"})
    g["ext"]=np.maximum(g.mx,g.mxo)>g.sched
    rows.append(g.drop(columns=["mx","mxo"]))
    print(y,len(g)//2,flush=True)
pd.concat(rows).to_parquet(OUT/"games.parquet")
