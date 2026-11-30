"""WP/PB credit rules compared. Per pitch with runners on, the defense is charged
V x (WP+PB - league-season rate). Rules for splitting it:
  label : the official scorer's call (WP -> pitcher, PB -> catcher), the prior study;
  83/17 : constant share = estimated per-pitch pitcher share of true variance;
  model : pitcher b_p + s*u, catcher b_c + (1-s)*u (crossed-model effects; u = rest).
Reports how far each moves credit (runs/season) and a roster-change test with rates
carried over (season t rates -> new team-season t+1). Writes out/wpb_rule.txt."""
import json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/wpb_rule.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

V, S = 0.262, 0.83
tu = json.load(open(f"{SCR}/wpb_tune.json"))
lam = tu["('train', 'r_ev')"]["lam"]
c = pd.read_parquet(f"{SCR}/wpb_cells.parquet")
c = c[(c.season != 2020) & (c.hp == 1) & (c.npit > 0)].reset_index(drop=True)
c["ev"] = c.wp + c.pb; c["r_ev"] = c.ev / c.npit
seasons = sorted(c.season.unique())
TF = {"pitcher": ("pitcher", lam["pitcher"]), "catcher": ("f2", lam["catcher"])}
fits = season_fits(c, "r_ev", "npit", TF, ["season"], seasons)
m = c.groupby("season").ev.transform("sum") / c.groupby("season").npit.transform("sum")
mw = c.groupby("season").wp.transform("sum") / c.groupby("season").npit.transform("sum")
mp = m - mw
bp = np.array([fits[s]["pitcher"].get(p, 0.0) for s, p in zip(c.season, c.pitcher)])
bc = np.array([fits[s]["catcher"].get(p, 0.0) for s, p in zip(c.season, c.f2)])
u = c.ev - c.npit * (m + bp + bc)
c["p_label"] = -V * (c.wp - c.npit * mw); c["c_label"] = -V * (c.pb - c.npit * mp)
c["p_const"] = -V * S * (c.ev - c.npit * m); c["c_const"] = -V * (1 - S) * (c.ev - c.npit * m)
c["p_model"] = -V * (c.npit * bp + S * u); c["c_model"] = -V * (c.npit * bc + (1 - S) * u)
tot = c[["p_label", "c_label"]].sum(axis=1) - c[["p_model", "c_model"]].sum(axis=1)
P(f"conservation: max |cell total, label minus model| = {tot.abs().max():.2e}")
for fac, col, mn in [("catcher", "f2", 3000), ("pitcher", "pitcher", 800)]:
	k = fac[0]
	g = c.groupby(["season", col]).agg(n=("npit", "sum"), L=(f"{k}_label", "sum"), C=(f"{k}_const", "sum"), M=(f"{k}_model", "sum"))
	g = g[g.n >= mn]
	P(f"{fac}s (>= {mn} pitches w/ runners on, n={len(g)}): SD runs/season label {g.L.std():.2f}, 83/17 {g.C.std():.2f}, model {g.M.std():.2f}; "
	  f"SD of change label->model {(g.M - g.L).std():.2f}; corr(label, model) {g.L.corr(g.M):.2f}; mean over these players label {g.L.mean():+.2f}, model {g.M.mean():+.2f}")
# roster-change: season t rates (per pitch, shrunk) -> team t+1 rate
def rate(colv, col, lam_):
	g = c.groupby(["season", col]).agg(s=(colv, "sum"), n=("npit", "sum"))
	return g.s / (g.n + lam_)
rules = {
	"label": (rate("p_label", "pitcher", lam["pitcher"]), rate("c_label", "f2", lam["catcher"])),
	"83/17": (rate("p_const", "pitcher", lam["pitcher"]), rate("c_const", "f2", lam["catcher"])),
	"model": (pd.concat({s: -V * fits[s]["pitcher"] for s in seasons}), pd.concat({s: -V * fits[s]["catcher"] for s in seasons})),
}
mc = c.groupby(["pt_s", "f2"]).npit.sum().reset_index().sort_values("npit").drop_duplicates("pt_s", keep="last").set_index("pt_s").f2
rows = []
for s in seasons:
	if s - 1 not in seasons:
		continue
	x = c[c.season == s]
	t = x.groupby("pt_s").agg(n=("npit", "sum"), ev=("ev", "sum"))
	t["act"] = -V * (t.ev / t.n - (x.ev.sum() / x.npit.sum()))
	for nm_, (rp, rc) in rules.items():
		pr = np.array([rp.get((s - 1, p), 0.0) for p in x.pitcher]) + np.array([rc.get((s - 1, q), 0.0) for q in x.f2])
		t[nm_] = pd.Series(pr * x.npit.values, index=x.index).groupby(x.pt_s).sum() / t.n
	t["chg"] = [mc.get(k) != mc.get(k[:3] + str(s - 1)) for k in t.index]
	rows.append(t)
t = pd.concat(rows)
for lab, sub in [("all", t), ("main catcher changed", t[t.chg])]:
	sub = sub.reset_index(drop=True)
	parts = []
	for nm_ in rules:
		r = wcorr(sub[nm_], sub.act, sub.n)
		ci = boot_ci(lambda ix: wcorr(sub[nm_].values[ix], sub.act.values[ix], sub.n.values[ix]), len(sub), 500)
		parts.append(f"{nm_} r={r:.3f} [{ci[0]:.2f},{ci[1]:.2f}]")
	P(f"roster-change (rates carried over -> team WP+PB runs per pitch w/ runners on), {lab} (n={len(sub)}): " + "; ".join(parts))
sub = t.reset_index(drop=True)
dd = boot_ci(lambda ix: wcorr(sub["model"].values[ix], sub.act.values[ix], sub.n.values[ix]) - wcorr(sub["label"].values[ix], sub.act.values[ix], sub.n.values[ix]), len(sub), 1000)
P(f"paired bootstrap r(model) - r(label): [{dd[0]:+.3f},{dd[1]:+.3f}]")
