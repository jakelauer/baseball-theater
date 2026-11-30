import pandas as pd, numpy as np
rng=np.random.default_rng(7)
P=pd.read_parquet('poc/value-discovery/agents/adv-count/scratch/pa_all.parquet')
P=P[P.cnt_ok & (P.year!=2020)].copy()
P['kk']=(P.k==1).astype(float); P['bb']=(P.walk==1).astype(float)
P['fpsw']=P.fp.isin(list('SFMQTRLO X Y'.replace(' ',''))).astype(float)   # swung or put in play at first pitch
P['two']=0
def agg(df,key):
    g=df.groupby(key)
    return g.agg(n=('lw','size'),lw=('lw','mean'),battle=('battle','mean'),last=('last','mean'),k=('kk','mean'),bb=('bb','mean'),fps=('fpsw','mean'),team=('batteam' if key[0]=='batter' else 'pitteam','first'),nt=('batteam' if key[0]=='batter' else 'pitteam','nunique'))
def boot_r(a,b,B=1000):
    n=len(a); r=np.corrcoef(a,b)[0,1]; bs=[]
    for _ in range(B):
        i=rng.integers(0,n,n); bs.append(np.corrcoef(a[i],b[i])[0,1])
    return r,np.percentile(bs,[2.5,97.5])
for role,key in [('hit','batter'),('pit','pitcher')]:
    S=agg(P,[key,'year']).reset_index(); S=S[S.n>=300]
    # all pairs consecutive years
    T=S.copy(); T['year']=T.year-1
    M=S.merge(T,on=[key,'year'],suffixes=('','_n'))
    M=M[~M.year.isin([2019,2020])]       # avoid 2020 gap
    M['mover']=(M.nt==1)&(M.nt_n==1)&(M.team!=M.team_n); M['stay']=(M.nt==1)&(M.nt_n==1)&(M.team==M.team_n)
    for era,(lo,hi) in {'fit':(1998,2014),'test':(2015,2025)}.items():
        E=M[(M.year>=lo)&(M.year<=hi)]
        for nm,sub in [('stay',E[E.stay]),('mover',E[E.mover])]:
            out=[f'{role} {era} {nm} n={len(sub)}']
            for st in ['battle','last','lw','k','bb','fps']:
                r,ci=boot_r(sub[st].values,sub[st+'_n'].values,400); out.append(f'{st} {r:.2f}({ci[0]:.2f},{ci[1]:.2f})')
            # K-BB combo
            kb=(sub.k-sub.bb).values; kbn=(sub.k_n-sub.bb_n).values
            out.append(f'k-bb {np.corrcoef(kb,kbn)[0,1]:.2f}')
            print(' | '.join(out))
    # how much of battle is explained by k,bb,fps within season-level
    X=np.c_[np.ones(len(S)),S.k,S.bb,S.fps]; beta=np.linalg.lstsq(X,S.battle,rcond=None)[0]
    res=S.battle-X@beta; print(role,'R2 of player-season battle on K,BB,first-pitch-swing:',1-res.var()/S.battle.var())
    # incremental: predict next-year lw using k,bb vs +battle, fit<=2014 pairs, test>=2015 , all and movers
    for nm,lab in [('all',lambda d:d.stay|d.mover|True),('movers',lambda d:d.mover)]:
        pass
    fit=M[(M.year<=2013)]; test=M[(M.year>=2015)]
    def design(d,cols): return np.c_[np.ones(len(d))]  if not cols else np.c_[np.ones(len(d)),d[cols].values]
    for cols in [[],['lw'],['k','bb'],['k','bb','fps'],['battle','last'],['k','bb','battle'],['k','bb','fps','battle'],['k','bb','fps','battle','last']]:
        w=np.sqrt(fit.n_n.values); b=np.linalg.lstsq(design(fit,cols)*w[:,None],fit.lw_n.values*w,rcond=None)[0]
        def err(d): 
            pr=design(d,cols)@b; return (np.sqrt(np.average((pr-d.lw_n.values)**2,weights=d.n_n.values)))*np.sqrt(600)*np.sqrt(1)  # runs per 600 PA-ish scale (rmse*sqrt(600) not used for comparisons)
        mv=test[test.mover]
        print(role,cols,'RMSE x600 all',round(np.sqrt(np.average((design(test,cols)@b-test.lw_n.values)**2,weights=test.n_n.values))*600,3),'movers',round(np.sqrt(np.average((design(mv,cols)@b-mv.lw_n.values)**2,weights=mv.n_n.values))*600,3), 'n',len(test),len(mv))

print('---- extra: nested rivals and residual battle ----')
for role,key in [('hit','batter'),('pit','pitcher')]:
    S=agg(P,[key,'year']).reset_index(); S=S[S.n>=300].copy()
    X=np.c_[np.ones(len(S)),S.k,S.bb,S.fps]; beta=np.linalg.lstsq(X,S.battle,rcond=None)[0]; S['rb']=S.battle-X@beta
    T=S.copy(); T['year']-=1
    M=S.merge(T,on=[key,'year'],suffixes=('','_n')); M=M[~M.year.isin([2019,2020])]
    M['mover']=(M.nt==1)&(M.nt_n==1)&(M.team!=M.team_n); M['stay']=(M.nt==1)&(M.nt_n==1)&(M.team==M.team_n)
    for era,(lo,hi) in {'fit':(1998,2014),'test':(2015,2025)}.items():
        E=M[(M.year>=lo)&(M.year<=hi)]
        for nm in ['stay','mover']:
            s=E[E[nm]]; r,ci=boot_r(s.rb.values,s.rb_n.values,400); print(role,era,nm,len(s),'residual battle (K,BB,fp-swing removed) yty r',round(r,2),np.round(ci,2))
    fit=M[M.year<=2013]; test=M[M.year>=2015]; mv=test[test.mover]
    for cols in [['lw'],['lw','k','bb'],['lw','k','bb','fps'],['battle','last'],['battle','last','k','bb'],['battle','last','k','bb','fps']]:
        d=lambda D: np.c_[np.ones(len(D)),D[cols].values]
        w=np.sqrt(fit.n_n.values); b=np.linalg.lstsq(d(fit)*w[:,None],fit.lw_n.values*w,rcond=None)[0]
        f=lambda D: np.sqrt(np.average((d(D)@b-D.lw_n.values)**2,weights=D.n_n.values))*600
        # bootstrap diff vs ['lw'] on test pairs
        print(role,cols,'RMSE all',round(f(test),3),'movers',round(f(mv),3))
