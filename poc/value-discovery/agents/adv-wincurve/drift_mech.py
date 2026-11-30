import pandas as pd, numpy as np
from scipy import stats
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
t=pd.read_parquet(W+'/team_targets.parquet'); t=t[t.season!=2020].copy()
t['g']=t.w+t.l; t['wr']=t.w-t.g/2
def pyth(df,m):
    x=m*((df.rs+df.ra)/df.g)**0.287
    return (df.rs**x/(df.rs**x+df.ra**x)*df.g-df.g/2)
# 1) best exponent multiplier by period
grid=np.linspace(0.8,1.2,81)
for lab,(a,b) in {'98-14':(1998,2014),'15-25':(2015,2025),'15-19':(2015,2019),'21-25':(2021,2025)}.items():
    d=t[(t.season>=a)&(t.season<=b)]
    sse=[((d.wr-pyth(d,m))**2).sum() for m in grid]; print(lab,'best exponent mult',round(grid[int(np.argmin(sse))],3))
# 2) slope by quality band
t['wp']=pyth(t,1.0)
for lab,mask in {'mid |wp|<8':t.wp.abs()<8,'tails |wp|>=8':t.wp.abs()>=8}.items():
    for per,(a,b) in {'pre':(1998,2014),'post':(2015,2025)}.items():
        d=t[mask&(t.season>=a)&(t.season<=b)]
        print(lab,per,len(d),'slope',round((d.wp*d.wr).sum()/(d.wp**2).sum(),3),'mean resid',round((d.wr-d.wp).mean(),3))
# 3) quality spread over time
print(t.groupby(t.season>=2015).wp.std())
# 4) per-season run dispersion from events (runs per team-game), correlation with per-season slope, levels and first differences
rows=[]
for y in sorted(t.season.unique()):
    e=pd.read_parquet(W+f'/events/{y}.parquet',columns=['gid','batteam','runs'])
    r=e.groupby(['gid','batteam']).runs.sum()
    rows.append((y,r.var()/r.mean(),r.mean()))
m=pd.DataFrame(rows,columns=['season','disp','rpg']).set_index('season')
sl=t.groupby('season').apply(lambda d:(d.wp*d.wr).sum()/(d.wp**2).sum())
m['slope']=sl
print(m.round(3).T.to_string())
print('levels r(disp,slope)',stats.pearsonr(m.disp,m.slope))
print('first diff r',stats.pearsonr(m.disp.diff().dropna(),m.slope.diff().dropna()))
yr=np.arange(len(m)); 
res=lambda v: v-np.polyval(np.polyfit(yr,v,1),yr)
print('detrended r',stats.pearsonr(res(m.disp.values),res(m.slope.values)))
print('slope vs year trend',stats.linregress(yr,m.slope.values))
print('pre-2015 only: r(disp,slope)',stats.pearsonr(m.disp[m.index<=2014],m.slope[m.index<=2014]))
