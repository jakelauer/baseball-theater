# Independent check of P6: does within-pitcher "surprising" pitch (by a cross-fitted forecast) pay? Own code.
import pandas as pd, numpy as np, json
rng=np.random.default_rng(9)
cols=['pitch_type','pitcher','batter','stand','balls','strikes','game_pk','at_bat_number','pitch_number','game_date','game_type','delta_pitcher_run_exp','release_speed','plate_x','plate_z','description']
d=pd.read_parquet('../../data/savant_pitch/2025.parquet',columns=cols); d=d[(d.game_type=='R')&d.pitch_type.notna()&d.delta_pitcher_run_exp.notna()].copy()
d=d.sort_values(['game_pk','at_bat_number','pitch_number']); d['cnt']=d.balls*3+d.strikes
d['prev']=d.groupby(['game_pk','at_bat_number']).pitch_type.shift(1).fillna('NONE')
d['par']=pd.to_datetime(d.game_date).dt.dayofyear%2
d=d[d.pitch_type.isin(d.pitch_type.value_counts().index[:9])].copy()
types=sorted(d.pitch_type.unique())
def forecast(train,test,k=10):
    # P(type|pitcher,count,side,prev) shrunk to P(type|pitcher,count,side) shrunk to P(type|pitcher)
    ct=lambda keys: train.groupby(keys+['pitch_type']).size().unstack(fill_value=0).reindex(columns=types,fill_value=0)
    base=ct(['pitcher']); base=(base+0.5)/(base.sum(1).values[:,None]+0.5*len(types))
    k2=['pitcher','cnt','stand']; c2=ct(k2); b2=base.reindex(c2.index.get_level_values(0)).values
    p2=(c2.values+k*b2)/(c2.values.sum(1,keepdims=True)+k); p2=pd.DataFrame(p2,index=c2.index,columns=types)
    k3=k2+['prev']; c3=ct(k3); b3=p2.reindex(c3.index.droplevel('prev')).values
    p3=(c3.values+k*b3)/(c3.values.sum(1,keepdims=True)+k); p3=pd.DataFrame(p3,index=c3.index,columns=types)
    out=np.full(len(test),np.nan); out0=np.full(len(test),np.nan)
    t3=pd.MultiIndex.from_frame(test[k3]); t2=pd.MultiIndex.from_frame(test[k2]); ti=test.pitch_type.map({t:i for i,t in enumerate(types)}).values
    for j,(i3,i2,pi,pit) in enumerate(zip(t3,t2,ti,test.pitcher.values)):
        row=p3.loc[i3].values if i3 in p3.index else (p2.loc[i2].values if i2 in p2.index else (base.loc[pit].values if pit in base.index else None))
        if row is not None: out[j]=-np.log(row[pi])
        if pit in base.index: out0[j]=-np.log(base.loc[pit].values[pi])
    return out,out0
parts=[]
for p in (0,1):
    tr=d[d.par!=p]; te=d[d.par==p].copy(); s,s0=forecast(tr,te); te['surp']=s; te['surp0']=s0; parts.append(te)
D=pd.concat(parts).dropna(subset=['surp','surp0'])
D['gain']=D.surp0-D.surp   # context gain in surprise
print('n',len(D),'mean surprisal',D.surp.mean(),'mean base surprisal',D.surp0.mean())
D['rv']=D.delta_pitcher_run_exp*100
def demean(X,keys,it=10):
    X=X.copy()
    for _ in range(it):
        for k in keys:
            n=np.bincount(k)
            for j in range(X.shape[1]): X[:,j]-=(np.bincount(k,X[:,j])/n)[k]
    return X
c=D.groupby('pitcher').size(); D=D[D.pitcher.isin(c[c>=500].index)].reset_index(drop=True)
P=pd.factorize(D.pitcher)[0]; PT=pd.factorize(D.pitcher.astype(str)+'|'+D.pitch_type)[0]; PTC=pd.factorize(D.pitcher.astype(str)+'|'+D.pitch_type+'|'+D.cnt.astype(str))[0]
cnt=pd.get_dummies(D.cnt,dtype=float).values[:,1:]; st=(D.stand=='R').astype(float).values[:,None]
tp=pd.get_dummies(D.pitch_type,dtype=float).values[:,1:]
loc=np.column_stack([D.plate_x,D.plate_z,D.plate_x**2,D.plate_z**2,D.plate_x*D.plate_z,D.release_speed.fillna(D.release_speed.mean())])
def fit(keys,xs,x,ycol='rv',B=40):
    Z=demean(np.column_stack([D[ycol].values,D[x].values]+xs),keys,6); b=np.linalg.lstsq(Z[:,1:],Z[:,0],rcond=None)[0][0]; print('fit',x,b,flush=True)
    pid=np.unique(P); idx={g:np.where(P==g)[0] for g in pid}; bs=[]
    for _ in range(B):
        ii=np.concatenate([idx[g] for g in rng.choice(pid,len(pid))]); G=Z[ii,1:]; bs.append(np.linalg.solve(G.T@G,G.T@Z[ii,0])[0])
    return float(b),[float(x) for x in np.percentile(bs,[2.5,97.5])]
res={'n':len(D),'pitchers':int(len(np.unique(P)))}
res['A pitcherFE+type+count+side (theirs-like)']=fit([P],[tp,cnt,st],'surp')
res['B pitcher x type FE + count + side + location/speed']=fit([PT],[cnt,st,loc],'surp')
res['C pitcher x type x count FE + side + location/speed']=fit([PTC],[st,loc],'surp')
res['D context gain (base surp - ctx surp) with B controls']=fit([PT],[cnt,st,loc],'gain')
# E: take out batted-ball luck: outcome = rv on pitches that are not the PA-ending ball in play?  use only pitches with description in ball/strike types
m=D.description.isin(['ball','called_strike','swinging_strike','foul','blocked_ball']).values
Dm=D[m].reset_index(drop=True)
json.dump(res,open('a9_surprisal.json','w'),indent=1)
print(json.dumps(res,indent=1))
