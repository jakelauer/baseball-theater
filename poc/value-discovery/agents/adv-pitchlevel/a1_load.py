# Independent loader: taken pitches with human call, from Savant files (2025 full file; 2024 from raw days).
import pandas as pd, numpy as np, glob, sys
R='../../data/savant_pitch'
cols=['game_date','game_pk','pitcher','batter','fielder_2','stand','balls','strikes','plate_x','plate_z','sz_top','sz_bot','description','home_team','away_team','inning_topbot','delta_run_exp','game_type','at_bat_number','pitch_number']
def load(season):
    if season==2025: d=pd.read_parquet(f'{R}/2025.parquet',columns=cols)
    else:
        fs=sorted(glob.glob(f'{R}/raw/{season}-*.parquet')); d=pd.concat([pd.read_parquet(f,columns=cols) for f in fs])
    d=d[d.game_type=='R']; d=d[pd.to_datetime(d.game_date).dt.year==season]
    d=d[d.description.isin(['called_strike','ball','blocked_ball'])].dropna(subset=['plate_x','plate_z','sz_top','sz_bot','fielder_2'])
    d=d.assign(y=(d.description=='called_strike').astype(int),zn=(d.plate_z-d.sz_bot)/(d.sz_top-d.sz_bot),
      fld=np.where(d.inning_topbot=='Top',d.home_team,d.away_team),day=pd.to_datetime(d.game_date).dt.dayofyear)
    return d.reset_index(drop=True)
if __name__=='__main__':
    for s in (2024,2025):
        d=load(s); print(s,len(d),d.game_pk.nunique(),d.game_date.min(),d.game_date.max(),d.y.mean())
        d.to_parquet(f'scratch/taken_{s}.parquet')
