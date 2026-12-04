"""C15 attack, second probes: dose-response by swing count, starter vs reliever, platoon and lineup slot,
survivorship within swing-count groups, and the heterogeneity test pooled over 2024 and 2023 Aug-Sep.
Needs probe.py's P_<season>.parquet and build_cache.py's late_<season>.parquet. Development seasons only.
  python3 poc/analytics-team/verify/C15/probe2.py
"""
import os, sys

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C15")
import numpy as np
import pandas as pd
import c15

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
NB = 500
f = lambda d: f"{d['est']:+5.2f} ({d['lo']:+6.2f}, {d['hi']:+6.2f}) p={d['p']:.3f}"
CTL = ("sofar_z", "form30_z", "night_z")


def fit(T, x, controls=CTL, std=True):
    T = T.dropna(subset=[x, "y", *controls])
    xv = c15.zs(T[x]) if std else T[x].to_numpy(float)
    X = np.column_stack([np.ones(len(T)), xv] + [T[c].to_numpy(float) for c in controls])
    b, dr = c15.ols_day_boot(X, T.y.to_numpy(float), T.day.to_numpy(), n_boot=NB)
    return dict(c15.summarize(b, dr, 1), n=len(T))


def context(season):
    """Per batter-game: lineup slot (order of first PA within his team), starter's hand vs his, from pitch rows."""
    Q = pd.read_parquet(f"{c15.LAB}/unified_{season}.parquet", columns=["game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "p_throws", "bat_home"])
    first = Q.sort_values(["game_pk", "at_bat", "pitch_n"]).drop_duplicates(["game_pk", "bat_home"])[["game_pk", "bat_home", "pitcher"]].rename(columns={"pitcher": "starter"})
    fb = Q.groupby(["game_pk", "bat_home", "batter"]).agg(first_ab=("at_bat", "min"), stand=("stand", "first")).reset_index()
    fb["slot"] = fb.groupby(["game_pk", "bat_home"]).first_ab.rank(method="first").astype(int)
    sh = Q.drop_duplicates("pitcher")[["pitcher", "p_throws"]].rename(columns={"pitcher": "starter", "p_throws": "st_hand"})
    fb = fb.merge(first, on=["game_pk", "bat_home"]).merge(sh, on="starter", how="left")
    fb["platoon_adv"] = (fb.stand.astype(str) != fb.st_hand.astype(str)).astype(float)   # switch hitters count as advantaged
    fb.loc[fb.stand.astype(str) == "S", "platoon_adv"] = 1.0
    return fb[["game_pk", "batter", "slot", "platoon_adv"]]


R = {}
for s in (2024, 2023):
    P = pd.read_parquet(f"{D}/P_{s}.parquet")
    late = pd.read_parquet(f"{D}/late_{s}.parquet")
    P = P.merge(late[["game_pk", "batter", "at_bat", "same_pitcher", "inning"]], on=["game_pk", "batter", "at_bat"], how="left")
    print(f"\n==================== {s} ({len(P)} PAs) ====================")
    print("\n[a] dose-response by competitive swings in trips 1-2 (per SD of rel within the cell; and per mph)")
    for k, S in [("1", P[P.nsw == 1]), ("2", P[P.nsw == 2]), ("3", P[P.nsw == 3]), ("4", P[P.nsw == 4]), ("5", P[P.nsw == 5]), ("6+", P[P.nsw >= 6])]:
        r = fit(S, "rel"); m = fit(S, "rel", std=False)
        print(f"  nsw={k:3s} per SD {f(r)}   per mph {m['est']:+5.2f} ({m['lo']:+.2f}, {m['hi']:+.2f})  n={r['n']}")
    # heterogeneity: per-mph slopes in <=3 and >=4 within one model (interaction), and a linear-in-nsw interaction
    P["short"] = (P.nsw <= 3).astype(float)
    P["rel_mph"] = P.rel; P["rel_x_short"] = P.rel * P.short; P["rel_x_nsw"] = P.rel * (P.nsw.clip(upper=8) - 3.2)
    for nm, cols in [("rel x short (per mph)", ["rel_mph", "short", "rel_x_short"]), ("rel x (nsw-3.2) (per mph)", ["rel_mph", "nsw", "rel_x_nsw"])]:
        T = P.dropna(subset=["rel", "y"])
        X = np.column_stack([np.ones(len(T))] + [T[c].to_numpy(float) for c in cols] + [T[c].to_numpy(float) for c in CTL])
        b, dr = c15.ols_day_boot(X, T.y.to_numpy(float), T.day.to_numpy(), n_boot=NB)
        R[(s, nm)] = (b[3] * 1000, (dr[:, 3] * 1000).std())
        print(f"  {nm}: main {f(c15.summarize(b, dr, 1))}; interaction {f(c15.summarize(b, dr, 3))}")

    print("\n[b] context: lineup slot and platoon vs the starter")
    cx = context(s)
    P = P.merge(cx, on=["game_pk", "batter"], how="left")
    G = P.drop_duplicates(["game_pk", "batter"])
    G = G.assign(grp=np.where(G.nsw <= 3, "<=3", ">=4"))
    print("  mean slot / platoon_adv by group:", G.groupby("grp")[["slot", "platoon_adv"]].mean().round(3).to_dict())
    print("  corr(rel, slot), corr(rel, platoon_adv):", round(G[["rel", "slot"]].corr().iloc[0, 1], 3), round(G[["rel", "platoon_adv"]].corr().iloc[0, 1], 3))
    P["slot_z"] = c15.zs(P.slot.fillna(5)); P["plat_z"] = c15.zs(P.platoon_adv.fillna(0.5))
    for nm, S in [("all", P), ("<=3", P[P.nsw <= 3]), (">=4", P[P.nsw >= 4])]:
        print(f"  {nm:4s} + slot + platoon controls: {f(fit(S, 'rel', controls=CTL + ('slot_z', 'plat_z')))}")

    print("\n[c] survivorship within groups: share of batter-games with a reading and no trip 3, by fifth of rel (%)")
    g = pd.read_parquet(f"{D}/g_{s}.parquet"); g = g[g.rel.notna()]
    has3 = g.set_index(["game_pk", "batter"]).index.isin(P.set_index(["game_pk", "batter"]).index)
    g = g.assign(no3=~has3)
    for nm, S in [("<=3", g[g.nsw <= 3]), (">=4", g[g.nsw >= 4])]:
        q = S.groupby(pd.qcut(S.rel, 5, labels=False)).no3.mean() * 100
        print(f"  {nm}: {[round(v, 1) for v in q]}  (n batter-games {len(S)})")
    print("  no-trip-3 share by nsw:", (g.groupby(g.nsw.clip(upper=6)).no3.mean() * 100).round(1).to_dict())

    print("\n[d] late PAs per batter-game, and the effect on trip 3 alone (one PA per batter-game) vs trip 4+")
    P["late_n"] = P.groupby(["game_pk", "batter"]).y.transform("size")
    print("  corr(rel, late_n):", round(P.drop_duplicates(["game_pk", "batter"])[["rel", "late_n"]].corr().iloc[0, 1], 3))
    print("  share of late PAs vs a pitcher he already faced in trips 1-2: <=3", round(P[P.nsw <= 3].same_pitcher.mean(), 3), ">=4", round(P[P.nsw >= 4].same_pitcher.mean(), 3))
    for nm, S in [("same pitcher", P[P.same_pitcher == True]), ("new pitcher", P[P.same_pitcher == False])]:
        print(f"  {nm:12s} all {f(fit(S, 'rel'))} | <=3 {f(fit(S[S.nsw <= 3], 'rel'))} | >=4 {f(fit(S[S.nsw >= 4], 'rel'))}")
    for nm, S in [("trip 3 only", P[P.pa_idx == 3]), ("trip 4+ only", P[P.pa_idx >= 4])]:
        print(f"  {nm:12s} all {f(fit(S, 'rel'))} | <=3 {f(fit(S[S.nsw <= 3], 'rel'))} | >=4 {f(fit(S[S.nsw >= 4], 'rel'))}")

print("\n[e] pooled (inverse-variance) heterogeneity across 2024 and 2023 Aug-Sep, interaction per mph")
for nm in ("rel x short (per mph)", "rel x (nsw-3.2) (per mph)"):
    e = np.array([R[(s, nm)][0] for s in (2024, 2023)]); se = np.array([R[(s, nm)][1] for s in (2024, 2023)])
    w = 1 / se ** 2; pe = (w * e).sum() / w.sum(); ps = np.sqrt(1 / w.sum())
    from scipy.stats import norm
    print(f"  {nm}: 2024 {e[0]:+.2f}+/-{se[0]:.2f}, 2023 {e[1]:+.2f}+/-{se[1]:.2f}; pooled {pe:+.2f}+/-{ps:.2f}, z={pe/ps:+.2f}, p={2*norm.sf(abs(pe/ps)):.3f}")
