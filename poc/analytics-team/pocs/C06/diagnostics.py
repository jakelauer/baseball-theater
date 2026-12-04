"""C06 development diagnostics (descriptive, not tests): dose-response shape and family split.

  python3 poc/analytics-team/pocs/C06/diagnostics.py     # 2023-2025, frozen variant "fine"

Dose-response: base-sample swings, every earlier dose, indicators for dose 1, 2, 3, 4-5, 6+ against
dose 0 (the reference), same cells and PRIMARY_X covariates. Negative = fewer whiffs than a first look.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c06

BINS = [("d1", 1, 1), ("d2", 2, 2), ("d3", 3, 3), ("d4_5", 4, 5), ("d6p", 6, 999)]
FAM = {"FF": "FB", "SI": "FB", "FC": "FB", "SL": "BR", "CU": "BR", "CH": "OS", "FS": "OS"}

for season in (2023, 2024, 2025):
    d = c06.build(season, "fine")
    a = c06.all_dose_swings(d)
    for name, lo, hi in BINS: a[name] = a.dose_prior.between(lo, hi).astype(np.float32)
    r = c06.fe_fit(a, "whiff", [b[0] for b in BINS] + c06.PRIMARY_X, B=500)
    cnt = {b[0]: int(a[b[0]].sum()) for b in BINS}; cnt["d0"] = int((a.dose_prior == 0).sum())
    print(f"\n{season} dose-response vs never-seen (n by dose {cnt}):")
    for name, _, _ in BINS: print("   ", c06.fmt(r, name))
    s = c06.primary_units(d); fam = np.array(c06.TYPES["fine"])[s.ti.to_numpy()]
    for f in ("FB", "BR", "OS"):
        sub = s[np.vectorize(FAM.get)(fam) == f]
        rf = c06.fe_fit(sub, "whiff", ["treat"] + c06.PRIMARY_X, B=300)
        print(f"   family {f}: treated {int(sub.treat.sum())} control {int((1 - sub.treat).sum())}", c06.fmt(rf, "treat"))
    for t in (2, 3):
        rt = c06.fe_fit(s[s.trip == t], "whiff", ["treat"] + [x for x in c06.PRIMARY_X if x != "trip3"], B=300)
        print(f"   trip {t} only:", c06.fmt(rt, "treat"))
