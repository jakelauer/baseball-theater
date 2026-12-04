"""C15 attack: rebuild a development season with the builder's own c15.py (unchanged) and cache the per-PA table,
plus per-batter-game swing composition and trip-1/2 contact quality, for the probes in probe.py.

Development seasons only (c15.guard_season refuses 2025+). Run from the worktree root:
  python3 poc/analytics-team/verify/C15/build_cache.py --season 2024
"""
import argparse, os, sys, resource

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C15")
import numpy as np
import pandas as pd
import c15

ap = argparse.ArgumentParser(); ap.add_argument("--season", type=int, default=2024); a = ap.parse_args()
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
s = a.season
frozen = c15.load_frozen()
meta24 = None
if s == 2023:
    _, _, meta24 = c15.season_inputs(2024)
P, pa, meta = c15.season_inputs(s, meta_2024=meta24)
T, g, C, pas, surv = c15.build_season(s, frozen, P, pa)

# extra pitch columns the builder does not load: xwOBA, exit velocity, event, inning
X = pd.read_parquet(f"{c15.LAB}/unified_{s}.parquet", columns=["game_pk", "at_bat", "pitch_n", "xwoba", "ls", "event", "inning"])
key = ["game_pk", "at_bat", "pitch_n"]

# competitive swings in trips 1-2 with their deviation, as the reading uses them
E = C[(C.season == s) & C.norm.notna()].merge(pas, on=["game_pk", "batter", "at_bat"])
E = E[E.pa_idx <= 2].assign(dev=lambda d: d.adj - d.norm).merge(X[key + ["ls"]], on=key, how="left")
E["two_k"] = E.strikes >= 2
E["inplay"] = E.cls == "inplay"
E["kwhiff"] = (E.cls == "whiff") & E.two_k          # strikeout swing (PA-ending whiff)
E["terminal"] = E.inplay | E.kwhiff
for nm, m in [("inplay", E.inplay), ("nonterm", ~E.terminal), ("term", E.terminal), ("twok", E.two_k), ("lt2k", ~E.two_k)]:
    E["s_" + nm] = E.dev.where(m, 0.0); E["c_" + nm] = m.astype(float)
E["ls_ip"] = E.ls.where(E.inplay)
agg = {c: (c, "sum") for c in E.columns if c.startswith(("s_", "c_"))}
comp = E.groupby(["game_pk", "batter"]).agg(n_inplay=("inplay", "sum"), n_kwhiff=("kwhiff", "sum"), n_twok=("two_k", "sum"),
                                             n_term=("terminal", "sum"), ev_inplay=("ls_ip", "mean"), **agg).reset_index()
for nm in ("inplay", "nonterm", "term", "twok", "lt2k"):
    comp["dev_" + nm] = comp["s_" + nm] / comp["c_" + nm].where(comp["c_" + nm] > 0)
comp = comp.drop(columns=[c for c in comp.columns if c.startswith(("s_", "c_"))])

# all swings (not only competitive) in trips 1-2 and pitches seen: how short were his early trips?
P2 = P[P.season == s].merge(pas, on=["game_pk", "batter", "at_bat"])
P2 = P2[P2.pa_idx <= 2]
allsw = P2.assign(sw=P2.cls.isin(c15.SWING), sw_bs=P2.cls.isin(c15.SWING) & P2.bat_speed.notna()).groupby(["game_pk", "batter"]).agg(
    n_pitches=("sw", "size"), n_swings_all=("sw", "sum"), n_swings_bs=("sw_bs", "sum")).reset_index()

# trip-1/2 PA outcomes: xwOBA so far (contact quality), events
PA12 = P2[P2.is_pa].merge(X[key + ["xwoba", "event"]], on=key, how="left")
PA12 = PA12.assign(bb=PA12.event.isin(["walk", "intent_walk", "hit_by_pitch"]), k=PA12.event.isin(["strikeout", "strikeout_double_play"]))
early = PA12.groupby(["game_pk", "batter"]).agg(xw12=("xwoba", "mean"), w12=("woba", "mean"), n_bb12=("bb", "sum"), n_k12=("k", "sum"),
                                                n_pa12=("is_pa", "size")).reset_index()

# per trip-3+ PA: inning, pitcher, PA-level xwOBA, and whether the pitcher is the same one he faced in trips 1-2
L = P[(P.season == s) & P.is_pa].merge(pas, on=["game_pk", "batter", "at_bat"])
L = L[L.pa_idx >= 3].merge(X[key + ["xwoba", "inning"]], on=key, how="left")[["game_pk", "batter", "day", "at_bat", "pa_idx", "pitcher", "inning", "xwoba", "p_throws"]]
sp12 = P2.groupby(["game_pk", "batter"]).pitcher.agg(lambda v: set(v)).rename("p12").reset_index()
L = L.merge(sp12, on=["game_pk", "batter"], how="left")
L["same_pitcher"] = [p in (q if isinstance(q, set) else set()) for p, q in zip(L.pitcher, L.p12)]
L = L.drop(columns=["p12"])

# c15.outcome_rows drops at_bat; rebuild the same rows keeping it (same logic) and check they match T exactly
A = pa[pa.season == s].merge(pas, on=["game_pk", "batter", "at_bat"])
LA = A[A.pa_idx >= 3][["game_pk", "batter", "at_bat", "pa_idx", "r"]].copy()
Lc = c15.outcome_rows(pa, pas, s)
assert len(Lc) == len(LA.merge(Lc[["game_pk", "batter"]].drop_duplicates(), on=["game_pk", "batter"]))
LA = LA.merge(T[["game_pk", "batter"]].drop_duplicates(), on=["game_pk", "batter"])
k = ["game_pk", "batter", "r"]
TT = T.sort_values(k, kind="stable").reset_index(drop=True)
LA = LA.sort_values(k, kind="stable").reset_index(drop=True)
assert len(TT) == len(LA) and (TT.game_pk.values == LA.game_pk.values).all() and np.allclose(TT.r.values, LA.r.values)
T = pd.concat([TT, LA[["at_bat", "pa_idx"]]], axis=1)
T.to_parquet(f"{OUT}/T_{s}.parquet")
g.to_parquet(f"{OUT}/g_{s}.parquet")
comp.merge(allsw, on=["game_pk", "batter"], how="outer").merge(early, on=["game_pk", "batter"], how="outer").to_parquet(f"{OUT}/bg_{s}.parquet")
L.to_parquet(f"{OUT}/late_{s}.parquet")
print("T rows", len(T), "peak MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
