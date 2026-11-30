"""Own framing metric from Savant 2025: called-strike prob given location (league model), catcher = fielder_2.
Compare with count-ledger's 2025 catcher stats (our own derived stats file)."""
import pandas as pd, numpy as np, glob
S=pd.read_parquet('poc/value-discovery/data/savant_pitch/2025.parquet',columns=['description','plate_x','plate_z','sz_top','sz_bot','stand','fielder_2','balls','strikes','game_pk'])
S=S[S.description.isin(['called_strike','ball','blocked_ball'])].dropna(subset=['plate_x','plate_z','sz_top','sz_bot','fielder_2']).copy()
S['c']=(S.description=='called_strike').astype(float)
# normalized height: 0 at bottom 1 at top of zone
S['zn']=(S.plate_z-S.sz_bot)/(S.sz_top-S.sz_bot); S['x']=S.plate_x.abs()  # use |x|, hand-symmetric
S['left']=(S.stand=='L').astype(float)
# league model: binned logistic-ish via 2D bins (fine bins), borderline only
S=S[(S.x<1.6)&(S.zn>-0.5)&(S.zn<1.5)]
S['bx']=(S.x/0.1).astype(int); S['bz']=((S.zn+0.5)/0.1).astype(int)
S['bk']=S.balls*3+S.strikes
cell=S.groupby(['bx','bz','left']).c.agg(['mean','size']); S=S.join(cell['mean'].rename('p'),on=['bx','bz','left'])
S['res']=S.c-S.p
# limit to borderline pitches (0.1<p<0.9) where framing matters
B=S[(S.p>0.1)&(S.p<0.9)]
mid=pd.read_csv('poc/value-discovery/agents/count-ledger/results/leaders_2025_catcher_w_battle.csv')
reg=pd.concat([pd.read_csv(f,usecols=['key_mlbam','key_retro'],low_memory=False) for f in sorted(glob.glob('/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/people-*.csv'))]).dropna()
reg['key_mlbam']=reg.key_mlbam.astype(int)
B=B.assign(fielder_2=B.fielder_2.astype(int))
C=B.groupby('fielder_2').agg(n=('res','size'),extra_cs=('res','sum')).reset_index().merge(reg,left_on='fielder_2',right_on='key_mlbam')
C=C[C.n>=800]
# shrink: split halves by game_pk order
B=B.sort_values('game_pk'); B['h']=B.groupby('fielder_2').cumcount()%2
H=B.groupby(['fielder_2','h']).res.agg(['sum','size']).unstack('h').dropna(); H=H[(H[('size',0)]>=400)&(H[('size',1)]>=400)]
print('catchers',len(H),'framing split-half r (extra called strikes per borderline pitch)',round(np.corrcoef(H[('sum',0)]/H[('size',0)],H[('sum',1)]/H[('size',1)])[0,1],3))
M=C.merge(mid,left_on='key_retro',right_on='player')
print('merged catchers',len(M))
M['rate']=M.extra_cs/M.n
for col in ['battle_runs','strike_call_runs','called_runs']:
    print(col,'Pearson r with own framing rate',round(np.corrcoef(M.rate,M[col])[0,1],3),'Spearman',round(M.rate.rank().corr(M[col].rank()),3))
print(M.sort_values('rate',ascending=False)[['key_retro','n','rate','battle_runs','strike_call_runs']].head(8).to_string())
print(M.sort_values('rate')[['key_retro','n','rate','battle_runs','strike_call_runs']].head(8).to_string())
print(M[M.key_retro.isin(['kirka001','contw002','bailp001'])][['key_retro','n','rate','battle_runs']])
