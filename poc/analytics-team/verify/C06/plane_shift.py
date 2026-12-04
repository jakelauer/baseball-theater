"""How much would co-primary B move if its locations were at mid-plate instead of the front of the plate?
(The judge's fallback path uses the 2026 extract's pX/pZ, whose plane is unknown.) Development season 2025 only.
  python3 poc/analytics-team/verify/C06/plane_shift.py
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C06")
import numpy as np, pandas as pd, c06

PITCH = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/2025.parquet"
d = c06.build(2025, "fine")
sv = pd.read_parquet(PITCH, columns=["game_pk", "at_bat_number", "pitch_number", "game_type", "vx0", "vy0", "vz0", "ax", "ay", "az"])
sv = sv[sv.game_type == "R"].drop(columns="game_type").drop_duplicates(["game_pk", "at_bat_number", "pitch_number"]).rename(columns={"at_bat_number": "at_bat", "pitch_number": "pitch_n"})
n0 = len(d); d = d.merge(sv, on=["game_pk", "at_bat", "pitch_n"], how="left"); assert len(d) == n0
yF, yM = 17 / 12, 8.5 / 12
vyF = -np.sqrt(d.vy0 ** 2 - 2 * d.ay * (50 - yF)); tF = (vyF - d.vy0) / d.ay           # time and y-speed at the front plane
dt = (-vyF - np.sqrt(vyF ** 2 - 2 * d.ay * (yF - yM))) / d.ay                            # front -> mid-plate
vzF, vxF = d.vz0 + d.az * tF, d.vx0 + d.ax * tF
R = {}
for lab, px, pz in (("front (development plane)", d.px, d.pz),
                    ("mid-plate", d.px + vxF * dt + 0.5 * d.ax * dt ** 2, d.pz + vzF * dt + 0.5 * d.az * dt ** 2)):
    e = d.copy(); e["px"], e["pz"] = px.astype("float32"), pz.astype("float32"); c06.set_box(e)
    loc = e[["px", "pz"]].dropna(); share = float(c06.in_box(loc.px, loc.pz).mean())
    t = c06.primary_units(e, swings=False); bx = t[t.box.eq(1)]
    r = c06.fe_fit(bx, "swing_f", ["treat", "edge"] + c06.PRIMARY_X, B=1000, seed=6)
    print(f"{lab:28s} box share {share:.3f}; B units {int(bx.treat.sum())}/{int((1 - bx.treat).sum())}; {c06.fmt(r, 'treat')}")
print(f"mean z shift front->mid {float(np.nanmean(d.pz + vzF * dt + 0.5 * d.az * dt ** 2 - d.pz)):+.3f} ft")
