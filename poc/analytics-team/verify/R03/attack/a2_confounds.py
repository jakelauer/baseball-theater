"""R03 attack a2: confounds the frozen model might not hold (development seasons only).

  taskset -c 0 python3 poc/analytics-team/verify/R03/attack/a2_confounds.py 2023 2024

Reads the builder's cached unit tables (a0 checks they equal a fresh build) plus a1's extras, and one raw pass
for the plate appearance's class-switch history and each pitcher's arsenal. Every row is loud minus soft in points
with the primary's estimator (r03.fe_ols, game-clustered CR1) unless it says otherwise.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import numpy as np, pandas as pd
import r03 as R

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "scratch")
KEY = ["game_pk", "at_bat_number", "pitch_number"]


def row(lab, r, j=0, extra=""):
    t = R.coef(r, j); print(f"  {lab:72s} {R.fmt(t)}  n={r['n']:,}{extra}")
    return t


def raw_history(y):
    """Per pitch: class switches among the PA's transitions up to the previous pitch (not into this one), the number
    of such transitions, and the pitcher-season arsenal flags (FC share, SL+ST share)."""
    s = pd.read_parquet(os.path.join(R.SAVANT, f"{y}.parquet"),
                        columns=["game_type", "game_pk", "at_bat_number", "pitch_number", "pitcher", "pitch_type"])
    s = s[s.game_type == "R"].sort_values(KEY).reset_index(drop=True)
    s["ptype"] = s.pitch_type.astype(object); s["cls"] = s.ptype.map(R.GROUP)
    g = s.groupby(["game_pk", "at_bat_number"], sort=False)
    prev = g.cls.shift(1)
    sw = ((s.cls != prev) & prev.notna() & s.cls.notna()).astype(int); tr = (prev.notna() & s.cls.notna()).astype(int)
    # cumulative up to and including pitch i, then shift one so pitch i sees transitions up to pitch i-1
    s["sw_pre"] = sw.groupby([s.game_pk, s.at_bat_number], sort=False).cumsum().groupby([s.game_pk, s.at_bat_number], sort=False).shift(1).fillna(0)
    s["tr_pre"] = tr.groupby([s.game_pk, s.at_bat_number], sort=False).cumsum().groupby([s.game_pk, s.at_bat_number], sort=False).shift(1).fillna(0)
    ars = s.groupby("pitcher").ptype.value_counts(normalize=True).unstack(fill_value=0)
    fc = ars.get("FC", 0); sl = ars.get("SL", 0) + ars.get("ST", 0)
    both = (fc >= 0.05) & (sl >= 0.05)
    s["both_fc_sl"] = s.pitcher.map(both).fillna(False)
    return s[KEY + ["sw_pre", "tr_pre", "both_fc_sl"]]


for y in [int(a) for a in sys.argv[1:]]:
    assert y in (2023, 2024)
    f = pd.read_parquet(os.path.join(R.HERE, "scratch", f"units_{y}.parquet"))
    f = f.merge(pd.read_parquet(os.path.join(OUT, f"extra_{y}.parquet")), on=KEY, how="left", validate="one_to_one")
    f = f.merge(raw_history(y), on=KEY, how="left", validate="one_to_one")
    L = f[f.arm.isin(["loud", "soft"])].reset_index(drop=True)
    print(f"\n==================== {y}: loud {int((L.arm == 'loud').sum()):,} soft {int((L.arm == 'soft').sum()):,}")
    loud = (L.arm == "loud").to_numpy(float)[:, None]; H = R.history(L)
    X = np.hstack([loud, H]); fe = [L.st, L.pitcher, L.batter]; s_ = lambda v: v.astype(str)
    pa = s_(L.game_pk) + "_" + s_(L.at_bat_number)

    print("A. Who the batter is, and the plan against him")
    row("primary (reproduced)", R.fe_ols(L.rep, X, fe, L.game_pk))
    row("+ batter x fouled class FE (he crushes this class; avoided anyway)", R.fe_ols(L.rep, X, fe + [s_(L.batter) + L.cls], L.game_pk))
    row("+ batter x fouled class x pitcher hand-free: batter x class x balls FE", R.fe_ols(L.rep, X, fe + [s_(L.batter) + L.cls + s_(L.balls)], L.game_pk))
    row("+ pitcher x batter FE (the matchup's plan, all season)", R.fe_ols(L.rep, X, fe + [s_(L.pitcher) + "_" + s_(L.batter)], L.game_pk))
    row("+ batter x game FE (his form tonight)", R.fe_ols(L.rep, X, fe + [s_(L.batter) + "_" + s_(L.game_pk)], L.game_pk))
    r = R.fe_ols(L.rep, X, fe + [pa], L.game_pk)
    row("+ plate-appearance FE (loud vs soft fouls inside one PA)", r)
    row("+ catcher FE", R.fe_ols(L.rep, X, fe + [s_(L.fielder_2)], L.game_pk))
    row("+ pitcher x catcher FE (the battery)", R.fe_ols(L.rep, X, fe + [s_(L.pitcher) + "_" + s_(L.fielder_2)], L.game_pk))
    row("+ catcher x game FE (the catcher's plan tonight)", R.fe_ols(L.rep, X, fe + [s_(L.fielder_2) + "_" + s_(L.game_pk)], L.game_pk))
    row("primary, errors clustered by pitcher instead of game", R.fe_ols(L.rep, X, fe, L.pitcher))
    row("primary, errors clustered by batter instead of game", R.fe_ols(L.rep, X, fe, L.batter))

    print("B. The fouled pitch itself (quality and location)")
    # finer location: class x 0.25 ft plate_x x 0.2 of zone height FE, replaces Savant's zone cell in the stratum
    zm = (L.sz_top + L.sz_bot) / 2; zh = (L.sz_top - L.sz_bot) / 2
    gx = np.floor(L.plate_x / 0.25).clip(-8, 8).fillna(99).astype(int).astype(str)
    gz = np.floor((L.plate_z - zm) / zh / 0.2).clip(-10, 10).fillna(99).astype(int).astype(str)
    st_fine = L.cls + "|" + s_(L.balls) + "|" + gx + "|" + gz + "|" + L.pre1.fillna(2).astype(int).astype(str) + "|" + s_(L.ubin)
    row("stratum with a 0.25 ft x 0.2-zone-height location grid instead of zone", R.fe_ols(L.rep, X, [st_fine, L.pitcher, L.batter], L.game_pk))
    pt = s_(L.pitcher) + L.ptype.astype(str)
    dvs = L.release_speed - L.groupby(pt).release_speed.transform("mean")
    dsp = L.release_spin_rate - L.groupby(pt).release_spin_rate.transform("mean")
    dmv = np.hypot(L.pfx_x - L.groupby(pt).pfx_x.transform("mean"), L.pfx_z - L.groupby(pt).pfx_z.transform("mean"))
    Q = R.dummies(*[pd.qcut(v, 10, labels=False, duplicates="drop").fillna(-1) for v in (dvs, dsp, dmv)])
    row("+ speed, spin, movement vs his season mean for the type (deciles)", R.fe_ols(L.rep, np.hstack([X, Q]), fe, L.game_pk))
    row("+ pitcher x exact pitch type FE", R.fe_ols(L.rep, X, fe + [pt], L.game_pk))
    m = ~L.both_fc_sl.to_numpy(bool); Lm = L[m]
    row("only pitchers who don't throw both a cutter and a slider/sweeper (>= 5% each)",
        R.fe_ols(Lm.rep, np.hstack([(Lm.arm == "loud").to_numpy(float)[:, None], R.history(Lm)]), [Lm.st, Lm.pitcher, Lm.batter], Lm.game_pk))
    m = ~L.ptype.isin(["FC", "SL", "ST"]).to_numpy(); Lm = L[m]
    row("fouled pitch not FC, SL or ST (the cross-class boundary)",
        R.fe_ols(Lm.rep, np.hstack([(Lm.arm == "loud").to_numpy(float)[:, None], R.history(Lm)]), [Lm.st, Lm.pitcher, Lm.batter], Lm.game_pk))

    print("C. Two-strike count paths and history")
    for lab, mm in (("balls 0", L.balls == 0), ("balls 1", L.balls == 1), ("balls 2", L.balls == 2), ("balls 3 (full count)", L.balls == 3),
                    ("first two-strike foul of the PA", L.prior_f2 == 0), ("after an earlier two-strike foul", L.prior_f2 >= 1),
                    ("fouled pitch was a repeat (pre1 = 1)", L.pre1 == 1), ("fouled pitch was a switch (pre1 = 0)", L.pre1 == 0),
                    ("pitch 3 or earlier of the PA (pnum <= 2)", L.pnum <= 2), ("pitch 4 or later", L.pnum >= 3)):
        Lm = L[mm.to_numpy(bool)]
        row(lab, R.fe_ols(Lm.rep, np.hstack([(Lm.arm == "loud").to_numpy(float)[:, None], R.history(Lm)]), [Lm.st, Lm.pitcher, Lm.batter], Lm.game_pk))
    sat = L.st + "|" + s_(L.looks.clip(upper=3)) + s_(L.run.clip(upper=3)) + s_(L.pnum.clip(upper=9)) + s_(L.prior_f2.clip(upper=3))
    row("history fully interacted with the stratum (one FE)", R.fe_ols(L.rep, loud, [sat, L.pitcher, L.batter], L.game_pk))
    rate = (L.sw_pre / L.tr_pre.where(L.tr_pre > 0)).fillna(-1)
    Hs = R.dummies(pd.cut(rate, [-2, -0.5, 0.01, 0.34, 0.51, 0.99, 1.01], labels=False), L.sw_pre.clip(upper=4))
    row("+ switch count and switch rate earlier in the PA (before the previous pitch)", R.fe_ols(L.rep, np.hstack([X, Hs]), fe, L.game_pk))

    print("D. Placebos that a 'mixing' plate appearance would fail")
    Lp = L[L.pre2.notna()].reset_index(drop=True); Xp = np.column_stack([(Lp.arm == "loud").to_numpy(float), R.dummies(Lp.pnum.clip(upper=9), Lp.prior_f2.clip(upper=3))])
    row("registered two-back placebo (reproduced)", R.fe_ols(Lp.pre2, Xp, [Lp.st, Lp.pitcher, Lp.batter], Lp.game_pk))
    for v in (1, 0):
        mm = (Lp.pre1 == v).to_numpy(); Lq = Lp[mm]
        row(f"  two-back placebo within pre1 = {v}", R.fe_ols(Lq.pre2, Xp[mm], [Lq.st, Lq.pitcher, Lq.batter], Lq.game_pk),
            extra=f"  (share of rows {mm.mean():.2f})")
    Lp["tr12"] = (Lp.pv1 == Lp.pv2).astype(float)
    row("transition placebo: pitch two back same class as pitch one back", R.fe_ols(Lp.tr12, Xp, [Lp.st, Lp.pitcher, Lp.batter], Lp.game_pk))
    Lr = Lp[Lp.tr_pre > 0].reset_index(drop=True); mm = (Lp.tr_pre > 0).to_numpy()
    row("switch-rate placebo: share of earlier transitions (to the previous pitch) that switched",
        R.fe_ols(Lr.sw_pre / Lr.tr_pre, Xp[mm], [Lr.st, Lr.pitcher, Lr.batter], Lr.game_pk))

    print("E. Dose sign: medium minus soft along the ladder (registered: <= 0)")
    M = f[f.arm.isin(["med", "soft"])].reset_index(drop=True); med = (M.arm == "med").to_numpy(float)[:, None]
    print(f"  raw medium minus soft {100 * (M[M.arm == 'med'].rep.mean() - M[M.arm == 'soft'].rep.mean()):+.2f}")
    row("class only", R.fe_ols(M.rep, med, [M.cls], M.game_pk))
    row("class x usage bin", R.fe_ols(M.rep, med, [M.cls + s_(M.ubin)], M.game_pk))
    row("full stratum", R.fe_ols(M.rep, med, [M.st], M.game_pk))
    row("full stratum + history + pitcher + batter (registered model, two-arm)", R.fe_ols(M.rep, np.hstack([med, R.history(M)]), [M.st, M.pitcher, M.batter], M.game_pk))
    print(f"  mean norm of the fouled class: medium {M[M.arm == 'med'].use.mean():.3f}, soft {M[M.arm == 'soft'].use.mean():.3f}; "
          f"FB share medium {(M[M.arm == 'med'].cls == 'FB').mean():.3f}, soft {(M[M.arm == 'soft'].cls == 'FB').mean():.3f}")
    del f, L, M
