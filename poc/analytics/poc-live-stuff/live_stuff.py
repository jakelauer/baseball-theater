"""Today's stuff: does a pitcher's stuff today, against his own norm, say how the rest of
his outing goes, beyond pitch count, times through the order and results so far today?

Pre-registration: prereg/poc-live-stuff.md. Fit 2024, report 2025 (not clean), confirm 2026.
Run: python3 -I poc-live-stuff/live_stuff.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
import pitches
from pa_baseline import pa_with_baseline
from harness import prior_cum, ols, decile_gap

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
seasons = [2023, 2024, 2025] + ([2026] if os.path.exists(os.path.join(pitches.DATA, "statsapi_1_2026.done")) else [])
P = pd.concat([pitches.load(y) for y in seasons], ignore_index=True)
pa, bmeta = pa_with_baseline(P)

# running totals within a pitcher's game (before this pitch), and his norm from earlier days this season
hard = (P.ptype.isin(["FF", "SI"]) & P.speed.notna()).to_numpy()
swing = P.cls.isin(["whiff", "foul", "inplay"]).to_numpy(); bip = ((P.cls == "inplay") & P.ls.notna()).to_numpy()
src = {"spd": (np.where(hard, P.speed, 0.0), hard), "wh": ((P.cls == "whiff").to_numpy(float), swing),
       "csw": (P.cls.isin(["called", "whiff"]).to_numpy(float), np.ones(len(P), bool)),
       "ball": ((P.cls == "ball").to_numpy(float), np.ones(len(P), bool)), "ev": (np.where(bip, P.ls, 0.0), bip)}
K = {"spd": 5, "wh": 10, "csw": 20, "ball": 20, "ev": 3}
gk = [P.game_pk.to_numpy(), P.pitcher.to_numpy()]
cols = {"game_pk": P.game_pk.to_numpy(), "at_bat": P.at_bat.to_numpy(), "g_n": P.groupby(["game_pk", "pitcher"]).cumcount().to_numpy()}
for nm, (v, m) in src.items():
    sv = pd.Series(np.where(m, v, 0.0)); sm = pd.Series(m.astype(float))
    gs = sv.groupby(gk).cumsum() - sv; gn = sm.groupby(gk).cumsum() - sm
    P["_v"] = np.where(m, v, 0.0)
    ns, nn = prior_cum(P, ["pitcher", "season"], "_v", mask=m)
    norm = ns / np.maximum(nn, 1)
    cols["d_" + nm] = np.where(nn >= (100 if nm in ("csw", "ball") else 30), (gs - gn * norm) / (gn + K[nm]), np.nan)  # shrunk (today - norm)
    if nm == "csw": cols["n_prior"] = nn
first = pd.DataFrame(cols).groupby(["game_pk", "at_bat"]).head(1)
pa = pa.merge(first, on=["game_pk", "at_bat"], how="left")
# competitor pieces
pa["look"] = pa.groupby(["game_pk", "pitcher", "batter"]).cumcount() + 1
pa["bf_today"] = pa.groupby(["game_pk", "pitcher"]).cumcount()
pa["sp"] = (pa.groupby(["game_pk", "bat_home"]).pitcher.transform("first") == pa.pitcher).astype(float)
rs = pa.groupby(["game_pk", "pitcher"]).r.cumsum() - pa.r
pa["res_today"] = rs / (pa.bf_today + 10)
# Adversarial control, added after the 2025 run (not pre-registered): "results so far today" may
# only be the day's run environment (park, weather, plate umpire), which the baseline does not
# know. The other side's hitters-vs-pitchers results earlier in the same game see the same
# environment but not this pitcher, so they are the placebo.
side_cs = pa.groupby(["game_pk", "bat_home"]).r.cumsum() - pa.r; side_n = pa.groupby(["game_pk", "bat_home"]).cumcount()
all_cs = pa.groupby("game_pk").r.cumsum() - pa.r; all_n = pa.groupby("game_pk").cumcount()
pa["env_today"] = (all_cs - side_cs) / ((all_n - side_n) + 10)
# Second control (also post-hoc): the baseline may simply under- or over-rate this pitcher.
# His residual over all earlier days (career within the data), shrunk, stands in for that.
cs_, cn_ = prior_cum(pa, ["pitcher"], "r"); pa["mem"] = cs_ / (cn_ + 300)
F = ["d_spd", "d_wh", "d_csw", "d_ball", "d_ev"]
ok = ((pa.g_n >= 15) & (pa.n_prior >= 100) & pa[F].notna().all(axis=1)).to_numpy()
r = pa.r.to_numpy(); days = pa.date.to_numpy()
C0 = np.column_stack([np.ones(len(pa)), pa.g_n, pa.look == 2, pa.look >= 3, pa.sp]).astype(float)   # no results-so-far
C1 = np.column_stack([C0, pa.res_today]).astype(float)                                                # M0
S = pa[F].to_numpy(float)
fit = ok & (pa.season == 2024).to_numpy()
models = {"no box score": C0, "M0 (count, look, starter, results so far)": C1, "stuff only (no results so far)": np.column_stack([C0, S]),
          "M1 (M0 + stuff)": np.column_stack([C1, S]),
          "M0 + placebo + pitcher memory": np.column_stack([C1, pa.env_today, pa.mem]).astype(float),
          "M1 + placebo + pitcher memory": np.column_stack([C1, S, pa.env_today, pa.mem]).astype(float)}
coef = {k: ols(X[fit], r[fit]) for k, X in models.items()}
sd = {f: float(np.nanstd(pa[f].to_numpy()[fit])) for f in F}
index = (models["M1 (M0 + stuff)"] @ coef["M1 (M0 + stuff)"]) - (C1 @ coef["M0 (count, look, starter, results so far)"])
out = dict(seasons=seasons, baseline=bmeta, n_fit=int(fit.sum()),
           m1_stuff_coefs_per_sd_in_woba_points={f: float(1000 * coef["M1 (M0 + stuff)"][C1.shape[1] + i] * sd[f]) for i, f in enumerate(F)},
           placebo=dict(results_today_coef_with_placebo=float(coef["M0 + placebo + pitcher memory"][C1.shape[1] - 1]),
                        other_side_coef=float(coef["M0 + placebo + pitcher memory"][-2]),
                        pitcher_memory_coef=float(coef["M0 + placebo + pitcher memory"][-1]),
                        stuff_coefs_with_placebo_per_sd_pts={f: float(1000 * coef["M1 + placebo + pitcher memory"][C1.shape[1] + i] * sd[f]) for i, f in enumerate(F)}),
           m0_results_today_coef=float(coef["M0 (count, look, starter, results so far)"][-1]), by_season={})
rng = np.random.default_rng(7)
for s in seasons[2:]:
    m = ok & (pa.season == s).to_numpy()
    mse = {k: float(np.mean((r[m] - X[m] @ coef[k]) ** 2)) for k, X in models.items()}
    d = (r[m] - models["M1 (M0 + stuff)"][m] @ coef["M1 (M0 + stuff)"]) ** 2 - (r[m] - C1[m] @ coef["M0 (count, look, starter, results so far)"]) ** 2
    t = pd.DataFrame({"d": days[m], "x": d, "n": 1.0}).groupby("d").sum().to_numpy()
    bs = [t[i, 0].sum() / t[i, 1].sum() for i in (rng.integers(0, len(t), len(t)) for _ in range(1000))]
    gap = decile_gap(index[m], r[m], days[m]); gap_res = decile_gap(pa.res_today.to_numpy()[m], r[m], days[m])
    gap_env = decile_gap(pa.env_today.to_numpy()[m], r[m], days[m])
    gap_v = decile_gap(pa.d_spd.to_numpy()[m], r[m], days[m])
    out["by_season"][s] = dict(n=int(m.sum()), mse=mse, m1_minus_m0_mse_ppm=1e6 * float(d.mean()) / mse["M0 (count, look, starter, results so far)"],
                               m1_minus_m0_ci_ppm=[1e6 * float(np.quantile(bs, q)) / mse["M0 (count, look, starter, results so far)"] for q in (.025, .975)],
                               stuff_index_gap_pts=[1000 * float(x) for x in gap[:3]], stuff_index_p=float(gap[3]),
                               results_so_far_gap_pts=[1000 * float(x) for x in gap_res[:3]],
                               other_side_results_gap_pts=[1000 * float(x) for x in gap_env[:3]],
                               fastball_speed_alone_gap_pts=[1000 * float(x) for x in gap_v[:3]],
                               index_decile_cut=[float(np.nanquantile(index[m], q)) for q in (.1, .9)])
json.dump(out, open(os.path.join(OUT, "live_stuff.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
