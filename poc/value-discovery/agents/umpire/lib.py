"""Shared helpers: loading, ridge ALS, sparse ridge, reliability stats. Plain numpy/scipy/pandas."""
import numpy as np, pandas as pd
SC='poc/value-discovery/agents/umpire/scratch'
OUTD='poc/value-discovery/agents/umpire/out'
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
RNG=np.random.default_rng(20261130)

def codes(*cols):
    """integer codes for the unique combos of the given arrays"""
    df=pd.DataFrame({i:c for i,c in enumerate(cols)})
    return pd.factorize(pd.MultiIndex.from_frame(df))[0].astype(np.int32)

def load_pa():
    pa=pd.read_parquet(f'{SC}/pa.parquet')
    # game ordinal within umpire-season -> odd/even half (pre-declared split)
    g=pa[['gid','date','umphome','season']].drop_duplicates('gid').sort_values(['umphome','season','date','gid'])
    g['ord']=g.groupby(['umphome','season']).cumcount()
    g['half']=(g['ord']%2).astype(np.int8)
    pa=pa.merge(g[['gid','ord','half']],on='gid',how='left')
    return pa

def als(y, factors, lams, w=None, iters=25, tol=1e-7):
    """Ridge additive model y = mu + sum_f theta_f[idx_f], each theta_f shrunk to 0 with penalty lam_f (in weight units).
    factors: list of (int array codes). Returns mu, thetas, fitted."""
    n=len(y); w=np.ones(n) if w is None else w
    mu=np.average(y,weights=w); thetas=[np.zeros(c.max()+1) for c in factors]
    fit=[np.zeros(n) for _ in factors]
    sw=[np.bincount(c,weights=w,minlength=len(t)) for c,t in zip(factors,thetas)]
    prev=None
    for it in range(iters):
        for k,(c,t) in enumerate(zip(factors,thetas)):
            others=mu+sum(fit[j] for j in range(len(factors)) if j!=k)
            r=y-others
            num=np.bincount(c,weights=w*r,minlength=len(t))
            t[:]=num/(sw[k]+lams[k]); fit[k]=t[c]
        tot=mu+sum(fit)
        mu+=np.average(y-tot,weights=w); tot=mu+sum(fit)
        sse=np.sum(w*(y-tot)**2)
        if prev is not None and abs(prev-sse)<tol*sse: break
        prev=sse
    return mu,thetas,tot

def corr_boot(x,y,cl,w=None,B=1000,seed=1):
    """weighted corr and slope(y on x) with cluster bootstrap over cl (e.g. umpire id)."""
    r=np.random.default_rng(seed); x=np.asarray(x,float);y=np.asarray(y,float)
    w=np.ones(len(x)) if w is None else np.asarray(w,float)
    def st(ix):
        xx,yy,ww=x[ix],y[ix],w[ix]
        mx=np.average(xx,weights=ww);my=np.average(yy,weights=ww)
        cxy=np.average((xx-mx)*(yy-my),weights=ww);vx=np.average((xx-mx)**2,weights=ww);vy=np.average((yy-my)**2,weights=ww)
        return cxy/np.sqrt(vx*vy), cxy/vx
    est=st(np.arange(len(x)))
    ucl=pd.factorize(cl)[0]; groups=[np.where(ucl==g)[0] for g in range(ucl.max()+1)]
    bs=[]
    for b in range(B):
        pick=r.integers(0,len(groups),len(groups)); ix=np.concatenate([groups[g] for g in pick]); bs.append(st(ix))
    bs=np.array(bs)
    return dict(r=est[0],r_lo=np.percentile(bs[:,0],2.5),r_hi=np.percentile(bs[:,0],97.5),slope=est[1],s_lo=np.percentile(bs[:,1],2.5),s_hi=np.percentile(bs[:,1],97.5),n=len(x))
