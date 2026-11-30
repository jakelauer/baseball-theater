"""Adversarial rebuild (4): did framing shrink in 2026, and is any of it a measurement artefact?
Common zone: every batter's 2026 ABS zone (sz_top/sz_bot are constant per batter in 2026) applied to his 2025 AND 2026 pitches;
batters in both seasons only.  Common catcher pool: 3,000+ takes in BOTH seasons.  Expected strike chance: cell means over
(signed inches from the ball's edge to the zone edge in 0.25-in bins, region top/bottom/side/corner, batter side, count group),
cross-fitted on odd/even calendar days, separately per season.  Framing = sum (call - expected) x lab count price.
Paired bootstrap over catchers (same catcher drawn in both seasons).
Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r4_framing.py"""
import pathlib, numpy as np, pandas as pd
ROOT = pathlib.Path("poc/value-discovery"); ME = ROOT / "agents/adv-abs"; rng = np.random.default_rng(14)
price = pd.read_parquet(ME / "scratch/price.parquet").price
d6 = pd.read_parquet(ME / "scratch/pitch26.parquet")
zone = d6.groupby("batter").agg(zt=("sz_top", "first"), zb=("sz_bot", "first"), zt_sd=("sz_top", "std"))
print(f"2026: sz_top constant within batter? max within-batter SD {zone.zt_sd.max():.4f} ft over {len(zone)} batters")
y5 = pd.read_parquet(ROOT / "data/savant_pitch/2025.parquet", columns=["game_date", "game_pk", "batter", "fielder_2", "stand", "description", "balls", "strikes",
                                                                       "plate_x", "plate_z", "sz_top", "sz_bot", "pitch_type", "vx0", "vz0", "vy0", "ax", "az", "ay"])
y5 = y5[y5.description.isin(["ball", "blocked_ball", "called_strike"])].dropna(subset=["plate_x", "plate_z"]).copy()
y5["call"] = (y5.description == "called_strike").astype(int); y5["game_date"] = y5.game_date.astype(str).str[:10]
import sys
MID = len(sys.argv) > 1 and sys.argv[1] == "mid"
if MID:   # move each 2025 pitch to the middle of the plate (where 2026 reports it and the ABS zone lives), from its own trajectory
    a = 0.5 * y5.ay; b = y5.vy0
    t = lambda yv: (-b - np.sqrt(b * b - 4 * a * (50 - yv))) / (2 * a)
    tf, tm = t(17 / 12), t(8.5 / 12)
    y5["plate_z"] = y5.plate_z + y5.vz0 * (tm - tf) + 0.5 * y5.az * (tm ** 2 - tf ** 2)
    y5["plate_x"] = y5.plate_x + y5.vx0 * (tm - tf) + 0.5 * y5.ax * (tm ** 2 - tf ** 2)   # same frame as vx0 (checked in r4b_plane.py)
    y5 = y5.dropna(subset=["plate_z"])
    print("2025 pitches moved to the middle of the plate (python r4_framing.py mid)")
d6 = d6.rename(columns={"orig": "call"}).copy(); d6["final_call"] = d6.final
d6["bat_back"] = np.where((d6.chal == 1) & (d6.ot == 1) & (d6.call == 1), 0, d6.call)      # only batters' take-backs applied

def geom(y):
    y = y.join(zone[["zt", "zb"]], on="batter", how="inner")
    r = 1.45 / 12; hx = 8.5 / 12
    dx = np.abs(y.plate_x) - hx; dzt = y.plate_z - y.zt; dzb = y.zb - y.plate_z; dz = np.maximum(dzt, dzb)
    out = np.hypot(np.maximum(dx, 0), np.maximum(dz, 0)); ins = np.minimum(np.maximum(dx, dz), 0)
    y["e"] = (np.where(out > 0, out, ins) - r) * 12                       # inches, ball edge to zone edge, <= 0 touches
    y["reg"] = np.select([(dx > 0) & (dz > 0), dx >= dz, dzt >= dzb], ["corner", "side", "top"], "bottom")
    y["cg"] = np.select([y.strikes == 2, y.balls == 3], [0, 1], 2)
    y["eb"] = np.floor(y.e.clip(-6, 6) / 0.25).astype(int)
    y["price"] = price.reindex(pd.MultiIndex.from_arrays([y.balls, y.strikes])).values
    y["h"] = pd.to_datetime(y.game_date).dt.dayofyear % 2
    return y
