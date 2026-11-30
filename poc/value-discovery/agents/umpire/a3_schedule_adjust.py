"""Step 4: (3) schedule exposure SD for hitters, starters, teams; (4) conserving neutral adjustment and held-out slope test."""
import numpy as np, pandas as pd, json
from lib import *
S=json.load(open(f'{OUTD}/a2_summary.json'))
dbar=S['runvalue']['ball_minus_strike']; tkpa=S['runvalue']['tk_per_pa']
F=pd.read_parquet(f'{SC}/full_shrunk.parquet')
pa=load_pa(['gid','season','umphome','batter','pitcher','batteam','pitteam','dre','ntaken','ncalled','k','walk','iw'])
ump_names=pa.attrs['umphome']; ump_idx={u:i for i,u in enumerate(ump_names)}
_tn=np.asarray(pd.unique(np.concatenate([pa.attrs['batteam'],pa.attrs['pitteam']])),dtype=object); _ti={t:i for i,t in enumerate(_tn)}
pa['batteam_c']=np.array([_ti[t] for t in pa.attrs['batteam']])[pa.batteam_c.values].astype(np.int16); pa['pitteam_c']=np.array([_ti[t] for t in pa.attrs['pitteam']])[pa.pitteam_c.values].astype(np.int16)
lines=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); lines.append(s)
# --- per ump-season shrunk effects, mapped to PAs
def mapeff(outcome,col):
    f=F[F.outcome==outcome]; key=pd.MultiIndex.from_arrays([f.ump.map(ump_idx).values,f.season.values])
    ser=pd.Series(f[col].values,index=key)
    return ser.reindex(pd.MultiIndex.from_arrays([pa.umphome_c.values,pa.season.values])).fillna(0).values
cs_sh=mapeff('cs','shrunk')
CAL=abs(S['route_check']['slopeA']/S['route_check']['slopeB'])   # direct-game slope / modelled slope
P(f'run value of one ball-instead-of-strike {dbar:.4f}; taken pitches per PA {tkpa:.3f}; direct-vs-modelled calibration {CAL:.2f}')
rho_B=-cs_sh*tkpa*dbar                  # runs per PA effect (both teams' batters) of the umpire's zone, route B
pa['rho']=rho_B; pa['rho_cal']=rho_B*CAL
ok=(pa.season.values!=2020)
res=[]
# --- (3) exposure SDs by season
def agg(keycols,minpa,label,sign=1,restrict=None):
    d=pa if restrict is None else pa[restrict]
    g=d[d.season!=2020].groupby(keycols+['season']).agg(npa=('rho','size'),e=('rho','sum'),ec=('rho_cal','sum')).reset_index()
    g=g[g.npa>=minpa]; g['e']*=sign; g['ec']*=sign; g['label']=label
    return g
# starters: pitcher-seasons with >=500 BF and >=22 BF per appearance (approx. >=25 starts)
ap=pa[pa.season!=2020].groupby(['pitcher_c','season']).agg(bf=('rho','size'),games=('gid_c','nunique')).reset_index()
st=ap[(ap.bf>=500)&(ap.bf/ap.games>=22)]
dst=pa[pa.season!=2020].merge(st[['pitcher_c','season']],on=['pitcher_c','season'])
gst=dst.groupby(['pitcher_c','season']).agg(npa=('rho','size'),e=('rho','sum'),ec=('rho_cal','sum')).reset_index(); gst['e']*=-1; gst['ec']*=-1; gst['label']='starter (run prevention)'
ghit=agg(['batter_c'],500,'regular hitter (>=500 PA)')
gtro=agg(['batteam_c'],1000,'team runs scored')
gtra=agg(['pitteam_c'],1000,'team runs allowed (value: -rho)',sign=-1)
# team run differential exposure: scored-exposure + prevented-exposure
t1=gtro.rename(columns={'batteam_c':'t'}); t2=gtra.rename(columns={'pitteam_c':'t'})
td=t1.merge(t2,on=['t','season'],suffixes=('_s','_a')); td['e']=td.e_s+td.e_a; td['ec']=td.ec_s+td.ec_a; td['label']='team run differential'
# also: team runs allowed as plain runs allowed (+rho) for the sentence
P('--- (3) schedule exposure: the run-size of the "umpire schedule" term, SD across player/team seasons (runs per season; route B uses call-rate x count value; "calibrated" scales it by the direct-game check)')
tab=[]
for g,lab in [(ghit,'regular hitter (>=500 PA)'),(gst,'starter (>=500 BF, >=22 BF per game)'),(gtro,'team, runs scored (own hitters)'),(gtra,'team, runs allowed (value sign)'),(td,'team run differential')]:
    sd_all=g.e.std(); sd_cal=g.ec.std(); sd_rec=g[g.season>=2015].e.std(); mx=g.e.abs().max()
    # 95% range and SD by season
    by=g.groupby('season').e.std().mean()
    tab.append(dict(group=lab,n=len(g),sd_runs=sd_all,sd_runs_calibrated=sd_cal,sd_runs_2015_25=sd_rec,p5=np.percentile(g.e,5),p95=np.percentile(g.e,95),max_abs=mx))
    P(f'{lab}: n={len(g)}; SD {sd_all:.3f} runs/season (calibrated {sd_cal:.3f}; 2015-25 only {sd_rec:.3f}); 5th-95th pct {np.percentile(g.e,5):+.2f} to {np.percentile(g.e,95):+.2f}; max |.| {mx:.2f}')
