import pandas as pd, numpy as np, zipfile
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet'
def umps(season):
    g=pd.read_csv(zipfile.ZipFile(f'{W}/gameinfo.zip').open('gameinfo.csv'),usecols=['gid','hometeam','date','number','umphome','gametype','season'],low_memory=False)
    g=g[(g.season==season)&(g.gametype=='regular')].copy(); g['date']=pd.to_datetime(g.date.astype(str)); return g
def join(d,season):
    g=umps(season)
    sg=d.groupby('game_pk').agg(date=('game_date','first'),home=('home_team','first')).reset_index(); sg['date']=pd.to_datetime(sg.date)
    # learn team map by date-set overlap
    mp={}
    for h,sub in sg.groupby('home'):
        ds=set(sub.date); best=max(g.hometeam.unique(),key=lambda t:len(ds&set(g[g.hometeam==t].date))); mp[h]=best
    assert len(set(mp.values()))==len(mp)
    sg['rt']=sg.home.map(mp); sg=sg.sort_values(['date','rt','game_pk']); sg['k']=sg.groupby(['date','rt']).cumcount()
    g=g.sort_values(['date','hometeam','number','gid']); g['k']=g.groupby(['date','hometeam']).cumcount()
    m=sg.merge(g,left_on=['date','rt','k'],right_on=['date','hometeam','k'],how='left')
    return m[['game_pk','umphome']],sg,g,mp
if __name__=='__main__':
    for s in (2025,2024):
        d=pd.read_parquet(f'scratch/mapped_{s}.parquet'); m,sg,g,mp=join(d,s)
        print(s,'savant games',len(sg),'matched',m.umphome.notna().sum(),'dh games',(sg.k>0).sum(),'retro games (full season)',len(g),'unique umps',m.umphome.nunique())
        m.to_parquet(f'scratch/ump_{s}.parquet')
