import pandas as pd, numpy as np
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
kap=0.9299
t=pd.read_parquet('poc/value-discovery/agents/adv-wincurve/scratch/innings.parquet')
p=pd.read_parquet(W+'/player_season.parquet',columns=['season','team','war_seq','rep_pos','rep_pit'])
s=p.groupby(['season','team'])[['war_seq','rep_pos','rep_pit']].sum().reset_index()
tt=pd.read_parquet(W+'/team_targets.parquet'); tt=tt[tt.season!=2020]
d=tt.merge(s,on=['season','team']).merge(t[['season','team','diff_hi','r_hi']],on=['season','team'])
d['g']=d.w+d.l
lgR=d.groupby('season').rs.sum()/d.groupby('season').g.sum(); RPG=2*lgR
d['rpw']=d.season.map(2*RPG/RPG**0.287)
d['C']=(d.war_seq-d.rep_pos-d.rep_pit)/kap*d.rpw
d['wd']=d.w-d.g/2
tr=d[d.season<=2014]; te=d[d.season>=2015]
b=(tr.wd*tr.diff_hi).sum()/(tr.wd**2).sum(); print('b (mine)',round(b,3),'(theirs 0.895)')
def slope(x,y): return (x*y).sum()/(x*x).sum()
def conv(df,lvl=1.0): return lvl*df.C/(df.rpw+df.r_hi*b)
# K3 with per-game replacement (rep excess = 0)
for lab,df in (('train',tr),('held',te)):
    print(lab,'K3 slope real on pred',round(slope(conv(df),df.wd),3))
for tgt in ('w_bsr','w_pyth','w_third'):
    y=tr[tgt]-tr.g/2
    lvl=slope(conv(tr),y)
    pred=conv(te,lvl)
    rng=np.random.default_rng(3); n=len(te); bs=[]
    for _ in range(1000):
        i=rng.integers(0,n,n); bs.append(slope(pred.values[i],te.wd.values[i]))
    print(f'level fitted on {tgt} <=2014: lvl={lvl:.4f} held slope real-on-pred={slope(pred,te.wd):.3f} CI {np.round(np.percentile(bs,[2.5,97.5]),3)}; 98-14 slope {slope(conv(tr,lvl),tr.wd):.3f}')
# level fitted to REAL wins <=2014 (K7)
lvl=slope(conv(tr),tr.wd); print('K7 level',round(lvl,4),'held slope',round(slope(conv(te,lvl),te.wd),3))
# sensitivity: held-out slope by sub-window for K9-like (bsr-fitted)
lvl=slope(conv(tr),tr.w_bsr-tr.g/2)
for a,bb in ((2015,2019),(2021,2025),(2015,2025)):
    x=te[(te.season>=a)&(te.season<=bb)]; print(a,bb,round(slope(conv(x,lvl),x.wd),3))
# decomposition: BaseRuns spread vs real spread
for lab,df in (('train',tr),('held',te)):
    print(lab,'slope real wins on w_bsr',round(slope(df.w_bsr-df.g/2,df.wd),3),'| real on w_pyth',round(slope(df.w_pyth-df.g/2,df.wd),3))
