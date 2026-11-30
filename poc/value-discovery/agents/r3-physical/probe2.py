import pandas as pd, numpy as np
c=['game_date','game_pk','pitcher','batter','at_bat_number','pitch_number','on_1b','on_2b','on_3b','outs_when_up','inning','inning_topbot','release_speed','release_extension','vy0','ay','release_pos_y','plate_z','plate_x','pitch_type','launch_speed','launch_angle','hit_distance_sc','home_team','bb_type','events','arm_angle','pitcher_days_until_next_game','p_throws','release_pos_x','release_pos_z','bat_speed','swing_length','strikes','description']
d=pd.read_parquet('data/savant_pitch/2024.parquet',columns=c).sort_values(['game_pk','at_bat_number','pitch_number']).reset_index(drop=True)
# derived steal attempts: next pitch same PA with runner advanced from 1b->2b (id of 2b == prev on_1b) or outs up
g=d.groupby(['game_pk','at_bat_number'])
nx1=g.on_1b.shift(-1); nx2=g.on_2b.shift(-1); no=g.outs_when_up.shift(-1)
sb2=d.on_1b.notna()&d.on_2b.isna()&(nx2==d.on_1b)
cs2=d.on_1b.notna()&d.on_2b.isna()&nx1.isna()&nx2.isna()&(no>d.outs_when_up)
print('derived SB2',sb2.sum(),'CS2',cs2.sum())
# flight time: from release_pos_y(~54ft) to plate 1.4167ft using vy0, ay
y0=d.release_pos_y; 
a=0.5*d.ay; b=d.vy0; cc=y0-1.4167
disc=b*b-4*a*cc
t=(-b-np.sqrt(disc))/(2*a)
d['t']=t
print('flight time sec by pitch type'); print(d.groupby('pitch_type').t.agg(['mean','std','count']).sort_values('count',ascending=False).head(6))
att=sb2|cs2
print('flight time SB vs CS pitch'); print(d[att].assign(succ=sb2[att]).groupby('succ').agg(t=('t','mean'),n=('t','size'),v=('release_speed','mean'),pz=('plate_z','mean')))
# flight-time spread across pitchers (stable trait?) first vs second half of season
d['half']=(pd.to_datetime(d.game_date)>pd.Timestamp('2024-06-30')).astype(int)
p=d[d.pitch_type.isin(['FF'])].groupby(['pitcher','half']).t.mean().unstack().dropna()
print('FF flight time half-to-half r',p.corr().iloc[0,1],'SD sec',p[0].std(),'n',len(p))
# carry: fly balls residual distance by month, Coors vs others
f=d[(d.bb_type=='fly_ball')&d.hit_distance_sc.notna()&(d.launch_angle.between(25,35))&(d.launch_speed>=95)].copy()
f['m']=pd.to_datetime(f.game_date).dt.month
f['coors']=f.home_team=='COL'
print(f.groupby(['coors','m']).hit_distance_sc.agg(['mean','size']).unstack(0).round(1))
# availability: pitchers' days until next game >=30
last=d.groupby(['pitcher','game_pk']).agg(date=('game_date','first'),gap=('pitcher_days_until_next_game','last'),v=('release_speed','mean'),arm=('arm_angle','mean'),ext=('release_extension','mean'),n=('t','size')).reset_index()
print('pitcher-games',len(last),'gap>=30',(last.gap>=30).sum(), 'gap nonnull',last.gap.notna().mean())
