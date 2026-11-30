"""Steal credit in runs and the choice of credit rule.
1. Deterrence vs success in runs per player-season, from the per-season crossed fits:
   deterrence runs saved = -(attempt effect) x sum over his opportunities of the value
   of an attempt by THAT runner (runner's success measured out of sample: his success
   effect from seasons s-1 and s+1, never s); success runs saved = -(success effect) x
   sum over attempts of (SB value - CS value).
2. Roster-change test (rates carried over): each player's season-t running-game rate
   under a credit rule predicts his NEW team-season t+1 (only games with that team).
   Rules: 50/50 (prior study), 60/40 (estimated share), all-pitcher, all-catcher, and
   the model rule (each player's own crossed-model effect).
3. 2025 leaderboards. Run after steal_val.py move. Writes out/steal_rules.txt.
"""
import json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/steal_rules.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
d = d[d.season != 2020].reset_index(drop=True)
tr = json.load(open(f"{SCR}/steal_tune_train.json"))["train"]
fa = pd.read_pickle(f"{SCR}/steal_fits_att.pkl")
fs = pd.read_pickle(f"{SCR}/steal_fits_sb.pkl")
fr = pd.read_pickle(f"{SCR}/steal_fits_rv.pkl")
seasons = sorted(fa)
# league success rate and out-of-sample runner success
psb = d[d.att == 1].groupby("season").sb.mean()
oos = []
for s in seasons:
	pr = [fs[t]["runner"] for t in (s - 1, s + 1) if t in fs]
	oos.append(pd.concat(pr, axis=1).mean(axis=1).rename(s))
d["r_sb"] = [0.0] * len(d)
for s, ser in zip(seasons, oos):
	m = d.season == s
	d.loc[m, "r_sb"] = d.loc[m, "runner"].map(ser).fillna(0).values
# SB and CS run values per era and outs (exactly the values steal.py used to build rv)
v = d[(d.att == 1) & (d.pk == 0)].groupby(["era", "outs_pre", "sb"]).rv.median().unstack()
d = d.join(v.rename(columns={0: "vcs", 1: "vsb"}), on=["era", "outs_pre"])
p_i = (d.season.map(psb) + d.r_sb).clip(0.05, 0.99)
d["ev_att"] = p_i * d.vsb + (1 - p_i) * d.vcs
ev_lg = d[d.att == 1].groupby("season").rv.mean()
P("mean run value of a steal attempt of second, by season (offense +): " + ", ".join(f"{s}:{v:+.3f}" for s, v in ev_lg.items()))
rows = []
for s in seasons:
	sub = d[d.season == s]
	for fac, col in [("pitcher", "pitcher"), ("catcher", "f2")]:
		g = sub.groupby(col).agg(n=("att", "size"), ev=("ev_att", "sum"))
		ga = sub[sub.att == 1].groupby(col).dsc.sum().rename("dsc")
		g = g.join(ga).fillna({"dsc": 0})
		g["det"] = -fa[s][fac].reindex(g.index).fillna(0) * g.ev
		g["suc"] = -fs[s][fac].reindex(g.index).fillna(0) * g.dsc
		g["tot"] = -fr[s][fac].reindex(g.index).fillna(0) * g.n
		g["fac"], g["season"] = fac, s
		rows.append(g.reset_index().rename(columns={col: "player"}))
ps = pd.concat(rows, ignore_index=True)
ps.to_parquet(f"{SCR}/steal_player_season.parquet", index=False)
for fac, mn in [("catcher", 600), ("pitcher", 120)]:
	x = ps[(ps.fac == fac) & (ps.n >= mn)]
	for era, ys in [("train", TRAIN), ("test", TEST)]:
		y = x[x.season.isin(ys)]
		P(f"{era} {fac}s (>= {mn} opp, n={len(y)}): SD runs saved/season: deterrence {y.det.std():.2f}, success {y.suc.std():.2f}, "
		  f"deterrence+success {(y.det + y.suc).std():.2f}, direct runs model {y.tot.std():.2f}; corr(det+suc, direct) {np.corrcoef(y.det + y.suc, y.tot)[0,1]:.2f}")
		P(f"   (shrunk estimates: a model SD is smaller than the true SD; see steal.txt for true-effect SDs)")

