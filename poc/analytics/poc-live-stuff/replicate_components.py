"""Post-hoc description: which part of a pitcher's day carries? Strikeouts, walks, or contact.
Close games, established pitchers, state controls (the cleanest cut from replicate_adversarial.py).
Run: python3 -I poc-live-stuff/replicate_components.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from harness import ols, decile_gap, prior_cum
HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_parquet(os.path.join(HERE, "..", "data", "retro_pa_residuals.parquet")); df = df[df.season >= 1999].reset_index(drop=True)
fit = (df.season <= 2014).to_numpy(); held = ((df.season >= 2015) & (df.season != 2020)).to_numpy(); days = df.date.to_numpy()
r = df.r_tough.to_numpy(); G = ["gid", "pitcher"]
bf = df.groupby(G, observed=True).cumcount().to_numpy()
bb = df.woba.isin([.69, .72]).to_numpy(float); k = df.k.to_numpy(float); con = 1 - bb - k
lg = df.groupby("season")[["k"]].mean().k; lgk = df.season.map(lg).to_numpy(); lgb = pd.Series(bb).groupby(df.season.to_numpy()).transform("mean").to_numpy()
conv = np.where(con == 1, df.woba.to_numpy(), 0.0); lgc = pd.Series(conv).groupby(df.season.to_numpy()).transform("sum").to_numpy() / pd.Series(con).groupby(df.season.to_numpy()).transform("sum").to_numpy()
def today(v, w=None):
    d = pd.DataFrame({"g": df.gid.to_numpy(), "p": df.pitcher.to_numpy(), "v": v}); return d.groupby(["g", "p"], observed=True).v.cumsum().to_numpy() - v
f_k = today(k - lgk) / (bf + 10); f_bb = today(bb - lgb) / (bf + 10)
ncon = today(con); f_con = today(np.where(con == 1, conv - lgc, 0.0)) / (ncon + 8)
sp = (df.pitcher.to_numpy() == df.groupby(["gid", "home"], observed=True).pitcher.transform("first").to_numpy()).astype(float)
lead = df.lead.to_numpy().clip(-8, 8); outs = df.outs_pre.to_numpy(); look = df.look.to_numpy()
seasn = df.groupby(["pitcher", "season"], observed=True).woba.transform("size").to_numpy()
ok = (bf >= 9) & (np.abs(df.lead.to_numpy()) <= 3) & (seasn >= 150)
C = np.column_stack([np.ones(len(df)), bf, look == 2, look >= 3, sp, df.any_on, df.risp, outs == 1, outs == 2, lead, lead ** 2]).astype(float)
e = r - C @ ols(C[fit & ok], r[fit & ok])
X = np.column_stack([f_k, f_bb, f_con]); m = fit & ok; b = ols(np.column_stack([np.ones(m.sum()), X[m]]), e[m])
sd = X[held & ok].std(0)
out = dict(n_held=int((held & ok).sum()), effect_per_sd_in_woba_points={n: round(float(1000 * c * s), 2) for n, c, s in zip(("strikeouts so far today", "walks and hit batters so far today", "damage on contact so far today"), b[1:], sd)})
for n, f in (("strikeouts", -f_k), ("walks", f_bb), ("contact", f_con)):
    g = decile_gap(np.where(ok, f, np.nan)[held], e[held], days[held]); out[n + " gap pts (hitter-favourable tenth minus pitcher-favourable tenth)"] = [round(1000 * x, 1) for x in g[:3]]
# Is "strikeouts today" only "he is a strikeout pitcher"? Measure today against HIS OWN strikeout rate from
# earlier days (shrunk to the league with 200 batters), against each batter's own rate too, and add the
# oracle season-level controls from replicate_adversarial.py.
df["_k"] = k; ps, pn = prior_cum(df, ["pitcher"], "_k"); own = (ps + 200 * lgk) / (pn + 200)
bs_, bn_ = prior_cum(df, ["batter"], "_k"); bown = (bs_ + 200 * lgk) / (bn_ + 200)
exp_k = own + bown - lgk                                   # simple additive expectation for this matchup
f_k2 = today(k - exp_k) / (bf + 10)
df["_r"] = r
def loo(key):
    g = df.groupby([key, "season"], observed=True)._r; S, N = g.transform("sum").to_numpy(), g.transform("size").to_numpy()
    gg = df.groupby([key, "gid"], observed=True)._r; s_, n_ = gg.transform("sum").to_numpy(), gg.transform("size").to_numpy()
    return (S - s_) / (N - n_ + 50)
C2 = np.column_stack([C, loo("pitcher"), loo("batter"), own - lgk, bown - lgk]).astype(float)
e2 = r - C2 @ ols(C2[fit & ok], r[fit & ok])
g = decile_gap(np.where(ok, -f_k2, np.nan)[held], e2[held], days[held])
out["strikeouts today against his own and the batters' norms, oracle controls: gap pts"] = [round(1000 * x, 1) for x in g[:3]]
X2 = np.column_stack([f_k2, f_bb, f_con]); b2 = ols(np.column_stack([np.ones(m.sum()), X2[m]]), e2[m]); sd2 = X2[held & ok].std(0)
out["effect_per_sd_with_own_norms_and_oracle_controls"] = {n: round(float(1000 * c * s_), 2) for n, c, s_ in zip(("strikeouts", "walks", "contact"), b2[1:], sd2)}
# Umpire and weather placebo for the strikeout finding: the OTHER side's strikeouts above expectation today.
kx = k - exp_k; d_ = pd.DataFrame({"g": df.gid.to_numpy(), "h": df.home.to_numpy(), "v": kx})
side = d_.groupby(["g", "h"], observed=True).v.cumsum().to_numpy() - kx; allg = d_.groupby("g", observed=True).v.cumsum().to_numpy() - kx
sn = d_.groupby(["g", "h"], observed=True).cumcount().to_numpy(); an = d_.groupby("g", observed=True).cumcount().to_numpy()
g = decile_gap(np.where(ok & ((an - sn) >= 9), -(allg - side) / ((an - sn) + 10), np.nan)[held], e2[held], days[held])
out["placebo: other side's strikeouts today, same controls: gap pts"] = [round(1000 * x, 1) for x in g[:3]]
q = np.nanquantile(np.where(held & ok, f_k2 * (bf + 10) / np.maximum(bf, 1), np.nan), [.1, .9]); out["raw strikeout rate above expectation so far, 10th and 90th percentile"] = [round(float(x), 3) for x in q]
json.dump(out, open(os.path.join(HERE, "results", "replication_components.json"), "w"), indent=1); print(json.dumps(out, indent=1))
