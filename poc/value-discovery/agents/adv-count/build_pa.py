"""Build my own per-PA table 1998-2025 (independent of count-ledger/build.py)."""
import pandas as pd, numpy as np, sys
sys.path.insert(0,'poc/value-discovery/agents/adv-count')
from ledger_check import *
out=[]
for y in range(1998,2026):
    p=build(y)
    # visited counts => V
    rows=[]
    paths=[pa_path(s) for s in p.pitches.values]
    lw=p.lw.values
    acc={}
    for path,l in zip(paths,lw):
        for bk in set(path) if False else path:
            a=acc.setdefault(bk,[0.0,0]); a[0]+=l; a[1]+=1
    V={k:a[0]/a[1] for k,a in acc.items()}
    p['Vpre']=[V[(b,s)] for b,s in zip(p.b,p.s)]
    p['battle']=p.Vpre-V[(0,0)]; p['last']=p.lw-p.Vpre
    p['year']=y
    ch=[[c for c in s if c not in SKIP] for s in p.pitches.values]
    p['fp']=[c[0] if len(c)>0 else '' for c in ch]
    keep=['gid','date','batter','pitcher','batteam','pitteam','umphome','f2','year','b','s','n','cnt_ok','lw','battle','last','fp','k','walk','hbp','dre','top_bot']
    q=p.assign(year=y)[keep].copy(); q['date']=q.date.astype(str); q['umphome']=q.umphome.astype(str); q['f2']=q.f2.astype(str); out.append(q)
    print(y,len(p),flush=True)
pd.concat(out).drop(columns=['pitches']).to_parquet('poc/value-discovery/agents/adv-count/scratch/pa_all.parquet')
