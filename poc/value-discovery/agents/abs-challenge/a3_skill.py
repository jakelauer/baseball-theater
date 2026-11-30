"""Challenge skill per player. For every challenge opportunity (a called pitch that went against a side that still
held a challenge) a league model gives the chance an average player challenges it. Then
  calls fixed above average  = sum over WRONG calls   of (challenged - expected)
  wasted above average       = sum over CORRECT calls of (challenged - expected)
  challenge runs above average (CRAA) = sum of (challenged - expected) x (price if the call was wrong, else -cost of a lost challenge)
The league model is cross-fitted on odd / even game days. Reliability = odd-day vs even-day rates per player."""
import json, numpy as np, pandas as pd
from common import *
from lib import *
d = load2026()
COST = json.load(open(OUT / "option_cost.json"))["cost_per_fail"]
print("cost of a lost challenge used:", round(COST, 3))
o = d[(d.rem > 0)].copy()
o = o[~((o.chal == 1) & (o.role == "pitcher"))]          # pitcher-initiated challenges reported separately
o["m"] = np.where(o.wrong == 1, o.edge.abs(), -o.edge.abs()).clip(-6, 6)   # inches the call was wrong by (+) or right by (-)
o["vert"] = (np.abs(o.plate_x) < 8.5 / 12 + 1.45 / 12).astype(int)        # miss was above/below rather than off the side
bins = [-9, -4, -3, -2, -1.5, -1, -.6, -.3, 0, .3, .6, 1, 1.5, 2, 3, 4, 9]
def design(x):
    B = pd.get_dummies(pd.cut(x.m, bins), dtype=float).values[:, 1:]
    cols = [np.ones(len(x)), x.price.values, (x.price * (x.m > -2)).values, (x.rem == 1).astype(float).values, (x.inning >= 7).astype(float).values,
            (x.inning >= 9).astype(float).values, x.vert.values.astype(float), (x.vert * (x.m > -2)).values.astype(float)]
    return np.column_stack(cols + [B])
o["e"] = np.nan
for side in ("batter", "defence"):
    for h in (0, 1):
        tr = o[(o.side == side) & (o.half != h)]; te = (o.side == side) & (o.half == h)
        b = logit_fit(design(tr), tr.chal.values.astype(float), lam=1e-4)
        o.loc[te, "e"] = sigmoid(design(o[te]) @ b)
    g = o[o.side == side]
    print(side, "opportunities", len(g), "challenge rate", round(g.chal.mean(), 4), "model mean", round(g.e.mean(), 4),
          "| log-loss model", round(-(g.chal * np.log(g.e) + (1 - g.chal) * np.log(1 - g.e)).mean(), 4), "vs flat", round(-(g.chal.mean() * np.log(g.chal.mean()) + (1 - g.chal.mean()) * np.log(1 - g.chal.mean())), 4))
o["x"] = o.chal - o.e
o["val"] = np.where(o.wrong == 1, o.price, -COST)
o["craa"] = o.x * o.val; o["runs"] = o.chal * o.val
o["cfaa"] = o.x * o.wrong; o["waa"] = o.x * (1 - o.wrong)
o["who"] = np.where(o.side == "batter", o.batter, o.fielder_2)
o["team"] = o.agg_team
o.to_parquet(H / "scratch/opps2026.parquet")

def agg(g):
    return pd.Series({"opps": len(g), "wrong": g.wrong.sum(), "chal": g.chal.sum(), "fixed": g.fixed.sum(), "fail": g.fail.sum(), "runs": g.runs.sum(),
                      "craa": g.craa.sum(), "cfaa": g.cfaa.sum(), "waa": g.waa.sum(), "gain_aa": (g.x * g.wrong * g.price).sum()})
names = pd.read_parquet(H / "scratch/challenges2026.parquet")
nm = pd.concat([names[["player_at_bat", "batter_name_flipped"]].set_axis(["id", "name"], axis=1), names[["fielder_2", "catcher_name_flipped"]].set_axis(["id", "name"], axis=1)]).drop_duplicates("id").set_index("id").name
res = {}
for side, minopp in (("batter", 250), ("defence", 2000)):
    s = o[o.side == side]
    tot = s.groupby("who").apply(agg); tot["name"] = tot.index.map(nm)
    hf = s.groupby(["who", "half"]).apply(agg).unstack("half")
    frac = len(sorted(d.game_date.unique())) / 184
    ok = tot.index[tot.opps >= minopp * frac]
    print(f"\n===== {side}: {len(ok)} players with {int(minopp*frac)}+ opportunities")
    T = tot.loc[ok]
    print("season CRAA: SD %.2f runs, min %.2f, max %.2f | calls fixed above average SD %.2f | wasted above average SD %.2f" % (T.craa.std(), T.craa.min(), T.craa.max(), T.cfaa.std(), T.waa.std()))
    for lab, num, den in (("CRAA per opp", "craa", "opps"), ("gain above avg per opp", "gain_aa", "opps"), ("calls fixed above avg per wrong call", "cfaa", "wrong"), ("wasted above avg per opp", "waa", "opps"),
                          ("raw fix rate", "fixed", "wrong"), ("raw challenge rate", "chal", "opps"), ("raw overturn rate", "fixed", "chal")):
        a = hf[(num, 0)].loc[ok] / hf[(den, 0)].loc[ok]; b = hf[(num, 1)].loc[ok] / hf[(den, 1)].loc[ok]
        k = a.notna() & b.notna() & np.isfinite(a) & np.isfinite(b)
        r = boot_r(a[k], b[k]); full = 2 * r[0] / (1 + r[0]) if r[0] > 0 else 0
        print(f"   odd/even reliability, {lab:38s} {fmt_r(r)}  (full-season {full:.2f})")
        if lab == "CRAA per opp": res[side] = (T, max(full, 0))
    T = T.assign(craa_rate=T.craa / T.opps * 1000)
    T.sort_values("craa", ascending=False).round(3).to_csv(H / f"scratch/skill_{side}.csv")
    cols = ["name", "opps", "wrong", "chal", "fixed", "fail", "runs", "craa", "cfaa", "waa"]
    S = T.sort_values("craa", ascending=False)[cols].round(2)
    lead = pd.concat([S.head(10), S.tail(10)]); lead.to_csv(OUT / f"leaders_{side}.csv", index=False); print(lead.to_string(index=False))
    # team level
    tt = s.groupby("team").apply(agg); print(f"   teams: CRAA SD {tt.craa.std():.2f}, range {tt.craa.min():.1f} to {tt.craa.max():.1f}; raw challenge runs SD {tt.runs.std():.2f}, mean {tt.runs.mean():.1f}")
    th = s.groupby(["team", "half"]).apply(agg).unstack("half")
    print("   team odd/even reliability of CRAA per opp:", fmt_r(boot_r(th[("craa", 0)] / th[("opps", 0)], th[("craa", 1)] / th[("opps", 1)])))
    tt.round(2).to_csv(H / f"scratch/team_{side}.csv")
