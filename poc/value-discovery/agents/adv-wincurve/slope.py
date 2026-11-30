# Independent re-derivation: slope of real wins above .500 on PythagenPat wins above .500, by sub-period.
import pandas as pd, numpy as np
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
t=pd.read_parquet(W+'/team_targets.parquet')
t=t[t.season!=2020].copy()
t['g']=t.w+t.l   # ties? use w+l
t['rpg']=(t.rs+t.ra)/t.g
t['x']=t.rpg**0.287
t['pyth']=t.rs**t.x/(t.rs**t.x+t.ra**t.x)
t['wp']=t.pyth*t.g-t.g/2
t['wr']=t.w-t.g/2
rng=np.random.default_rng(1)
def slope(d):
    return (d.wp*d.wr).sum()/(d.wp**2).sum()   # through origin (both centred at .500)
def boot(d,n=2000):
    idx=np.arange(len(d)); v=d[['wp','wr']].values
    s=[]
    for _ in range(n):
        b=v[rng.integers(0,len(v),len(v))]
        s.append((b[:,0]*b[:,1]).sum()/(b[:,0]**2).sum())
    return np.percentile(s,[2.5,97.5])
per={'1998-2014':(1998,2014),'1998-2005':(1998,2005),'2006-2014':(2006,2014),'2010-2014':(2010,2014),'2015-2025':(2015,2025),'2015-2019':(2015,2019),'2021-2025':(2021,2025),'2021-2023':(2021,2023),'2024-2025':(2024,2025),'2015-2018':(2015,2018),'2019-2025x20':(2019,2025)}
for k,(a,b) in per.items():
    d=t[(t.season>=a)&(t.season<=b)]
    print(f"{k:12s} n={len(d):4d} slope={slope(d):.3f} CI={np.round(boot(d),3)}  sd(wr-wp)={np.std(d.wr-d.wp):.2f}")
# per-season slope
print([ (int(s),round(slope(d),2)) for s,d in t.groupby('season')])
# with intercept and with data's w_pyth column
d=t; print('check w_pyth col corr with mine', np.corrcoef(t.w_pyth, t.wp+t.g/2)[0,1], (t.w_pyth-(t.wp+t.g/2)).abs().max())
# block-wise distribution of 5-season-block slopes pre-2015 to see natural variation (3 season windows)
for a in range(1998,2013):
    d=t[(t.season>=a)&(t.season<=a+2)]
    print(a,a+2,round(slope(d),3),end=' | ')
print()
# 1998-2014 vs 2015-25 difference test: bootstrap difference
d1=t[t.season<=2014]; d2=t[t.season>=2015]
diffs=[]
v1=d1[['wp','wr']].values; v2=d2[['wp','wr']].values
for _ in range(2000):
    b1=v1[rng.integers(0,len(v1),len(v1))]; b2=v2[rng.integers(0,len(v2),len(v2))]
    diffs.append((b2[:,0]*b2[:,1]).sum()/(b2[:,0]**2).sum()-(b1[:,0]*b1[:,1]).sum()/(b1[:,0]**2).sum())
print('diff (post-pre)',np.mean(diffs),np.percentile(diffs,[2.5,97.5]))
