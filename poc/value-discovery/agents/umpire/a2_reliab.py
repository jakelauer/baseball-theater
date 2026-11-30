"""Step 3: reliability, trend, shrinkage, run cost per game. Reads scratch/ump_effects.parquet (a1_fit.py)."""
import numpy as np, pandas as pd, json
from lib import *
E=pd.read_parquet(f'{SC}/ump_effects.parquet')
OUT={}; lines=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); lines.append(s)
UNIT={'cs':100,'k':100,'ubb':100,'rpa':100}   # reported in percentage points (cs,k,ubb) or runs per 100 PA
NAME={'cs':'called-strike share of taken pitches (pp)','k':'strikeouts per 100 PA','ubb':'unintentional walks per 100 PA','rpa':'runs per 100 PA'}
full=E[E.kind=='full'].copy(); half=E[E.kind=='half'].copy()
hw=half.pivot_table(index=['ump','season'],columns='half',values=['effect','n','ngames'],aggfunc='first')
rows=[]
shr={}
for o in ['cs','k','ubb','rpa']:
    h=half[half.outcome==o].pivot_table(index=['ump','season'],columns='half',values=['effect','n'],aggfunc='first').dropna()
    h=h[(h[('n',0)]>0)&(h[('n',1)]>0)]
    e0,e1,n0,n1=h[('effect',0)].values,h[('effect',1)].values,h[('n',0)].values,h[('n',1)].values
    hm=2/(1/n0+1/n1)
    ump=h.index.get_level_values(0).values
    ok=(h.index.get_level_values(1).values!=2020)&(n0>=500)&(n1>=500) if o!='rpa' else (h.index.get_level_values(1).values!=2020)&(n0>=500)&(n1>=500)
    # n thresholds: pa-level n counts PA / pitches; for rpa, n=PA in game set (about same scale)
    r=corr_boot(e0[ok],e1[ok],ump[ok],w=hm[ok],B=500)
    tau2=np.average((e0[ok]-np.average(e0[ok],weights=hm[ok]))*(e1[ok]-np.average(e1[ok],weights=hm[ok])),weights=hm[ok])
    s2=np.average((e0[ok]-e1[ok])**2*(n0[ok]*n1[ok]/(n0[ok]+n1[ok])),weights=hm[ok])   # noise var * n  (per-unit)
    OUT[o]=dict(split_half_r=r['r'],split_half_lo=r['r_lo'],split_half_hi=r['r_hi'],n_ump_seasons=int(ok.sum()),tau2=tau2,s2=s2,sd_true=float(np.sqrt(max(tau2,0))))
    shr[o]=(tau2,s2)
    P(f'[{o}] split-half odd/even game r = {r["r"]:.3f} [{r["r_lo"]:.3f},{r["r_hi"]:.3f}] over {int(ok.sum())} ump-seasons; true SD of a season-effect (from half covariance) = {np.sqrt(max(tau2,0))*100:.3f} ({NAME[o]})')
