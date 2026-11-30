# Faster independent H13 re-check + sensitivity + runner-label permutation placebo. Own code (numpy bincount demeaning).
import pandas as pd, numpy as np, json
rng=np.random.default_rng(3)
WD='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
cols=['pitch_type','pitcher','batter','stand','p_throws','balls','strikes','on_1b','on_2b','on_3b','outs_when_up','pitch_number','game_type','inning']
d=pd.read_parquet('../../data/savant_pitch/2025.parquet',columns=cols); d=d[(d.game_type=='R')&d.pitch_type.notna()]
d['fb']=d.pitch_type.isin(['FF','SI','FC']).astype(float); d['cnt']=d.balls*3+d.strikes
sp=pd.read_csv(f'{WD}/savant/sprint_2025.csv',encoding='utf-8-sig').set_index('player_id').sprint_speed
r=d[d.on_1b.notna()&d.on_2b.isna()&d.on_3b.isna()].copy(); r['sp']=r.on_1b.map(sp); r=r[(r.sp>=28.5)|(r.sp<=26.5)].copy(); r['fast']=(r.sp>=28.5).astype(float)
c=r.groupby('pitcher').size(); r=r[r.pitcher.isin(c[c>=100].index)].reset_index(drop=True)
print('n',len(r),'fast',int(r.fast.sum()),'pitchers',r.pitcher.nunique(),'batters',r.batter.nunique(),'runners',r.on_1b.nunique())
def codes(x): return pd.factorize(x)[0]
P=codes(r.pitcher); Bt=codes(r.batter); RN=codes(r.on_1b)
def dm(X,keys,it=12):
    X=X.copy()
    for _ in range(it):
        for k in keys:
            n=np.bincount(k); 
            for j in range(X.shape[1]): X[:,j]-=(np.bincount(k,X[:,j])/n)[k]
    return X
cnt=pd.get_dummies(r.cnt,dtype=float).values[:,1:]; outs=pd.get_dummies(r.outs_when_up,dtype=float).values[:,1:]
ss=(r.stand.values==r.p_throws.values).astype(float)[:,None]
def est(fast,extra,keys,y):
    X=np.column_stack([fast,cnt,outs,ss]+extra); Z=dm(np.column_stack([y,X]),keys); return np.linalg.lstsq(Z[:,1:],Z[:,0],rcond=None)[0][0]
y=r.fb.values; f=r.fast.values; res={}
res['main']=100*est(f,[],[P,Bt],y)
res['pitcherFE_only']=100*est(f,[],[P],y)
res['plus_inning']=100*est(f,[r.inning.values[:,None].astype(float)],[P,Bt],y)
res['first_pitch_only_rows']=int((r.pitch_number==1).sum())
# cluster bootstrap by pitcher (B=100, main spec)
pid=np.unique(P); idx={g:np.where(P==g)[0] for g in pid}; bs=[]
def est_idx(ii):
    k1=codes(P[ii]); k2=codes(Bt[ii]); X=np.column_stack([f[ii],cnt[ii],outs[ii],ss[ii]]); Z=dm(np.column_stack([y[ii],X]),[k1,k2],8); return np.linalg.lstsq(Z[:,1:],Z[:,0],rcond=None)[0][0]
for _ in range(100):
    ii=np.concatenate([idx[g] for g in rng.choice(pid,len(pid))]); bs.append(100*est_idx(ii))
res['main_ci']=list(np.percentile(bs,[2.5,97.5])); print(res,flush=True)
# permutation placebo: shuffle fast label across runners
lab=r.groupby('on_1b').fast.first(); pl=[]
for i in range(60):
    perm=pd.Series(rng.permutation(lab.values),index=lab.index); fp=r.on_1b.map(perm).values; pl.append(100*est(fp,[],[P,Bt],y))
res['perm_mean']=float(np.mean(pl)); res['perm_sd']=float(np.std(pl)); res['perm_p_two_sided']=float((np.sum(np.abs(pl)>=abs(res['main']))+1)/(len(pl)+1)); res['perm_n']=60
# runner-level view: fastball share by runner after FE demeaning of y alone; correlation with sprint speed (runner-level, n runners)
yr=dm(np.column_stack([y,cnt,outs,ss]),[P,Bt])
rs=pd.DataFrame({'res':yr[:,0],'run':RN,'sp':r.sp.values}).groupby('run').agg(res=('res','mean'),sp=('sp','first'),n=('res','size')); rs=rs[rs.n>=60]
res['runner_level_corr_speed']=float(np.corrcoef(rs.res,rs.sp)[0,1]); res['runner_level_n']=len(rs)
print(json.dumps(res,indent=1,default=float)); json.dump(res,open('a6b_runner.json','w'),indent=1,default=float)
