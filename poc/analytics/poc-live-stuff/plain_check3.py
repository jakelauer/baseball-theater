"""Why did the first model-free check (batters 1-9 against batters 10-18, starts of 18+ only) show so little?
Hypothesis: requiring 18 batters drops exactly the starts where a bad first nine was followed by more damage
(he was pulled). Test: keep the first nine as the feature, but use as outcome each later batter he actually
faced, by batter number, with no requirement on how long he lasted. Also a leave-out fix: his season level is
taken from his OTHER starts and is noisy, and the same noisy number is subtracted from both sides, which by
itself creates a small positive slope; here the feature and the outcome use different halves of his other
starts (odd and even dates), so that cannot happen.
Run: python3 -I poc-live-stuff/plain_check3.py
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
d = d[d.groupby(["gid", "top_bot"]).pitcher.transform("first") == d.pitcher].reset_index(drop=True)
G = ["gid", "pitcher"]; d["n"] = d.groupby(G).cumcount()
d["odd"] = (d.date.rank(method="dense") % 2 == 1)
def level(c, par):
    m = d.odd == par; S = (d[c] * m).groupby([d.pitcher, d.season]).transform("sum"); N = m.groupby([d.pitcher, d.season]).transform("sum")
    s = (d[c] * m).groupby([d.gid, d.pitcher]).transform("sum"); n = m.groupby([d.gid, d.pitcher]).transform("sum")
    return ((S - s) / (N - n).where((N - n) >= 150)).to_numpy()
lw_a, lw_b = level("w", True), level("w", False); lk_a = level("k", True)
d["f9"] = d.w.where(d.n < 9); d["kk9"] = d.k.where(d.n < 9)
first = d.groupby(G).agg(w9=("f9", "mean"), k9=("kk9", "mean"), c9=("f9", "count"))
d = d.join(first, on=G)
x_w = (d.w9 - lw_a).to_numpy(); x_k = -(d.k9 - lk_a).to_numpy(); y = d.w.to_numpy() - lw_b
ok = (d.c9 == 9).to_numpy() & np.isfinite(x_w) & np.isfinite(y)
days = d.date.to_numpy(); n = d.n.to_numpy(); rng = np.random.default_rng(11)
def stat(x, m):
    m = m & ok & np.isfinite(x); xx, yy = x[m], y[m]; lo, hi = np.quantile(xx, [.1, .9]); top, bot = xx >= hi, xx <= lo
    t = pd.DataFrame({"d": days[m], "n": 1.0, "x": xx, "y": yy, "xx": xx * xx, "xy": xx * yy, "ts": yy * top, "tn": top, "bs": yy * bot, "bn": bot}).groupby("d").sum().to_numpy(float)
    def f(i):
        a = t[i].sum(0); return (a[4] - a[1] * a[2] / a[0]) / (a[3] - a[1] ** 2 / a[0]), a[5] / a[6] - a[7] / a[8]
    b = np.array([f(rng.integers(0, len(t), len(t))) for _ in range(300)]); est = f(np.arange(len(t)))
    return dict(n=int(m.sum()), carry=round(float(est[0]), 4), carry_ci=[round(float(q), 4) for q in np.quantile(b[:, 0], [.025, .975])],
                gap_pts=round(1000 * float(est[1]), 1), gap_ci=[round(1000 * float(q), 1) for q in np.quantile(b[:, 1], [.025, .975])])
last = d.groupby(G).n.transform("max").to_numpy()
out = {"first nine -> batter 10 only": stat(x_w, n == 9), "first nine -> batters 10-13": stat(x_w, (n >= 9) & (n <= 12)),
       "first nine -> batters 10-18, any length of start": stat(x_w, (n >= 9) & (n <= 17)),
       "first nine -> batters 10-18, ONLY starts that reached 18 (the first check's rule)": stat(x_w, (n >= 9) & (n <= 17) & (last >= 17)),
       "first nine -> batters 19+": stat(x_w, n >= 18),
       "first nine strikeouts short of his rate -> batters 10-18, any length": stat(x_k, (n >= 9) & (n <= 17)),
       "first nine strikeouts short -> batters 10-18, only starts that reached 18": stat(x_k, (n >= 9) & (n <= 17) & (last >= 17)),
       "share of starts reaching batter 10 that also reach batter 18": float((first.c9 == 9).sum() and ((d[d.n == 17].groupby(G).ngroups) / (d[d.n == 9].groupby(G).ngroups)))}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "plain_check3.json"), "w"), indent=1)
for k_, v in out.items(): print(k_, v)
