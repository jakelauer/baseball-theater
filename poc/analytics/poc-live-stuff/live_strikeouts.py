"""Is he missing bats today? Strikeouts so far today against expectation, confirmed on 2026.
Pre-registration: prereg/poc-live-strikeouts.md. Run: python3 -I poc-live-stuff/live_strikeouts.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
import pitches
from pa_baseline import pa_with_baseline
from harness import prior_cum, ols, decile_gap

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
seasons = [2023, 2024, 2025] + ([2026] if os.path.exists(os.path.join(pitches.DATA, "statsapi_1_2026.done")) else [])
P = pd.concat([pitches.load(y)[lambda d: d.is_pa] for y in seasons], ignore_index=True)
pa, _ = pa_with_baseline(P); pa = pa.reset_index(drop=True)
k = pa.event.isin(["strikeout", "strikeout_double_play"]).to_numpy(float); bb = pa.event.isin(["walk", "hit_by_pitch"]).to_numpy(float)
pa["_k"] = k; pa["_bb"] = bb
lg = pa.groupby("season")[["_k", "_bb"]].mean().shift(1)
lgk = pa.season.map(lg._k).fillna(pa._k[pa.season == 2023].mean()).to_numpy(); lgb = pa.season.map(lg._bb).fillna(pa._bb[pa.season == 2023].mean()).to_numpy()
def norm(key, col, l):
    s, n = prior_cum(pa, [key], col); return (s + 200 * l) / (n + 200)
pk, bk = norm("pitcher", "_k", lgk), norm("batter", "_k", lgk); pb, bbn = norm("pitcher", "_bb", lgb), norm("batter", "_bb", lgb)
G = [pa.game_pk.to_numpy(), pa.pitcher.to_numpy()]
bf = pa.groupby(["game_pk", "pitcher"]).cumcount().to_numpy()
def today(v): s = pd.Series(v); return s.groupby(G).cumsum().to_numpy() - v
fk = today(k - (pk + bk - lgk)) / (bf + 10); fb = today(bb - (pb + bbn - lgb)) / (bf + 10)
kx = k - (pk + bk - lgk); side = [pa.game_pk.to_numpy(), pa.bat_home.to_numpy()]
s_all = pd.Series(kx).groupby(pa.game_pk.to_numpy()).cumsum().to_numpy() - kx; s_side = pd.Series(kx).groupby(side).cumsum().to_numpy() - kx
n_all = pa.groupby("game_pk").cumcount().to_numpy(); n_side = pa.groupby(["game_pk", "bat_home"]).cumcount().to_numpy()
plc = np.where((n_all - n_side) >= 9, (s_all - s_side) / ((n_all - n_side) + 10), np.nan)
look = (pa.groupby(["game_pk", "pitcher", "batter"]).cumcount() + 1).to_numpy()
sp = (pa.groupby(["game_pk", "bat_home"]).pitcher.transform("first") == pa.pitcher).to_numpy(float)
ok = bf >= 9; r = pa.r.to_numpy(); days = pa.date.to_numpy()
C = np.column_stack([np.ones(len(pa)), bf, look == 2, look >= 3, sp, pk - lgk, bk - lgk]).astype(float)
fit = ok & pa.season.isin([2024, 2025]).to_numpy()
e = r - C @ ols(C[fit], r[fit])
out = {}
for s in seasons[1:]:
    m = (pa.season == s).to_numpy()
    def G10(f): g = decile_gap(np.where(ok, f, np.nan)[m], e[m], days[m]); return dict(gap_pts=round(1000 * g[0], 1), lo=round(1000 * g[1], 1), hi=round(1000 * g[2], 1), p=float(g[3]), n=g[4])
    out[s] = {"strikeouts short of expectation (headline)": G10(-fk), "walks above expectation": G10(fb), "placebo: other side's strikeouts short": G10(-plc)}
json.dump(out, open(os.path.join(OUT, "live_strikeouts.json"), "w"), indent=1); print(json.dumps(out, indent=1))
