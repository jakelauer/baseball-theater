"""Callout truth test, Part B: pitch-level fact kinds.

Fit 2024 (2023 is history), validate 2025, confirm 2026 when its feeds are present.
Pre-registration: prereg/poc-callout-truth.md. Run: python3 -I poc-callout-truth/part_b.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
import pitches
from harness import prior_cum, window_before_day, ols, decile_gap, slope_boot, bh

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
seasons = [2023, 2024, 2025] + ([2026] if os.path.exists(os.path.join(pitches.DATA, "statsapi_1_2026.done")) else [])
P = pd.concat([pitches.load(y) for y in seasons], ignore_index=True)
P["o"] = np.arange(len(P))
print("pitches", len(P), "seasons", seasons, flush=True)

# A per-pitch run value both sources can carry: the average change in run expectancy for each
# (balls, strikes, what happened), learned on 2023-2024 Savant pitches only.
tr = P[P.season <= 2024]
key = np.where(tr.cls == "inplay", "ip_" + tr.event.fillna("x"), tr.cls.fillna("x"))
T = tr.assign(key=key).groupby(["balls", "strikes", "key"]).dre.mean().rename("rv").reset_index()
P["key"] = np.where(P.cls == "inplay", "ip_" + P.event.fillna("x"), P.cls.fillna("x"))
P = P.merge(T, on=["balls", "strikes", "key"], how="left").sort_values("o").reset_index(drop=True)
P["rv"] = P.rv.fillna(0.0)

pa = P[P.is_pa].copy()
# ---- baseline, as in Part A ----
lg = pa.groupby("season").woba.mean(); pa["lg"] = pa.season.map(lg.shift(1))
def skill(key):
    s, n = prior_cum(pa, [key, "season"], "woba")
    tot = pa.groupby([key, "season"]).woba.agg(["sum", "count"]).reset_index(); tot["season"] += 1
    m = pa[[key, "season"]].merge(tot, on=[key, "season"], how="left").fillna(0.0)
    return lambda K: (s + .6 * m["sum"].to_numpy() + K * pa.lg.to_numpy()) / (n + .6 * m["count"].to_numpy() + K)
bsk, psk = skill("batter"), skill("pitcher")
fit = (pa.season == 2024).to_numpy(); val = (pa.season == 2025).to_numpy(); conf = (pa.season == 2026).to_numpy()
y = pa.woba.to_numpy(); cell = ((pa.stand == "L") * 2 + (pa.p_throws == "L")).to_numpy()
def design(bK, pK):
    l = pa.lg.to_numpy()
    return np.column_stack([np.ones(len(pa)), bsk(bK) - l, psk(pK) - l, cell == 1, cell == 2, cell == 3, pa.bat_home.to_numpy()]).astype(float)
best = None
for bK in (100, 200, 300, 500):
    for pK in (100, 200, 300, 500):
        X = design(bK, pK); b = ols(X[fit], y[fit]); m = np.mean((y[fit] - X[fit] @ b) ** 2)
        if best is None or m < best[0]: best = (m, bK, pK, b)
_, bK, pK, beta = best
# 2026's league level is unknown before the season: use last season's mean, as a live product would.
pa["base"] = design(bK, pK) @ beta + (pa.lg.to_numpy() - lg[2023])
pa["r"] = y - pa.base; pa.loc[pa.season == 2023, "r"] = 0.0
r = pa.r.to_numpy(); days = pa.date.to_numpy()
print("baseline", bK, pK, np.round(beta, 3), {s: round(float(np.mean(r[(pa.season == s).to_numpy()] ** 2)), 5) for s in seasons[1:]},
      {s: round(float(np.mean(r[(pa.season == s).to_numpy()])), 4) for s in seasons[1:]}, flush=True)

feats = {}
# B1 pitch-type matchup: batter's earlier run value per pitch against each group, weighted by
# this pitcher's earlier mix against this batter side, minus the batter's overall.
G = ["FB", "BR", "OS"]
pg = P[P.grp.notna()]
ball, balln = prior_cum(pg, ["batter"], "rv")
bat_all = pd.DataFrame({"batter": pg.batter.to_numpy(), "date": pg.date.to_numpy(), "s": ball, "n": balln}).drop_duplicates(["batter", "date"])
pa = pa.merge(bat_all.rename(columns={"s": "b_s", "n": "b_n"}), on=["batter", "date"], how="left")
tot_s, tot_n = prior_cum(pg, ["pitcher", "stand"], "rv")
for g in G:
    m = (pg.grp == g).to_numpy()
    s_, n_ = prior_cum(pg, ["batter"], "rv", mask=m)
    t = pd.DataFrame({"batter": pg.batter.to_numpy(), "date": pg.date.to_numpy(), f"b_s{g}": s_, f"b_n{g}": n_}).drop_duplicates(["batter", "date"])
    pa = pa.merge(t, on=["batter", "date"], how="left")
    _, c_ = prior_cum(pg, ["pitcher", "stand"], "rv", mask=m)
    t = pd.DataFrame({"pitcher": pg.pitcher.to_numpy(), "stand": pg.stand.to_numpy(), "date": pg.date.to_numpy(), f"mix{g}": c_ / np.maximum(tot_n, 1), "p_n": tot_n}).drop_duplicates(["pitcher", "stand", "date"])
    pa = pa.merge(t if g == "FB" else t.drop(columns="p_n"), on=["pitcher", "stand", "date"], how="left")
pa = pa.fillna({c: 0.0 for c in pa.columns if c.startswith(("b_s", "b_n", "mix", "p_n"))})
def matchup(k):
    allr = pa.b_s / (pa.b_n + 3 * k)
    return sum(pa[f"mix{g}"] * (pa[f"b_s{g}"] / (pa[f"b_n{g}"] + k) - allr) for g in G).to_numpy()
elig = ((pa.p_n >= 100) & (pa.b_n >= 300)).to_numpy()
ks = {k: np.corrcoef(matchup(k)[fit & elig], r[fit & elig])[0, 1] for k in (100, 200, 400, 800, 1600)}
kbest = max(ks, key=ks.get); print("B1 k", ks, flush=True)
feats["B1 pitch-type matchup (his results by pitch group x this pitcher's mix)"] = np.where(elig, matchup(kbest), np.nan)
rawok = elig & (pa[[f"b_n{g}" for g in G]].min(axis=1) >= 150).to_numpy()
raw_b1 = np.where(rawok, 3.9 * 1.2 * sum(pa[f"mix{g}"] * (pa[f"b_s{g}"] / np.maximum(pa[f"b_n{g}"], 1) - pa.b_s / np.maximum(pa.b_n, 1)) for g in G), np.nan)

# B2 / B3 pitcher's fastball speed and whiffs today, against his norm before today.
P["hard"] = P.ptype.isin(["FF", "SI"]) & P.speed.notna()
P["spd"] = np.where(P.hard, P.speed, 0.0)
P["swing"] = P.cls.isin(["whiff", "foul", "inplay"]); P["wh"] = (P.cls == "whiff").astype(float)
gk = [P.game_pk, P.pitcher]
for nm, src in (("g_spd", "spd"), ("g_hard", "hard"), ("g_sw", "swing"), ("g_wh", "wh")):
    P[nm] = P[src].astype(float).groupby(gk).cumsum() - P[src].astype(float)
P["g_n"] = P.groupby(["game_pk", "pitcher"]).cumcount()
ns, nn = prior_cum(P, ["pitcher", "season"], "spd", mask=P.hard.to_numpy())
ws, wn = prior_cum(P, ["pitcher", "season"], "wh", mask=P.swing.to_numpy())
P["n_spd"], P["n_hard"], P["n_wh"], P["n_sw"] = ns, nn, ws, wn
first = P.groupby(["game_pk", "at_bat"]).head(1)[["game_pk", "at_bat", "g_spd", "g_hard", "g_sw", "g_wh", "g_n", "n_spd", "n_hard", "n_wh", "n_sw"]]
pa = pa.merge(first, on=["game_pk", "at_bat"], how="left")
ok = ((pa.g_n >= 15) & (pa.g_hard >= 5) & (pa.n_hard >= 100)).to_numpy()
feats["B2 pitcher's fastball speed today minus his norm"] = np.where(ok, pa.g_spd / np.maximum(pa.g_hard, 1) - pa.n_spd / np.maximum(pa.n_hard, 1), np.nan)
ok = ((pa.g_sw >= 10) & (pa.n_sw >= 150)).to_numpy()
feats["B3 pitcher's whiff rate today minus his norm"] = np.where(ok, pa.g_wh / np.maximum(pa.g_sw, 1) - pa.n_wh / np.maximum(pa.n_sw, 1), np.nan)
# B4 batter's last 25 batted balls: exit velocity against his own norm.
bb = P[(P.cls == "inplay") & P.ls.notna()].copy()
bb["w"] = window_before_day(bb, ["batter", "season"], "ls", 25)
s_, n_ = prior_cum(bb, ["batter"], "ls"); bb["norm"] = np.where(n_ >= 100, s_ / np.maximum(n_, 1), np.nan)
t = bb.drop_duplicates(["batter", "date"])[["batter", "date", "w", "norm"]]
pa = pa.merge(t, on=["batter", "date"], how="left")
feats["B4 batter's last 25 batted balls: exit velocity minus his norm"] = (pa.w - pa.norm).to_numpy()

rows = []
for name, f in feats.items():
    okf = fit & np.isfinite(f); b = ols(np.column_stack([np.ones(okf.sum()), f[okf]]), r[okf])
    row = dict(feature=name, fit_slope=b[1], feat_sd=float(np.nanstd(f[val])))
    for tag, m in (("val", val), ("conf", conf)):
        if not m.any(): continue
        gap, lo, hi, p, n = decile_gap(f[m], r[m], days[m])
        sl = slope_boot(f[m], r[m], days[m])
        okh = m & np.isfinite(f)
        lift = np.mean((r[okh] - r[okf].mean()) ** 2) - np.mean((r[okh] - b[0] - b[1] * f[okh]) ** 2)
        row.update({f"{tag}_n": n, f"{tag}_gap_pts": 1000 * gap, f"{tag}_lo": 1000 * lo, f"{tag}_hi": 1000 * hi, f"{tag}_p": p,
                    f"{tag}_slope": sl[0], f"{tag}_slope_lo": sl[1], f"{tag}_slope_hi": sl[2], f"{tag}_lift_ppm": 1e6 * lift / np.mean(r[okh] ** 2)})
    rows.append(row)
res = pd.DataFrame(rows)
c = {}
for tag, m in (("val", val), ("conf", conf)):
    if m.any(): c[tag] = slope_boot(raw_b1[m], r[m], days[m])
res.to_csv(os.path.join(OUT, "part_b.csv"), index=False)
json.dump(dict(seasons=seasons, bK=bK, pK=pK, kbest=kbest, b1_carry={k: [float(x) for x in v] for k, v in c.items()},
               n_pa={int(s): int((pa.season == s).sum()) for s in seasons}), open(os.path.join(OUT, "part_b_meta.json"), "w"), indent=1)
pd.set_option("display.width", 250); print(res.round(4).T.to_string()); print("B1 raw carry", c)
