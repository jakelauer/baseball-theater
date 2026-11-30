"""Independent re-derivation of umpire called-strike effect reliability (own parser)."""
import pandas as pd, numpy as np, zipfile
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
SKIP=set('123+*.>N'); 
from collections import defaultdict
acc=defaultdict(lambda:[0,0])
rows=acc
for y in range(1998,2026):
    p=pd.read_csv(f'{W}/retrosheet/{y}plays.zip',usecols=['gid','pitches','gametype','umphome','batter','pitcher','iw'],low_memory=False)
    p=p[(p.gametype=='regular')&p.pitches.notna()]
    cnt={}  # (b,s,isC) per umpire: tuples
    for gid,u,s,bt,pt in zip(p.gid.values,p.umphome.values,p.pitches.values,p.batter.values,p.pitcher.values):
        b=k=0
        for c in s:
            if c in SKIP: continue
            if c=='B': acc[(y,u,gid,b,k)][0]+=1; b+=1
            elif c=='C': acc[(y,u,gid,b,k)][0]+=1; acc[(y,u,gid,b,k)][1]+=1; k+=1
            elif c in 'IPV': b+=1
            elif c in 'SMQTKALO': k+=1
            elif c in 'FR': k+= (k<2)
            else: break   # X Y H U end
    print(y,len(acc),flush=True)
df=pd.DataFrame([(*k,v[0],v[1]) for k,v in acc.items()],columns=['y','u','gid','b','k','n','c'])
df.to_parquet('poc/value-discovery/agents/adv-count/scratch/taken.parquet')
