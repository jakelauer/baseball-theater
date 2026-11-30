"""Build the taken-pitch table for the called-strike model.

Reads every COMPLETE Savant season file (poc/value-discovery/data/savant_pitch/<season>.parquet; never raw/),
keeps taken pitches that an umpire actually judged (called_strike, ball, blocked_ball), joins the plate
umpire from Retrosheet gameinfo (date + home team + game order within the day), and writes
scratch/taken.parquet plus scratch/names.parquet (MLBAM/Retro id -> name from the Chadwick register).

Run from the worktree root:  python3 poc/value-discovery/agents/zone-model/build.py
"""
import glob, os, zipfile
import numpy as np, pandas as pd

ROOT = 'poc/value-discovery'
OUT = f'{ROOT}/agents/zone-model/scratch'
W = '/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
os.makedirs(OUT, exist_ok=True)

COLS = ['game_date', 'game_pk', 'home_team', 'away_team', 'inning_topbot', 'description', 'plate_x', 'plate_z', 'sz_top', 'sz_bot',
        'stand', 'p_throws', 'balls', 'strikes', 'batter', 'pitcher', 'fielder_2', 'at_bat_number', 'pitch_number', 'delta_run_exp',
        'pitch_type', 'outs_when_up', 'on_1b', 'on_2b', 'on_3b']
TAKEN = {'called_strike': 1, 'ball': 0, 'blocked_ball': 0}


def load_season(path):
    d = pd.read_parquet(path, columns=COLS)
    d = d[d.description.isin(TAKEN.keys())].copy()
    d['y'] = d.description.map(TAKEN).astype(np.int8)
    d = d.dropna(subset=['plate_x', 'plate_z', 'sz_top', 'sz_bot', 'fielder_2'])
    d['season'] = int(os.path.basename(path)[:4])
    return d


def umpire_join(d):
    """Plate umpire per game. Savant team codes differ from Retrosheet's, so learn the map from co-occurrence:
    on each date each Savant (home, away) pair matches one Retrosheet (home, vis) pair. Doubleheaders: order
    the day's games at a park by game_pk and by Retrosheet game number."""
    z = zipfile.ZipFile(f'{W}/retrosheet/gameinfo.zip')
    g = pd.read_csv(z.open('gameinfo.csv'), usecols=['gid', 'visteam', 'hometeam', 'date', 'number', 'umphome', 'gametype', 'season'], low_memory=False)
    g = g[(g.season.isin(d.season.unique())) & (g.gametype == 'regular')].copy()
    g['game_date'] = pd.to_datetime(g.date.astype(str), format='%Y%m%d')
    games = d[['game_pk', 'game_date', 'home_team', 'away_team']].drop_duplicates('game_pk').copy()
    games['game_date'] = pd.to_datetime(games.game_date)
    # team-code map by majority vote over (date) co-occurrence of home teams with the same opponent set
    m = games.merge(g, on='game_date')
    m = m[m.groupby(['game_pk'])['gid'].transform('size') > 0]
    votes = pd.concat([m[['home_team', 'hometeam']].set_axis(['s', 'r'], axis=1), m[['away_team', 'visteam']].set_axis(['s', 'r'], axis=1)])
    # each savant code co-occurs with all teams playing that day; the true partner co-occurs as home when home
    hv = m[['home_team', 'hometeam']].value_counts().reset_index()
    hv = hv.sort_values('count', ascending=False).drop_duplicates('home_team')
    tmap = dict(zip(hv.home_team, hv.hometeam))
    games['hometeam'] = games.home_team.map(tmap)
    games['k'] = games.sort_values('game_pk').groupby(['game_date', 'hometeam']).cumcount()
    g = g.sort_values(['game_date', 'hometeam', 'number'])
    g['k'] = g.groupby(['game_date', 'hometeam']).cumcount()
    games = games.merge(g[['game_date', 'hometeam', 'k', 'gid', 'umphome', 'visteam']], on=['game_date', 'hometeam', 'k'], how='left')
    bad = games.umphome.isna().sum()
    print(f'team map: {len(tmap)} codes; games {len(games)}; unmatched umpire {bad}')
    return d.merge(games[['game_pk', 'gid', 'umphome']], on='game_pk', how='left')


def names():
    rows = []
    for f in sorted(glob.glob(f'{W}/register/people-*.csv')):
        p = pd.read_csv(f, usecols=['key_mlbam', 'key_retro', 'name_first', 'name_last', 'mlb_played_last', 'mlb_umpired_last'], low_memory=False)
        p = p[(p.mlb_played_last >= 2015) | (p.mlb_umpired_last >= 2015)]
        rows.append(p)
    p = pd.concat(rows)
    p['name'] = p.name_first.fillna('') + ' ' + p.name_last.fillna('')
    return p[['key_mlbam', 'key_retro', 'name']]


if __name__ == '__main__':
    files = sorted(glob.glob(f'{ROOT}/data/savant_pitch/[0-9][0-9][0-9][0-9].parquet'))
    print('complete seasons:', [os.path.basename(f) for f in files])
    d = pd.concat([load_season(f) for f in files], ignore_index=True)
    d = pd.concat([umpire_join(d[d.season == s_]) for s_ in sorted(d.season.unique())], ignore_index=True)  # team codes change between seasons (OAK -> ATH)
    d = d.dropna(subset=['umphome'])
    for c in ['batter', 'pitcher', 'fielder_2']:
        d[c] = d[c].astype(np.int64)
    d['game_date'] = pd.to_datetime(d.game_date)
    d['count'] = (d.balls.astype(int) * 3 + d.strikes.astype(int)).astype(np.int8)
    d['fld_team'] = np.where(d.inning_topbot == 'Top', d.home_team, d.away_team)
    d['zn'] = ((d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)).astype(np.float32)  # 0 = bottom of zone, 1 = top
    d.to_parquet(f'{OUT}/taken.parquet')
    names().to_parquet(f'{OUT}/names.parquet')
    print(d.groupby('season').agg(n=('y', 'size'), strike=('y', 'mean'), catchers=('fielder_2', 'nunique'), umps=('umphome', 'nunique')))
