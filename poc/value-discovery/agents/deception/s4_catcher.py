"""Test 4 (P7): catcher pitch-calling. Within-pitcher change in mix / results when the catcher changes. Positive control: framing (called strikes on takes)."""
import sys; sys.path.insert(0, "poc/value-discovery/agents/deception")
from common import *
import json
d = load(2025); X = design(d)
d["catcher"] = d.fielder_2
d["fb"] = d.pt.isin(["FF", "SI", "FC"]).astype(float); d["cs"] = (d.description == "called_strike").astype(float); d["whiff"] = d.whiff.astype(float)
take = (~d.swing).values & d.description.isin(["called_strike", "ball", "blocked_ball"]).values
d["c_rv"] = control_target(d, X, np.ones(len(d), bool), "rv"); d["c_cs"] = control_target(d, X, take, "cs"); d["c_wh"] = control_target(d, X, d.swing.values, "whiff")
d["rv_res"] = (d.rv - d.c_rv) * 100
d["cs_res"] = np.where(take, (d.cs - d.c_cs) * 100, np.nan); d["whiff_res"] = np.where(d.swing, (d.whiff - d.c_wh) * 100, np.nan)
d["rv_res_noframe"] = np.where(~take, d.rv_res, np.nan)           # swings and balls in play only: framing cannot act
d["cnt"] = (d.balls * 3 + d.strikes).astype(int); d["side"] = (d.stand == "R").astype(int)
for y in ["fb"]: d[y + "_res"] = (d[y] - d.groupby(["pitcher", "cnt", "side"])[y].transform("mean")) * 100      # mix relative to his own count-by-side mix
d["zone"] = ((d.plate_x.abs() < 0.83) & (d.plate_z > d.sz_bot) & (d.plate_z < d.sz_top)).astype(float)
d["zone_res"] = (d.zone - d.groupby(["pitcher", "cnt", "side", "pt"]).zone.transform("mean")) * 100
n_pc = d.groupby(["pitcher", "catcher"]).size(); good = n_pc[n_pc >= 300].reset_index(); k = good.groupby("pitcher").size(); elig = k[k >= 2].index
dd = d[d.pitcher.isin(elig)].copy()
cells = good[good.pitcher.isin(elig)]
print("eligible pitchers", len(elig), "pitcher-catcher cells (>=300 pitches)", len(cells), "catchers", cells.catcher.nunique(), "pitches", len(dd), flush=True)
Y = ["fb_res", "zone_res", "rv_res", "rv_res_noframe", "cs_res", "whiff_res"]
def cell_effects(df, ys, minc=100):
    """for each (pitcher, catcher) cell with >=300 pitches overall: mean(y | cell) - mean(y | pitcher's other catchers), plus weight."""
    rows = []
    cs = set(map(tuple, cells[["pitcher", "catcher"]].values))
    for p, g in df.groupby("pitcher"):
        for c in g.catcher.unique():
            if (p, c) not in cs: continue
            m = (g.catcher == c).values; r = {"pitcher": p, "catcher": c}
            for y in ys:
                v = g[y].values; a, b = v[m], v[~m]; a, b = a[~np.isnan(a)], b[~np.isnan(b)]
                if len(a) < minc or len(b) < minc: r[y] = np.nan; r["w_" + y] = 0; continue
                r[y] = a.mean() - b.mean(); r["w_" + y] = len(a) * len(b) / (len(a) + len(b))
            rows.append(r)
    return pd.DataFrame(rows)
def catcher_level(ce, y, minc=3):
    x = ce[ce[y].notna()]; gg = x.groupby("catcher").apply(lambda z: pd.Series({"eff": np.average(z[y], weights=z["w_" + y]), "cells": len(z)}), include_groups=False)
    return gg[gg.cells >= minc]
def split_r(a, b):
    j = a.join(b, lsuffix="_a", rsuffix="_b", how="inner")
    return (float(np.corrcoef(j.eff_a, j.eff_b)[0, 1]) if len(j) > 4 else None), len(j), j
