"""Step 5: Savant zone-shape check and the umpire fingerprint card.
Join: Savant (game_date, home_team) -> Retrosheet gid (home code + date) -> umphome. Doubleheaders dropped (cannot be ordered safely).
Taken pitches = ball, blocked_ball, called_strike (automatic balls/strikes, pitchouts, HBP excluded)."""
import numpy as np, pandas as pd, glob, json, os
from scipy.optimize import minimize_scalar
from lib import *
MAP={'ARI':'ARI','AZ':'ARI','ATL':'ATL','BAL':'BAL','BOS':'BOS','CHC':'CHN','CWS':'CHA','CIN':'CIN','CLE':'CLE','COL':'COL','DET':'DET','HOU':'HOU','KC':'KCA','LAA':'ANA','LAD':'LAN','MIA':'MIA','MIL':'MIL','MIN':'MIN','NYM':'NYN','NYY':'NYA','OAK':'OAK','ATH':'ATH','PHI':'PHI','PIT':'PIT','SD':'SDN','SF':'SFN','SEA':'SEA','STL':'SLN','TB':'TBA','TEX':'TEX','TOR':'TOR','WSH':'WAS'}
cols=['game_date','home_team','game_pk','plate_x','plate_z','sz_top','sz_bot','description','game_type']
sav=[]
for f in ['poc/value-discovery/data/savant_pitch/2025.parquet']+sorted(glob.glob('poc/value-discovery/data/savant_pitch/raw/2024-*.parquet')):
    if os.path.exists(f):
        d=pd.read_parquet(f,columns=cols); d['f']=os.path.basename(f); sav.append(d)
sav=pd.concat(sav,ignore_index=True); sav=sav[(sav.game_type=='R')]
sav['game_date']=pd.to_datetime(sav.game_date).dt.strftime('%Y%m%d')
sav=sav[sav.description.isin(['ball','blocked_ball','called_strike'])&sav.plate_x.notna()&sav.plate_z.notna()&sav.sz_top.notna()]
sav['home']=sav.home_team.map(MAP); assert sav.home.notna().all()
g=pd.read_csv(f'{W}/retrosheet/gameinfo.zip',usecols=['gid','hometeam','date','number','umphome','season','gametype'],low_memory=False)
g=g[(g.season>=2024)&(g.gametype=='regular')]; g['date']=g.date.astype(str)
dh=g.groupby(['hometeam','date']).gid.transform('size')>1; g=g[~dh]
j=sav.merge(g[['hometeam','date','umphome','gid']],left_on=['home','game_date'],right_on=['hometeam','date'],how='inner')
# 2024 raw may overlap with a 2024 file only; dedupe not needed
for _c in ['plate_x','plate_z','sz_top','sz_bot']: j[_c]=j[_c].astype('float64')
j['season']=j.game_date.str[:4].astype(int); j['c']=(j.description=='called_strike').astype(float)
j['zn']=(j.plate_z-j.sz_bot)/(j.sz_top-j.sz_bot); j['zh']=j.sz_top-j.sz_bot
P=lambda *a: print(*a,flush=True)
P(f'Savant taken pitches joined to an umpire: {len(j):,} ({j.season.value_counts().to_dict()}); games {j.gid.nunique()}; umpires {j.umphome.nunique()}; Savant taken pitches before the join (no doubleheader drop): {len(sav):,}')
# ordinal half within umpire-season
gg=j[['gid','umphome','season','game_date']].drop_duplicates('gid').sort_values(['umphome','season','game_date','gid']); gg['ord']=gg.groupby(['umphome','season']).cumcount(); gg['half']=gg['ord']%2
j=j.merge(gg[['gid','half']],on='gid')
# league zone model per season: binned called-strike probability
def league_model(d):
    xb=np.floor((d.plate_x.values+2)/0.1).astype(int).clip(0,39); zb=np.floor((d.zn.values+0.6)/0.05).astype(int).clip(0,59)
    cell=xb*60+zb; n=np.bincount(cell,minlength=2400); s=np.bincount(cell,weights=d.c.values,minlength=2400)
    # smooth over a 3x3 neighbourhood
    N=n.reshape(40,60); S=s.reshape(40,60)
    from scipy.ndimage import uniform_filter
    Ns=uniform_filter(N.astype(float),3,mode='constant')*9; Ss=uniform_filter(S,3,mode='constant')*9
    p=np.where(Ns>0,Ss/np.maximum(Ns,1),0).ravel(); return p[cell]
