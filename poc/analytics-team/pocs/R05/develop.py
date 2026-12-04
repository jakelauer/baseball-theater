"""R05 development driver. Development seasons only: fitted on 2023-2024; 2025 is a replication check (run through
judge.py, unchanged). Never 2026.

  python3 poc/analytics-team/pocs/R05/develop.py season 2023     # every frozen read on one season -> scratch/dev_2023.log
  python3 poc/analytics-team/pocs/R05/develop.py pooled          # 2023 + 2024 pooled, plus the recorded variants
  python3 poc/analytics-team/pocs/R05/develop.py power           # power of the frozen rule, from saved per-season fits

The primary specification, pass marks and placebo rules were written into r05.py (from the screen's required changes)
before the first run of this file. Every variant run here is printed and counted in PREREG.md.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r05, judge

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "scratch"); os.makedirs(OUT, exist_ok=True)
DEV = (2023, 2024)


def save(name, R):
    """Point values, intervals, se, effective n for every fit in R (no draws) -> scratch/<name>.json."""
    out = {}
    for k, f in R.items():
        if isinstance(f, dict) and "_names" in f:
            out[k] = {n: list(map(float, f[n])) for n in f["_names"]}
            out[k].update(_n=f["_n"], _eff=f["_eff"], _games=f["_games"])
        elif not isinstance(f, dict) or k == "cat_share": out[k] = f
    json.dump(out, open(os.path.join(OUT, f"{name}.json"), "w"), indent=1, default=float)


def stage_season(y):
    assert y in (2023, 2024, 2025)
    t0 = time.time(); d = r05.build(y)
    judge.integrity(d)
    R = r05.analyze(d); V = r05.verdict(R); judge.report(R, V); save(f"dev_{y}", R)
    print(f"\n{y}: frozen rule would say {'PASS' if V['pass'] else 'FAIL'} ({time.time() - t0:.0f}s)")


def pooled_frame():
    parts = []; off = 0
    for y in DEV:
        d = r05.build(y); d["pg"] = d.pg + off; off = int(d.pg.max()) + 1; parts.append(d)
    return pd.concat(parts, ignore_index=True)


def stage_pooled():
    t0 = time.time(); d = pooled_frame()
    R = r05.analyze(d); V = r05.verdict(R); judge.report(R, V); save("dev_pooled", R)
    print(f"\npooled 2023-24: frozen rule would say {'PASS' if V['pass'] else 'FAIL'}")
    s = r05.base_units(d); u = r05.dose_units(s)
    print("\nRECORDED VARIANTS (pooled 2023-24; primary share coefficient unless named)")
    xs = r05.primary_x()
    V_ = {"v1 screen's exact control list (no p_wsf)": [c for c in xs if c != "p_wsf"],
          "v2 + b_wsf (his whiff/swing vs this pitcher in earlier PAs, any type)": xs + ["b_wsf"],
          "v3 no current-pitch location": r05.primary_x(loc=False)}
    for name, x in V_.items(): print(f"  {name}: {r05.fmt(r05.fit(u, 'whiff', x, 'shr'), 'shr')}")
    for tr in (2, 3): print(f"  v4 trip {tr} only: {r05.fmt(r05.fit(u[u.trip.eq(tr)], 'whiff', [c for c in xs if c != 'trip3'], 'shr'), 'shr')}")
    q = u.dropna(subset=["cbox"])
    for nm, m in (("in", q.cbox.eq(1)), ("out of", q.cbox.eq(0))):
        print(f"  v5 current swing {nm} the box: {r05.fmt(r05.fit(q[m], 'whiff', [c for c in xs if c != 'cbox'], 'shr'), 'shr')}")
    one = u[u.dose.eq(1)]
    print(f"  v6 exactly one earlier look, swung vs took: {r05.fmt(r05.fit(one, 'whiff', [c for c in xs if c not in r05.DOSE_D], 'shr'), 'shr')}")
    print(f"({time.time() - t0:.0f}s)")


def power(se, truths, sec_ratio, se_sec, se_nb, nb_true=0.0, literal_band=False, sims=200000, seed=6):
    """Chance the frozen rule passes on one season, by simulation under normal sampling with the given se.

    Primary ~ N(truth, se); secondary (also the own half-gap the neighbour gate compares with) ~ N(truth * sec_ratio,
    se_sec), drawn independently of the primary (conservative for the joint pass); placebos (a) and (b) assumed to
    pass (in development both sat on the passing side by more than an interval half-width); neighbour ~ N(nb_true,
    se_nb), judged by c06.neighbour_ok, or with `literal_band` by the screen's interval-within-+-1.0 band.
    Returns {truth: (P(pass), P(primary part alone))}."""
    rng = np.random.default_rng(seed); out = {}
    for t in truths:
        p = rng.normal(t, se, sims); s = rng.normal(t * sec_ratio, se_sec, sims); nb = rng.normal(nb_true, se_nb, sims)
        prim = (p <= r05.PASS_PRIMARY) & (p + 1.96 * se < 0)
        if literal_band: nb_ok = (nb - 1.96 * se_nb >= -r05.NB_BAND) & (nb + 1.96 * se_nb <= r05.NB_BAND)
        else: nb_ok = ~((np.sign(nb) == np.sign(s)) & (np.abs(nb) >= 0.5 * np.abs(s)))
        out[t] = (float((prim & (s < 0) & nb_ok).mean()), float(prim.mean()))
    return out


def stage_power():
    J = {y: json.load(open(os.path.join(OUT, f"dev_{y}.json"))) for y in (2024, 2025) if os.path.exists(os.path.join(OUT, f"dev_{y}.json"))}
    P = json.load(open(os.path.join(OUT, "dev_pooled.json")))
    for y, j in J.items():
        print(f"{y}: primary se {j['primary']['shr'][3] * 100:.2f}, secondary se {j['secondary']['l_dif'][3] * 100:.2f}, neighbour se {j['neighbour']['nb_dif'][3] * 100:.2f}")
    se = np.mean([j["primary"]["shr"][3] for j in J.values()]); se_s = np.mean([j["secondary"]["l_dif"][3] for j in J.values()])
    se_nb = np.mean([j["neighbour"]["nb_dif"][3] for j in J.values()])
    ratio = P["secondary"]["l_dif"][0] / P["primary"]["shr"][0]
    truths = [P["primary"]["shr"][0], -0.020, -0.015, -0.010, 0.0]
    print(f"one-season se (mean of {sorted(J)}): primary {se * 100:.2f}, secondary {se_s * 100:.2f}, neighbour {se_nb * 100:.2f}; "
          f"secondary/primary ratio {ratio:.2f} (pooled 2023-24)")
    for kw, lab in (({}, "FROZEN rule, true neighbour 0"), ({"nb_true": P["neighbour"]["nb_dif"][0]}, "frozen rule, neighbour at its pooled value"),
                    ({"se_nb": 1e-9}, "neighbour gate ignored"), ({"literal_band": True}, "screen's literal +-1.0 neighbour band, true neighbour 0")):
        a = dict(se_nb=se_nb); a.update(kw)
        res = power(se, truths, ratio, se_s, a.pop("se_nb"), **a)
        print(lab + ":\n  " + "; ".join(f"true {t * 100:+.2f} -> pass {x:.2f} (primary part {y:.2f})" for t, (x, y) in res.items()))


if __name__ == "__main__":
    st = sys.argv[1]
    if st == "season": stage_season(int(sys.argv[2]))
    elif st == "pooled": stage_pooled()
    elif st == "power": stage_power()
    else: raise SystemExit(__doc__)