out = {"eligible_pitchers": int(len(elig)), "cells": int(len(cells)), "catchers": int(cells.catcher.nunique()), "variants": len(Y) * 3}
full = cell_effects(dd, Y)
for y in Y:
    # (A) odd vs even PITCHERS (same dates) -> does the catcher's effect travel across his pitchers
    pe = full[full.pitcher % 2 == 0]; po = full[full.pitcher % 2 == 1]
    rA, nA, jA = split_r(catcher_level(pe, y, 2), catcher_level(po, y, 2))
    # (B) odd vs even DATES (same pitchers)
    f0 = cell_effects(dd[dd.fold == 0], [y], minc=60); f1 = cell_effects(dd[dd.fold == 1], [y], minc=60)
    rB, nB, jB = split_r(catcher_level(f0, y, 3), catcher_level(f1, y, 3))
    # catcher-level spread vs permutation null (permute catcher labels across a pitcher's game-catcher blocks)
    cl = catcher_level(full, y, 3); obs_sd = float(cl.eff.std())
    rng = np.random.default_rng(11); null = []
    for _ in range(40):
        dp = dd[["pitcher", "catcher", "game_pk", y]].copy()
        blk = dp[["pitcher", "game_pk", "catcher"]].drop_duplicates(); blk["perm"] = blk.groupby("pitcher").catcher.transform(lambda s: rng.permutation(s.values))
        dp = dp.merge(blk, on=["pitcher", "game_pk", "catcher"]); dp["catcher"] = dp["perm"]
        ce = cell_effects(dp, [y]); c2 = catcher_level(ce, y, 3); null.append(float(c2.eff.std()))
    out[y] = dict(split_by_pitcher_r=rA, n_catchers_A=nA, split_by_dates_r=rB, n_catchers_B=nB, catcher_sd_obs=obs_sd, catcher_sd_null_mean=float(np.mean(null)), catcher_sd_null_p97_5=float(np.percentile(null, 97.5)), catchers_in_sd=int(len(cl)))
    print(y, out[y], flush=True)
    if y in ("cs_res", "rv_res", "fb_res"):
        lb = cl.sort_values("eff"); nm = pd.read_parquet(f"{ROOT}/data/savant_pitch/2025.parquet", columns=["fielder_2", "player_name"]).drop_duplicates("fielder_2")   # player_name is the PITCHER; catcher names from register below
        out.setdefault("_lb", {})[y] = {"low": lb.eff.head(5).round(2).to_dict(), "high": lb.eff.tail(5).round(2).to_dict()}
# pitcher-cell level: fraction of cells with a large JS mix shift vs permutation null (count-free pitch mix)
def js(p, q):
    m = 0.5 * (p + q); f = lambda a, b: np.sum(np.where(a > 0, a * np.log(a / np.where(b > 0, b, 1)), 0)); return 0.5 * f(p, m) + 0.5 * f(q, m)
T = TYPES + ["OT"]; dd["tc"] = dd.pt.map({t: i for i, t in enumerate(T)})
def cell_js(df):
    res = []
    for (p), g in df.groupby("pitcher"):
        for c in g.catcher.unique():
            if (p, c) not in cs_set: continue
            m = (g.catcher == c).values; a = np.bincount(g.tc.values[m], minlength=9) + 0.0; b = np.bincount(g.tc.values[~m], minlength=9) + 0.0
            res.append(js(a / a.sum(), b / b.sum()))
    return np.array(res)
cs_set = set(map(tuple, cells[["pitcher", "catcher"]].values)); obs = cell_js(dd)
rng = np.random.default_rng(5); nulls = []
for _ in range(40):
    dp = dd[["pitcher", "catcher", "game_pk", "tc"]].copy(); blk = dp[["pitcher", "game_pk", "catcher"]].drop_duplicates()
    blk["perm"] = blk.groupby("pitcher").catcher.transform(lambda s: rng.permutation(s.values)); dp = dp.merge(blk, on=["pitcher", "game_pk", "catcher"]); dp["catcher"] = dp["perm"]; nulls.append(cell_js(dp))
nl = np.array([x.mean() for x in nulls if len(x) == len(obs)])
out["js_mix_shift"] = dict(cells=int(len(obs)), observed_mean_js=float(obs.mean()), null_mean_js=float(nl.mean()), null_p97_5=float(np.percentile(nl, 97.5)), n_perms=int(len(nl)))
print(out["js_mix_shift"])
json.dump(out, open(f"{OUT}/results/s4_catcher.json", "w"), indent=1, default=float)