j['p_lg']=0.0
for s_ in j.season.unique():
    m=(j.season==s_).values; j.loc[m,'p_lg']=league_model(j[m])
j['over']=j.c-j.p_lg
box=(j.plate_x.abs()<1.25)&(j.zn>-0.25)&(j.zn<1.25)
# edge fits with common slope
def nll(E,sl,x,c):
    p=1/(1+np.exp(-(E-x)/sl)); p=np.clip(p,1e-4,1-1e-4); return -(c*np.log(p)+(1-c)*np.log(1-p)).sum()
def fit_edge(x,c,sl):
    r=minimize_scalar(lambda E: nll(E,sl,x,c)+0.5*((E-E0)/0.5)**2*0,bounds=(x.min(),x.max()),method='bounded'); return r.x
def edges(d):
    out={}
    h=d[(d.zn>0.2)&(d.zn<0.8)]; 
    out['halfw']=fit_edge(h.plate_x.abs().values,h.c.values,SL['h'])*12
    for side,nm in ((1,'R'),(-1,'L')):
        hh=h[np.sign(h.plate_x)==side]; out['w'+nm]=fit_edge(hh.plate_x.abs().values,hh.c.values,SL['h'])*12
    v=d[d.plate_x.abs()<0.55]
    t=v[v.zn>0.5]; out['top']=(fit_edge(t.zn.values,t.c.values,SL['t'],) if False else fit_top(t,SL['t']))
    b=v[v.zn<0.5]; out['bot']=fit_bot(b,SL['b'])
    return out
def fit_top(t,sl):
    return minimize_scalar(lambda E: nll(E,sl,t.zn.values,t.c.values),bounds=(0.6,1.4),method='bounded').x
def fit_bot(b,sl):
    x=-b.zn.values; E=minimize_scalar(lambda E: nll(E,sl,x,b.c.values),bounds=(-0.6,0.1),method='bounded').x; return -E
E0=0
SL={}
# league slopes: fit (E,slope) jointly on 2025
lg=j[j.season==2025]
def joint(x,c,lo,hi,sg):
    best=None
    for sl in np.linspace(0.02,0.25,24):
        r=minimize_scalar(lambda E: nll(E,sl,sg*x,c),bounds=(lo,hi),method='bounded'); 
        if best is None or r.fun<best[0]: best=(r.fun,sl,r.x)
    return best
h=lg[(lg.zn>0.2)&(lg.zn<0.8)]; SL['h']=joint(h.plate_x.abs().values,h.c.values,0.3,1.3,1)[1]
v=lg[lg.plate_x.abs()<0.55]; SL['t']=joint(v[v.zn>0.5].zn.values,v[v.zn>0.5].c.values,0.6,1.4,1)[1]; SL['b']=joint(-v[v.zn<0.5].zn.values,v[v.zn<0.5].c.values,-0.6,0.1,1)[1]
P('league edge slopes (feet or zone-height units):',SL)
zh_mean=j.zh.mean(); P(f'mean batter zone height {zh_mean:.3f} ft')
rows=[]
def umpire_metrics(d):
    e=edges(d); bx=d[box.loc[d.index]]
    return dict(halfw_in=e['halfw'],wL_in=e['wL'],wR_in=e['wR'],top=e['top'],bot=e['bot'],top_in=(e['top']-1)*zh_mean*12,bot_in=e['bot']*zh_mean*12,csae_pp=100*bx.over.mean(),n_taken=len(d),n_games=d.gid.nunique())
league={s_:umpire_metrics(j[j.season==s_]) for s_ in j.season.unique()}
P('league-wide fitted edges:',{s_:{k:round(v,2) for k,v in m.items() if k in('halfw_in','top_in','bot_in')} for s_,m in league.items()})
recs=[]
for (u,s_),d in j.groupby(['umphome','season']):
    if d.gid.nunique()<8: continue
    m=umpire_metrics(d); m.update(ump=u,season=s_,half='all'); recs.append(m)
    for hf in (0,1):
        dd=d[d.half==hf]
        if dd.gid.nunique()>=4:
            m2=umpire_metrics(dd); m2.update(ump=u,season=s_,half=str(hf)); recs.append(m2)
