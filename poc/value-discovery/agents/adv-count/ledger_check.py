"""Independent re-derivation of count-ledger identity and portability (written from scratch).
Run from worktree root. Parses Retrosheet pitch strings with my own state machine,
aligns with prior events parquet (dre) only for run values."""
import pandas as pd, numpy as np, sys
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
BALL=set('BIPV'); STRIKE=set('CSMQTKALO'); FOUL=set('FR'); END=set('XYH'); SKIP=set('123+*.>N')
def parse(s):
    """return (balls,strikes) before last pitch, npitch, n_taken?, ok"""
    b=k=0; n=0; last=None
    if not isinstance(s,str): return None
    ch=[c for c in s if c not in SKIP]
    if not ch or any(c=='U' for c in ch): return None
    for i,c in enumerate(ch):
        if i==len(ch)-1: return (b,k,len(ch),c)
        if c in BALL: b+=1
        elif c in STRIKE: k+=1
        elif c in FOUL:
            if k<2:k+=1
        else: return None
    return None
def load(y):
    p=pd.read_csv(f'{W}/retrosheet/{y}plays.zip',usecols=['gid','pitches','pa','gametype','balls','strikes','batter','pitcher','top_bot','date','batteam','pitteam','site','umphome'],low_memory=False)
    d=pd.read_parquet(f'{W}/events/{y}.parquet',columns=['gid','pa','batter','dre','single','double','triple','hr','walk','iw','hbp','k','roe','gdp','bip','f2'])
    p=p[p.gametype=='regular'].reset_index(drop=True)
    assert len(p)==len(d) and (p.gid.values==d.gid.values).all() and (p.batter.values==d.batter.values).all()
    for c in ['dre','single','double','triple','hr','walk','iw','hbp','k','roe','gdp','bip','f2']: p[c]=d[c].values
    p['site']=p.site
    return p
def build(y):
    p=load(y); p=p[(p.pa==1)&(p.iw==0)].copy()
    r=[parse(s) for s in p.pitches.values]
    ok=np.array([x is not None for x in r])
    p=p[ok].copy(); r=[x for x in r if x is not None]
    p['b']=[x[0] for x in r]; p['s']=[x[1] for x in r]; p['n']=[x[2] for x in r]; p['lastc']=[x[3] for x in r]
    # count check vs retrosheet balls/strikes (pre-last)
    p['cnt_ok']=(p.b==p.balls)&(p.s==p.strikes)
    cls=np.select([p.hr==1,p.triple==1,p.double==1,p.single==1,p.walk==1,p.hbp==1,p.k==1,p.roe==1],[4,3,2,1,5,6,7,8],0)
    p['cls']=cls
    # linear weight: class mean of dre (my own)
    lw=p.groupby('cls').dre.transform('mean'); p['lw']=lw
    # count values: mean lw of PAs passing through each count -- reconstruct each PA's visited counts
    return p
def pa_path(s):
    b=k=0; out=[(0,0)]
    ch=[c for c in s if c not in SKIP]
    for c in ch[:-1]:
        if c in BALL:b+=1
        elif c in STRIKE:k+=1
        elif c in FOUL and k<2:k+=1
        out.append((b,k))
    return out
if __name__=='__main__':
    y=int(sys.argv[1]); p=build(y)
    print(y,'usable PA',len(p),'count mismatch vs retrosheet',(~p.cnt_ok).mean())
    # V(count)
    rows=[]
    for s,lw in zip(p.pitches.values,p.lw.values):
        for (b,k) in pa_path(s): rows.append((b,k,lw))
    v=pd.DataFrame(rows,columns=['b','k','lw']).groupby(['b','k']).lw.mean()
    V=lambda b,k: v.loc[(b,k)]
    # per PA: V(before last)-V(0,0) +lw-V(before last)== lw-V00 : trivial; do a stepwise sum to verify
    tot=0;maxerr=0
    sub=p.sample(20000,random_state=1)
    for s,lw in zip(sub.pitches.values,sub.lw.values):
        path=pa_path(s); steps=sum(V(*path[i+1])-V(*path[i]) for i in range(len(path)-1))+ (lw-V(*path[-1]))
        maxerr=max(maxerr,abs(steps-(lw-V(0,0))))
    print('max telescoping error',maxerr, 'V00',V(0,0),'mean lw',p.lw.mean())
    print(v.unstack())