pd.DataFrame(tab).to_csv(f'{OUTD}/schedule_exposure.csv',index=False)
# same with route-A shrunk (direct runs) as a lower-bound variant
ra=mapeff('rpa','shrunk'); pa['rhoA']=ra
for lab,key,minpa in [('hitter','batter_c',500)]:
    g=pa[pa.season!=2020].groupby([key,'season']).agg(npa=('rhoA','size'),e=('rhoA','sum')).reset_index(); g=g[g.npa>=minpa]
    P(f'variant route A (direct game runs, heavily shrunk) {lab}: SD {g.e.std():.3f} runs/season')
# within-team spread among teammates (the credit that moves between teammates)
P('--- who gains what: spread of the neutral adjustment among teammates in one team-season (hitters >=300 PA; routes B)')
tm=pa[pa.season!=2020].groupby(['batter_c','season','batteam_c']).agg(npa=('rho','size'),e=('rho','sum')).reset_index(); tm=tm[tm.npa>=300]
tm['dev']=tm.e-tm.groupby(['season','batteam_c']).e.transform('mean')
P(f'  hitters: SD of exposure around team-season mean = {tm.dev.std():.3f} runs (n={len(tm)}); share of between-hitter SD that is within-team = {tm.dev.std()**2/tm.e.var():.2f}')
pm=pa[pa.season!=2020].merge(st[['pitcher_c','season']],on=['pitcher_c','season']).groupby(['pitcher_c','season','pitteam_c']).agg(e=('rho','sum')).reset_index()
pm['dev']=-pm.e+pm.groupby(['season','pitteam_c']).e.transform('mean')
P(f'  starters: SD of value-exposure around team-season mean = {pm.dev.std():.3f} runs (n={len(pm)})')
# ---------- (4) adjustment test, held-out
# reference umpire effect from training seasons 1998-2014 (n-weighted raw full-season effects), applied to test seasons 2015-2025 (2020 excluded)
tr=F[(F.season<=2014)]
def ref(outcome):
    f=tr[tr.outcome==outcome]; g=f.groupby('ump').apply(lambda d: pd.Series({'ref':np.average(d.effect,weights=d.n),'n':d.n.sum()}),include_groups=False)
    g=g[g.n>=5000]; return g.ref
refs={o:ref(o) for o in ['cs','k','ubb']}
um_series=pd.Series(ump_names)
def refvec(o):
    m=pd.Series(refs[o].reindex(um_series).fillna(0).values)  # unknown umpires get 0 (league average)
    return m.values[pa.umphome_c.values]
pa['cs_ref']=refvec('cs'); pa['k_ref']=refvec('k'); pa['ubb_ref']=refvec('ubb')
known=pd.Series(refs['cs'].reindex(um_series).notna().values)[pa.umphome_c.values].values
T=pa[(pa.season>=2015)&(pa.season!=2020)].copy(); kn=known[(pa.season>=2015)&(pa.season!=2020)]
P(f'--- (4) held-out test: reference effects from 1998-2014 only. Test PAs 2015-2025 (no 2020): {len(T):,}; share worked by an umpire with a reference: {kn.mean():.3f}')
T['rho_ref']=-T.cs_ref*tkpa*dbar
T['kbb']=T.k-((T.walk==1)&(T.iw==0)).astype(float); T['kbb_ref']=T.k_ref-T.ubb_ref
T['cs_n']=T.ncalled; 
def build(side):
    key='batter_c' if side=='hit' else 'pitcher_c'
    g=T.groupby([key,'season']).agg(npa=('rho_ref','size'),tk=('ntaken','sum'),cs=('ncalled','sum'),kbb=('kbb','mean'),dre=('dre','mean'),
        x_run=('rho_ref','mean'),x_kbb=('kbb_ref','mean')).reset_index().rename(columns={key:'pid'})
    # taken-pitch-weighted x for cs: need sum(cs_ref*ntaken)/tk
    t=T.assign(w=T.cs_ref*T.ntaken).groupby([key,'season']).w.sum().reset_index().rename(columns={key:'pid'})
    g=g.merge(t,on=['pid','season']); g['x_cs']=g.w/g.tk.clip(lower=1); g['y_cs']=g.cs/g.tk.clip(lower=1)
    return g[(g.npa>=300)&(g.tk>=300)]
