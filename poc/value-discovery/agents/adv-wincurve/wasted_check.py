import pandas as pd, numpy as np
from scipy import stats
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
rows=[]
for y in range(1998,2026):
    if y==2020: continue
    e=pd.read_parquet(W+f'/events/{y}.parquet',columns=['gid','date','batteam','pitteam','runs'])
    g=e.groupby(['gid','batteam','pitteam']).runs.sum().reset_index()
    g['date']=g.gid.str[-9:-1] if False else g.gid.str[3:11]
    # opponent runs
    o=g.rename(columns={'batteam':'pitteam','pitteam':'batteam','runs':'opp'})
    g=g.merge(o[['gid','batteam','opp']],on=['gid','batteam'])
    g=g.rename(columns={'batteam':'team'})
    g['season']=y; g['m']=g.runs-g.opp
    # margin-based wasted: runs scored beyond a 4-run winning margin minus the same allowed in losses
    g['wasted']=np.where(g.m>4,g.m-4,0)-np.where(g.m<-4,-g.m-4,0)   # signed (credited minus conceded) as in 'margin' def
    g['wasted']=np.where(g.m>4,g.m-4,0)-np.where(g.m<-4,-g.m-4,0)
    rows.append(g[['season','team','gid','date','m','wasted']])
G=pd.concat(rows)
G['n']=G.groupby(['season','team']).date.rank(method='first')
G['odd']=G.n%2
# excess within half: team wasted per game minus season-wide fitted quadratic on run-diff per game... use linear+cubic of mean margin
def half(h):
    a=G[G.odd==h].groupby(['season','team']).agg(w=('wasted','mean'),m=('m','mean')).reset_index()
    out=[]
    for s,d in a.groupby('season'):
        X=np.c_[np.ones(len(d)),d.m,d.m**3]; c=np.linalg.lstsq(X,d.w,rcond=None)[0]; d=d.copy(); d['ex']=d.w-X@c; out.append(d)
    return pd.concat(out).set_index(['season','team'])
A=half(1).join(half(0),lsuffix='_o',rsuffix='_e')
print('n',len(A),'odd/even r of excess',stats.pearsonr(A.ex_o,A.ex_e))
# demeaned by season is implicit (residual mean 0)
# bootstrap
rng=np.random.default_rng(5); r=[]
v=A[['ex_o','ex_e']].values
for _ in range(1000):
    i=rng.integers(0,len(v),len(v)); r.append(np.corrcoef(v[i,0],v[i,1])[0,1])
print(np.round(np.percentile(r,[2.5,97.5]),3))
# raw (no residualisation) reliability of wasted/game, odd/even
print('raw wasted odd/even r',stats.pearsonr(A.w_o,A.w_e))
# Does odd-game excess predict even-game Pythagorean residual? Need team W - Pyth in even games
G2=G.copy(); G2['win']=(G2.m>0).astype(float)
ev=G2[G2.odd==0].groupby(['season','team']).agg(win=('win','mean'),m=('m','mean'))
# even-game "pythag" proxy: from team run totals in even games
rs=[]
for y in range(1998,2026):
    pass
print('done')
