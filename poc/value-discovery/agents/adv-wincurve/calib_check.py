import pandas as pd, numpy as np, json
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
kap=json.load(open('poc/war/results/kappa.json'))['kappa']
p=pd.read_parquet(W+'/player_season.parquet',columns=['season','team','war_seq','rep_pos','rep_pit'])
t=pd.read_parquet(W+'/team_targets.parquet'); t=t[t.season!=2020]
s=p.groupby(['season','team'])[['war_seq','rep_pos','rep_pit']].sum().reset_index()
d=t.merge(s,on=['season','team']); print(len(t),len(d))
d['g']=d.w+d.l; REP=1000/4860
d['waa']=d.war_seq-d.rep_pos-d.rep_pit       # kappa-scaled wins above average
d['pred_asbuilt']=d.g/2+d.war_seq-REP*d.g
d['pred_nokappa']=d.g/2+d.waa/kap+(d.rep_pos+d.rep_pit-REP*d.g)
rng=np.random.default_rng(7)
def sl(x,y,intercept):
    if intercept: return np.polyfit(x,y,1)[0]
    return ((x-x.mean())*(y-y.mean())).sum()/((x-x.mean())**2).sum() if False else (x*y).sum()/(x*x).sum()
def run(df,col,tgt):
    x=(df[col]-df.g/2).values; y=(df[tgt]-df.g/2).values
    s0=(x*y).sum()/(x*x).sum(); s1=np.polyfit(x,y,1)[0]
    bs=[]
    for _ in range(1000):
        i=rng.integers(0,len(x),len(x)); bs.append((x[i]*y[i]).sum()/(x[i]**2).sum())
    return round(s0,3),round(s1,3),np.round(np.percentile(bs,[2.5,97.5]),3)
d['w_real']=d.w
for lab,(a,b) in {'fit 98-14':(1998,2014),'held 15-25':(2015,2025),'15-19':(2015,2019),'21-25':(2021,2025)}.items():
    dd=d[(d.season>=a)&(d.season<=b)]
    print(lab,len(dd),'asbuilt vs real',run(dd,'pred_asbuilt','w_real'),'| nokappa',run(dd,'pred_nokappa','w_real'),'| asbuilt vs w_bsr',run(dd,'pred_asbuilt','w_bsr'))
    print('   spread sd pred as built',np.std(dd.pred_asbuilt-dd.g/2).round(2),'sd real',np.std(dd.w-dd.g/2).round(2),'sd bsr',np.std(dd.w_bsr-dd.g/2).round(2),'sd pyth',np.std(dd.w_pyth-dd.g/2).round(2))
    print('   mean rep excess',(dd.rep_pos+dd.rep_pit-REP*dd.g).mean().round(3),'sd',(dd.rep_pos+dd.rep_pit-REP*dd.g).std().round(3))
# top bin gap held-out
dd=d[d.season>=2015].copy(); dd['px']=dd.pred_asbuilt-dd.g/2; dd['rx']=dd.w-dd.g/2
dd['bin']=pd.qcut(dd.px,10,labels=False)
gb=dd.groupby('bin')[['px','rx']].mean(); print(gb.round(2)); 
