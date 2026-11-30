"""Adversary check 2: independent per-play re-derivation of the mirror for two seasons (2015, 2023).
Own code for the leftover split and the allocation; compares to war-v21's per-player-game tables.
Uses only the prior study's tables (poc/war/credit.py pooled_tables) and war-v2's dp_table for the
double-play cell means (needed to define the double-play part), no v21 code."""
import pathlib, sys, zipfile, time
import numpy as np, pandas as pd
WT = pathlib.Path(".").resolve()
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
AG = WT/"poc/value-discovery/agents"
sys.path.insert(0, str(WT/"poc/war")); sys.path.insert(0, str(AG/"war-v2"))
import credit; credit.EV = WAR/"events"
t0=time.time()
t = credit.pooled_tables(list(range(1998,2026))); print("tables", time.time()-t0, flush=True)
# own double-play table (same definition as the lab: mean dre by (ev,state,gdp) minus by (ev,state); pooled all seasons)
D = pd.concat([pd.read_parquet(credit.EV/f"{y}.parquet", columns=["pa","ev","s_pre","gdp","dre"]) for y in range(1998,2026)], ignore_index=True)
D = D[D.pa==1]; cell = D.groupby(["ev","s_pre"]).dre.transform("mean")
dpt = (D.dre-cell).groupby([D.ev,D.s_pre,D.gdp]).mean(); del D
mp = pd.read_parquet(AG/"war-v21/scratch/m_pit.parquet"); mf = pd.read_parquet(AG/"war-v21/scratch/m_fld.parquet"); mt = pd.read_parquet(AG/"war-v21/scratch/m_team.parquet")
for y in (2015, 2023):
    d = pd.read_parquet(credit.EV/f"{y}.parquet")
    d = d.join(t["e_ev"], on=["ev","s_pre"]).join(t["off_ev"], on=["season","ev"])
    with zipfile.ZipFile(WAR/"retrosheet"/f"{y}plays.zip") as z:
        r = pd.read_csv(z.open(z.namelist()[0]), usecols=["gid","gametype","fseq","pivot","event","batter"], low_memory=False, encoding="latin-1")
    r = r[r.gametype=="regular"].reset_index(drop=True); assert len(r)==len(d)
    pa = d.pa.to_numpy()==1
    res = (d.dre - (d.e_ev+d.off_ev).where(pa,0).fillna(0)).to_numpy()
    runners = d[["br1_pre","br2_pre","br3_pre"]].notna().any(axis=1).to_numpy()
    key = pd.MultiIndex.from_arrays([d.ev,d.s_pre,d.gdp])
    dpres = np.where(pa & runners, key.map(dpt).to_numpy(dtype=float), 0.0); dpres = np.nan_to_num(dpres)
    # only cells where a gdp variant exists (else 0), as the lab does
    has = pd.MultiIndex.from_arrays([d.ev,d.s_pre,np.ones(len(d),dtype=d.gdp.dtype)]).isin(dpt.index)
    dpres = np.where(has, dpres, 0.0)
    M = np.where(pa, -res, 0.0)
    # classes (my own reading of the spec table)
    steal = ((d.sb2+d.sb3+d.sbh+d.cs2+d.cs3+d.csh+d.di)>0).to_numpy(); wp=(d.wp>0).to_numpy(); pb=(d.pb>0).to_numpy()
    pko=((d.pko1+d.pko2+d.pko3)>0).to_numpy()
    batt = pa & (steal | wp | pb | pko)
    # dp part to starter/pivot
    fs = pd.to_numeric(r.fseq, errors="coerce").fillna(0).astype(np.int64).astype(str)
    starter = np.array([int(s[0]) for s in fs]); starter = np.where(starter>0, starter, d.firstf.fillna(0).astype(int).to_numpy())
    err = np.column_stack([d[f"e{i}"].to_numpy()>0 for i in range(1,10)]); nerr=err.sum(1)
    ff = d.firstf.fillna(0).astype(int).to_numpy()
    fl = pa & ~batt
    dpv = np.where(fl, -dpres, 0.0); rest = np.where(fl, M-dpv, 0.0)
    # (a) the recipient classes are disjoint and exhaustive for the rest: error > outfielder > pot
    has_err = fl & (nerr>0); of = fl & ~has_err & np.isin(ff,[7,8,9]); pot = fl & ~has_err & ~of
    print(y, "PA %d | battery plays %d (%.1f runs of M) | dp plays %d | err %d | of %d | pot %d" % (pa.sum(), batt.sum(), M[batt].sum(), (dpv!=0).sum(), has_err.sum(), of.sum(), pot.sum()))
    # (b) compare totals against their team table
    tm = mt[mt.season==y]
    mine = dict(v_battery=M[batt].sum(), v_dp=dpv.sum(), v_err=rest[has_err].sum(), v_of=rest[of].sum(), v_pot=rest[pot].sum())
    for k,v in mine.items(): print("   %-10s mine %10.3f theirs %10.3f  diff %.2e" % (k, v, tm[k].sum(), v-tm[k].sum()))
    # (c) per-player check of 'of' piece: outfielder = f7/f8/f9 by firstf
    who = np.column_stack([d.pitcher.to_numpy()]+[d[f"f{p}"].to_numpy() for p in range(2,10)])
    idx = np.flatnonzero(of); p = ff[idx]
    mine_of = pd.DataFrame({"gid":d.gid.to_numpy()[idx],"player":who[idx,p-1],"v":rest[idx]}).groupby(["gid","player"]).v.sum()
    th = mf[(mf.season==y)&(mf.pos.isin([7,8,9]))].groupby(["gid","player"])["of"].sum()
    th = th[th!=0]
    j = pd.concat([mine_of.rename("mine"), th.rename("theirs")],axis=1).fillna(0)
    print("   outfielder piece per player-game: max abs diff %.2e over %d rows" % ((j.mine-j.theirs).abs().max(), len(j)))
    # (d) error piece
    ids=[]; 
    for i in range(9):
        m = has_err & err[:,i]
        ids.append(pd.DataFrame({"gid":d.gid.to_numpy()[m],"player":who[m,i],"v":(rest/np.maximum(nerr,1))[m]}))
    me = pd.concat(ids).groupby(["gid","player"]).v.sum()
    th = pd.concat([mf[(mf.season==y)&(mf.pos>1)].groupby(["gid","player"])["err"].sum(), mp[mp.season==y].groupby(["gid","player"])["err"].sum()]).groupby(level=[0,1]).sum(); th=th[th!=0]
    j = pd.concat([me.rename("mine"), th.rename("theirs")],axis=1).fillna(0); print("   error piece per player-game: max abs diff %.2e" % (j.mine-j.theirs).abs().max())
    # (e) is any mirror charged where the leftover is zero or where fielders can't have acted? share of M on plays w/o a named defender
    print("   share of |M| that is in the team pot: %.1f%%; on battery plays: %.1f%%" % (100*np.abs(rest[pot]).sum()/np.abs(M).sum(), 100*np.abs(M[batt]).sum()/np.abs(M).sum()))
    # (f) error plays: is the leftover systematically positive for the offence (extra bases on errors)?  charged to error fielder
    print("   mean leftover on error PA plays %.4f runs (n=%d); on OF-first plays %.4f (n=%d)" % (-rest[has_err].mean(), has_err.sum(), -rest[of].mean(), of.sum()))
