"""Adversary check 3: re-derive the team grade with my own targets and my own bootstrap.
WAR inputs are the lab's (v1, v2, v2.1 build outputs, via their library); targets N0 and N2x,
the per-team-season sums, RMSEs and paired bootstrap are my own code.  The mirror step's team effect is
ALSO re-derived from raw per-game leftovers (war-v2 offence rows), not from v21's tables."""
import sys, pathlib, json
import numpy as np, pandas as pd
WT = pathlib.Path(".").resolve(); AG = WT/"poc/value-discovery/agents"
sys.path.insert(0, str(AG/"war-v21")); sys.path.insert(0, str(AG/"war-v2"))
import v21; from v21 import v2
OUT = AG/"adv-warv21"/"scratch"
tg = pd.read_parquet(AG/"target-principles/scratch/team_game.parquet")
# ---------------- my targets
def pyth(rs, ra, g):
    x = ((rs+ra)/g)**0.287
    return 162*rs**x/(rs**x+ra**x)
def br_plus(h,tb,hr,bb,ab,sb,cs,gdp,roe,wpx,m):
    a = h+bb+roe-hr-cs-gdp
    b = m*(1.4*tb-0.6*h-3*hr+0.1*(bb+roe)+0.9*(sb+wpx-cs-gdp))
    c = ab-h-roe+cs+gdp
    return a*b/(b+c)+hr
def solve_m(f, tgt):
    lo,hi=0.3,3.0
    for _ in range(60):
        mid=(lo+hi)/2
        if f(mid)<tgt: lo=mid
        else: hi=mid
    return (lo+hi)/2
def line(df,p=""):
    return dict(h=df[p+"h"],tb=df[p+"tb"],hr=df[p+"hr"],bb=df[p+"walk"]+df[p+"hbp"],ab=df[p+"ab"],sb=df[p+"sb"],cs=df[p+"cs"],gdp=df[p+"gdp"],roe=df[p+"roe"],wpx=df[p+"wpx"])
cols=["h","tb","hr","walk","hbp","ab","sb","cs","gdp","roe","wpx"]
cols=cols+["a_"+c for c in cols]+["rs","ra","win"]
ts = tg.groupby(["season","team"])[cols].sum(); ts["g"]=tg.groupby(["season","team"]).size()
ts["pf"]=tg.groupby(["season","team"]).pf.mean()
mult={}
for y,d in ts.groupby(level=0):
    mult[y]=solve_m(lambda m: br_plus(**line(d),m=m).sum(), d.rs.sum())
ts["m"]=ts.index.get_level_values(0).map(mult)
ts["o_plus"]=br_plus(**line(ts),m=ts.m); ts["d_plus"]=br_plus(**line(ts,"a_"),m=ts.m)
# opponent ratings excluding games against the team itself
pair = tg.groupby(["season","team","opp"])[cols].sum()
tot = ts[cols]
rate_rows=[]
pr = pair.reset_index()
base = tot.reindex(pd.MultiIndex.from_frame(pr[["season","team"]])).to_numpy()
rest = pd.DataFrame(base-pr[cols].to_numpy(), columns=cols)
gpair = tg.groupby(["season","team","opp"]).size().to_numpy()
rest["g"] = ts.g.reindex(pd.MultiIndex.from_frame(pr[["season","team"]])).to_numpy()-gpair
m_ = pr.season.map(mult).to_numpy()
rr = br_plus(**line(rest),m=m_)/rest.g; ra_ = br_plus(**line(rest,"a_"),m=m_)/rest.g
orat = pd.DataFrame({"season":pr.season,"team":pr.opp,"opp":pr.team,"o_rs":rr.to_numpy(),"o_ra":ra_.to_numpy()}).set_index(["season","team","opp"])
x = tg[["season","team","opp"]].join(orat, on=["season","team","opp"])
avg = x.groupby(["season","team"])[["o_rs","o_ra"]].mean()
lgpg = ts.groupby(level=0).rs.sum()/ts.groupby(level=0).g.sum()
lgpg = ts.index.get_level_values(0).map(lgpg)
adj_o = ts.pf*avg.o_ra.reindex(ts.index)/lgpg; adj_d = ts.pf*avg.o_rs.reindex(ts.index)/lgpg
T = pd.DataFrame(index=ts.index)
T["real"]=ts.win/ts.g*162
T["N0"]=pyth(ts.rs/adj_o, ts.ra/adj_d, ts.g)
T["N2x"]=pyth(ts.o_plus/adj_o, ts.d_plus/adj_d, ts.g)
T["g"]=ts.g
T.to_parquet(OUT/"my_targets.parquet")
# compare with the lab's targets
sys.path.insert(0, str(AG/"target-principles")); import ladder as tp
theirs = tp.targets(tg, tp.League(tg), ["season","team"])
print("my N0 vs theirs, max abs %.2e; my N2x vs theirs max abs %.2e" % ((T.N0-theirs.N0).abs().max(), (T.N2x-theirs.N2x).abs().max()))
# ---------------- WAR predictions
R = v21.Rows21(); games = T.g
preds={}
lad = v21.ladder()
preds["v1"] = v2.team_pred(v21.build21(R, v21.V1), games).reindex(T.index)
preds["v2"] = v2.team_pred(v21.build21(R, lad[0][1]), games).reindex(T.index)
steps=[]
for n,c in lad[1:]:
    preds[n] = v2.team_pred(v21.build21(R, c), games).reindex(T.index)