y5 = geom(y5); d6 = geom(d6)
print(f"pitches with a 2026 ABS zone: 2025 {len(y5)}, 2026 {len(d6)}")

# ---- edge strike rates, overall and by region
bins = [-99, -3, -2, -1, -.5, 0, .5, 1, 2, 3, 99]
t = pd.DataFrame({"2025": y5.groupby(pd.cut(y5.e, bins), observed=True).call.mean(), "2026 orig": d6.groupby(pd.cut(d6.e, bins), observed=True).call.mean(),
                  "n25": y5.groupby(pd.cut(y5.e, bins), observed=True).size(), "n26": d6.groupby(pd.cut(d6.e, bins), observed=True).size()})
print("\nstrike rate by inches outside (+) / inside (-) the ABS zone, all regions:\n", t.round(3).to_string())
print("\nsame, by region (2025 -> 2026 orig):")
for reg in ("top", "bottom", "side", "corner"):
    a = y5[y5.reg == reg]; b = d6[d6.reg == reg]
    ra = a.groupby(pd.cut(a.e, bins), observed=True).call.mean(); rb = b.groupby(pd.cut(b.e, bins), observed=True).call.mean()
    print(f"  {reg:6s}: " + "  ".join(f"{str(k)}: {ra[k]:.3f}->{rb[k]:.3f}" for k in ra.index if -2 <= k.left <= 2))
# where is each season's 50% strike contour?  (signed inches; positive = outside the ABS zone)
def p50(y, reg):
    z = y[(y.reg == reg) & (y.e.abs() < 4)]; g = z.groupby(np.round(z.e * 4) / 4).call.mean(); g = g.sort_index()
    return float(np.interp(0.5, g.values[::-1], g.index.values[::-1]))
print("\n50% called-strike contour, inches outside the ABS edge (all counts):", {reg: (round(p50(y5, reg), 2), round(p50(d6, reg), 2)) for reg in ("top", "bottom", "side")})

# ---- plate_z measurement-point check: same pitch types, same batters, mean plate_z of called pitches; and the 2025 vertical
# drop a pitch makes between the front of the plate and its middle (from the 2025 kinematics)
vz = y5.vz0; vy = y5.vy0; az = y5.az; ay = y5.ay
# time from y=50 ft to y=17/12 ft then a further 8.5 in; approximate vertical velocity at the plate
tt = (-vy - np.sqrt(vy ** 2 - 2 * ay * (50 - 17 / 12))) / ay
vzp = vz + az * tt; vyp = vy + ay * tt
drop = (vzp * (8.5 / 12) / np.abs(vyp)) * 12
print(f"\n2025 kinematics: mean vertical change from the front edge to the middle of the plate {drop.mean():.2f} in (negative = lower), SD {drop.std():.2f}")
print(f"mean plate_z of called pitches by season: 2025 {y5.plate_z.mean():.3f} ft, 2026 {d6.plate_z.mean():.3f} ft; mean |plate_x| 2025 {y5.plate_x.abs().mean():.3f}, 2026 {d6.plate_x.abs().mean():.3f}")

# ---- framing, common zone + common catcher pool
def fit(y, col):
    p = np.full(len(y), np.nan)
    for h in (0, 1):
        tr = y[y.h != h]; te = (y.h == h).values
        m = tr.groupby(["eb", "reg", "stand", "cg"])[col].agg(["sum", "size"])
        mm = (m["sum"] + 0.5) / (m["size"] + 1)
        k = pd.MultiIndex.from_arrays([y.eb[te], y.reg[te], y.stand[te], y.cg[te]])
        p[te] = mm.reindex(k).values
    return p
y5["p"] = fit(y5, "call"); d6["p"] = fit(d6, "call")
y5["p"] = y5.p.fillna(y5.call.mean()); d6["p"] = d6.p.fillna(d6.call.mean())
def tab(y, col):
    y = y.assign(fr=(y[col] - y.p) * y.price)
    g = y.groupby(["fielder_2", "h"]).agg(n=("fr", "size"), fr=("fr", "sum")).unstack("h")
    t = y.groupby("fielder_2").agg(n=("fr", "size"), fr=("fr", "sum")); lg = y.fr.sum() / len(y)
    t["fr"] -= t.n * lg
    for h in (0, 1): g[("fr", h)] -= g[("n", h)] * lg
    return t, g
