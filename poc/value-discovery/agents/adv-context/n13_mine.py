import pandas as pd, numpy as np
d=pd.read_parquet("poc/value-discovery/data/savant_pitch/2025.parquet",columns=['game_pk','at_bat_number','pitch_number','balls','strikes','events','launch_speed','launch_angle','delta_run_exp','batter','pitcher'])
d=d.sort_values(["game_pk","at_bat_number","pitch_number"])
# PA-level
k=["game_pk","at_bat_number"]
last=d.groupby(k).tail(1).set_index(k)
pa=last[["events","launch_speed","launch_angle","batter","pitcher"]].copy()
pa=pa[~pa.events.isin(["intent_walk","truncated_pa","catcher_interf"])&pa.events.notna()]
# linear weight: season mean of PA's own run value (sum of delta_run_exp over the PA's pitches), by event type (hitter side)
rv=d.groupby(k).delta_run_exp.sum()
pa["rv"]=rv.reindex(pa.index)
# batter-side sign: delta_run_exp in Savant is from the batting team's side
pa["lw"]=pa.groupby("events").rv.transform("mean")
# counts visited per PA
d=d.join(pa[["lw"]],on=k,how="inner")
d["c"]=d.balls.astype(str)+"-"+d.strikes.astype(str)
cs=d[["game_pk","at_bat_number","c","lw"]].drop_duplicates(["game_pk","at_bat_number","c"])
V=cs.groupby("c").lw.mean(); V00=V["0-0"]
# final count (count when ball in play was hit)
fin=d.groupby(k).tail(1).set_index(k)
pa["c"]=fin.c.reindex(pa.index)
bip=pa.events.isin(["field_out","single","double","triple","home_run","force_out","grounded_into_double_play","field_error","fielders_choice","double_play","fielders_choice_out","sac_fly","sac_bunt","sac_fly_double_play","triple_play"])&pa.launch_speed.notna()&pa.launch_angle.notna()
b=pa[bip].copy()
b["x"]=0.0
b["bin"]=(b.launch_speed//3).astype(int).astype(str)+"_"+(b.launch_angle//5).astype(int).astype(str)
g=b.groupby("bin").lw; s=g.transform("sum"); n=g.transform("count")
b["x"]=np.where(n>1,(s-b.lw)/(n-1).clip(lower=1),b.lw.mean())   # leave-one-out expected value
xbar=b.x.mean(); xc=b.groupby("c").x.mean(); b["xbar_c"]=b.c.map(xc); b["Vc"]=b.c.map(V)
b["battle"]=b.Vc-V00
full=b.battle+(b.xbar_c-b.Vc)+(b.x-b.xbar_c)+(b.lw-b.x)
print("identity max err vs lw-V00:",float((full-(b.lw-V00)).abs().max()))
alt=b.battle+(b.x-xbar)+(b.lw-b.x)
exc=alt-full
print("excess == Vc - xbar max err:",float((exc-(b.Vc-xbar)).abs().max()))
print("mean excess per BIP",exc.mean(),"SD per BIP",exc.std())
for role in ["pitcher","batter"]:
    s=b.groupby(role).agg(n=("lw","size"),ex=("Vc",lambda v:(v-xbar).sum()),battle=("battle","sum"))
    s=s[s.n>=100]
    print(role,"n",len(s),"SD excess (BIP only)",s.ex.std().round(2),"SD battle(BIP only)",s.battle.std().round(2),"corr",np.corrcoef(s.ex,s.battle)[0,1].round(2))
# is the excess really a "double count" or just a missing piece? league total of excess over BIP:
print("league sum of excess over BIP (runs)",exc.sum(), " ; sum of omitted in-play term",(b.xbar_c-b.Vc).sum())
# in-play term vs excess components
print("SD of (xbar_c - xbar) per BIP:",(b.xbar_c-xbar).std(),"SD of (xbar_c - Vc):",(b.xbar_c-b.Vc).std(),"SD Vc:",b.Vc.std())
print("---- centred excess (Vc - mean Vc over BIP), per player sums, all PA>=300 proxied by BIP>=150")
b["exc_c"]=b.Vc-b.Vc.mean()
allpa=pa.groupby("pitcher").size(); allb=pa.groupby("batter").size()
for role,tot in [("pitcher",allpa),("batter",allb)]:
    s=b.groupby(role).agg(n=("lw","size"),ex=("exc_c","sum"),ex_raw=("Vc",lambda v:(v-xbar).sum()))
    s["pa"]=tot.reindex(s.index); s=s[s.pa>=300]
    # battle over ALL PAs of that player (hitter-side sign: pitcher gets negative)
    pa["battle_all"]=pa.c.map(V)-V00
    bt=pa.groupby(role).battle_all.sum().reindex(s.index)
    print(role,len(s),"SD centred excess",s.ex.std().round(2),"p95",s.ex.abs().quantile(.95).round(2),"max",s.ex.abs().max().round(2),"SD battle(all PA)",bt.std().round(2),"corr(exc,battle)",np.corrcoef(s.ex,bt)[0,1].round(2),"| uncentred SD",s.ex_raw.std().round(1))
