# Independent check of H13 (fast runner on first -> more fastballs) and P6 (surprisal pays?). Own code.
import pandas as pd, numpy as np, json
rng=np.random.default_rng(3)
WD='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
cols=['pitch_type','release_speed','plate_x','plate_z','pitcher','batter','stand','p_throws','balls','strikes','on_1b','on_2b','on_3b','outs_when_up','game_pk','at_bat_number','pitch_number','game_date','game_type','description','delta_pitcher_run_exp','sz_top','sz_bot','inning']
d=pd.read_parquet('../../data/savant_pitch/2025.parquet',columns=cols); d=d[(d.game_type=='R')&d.pitch_type.notna()].reset_index(drop=True)
d['fb']=d.pitch_type.isin(['FF','SI','FC']).astype(float); d['cnt']=d.balls*3+d.strikes
sp=pd.read_csv(f'{WD}/savant/sprint_2025.csv',encoding='utf-8-sig').set_index('player_id').sprint_speed
def demean(df,keys,iters=15):
    Z=df.copy()
    for _ in range(iters):
        for k in keys: Z=Z-Z.groupby(k).transform('mean')
    return Z
def ols_cluster_boot(Z,y,xs,cl,B=300):
    X=Z[xs].values; Y=Z[y].values
    def f(X,Y): return np.linalg.lstsq(X,Y,rcond=None)[0][0]
    est=f(X,Y); ids=pd.Series(cl).values; u=np.unique(ids); idx={g:np.where(ids==g)[0] for g in u}
    bs=[]
    for _ in range(B):
        ii=np.concatenate([idx[g] for g in rng.choice(u,len(u))]); bs.append(f(X[ii],Y[ii]))
    return est,np.percentile(bs,[2.5,97.5])
# --- H13
r=d[d.on_1b.notna()&d.on_2b.isna()&d.on_3b.isna()].copy(); r['sp']=r.on_1b.map(sp)
r=r[(r.sp>=28.5)|(r.sp<=26.5)].copy(); r['fast']=(r.sp>=28.5).astype(float)
print('H13 pitches',len(r),'fast',int(r.fast.sum()))
res={}
def run(name,df,keys,extra=[]):
    c=df.groupby('pitcher').size(); df=df[df.pitcher.isin(c[c>=100].index)]
    dm=pd.get_dummies(df.cnt,prefix='c',dtype=float).iloc[:,1:]; om=pd.get_dummies(df.outs_when_up,prefix='o',dtype=float).iloc[:,1:]
    A=pd.concat([df[['fb','fast']].reset_index(drop=True),dm.reset_index(drop=True),om.reset_index(drop=True),pd.DataFrame({'ss':(df.stand.values==df.p_throws.values).astype(float)})],axis=1)
    for e in extra: A[e]=df[e].values
    Z=demean(A,[df.pitcher.values]+([df.batter.values] if 'batter' in keys else []))
    est,ci=ols_cluster_boot(Z,'fb',['fast']+[c for c in A.columns if c not in('fb','fast')],df.pitcher.values)
    res[name]=dict(n=len(df),pts=round(100*est,2),ci=[round(100*x,2) for x in ci])
    print(name,res[name],flush=True)
run('pitcherFE+batterFE+count+outs+hand',r,['batter'])
run('pitcherFE only',r,[])
# adding a control for the *runner's team-run environment*: inning and lead? use inning
run('plus inning',r,['batter'],extra=['inning'])
# pitcher-hand x stand interaction is in ss; check first pitch only
run('first pitch only',r[r.pitch_number==1],['batter'])
# permutation placebo: shuffle fast label among runners (keeps runner-clustered structure)
runners=r.on_1b.unique(); lab=r.groupby('on_1b').fast.first()
pl=[]
for i in range(20):
    perm=pd.Series(rng.permutation(lab.values),index=lab.index); rr=r.copy(); rr['fast']=rr.on_1b.map(perm)
    c=rr.groupby('pitcher').size(); rr=rr[rr.pitcher.isin(c[c>=100].index)]
    dm=pd.get_dummies(rr.cnt,prefix='c',dtype=float).iloc[:,1:]; om=pd.get_dummies(rr.outs_when_up,prefix='o',dtype=float).iloc[:,1:]
    A=pd.concat([rr[['fb','fast']].reset_index(drop=True),dm.reset_index(drop=True),om.reset_index(drop=True)],axis=1)
    Z=demean(A,[rr.pitcher.values,rr.batter.values]); X=Z[[c for c in A.columns if c!='fb']].values
    pl.append(100*np.linalg.lstsq(X,Z.fb.values,rcond=None)[0][0])
res['runner_label_permutation']=dict(mean=round(float(np.mean(pl)),2),sd=round(float(np.std(pl)),2),n=20,max_abs=round(float(np.max(np.abs(pl))),2))
print(res['runner_label_permutation'])
json.dump(res,open('a6_runner.json','w'),indent=1)
