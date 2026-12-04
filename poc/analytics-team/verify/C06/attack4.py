"""C06 adversary, part 4: the neighbour term as a swing decision, and an empirical null from other lineup offsets.
Development seasons only.   python3 poc/analytics-team/verify/C06/attack4.py 2025 [B]
Offset k: the hitter faced k places earlier (k > 0) or |k| places later (k < 0) in this pitcher's order of first
appearance tonight; "unshown" = he saw 0 of this type in his trips before this hitter's current trip (all of those
PAs are before this unit). k = 1 is the frozen neighbour placebo (c06.neighbour_dose).
"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C06")
import numpy as np, pandas as pd
import c06

SEASON = int(sys.argv[1]); BR = int(sys.argv[2]) if len(sys.argv) > 2 else 200
assert 2023 <= SEASON <= 2025
t0 = time.time(); X = c06.PRIMARY_X; T = 7
d = c06.build(SEASON, "fine")
bpg, trip, ti = d.bpg.to_numpy(), d.trip.to_numpy(int), d.ti.to_numpy(int)
nb, K = bpg.max() + 1, trip.max() + 1; ok = ti >= 0
C = np.bincount((bpg[ok] * K + trip[ok]) * T + ti[ok], minlength=nb * K * T).reshape(nb, K, T).cumsum(1)
f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy()}).groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min")).sort_values(["pg", "ab"])
OFF = [4, 3, 2, 1, -1, -2, -3, -4]
for k in OFF:
    sh = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(k)
    m = np.full(nb, -1); m[f.index.to_numpy()] = sh.fillna(-1).astype(int).to_numpy(); o = m[bpg]
    v = (o >= 0) & ok; out = np.full(len(d), np.nan, np.float32); out[v] = C[o[v], trip[v] - 1, ti[v]]
    d[f"u{k}"] = pd.Series(out).eq(0).astype("float32").where(pd.notna(out)).to_numpy()
assert np.allclose(d["u1"].fillna(-9), d.nb_first.fillna(-9)), "k=1 must equal the frozen neighbour placebo"
s = c06.primary_units(d); t = c06.primary_units(d, swings=False); bx = t[t.box.eq(1)]
print(f"built {SEASON} {time.time() - t0:.0f}s")
F = lambda df, y, xs, **kw: c06.fe_fit(df, y, xs, B=BR, seed=6, **kw)
def row(df, y, xs, name):
    r = F(df, y, xs); e, lo, hi, se = r[name]; return e * 100, lo * 100, hi * 100, se * 100, r["treat"][0] * 100 if "treat" in r else np.nan
print(f"\n=== {SEASON}: lineup-offset placebo terms (pts), each in its own model with treat")
print(f"{'offset':>7} | {'A whiff/swing':>26} | {'B box swing':>26} | {'whiff/pitch':>22} | {'swing/pitch':>22}")
for k in OFF:
    c = f"u{k}"
    a = row(s, "whiff", ["treat", c] + X, c); b = row(bx, "swing_f", ["treat", c, "edge"] + X, c)
    wp = row(t, "whiff", ["treat", c] + X, c); sp = row(t, "swing_f", ["treat", c] + X, c)
    print(f"{k:>7} | {a[0]:+6.2f} [{a[1]:+6.2f},{a[2]:+6.2f}] own {a[4]:+5.1f} | {b[0]:+6.2f} [{b[1]:+6.2f},{b[2]:+6.2f}] own {b[4]:+5.1f} | "
          f"{wp[0]:+5.2f} [{wp[1]:+5.2f},{wp[2]:+5.2f}] | {sp[0]:+5.2f} [{sp[1]:+5.2f},{sp[2]:+5.2f}]")
print("-- own effect decomposed per pitch (all base pitches with dose 0 or 3+)")
for y in ("whiff", "swing_f"):
    r = F(t, y, ["treat"] + X); print(f"  {y:8s} per pitch: {c06.fmt(r, 'treat')}")
t2 = t.assign(contact=t.cls.isin(["foul", "inplay"]).astype("float32"), foul=t.cls.eq("foul").astype("float32"), inplay=t.cls.eq("inplay").astype("float32"))
for y in ("contact", "foul", "inplay"):
    r = F(t2, y, ["treat"] + X); print(f"  {y:8s} per pitch: {c06.fmt(r, 'treat')}")
print("-- treat x trip heterogeneity and the neighbour term")
s = s.assign(tx3=s.treat * s.trip3)
r = F(s, "whiff", ["treat", "tx3", "nb_first"] + X); print("  A treat:", c06.fmt(r, "treat"), "| treat x trip3:", c06.fmt(r, "tx3"), "| nb_first:", c06.fmt(r, "nb_first"))
r = F(s, "whiff", ["treat", "nb_first"] + X, cell=c06.CELL + ["trip"]); print("  A cell+trip: nb_first", c06.fmt(r, "nb_first"), "| own", c06.fmt(r, "treat"))
r = F(bx, "swing_f", ["treat", "nb_first", "edge"] + X, cell=c06.CELL + ["trip"]); print("  B cell+trip: nb_first", c06.fmt(r, "nb_first"), "| own", c06.fmt(r, "treat"))
print(f"done {time.time() - t0:.0f}s")
