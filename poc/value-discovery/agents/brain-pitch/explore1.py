# Small feasibility checks on Retrosheet pitch strings (2015-2019). Seeded; <2 min.
import pandas as pd,numpy as np,zipfile,re
np.random.seed(1)
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/'
fr=[]
for y in range(2015,2020):
    z=zipfile.ZipFile(W+f'retrosheet/{y}plays.zip')
    d=pd.read_csv(z.open(z.namelist()[0]),usecols=['gid','pitches','pitcher','batter','event','br1_pre','br2_pre','br3_pre','outs_pre','gametype','pa','batteam','pitteam'],low_memory=False)
    d['y']=y;fr.append(d)
d=pd.concat(fr);d=d[d.gametype=='regular'] if 'gametype' in d else d
d=d[d.pa==1] if d.pa.dtype!=object else d
ev=pd.concat([pd.read_parquet(W+f'events/{y}.parquet',columns=['gid','re_pre','dre','event_id'] if False else None) for y in [2016]])
print(ev.columns.tolist()[:60])
# 1. runner on 1st and pickoff throws ('1' = throw to first)
d['p']=d.pitches.fillna('')
d['r1']=d.br1_pre.notna()&(d.br1_pre.astype(str)!='')
d['n1']=d.p.str.count('1');d['nB']=d.p.str.count('[BCSFXT]');d['blk']=d.p.str.count(r'\*')
print('PA',len(d),'mean 1B throws/PA r1 on:',d[d.r1].n1.mean(),'off:',d[~d.r1].n1.mean())
# 2. first-pitch strike rate by pitcher, split-half reliability (odd/even games)
def first(s):
    m=re.search('[BCSFXTLMVHPOQK]',re.sub(r'[^BCSFXTLMVHPO]','',s)) ;
    s2=re.sub(r'[^BCSFXTLMVHPO]','',s); return (np.nan if not s2 else float(s2[0] in 'CSFXLMTH'))
d['fps']=d.p.map(first)
d['half']=d.groupby('pitcher').gid.transform(lambda g: g.map(hash)%2) if False else (pd.factorize(d.gid)[0]%2)
g=d.dropna(subset=['fps']).groupby(['y','pitcher','half']).fps.agg(['mean','size']).unstack()
g=g[(g['size']>=100).all(axis=1)]
print('pitcher-seasons',len(g),'split-half r first-pitch strike',np.corrcoef(g['mean'][0],g['mean'][1])[0,1])
d['pitch_n']=d.p.str.count('[BCSFXTLMVHPO]')
print(d.pitch_n.describe())