# ---- 2. roster-change test of credit rules
m = d.groupby("season").rv.transform("mean")
d["dev"] = d.rv - m
LP, LC = tr["lam_rv"]["pitcher"], tr["lam_rv"]["catcher"]
def rates(share_p):
	out = {}
	for fac, col, sh, lam in [("pitcher", "pitcher", share_p, LP), ("catcher", "f2", 1 - share_p, LC)]:
		g = d.groupby(["season", col]).dev.agg(["sum", "size"])
		out[fac] = (sh * g["sum"] / (g["size"] + lam))
	return out
rules = {"50/50": rates(0.5), "60/40": rates(0.6), "all pitcher": rates(1.0), "all catcher": rates(0.0)}
mod = {}
for fac in ["pitcher", "catcher"]:
	mod[fac] = pd.concat({s: fr[s][fac] for s in seasons}).rename_axis(["season", "p"])
rules["model"] = mod
# main catcher change flag per team-season
mc = d.groupby(["pt_s", "f2"]).size().reset_index(name="n").sort_values("n").drop_duplicates("pt_s", keep="last").set_index("pt_s").f2
d["team"] = d.pt_s.str[:3]
res = {}
team = []
for s in seasons:
	if s - 1 not in seasons:
		continue
	sub = d[d.season == s]
	t = sub.groupby("pt_s").agg(n=("dev", "size"), act=("dev", "mean"))
	prev_mc = mc.reindex(sub.pt_s.str[:3].unique() + str(s - 1))
	for name, rr in rules.items():
		rp = sub.pitcher.map(lambda p, rr=rr, s=s: rr["pitcher"].get((s - 1, p), 0.0))
		rc = sub.f2.map(lambda p, rr=rr, s=s: rr["catcher"].get((s - 1, p), 0.0))
		t[name] = (rp + rc).groupby(sub.pt_s).mean()
	t["chg"] = [mc.get(k) != mc.get(k[:3] + str(s - 1)) for k in t.index]
	t["season"] = s
	team.append(t)
team = pd.concat(team)
for lab, sub in [("all team-seasons", team), ("main catcher changed", team[team.chg]), ("main catcher same", team[~team.chg])]:
	sub = sub.reset_index(drop=True)
	parts = []
	for name in rules:
		r = wcorr(sub[name], sub.act, sub.n)
		ci = boot_ci(lambda ix: wcorr(sub[name].values[ix], sub.act.values[ix], sub.n.values[ix]), len(sub), 500)
		parts.append(f"{name} r={r:.3f} [{ci[0]:.2f},{ci[1]:.2f}]")
	P(f"roster-change, prior-season rates carried over -> team running-game runs allowed per opportunity, {lab} (n={len(sub)}): " + "; ".join(parts))
# paired difference model vs 50/50
sub = team.reset_index(drop=True)
dd = boot_ci(lambda ix: wcorr(sub["model"].values[ix], sub.act.values[ix], sub.n.values[ix]) - wcorr(sub["50/50"].values[ix], sub.act.values[ix], sub.n.values[ix]), len(sub), 1000)
dd2 = boot_ci(lambda ix: wcorr(sub["60/40"].values[ix], sub.act.values[ix], sub.n.values[ix]) - wcorr(sub["50/50"].values[ix], sub.act.values[ix], sub.n.values[ix]), len(sub), 1000)
P(f"paired bootstrap: r(model) - r(50/50) 95% CI [{dd[0]:+.3f},{dd[1]:+.3f}]; r(60/40) - r(50/50) [{dd2[0]:+.3f},{dd2[1]:+.3f}]")

# ---- 3. leaderboards 2025
nm = names()
for fac, mn in [("catcher", 600), ("pitcher", 100)]:
	x = ps[(ps.fac == fac) & (ps.season == 2025) & (ps.n >= mn)].copy()
	x["name"] = x.player.map(nm)
	x = x.sort_values("tot")[["name", "n", "det", "suc", "tot"]].round(2)
	P(f"\n2025 {fac}s, running-game runs saved (direct crossed model 'tot'; deterrence 'det' and success 'suc' parts), top/bottom 10:\n"
	  + pd.concat([x.tail(10)[::-1], x.head(10)]).to_string(index=False))
