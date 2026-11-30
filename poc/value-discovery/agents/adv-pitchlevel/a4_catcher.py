import pandas as pd, numpy as np, json
from a2_zone import effects
rng=np.random.default_rng(5)
LAM=dict(c=90,u=90,p=30,b=10)
def prep(s):
    d=pd.read_parquet(f'scratch/mapped_{s}.parquet').merge(pd.read_parquet(f'scratch/ump_{s}.parquet'),on='game_pk',how='left')
    d['umphome']=d.umphome.fillna('NA'); return d
def fit(d,lams=LAM):
    G=dict(c=pd.factorize(d.fielder_2)[0],u=pd.factorize(d.umphome)[0],p=pd.factorize(d.pitcher)[0],b=pd.factorize(d.batter)[0])
    eff=effects(d.lg0.values,d.y.values,G,lams); return G,eff
def shares(d,G,eff):
    off=sum(eff[k][G[k]] for k in G); p0=1/(1+np.exp(-d.lg0.values)); p1=1/(1+np.exp(-(d.lg0.values+off)))
    sh={}
    for k in G:
        e=eff[k][G[k]]; sh[k]=(p1-p0)*np.where(np.abs(off)>1e-12,e/np.where(off==0,1,off),0)
    return sh,p0,p1
def corr_boot(a,b,B=2000):
    r=np.corrcoef(a,b)[0,1]; n=len(a); bs=[np.corrcoef(a[i],b[i])[0,1] for i in (rng.integers(0,n,n) for _ in range(B))]
    return round(r,3),[round(x,3) for x in np.nanpercentile(bs,[2.5,97.5])]
def season_stats(s):
    d=prep(s); G,eff=fit(d); sh,p0,p1=shares(d,G,eff); pr=d.price.values
    d['cs']=-0  # catcher share in runs saved for defence = prob share * price
    cr=sh['c']*pr; names=d.fielder_2.values
    # centre per catcher effect league-wide to zero per take
    cr=cr-cr.mean()
    t=pd.DataFrame({'c':names,'cr':cr,'raw':(d.y.values-p0)*pr,'pitr':(sh['p']*pr),'umr':sh['u']*pr,'btr':sh['b']*pr}).groupby('c').agg(n=('cr','size'),cr=('cr','sum'),raw=('raw','sum'),pit=('pitr','sum'),um=('umr','sum'),bt=('btr','sum'))
    reg=t[t.n>=4000]; out={'season':s,'takes':len(d),'n_catchers_4000':len(reg),'sd_runs_4000':reg.cr.std(),'sd_per8000':(reg.cr/reg.n*8000).std(),'sd_raw_runs':reg.raw.std()}
    # reliability odd/even day: refit effects within each half (map fixed)
    rel={}
    ra={}
    for lab,mask in (('odd',d.day.values%2==1),('even',d.day.values%2==0)):
        dd=d[mask].reset_index(drop=True); G2,e2=fit(dd); sh2,p02,p12=shares(dd,G2,e2); pr2=dd.price.values
        raw=(dd.y.values-p02)*pr2
        tt=pd.DataFrame({'c':dd.fielder_2.values,'j':sh2['c']*pr2,'raw':raw}).groupby('c').agg(n=('j','size'),j=('j','sum'),raw=('raw','sum'))
        ra[lab]=tt
    m=ra['odd'].join(ra['even'],lsuffix='_o',rsuffix='_e',how='inner'); m=m[(m.n_o>=1000)&(m.n_e>=1000)]
    rel['n']=len(m); rel['joint_rate']=corr_boot((m.j_o/m.n_o).values,(m.j_e/m.n_e).values); rel['raw_rate']=corr_boot((m.raw_o/m.n_o).values,(m.raw_e/m.n_e).values)
    # decomposition via covariance shares on catchers with 2000+ takes
    r2=t[t.n>=2000]; v=r2.raw.var()
    dec={'catcher':np.cov(r2.raw,r2.cr)[0,1]/v,'pitcher':np.cov(r2.raw,r2.pit)[0,1]/v,'umpire':np.cov(r2.raw,r2.um)[0,1]/v,'batter':np.cov(r2.raw,r2.bt)[0,1]/v}
    dec['luck']=1-sum(dec.values()); dec['n']=len(r2)
    dec['corr_raw_joint']=np.corrcoef(r2.raw,r2.cr)[0,1]
    # identity check per pitch: shares sum to p1-p0 (by construction) -> check total effect and league sums
    iden=float(np.abs(sum(sh.values())-(p1-p0)).max())
    return d,t,dict(out,rel=rel,decomp=dec,identity_err=iden,eff_sd={k:float(eff[k].std()) for k in eff})
if __name__=='__main__':
    res={}
    for s in (2025,2024):
        d,t,r=season_stats(s); res[s]=r; t.to_parquet(f'scratch/catcher_{s}.parquet'); print(s,json.dumps(r,default=float,indent=1),flush=True)
    json.dump(res,open('a4_catcher.json','w'),default=float,indent=1)