def fe_slope(g,y,x,w,B=400,seed=3):
    """within-player (fixed effects) weighted slope of y on x; bootstrap resamples players (multinomial multiplicities)."""
    r=np.random.default_rng(seed)
    d=g[['pid',y,x,w]].copy(); d=d[d.groupby('pid').pid.transform('size')>=2]
    ww=d[w].values; pid=pd.factorize(d.pid.values)[0]; k=pid.max()+1
    m=np.bincount(pid,weights=ww,minlength=k)
    xb=np.bincount(pid,weights=ww*d[x].values,minlength=k)/m; yb=np.bincount(pid,weights=ww*d[y].values,minlength=k)/m
    xt=d[x].values-xb[pid]; yt=d[y].values-yb[pid]
    sxy=np.bincount(pid,weights=ww*xt*yt,minlength=k); sxx=np.bincount(pid,weights=ww*xt*xt,minlength=k)
    b0=sxy.sum()/sxx.sum(); bs=[]
    for _ in range(B):
        mult=np.bincount(r.integers(0,k,k),minlength=k); bs.append((mult*sxy).sum()/(mult*sxx).sum())
    return b0,np.percentile(bs,2.5),np.percentile(bs,97.5),np.sqrt(sxx.sum()/ww.sum()),len(d),k
TEST=[]
for side in ['hit','pit']:
    g=build(side)
    for y,x,w,lab,lam in [('y_cs','x_cs','tk','called-strike share of taken pitches',1.0),('kbb','x_kbb','npa','(K - unintentional BB) per PA',1.0),('dre','x_run','npa','run value per PA (batting-side dre)',1.0)]:
        b,lo,hi,sdx,n,npl=fe_slope(g,y,x,w)
        TEST.append(dict(side=side,outcome=lab,beta=b,lo=lo,hi=hi,after_full_adjust=b-lam,after_lo=lo-lam,after_hi=hi-lam,sd_x_within=sdx,n_seasons=n,n_players=npl))
        P(f'  {side:3s} {lab:42s}: slope of player value on held-out umpire exposure (player fixed effects) before adjustment {b:.2f} [{lo:.2f},{hi:.2f}]; after the full adjustment {b-lam:.2f} [{lo-lam:.2f},{hi-lam:.2f}]; within-player SD of exposure {sdx:.4f}; {n} player-seasons, {npl} players')
pd.DataFrame(TEST).to_csv(f'{OUTD}/adjust_test.csv',index=False)
# time split calibration: lambda from 2015-19, applied to 2021-25
P('--- calibrated adjustment: lambda fitted on 2015-2019, residual slope on 2021-2025')
CAL2=[]
for side in ['hit','pit']:
    g=build(side)
    for y,x,w,lab in [('y_cs','x_cs','tk','called-strike share'),('kbb','x_kbb','npa','K-BB per PA'),('dre','x_run','npa','run value per PA')]:
        a=g[g.season<=2019]; b_=g[g.season>=2021]
        la,lola,hia,_,_,_=fe_slope(a,y,x,w,B=200)
        gb=b_.copy(); gb['yadj']=gb[y]-la*gb[x]
        b1,lo1,hi1,_,n1,_=fe_slope(b_,y,x,w,B=200); b2,lo2,hi2,_,_,_=fe_slope(gb,'yadj',x,w,B=200)
        b3,lo3,hi3,_,_,_=fe_slope(b_.assign(yfull=b_[y]-b_[x]),'yfull',x,w,B=200)
        CAL2.append(dict(side=side,outcome=lab,lambda_2015_19=la,lam_lo=lola,lam_hi=hia,slope_2021_25_before=b1,before_lo=lo1,before_hi=hi1,after_calibrated=b2,cal_lo=lo2,cal_hi=hi2,after_full=b3,full_lo=lo3,full_hi=hi3))
        P(f'  {side:3s} {lab:22s}: lambda(2015-19)={la:.2f} [{lola:.2f},{hia:.2f}]; 2021-25 slope before {b1:.2f} [{lo1:.2f},{hi1:.2f}], after calibrated adj {b2:.2f} [{lo2:.2f},{hi2:.2f}], after full (lambda=1) adj {b3:.2f} [{lo3:.2f},{hi3:.2f}]')
pd.DataFrame(CAL2).to_csv(f'{OUTD}/adjust_calibrated.csv',index=False)
open(f'{OUTD}/a3_log.txt','w').write('\n'.join(lines))
