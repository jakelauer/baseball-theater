"""Independent build: one row per plate appearance that STARTS with a runner on 1st and 2nd empty (2016-2025, no 2020).
Written from Retrosheet columns only (does not use the target's code or scratch files)."""
import zipfile, glob, numpy as np, pandas as pd
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
OUT="poc/value-discovery/agents/adv-xbases/scratch"
C=["gid","inning","top_bot","batteam","pitteam","site","score_v","score_h","batter","pitcher","lp","bathand","pithand","pa","wp","pb","bk","sb2","cs2","pko1","e1","e2","e3","e4","e5","e6","e7","e8","e9",
   "outs_pre","br1_pre","br2_pre","br3_pre","f2","gametype","event","single","double","triple","hr","walk","k","hbp","iw"]
reg=pd.concat([pd.read_csv(f,usecols=["key_mlbam","key_retro"],low_memory=False) for f in sorted(glob.glob(f"{W}/register/people-*.csv"))]).dropna()
reg=reg.drop_duplicates("key_retro"); m2r=dict(zip(reg.key_mlbam.astype(int),reg.key_retro))
sp=[]
for y in range(2016,2026):
    s=pd.read_csv(f"{W}/savant/sprint_{y}.csv",encoding="utf-8-sig")
    s["retro"]=s.player_id.map(m2r); s["season"]=y; s["sprint"]=pd.to_numeric(s.sprint_speed,errors="coerce"); sp.append(s[["retro","season","sprint","competitive_runs"]])
sp=pd.concat(sp); sp.to_parquet(f"{OUT}/sp.parquet")
print("sprint rows",len(sp),"unmatched ids",sp.retro.isna().sum())
rows=[]
for y in range(2016,2026):
    if y==2020: continue
    d=pd.read_csv(zipfile.ZipFile(f"{W}/retrosheet/{y}plays.zip").open(f"{y}plays.csv"),usecols=C,encoding="latin-1",low_memory=False)
    d=d[d.gametype=="regular"].reset_index(drop=True)
    newpa=(d.gid!=d.gid.shift())|(d.inning!=d.inning.shift())|(d.top_bot!=d.top_bot.shift())|(d.pa.shift(fill_value=1)==1)
    d["paid"]=newpa.cumsum()
    d["err"]=(d[[f"e{i}" for i in range(1,10)]].sum(axis=1)>0).astype(int)
    d["wpb"]=d.wp+d.pb
    d["att"]=((d.sb2+d.cs2+d.pko1)>0).astype(int)
    d["err_np"]=d.err*(1-d.pa); d["err_pa"]=d.err*d.pa
    d["bk"]=d.bk.fillna(0)
    g=d.groupby("paid")
    first=g.head(1).set_index("paid"); last=d[d.pa==1].set_index("paid")
    agg=g[["wpb","bk","err_np","err_pa","att"]].sum()
    a=last[["batter","pitcher","lp","bathand","pithand","site","batteam","pitcher","f2","single","double","triple","hr","walk","k","hbp","iw"]].copy()
    a=a.loc[:,~a.columns.duplicated()]
    f=first.loc[a.index,["br1_pre","br2_pre","br3_pre","outs_pre","inning","score_v","score_h","top_bot","pitcher","f2"]]
    a["runner"]=f.br1_pre; a["b2"]=f.br2_pre.notna(); a["b3"]=f.br3_pre.notna(); a["outs"]=f.outs_pre; a["inning"]=f.inning
    a["lead"]=np.where(f.top_bot==0,f.score_v-f.score_h,f.score_h-f.score_v)
    a=a.join(agg); a["season"]=y
    a=a[a.runner.notna()&~a.b2&(a.iw==0)]
    rows.append(a.drop(columns=["iw"]))
    print(y,len(a),flush=True)
pd.concat(rows,ignore_index=True).to_parquet(f"{OUT}/pa.parquet")
