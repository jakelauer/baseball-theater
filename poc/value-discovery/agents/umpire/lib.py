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

def load_pa(cols=None):
    """PA table (regular season). Strings become int codes (columns ending _c) to keep memory small; names kept in .attrs."""
    pa=pd.read_parquet(f'{SC}/pa.parquet',columns=cols)
    for c in ['gid','umphome','batter','pitcher','site','batteam','pitteam']:
        if c in pa:
            f,u=pd.factorize(pa[c]); pa[c+'_c']=f.astype(np.int32); pa.attrs[c]=np.asarray(u,dtype=object); del pa[c]
    return pa

def add_half(pa):
    """game ordinal within umpire-season (by date, gid) -> odd/even half (pre-declared split)"""
    g=pa[['gid_c','date','umphome_c','season']].drop_duplicates('gid_c').sort_values(['umphome_c','season','date','gid_c'])
    g['ord']=g.groupby(['umphome_c','season']).cumcount(); g['half']=(g['ord']%2).astype(np.int8)
    m=pd.Series(g.half.values,index=g.gid_c.values); o=pd.Series(g['ord'].values,index=g.gid_c.values)
    pa['half']=m.reindex(pa.gid_c.values).values; pa['ord']=o.reindex(pa.gid_c.values).values
    return pa

def als(y, factors, lams, w=None, iters=25, tol=1e-6):
    """Ridge additive model y = mu + sum_f theta_f[idx_f], each theta_f shrunk to 0 with penalty lam_f (in weight units).
    Memory-lean (float32 running fit). Returns mu, thetas, fitted."""
    n=len(y); y=np.asarray(y,np.float32); w=None if w is None else np.asarray(w,np.float32)
    mu=np.float32(np.average(y,weights=w)); thetas=[np.zeros(c.max()+1,np.float32) for c in factors]
    sw=[(np.bincount(c,minlength=len(t)) if w is None else np.bincount(c,weights=w,minlength=len(t))).astype(np.float64) for c,t in zip(factors,thetas)]
    tot=np.full(n,mu,np.float32); prev=None
    for it in range(iters):
        for k,(c,t) in enumerate(zip(factors,thetas)):
            r=y-tot; r+=t[c]
            num=np.bincount(c,weights=(r if w is None else r*w),minlength=len(t))
            nt=(num/(sw[k]+lams[k])).astype(np.float32)
            tot+=nt[c]-t[c]; t[:]=nt; del r
        d=np.float32(np.average(y-tot,weights=w)); mu+=d; tot+=d
        sse=float(np.average((y-tot)**2,weights=w))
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
    ucl=pd.factorize(np.asarray(cl))[0]; groups=[np.where(ucl==g)[0] for g in range(ucl.max()+1)]
    bs=[]
    for b in range(B):
        pick=r.integers(0,len(groups),len(groups)); ix=np.concatenate([groups[g] for g in pick]); bs.append(st(ix))
    bs=np.array(bs)
    return dict(r=est[0],r_lo=np.percentile(bs[:,0],2.5),r_hi=np.percentile(bs[:,0],97.5),slope=est[1],s_lo=np.percentile(bs[:,1],2.5),s_hi=np.percentile(bs[:,1],97.5),n=len(x))