T5, G5 = tab(y5, "call")
pool = T5.index[T5.n >= 3000].intersection(tab(d6, "call")[0].query("n >= 3000").index)
print(f"\ncommon catcher pool (3,000+ takes in both seasons): {len(pool)} catchers")
def summ(t, g, idx):
    t = t.loc[idx]; g = g.loc[idx]
    a = g[("fr", 0)] / g[("n", 0)]; b = g[("fr", 1)] / g[("n", 1)]
    obs = (t.fr / t.n * 8000).std()
    rep = np.sqrt(max(np.cov(a, b)[0, 1], 0)) * 8000
    return obs, rep, np.corrcoef(a, b)[0, 1]
res = {}
for lab, y, col in (("2025 umpire", y5, "call"), ("2026 umpire original", d6, "call"), ("2026 after batter take-backs", d6, "bat_back"), ("2026 final", d6, "final_call")):
    t, g = tab(y, col); res[lab] = (t, g)
    o, r, rr = summ(t, g, pool)
    print(f"  {lab:30s} observed SD {o:5.2f} runs / 8,000 takes, repeatable SD {r:5.2f}, odd/even r {rr:.2f}")
B = []
for _ in range(2000):
    idx = pd.Index(rng.choice(pool, len(pool)))
    o5, r5, _ = summ(*res["2025 umpire"], idx); o6, r6, _ = summ(*res["2026 umpire original"], idx); ob, rb_, _ = summ(*res["2026 after batter take-backs"], idx)
    B.append((o6 / o5, r6 / max(r5, 1e-9), ob / o5, rb_ / max(r5, 1e-9)))
B = np.array(B)
o5, r5, _ = summ(*res["2025 umpire"], pool); o6, r6, _ = summ(*res["2026 umpire original"], pool); ob, rb_, _ = summ(*res["2026 after batter take-backs"], pool)
for j, (lab, v) in enumerate((("observed SD ratio 2026 orig / 2025", o6 / o5), ("repeatable SD ratio 2026 orig / 2025", r6 / r5), ("observed ratio after take-backs / 2025", ob / o5), ("repeatable ratio after take-backs / 2025", rb_ / r5))):
    print(f"  {lab:42s} {v:.2f} [{np.percentile(B[:,j],2.5):.2f}, {np.percentile(B[:,j],97.5):.2f}] (paired bootstrap over catchers)")
# year-to-year on the pool
a = res["2025 umpire"][0].loc[pool]; b = res["2026 umpire original"][0].loc[pool]
print(f"  framing rate 2025 -> 2026 orig, same catchers: r = {np.corrcoef(a.fr/a.n, b.fr/b.n)[0,1]:.2f}")
# per-catcher take-back slope
b2 = res["2026 after batter take-backs"][0].loc[pool]
sl = np.polyfit(b.fr / b.n, (b2.fr - b.fr) / b.n, 1)[0]
bs = []
for _ in range(2000):
    i = rng.choice(len(pool), len(pool)); bs.append(np.polyfit((b.fr / b.n).values[i], ((b2.fr - b.fr) / b.n).values[i], 1)[0])
print(f"  take-back slope on 2026 umpire-call framing: {sl:.3f} [{np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}]")
# how much of the take-back slope is mechanical?  a catcher's original framing includes his stolen strikes; batters can only take back strikes
# outside the zone, so the slope is partly regression of a component on its own total.  Placebo: random take-backs at the league rate on the same pitches
oz = d6[(d6.call == 1) & (d6.absz == 0)]
rate = ((oz.chal == 1) & (oz.ot == 1)).mean()
pl = []
for _ in range(200):
    flip = (d6.call == 1) & (d6.absz == 0) & (rng.random(len(d6)) < rate)
    q = d6.assign(bb=np.where(flip, 0, d6.call)); tq, _ = tab(q, "bb"); tq = tq.loc[pool]
    pl.append(np.polyfit(b.fr / b.n, (tq.fr - b.fr) / b.n, 1)[0])
print(f"  placebo slope if batters took back a random {rate:.1%} of out-of-zone strikes: {np.mean(pl):.3f} [{np.percentile(pl,2.5):.3f}, {np.percentile(pl,97.5):.3f}]")
