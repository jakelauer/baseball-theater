import pandas as pd, numpy as np
D='poc/value-discovery/agents/adv-count/scratch/'
rng=np.random.default_rng(5)
U=pd.read_parquet(D+'ump_season.parquet')
# cluster bootstrap over umpires for yty r
A=U[['y','u','effc']]; B=A.copy(); B['y']-=1
Y=A.merge(B,on=['y','u'],suffixes=('','_n')); Y=Y[Y.y!=2019]
g={u:d for u,d in Y.groupby('u')}; us=list(g)
bs=[np.corrcoef(*(lambda s:(s.effc,s.effc_n))(pd.concat([g[u] for u in rng.choice(us,len(us))])))[0,1] for _ in range(400)]
print('yty raw r',round(np.corrcoef(Y.effc,Y.effc_n)[0,1],3),'umpire-cluster 95% CI',np.round(np.percentile(bs,[2.5,97.5]),3),'pairs',len(Y),'umpires',len(us))
P=pd.read_parquet(D+'pa_all.parquet',columns=['year','gid','batter','pitcher','batteam','pitteam','umphome','cnt_ok','n','top_bot'])
P=P[(P.year!=2020)&P.cnt_ok]
# shrunk effect per ump-season (own shrink): tau2 from split halves
tau2=(0.011561)**2   # own estimate 1.156pp
U['shr']=U.effc*tau2/(tau2+0.31*0.69/U.n)
P=P.merge(U[['y','u','shr']].rename(columns={'y':'year','u':'umphome'}),on=['year','umphome'],how='left'); P['shr']=P.shr.fillna(0)
RV=0.14; TPP=2.07
P['rho']=-P.shr*TPP*RV          # runs per PA moved toward the batter when zone is tight (shr<0 => tight)
H=P.groupby(['year','batter']).agg(n=('rho','size'),e=('rho','sum')).reset_index(); H=H[H.n>=500]
S=P.groupby(['year','pitcher']).agg(n=('rho','size'),e=('rho','sum')).reset_index(); S=S[S.n>=500]
print('SD season exposure (runs): hitters >=500 PA',round(H.e.std(),3),'(theirs 0.126 route B)',len(H),'| pitchers >=500 BF',round(S.e.std(),3),'(theirs 0.393 for starters)',len(S))
# per-game SD check
G=P.groupby(['year','gid']).agg(rho=('rho','mean'),np_=('rho','size')).reset_index()
print('per-game total ump effect (runs/game, both teams) SD',round((P.groupby(['year','gid']).rho.sum()).std(),3),' (theirs 0.19-0.26)')
# team run differential exposure: batting side exposure - pitching side exposure, per team-season
P['bt']=P.batteam
off=P.groupby(['year','batteam']).rho.sum().rename('off'); dff=P.groupby(['year','pitteam']).rho.sum().rename('def')
T=pd.concat([off,dff],axis=1).dropna(); T['diff']=T.off-T['def']
print('team off exposure SD',round(T.off.std(),3),'def SD',round(T['def'].std(),3),'differential (off - allowed side) SD',round(T['diff'].std(),3),'n',len(T))
