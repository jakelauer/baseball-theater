"""League facts: who challenges, how often they win, what an overturned call is worth, by count and base-out state."""
import numpy as np, pandas as pd
from common import *
from lib import *
d = load2026(); c = d[d.chal == 1]
G = d.game_pk.nunique()
print(f"ABS games {G}; called pitches {len(d)}; challenges matched {len(c)} ({len(c)/G:.2f}/game); overturned {c.ot.sum()} ({c.ot.mean():.3f})")
print(f"wrong calls vs the ABS zone: {d.wrong.sum()} ({d.wrong.sum()/G:.2f}/game, {d.wrong.mean():.3%} of called pitches); fixed by challenge {d.fixed.sum()} ({d.fixed.sum()/d.wrong.sum():.1%})")
print("\n== by role")
for r, g in c.groupby("role"):
    lo, hi = wilson(g.ot.sum(), len(g)); print(f"{r:8s} n={len(g):5d} overturned {g.ot.mean():.3f} [{lo:.3f}, {hi:.3f}]  mean value of an overturn: Savant RE288 {g[g.ot==1].sz_challenge_overturned_runs.mean():.3f}, lab count price {g[g.ot==1].price.mean():.3f}")
print("\n== value of all overturns (runs moved from the umpire's call)")
o = c[c.ot == 1]
print(f"Savant RE288 total {o.sz_challenge_overturned_runs.sum():.0f} runs; lab count-price total {o.price.sum():.0f} runs; per game {o.price.sum()/G:.3f}; per overturn {o.price.mean():.3f}")
print("\n== by count: challenges, overturn rate, lab price, Savant mean value of an overturn")
t = c.groupby(["balls", "strikes"]).agg(n=("ot", "size"), overturned=("ot", "mean"), lab_price=("price", "mean")).round(3)
t["savant_value"] = o.groupby(["balls", "strikes"]).sz_challenge_overturned_runs.mean().round(3)
t["chal_per_100_called"] = (100 * c.groupby(["balls", "strikes"]).size() / d.groupby(["balls", "strikes"]).size()).round(2)
print(t.to_string()); t.to_csv(OUT / "by_count.csv")
print("\n== by base-out state (Savant value of an overturn), all counts and 3-2 only")
o = o.assign(runners=o[["on_1b", "on_2b", "on_3b"]].notna().sum(axis=1), risp=o.on_2b.notna() | o.on_3b.notna(), loaded=o[["on_1b", "on_2b", "on_3b"]].notna().all(axis=1))
print(o.groupby(["runners", "outs_when_up"]).sz_challenge_overturned_runs.agg(["size", "mean"]).round(3).unstack().to_string())
f = o[(o.balls == 3) & (o.strikes == 2)]
print("3-2 only:", f.groupby("runners").sz_challenge_overturned_runs.agg(["size", "mean"]).round(3).to_dict("index"))
print("3-2 bases loaded:", f[f.loaded].sz_challenge_overturned_runs.agg(["size", "mean"]).round(3).to_dict())
print("\n== by inning group and challenges remaining")
print(c.groupby(["ing", "rem"]).ot.agg(["size", "mean"]).round(3).unstack().to_string())
print("\n== opportunities: share of called pitches that are wrong, and share of wrong calls challenged, by side")
w = d[(d.wrong == 1) & (d.rem > 0)]
for s, g in w.groupby("side"):
    print(f"{s:8s} wrong calls with a challenge available {len(g)}; fixed {g.fixed.sum()} ({g.fixed.mean():.3f}); price-weighted share fixed {(g.fixed*g.price).sum()/g.price.sum():.3f}")
x = d[(d.wrong == 0) & (d.rem > 0)]
print("correct calls challenged (failed challenges) per 1000 correct called pitches:", x.groupby("side").fail.mean().mul(1000).round(2).to_dict())
print("\n== how far from the edge are challenged pitches (inches)")
print(c.groupby("ot").edge.apply(lambda s: s.abs().describe().round(2)).unstack().to_string())
print("share of challenges within 1 inch of the edge:", round((c.edge.abs() < 1).mean(), 3), "; within 2:", round((c.edge.abs() < 2).mean(), 3))

print("\n== win value: how many wins a run is worth where challenges happen (|win-exp change| per |run-exp change| of called pitches, by inning group x score gap)")
d["gap"] = pd.cut((d.bat_score - d.fld_score).abs(), [-1, 0, 1, 2, 4, 99], labels=["tied", "1", "2", "3-4", "5+"]).astype(str)
k = d.groupby(["ing", "gap"]).apply(lambda g: g.delta_home_win_exp.abs().sum() / g.delta_run_exp.abs().sum())
kall = d.delta_home_win_exp.abs().sum() / d.delta_run_exp.abs().sum()
d["wpr"] = k.reindex(pd.MultiIndex.from_arrays([d.ing, d.gap])).values
o = d[d.fixed == 1]
print(f"wins per run, all called pitches: {kall:.4f} (1 win per {1/kall:.1f} runs); at overturned challenges: {(o.price*o.wpr).sum()/o.price.sum():.4f}; at all challenges {(d[d.chal==1].wpr).mean():.4f}")
print(f"overturns moved {o.price.sum():.0f} runs = {(o.price*o.wpr).sum():.1f} wins league-wide at situation prices ({o.price.sum()*kall:.1f} at the average price)")
print("challenge rate per 100 opportunities (rem>0) by score gap:", (100 * d[d.rem > 0].groupby("gap").chal.mean()).round(2).to_dict())

print("\n== team ledger: runs gained by a team's own overturns minus runs its opponents' overturns took from it (lab count price)")
o = d[d.fixed == 1]
opp = np.where(o.agg_team == o.bat_team, o.fld_team, o.bat_team)
net = o.groupby("agg_team").price.sum().sub(o.price.groupby(opp).sum(), fill_value=0)
gm = pd.concat([d.groupby("home_team").game_pk.nunique(), d.groupby("away_team").game_pk.nunique()], axis=1).sum(axis=1)
net162 = net / gm * 162
print(f"net runs per 162 games: SD {net162.std():.2f}, min {net162.min():.1f} ({net162.idxmin()}), max {net162.max():.1f} ({net162.idxmax()}); gross gained per team per 162: {(o.groupby('agg_team').price.sum()/gm*162).mean():.1f}")
h = o.assign(opp=opp)
n0 = (h[h.half == 0].groupby("agg_team").price.sum().sub(h[h.half == 0].groupby("opp").price.sum(), fill_value=0)); n1 = (h[h.half == 1].groupby("agg_team").price.sum().sub(h[h.half == 1].groupby("opp").price.sum(), fill_value=0))
print("team net, odd vs even game days:", fmt_r(boot_r(n0.reindex(net.index).fillna(0), n1.reindex(net.index).fillna(0))))
net162.round(2).rename("net_runs_per_162").to_csv(H / "scratch/team_net.csv")