# ---- shrunk full-season effects
full['tau2']=full.outcome.map({o:shr[o][0] for o in shr}); full['s2']=full.outcome.map({o:shr[o][1] for o in shr})
full['shrink']=full.tau2/(full.tau2+full.s2/full.n.clip(lower=1))
full['shrunk']=full.effect*full.shrink
# ---- year to year and out-of-sample
for o in ['cs','k','ubb','rpa']:
    f=full[(full.outcome==o)&(full.season!=2020)&(full.n>=1500)]
    piv=f.pivot_table(index='ump',columns='season',values='effect'); npv=f.pivot_table(index='ump',columns='season',values='n')
    a=[];b=[];w=[];um=[]
    for s in range(1998,2025):
        if s in piv and s+1 in piv:
            m=piv[s].notna()&piv[s+1].notna()
            a+=piv.loc[m,s].tolist();b+=piv.loc[m,s+1].tolist();w+=np.minimum(npv.loc[m,s],npv.loc[m,s+1]).tolist();um+=piv.index[m].tolist()
    r=corr_boot(a,b,um,w=w,B=500); 
    OUT[o]['y2y_r']=r['r'];OUT[o]['y2y_lo']=r['r_lo'];OUT[o]['y2y_hi']=r['r_hi'];OUT[o]['y2y_n']=r['n']
    # out-of-sample: reference = n-weighted mean of the umpire's effects in all OTHER seasons
    tot_w=npv.sum(1);tot=(piv*npv).sum(1)
    xs=[];ys=[];ws=[];us=[]
    for s in piv.columns:
        m=piv[s].notna()
        wo=tot_w[m]-npv.loc[m,s]; ref=((tot[m]-piv.loc[m,s]*npv.loc[m,s])/wo)
        ok=wo>=5000
        xs+=ref[ok].tolist();ys+=piv.loc[m,s][ok].tolist();ws+=npv.loc[m,s][ok].tolist();us+=piv.index[m][ok].tolist()
    r2=corr_boot(xs,ys,us,w=ws,B=500)
    OUT[o]['loso_r']=r2['r'];OUT[o]['loso_lo']=r2['r_lo'];OUT[o]['loso_hi']=r2['r_hi'];OUT[o]['loso_slope']=r2['slope'];OUT[o]['loso_s_lo']=r2['s_lo'];OUT[o]['loso_s_hi']=r2['s_hi'];OUT[o]['loso_n']=r2['n']
    # train 1998-2014 -> test 2015-2025 (declared holdout)
    tr=piv.loc[:,[c for c in piv.columns if c<=2014]];trn=npv.loc[:,tr.columns]
    ref=(tr*trn).sum(1)/trn.sum(1); refn=trn.sum(1)
    xs=[];ys=[];ws=[];us=[]
    for s in [c for c in piv.columns if c>=2015]:
        m=piv[s].notna()&ref.notna()&(refn>=5000)
        xs+=ref[m].tolist();ys+=piv.loc[m,s].tolist();ws+=npv.loc[m,s].tolist();us+=piv.index[m].tolist()
    r3=corr_boot(xs,ys,us,w=ws,B=500)
    OUT[o]['hold_r']=r3['r'];OUT[o]['hold_lo']=r3['r_lo'];OUT[o]['hold_hi']=r3['r_hi'];OUT[o]['hold_slope']=r3['slope'];OUT[o]['hold_s_lo']=r3['s_lo'];OUT[o]['hold_s_hi']=r3['s_hi'];OUT[o]['hold_n']=r3['n']
    P(f'[{o}] year-to-year r = {r["r"]:.3f} [{r["r_lo"]:.3f},{r["r_hi"]:.3f}] (n={r["n"]} ump-season pairs); leave-one-season-out r = {r2["r"]:.3f} [{r2["r_lo"]:.3f},{r2["r_hi"]:.3f}] slope {r2["slope"]:.2f} [{r2["s_lo"]:.2f},{r2["s_hi"]:.2f}] (n={r2["n"]}); train 1998-2014 -> test 2015-25 r = {r3["r"]:.3f} [{r3["r_lo"]:.3f},{r3["r_hi"]:.3f}] slope {r3["slope"]:.2f} [{r3["s_lo"]:.2f},{r3["s_hi"]:.2f}] (n={r3["n"]})')
# ---- trend: spread of ump effects by era (noise-corrected)
P('--- true SD (noise-corrected) of umpire-season effects by era, cs outcome (pp of taken pitches)')
for lo,hi in [(1998,2004),(2005,2010),(2011,2016),(2017,2025)]:
    h=half[(half.outcome=='cs')&(half.season>=lo)&(half.season<=hi)&(half.season!=2020)].pivot_table(index=['ump','season'],columns='half',values=['effect','n']).dropna()
    h=h[(h[('n',0)]>500)&(h[('n',1)]>500)]
    e0,e1=h[('effect',0)].values,h[('effect',1)].values; wh=np.minimum(h[('n',0)].values,h[('n',1)].values)
    t2=np.average((e0-np.average(e0,weights=wh))*(e1-np.average(e1,weights=wh)),weights=wh)
    r=np.corrcoef(e0,e1)[0,1]
    OUT.setdefault('era',{})[f'{lo}-{hi}']=dict(sd_true_pp=float(np.sqrt(max(t2,0))*100),split_half_r=float(r),n=len(h))
    P(f'  {lo}-{hi}: true SD {np.sqrt(max(t2,0))*100:.2f} pp, split-half r {r:.2f}, n={len(h)} ump-seasons')
