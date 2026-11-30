"""Sign check of the 'bullpen swap hurts the offence' step. Own code. Offence's runs (lw, event-class weights) adjusted by batter-season mean.
Question: are starters pulled after unusually bad PAs (selection)? If the last PAs before a pull are bad for the starter, the counterfactual
'starter stays' is worse than his average, so reliever-vs-average-starter gap overstates the pitch-seer's cost."""
import pandas as pd, numpy as np
P=pd.read_parquet('poc/value-discovery/agents/adv-count/scratch/pa_all.parquet',columns=['year','gid','batter','pitcher','pitteam','lw','cnt_ok','top_bot'])
P=P[P.year>=2015]; P=P[P.year!=2020]
P['ba']=P.lw-P.groupby(['year','batter']).lw.transform('mean')
P['i']=P.groupby(['gid','pitteam']).cumcount()
first=P[P.i==0][['gid','pitteam','pitcher']].rename(columns={'pitcher':'sp'})
P=P.merge(first,on=['gid','pitteam']); P['is_sp']=P.pitcher==P.sp
# PAs by starter, then exit index
g=P.groupby(['gid','pitteam'])
last_sp=P[P.is_sp].groupby(['gid','pitteam']).i.max().rename('lastsp')
tot=g.i.max().rename('tot')
P=P.join(last_sp,on=['gid','pitteam']).join(tot,on=['gid','pitteam'])
exit_games=P[(P.lastsp<P.tot)]
rows=[]
for k in (1,2,3):
    pre=exit_games[(exit_games.i==exit_games.lastsp-(k-1))&exit_games.is_sp]
    post=exit_games[(exit_games.i==exit_games.lastsp+k)&(~exit_games.is_sp)]
    rows.append((k,len(pre),pre.ba.mean(),len(post),post.ba.mean()))
print('pos k | n pre | offence adj runs/PA in starter k-th last PA before pull | n post | adj runs/PA in k-th PA after pull')
for r in rows: print(r)
# starter's own average in the same games (all PAs before the last 3) as baseline
base=exit_games[exit_games.is_sp&(exit_games.i<exit_games.lastsp-2)].ba.mean()
print('starter earlier PAs same games, adj runs/PA',round(base,4))
# control: starters not pulled yet (continued), PAs at same time-through positions: i between 18 and 27
cont=P[P.is_sp&(P.lastsp==P.i)&(P.lastsp==P.tot)]
print('SE of ba mean pre1',exit_games[(exit_games.i==exit_games.lastsp)&exit_games.is_sp].ba.std()/np.sqrt(rows[0][1]))