R=pd.DataFrame(recs); R.to_parquet(f'{SC}/zone_metrics.parquet')
# reliabilities
rel={}
for met in ['halfw_in','wL_in','wR_in','top_in','bot_in','csae_pp']:
    for s_ in (2025,):
        a=R[(R.season==s_)&(R.half=='0')].set_index('ump')[met]; b=R[(R.season==s_)&(R.half=='1')].set_index('ump')[met]
        jj=pd.concat([a,b],axis=1,keys=['a','b']).dropna()
        # winsorise at 3 SD for fit failures
        for c in ['a','b']: jj[c]=jj[c].clip(jj[c].median()-4*jj[c].std(),jj[c].median()+4*jj[c].std())
        r=np.corrcoef(jj.a,jj.b)[0,1]; sb=2*r/(1+r)
        rr=corr_boot(jj.a.values,jj.b.values,jj.index.values,B=500)
        rel[met]=dict(split_half_r=r,sb=sb,lo=rr['r_lo'],hi=rr['r_hi'],n=len(jj),sd=float(jj.a.std()))
    a=R[(R.season==2024)&(R.half=='all')].set_index('ump')[met]; b=R[(R.season==2025)&(R.half=='all')].set_index('ump')[met]
    jj=pd.concat([a,b],axis=1,keys=['a','b']).dropna(); r=np.corrcoef(jj.a,jj.b)[0,1]
    rel[met]['y2y_2024_25_r']=r; rel[met]['y2y_n']=len(jj)
    P(f'{met}: split-half r {rel[met]["split_half_r"]:.2f} [{rel[met]["lo"]:.2f},{rel[met]["hi"]:.2f}] (full-season Spearman-Brown {rel[met]["sb"]:.2f}), n={rel[met]["n"]}; 2024(partial)->2025 r {r:.2f} n={len(jj)}')
# validity: Savant CSAE vs Retrosheet-based adjusted cs effect
F=pd.read_parquet(f'{SC}/full_shrunk.parquet')
for s_ in (2024,2025):
    f=F[(F.outcome=='cs')&(F.season==s_)].set_index('ump').effect
    z=R[(R.season==s_)&(R.half=='all')].set_index('ump').csae_pp
    jj=pd.concat([f,z],axis=1,keys=['ret','sav']).dropna(); P(f'{s_}: corr(Retrosheet adjusted call-rate effect, Savant location-based zone effect) = {np.corrcoef(jj.ret,jj.sav)[0,1]:.2f} (n={len(jj)}; Savant 2024 partial season)')
    rel[f'validity_{s_}']=float(np.corrcoef(jj.ret,jj.sav)[0,1])
# card for 2025
card=R[(R.season==2025)&(R.half=='all')].drop(columns='half').set_index('ump')
for o,nm in (('cs','cs_pp'),('k','k_per100'),('ubb','ubb_per100'),('rpa','rpa_per100')):
    f=F[(F.outcome==o)&(F.season==2025)].set_index('ump'); card[nm+'_shrunk']=f.shrunk*100; card[nm+'_raw']=f.effect*100
tk=json.load(open(f'{OUTD}/a2_summary.json'))['runvalue']
card['runs_per_game_zone']=-card.cs_pp_shrunk/100*tk['tk_per_pa']*tk['ball_minus_strike']*76.5
card['games_2025']=F[(F.outcome=='cs')&(F.season==2025)].set_index('ump').ngames
card.reset_index().to_csv(f'{OUTD}/umpire_cards_2025.csv',index=False,float_format='%.3f')
json.dump(rel,open(f'{OUTD}/a4_zone_reliability.json','w'),indent=1,default=float)
P('top/bottom 10 umpires 2025 by shrunk call-rate effect (pp of taken pitches called strikes, vs league):')
c=card.sort_values('cs_pp_shrunk'); P(c[['games_2025','cs_pp_shrunk','k_per100_shrunk','ubb_per100_shrunk','runs_per_game_zone','halfw_in','top_in','bot_in','csae_pp']].round(2).head(10).to_string()); P(c[['games_2025','cs_pp_shrunk','k_per100_shrunk','ubb_per100_shrunk','runs_per_game_zone','halfw_in','top_in','bot_in','csae_pp']].round(2).tail(10).to_string())
