import pandas as pd, numpy as np, zipfile
K='poc/value-discovery/agents/known-stories/scratch/pergame_2015_2025.parquet'
d=pd.read_parquet(K,columns=['season','gid','player','pa_np','outs','waa_pos','waa_pit'])
d=d[d.season!=2020]
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
with zipfile.ZipFile(W+'/retrosheet/gameinfo.zip') as z:
    g=pd.read_csv(z.open('gameinfo.csv'),usecols=['gid','date','number','gametype','season','vruns'],low_memory=False,encoding='latin-1')
g=g[(g.gametype=='regular')&g.vruns.notna()&g.season.isin(d.season.unique())].sort_values(['date','number','gid'])
g['pos']=g.groupby('season').cumcount(); g['n']=g.groupby('season').gid.transform('size'); g['h']=(g.pos>=g.n/2).astype(int)
d=d.merge(g[['gid','h']],on='gid')
t=d.groupby(['season','player','h'])[['pa_np','outs','waa_pos','waa_pit']].sum().unstack('h').fillna(0)
t.columns=[f'{a}{b}' for a,b in t.columns]
H=t[(t.pa_np0>=150)&(t.pa_np1>=150)]
r0=H.waa_pos0/H.pa_np0*650; r1=H.waa_pos1/H.pa_np1*650
print('hitters n',len(H),'sd swing',round((r1-r0).std(),2),'mean abs',round((r1-r0).abs().mean(),2),'corr',round(np.corrcoef(r0,r1)[0,1],3),'mean',round((r1-r0).mean(),2))
P=t[(t.outs0>=150)&(t.outs1>=150)]
q0=P.waa_pit0/P.outs0*540; q1=P.waa_pit1/P.outs1*540
print('pitchers n',len(P),'sd swing',round((q1-q0).std(),2),'corr',round(np.corrcoef(q0,q1)[0,1],3))
# random splits by game, equal chunk: sd of diff
rng=np.random.default_rng(99); sds=[]; cs=[]
gm=g[['gid','season']]
for _ in range(5):
    h=gm.groupby('season').gid.transform(lambda s: pd.Series(rng.permutation(len(s))%2,index=s.index)).astype(int)
    m=pd.Series(h.values,index=gm.gid)
    x=d.drop(columns='h').assign(h=d.gid.map(m)).groupby(['season','player','h'])[['pa_np','waa_pos']].sum().unstack('h').fillna(0)
    x.columns=[f'{a}{b}' for a,b in x.columns]
    x=x.loc[H.index.intersection(x.index)]
    a=x.waa_pos0/x.pa_np0.replace(0,np.nan)*650; b=x.waa_pos1/x.pa_np1.replace(0,np.nan)*650
    ok=a.notna()&b.notna(); sds.append((b-a)[ok].std()); cs.append(np.corrcoef(a[ok],b[ok])[0,1])
print('random split sd',np.round(np.mean(sds),2),'corr',np.round(np.mean(cs),3))
# Spearman-Brown: the full-season reliability implied by half-half r=0.33
r=np.corrcoef(r0,r1)[0,1]; print('spearman-brown full-season reliability',round(2*r/(1+r),3))
