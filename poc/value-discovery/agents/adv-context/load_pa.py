import zipfile, pandas as pd, numpy as np
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet/"
cols=["gid","batteam","pitteam","batter","pitcher","pa","iw","single","double","triple","hr","walk","hbp","k","roe","gametype","vis_home","site"]
out=[]
for y in range(2013,2026):
    z=zipfile.ZipFile(W+f"{y}plays.zip")
    d=pd.read_csv(z.open(z.namelist()[0]),usecols=cols)
    d=d[(d.gametype=="regular")&(d.pa==1)&(d.iw!=1)].copy()
    v=(-0.27+0.74*d.single+1.04*d.double+1.31*d.triple+1.67*d.hr+0.58*d.walk+0.61*d.hbp-0.02*d.k+0.72*d.roe)  # linear weights vs the generic out (out=-.27)
    d["val"]=v.astype("float32"); d["cls"]=np.select([d.single==1,d.double==1,d.triple==1,d.hr==1,(d.walk==1)|(d.hbp==1),d.k==1,d.roe==1],[1,2,3,4,5,6,7],0).astype("int8"); d["season"]=y
    d["home"]=(d.vis_home==1)
    d["hometeam"]=d.gid.str[:3]; d["awayteam"]=np.where(d.home,d.pitteam,d.batteam)
    out.append(d[["season","gid","batteam","pitteam","batter","pitcher","val","home","hometeam","awayteam","site","cls"]])
    print(y,len(d),flush=True)
D=pd.concat(out,ignore_index=True)
D["val"]=D.val-D.groupby("season").val.transform("mean")
D.to_parquet("poc/value-discovery/agents/adv-context/scratch/pa.parquet")
