import pandas as pd, numpy as np
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
rows=[]
for y in range(1998,2026):
    if y==2020: continue
    e=pd.read_parquet(W+f'/events/{y}.parquet',columns=['batteam','pitteam','outs_pre','outs_post','runs'])
    o=(e.outs_post-e.outs_pre).clip(lower=0)  # outs recorded on the play
    b=pd.DataFrame({'team':e.batteam,'outs_bat':o,'rs':e.runs}).groupby('team').sum()
    p=pd.DataFrame({'team':e.pitteam,'outs_pit':o,'ra':e.runs}).groupby('team').sum()
    d=b.join(p); d['season']=y; rows.append(d.reset_index())
t=pd.concat(rows)
t['diff_hi']=(t.outs_pit-t.outs_bat)/3
lg=t.groupby('season').agg(R=('rs','sum'),O=('outs_bat','sum'))
lg['r_hi']=lg.R/(lg.O/3)
t=t.join(lg.r_hi,on='season')
t.to_parquet('poc/value-discovery/agents/adv-wincurve/scratch/innings.parquet')
print(t.groupby('season').diff_hi.agg(['mean','std']).head(3))
tt=pd.read_parquet(W+'/team_targets.parquet'); 
d=tt.merge(t,on=['season','team'])
print(len(tt[tt.season!=2020]),len(d))
print('corr diff_hi vs run diff', np.corrcoef(d.diff_hi,d.rs_x-d.ra_x)[0,1] if 'rs_x' in d else np.corrcoef(d.diff_hi,d.rs-d.ra)[0,1])
print('check runs total',(d.rs_y-d.rs_x).abs().max() if 'rs_y' in d else '')
