"""Adversarial check (4b): at which point along the plate is plate_z reported, 2025 against 2026?
From each pitch's own trajectory (velocity and acceleration at y = 50 ft, position at release) I compute the ball's height
where it crosses the FRONT edge of the plate (y = 17/12 ft) and the MIDDLE of the plate (y = 8.5/12 ft, where the ABS zone
is defined), and see which one the exported plate_z matches.  2025: the lab's full-season file; 2026: the one full-day export
the target saved (2026-09-21, 798 pitches).  Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r4b_plane.py"""
import pathlib, numpy as np, pandas as pd
ROOT = pathlib.Path("poc/value-discovery")
cols = ["game_date", "plate_x", "plate_z", "vx0", "vy0", "vz0", "ax", "ay", "az", "release_pos_x", "release_pos_z", "release_pos_y"]
y5 = pd.read_parquet(ROOT / "data/savant_pitch/2025.parquet", columns=cols).dropna()
y6 = pd.read_csv(ROOT / "agents/abs-challenge/scratch/raw/sav_pitch_2026-09-21.csv", usecols=cols).dropna()
def at_y(d, yy):
    # t measured from y = 50 ft (Statcast's reference); y(t) = 50 + vy0 t + ay t^2 / 2
    def t_of(yv):
        a = 0.5 * d.ay; b = d.vy0; c = 50 - yv
        return (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a)
    tr = t_of(d.release_pos_y)                       # negative: release is before y = 50
    z50 = d.release_pos_z - d.vz0 * tr - 0.5 * d.az * tr ** 2
    x50 = d.release_pos_x - d.vx0 * tr - 0.5 * d.ax * tr ** 2
    t = t_of(yy)
    return x50 + d.vx0 * t + 0.5 * d.ax * t ** 2, z50 + d.vz0 * t + 0.5 * d.az * t ** 2
for lab, d in (("2025 (all)", y5), ("2025-09-21..28 only", y5[y5.game_date.astype(str).str[:10] >= "2025-09-21"]), ("2026-09-21", y6)):
    xf, zf = at_y(d, 17 / 12); xm, zm = at_y(d, 8.5 / 12); xb, zb = at_y(d, 0.0)
    print(f"{lab:22s} n={len(d):6d}  plate_z minus z at FRONT: mean {12*(d.plate_z-zf).mean():+.2f} in (median {12*(d.plate_z-zf).median():+.2f});"
          f"  minus z at MIDDLE: mean {12*(d.plate_z-zm).mean():+.2f} in (median {12*(d.plate_z-zm).median():+.2f});  minus z at BACK point: {12*(d.plate_z-zb).median():+.2f};"
          f"  plate_x minus x at front {12*(d.plate_x-xf).median():+.2f}")
