"""adv-run: independent rebuild of play table (own RE24, own speed join). Writes scratch/p_<y>.parquet"""
import zipfile, glob, numpy as np, pandas as pd, pathlib
W=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
S=pathlib.Path(__file__).resolve().parent/"scratch"
cols=["gid","date","inning","top_bot","batter","pitcher","bathand","event","single","double","triple","hr","roe","fc","bunt","sh","sf","ground","fly","line","bip","gdp","othdp","k","walk","hbp",
 "e1","e2","e3","e4","e5","e6","e7","e8","e9","outs_pre","outs_post","br1_pre","br2_pre","br3_pre","br1_post","br2_post","br3_post","run_b","run1","run2","run3","runs","firstf","loc","hittype","f3","f4","f5","f6","f7","f8","f9","f2","gametype","sb2","cs2","sb3","cs3","wp","pb"]
for y in range(2016,2026):
    d=pd.read_csv(zipfile.ZipFile(W/"retrosheet"/f"{y}plays.zip").open(f"{y}plays.csv"),usecols=cols,low_memory=False)
    d=d[d.gametype=="regular"].reset_index(drop=True)
    d["season"]=y
    hi=d.gid+"_"+d.inning.astype(str)+"_"+d.top_bot.astype(str)
    d["hi"]=hi
    cum=d.groupby("hi").runs.cumsum()-d.runs
    tot=d.groupby("hi").runs.transform("sum")
    d["rtg"]=tot-cum     # runs from this play (inclusive) to end of half inning
    d["st"]=d.outs_pre*8+d.br1_pre.notna()*1+d.br2_pre.notna()*2+d.br3_pre.notna()*4
    d["st_post"]=np.where(d.outs_post>=3,-1,d.outs_post*8+d.br1_post.notna()*1+d.br2_post.notna()*2+d.br3_post.notna()*4)
    d.to_parquet(S/f"p_{y}.parquet")
# league RE by state (all seasons pooled 2016-25 ex 2020 is fine; use per-season)