p = d[(d.chal == 1) & (d.role == "pitcher")]
print(f"\npitcher-initiated challenges: {len(p)}, overturned {p.ot.mean():.3f}, net runs at our prices {(p.ot*p.price - (1-p.ot)*COST).sum():.1f}")

# ---- independent measures (previous season, so not the same pitches)
print("\n===== independent measures")
T, _ = res["batter"]
sw = pd.read_parquet(H / "scratch/batter_swing_2025.parquet"); sw = sw[sw.n >= 1000]
J = T.join(sw[["chase", "iz_swing"]], how="inner")
J["craa_r"] = J.craa / J.opps; J["cfaa_r"] = J.cfaa / J.wrong; J["waa_r"] = J.waa / J.opps; J["ot"] = J.fixed / J.chal.replace(0, np.nan); J["cr"] = J.chal / J.opps
for a in ("craa_r", "cfaa_r", "waa_r", "cr", "ot"):
    for b in ("chase", "iz_swing"):
        k = J[a].notna(); print(f"batter 2026 {a:7s} vs 2025 {b:8s}: {fmt_r(boot_r(J[a][k], J[b][k]))}")
try:
    fr = pd.read_csv(H / "scratch/framing_catchers.csv").set_index("catcher")
    T, _ = res["defence"]; J = T.join(fr, how="inner"); J["craa_r"] = J.craa / J.opps; J["cfaa_r"] = J.cfaa / J.wrong; J["waa_r"] = J.waa / J.opps
    for a in ("craa_r", "cfaa_r", "waa_r"):
        for b in ("fr_rate_2025", "fr_rate_2026_orig"):
            k = J[a].notna() & J[b].notna(); print(f"catcher 2026 {a:7s} vs {b:18s}: {fmt_r(boot_r(J[a][k], J[b][k]))}")
except FileNotFoundError: print("(run a4_framing.py first for the catcher framing comparison)")

# ---- movers: players who had opportunities with two teams in 2026
for side in ("batter", "defence"):
    s = o[o.side == side]; n = s.groupby("who").team.nunique(); mv = n.index[n >= 2]
    st = s[s.who.isin(mv)].groupby(["who", "team"]).apply(agg).reset_index()
    st = st[st.opps >= (150 if side == "batter" else 600)]; k = st.groupby("who").size(); st = st[st.who.isin(k.index[k >= 2])]
    a = st.groupby("who").nth(0).set_index("who"); b = st.groupby("who").nth(1).set_index("who")
    if len(a) >= 8: print(f"{side} movers (two stints with enough opportunities): CRAA per opp across teams {fmt_r(boot_r(a.craa/a.opps, b.craa/b.opps))}; challenge rate {fmt_r(boot_r(a.chal/a.opps, b.chal/b.opps))}")
    else: print(f"{side} movers with two usable stints: {len(a)} (too few to test)")

# ---- cross-check against Savant's own published "runs above average" (their model, their RE288 prices); joined by name
print("\n===== cross-check with Savant's leaderboard (their numbers are not kept in the repo)")
for side, f in (("batter", "lb_batter_2026.csv"), ("defence", "lb_catcher_2026.csv")):
    try: sv = pd.read_csv(H / "scratch/raw" / f, encoding="utf-8-sig")
    except FileNotFoundError: continue
    T, _ = res[side]; J = T.merge(sv, left_on="name", right_on="entity_name")
    print(f"{side}: joined {len(J)} of {len(T)}; our CRAA vs Savant runs_above_average {fmt_r(boot_r(J.craa, J.runs_above_average))}; challenges agree exactly for {(J.chal == J.n_challenges).mean():.0%};",
          f"Savant's cost per failed challenge {sv.runs_cost.sum()/sv.n_confirms.sum():.3f} runs; Savant SD {J.runs_above_average.std():.2f} vs ours {J.craa.std():.2f}")
