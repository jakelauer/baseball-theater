"""R01 build adversary: cache one development season through R01's own functions, plus attack covariates.

  python3 poc/analytics-team/verify/R01/build_cache.py 2023|2024

Runs rematch.py unchanged (load, residuals, pa_table, triggers, rematch) and saves T, pa, post, pre to
verify/R01/scratch/<season>_*.parquet, with extra per-PA columns the attacks need:
  pa: stand, top, inning, starter (first pitcher of his team that game), tto (this batter's n-th PA against this
      pitcher), slot (lineup slot by first appearance, 1-9; NaN for substitutes), p_throws,
      hh_lgo (batter's season hard-hit rate on balls in play, 95+ mph, leaving THIS game out), bip_lgo.
Development seasons only. One core, under 2 GB.
"""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R01"))
import rematch as R  # noqa: E402

season = int(sys.argv[1]); assert season in (2023, 2024), "development seasons only"
OUT = os.path.join(HERE, "scratch")

d = R.load(season)
prev = R.C04.load_season(season - 1)[R.NORM_COLS] if season == 2024 else None
r = R.residuals(d, prev); del prev
pa = R.pa_table(d, r); T = R.triggers(d)
post, pre = R.rematch(T, pa, True), R.rematch(T, pa, False)

# per (game_pk, at_bat) context
ctx = d.drop_duplicates(["game_pk", "at_bat"])[["game_pk", "at_bat", "stand", "top", "inning"]]
pa = pa.merge(ctx, on=["game_pk", "at_bat"], how="left")
del d, r

# Savant extras: pitcher hand, batter hard-hit rate leaving the game out, lineup slot
s = pd.read_parquet(os.path.join(R.SAVANT, f"{season}.parquet"),
                    columns=["game_type", "game_pk", "at_bat_number", "pitcher", "batter", "p_throws", "inning_topbot",
                             "description", "launch_speed"])
s = s[s.game_type == "R"]
hand = s.drop_duplicates("pitcher")[["pitcher", "p_throws"]]
b = s[s.description == "hit_into_play"].assign(hh=lambda x: (x.launch_speed >= 95).astype(float), n=1.0)
bg = b.groupby(["batter", "game_pk"])[["hh", "n"]].sum().reset_index()
bs = bg.groupby("batter")[["hh", "n"]].sum().rename(columns={"hh": "hh_s", "n": "n_s"}).reset_index()
bg = bg.merge(bs, on="batter")
bg["bip_lgo"] = bg.n_s - bg.n; bg["hh_lgo"] = (bg.hh_s - bg.hh) / bg.bip_lgo.where(bg.bip_lgo > 0)
first = s.drop_duplicates(["game_pk", "at_bat_number"])[["game_pk", "at_bat_number", "batter", "inning_topbot"]]
first = first.sort_values(["game_pk", "at_bat_number"]).drop_duplicates(["game_pk", "inning_topbot", "batter"])
first["slot"] = first.groupby(["game_pk", "inning_topbot"]).cumcount() + 1
first.loc[first.slot > 9, "slot"] = np.nan
del s, b

pa = pa.merge(hand, on="pitcher", how="left")
pa = pa.merge(bg[["batter", "game_pk", "hh_lgo", "bip_lgo"]], on=["batter", "game_pk"], how="left")
pa = pa.merge(first[["game_pk", "batter", "slot"]], on=["game_pk", "batter"], how="left")
pa = pa.sort_values(["game_pk", "pitcher", "at_bat"]).reset_index(drop=True)
pa["tto"] = pa.groupby(["game_pk", "pitcher", "batter"]).cumcount() + 1
fp = pa.sort_values(["game_pk", "at_bat"]).drop_duplicates(["game_pk", "top"])[["game_pk", "top", "pitcher"]]
pa = pa.merge(fp.rename(columns={"pitcher": "p_first"}), on=["game_pk", "top"], how="left")
pa["starter"] = (pa.pitcher == pa.p_first).astype(int); pa = pa.drop(columns="p_first")

for name, x in (("T", T), ("pa", pa), ("post", post), ("pre", pre)):
    x.to_parquet(os.path.join(OUT, f"{season}_{name}.parquet"))
print(season, "T", len(T), "pa", len(pa), "post", len(post), "pre", len(pre),
      "dup tids post/pre", post.tid.duplicated().sum(), pre.tid.duplicated().sum())
import resource; print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")
