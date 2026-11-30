import re
src=open('poc/value-discovery/agents/adv-count/catcher_check.py').read()
head=src[:src.index("for era,(lo,hi) in {'fit'")]
exec(head)
full0=season_catcher(estimate(P))
tm=P.groupby(['year','f2']).pitteam.agg(lambda s:s.mode().iat[0]).rename('team'); nt=P.groupby(['year','f2']).pitteam.nunique().rename('nt')
full0=full0.join(tm,on=['year','f2']).join(nt,on=['year','f2'])
print('distribution of w (effective weight) quantiles',full0.w.quantile([.1,.5,.9]).round(0).tolist())
def br(a,b,B=1000):
    n=len(a); r=np.corrcoef(a,b)[0,1]; bs=[np.corrcoef(a[i],b[i])[0,1] for i in (rng.integers(0,n,n) for _ in range(B))]; return round(r,2),np.round(np.percentile(bs,[2.5,97.5]),2)
for wmin in (300,500,1000,1500):
    full=full0[full0.w>=wmin]; A=full.copy(); B=full.copy(); B['year']-=1
    Y=A.merge(B,on=['year','f2'],suffixes=('','_n')); Y=Y[(Y.year!=2019)]
    Y['mover']=(Y.nt==1)&(Y.nt_n==1)&(Y.team!=Y.team_n); Y['stay']=(Y.nt==1)&(Y.nt_n==1)&(Y.team==Y.team_n)
    for era,(lo,hi) in {'fit':(1998,2014),'test':(2015,2025)}.items():
        E=Y[(Y.year>=lo)&(Y.year<=hi)]
        print('wmin',wmin,era,'stay',len(E[E.stay]),br(E[E.stay].rate.values,E[E.stay].rate_n.values,300),'mover',len(E[E.mover]),br(E[E.mover].rate.values,E[E.mover].rate_n.values,300))
