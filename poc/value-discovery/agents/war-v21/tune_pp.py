"""WAR v2.1: the six cell settings tried for the per-play rule (cross-fitted R2 on 2025 only; no outcome target). Run from the worktree root."""
import sys, numpy as np, pandas as pd, pathlib
sys.path.insert(0,'poc/value-discovery/agents/war-v21')
import p1_plays as p1
t=p1.credit.pooled_tables(p1.YEARS); dpt=p1.s1_extras.dp_table()
y=2025
d=p1.plays(y,t,dpt); d['row']=np.arange(len(d))
err=(d[[f'e{i}' for i in range(1,10)]].sum(axis=1)>0).to_numpy()
d['err']=err
st=pd.read_parquet(p1.AG/'war-v2'/'scratch'/f'stages_{y}.parquet',columns=['row','launch_speed','launch_angle','spray','fold'])
x=d[d.with_on&(d.bip==1)][['row','ev','outs_pre','br1_pre','br2_pre','br3_pre','adv','err']].merge(st,on='row').dropna(subset=['launch_speed'])
x['bases']=x.br1_pre.notna().astype(int)+2*x.br2_pre.notna().astype(int)+4*x.br3_pre.notna().astype(int)
x['k0']=x.ev+'|'+x.bases.astype(str)+'|'+(x.outs_pre==2).astype(str)
for ev_,la,sp,K in [(6,6,15,20),(10,10,20,20),(10,10,30,50),(15,15,30,50),(8,8,20,50),(10,10,20,100)]:
  x['k1']=x.k0+'|'+(x.launch_speed//ev_).astype(int).astype(str)+'|'+(x.launch_angle//la).astype(int).astype(str)+'|'+(x.spray//sp).astype(int).astype(str)
  ball=np.zeros(len(x))
  for f in range(5):
    tr=x[x.fold!=f]; te=(x.fold==f).to_numpy()
    m0=tr.groupby('k0').adv.mean(); g=tr.groupby('k1').adv.agg(['sum','size'])
    b0=x.k0[te].map(m0).fillna(0).to_numpy(); s1=x.k1[te].map(g['sum']).fillna(0).to_numpy(); n1=x.k1[te].map(g['size']).fillna(0).to_numpy()
    ball[te]=(s1+K*b0)/(n1+K)
  a=x.adv.to_numpy(); ne=~x.err.to_numpy()
  print(ev_,la,sp,K,'R2 all %.4f  R2 no-error plays %.4f'%(1-np.var(a-ball)/np.var(a),1-np.var(a[ne]-ball[ne])/np.var(a[ne])))
