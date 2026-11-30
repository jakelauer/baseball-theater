import pandas as pd, numpy as np
rng=np.random.default_rng(3)
D=pd.read_parquet('poc/value-discovery/agents/adv-count/scratch/taken.parquet')
D=D[D.y!=2020]
# league cs by season
ly=D.groupby('y')[['n','c']].sum(); print('league cs% 1998/2014/2025:',[round(100*ly.c[y]/ly.n[y],1) for y in (1998,2014,2025)])
# expected cs by (y,b,k)
e=D.groupby(['y','b','k'])[['n','c']].sum(); e['p']=e.c/e.n
D=D.join(e.p,on=['y','b','k']); D['res']=D.c-D.n*D.p
# odd/even by game order within umpire-season
D['gi']=D.groupby(['y','u']).gid.transform(lambda s: pd.factorize(s,sort=True)[0])
D['h']=D.gi%2
U=D.groupby(['y','u']).agg(n=('n','sum'),res=('res','sum')).reset_index()
H=D.groupby(['y','u','h']).agg(n=('n','sum'),res=('res','sum')).unstack('h'); H.columns=['n0','n1','r0','r1']; H=H.dropna().reset_index()
U=U.merge(H,on=['y','u'])
U=U[(U.n0>=500)&(U.n1>=500)].copy()
U['eff']=U.res/U.n; U['e0']=U.r0/U.n0; U['e1']=U.r1/U.n1
print('ump-seasons',len(U),'umpires',U.u.nunique())
def br(a,b,B=500):
    r=np.corrcoef(a,b)[0,1]; bs=[]; n=len(a)
    for _ in range(B):
        i=rng.integers(0,n,n); bs.append(np.corrcoef(a[i],b[i])[0,1])
    return round(r,3),np.round(np.percentile(bs,[2.5,97.5]),3)
print('split-half raw r',br(U.e0.values,U.e1.values))
# true variance: cov of halves (mean-centred within season)
U['e0c']=U.e0-U.groupby('y').e0.transform('mean'); U['e1c']=U.e1-U.groupby('y').e1.transform('mean')
tau2=np.mean(U.e0c*U.e1c); print('true SD of ump-season effect (pp)',100*np.sqrt(tau2))
U['effc']=U.eff-U.groupby('y').eff.transform('mean')
s2=(U.effc.var()-tau2)  # rough noise
# noise var per pitch: binomial approx; s2n
sig2=(0.31*0.69)  # per taken pitch
U['shr']=U.effc*tau2/(tau2+ sig2/U.n)
# year to year
A=U[['y','u','effc','shr','n']]; B=A.copy(); B['y']=B.y-1
Y=A.merge(B,on=['y','u'],suffixes=('','_n')); Y=Y[Y.y!=2019]
print('year-to-year pairs',len(Y),'raw r',br(Y.effc.values,Y.effc_n.values),'shrunk r',br(Y.shr.values,Y.shr_n.values))
# only pairs where both seasons >=1000 taken pitches ; plus era split train->test slope
tr=U[U.y<=2014].groupby('u').effc.mean().rename('ref')
te=U[U.y>=2015].join(tr,on='u').dropna(subset=['ref'])
sl=np.polyfit(te.ref,te.effc,1)[0]; print('train->test slope (raw ref mean over 1998-2014) ',round(sl,3),'n',len(te))
# slope with attenuation: ref is a mean of several seasons (noise) -> unshrunk slope; leave
# noise-sanity: shuffle test: permute umpire labels within season
perm=U.copy(); perm['effc']=perm.groupby('y').effc.transform(lambda s: rng.permutation(s.values))
B2=perm[['y','u','effc']].copy(); B2['y']-=1
Y2=perm[['y','u','effc']].merge(B2,on=['y','u'],suffixes=('','_n')); Y2=Y2[Y2.y!=2019]
print('permuted r (should be ~0)',round(np.corrcoef(Y2.effc,Y2.effc_n)[0,1],3))
U.to_parquet('poc/value-discovery/agents/adv-count/scratch/ump_season.parquet')
print('taken per PA check handled in pa script')
# robustness: weight by home site? crew-travel confound: home park effect on cs: compute park-adjusted using gid[:3]
D['site']=D.gid.str[:3]
S=D.groupby(['y','site']).agg(n=('n','sum'),res=('res','sum')); S['p_eff']=S.res/S.n
D=D.join(S.p_eff,on=['y','site']); D['res2']=D.res-D.n*D.p_eff
U2=D.groupby(['y','u']).agg(n=('n','sum'),res=('res2','sum')).reset_index(); U2=U2[U2.n>=1000]
U2['e']=U2.res/U2.n; U2['e']-=U2.groupby('y').e.transform('mean')
B3=U2[['y','u','e']].copy(); B3['y']-=1
Y3=U2[['y','u','e']].merge(B3,on=['y','u'],suffixes=('','_n')); Y3=Y3[Y3.y!=2019]
print('year-to-year raw r after removing home-park call-rate, n=',len(Y3),br(Y3.e.values,Y3.e_n.values))
