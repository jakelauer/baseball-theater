"""R03 attack a1: raw-data checks on the unit definition (development seasons only).

  taskset -c 0 python3 poc/analytics-team/verify/R03/attack/a1_data.py 2023 2024

Independent of r03.py's loader: reads the raw Savant export, rebuilds the two-strike foul set, and checks
- duplicate (game, PA, pitch) keys and pitch-number gaps between the foul and "the next pitch";
- whether the next pitch is by a different pitcher, or a different catcher;
- the outcome-dependent filters: a two-strike foul with no next pitch, or with an unclassed next pitch, by arm;
- the raw (unadjusted) repeat rate by arm, for the sign;
- agreement of the unit count with the cached unit table.
Writes scratch/extra_<season>.parquet (catcher, spin, gap flags) keyed on (game_pk, at_bat_number, pitch_number).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import numpy as np, pandas as pd
import r03 as R

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
COLS = ["game_type", "game_pk", "at_bat_number", "pitch_number", "pitcher", "batter", "fielder_2", "description",
        "strikes", "pitch_type", "launch_speed", "release_spin_rate", "events"]

for y in [int(a) for a in sys.argv[1:]]:
    assert y in (2023, 2024)
    s = pd.read_parquet(os.path.join(R.SAVANT, f"{y}.parquet"), columns=COLS)
    s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    s["cls"] = s.pitch_type.astype(object).map(R.GROUP)
    dup = s.duplicated(["game_pk", "at_bat_number", "pitch_number"]).sum()
    g = s.groupby(["game_pk", "at_bat_number"], sort=False)
    s["nx_pn"] = g.pitch_number.shift(-1); s["nx_pit"] = g.pitcher.shift(-1); s["nx_c"] = g.fielder_2.shift(-1)
    s["nx_cls"] = g.cls.shift(-1); s["nx_bat"] = g.batter.shift(-1)
    s["first_pn"] = g.pitch_number.transform("min")
    f = s[(s.description.astype(str) == "foul") & (s.strikes == 2) & s.cls.notna()].copy()
    f["arm"] = R.arm(f.launch_speed.to_numpy(float))
    f["no_next"] = f.nx_pn.isna(); f["next_uncl"] = f.nx_pn.notna() & f.nx_cls.isna()
    f["gap"] = f.nx_pn.notna() & (f.nx_pn != f.pitch_number + 1)
    f["new_pit"] = f.nx_pn.notna() & (f.nx_pit != f.pitcher)
    f["new_c"] = f.nx_pn.notna() & (f.nx_c != f.fielder_2)
    f["new_bat"] = f.nx_pn.notna() & (f.nx_bat != f.batter)
    print(f"\n===== {y}: two-strike classed fouls {len(f):,}; duplicate keys in the season {dup}")
    t = f.groupby("arm")[["no_next", "next_uncl", "gap", "new_pit", "new_c", "new_bat"]].mean() * 100
    t["n"] = f.arm.value_counts()
    print("percent of two-strike fouls, by arm (filters and next-pitch identity):"); print(t.round(3).to_string())
    print("next-pitch types that have no class, after unit fouls:", f[f.next_uncl].merge(
        s[["game_pk", "at_bat_number", "pitch_number", "pitch_type"]].rename(columns={"pitch_number": "nx_pn", "pitch_type": "nxt"}),
        on=["game_pk", "at_bat_number", "nx_pn"], how="left").nxt.astype(str).value_counts().head(8).to_dict())
    u = f[f.nx_cls.notna()].copy(); u["rep"] = (u.nx_cls == u.cls).astype(float)
    print(f"units (classed next pitch): {len(u):,}  (cached unit table: {len(pd.read_parquet(os.path.join(R.HERE, 'scratch', f'units_{y}.parquet'), columns=['rep'])):,})")
    print("raw repeat rate by arm (points):", (u.groupby("arm").rep.mean() * 100).round(2).to_dict())
    print("PA did not start at pitch 1 (first pitch_number > 1), share of units by arm:",
          (u.assign(x=u.first_pn > 1).groupby("arm").x.mean() * 100).round(3).to_dict())
    keep = ["game_pk", "at_bat_number", "pitch_number", "fielder_2", "release_spin_rate", "gap", "new_pit", "new_c"]
    u[keep].to_parquet(os.path.join(OUT, f"extra_{y}.parquet"))
    del s, f, u
