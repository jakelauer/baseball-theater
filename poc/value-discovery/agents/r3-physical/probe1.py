import pandas as pd, numpy as np
c=['sv_id','game_date','game_pk','pitcher','batter','events','description','sz_top','sz_bot','balls','strikes','hit_location','bb_type','launch_speed','launch_angle','hit_distance_sc','home_team','release_speed','release_extension','arm_angle','pitcher_days_until_next_game','pitch_number','at_bat_number','swing_length','bat_speed','on_1b','vy0','ay','pitch_type','release_pos_z','plate_z','type','stand']
d=pd.read_parquet('data/savant_pitch/2024.parquet',columns=c)
print(len(d)); print('sv_id nonnull',d.sv_id.notna().mean(), d.sv_id.dropna().head(3).tolist())
print('arm_angle',d.arm_angle.notna().mean(),'bat_speed',d.bat_speed.notna().mean(),'swlen',d.swing_length.notna().mean())
print(d.events.value_counts().head(40))
print('sz by strikes (within-batter demeaned SD):')
g=d.groupby('batter').sz_top
d['szd']=d.sz_top-g.transform('mean'); print(d.groupby('strikes').szd.mean(), 'sd within', d.szd.std(), 'within-PA sd', (d.sz_top-d.groupby(['game_pk','at_bat_number']).sz_top.transform('mean')).std())
print('hit_location 1 BIP',(d.hit_location==1).sum(), d[d.hit_location==1].events.value_counts().head(6).to_dict())
