"""Model-free rebuild, second pass: plate-appearance level (no conditioning on surviving 18 batters),
and with the feature built either from ALL his earlier batters today or only from EARLIER INNINGS.
Starters, 2015-2025. Everything is measured against his own season average in his other starts.
Run: python3 -I poc-live-stuff/plain_check2.py
"""
import os, json
import numpy as np, pandas as pd
EV = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events/"
W = {"BB": .69, "HBP": .72, "1B": .89, "2B": 1.27, "3B": 1.62, "HR": 2.10}
fr = []
for y in [s for s in range(2015, 2026) if s != 2020]:
    d = pd.read_parquet(f"{EV}{y}.parquet", columns=["season", "gid", "date", "inning", "top_bot", "pitcher", "pa", "ev", "br1_pre", "br2_pre", "br3_pre"])
    fr.append(d[(d.pa == 1) & ~d.ev.isin(["IBB", "SH", "XI", ""])])
d = pd.concat(fr, ignore_index=True)
e = d.ev.str.slice(0, 2).where(~d.ev.str.startswith("1B"), "1B").where(d.ev != "HBP", "HBP")
d["w"] = e.map(W).fillna(0.0); d["k"] = (d.ev == "K").astype(float)
d["noon"] = d.br1_pre.isna() & d.br2_pre.isna() & d.br3_pre.isna()
d = d[d.groupby(["gid", "top_bot"]).pitcher.transform("first") == d.pitcher].reset_index(drop=True)   # starters only
G = ["gid", "pitcher"]
d["n"] = d.groupby(G).cumcount()
for c in ("w", "k"):
    d["cs_" + c] = d.groupby(G)[c].cumsum() - d[c]                       # all earlier batters today
    inn = d.groupby(G + ["inning"])[c].transform("cumsum") - d[c]         # earlier batters this inning
    d["pi_" + c] = d["cs_" + c] - inn                                     # earlier innings only
d["n_inn"] = d.groupby(G + ["inning"]).cumcount(); d["n_pi"] = d.n - d.n_inn
# own season level without this game
for c in ("w", "k"):
    S = d.groupby(["pitcher", "season"])[c].transform("sum"); N = d.groupby(["pitcher", "season"])[c].transform("size")
    s = d.groupby(G)[c].transform("sum"); n = d.groupby(G)[c].transform("size")
    d["own_" + c] = (S - s) / (N - n).where((N - n) >= 300)
d = d[d.own_w.notna()]
y = (d.w - d.own_w).to_numpy(); days = d.date.to_numpy()
rng = np.random.default_rng(5)
def stats(x, m):
    m = m & np.isfinite(x); xx, yy, dd = x[m], y[m], days[m]
    lo, hi = np.quantile(xx, [.1, .9]); top, bot = xx >= hi, xx <= lo
    t = pd.DataFrame({"d": dd, "n": 1.0, "x": xx, "y": yy, "xx": xx * xx, "xy": xx * yy, "ts": yy * top, "tn": top, "bs": yy * bot, "bn": bot}).groupby("d").sum().to_numpy(float)
    def f(i):
        a = t[i].sum(0); return (a[4] - a[1] * a[2] / a[0]) / (a[3] - a[1] ** 2 / a[0]), a[5] / a[6] - a[7] / a[8]
    b = np.array([f(rng.integers(0, len(t), len(t))) for _ in range(300)]); est = f(np.arange(len(t)))
    return dict(n=int(m.sum()), carry=round(est[0], 4), carry_ci=[round(float(q), 4) for q in np.quantile(b[:, 0], [.025, .975])],
                gap_pts=round(1000 * est[1], 1), gap_ci=[round(1000 * float(q), 1) for q in np.quantile(b[:, 1], [.025, .975])])
n, npi = d.n.to_numpy(), d.n_pi.to_numpy()
allw = (d.cs_w / np.maximum(n, 1) - d.own_w).to_numpy(); piw = (d.pi_w / np.maximum(npi, 1) - d.own_w).to_numpy()
allk = -(d.cs_k / np.maximum(n, 1) - d.own_k).to_numpy(); pik = -(d.pi_k / np.maximum(npi, 1) - d.own_k).to_numpy()
first_of_inning = (d.n_inn == 0).to_numpy(); empty = d.noon.to_numpy()
out = {
 "results so far, all earlier batters today (9+)": stats(allw, n >= 9),
 "results so far, earlier innings only (9+ in earlier innings)": stats(piw, npi >= 9),
 "same, and only the first batter of an inning": stats(piw, (npi >= 9) & first_of_inning),
 "same, bases empty only": stats(piw, (npi >= 9) & empty),
 "strikeouts short of his own rate, all earlier batters today (9+)": stats(allk, n >= 9),
 "strikeouts short of his own rate, earlier innings only": stats(pik, npi >= 9),
 "strikeouts short, earlier innings, first batter of an inning": stats(pik, (npi >= 9) & first_of_inning),
}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "plain_check2.json"), "w"), indent=1)
for k_, v in out.items(): print(k_, v)
