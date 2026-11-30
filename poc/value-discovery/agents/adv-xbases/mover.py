"""Independent mover/stayer test for 'gift events while on base' (count of PAs with a WP/PB/balk/error while he is on a base), and its power.
Unit: a PA that starts with the player on a base is one opportunity. Gift = any WP/PB/BK/error in that PA. 2016-2025 w/o 2020 (pairs 16-17,17-18,18-19,21-22,..)."""
import zipfile, numpy as np, pandas as pd
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"; O="poc/value-discovery/agents/adv-xbases"
C=["gid","inning","top_bot","batteam","pa","wp","pb","bk","e1","e2","e3","e4","e5","e6","e7","e8","e9","br1_pre","br2_pre","br3_pre","gametype"]
R=[]
for y in list(range(2016,2020))+list(range(2021,2026)):
    d=pd.read_csv(zipfile.ZipFile(f"{W}/retrosheet/{y}plays.zip").open(f"{y}plays.csv"),usecols=C,encoding="latin-1",low_memory=False)
    d=d[d.gametype=="regular"].reset_index(drop=True)
    d["paid"]=(((d.gid!=d.gid.shift())|(d.inning!=d.inning.shift())|(d.top_bot!=d.top_bot.shift())|(d.pa.shift(fill_value=1)==1))).cumsum()
    d["gift"]=(((d.wp+d.pb+d.bk.fillna(0))>0)|(d[[f"e{i}" for i in range(1,10)]].sum(axis=1)>0)).astype(int)
    g=d.groupby("paid"); f=g.head(1).set_index("paid"); gi=(g.gift.max()>0).astype(int)
    f["gift"]=gi
    for b in (1,2,3):
        x=f[f[f"br{b}_pre"].notna()]
        R.append(pd.DataFrame({"season":y,"pid":x[f"br{b}_pre"].values,"team":x.batteam.values,"gift":x.gift.values,"paid":x.index.values+y*10**7,"slotb":b}))
    print(y,flush=True)
r=pd.concat(R,ignore_index=True); r.to_parquet(f"{O}/scratch/onbase.parquet")
