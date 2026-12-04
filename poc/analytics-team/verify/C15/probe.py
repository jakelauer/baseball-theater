"""C15 attack probes on a cached development season (build_cache.py). Development seasons only.
  python3 poc/analytics-team/verify/C15/probe.py --season 2024
"""
import argparse, os, sys

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C15")
import numpy as np
import pandas as pd
import c15

ap = argparse.ArgumentParser(); ap.add_argument("--season", type=int, default=2024); ap.add_argument("--boot", type=int, default=500)
a = ap.parse_args()
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
T = pd.read_parquet(f"{D}/T_{a.season}.parquet"); g = pd.read_parquet(f"{D}/g_{a.season}.parquet")
bg = pd.read_parquet(f"{D}/bg_{a.season}.parquet")
f = lambda d: f"{d['est']:+5.2f} ({d['lo']:+6.2f}, {d['hi']:+6.2f}) p={d['p']:.3f}"
NB = a.boot


def fit(T, x, controls=("sofar_z", "form30_z", "night_z")):
    T = T.dropna(subset=[x, "y", *controls])
    X = np.column_stack([np.ones(len(T)), c15.zs(T[x])] + [T[c].to_numpy(float) for c in controls])
    b, dr = c15.ols_day_boot(X, T.y.to_numpy(float), T.day.to_numpy(), n_boot=NB)
    return dict(c15.summarize(b, dr, 1), n=len(T), sd=float(T[x].std()))


# teammate-relative versions of composition readings, built the same way the builder builds `rel`
gg = g[["game_pk", "batter", "bat_home", "reading", "nsw", "rel", "night"]].merge(bg, on=["game_pk", "batter"], how="left")
for c in ("dev_inplay", "dev_nonterm", "dev_term", "dev_twok", "dev_lt2k", "xw12", "ev_inplay", "n_inplay", "n_term", "n_pitches"):
    gg["rel_" + c], _ = c15.teammate_relative(gg, c)
T = T.merge(gg.drop(columns=["bat_home", "reading", "nsw", "rel", "night"]), on=["game_pk", "batter"], how="left")
P = T[T.rel.notna()].copy()
P["xw12_z"] = c15.zs(P.xw12.fillna(P.xw12.mean()))
P["rel_xw12_z"] = c15.zs(P.rel_xw12.fillna(0))
P["ev_z"] = c15.zs(P.rel_ev_inplay.fillna(0))
P["has_ev"] = P.ev_inplay.notna().astype(float)
lo, hi = P[P.nsw <= 3], P[P.nsw >= 4]

print(f"=== season {a.season}: {len(P)} trip-3+ PAs with a primary reading; bootstrap {NB} game-day resamples ===")
print("\n[1] reproduce: primary / <=3 swings / >=4 swings (per SD of rel, and the SD in mph)")
for nm, S in [("all", P), ("<=3", lo), (">=4", hi)]:
    r = fit(S, "rel"); print(f"  {nm:4s} {f(r)}  n={r['n']}  sd={r['sd']:.2f} mph  -> {r['est']/r['sd']:+.2f} pts per mph")

print("\n[2] composition of the reading by swing-count group (batter-game level, rows with a primary reading)")
G = gg[gg.rel.notna()].copy(); G["grp"] = np.where(G.nsw <= 3, "<=3", ">=4")
G["sh_inplay"] = G.n_inplay / G.nsw; G["sh_term"] = G.n_term / G.nsw; G["sh_twok"] = G.n_twok / G.nsw
print(G.groupby("grp")[["nsw", "n_pitches", "n_swings_all", "sh_inplay", "sh_term", "sh_twok", "n_bb12", "n_k12", "xw12", "w12"]].mean().round(3).to_string())
print("  corr(rel, rel_xw12) by group:", G.groupby("grp").apply(lambda d: round(d[["rel", "rel_xw12"]].corr().iloc[0, 1], 3), include_groups=False).to_dict())
print("  corr(rel, rel_ev_inplay) by group:", G.groupby("grp").apply(lambda d: round(d[["rel", "rel_ev_inplay"]].dropna().corr().iloc[0, 1], 3), include_groups=False).to_dict())
print("  corr(rel, sofar) by group:", G.merge(T.drop_duplicates(["game_pk", "batter"])[["game_pk", "batter", "sofar"]], on=["game_pk", "batter"]).groupby("grp").apply(
    lambda d: round(d[["rel", "sofar"]].corr().iloc[0, 1], 3), include_groups=False).to_dict())
print("  mean dev (mph) by swing type, all batter-games: in-play", round(G.dev_inplay.mean(), 3), " non-terminal", round(G.dev_nonterm.mean(), 3),
      " two-strike", round(G.dev_twok.mean(), 3), " pre-two-strike", round(G.dev_lt2k.mean(), 3))

print("\n[3] add contact quality so far (trip-1/2 xwOBA, teammate-relative; and in-play exit velocity) as controls")
for nm, S in [("all", P), ("<=3", lo), (">=4", hi)]:
    r1 = fit(S, "rel", controls=("sofar_z", "form30_z", "night_z", "rel_xw12_z"))
    r2 = fit(S, "rel", controls=("sofar_z", "form30_z", "night_z", "rel_xw12_z", "ev_z", "has_ev"))
    r3 = fit(S, "rel_xw12", controls=("sofar_z", "form30_z", "night_z"))
    print(f"  {nm:4s} rel|+xw12 {f(r1)}   rel|+xw12+EV {f(r2)}   xw12 alone (rel) {f(r3)}")

print("\n[4] the reading split by swing type (teammate-relative, same controls); n = PAs with that sub-reading")
for c in ("rel_dev_inplay", "rel_dev_term", "rel_dev_nonterm", "rel_dev_twok", "rel_dev_lt2k"):
    row = [f"{nm}: {f(fit(S, c))}" for nm, S in [("all", P), ("<=3", lo), (">=4", hi)]]
    print(f"  {c:16s} " + " | ".join(row))

print("\n[5] does the <=3 effect live in batter-games whose early trips ended in balls in play?")
for nm, S in [("<=3, >=1 in-play swing", lo[lo.n_inplay >= 1]), ("<=3, no in-play swing", lo[lo.n_inplay == 0]),
              (">=4, >=1 in-play", hi[hi.n_inplay >= 1]), ("<=3, 2 in-play", lo[lo.n_inplay == 2])]:
    print(f"  {nm:26s} {f(fit(S, 'rel'))}  n={len(S)}")

print("\n[6] interaction test on all rows: rel x (nsw<=3), and rel x in-play share")
P["short"] = (P.nsw <= 3).astype(float); P["relz"] = c15.zs(P.rel)
P["relz_short"] = P.relz * P.short
X = np.column_stack([np.ones(len(P)), P.relz, P.short, P.relz_short, P.sofar_z, P.form30_z, P.night_z])
b, dr = c15.ols_day_boot(X, P.y.to_numpy(float), P.day.to_numpy(), n_boot=NB)
print("  rel:", f(c15.summarize(b, dr, 1)), " short:", f(c15.summarize(b, dr, 2)), " rel x short:", f(c15.summarize(b, dr, 3)))
P.to_parquet(f"{D}/P_{a.season}.parquet")