full.to_parquet(f'{SC}/full_shrunk.parquet')
# ---- run cost of one called strike vs ball, from count values (route B)
pa=load_pa(['gid','season','dre','k','walk','iw','cmask','ncalled','ntaken']); pit=pd.read_parquet(f'{SC}/pitch.parquet')
pit['season']=pa.season.values[pit.pa_global.values]
m=(pa.season.values>=1998)
V=np.zeros(12)
for c in range(12): V[c]=pa.dre.values[(pa.cmask.values>>c)&1==1].mean()
Vw=pa.dre.values[(pa.walk.values==1)&(pa.iw.values==0)].mean(); Vk=pa.dre.values[pa.k.values==1].mean()
P(f'count values (batter-side run expectancy change, mean over PAs that visit the count): 0-0 {V[0]:.3f}; walk {Vw:.3f}; strikeout {Vk:.3f}')
cnt=pit.b.values*3+pit.s.values
dist=np.bincount(cnt,minlength=12)/len(cnt)
D=np.zeros(12)
for b in range(4):
    for s in range(3):
        nb=Vw if b==3 else V[(b+1)*3+s]; ns=Vk if s==2 else V[b*3+s+1]
        D[b*3+s]=nb-ns   # runs gained by batting team if this taken pitch is a ball rather than a called strike
dbar=float((dist*D).sum()); P(f'average run value of calling a taken pitch a ball instead of a strike: {dbar:.4f} runs ({dbar*100:.1f} runs per 100 swaps)')
tk_per_pa=len(pit)/ (pa.season.values>=1998).sum(); tk_per_game=len(pit)/pa.gid_c.nunique()
P(f'taken pitches per PA {tk_per_pa:.3f}, per game {tk_per_game:.1f}')
OUT['runvalue']=dict(ball_minus_strike=dbar,tk_per_pa=tk_per_pa,tk_per_game=tk_per_game,by_count={f'{b}-{s}':[float(dist[b*3+s]),float(D[b*3+s])] for b in range(4) for s in range(3)})
# league series
ls=pit.groupby('season').c.mean(); 
ps=pa.groupby('season').agg(k=('k','mean'),ubb=('walk','mean'))
P('league taken-pitch called-strike share by season:',' '.join(f'{s}:{v*100:.1f}' for s,v in ls.items()))
OUT['league_cs']={int(s):float(v) for s,v in ls.items()}
# ---- route B vs route A: slope of runs per PA effect on cs effect across ump-seasons (full, shrunk-free)
a=full[full.outcome=='cs'].set_index(['ump','season']); b=full[full.outcome=='rpa'].set_index(['ump','season'])
j=a[['effect','n']].join(b[['effect','n']],lsuffix='_cs',rsuffix='_rpa',how='inner'); j=j[(j.n_cs>1500)&(j.season!=2020) if 'season' in j else (j.n_cs>1500)]
j=j[j.index.get_level_values(1)!=2020]
exp_per_cs=tk_per_pa*dbar   # runs per PA per 1.0 (=100pp) of cs share, sign: more strikes -> fewer runs
r=corr_boot(j.effect_cs.values,j.effect_rpa.values,j.index.get_level_values(0).values,w=j.n_rpa.values,B=500)
P(f'route A vs B: slope of runs/PA effect on cs effect = {r["slope"]:.3f} [{r["s_lo"]:.3f},{r["s_hi"]:.3f}] (route B predicts {-exp_per_cs:.3f}); r={r["r"]:.3f}')
OUT['route_check']=dict(slopeA=r['slope'],lo=r['s_lo'],hi=r['s_hi'],slopeB=-exp_per_cs,r=r['r'])
# SD across umpires of runs per game
pa_per_game=(pa.season.values>=1998).sum()/pa.gid_c.nunique()
for lab,col in [('route B (cs effect x run value), shrunk',None),('route A (direct game runs), shrunk','rpa')]:
    if col is None:
        f=full[(full.outcome=='cs')&(full.season!=2020)]
        # more called strikes (positive effect) -> fewer runs
        rg=-f.shrunk.values*tk_per_pa*dbar*pa_per_game; rr=-f.effect.values*tk_per_pa*dbar*pa_per_game
    else:
        f=full[(full.outcome=='rpa')&(full.season!=2020)]; rg=f.shrunk.values*pa_per_game; rr=f.effect.values*pa_per_game
    w=f.n.values
    sd_s=float(np.sqrt(np.average(rg**2,weights=w))); sd_r=float(np.sqrt(np.average(rr**2,weights=w)))
    P(f'  runs per game, {lab}: SD of ump-season effects {sd_s:.3f} (raw SD {sd_r:.3f}); extremes {rg.min():+.2f} to {rg.max():+.2f}')
    OUT.setdefault('runs_game',{})[lab]=dict(sd_shrunk=sd_s,sd_raw=sd_r,min=float(rg.min()),max=float(rg.max()))
json.dump(OUT,open(f'{OUTD}/a2_summary.json','w'),indent=1,default=float)
open(f'{OUTD}/a2_log.txt','w').write('\n'.join(lines))
