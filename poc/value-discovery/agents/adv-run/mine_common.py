import glob, numpy as np, pandas as pd, pathlib
W=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
S=pathlib.Path(__file__).resolve().parent/"scratch"
YEARS=[y for y in range(2016,2026)]
def reg():
    fs=sorted(glob.glob(str(W/"register"/"people-*.csv")))
    r=pd.concat([pd.read_csv(f,usecols=["key_retro","key_mlbam"],dtype=str) for f in fs]).dropna()
    r=r.drop_duplicates("key_retro"); r["m"]=r.key_mlbam.astype(float).astype(int); return r
def speed(minruns=10):
    R=reg(); rows=[]
    for y in YEARS:
        x=pd.read_csv(W/"savant"/f"sprint_{y}.csv",encoding="utf-8-sig")
        x=x[pd.to_numeric(x.competitive_runs,errors="coerce")>=minruns]
        rows.append(pd.DataFrame({"m":x.player_id.astype(int),"season":y,"spd":pd.to_numeric(x.sprint_speed,errors="coerce")}))
    s=pd.concat(rows).dropna(); 
    nj=len(s); s=s.merge(R[["key_retro","m"]],on="m",how="left")
    print("sprint rows",nj,"matched to retro id",s.key_retro.notna().mean())
    return s.dropna(subset=["key_retro"]).rename(columns={"key_retro":"pid"}).drop_duplicates(["pid","season"]).set_index(["pid","season"]).spd
def load(years=YEARS):
    ds=[]
    for y in years:
        d=pd.read_parquet(S/f"p_{y}.parquet"); ds.append(d)
    d=pd.concat(ds,ignore_index=True)
    re=d.groupby(["season","st"]).rtg.mean()
    d["re_pre"]=re.reindex(pd.MultiIndex.from_arrays([d.season,d.st])).to_numpy()
    d["re_post"]=np.where(d.st_post<0,0.0,re.reindex(pd.MultiIndex.from_arrays([d.season,d.st_post.clip(lower=0)])).to_numpy())
    d["dre"]=d.runs+d.re_post-d.re_pre
    d["nerr"]=d[[f"e{i}" for i in range(1,10)]].sum(axis=1)
    return d
