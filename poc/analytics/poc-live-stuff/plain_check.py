"""A model-free rebuild of the same-day finding, written separately from the harness.

No baseline model, no shrinkage, no fitted controls. For every start of 18+ batters, 2015-2025:
compare what the starter allowed to batters 10-18 with what he did to batters 1-9, each measured
against HIS OWN season average in his other games. If a pitcher's day carries, the two halves
move together; if strikeouts are what carries, the first nine's strikeouts sort the next nine.
Run: python3 -I poc-live-stuff/plain_check.py
"""
import os, json
import numpy as np, pandas as pd

EV = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events/"
W = {"BB": .69, "HBP": .72, "1B": .89, "2B": 1.27, "3B": 1.62, "HR": 2.10}
fr = []
for y in [s for s in range(2015, 2026) if s != 2020]:
    d = pd.read_parquet(f"{EV}{y}.parquet", columns=["season", "gid", "date", "top_bot", "pitcher", "pa", "ev"])
    fr.append(d[(d.pa == 1) & ~d.ev.isin(["IBB", "SH", "XI", ""])])
d = pd.concat(fr, ignore_index=True)
e = d.ev.str.slice(0, 2).where(~d.ev.str.startswith("1B"), "1B").where(d.ev != "HBP", "HBP")
d["w"] = e.map(W).fillna(0.0); d["k"] = (d.ev == "K").astype(float)
d["n"] = d.groupby(["gid", "pitcher"]).cumcount()
d["starter"] = d.groupby(["gid", "top_bot"]).pitcher.transform("first") == d.pitcher
s = d[d.starter & (d.n < 18)].copy(); s["half"] = (s.n >= 9).astype(int)
g = s.groupby(["season", "gid", "pitcher", "date", "half"]).agg(w=("w", "mean"), k=("k", "sum"), c=("w", "size")).unstack("half")
g = g[(g[("c", 0)] == 9) & (g[("c", 1)] == 9)]
t = pd.DataFrame({"w1": g[("w", 0)], "w2": g[("w", 1)], "k1": g[("k", 0)], "k2": g[("k", 1)]}).reset_index()
# his own season average in his OTHER starts' first 18 batters (leave this game out)
tot = t.groupby(["season", "pitcher"]).agg(S1=("w1", "sum"), S2=("w2", "sum"), K=("k1", "sum"), G=("w1", "size"))
t = t.join(tot, on=["season", "pitcher"]); t = t[t.G >= 10]
t["own"] = (t.S1 + t.S2 - t.w1 - t.w2) / (2 * (t.G - 1)); t["ownk"] = (t.K - t.k1) / (t.G - 1)
t["d1"] = t.w1 - t.own; t["d2"] = t.w2 - t.own; t["dk"] = t.k1 - t.ownk
rng = np.random.default_rng(3); days = t.date.to_numpy(); ud = np.unique(days)
def boot(f):
    idx = {dd: np.where(days == dd)[0] for dd in ud}
    out = []
    for _ in range(300):
        rows = np.concatenate([idx[dd] for dd in rng.choice(ud, len(ud))]); out.append(f(t.iloc[rows]))
    return [float(np.quantile(out, .025)), float(np.quantile(out, .975))]
slope = lambda x: float(np.polyfit(x.d1, x.d2, 1)[0])
def kgap(x): return float(x.d2[x.k1 <= 1].mean() - x.d2[x.k1 >= 4].mean())
def kown(x): return float(x.d2[x.dk <= -1.5].mean() - x.d2[x.dk >= 1.5].mean())
def hgap(x):  # hits-and-walks part: first-nine wOBA with strikeouts held fixed
    r = x.d1 - np.polyval(np.polyfit(x.k1, x.d1, 1), x.k1); q = r.quantile([.2, .8]); return float(x.d2[r >= q[.8]].mean() - x.d2[r <= q[.2]].mean())
out = dict(starts=int(len(t)), carry_slope=slope(t), carry_ci=boot(slope),
           next9_woba_pts_when_first9_had_0_or_1_strikeouts_minus_4_or_more=1000 * kgap(t), k_ci=[1000 * v for v in boot(kgap)],
           share_0_1=float((t.k1 <= 1).mean()), share_4plus=float((t.k1 >= 4).mean()),
           same_but_strikeouts_against_his_own_average=1000 * kown(t), kown_ci=[1000 * v for v in boot(kown)],
           next9_woba_pts_top_fifth_minus_bottom_fifth_of_first9_damage_with_strikeouts_held_fixed=1000 * hgap(t), h_ci=[1000 * v for v in boot(hgap)])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "plain_check.json"), "w"), indent=1); print(json.dumps(out, indent=1))
