"""R01 build adversary, part 3: are the lineup neighbours ("others") of 100+ and <80 rematches equally good hitters?
  python3 poc/analytics-team/verify/R01/attack3.py 2023|2024   (reads build_cache.py's cache; development only)"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R01"))
import rematch as R  # noqa: E402
season = int(sys.argv[1]); assert season in (2023, 2024)
L = lambda n: pd.read_parquet(os.path.join(HERE, "scratch", f"{season}_{n}.parquet"))
T, pa, post = L("T"), L("pa"), L("post"); pa = pa.drop_duplicates(["game_pk", "pitcher", "at_bat"])
M = R.arm_masks(T); sel = lambda x, arm: x[x.tid.isin(T.tid.to_numpy()[M[arm]])]
f = lambda r: f"{r['est']:+6.2f} [{r['lo']:+6.2f}, {r['hi']:+6.2f}] n={r['na']} vs {r['nb']}"
pq = pa[["game_pk", "pitcher", "k", "hh_lgo"]]
nb = []
for off in R.OTHERS:
    nb.append(post[["tid", "game_pk", "pitcher", "k"]].assign(k=post.k + off).merge(pq, on=["game_pk", "pitcher", "k"]))
nb = pd.concat(nb).groupby("tid").hh_lgo.mean().rename("nb_hh")
post = post.join(nb, on="tid")
hi_, lo_ = sel(post, "air out 100+").copy(), sel(post, "air out <80").copy()
print(f"season {season}: neighbours' mean hard-hit rate, 100+ {hi_.nb_hh.mean():.4f}  <80 {lo_.nb_hh.mean():.4f}")
e = np.nanquantile(pd.concat([hi_, lo_]).nb_hh, [.2, .4, .6, .8])
for x in (hi_, lo_): x["nq"] = np.digitize(x.nb_hh.fillna(-1), e)
ca = hi_.g.astype(str) + "_" + hi_.nq.astype(str); cb = lo_.g.astype(str) + "_" + lo_.nq.astype(str)
print("  <80 reweighted to group x neighbours' quality quintile: whole", f(R.cell_matched(hi_, lo_, ca.to_numpy(), cb.to_numpy())),
      "| first", f(R.cell_matched(hi_, lo_, ca.to_numpy(), cb.to_numpy(), col="d1")))
