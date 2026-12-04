"""R05 tests (no 2026 file is read).

  python3 poc/analytics-team/pocs/R05/test_r05.py

1. weighted_exposure(w=1) == c06.exposure, neighbour_split(w=1) == c06.neighbour_dose, on a 2024 slice.
2. future_exposure and the swung / taken split on a hand-built toy game.
3. The frozen Stats API map (desc, then call) gives the same action as the Savant map, pitch by pitch, on the three
   2024 sample raw feeds (round2/scratch/data/feeds/), i.e. the 2026 judge path against the development path.
"""
import glob, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r05, c06

ok_all = True


def check(name, cond):
    global ok_all
    ok_all &= bool(cond); print(f"  {'ok  ' if cond else 'FAIL'} {name}")


# 1 --------------------------------------------------------------------------------------------------
d = c06.load_season(2024)
d = d[d.game_pk.isin(np.sort(d.game_pk.unique())[:60])].sort_values(["date", "game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)
T = len(c06.add_type(d, "fine")); c06.add_keys(d)
P, _ = c06.exposure(d, T)
check("weighted_exposure(w=1) == c06.exposure", np.allclose(r05.weighted_exposure(d, T, np.ones(len(d))), P))
a, b = r05.neighbour_split(d, T, np.ones(len(d))), c06.neighbour_dose(d, T)
check("neighbour_split(w=1) == c06.neighbour_dose", np.allclose(np.nan_to_num(a, nan=-9), np.nan_to_num(b, nan=-9)))
sw = d.swing.to_numpy()
check("swung + not-swung looks == all looks", np.allclose(r05.weighted_exposure(d, T, sw) + r05.weighted_exposure(d, T, ~sw), P))

# 2 --------------------------------------------------------------------------------------------------
# One pitcher, one batter, three PAs. Types: 0 = FF... use ti directly. PA1: t0 swing, t0 take, t1 take.
# PA2: t0 take, t0 swing. PA3: t0 swing.
toy = pd.DataFrame({"game_pk": 1, "pitcher": 10, "batter": 20, "at_bat": [1, 1, 1, 5, 5, 9],
                    "ti": np.array([0, 0, 1, 0, 0, 0], np.int8), "swing": [1, 0, 0, 0, 1, 1]})
toy["bpg"] = 0; toy["pa"] = toy.at_bat.rank(method="dense").astype(int) - 1; toy["pg"] = 0
toy["trip"] = toy.pa + 1
w = toy.swing.to_numpy()
E = r05.weighted_exposure(toy, 2, w); F = r05.future_exposure(toy, 2, w); Fa = r05.future_exposure(toy, 2, np.ones(6))
check("toy earlier swung looks at t0 (PA2 rows: 1, PA3: 2)", list(E[:, 0]) == [0, 0, 0, 1, 1, 2])
check("toy future swung looks at t0 (PA1 rows: 2, PA2: 1, PA3: 0)", list(F[:, 0]) == [2, 2, 2, 1, 1, 0])
check("toy future looks at t0, all (PA1: 3, PA2: 1, PA3: 0)", list(Fa[:, 0]) == [3, 3, 3, 1, 1, 0])

# 3 --------------------------------------------------------------------------------------------------
FEEDS = os.path.join(c06.ROOT, "poc", "analytics-team", "round2", "scratch", "data", "feeds")
rows = []
for f in sorted(glob.glob(os.path.join(FEEDS, "*.json.gz"))):
    g = json.load(gzip.open(f, "rt"))
    for p in g["liveData"]["plays"]["allPlays"]:
        ps = [e for e in p.get("playEvents", []) if e.get("isPitch")]
        for i, e in enumerate(ps):
            det = e.get("details", {})
            rows.append((g["gamePk"], p["about"]["atBatIndex"], i + 1, det.get("call", {}).get("code"), det.get("description")))
r = pd.DataFrame(rows, columns=["game_pk", "at_bat", "pitch_n", "call", "desc"])
r["act_api"] = r05.act_from_api(r.call.to_numpy(), r.desc.to_numpy())
blank = r.copy(); rng = np.random.default_rng(5); m = rng.random(len(r)) < 0.3
blank.loc[m, "desc"] = None
r["act_call_only"] = r05.act_from_api(blank.call.to_numpy(), blank.desc.to_numpy())
s = pd.read_parquet(os.path.join(r05.PITCH, "2024.parquet"), columns=["game_pk", "at_bat_number", "pitch_number", "description"],
                    filters=[("game_pk", "in", sorted(r.game_pk.unique().tolist()))])
s = s.assign(at_bat=s.at_bat_number - 1, pitch_n=s.pitch_number, act_sav=r05.act_from_savant(s.description.to_numpy()))
j = r.merge(s, on=["game_pk", "at_bat", "pitch_n"], how="inner")
print(f"  feeds: {len(r)} pitches; matched to Savant 2024: {len(j)}")
eq = lambda a, b: (pd.Series(a).fillna("-").to_numpy() == pd.Series(b).fillna("-").to_numpy())
check("Stats API desc map == Savant map on every matched pitch", len(j) > 400 and eq(j.act_api, j.act_sav).all())
check("same with 30% of desc blanked (call-code fallback)", eq(j.act_call_only, j.act_sav).all())
check("foul tip is a swing, not a whiff (both maps)", (j.loc[j.description.eq("foul_tip"), ["act_api", "act_sav"]] == "swing").all().all())
check("automatic ball has no action", pd.isna(r05.act_from_api(["V"], ["Automatic Ball - Pitcher Pitch Timer Violation"])[0]))
check("unknown text falls back to call", r05.act_from_api(["S"], ["Swinging Strike (new wording)"])[0] == "whiff")
print("test_r05:", "PASS" if ok_all else "FAIL")
sys.exit(0 if ok_all else 1)
