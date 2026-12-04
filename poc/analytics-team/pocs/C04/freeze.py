"""Freeze the development-season tables the judge reads unchanged (2023 and 2024 Statcast only).

Writes poc/analytics-team/pocs/C04/frozen/:
- cells_nospray.csv: matching cells (2 mph exit speed x 3 degrees launch angle) whose pooled 2023-2024 home-run
  rate among 0-1-out triggers lies strictly between 2% and 98%;
- cells_spray.csv: the same with the spray bin (pull, centre, opposite) as a third key;
- rv_table.csv: mean Savant delta_run_exp per (balls, strikes, result class, event) cell, the context-neutral pitch
  run value used for test B in every season (2026 has no run value of its own).
Run: python3 poc/analytics-team/pocs/C04/freeze.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import retreat as R

DEV = (2023, 2024)


def frozen_cells(T, spray):
    """Cells with a pooled home-run rate strictly inside (2%, 98%)."""
    if spray: T = T[T.sbin >= 0]
    key = T.lsb.astype(str) + "_" + T.lab.astype(str) + (("_" + T.sbin.astype(str)) if spray else "")
    c = T.groupby(key).hr.agg(["mean", "size"])
    c = c[(c["mean"] > 0.02) & (c["mean"] < 0.98)]
    return c.rename_axis("cell").reset_index().rename(columns={"mean": "hr_rate", "size": "n"})


if __name__ == "__main__":
    os.makedirs(R.FROZEN, exist_ok=True)
    frames, trigs = [], []
    for y in DEV:
        d = R.load_season(y)
        trigs.append(R.find_triggers(d))
        frames.append(d[["balls", "strikes", "cls", "event", "last", "dre"]])
    T = pd.concat(trigs, ignore_index=True)
    for spray, name in ((False, "cells_nospray.csv"), (True, "cells_spray.csv")):
        c = frozen_cells(T, spray)
        c.to_csv(os.path.join(R.FROZEN, name), index=False)
        print(name, len(c), "cells; triggers covered", int(c.n.sum()), "of", len(T), "; HR share", round(float((c.hr_rate * c.n).sum() / c.n.sum()), 3))
    rv = R.build_rv_table(frames)
    rv = rv[rv["size"] >= 30].reset_index(drop=True)
    rv.to_csv(os.path.join(R.FROZEN, "rv_table.csv"), index=False, float_format="%.6f")
    print("rv_table.csv", len(rv), "cells")
