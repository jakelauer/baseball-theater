"""Independent same-pitcher catcher estimator on the battle (own code, own simpler estimator).
catcher effect (season) = sum over PAs he caught of [ -(battle - batter_season_mean) - pitcher_season_mean_resid ]  (within-pitcher contrast)
Only PAs of pitchers who threw >=MINP PA to this catcher and >=MINP to other catchers (same team-season) count."""
import pandas as pd, numpy as np
rng=np.random.default_rng(11)
P=pd.read_parquet('poc/value-discovery/agents/adv-count/scratch/pa_all.parquet',columns=['year','gid','batter','pitcher','pitteam','f2','battle','date','cnt_ok','lw'])
P=P[P.cnt_ok&(P.year!=2020)&(P.f2!='None')&(P.f2!='nan')].copy()
P['y']=-P.battle          # defence's gain
P['bm']=P.groupby(['year','batter']).y.transform('mean'); P['r']=P.y-P.bm
MINP=30
def estimate(df,perm=False):
    df=df.copy()
    if perm: df['f2']=df.groupby(['year','pitcher','pitteam']).f2.transform(lambda s: rng.permutation(s.values))
    g=df.groupby(['year','pitteam','pitcher','f2']).r.agg(['sum','size']).reset_index()
    tot=g.groupby(['year','pitteam','pitcher'])[['sum','size']].transform('sum')
    g['oth_n']=tot['size']-g['size']; g['oth_sum']=tot['sum']-g['sum']
    g=g[(g['size']>=MINP)&(g.oth_n>=MINP)]
    g['eff']=g['sum']-g['size']*(g.oth_sum/g.oth_n)       # runs-ish vs same pitcher with others
    # weight to avoid double use: effect per PA with harmonic weight
    g['w']=1/(1/g['size']+1/g.oth_n)
    g['ew']=g.eff/g['size']*g.w
    return g
def season_catcher(g):
    c=g.groupby(['year','f2']).agg(ew=('ew','sum'),w=('w','sum')).reset_index(); c['rate']=c.ew/c.w; return c
def run(df,tag,perm=False):
    df=df.copy(); df['gs']=df.groupby(['year','f2']).gid.transform(lambda s: pd.factorize(s,sort=True)[0]); df['h']=df.gs%2
    out=[]
    for h in (0,1):
        c=season_catcher(estimate(df[df.h==h],perm)); c['h']=h; out.append(c)
    c=pd.concat(out).pivot_table(index=['year','f2'],columns='h',values=['rate','w']).dropna()
    c=c[(c[('w',0)]>=300)&(c[('w',1)]>=300)]
    r=np.corrcoef(c[('rate',0)],c[('rate',1)])[0,1]
    print(tag,'split-half r',round(r,3),'n catcher-seasons',len(c))
    return c
for era,(lo,hi) in {'fit':(1998,2014),'test':(2015,2025)}.items():
    E=P[(P.year>=lo)&(P.year<=hi)]
    run(E,f'{era} real'); run(E,f'{era} PERMUTED catchers within pitcher-season',perm=True)
# year to year, movers
full=season_catcher(estimate(P)); full=full[full.w>=500]
tm=P.groupby(['year','f2']).pitteam.agg(lambda s:s.mode().iat[0]).rename('team'); nt=P.groupby(['year','f2']).pitteam.nunique().rename('nt')
full=full.join(tm,on=['year','f2']).join(nt,on=['year','f2'])
A=full.copy(); B=full.copy(); B['year']-=1
Y=A.merge(B,on=['year','f2'],suffixes=('','_n')); Y=Y[(Y.year!=2019)]
Y['mover']=(Y.nt==1)&(Y.nt_n==1)&(Y.team!=Y.team_n); Y['stay']=(Y.nt==1)&(Y.nt_n==1)&(Y.team==Y.team_n)
def br(a,b,B=1000):
    n=len(a); r=np.corrcoef(a,b)[0,1]; bs=[np.corrcoef(a[i],b[i])[0,1] for i in (rng.integers(0,n,n) for _ in range(B))]; return round(r,2),np.round(np.percentile(bs,[2.5,97.5]),2)
for era,(lo,hi) in {'fit':(1998,2014),'test':(2015,2025),'all':(1998,2025)}.items():
    E=Y[(Y.year>=lo)&(Y.year<=hi)]
    for nm in ['stay','mover']:
        s=E[E[nm]]; print(era,nm,len(s),br(s.rate.values,s.rate_n.values))
