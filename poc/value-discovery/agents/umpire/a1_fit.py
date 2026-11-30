"""Step 2: fit umpire-season effects (full season, and odd/even game halves) on four outcomes.
 cs  : called-strike share of taken pitches (B/C)   [pitch level; controls: count x season, batter-season, pitcher-season, park-season]
 k   : strikeout per PA                              [PA level; controls: season, batter-season, pitcher-season, park-season]
 ubb : unintentional walk per PA (HBP excluded)      [same]
 rpa : runs per PA in the game (both teams)          [game level; controls: team-season (both teams), park-season]
Ridge ALS (small ridge on umpire effects, so they are close to raw; shrinkage happens later by empirical Bayes)."""
import numpy as np, pandas as pd, scipy.sparse as sp, scipy.linalg as sl, time
from lib import *
t0=time.time()
pa=load_pa(['gid','date','site','batter','pitcher','umphome','season','k','walk','iw']); pa=add_half(pa)
ump_names=pa.attrs['umphome']; gids=pa.attrs['gid']
season=pa.season.values; half=pa.half.values; ucode=pa.umphome_c.values; gcode=pa.gid_c.values
bs=codes(pa.batter_c.values,season); ps=codes(pa.pitcher_c.values,season); ks=codes(pa.site_c.values,season)
ush=codes(ucode,season,half); usf=codes(ucode,season)
out=[]
def meta(code_arr):
    f=pd.DataFrame({'code':code_arr,'u':ucode,'season':season,'half':half,'g':gcode}).drop_duplicates(['code','g'])
    g=f.groupby('code').agg(u=('u','first'),season=('season','first'),half=('half','first'),ngames=('g','size')).reset_index()
    g['ump']=ump_names[g.u.values]; return g.drop(columns='u')
mh=meta(ush); mf=meta(usf)

def run_pa(y, outcome):
    for kind,uc,m in (('full',usf,mf),('half',ush,mh)):
        mu,th,fit=als(y,[codes(season),bs,ps,ks,uc],[0,30,30,300,10],iters=20)
        e=m.copy(); e['effect']=th[4][e.code.values]
        n=np.bincount(uc,minlength=len(e)); e['n']=n[e.code.values]; e['outcome']=outcome; e['kind']=kind
        out.append(e.drop(columns='code'))
    print(outcome,'done',round(time.time()-t0),flush=True)

# ---- pitch level (wait: pitch-level before pa-level so ordering matches)
pit=pd.read_parquet(f'{SC}/pitch.parquet')
pg=pit.pa_global.values; yc=pit.c.values.astype(np.float32)
cnt=(pit.b.values*3+pit.s.values).astype(np.int32)
seas_p=season[pg]
cs_cnt=codes(cnt,seas_p); b2=bs[pg]; p2=ps[pg]; k2=ks[pg]
for kind,uc,m in (('full',usf,mf),('half',ush,mh)):
    mu,th,fit=als(yc,[cs_cnt,b2,p2,k2,uc[pg]],[0,50,50,500,20],iters=15)
    e=m.copy(); e['effect']=th[4][e.code.values]
    n=np.bincount(uc[pg],minlength=len(e)); e['n']=n[e.code.values]; e['outcome']='cs'; e['kind']=kind
    out.append(e.drop(columns='code'))
print('cs done',round(time.time()-t0),flush=True)
del pit,cs_cnt,b2,p2,k2,yc
run_pa(pa.k.values.astype(np.float32),'k')
run_pa(((pa.walk.values==1)&(pa.iw.values==0)).astype(np.float32),'ubb')

# ---- game level runs per PA (gameinfo true runs; weights = PAs)
gi=pd.read_csv(f'{W}/retrosheet/gameinfo.zip',usecols=['gid','visteam','hometeam','site','umphome','vruns','hruns','gametype','season'],low_memory=False)
gi=gi[(gi.season>=1998)&(gi.gametype=='regular')].copy()
gi['runs']=pd.to_numeric(gi.vruns,errors='coerce')+pd.to_numeric(gi.hruns,errors='coerce')
gk=pd.DataFrame({'gid':gids[gcode],'half':half}).groupby('gid').agg(npa=('half','size'),half=('half','first')).reset_index()
gi=gi.merge(gk,on='gid').dropna(subset=['runs'])
gi['y']=gi.runs/gi.npa
gi.to_parquet(f'{SC}/games.parquet')
def game_fit(kind,lam_team=15,lam_park=40,lam_ump=5):
    n=len(gi); w=gi.npa.values.astype(float)
    tcodes=pd.factorize(pd.concat([gi.hometeam+gi.season.astype(str),gi.visteam+gi.season.astype(str)]))[0]
    th,tv=tcodes[:n],tcodes[n:]
    kc=codes(gi.site.values,gi.season.values)
    if kind=='full': uc=codes(gi.umphome.values,gi.season.values)
    else: uc=codes(gi.umphome.values,gi.season.values,gi.half.values)
    sc=codes(gi.season.values)
    blocks=[];off=0;offs={}
    def mat(c,k):
        return sp.csr_matrix((np.ones(n),(np.arange(n),c)),shape=(n,k))
    Xt=mat(th,tcodes.max()+1)+mat(tv,tcodes.max()+1); Xk=mat(kc,kc.max()+1); Xu=mat(uc,uc.max()+1); Xs=mat(sc,sc.max()+1)
    X=sp.hstack([Xs,Xt,Xk,Xu]).tocsr()
    pen=np.concatenate([np.zeros(Xs.shape[1]),np.full(Xt.shape[1],lam_team),np.full(Xk.shape[1],lam_park),np.full(Xu.shape[1],lam_ump)])
    Wd=sp.diags(w); A=(X.T@Wd@X).toarray()+np.diag(pen); b=X.T@(w*gi.y.values)
    beta=sl.solve(A,b,assume_a='pos')
    bu=beta[-Xu.shape[1]:]
    f=pd.DataFrame({'code':uc,'ump':gi.umphome.values,'season':gi.season.values,'half':gi.half.values,'gid':gi.gid.values})
    g=f.groupby('code').agg(ump=('ump','first'),season=('season','first'),half=('half','first'),ngames=('gid','nunique')).reset_index()
    g['effect']=bu[g.code.values]; g['n']=np.bincount(uc,weights=w)[g.code.values]; g['outcome']='rpa'; g['kind']=kind
    return g.drop(columns='code')
out.append(game_fit('full')); out.append(game_fit('half'))
print('rpa done',round(time.time()-t0),flush=True)
E=pd.concat(out,ignore_index=True)
# center each outcome-kind-season at the (n-weighted) mean so effects are relative to that season's average umpire
E['effect']=E.effect-E.groupby(['outcome','kind','season']).effect.transform(lambda s: np.average(s,weights=E.loc[s.index,'n']))
import os; os.makedirs(OUTD,exist_ok=True)
E.to_parquet(f'{SC}/ump_effects.parquet'); print(E.groupby(['outcome','kind']).agg(rows=('effect','size'),sd=('effect','std')).to_string())
