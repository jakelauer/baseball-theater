# Independent re-derivation of zone-model headline numbers. Own code: binned-smoothed zone map (cross-fit by game),
# ridge logistic effects by block-Newton backfitting, odd/even-day reliability, variance decomposition, year-to-year.
import pandas as pd, numpy as np, json, sys
from scipy.ndimage import gaussian_filter
rng=np.random.default_rng(11)
def zone_map(d, nfold=5):
    gp=d.game_pk.unique(); f=pd.Series(rng.integers(0,nfold,len(gp)),index=gp); fold=d.game_pk.map(f).values
    xb=np.clip(((d.plate_x.values+2.5)/0.1).astype(int),0,49); zb=np.clip(((d.zn.values+0.7)/0.05).astype(int),0,59)
    st=(d.stand.values=='R').astype(int); y=d.y.values
    base=np.zeros(len(d))
    for k in range(nfold):
        tr=fold!=k
        for s in (0,1):
            m=tr&(st==s); S=np.zeros((50,60)); N=np.zeros((50,60))
            np.add.at(S,(xb[m],zb[m]),y[m]); np.add.at(N,(xb[m],zb[m]),1)
            Ss=gaussian_filter(S,1.2); Ns=gaussian_filter(N,1.2)
            rate=(Ss+0.31*2)/(Ns+2)
            te=(fold==k)&(st==s); base[te]=rate[xb[te],zb[te]]
    base=np.clip(base,0.005,0.995)
    lg=np.log(base/(1-base))
    # count shift: one logit intercept per count, fitted by Newton on all (outcome-informed but only 12 numbers, same for everyone)
    cnt=(d.balls.values*3+d.strikes.values); sh=np.zeros(12)
    for c in range(12):
        m=cnt==c
        if m.sum()==0: continue
        a=0.
        for _ in range(8):
            p=1/(1+np.exp(-(lg[m]+a))); a+=(y[m]-p).sum()/(p*(1-p)).sum()
        sh[c]=a
    return lg+sh[cnt], cnt
def price(d,cnt):
    pr=np.zeros(12)
    for c in range(12):
        m=cnt==c; b=d.delta_run_exp.values[m&(d.y.values==0)]; s=d.delta_run_exp.values[m&(d.y.values==1)]
        pr[c]=np.nanmean(b)-np.nanmean(s)
    return pr
def effects(lg0,y,groups,lams,iters=25):
    n=len(y); eff={k:np.zeros(g.max()+1) for k,g in groups.items()}
    tot=np.zeros(n)
    for _ in range(iters):
        for k,g in groups.items():
            p=1/(1+np.exp(-(lg0+tot))); w=p*(1-p)
            num=np.bincount(g,y-p,minlength=len(eff[k]))-0  # gradient (no ridge on current)
            # Newton step on ridge objective
            num=np.bincount(g,y-p,minlength=len(eff[k]))-lams[k]*eff[k]
            den=np.bincount(g,w,minlength=len(eff[k]))+lams[k]
            step=num/den; eff[k]=eff[k]+step
            tot+=step[g]
    return eff
def codes(s): return pd.factorize(s)[0]
def run(season, lams=dict(c=90,u=90,p=30,b=10)):
    d=pd.read_parquet(f'scratch/taken_{season}.parquet')
    gi=pd.read_parquet('/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet/2025plays.zip') if False else None
    lg0,cnt=zone_map(d); pr=price(d,cnt); y=d.y.values
    d['lg0']=lg0; d['cnt']=cnt; d['price']=pr[cnt]
    return d,pr
if __name__=='__main__':
    for s in (2025,2024):
        d,pr=run(s); print(s,'count prices',np.round(pr,3)); d.to_parquet(f'scratch/mapped_{s}.parquet')
        p0=1/(1+np.exp(-d.lg0)); print(' mean exp',p0.mean(),'actual',d.y.mean(),'dev',-np.mean(d.y*np.log(p0)+(1-d.y)*np.log(1-p0)))
