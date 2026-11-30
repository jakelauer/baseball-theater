"""Step 6: higher-power held-out slope test of the neutral adjustment.
Reference umpire effects come only from 1998-2014. Test seasons 2015-2025 (2020 out), on every pitch / PA worked by an umpire with a reference.
slope = how much a unit of the umpire's reference effect shows up in the test-season outcome, after removing batter-season, pitcher-season,
park-season (and count) effects (Frisch-Waugh via ridge ALS), cluster bootstrap over umpires.
Adjusting by lambda subtracts lambda * reference; the residual slope is slope - lambda. lambda=1 is the 'full' (uncalibrated) adjustment;
lambda_hat is fitted on 2015-2019 and the residual slope read on 2021-2025."""
import numpy as np, pandas as pd, json
from lib import *
S=json.load(open(f'{OUTD}/a2_summary.json')); dbar=S['runvalue']['ball_minus_strike']; tkpa=S['runvalue']['tk_per_pa']
F=pd.read_parquet(f'{SC}/full_shrunk.parquet')
pa=load_pa(['gid','season','umphome','batter','pitcher','site','dre','k','walk','iw'])
un=pa.attrs['umphome']; tr=F[F.season<=2014]
def ref(o):
    f=tr[tr.outcome==o]; g=f.assign(w=f.effect*f.n).groupby('ump').agg(sw=('w','sum'),n=('n','sum')); g=g[g.n>=5000]; return (g.sw/g.n)
R={o:pd.Series(ref(o)).reindex(un).values for o in ['cs','k','ubb']}
pa['cs_ref']=R['cs'][pa.umphome_c.values]; pa['k_ref']=R['k'][pa.umphome_c.values]; pa['ubb_ref']=R['ubb'][pa.umphome_c.values]
T=pa[(pa.season>=2015)&(pa.season!=2020)&pa.cs_ref.notna()&pa.k_ref.notna()&pa.ubb_ref.notna()].reset_index(drop=True)
print('PAs with reference umpire:',len(T),flush=True)
P_lines=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); P_lines.append(s)
def slope_blocks(y,x,controls,ucl,B=500,seed=11):
    ry=y-als(y,controls['f'],controls['l'],iters=12)[2]; rx=x-als(x,controls['f'],controls['l'],iters=12)[2]
    ry=ry.astype(np.float64); rx=rx.astype(np.float64)
    k=ucl.max()+1; sxy=np.bincount(ucl,weights=rx*ry,minlength=k); sxx=np.bincount(ucl,weights=rx*rx,minlength=k)
    return sxy,sxx
def summarize(sxy,sxx,B=1000,seed=5):
    r=np.random.default_rng(seed); k=len(sxy); b0=sxy.sum()/sxx.sum(); bs=[]
    for _ in range(B):
        m=np.bincount(r.integers(0,k,k),minlength=k); bs.append((m*sxy).sum()/(m*sxx).sum())
    return b0,np.array(bs)
season=T.season.values; ucl=pd.factorize(T.umphome_c.values)[0]
bs_=codes(T.batter_c.values,season); ps_=codes(T.pitcher_c.values,season); ks_=codes(T.site_c.values,season)
OUT=[]
def run(label,y,x,controls,subsets):
    res={}
    for nm,msk in subsets.items():
        sxy,sxx=slope_blocks(y[msk],x[msk],{'f':[c[msk] for c in controls['f']],'l':controls['l']},pd.factorize(ucl[msk])[0])
        res[nm]=summarize(sxy,sxx)
    return res
subs={'2015-2019':(season<=2019),'2021-2025':(season>=2021),'2015-2025':np.ones(len(T),bool)}
# ---- outcomes
ds={}
# (a) PA level: K-BB, run value
ykbb=(T.k.values-((T.walk.values==1)&(T.iw.values==0))).astype(np.float32); xkbb=(T.k_ref-T.ubb_ref).values.astype(np.float32)
ydre=T.dre.values.astype(np.float32); xrun=(-T.cs_ref*tkpa*dbar).values.astype(np.float32)
ctrl_pa={'f':[bs_,ps_,ks_,codes(season)],'l':[40,40,300,0]}
for lab,y,x in [('K - unintentional BB per PA',ykbb,xkbb),('run value per PA (batting-side RE change)',ydre,xrun)]:
    res=run(lab,y,x,ctrl_pa,subs); ds[lab]=res
# (b) pitch level called strike (needs pitch table)
pit=pd.read_parquet(f'{SC}/pitch.parquet'); allseason=pa.season.values
pg=pit.pa_global.values; keep=np.zeros(len(pa),bool); idx=np.where(((pa.season>=2015)&(pa.season!=2020)&pa.cs_ref.notna()&pa.k_ref.notna()&pa.ubb_ref.notna()).values)[0]
pos=-np.ones(len(pa),int); pos[idx]=np.arange(len(idx)); m=pos[pg]>=0; pit=pit[m]; pp=pos[pg[m]]
yc=pit.c.values.astype(np.float32); xc=T.cs_ref.values[pp].astype(np.float32); cs_s=season[pp]
ctrl_p={'f':[codes((pit.b.values*3+pit.s.values).astype(np.int32),cs_s),bs_[pp],ps_[pp],ks_[pp]],'l':[0,50,50,500]}
subs_p={'2015-2019':(cs_s<=2019),'2021-2025':(cs_s>=2021),'2015-2025':np.ones(len(pp),bool)}
sxys={}
res={}
for nm,msk in subs_p.items():
    sxy,sxx=slope_blocks(yc[msk],xc[msk],{'f':[c[msk] for c in ctrl_p['f']],'l':ctrl_p['l']},pd.factorize(ucl[pp][msk])[0])
    res[nm]=summarize(sxy,sxx)
ds['called-strike share of taken pitches']=res
rows=[]
for lab,res in ds.items():
    b_a,bs_a=res['2015-2019']; b_b,bs_b=res['2021-2025']; b_c,bs_c=res['2015-2025']
    lam=b_a
    after=b_b-lam; sd_after=np.sqrt(bs_a.var()+bs_b.var())
    row=dict(outcome=lab,slope_2015_25=b_c,lo=np.percentile(bs_c,2.5),hi=np.percentile(bs_c,97.5),
        lambda_2015_19=lam,lam_lo=np.percentile(bs_a,2.5),lam_hi=np.percentile(bs_a,97.5),
        slope_2021_25_before=b_b,before_lo=np.percentile(bs_b,2.5),before_hi=np.percentile(bs_b,97.5),
        after_calibrated=after,after_lo=after-1.96*sd_after,after_hi=after+1.96*sd_after,
        after_full_lambda1=b_b-1,full_lo=np.percentile(bs_b,2.5)-1,full_hi=np.percentile(bs_b,97.5)-1)
    rows.append(row)
    P(f'{lab}: slope on held-out umpire effect (2015-25) {b_c:.2f} [{row["lo"]:.2f},{row["hi"]:.2f}]; lambda from 2015-19 {lam:.2f} [{row["lam_lo"]:.2f},{row["lam_hi"]:.2f}]; 2021-25 slope before adjusting {b_b:.2f} [{row["before_lo"]:.2f},{row["before_hi"]:.2f}]; after calibrated adjustment {after:.2f} [{row["after_lo"]:.2f},{row["after_hi"]:.2f}]; after full (lambda=1) adjustment {b_b-1:.2f} [{row["full_lo"]:.2f},{row["full_hi"]:.2f}]')
pd.DataFrame(rows).to_csv(f'{OUTD}/heldout_slope.csv',index=False)
open(f'{OUTD}/a5_log.txt','w').write('\n'.join(P_lines))
