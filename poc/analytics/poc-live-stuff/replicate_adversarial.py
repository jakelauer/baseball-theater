"""Post-hoc attacks on the "results so far today" replication (NOT pre-registered; written
after the replication's result was seen). Each asks whether something simpler explains it.
Run: python3 -I poc-live-stuff/replicate_adversarial.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from harness import ols, decile_gap, slope_boot

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_parquet(os.path.join(HERE, "..", "data", "retro_pa_residuals.parquet"))
df = df[df.season >= 1999].reset_index(drop=True)
fit = (df.season <= 2014).to_numpy(); held = ((df.season >= 2015) & (df.season != 2020)).to_numpy(); days = df.date.to_numpy()
r = df.r_tough.to_numpy(); df["_r"] = r
G = ["gid", "pitcher"]
bf = df.groupby(G, observed=True).cumcount().to_numpy()
cs = df.groupby(G, observed=True)._r.cumsum().to_numpy() - r
sp = (df.pitcher.to_numpy() == df.groupby(["gid", "home"], observed=True).pitcher.transform("first").to_numpy()).astype(float)
look = df.look.to_numpy(); ok = bf >= 9
feat = cs / (bf + 10); raw = cs / np.maximum(bf, 1)
def G10(x, m, e): g = decile_gap(np.where(m, x, np.nan)[held], e[held], days[held]); return dict(gap_pts=round(1000 * g[0], 1), lo=round(1000 * g[1], 1), hi=round(1000 * g[2], 1), n=g[4])
def SL(x, m, e): s = slope_boot(np.where(m, x, np.nan)[held], e[held], days[held]); return dict(slope=round(s[0], 4), lo=round(s[1], 4), hi=round(s[2], 4), n=s[3])
out = {}
C0 = np.column_stack([np.ones(len(df)), bf, look == 2, look >= 3, sp]).astype(float)
e0 = r - C0 @ ols(C0[fit & ok], r[fit & ok])
out["0 replication as registered (tough baseline)"] = dict(gap=G10(feat, ok, e0), carry=SL(raw, ok, e0))
# 1. Base-out state and score: a pitcher who has been hit is more often pitching with men on, and behind.
lead = df.lead.to_numpy().clip(-8, 8); outs = df.outs_pre.to_numpy()
C1 = np.column_stack([C0, df.any_on, df.risp, outs == 1, outs == 2, lead, np.abs(lead) >= 4, lead ** 2]).astype(float)
e1 = r - C1 @ ols(C1[fit & ok], r[fit & ok])
out["1 plus base state, outs and score controls"] = dict(gap=G10(feat, ok, e1), carry=SL(raw, ok, e1))
out["1b only plate appearances with the bases empty"] = dict(gap=G10(feat, ok & (df.any_on.to_numpy() == 0), e1))
# 2. Lineup stacking: is it only that today's lineup is full of the side he is weak against?
for nm, same in (("same-side", True), ("other-side", False)):
    for s_ in (0, 1):
        m = (df.bs.to_numpy() == s_)
        df["_x"] = np.where(m, r, 0.0); df["_c"] = m.astype(float)
        c = df.groupby(G, observed=True)._x.cumsum().to_numpy() - df._x.to_numpy(); n = df.groupby(G, observed=True)._c.cumsum().to_numpy() - df._c.to_numpy()
        tgt = (df.bs.to_numpy() == s_) if same else (df.bs.to_numpy() != s_)
        if s_ == 0: f2 = np.full(len(df), np.nan); n2 = np.zeros(len(df))
        f2 = np.where(tgt, c / (n + 10), f2); n2 = np.where(tgt, n, n2)
    out[f"2 feature from earlier {nm} batters only (>=5 such)"] = dict(gap=G10(f2, ok & (n2 >= 5), e0), carry=SL(np.where(n2 >= 5, f2 * (n2 + 10) / np.maximum(n2, 1), np.nan), ok, e0))
# 3. A different day: the same quantity from his previous outing of >= 9 batters (is it today, or is it him lately?)
gsum = df.groupby(G, observed=True).agg(s=("_r", "sum"), n=("_r", "size"), date=("date", "first")).reset_index()
gsum = gsum[gsum.n >= 9].sort_values(["pitcher", "date"])
gsum["prev"] = gsum.groupby("pitcher", observed=True).s.shift(1) / gsum.groupby("pitcher", observed=True).n.shift(1)
gsum["prev_n"] = gsum.groupby("pitcher", observed=True).n.shift(1)
m = df[G].merge(gsum[G + ["prev", "prev_n"]], on=G, how="left")
prev = m.prev.to_numpy(); prevf = prev * m.prev_n.to_numpy() / (m.prev_n.to_numpy() + 10)
out["3 placebo: his previous outing's results instead of today's"] = dict(gap=G10(prevf, ok & np.isfinite(prevf), e0), carry=SL(prev, ok, e0))
# 4. Same batters: drop any plate appearance by a batter who already faced him today (pure new-batter test)
out["4 only batters seeing him for the first time today"] = dict(gap=G10(feat, ok & (look == 1), e0), carry=SL(raw, ok & (look == 1), e0))
# 5. Selection check: the next single plate appearance only (he is still in; no survival past it needed)
# (every row already is "the next PA he actually threw"; so report by era instead)
for a, b in ((2015, 2019), (2021, 2022), (2023, 2025)):
    me = ((df.season >= a) & (df.season <= b)).to_numpy()
    g = decile_gap(np.where(ok & me, feat, np.nan), e0, days)
    out[f"5 era {a}-{b}"] = dict(gap_pts=round(1000 * g[0], 1), lo=round(1000 * g[1], 1), hi=round(1000 * g[2], 1), n=g[4])
# 6. What kind of results carry: strikeout-and-walk part versus contact part of his day
json.dump(out, open(os.path.join(HERE, "results", "replication_adversarial.json"), "w"), indent=1)
for k, v in out.items(): print(k, v)

# 7. Teammate placebo: is it the pitcher, or the lineup he is facing today (and the defence behind him)?
# For a reliever's plate appearances, use the results of the EARLIER pitchers on his own team today
# (same opposing lineup, same defence, same park and umpire, different pitcher).
side_cs = df.groupby(["gid", "home"], observed=True)._r.cumsum().to_numpy() - r
side_n = df.groupby(["gid", "home"], observed=True).cumcount().to_numpy()
mates_n = side_n - bf; mates = (side_cs - cs) / (mates_n + 10)
rel = (sp == 0)
Cr = np.column_stack([np.ones(len(df)), bf, side_n]).astype(float); mr = rel & (mates_n >= 9)
er = r - Cr @ ols(Cr[fit & mr], r[fit & mr])
out["7 teammate placebo: earlier same-team pitchers' results today, reliever's plate appearances"] = dict(
    gap=G10(mates, mr, er), carry=SL((side_cs - cs) / np.maximum(mates_n, 1), mr, er))
# and with the same controls as check 1
Cr1 = np.column_stack([Cr, df.any_on, df.risp, outs == 1, outs == 2, lead, np.abs(lead) >= 4, lead ** 2]).astype(float)
er1 = r - Cr1 @ ols(Cr1[fit & mr], r[fit & mr])
out["7b teammate placebo with base state, outs and score controls"] = dict(gap=G10(mates, mr, er1), carry=SL((side_cs - cs) / np.maximum(mates_n, 1), mr, er1))
json.dump(out, open(os.path.join(HERE, "results", "replication_adversarial.json"), "w"), indent=1)
for k in list(out)[-2:]: print(k, out[k])

# 8. Oracle talent controls (diagnosis only; they use the future, so they can never be a product feature).
# If the baseline mis-rates the pitcher or the hitters, or managers send weak relievers into blowouts,
# each player's own full-season level WITHOUT this game soaks that up. What is left is about today.
def loo(key):
    g = df.groupby([key, "season"], observed=True)._r; S, N = g.transform("sum").to_numpy(), g.transform("size").to_numpy()
    gg = df.groupby([key, "gid"], observed=True)._r; s, n = gg.transform("sum").to_numpy(), gg.transform("size").to_numpy()
    return (S - s) / (N - n + 50), (N - n)
op, opn = loo("pitcher"); ob, obn = loo("batter")
C8 = np.column_stack([C1, op, ob, op * (opn > 300), ob * (obn > 300)]).astype(float)
e8 = r - C8 @ ols(C8[fit & ok], r[fit & ok])
out["8 own results so far today, with oracle pitcher and batter season levels + state controls"] = dict(gap=G10(feat, ok, e8), carry=SL(raw, ok, e8))
Cr8 = np.column_stack([Cr1, op, ob, op * (opn > 300), ob * (obn > 300)]).astype(float)
er8 = r - Cr8 @ ols(Cr8[fit & mr], r[fit & mr])
out["8b teammate placebo with the same oracle controls"] = dict(gap=G10(mates, mr, er8), carry=SL((side_cs - cs) / np.maximum(mates_n, 1), mr, er8))
out["8c other-side placebo with the same oracle controls"] = dict(gap=G10(((df.groupby("gid", observed=True)._r.cumsum().to_numpy() - r) - side_cs) / ((df.groupby("gid", observed=True).cumcount().to_numpy() - side_n) + 10), ok, e8))
json.dump(out, open(os.path.join(HERE, "results", "replication_adversarial.json"), "w"), indent=1)
for k in list(out)[-3:]: print(k, out[k])

# 9. Blowouts: position players and mop-up arms pitch when a team is far behind, and the baseline rates
# them as league-average pitchers. Restrict to close games (lead within 3 either way) and to established
# pitchers (at least 150 batters faced that season), with every control above.
seasn = df.groupby(["pitcher", "season"], observed=True)._r.transform("size").to_numpy()
close = (np.abs(df.lead.to_numpy()) <= 3) & (seasn >= 150)
out["9 own results, close games and established pitchers only, all controls"] = dict(gap=G10(feat, ok & close, e8), carry=SL(raw, ok & close, e8))
out["9b teammate placebo, close games and established relievers only, all controls"] = dict(gap=G10(mates, mr & close, er8), carry=SL((side_cs - cs) / np.maximum(mates_n, 1), mr & close, er8))
json.dump(out, open(os.path.join(HERE, "results", "replication_adversarial.json"), "w"), indent=1)
for k in list(out)[-2:]: print(k, out[k])