names=[n for n,_ in lad]
preds["v2.1"]=preds[names[-1]]
print("team-total change per step vs previous (max abs wins/162):")
prev="v2"
for n in names[1:]:
    print("   %-70s %.3e" % (n[:70], (preds[n]-preds[prev]).abs().max())); prev=n
# ---------------- my own re-derivation of the mirror's team effect from war-v2's offence rows
xb = pd.read_parquet(AG/"war-v2/scratch/extras_bat.parquet")
gm = pd.read_parquet(AG/"war-v2/scratch/games.parquet").set_index("gid")
lo = (xb.br_pa+xb.br_dp+xb.br_alone).groupby([xb.gid,xb.team]).sum().reset_index(name="lo")
oppt = np.where(lo.team.values==gm.hometeam.reindex(lo.gid).values, gm.visteam.reindex(lo.gid).values, gm.hometeam.reindex(lo.gid).values)
lo["opp"]=oppt; lo["season"]=gm.season.reindex(lo.gid).values
opp_lo = lo.groupby(["season","opp"]).lo.sum().rename_axis(["season","team"])
# plate appearances faced per team-season
pa_f = tg.groupby(["season","team"]).a_pa.sum()
leag = opp_lo.groupby(level=0).sum()
rate = opp_lo.groupby(level=0).sum()/pa_f.groupby(level=0).sum()
mir = -(opp_lo.reindex(T.index).fillna(0) - pa_f.reindex(T.index)*rate.reindex(T.index.get_level_values(0)).to_numpy())
conv = pd.Series(T.index.get_level_values(0).map(1.0/(R.c.rpw + R.c.r_hi*R.c.b_struct)).to_numpy(), index=T.index)
mine21 = preds["v2"] + mir*conv*162/T.g
print("my independent v2.1 team prediction vs the lab's: max abs gap %.3e wins/162 (mean abs %.3e)" % ((mine21-preds["v2.1"]).abs().max(), (mine21-preds["v2.1"]).abs().mean()))
# ---------------- BR (published, per stint, aggregate use only)
fs = pd.read_parquet(AG/"full-season/scratch/team.parquet").set_index(["season","team"]).reindex(T.index)
preds["BR"] = (0.5-v2.REP_WINPCT)*162 + (fs.rb_WAR+fs.rp_WAR)*162/fs.g_site
print("BR join rows missing:", int(preds["BR"].isna().sum()), "of", len(T))
# ---------------- grade
season = T.index.get_level_values(0).to_numpy()
test = (season>=2015)&(season!=2020); train = season<=2014
rm = lambda e: float(np.sqrt(np.mean(e**2)))
rng = np.random.default_rng(777)
res={}
for lab,mask in (("2015-25",test),("1998-2014",train)):
    for t in ("N0","N2x","real"):
        for s in ("v1","v2","v2.1","BR"):
            res[f"{lab}|{s}|{t}"]=rm((preds[s]-T[t]).to_numpy()[mask])
    for t in ("N0","N2x","real"):
        for a,b in (("v2.1","v2"),("v2.1","BR"),("v2.1","v1")):
            ea=(preds[a]-T[t]).to_numpy()[mask]; eb=(preds[b]-T[t]).to_numpy()[mask]
            bs=[rm(ea[i])-rm(eb[i]) for i in (rng.integers(0,len(ea),len(ea)) for _ in range(2000))]
            res[f"{lab}|{a}-{b}|{t}"]=(round(rm(ea)-rm(eb),3), round(float(np.percentile(bs,2.5)),3), round(float(np.percentile(bs,97.5)),3))
for k,v in res.items(): print(k, v if isinstance(v,tuple) else round(v,3))
# calibration slope of real on predicted
for s in ("v2","v2.1","BR"):
    p=(preds[s]-81).to_numpy()[test]; r=(T.real-81).to_numpy()[test]; print("slope",s, round(float((p*r).sum()/(p*p).sum()),3))
pd.DataFrame(preds).to_parquet(OUT/"preds.parquet")
