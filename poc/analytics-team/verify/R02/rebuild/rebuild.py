"""Blind rebuild of R02 from PREREG prose. Usage: python3 rebuild.py 2023"""
import sys, numpy as np, pandas as pd
yr = sys.argv[1]
assert yr in ("2023", "2024")
P = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/%s.parquet" % yr
cols = ["game_pk","game_type","at_bat_number","pitch_number","inning","inning_topbot","pitcher","pitch_type","release_speed","bat_score","fld_score","post_bat_score"]
d = pd.read_parquet(P, columns=cols)
d = d[d.game_type == "R"].drop(columns="game_type")
# drop games with <90% speed
ok = d.groupby("game_pk").release_speed.apply(lambda s: s.notna().mean() >= 0.9)
d = d[d.game_pk.isin(ok[ok].index)]
d = d.sort_values(["game_pk","at_bat_number","pitch_number"]).reset_index(drop=True)
d["top"] = (d.inning_topbot == "Top").astype(int)
# runs per half: from score change (true score), used only for lead / scoreless read
t = d[d.release_speed.notna()].copy()
t["half"] = t.inning * 2 - (1 - t.top) * 0 + (1 - t.top)  # top: 2i ; bottom: 2i+1 (ordering key)
t["half"] = t.inning * 2 + (1 - t.top)
# half pitch counts
hc = t.groupby(["game_pk","half"]).size().rename("n").reset_index()
hcd = {(g,h):n for g,h,n in hc.itertuples(index=False)}
# pitcher-innings
t["k"] = t.groupby(["game_pk","pitcher","half"]).cumcount()
t["before"] = t.groupby(["game_pk","pitcher"]).cumcount() - t.k  # pitches thrown by him before this half (his halves are contiguous? use cumcount of first pitch)
pi = t.groupby(["game_pk","pitcher","half"]).agg(inning=("inning","first"), top=("top","first"), n=("k","size"), first_ab=("at_bat_number","first"),
        lead=("fld_score","first"), bat=("bat_score","first")).reset_index()
