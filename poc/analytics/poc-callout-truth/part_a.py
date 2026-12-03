"""Callout truth test, Part A: Retrosheet 1998-2025.

Which kinds of pre-game facts (batter-vs-pitcher history, streaks, personal splits, times
through the order, park history) tell you anything about the next plate appearance beyond
"who is batting, who is pitching, which hands"? Pre-registration: prereg/poc-callout-truth.md.

Run from poc/analytics: python3 -I poc-callout-truth/part_a.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from harness import prior_cum, window_before_day, ols, decile_gap, slope_boot, bh

EV = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
W = {"BB": .69, "HBP": .72, "1B": .89, "2B": 1.27, "3B": 1.62, "HR": 2.10}
cols = ["season", "gid", "date", "site", "top_bot", "batter", "pitcher", "bathand", "pithand", "pa", "ev",
        "li", "br1_pre", "br2_pre", "br3_pre", "score_v", "score_h", "outs_pre"]
frames = []
for y in range(1998, 2026):
    d = pd.read_parquet(f"{EV}{y}.parquet", columns=cols)
    d = d[(d.pa == 1) & ~d.ev.isin(["IBB", "SH", "XI", ""])]
    frames.append(d)
df = pd.concat(frames, ignore_index=True); del frames
e = df.ev.str.slice(0, 2).where(~df.ev.str.startswith("1B"), "1B").where(df.ev != "HBP", "HBP")
df["woba"] = e.map(W).fillna(0.0).to_numpy()
df["k"] = (df.ev == "K").astype(float)
side = np.where(df.bathand == "B", np.where(df.pithand == "L", "R", "L"), df.bathand)
df["side"] = side
df["home"] = (df.top_bot == 1).astype(int)
df["risp"] = (df.br2_pre.notna() | df.br3_pre.notna())
df["hilev"] = df.li >= 1.5
df["any_on"] = (df.br1_pre.notna() | df.risp).astype(np.int8)
df["lead"] = np.where(df.top_bot == 1, df.score_h - df.score_v, df.score_v - df.score_h).astype(np.int16)  # batting team's lead
for c in ["batter", "pitcher", "site", "gid"]: df[c] = df[c].astype("category").cat.codes.astype(np.int32)
df["ph"] = (df.pithand == "L").astype(np.int8); df["bs"] = (df.side == "L").astype(np.int8)
df = df.drop(columns=["br1_pre", "score_v", "score_h", "ev", "br2_pre", "br3_pre", "bathand", "pithand", "pa", "top_bot"])
print("PAs", len(df), flush=True)

# ---- baseline: who is batting, who is pitching, which hands (earlier days only) ----
lg = df.groupby("season").woba.mean(); df["lg"] = df.season.map(lg.shift(1)).to_numpy()
def skill(key, K):
    s, n = prior_cum(df, [key, "season"], "woba")
    tot = df.groupby([key, "season"]).woba.agg(["sum", "count"]).reset_index()
    tot["season"] += 1
    m = df[[key, "season"]].merge(tot, on=[key, "season"], how="left").fillna(0.0)
    ps, pn = m["sum"].to_numpy(), m["count"].to_numpy()
    return lambda K: (s + .6 * ps + K * df.lg.to_numpy()) / (n + .6 * pn + K)
bsk, psk = skill("batter", 0), skill("pitcher", 0)
fit = ((df.season >= 1999) & (df.season <= 2014)).to_numpy()
held = ((df.season >= 2015) & (df.season != 2020)).to_numpy()
use = (df.season >= 1999).to_numpy()
y = df.woba.to_numpy()
cell = (df.bs * 2 + df.ph).to_numpy()
def design(bK, pK):
    lgv = df.lg.to_numpy()
    return np.column_stack([np.ones(len(df)), bsk(bK) - lgv, psk(pK) - lgv, lgv, cell == 1, cell == 2, cell == 3,
                            df.home.to_numpy()]).astype(float)
best = None
for bK in (100, 200, 300, 500):
    for pK in (100, 200, 300, 500):
        X = design(bK, pK); b = ols(X[fit], y[fit]); mse = np.mean((y[fit] - X[fit] @ b) ** 2)
        if best is None or mse < best[0]: best = (mse, bK, pK, b)
_, bK, pK, beta = best
X = design(bK, pK); df["base"] = X @ beta; df["r"] = y - df.base; del X
df.loc[~use, "r"] = 0.0  # 1998 has no prior season: history only, residual unknown
print("baseline K", bK, pK, "coef", np.round(beta, 4), flush=True)
mse0_fit, mse0_held = np.mean(df.r[fit] ** 2), np.mean(df.r[held] ** 2)
naive = np.mean((y[held] - df.lg[held]) ** 2)
print("held MSE league-only", naive, "baseline", mse0_held, flush=True)

rows = []
def run(TAG):
    """Build every fact kind from df.r and score it. Called once per baseline."""
    days = df.date.to_numpy(); r = df.r.to_numpy()
    GRID = (10, 25, 50, 100, 200, 400)

    def evaluate(kind, name, s, n, elig=None, raw_min=None, fixed=None):
        """s, n: prior residual sum and count (or `fixed`: a ready feature). Picks k on fit seasons."""
        elig = np.ones(len(df), bool) if elig is None else elig
        if fixed is None:
            has = (n > 0) & elig
            ks = {k: np.corrcoef((s / (n + k))[fit & has], r[fit & has])[0, 1] for k in GRID}
            k = max(ks, key=ks.get); f = np.where(has, s / (n + k), np.nan)
            raw = np.where(elig & (n >= raw_min), s / np.maximum(n, 1), np.nan)
        else:
            k = None; f = np.where(elig, fixed, np.nan); raw = f
        okf = fit & np.isfinite(f); b = ols(np.column_stack([np.ones(okf.sum()), f[okf]]), r[okf])
        okh = held & np.isfinite(f)
        lift = np.mean((r[okh] - r[okf].mean()) ** 2) - np.mean((r[okh] - b[0] - b[1] * f[okh]) ** 2)  # vs intercept-only, so a level shift is not counted as lift
        gap, lo, hi, p, nn = decile_gap(f[held], r[held], days[held])
        sl, slo, shi, nraw = slope_boot(raw[held], r[held], days[held])
        rows.append(dict(baseline=TAG, kind=kind, feature=name, k=k, n_held=nn, gap_pts=1000 * gap, gap_lo=1000 * lo, gap_hi=1000 * hi,
                         p=p, carry=sl, carry_lo=slo, carry_hi=shi, n_raw=nraw, raw_sd_pts=1000 * np.nanstd(raw[held]),
                         lift_mse_ppm=1e6 * lift / mse0_held))
        pass
        return f

    def split(kind, name, keys, cond, raw_min):
        """Personal split: residual in `cond` situations. Primary = as pre-registered; isolated =
        minus the same player's residual in the other situations (added after pre-registration to
        separate a true split from the baseline simply under-rating the player)."""
        s1, n1 = prior_cum(df, keys, "r", mask=cond); s0, n0 = prior_cum(df, keys, "r", mask=~cond)
        evaluate(kind, name, s1, n1, elig=cond, raw_min=raw_min)
        iso_ok = cond & (n1 >= raw_min) & (n0 >= raw_min)
        iso = np.where(iso_ok, s1 / np.maximum(n1, 1) - s0 / np.maximum(n0, 1), np.nan)
        sl, slo, shi, nraw = slope_boot(iso[held], r[held], days[held])
        rows.append(dict(baseline=TAG, kind=kind, feature=name + " [isolated split, raw]", carry=sl, carry_lo=slo, carry_hi=shi, n_raw=nraw,
                         raw_sd_pts=1000 * np.nanstd(iso[held])))
        pass

    # A1 batter vs pitcher
    s, n = prior_cum(df, ["batter", "pitcher"], "r"); evaluate("A1", "batter-vs-pitcher history", s, n, raw_min=10)
    for m in (20, 30):
        raw = np.where(n >= m, s / np.maximum(n, 1), np.nan); sl = slope_boot(raw[held], r[held], days[held])
        rows.append(dict(baseline=TAG, kind="A1", feature=f"batter-vs-pitcher raw, >={m} meetings", carry=sl[0], carry_lo=sl[1], carry_hi=sl[2], n_raw=sl[3]))
    # A2 / A3 streaks (within season)
    for w in (25, 100):
        evaluate("A2", f"batter last {w} PA", None, None, fixed=window_before_day(df, ["batter", "season"], "r", w))
    for w in (50, 150):
        evaluate("A3", f"pitcher last {w} BF", None, None, fixed=window_before_day(df, ["pitcher", "season"], "r", w))
    # A4 personal platoon
    isL = (df.ph == 1).to_numpy(); bL = (df.bs == 1).to_numpy()
    for nm, keys, cond in (("batter vs LHP", ["batter"], isL), ("batter vs RHP", ["batter"], ~isL),
                           ("pitcher vs LHB", ["pitcher"], bL), ("pitcher vs RHB", ["pitcher"], ~bL)):
        split("A4", "personal platoon: " + nm, keys, cond, 150)
    split("A5", "batter with runners in scoring position", ["batter"], df.risp.to_numpy(), 150)
    split("A6", "batter in high leverage", ["batter"], df.hilev.to_numpy(), 150)
    hm = (df.home == 1).to_numpy()
    split("A7", "batter at home", ["batter"], hm, 150); split("A7", "batter away", ["batter"], ~hm, 150)
    # A8 times through the order
    look = df.groupby(["gid", "pitcher", "batter"], observed=True).cumcount().to_numpy() + 1
    first_bf = df.groupby(["gid", "pitcher"], observed=True).cumcount().to_numpy()
    starter = pd.Series(first_bf).groupby([df.gid.to_numpy(), df.home.to_numpy()]).transform("idxmin").to_numpy()
    is_sp = df.pitcher.to_numpy() == df.pitcher.to_numpy()[starter]
    for L, lab in ((2, "2nd look"), (3, "3rd+ look")):
        a = held & is_sp & ((look >= 3) if L == 3 else (look == 2)); b0 = held & is_sp & (look == 1)
        t = pd.DataFrame({"d": days, "as": r * a, "an": a, "bs": r * b0, "bn": b0})[held].groupby("d").sum().to_numpy(float)
        rng = np.random.default_rng(7); g = lambda i: t[i, 0].sum() / t[i, 1].sum() - t[i, 2].sum() / t[i, 3].sum()
        bsx = np.array([g(rng.integers(0, len(t), len(t))) for _ in range(400)]); est = g(np.arange(len(t)))
        from scipy.stats import norm
        rows.append(dict(baseline=TAG, kind="A8", feature=f"starter {lab} vs 1st look (league)", n_held=int(a.sum()), gap_pts=1000 * est,
                         gap_lo=1000 * np.quantile(bsx, .025), gap_hi=1000 * np.quantile(bsx, .975), p=2 * norm.sf(abs(est) / bsx.std())))
        pass
    third = is_sp & (look >= 3)
    split("A8", "starter's own 3rd+ look history", ["pitcher"], third, 150)
    # A9 batter at this park (visitors)
    s, n = prior_cum(df, ["batter", "site"], "r", mask=~hm); evaluate("A9", "visiting batter at this park", s, n, elig=~hm, raw_min=30)


run("registered")
df["r_registered"] = df.r.to_numpy()
# ---- adversarial self-check (added after seeing the first run; not pre-registered) ----
# A simpler explanation for "personal splits carry": the registered baseline only remembers
# this season and last, and knows no parks. Give it career memory and a park term, rebuild
# every fact from the new residual, and see what is left.
days = df.date.to_numpy()
cb_s, cb_n = prior_cum(df, ["batter"], "r"); cp_s, cp_n = prior_cum(df, ["pitcher"], "r"); pk_s, pk_n = prior_cum(df, ["site"], "r")
Xa = np.column_stack([np.ones(len(df)), cb_s / (cb_n + 300), cp_s / (cp_n + 300), pk_s / (pk_n + 2000)])
ba = ols(Xa[fit], df.r.to_numpy()[fit]); print("tough baseline coefs", np.round(ba, 3), flush=True)
df["r"] = df.r.to_numpy() - Xa @ ba; df.loc[~use, "r"] = 0.0
mse1_held = float(np.mean(df.r[held] ** 2)); print("held MSE tough baseline", mse1_held, flush=True)
run("tough")
df["look"] = df.groupby(["gid", "pitcher", "batter"], observed=True).cumcount().to_numpy() + 1
df.rename(columns={"r": "r_tough"})[["season", "date", "gid", "batter", "pitcher", "home", "woba", "k", "r_registered", "r_tough", "look", "bs", "risp", "any_on", "lead", "outs_pre"]].to_parquet(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "retro_pa_residuals.parquet"))
res = pd.DataFrame(rows)
prim = res[res.p.notna()].copy(); prim["bh_pass"] = np.concatenate([bh(g.p.to_numpy(), .10) for _, g in prim.groupby("baseline", sort=False)]); res = res.merge(prim[["baseline", "feature", "bh_pass"]], on=["baseline", "feature"], how="left")
res.to_csv(os.path.join(OUT, "part_a.csv"), index=False)
json.dump(dict(n_pa=int(len(df)), n_fit=int(fit.sum()), n_held=int(held.sum()), bK=bK, pK=pK, beta=[float(x) for x in beta],
               mse_league_only_held=float(naive), mse_baseline_held=float(mse0_held), mse_tough_held=mse1_held), open(os.path.join(OUT, "part_a_meta.json"), "w"), indent=1)
print(res.round(4).to_string())
