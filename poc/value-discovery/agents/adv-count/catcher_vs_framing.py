src=open('poc/value-discovery/agents/adv-count/catcher_check.py').read()
exec(src[:src.index("def run(")])
import glob
fr=open('poc/value-discovery/agents/adv-count/framing_check.py').read()
# reuse framing rates for 2025 and also 2024/2023 if available
S=pd.read_parquet('poc/value-discovery/data/savant_pitch/2025.parquet',columns=['description','plate_x','plate_z','sz_top','sz_bot','stand','fielder_2','balls','strikes'])
S=S[S.description.isin(['called_strike','ball','blocked_ball'])].dropna(subset=['plate_x','plate_z','sz_top','sz_bot','fielder_2']).copy()
S['c']=(S.description=='called_strike').astype(float); S['zn']=(S.plate_z-S.sz_bot)/(S.sz_top-S.sz_bot); S['x']=S.plate_x.abs(); S['left']=(S.stand=='L').astype(float)
S=S[(S.x<1.6)&(S.zn>-0.5)&(S.zn<1.5)]; S['bx']=(S.x/0.1).astype(int); S['bz']=((S.zn+0.5)/0.1).astype(int)
S=S.join(S.groupby(['bx','bz','left']).c.mean().rename('p'),on=['bx','bz','left']); S['res']=S.c-S.p; B=S[(S.p>0.1)&(S.p<0.9)]
F=B.groupby(B.fielder_2.astype(int)).agg(n=('res','size'),fr=('res','mean')).reset_index(); F=F[F.n>=800]
reg=pd.concat([pd.read_csv(f,usecols=['key_mlbam','key_retro'],low_memory=False) for f in sorted(glob.glob('/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/people-*.csv'))]).dropna(); reg['key_mlbam']=reg.key_mlbam.astype(int)
F=F.merge(reg,left_on='fielder_2',right_on='key_mlbam')
for y in (2025,2024,2023,2022,2021):
    c=season_catcher(estimate(P[P.year==y])); c=c[c.w>=300]
    M=c.merge(F,left_on='f2',right_on='key_retro')
    if len(M)>5: print(y,'catchers',len(M),'r(my same-pitcher battle estimate, 2025 Savant framing rate)',round(np.corrcoef(M.rate,M.fr)[0,1],2) if y==2025 else '(framing is 2025 only; cross-year r',round(np.corrcoef(M.rate,M.fr)[0,1],2),')')
M=season_catcher(estimate(P[P.year==2025])); M=M[M.w>=300].merge(F,left_on='f2',right_on='key_retro')
M['rank_battle']=M.rate.rank(ascending=False); M['rank_fr']=M.fr.rank(ascending=False)
print(M[M.f2.isin(['kirka001','contw002','bailp001','realj001'])][['f2','w','rate','fr','rank_battle','rank_fr']])
print('n',len(M))