pi["lead"] = (pi.lead - pi.bat).clip(-4,4)
# pitches before inning: cumulative thrown by pitcher in game before this half
pi = pi.sort_values(["game_pk","pitcher","half"])
pi["pc_before"] = pi.groupby(["game_pk","pitcher"]).n.cumsum() - pi.n
# the same side's previous half is half-2
pi["prev_n"] = pi.merge(pi[["game_pk","pitcher","half","n"]].assign(half=lambda x: x.half+2), on=["game_pk","pitcher","half"], how="left", suffixes=("","_p")).n_p.values
# first batter of the half: first at_bat_number of the half in all rows
fa = d.groupby(["game_pk","inning","top"]).at_bat_number.min().rename("half_first_ab").reset_index()
pi = pi.merge(fa, on=["game_pk","inning","top"])
pi = pi[pi.prev_n.notna() & (pi.first_ab == pi.half_first_ab)].copy()
# team's own batting half just before: for a top-half pitcher (home) -> bottom prev inning = half-1 ; bottom-half pitcher (away) -> top same inning = half-1.
# half key: top=2i, bottom=2i+1 ; the half immediately before is half-1 in both cases.
def sit(g,h): return hcd.get((g,h), np.nan)
pi["sit"]  = [sit(g,h-1) for g,h in zip(pi.game_pk,pi.half)]
pi["sit_future"] = [sit(g,h+1) for g,h in zip(pi.game_pk,pi.half)]   # his team's next turn at bat after this inning
pi["sit_past"]  = [sit(g,h-3) for g,h in zip(pi.game_pk,pi.half)]    # before his previous inning (prev inning is half-2, its sit half-3)
pi = pi[pi.sit.notna()]
# fastballs
fb = t[t.pitch_type.isin(["FF","SI","FC"])].copy()
# baseline: his mean speed for that type, k>=5 in OTHER halves of same game
mid = fb[fb.k >= 5].groupby(["game_pk","pitcher","pitch_type","half"]).release_speed.agg(["sum","count"]).reset_index()
tot = mid.groupby(["game_pk","pitcher","pitch_type"])[["sum","count"]].sum().rename(columns={"sum":"S","count":"C"}).reset_index()
mid = mid.merge(tot, on=["game_pk","pitcher","pitch_type"])
mid["bs"] = mid.S - mid["sum"]; mid["bc"] = mid.C - mid["count"]
# halves in which he has no k>=5 fastballs of that type still need baseline: handle by merging totals
fb = fb.merge(tot, on=["game_pk","pitcher","pitch_type"], how="left")
own = mid[["game_pk","pitcher","pitch_type","half","sum","count"]]
fb = fb.merge(own, on=["game_pk","pitcher","pitch_type","half"], how="left")
fb[["sum","count"]] = fb[["sum","count"]].fillna(0)
fb["bc"] = fb.C.fillna(0) - fb["count"]
fb["base"] = np.where(fb.bc >= 5, (fb.S - fb["sum"]) / fb.bc.where(fb.bc>0), np.nan)
fb["dev"] = fb.release_speed - fb.base
p1 = fb[fb.k == 0].groupby(["game_pk","pitcher","half"]).dev.first().rename("p1")
late = fb[(fb.k >= 10) & (fb.k <= 19)].groupby(["game_pk","pitcher","half"]).dev.mean().rename("late")
first5 = fb[fb.k <= 4].groupby(["game_pk","pitcher","half"]).dev.mean().rename("f5")
pi = pi.join(p1, on=["game_pk","pitcher","half"]).join(late, on=["game_pk","pitcher","half"]).join(first5, on=["game_pk","pitcher","half"])
pi["cell"] = (pi.inning.clip(upper=7).astype(str) + "_" + (pi.pc_before//15).clip(upper=6).astype(int).astype(str) + "_" +
              (pi.prev_n//8).clip(upper=4).astype(int).astype(str) + "_" + pi.lead.astype(int).astype(str))
bins = [-1,9,12,17,22,27,34,999]; rep = [7,11,15,20,25,31,40]
pi["dose"] = pd.cut(pi.sit, bins, labels=rep).astype(float)
pi["arm"] = np.where(pi.sit >= 28, "L", np.where(pi.sit <= 12, "S", ""))
gid = pi.game_pk.values
print(yr, "pitcher-innings", len(pi), "games", pi.game_pk.nunique(), "long", (pi.arm=="L").sum(), "short", (pi.arm=="S").sum())

def contrast(df, col, armcol):
    x = df[df[col].notna() & (df[armcol] != "")]
    L = x[x[armcol]=="L"]; S = x[x[armcol]=="S"]
    sm = S.groupby("cell")[col].agg(["mean","size"])
    Lc = L.groupby("cell")[col].agg(["sum","size"])
    j = Lc.join(sm, rsuffix="_s", how="inner")
    if len(j)==0: return np.nan, 0
    # long mean over kept long innings; short mean reweighted to long cell mix
    lm = j["sum"].sum()/j["size"].sum()
    sw = (j["mean"]*j["size"]).sum()/j["size"].sum()
    return lm - sw, int(j["size"].sum())

def dose(df):
    x = df[df.p1.notna()].copy()
    x["dm"] = x.groupby("cell").dose.transform("mean"); x["ym"] = x.groupby("cell").p1.transform("mean")
    xd = x.dose - x.dm; yd = x.p1 - x.ym
    den = (xd**2).sum()
    return 10*(xd*yd).sum()/den if den>0 else np.nan

def stats(df):
    r = {}
    r["size"], r["nlong"] = contrast(df, "p1", "arm")
    r["dose"] = dose(df)
    f = df.copy(); f["arm2"] = np.where(f.sit_future>=28,"L",np.where(f.sit_future<=12,"S",""))
    r["future"] = contrast(f, "p1", "arm2")[0]
    f["arm3"] = np.where(f.sit_past>=28,"L",np.where(f.sit_past<=12,"S",""))
    r["past"] = contrast(f, "p1", "arm3")[0]
    r["p11_20"] = contrast(df, "late", "arm")[0]
    r["first5"] = contrast(df, "f5", "arm")[0]
    return r
est = stats(pi)
games = pi.game_pk.unique(); rng = np.random.default_rng(7)
gi = {g: pi.index[pi.game_pk==g].values for g in games}
idx = pd.Series(range(len(pi)), index=pi.index)
bs=[]
pir = pi.reset_index(drop=True)
gidx = pir.groupby("game_pk").indices
gl = np.array(list(gidx.keys()))
for b in range(300):
    pick = rng.choice(gl, len(gl))
    ii = np.concatenate([gidx[g] for g in pick])
    bs.append(stats(pir.iloc[ii]))
bs = pd.DataFrame(bs)
for k,v in est.items():
    if k=="nlong": print("matched long pitch-1 n", v); continue
    lo,hi = np.nanpercentile(bs[k],[2.5,97.5]); print("%-8s %+.3f [%+.3f, %+.3f]"%(k,v,lo,hi))
