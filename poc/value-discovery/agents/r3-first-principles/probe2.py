"""Second tiny probe (fit seasons 2010-2014). Run from worktree root under nice -n 19.
A2: event win values standardised to ONE common state mix. H: curvature of the win curve for a hitter's game.
L: 'limbo' spells of regulars (3-8 team games missed between appearances)."""
import numpy as np, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
cols = ["season","gid","date","inning","top_bot","batteam","pitteam","batter","pa","runs","re_pre","dre","dwe","li",
        "score_v","score_h","single","double","triple","hr","k","walk","iw","hbp","gdp","s_pre"]
df = pd.concat([pd.read_parquet(f"{W}/events/{y}.parquet", columns=cols) for y in range(2010, 2015)], ignore_index=True)
p = df[(df.pa == 1) & (df.iw == 0)].copy()
p["ev"] = np.select([p.hr==1, p.triple==1, p.double==1, p.single==1, p.walk==1, p.hbp==1, p.k==1, p.gdp==1],
                    ["HR","3B","2B","1B","BB","BB","K","GDP"], default="OUT")
p["lead"] = np.where(p.top_bot==0, p.score_v - p.score_h, p.score_h - p.score_v)
p["lb"] = np.clip(p.lead, -4, 4); p["ib"] = np.clip(p.inning, 1, 9); p["bo"] = (p.re_pre*4).round()  # base-out proxy via RE level
cell = ["ib","top_bot","lb","bo"]
wts = p.groupby(cell).size().rename("w")
m = p.groupby(cell + ["ev"]).agg(dwe=("dwe","mean"), dre=("dre","mean"), n=("dwe","size")).reset_index()
m = m[m.n >= 5].join(wts, on=cell)
print("A2. win and run value per event, every event weighted to the SAME league mix of game states")
rows = []
for e, g in m.groupby("ev"):
    cov = g.w.sum()/wts.sum()
    rows.append((e, np.average(g.dwe, weights=g.w), np.average(g.dre, weights=g.w), cov))
t = pd.DataFrame(rows, columns=["ev","dwe","dre","state_coverage"]).set_index("ev")
t["dwe_vs_out"] = t.dwe - t.loc["OUT","dwe"]; t["dre_vs_out"] = t.dre - t.loc["OUT","dre"]
t["runs_per_win_vs_out"] = t.dre_vs_out / t.dwe_vs_out
print(t.round(4).to_string())
# bootstrap by game for the HR-vs-BB and K-vs-OUT contrasts
rng = np.random.default_rng(7)
gids = p.gid.unique(); gi = pd.Series(np.arange(len(gids)), index=gids); p["g"] = gi.loc[p.gid].values % 50
def contrast(sub):
    mm = sub.groupby(cell + ["ev"]).agg(dwe=("dwe","mean"), dre=("dre","mean"), n=("dwe","size")).reset_index()
    mm = mm[mm.n >= 5].join(wts, on=cell)
    a = mm.groupby("ev").apply(lambda g: pd.Series({"dwe": np.average(g.dwe, weights=g.w), "dre": np.average(g.dre, weights=g.w)}), include_groups=False)
    r = lambda e: (a.loc[e,"dre"]-a.loc["OUT","dre"])/(a.loc[e,"dwe"]-a.loc["OUT","dwe"])
    return r("HR"), r("BB"), r("1B"), r("2B"), (a.loc["K","dwe"]-a.loc["OUT","dwe"]) - (a.loc["K","dre"]-a.loc["OUT","dre"])/10.45
bs = []
grp = {k: v for k, v in p.groupby("g")}
for b in range(40):
    pick = rng.integers(0, 50, 50)
    bs.append(contrast(pd.concat([grp[k] for k in pick])))
bs = np.array(bs)
for i, lab in enumerate(["RPW HR","RPW BB","RPW 1B","RPW 2B","K win cost beyond its run cost (wins/K)"]):
    print("   %s: %.4f  90%% block-bootstrap (50 game blocks, 40 draws) [%.4f, %.4f]" % (lab, contrast(p)[i], *np.quantile(bs[:,i],[.05,.95])))
d = bs[:,0]-bs[:,1]; print("   RPW(HR) - RPW(BB): %.3f [%.3f, %.3f]" % (contrast(p)[0]-contrast(p)[1], *np.quantile(d,[.05,.95])))

# H: team win prob by runs scored, and a hitter's concavity term
last = df.groupby("gid").tail(1)
fv = (last.score_v + np.where(last.top_bot==0, last.runs, 0)).values; fh = (last.score_h + np.where(last.top_bot==1, last.runs, 0)).values
R = np.concatenate([fv, fh]); Wn = np.concatenate([fv > fh, fh > fv]).astype(float)
wc = pd.Series(Wn).groupby(np.clip(R, 0, 15)).mean(); fr = pd.Series(R).clip(0,15).value_counts(normalize=True).sort_index()
d2 = wc.diff().diff().shift(-1)
print("\nH. P(win | runs scored 0..10):", wc.round(3).tolist()[:11])
print("   frequency-weighted mean second difference of the win curve: %.4f per run^2" % np.nansum(d2*fr))
print("   => a hitter whose per-game run-value variance is 1 SD (0.23) above peers at the same mean: %.3f wins per 150 games" % (0.5*np.nansum(d2*fr)*0.23*150))

# L: limbo spells
pg = df[df.pa==1].groupby(["season","batteam","gid","date","batter"]).size().rename("pa").reset_index()
tg = pg[["season","batteam","gid","date"]].drop_duplicates().sort_values(["season","batteam","date","gid"])
tg["gno"] = tg.groupby(["season","batteam"]).cumcount()
pg = pg.merge(tg, on=["season","batteam","gid","date"]).sort_values(["season","batteam","batter","gno"])
pg["prev"] = pg.groupby(["season","batteam","batter"]).gno.shift(1); pg["gap"] = pg.gno - pg.prev - 1
tot = pg.groupby(["season","batteam","batter"]).pa.sum().rename("tpa").reset_index()
pg = pg.merge(tot, on=["season","batteam","batter"])
reg = pg[pg.tpa >= 350]
for lo, hi in [(1,2),(3,8),(9,14),(15,200)]:
    s = reg[(reg.gap>=lo)&(reg.gap<=hi)]
    print("L. regulars (>=350 PA with team): spells of %d-%d team games missed: %.1f per team-season, %.0f games" % (lo, hi, len(s)/150, s.gap.sum()/150))
