"""C06 adversary, part 3: what the neighbour placebo is picking up. Development seasons only.
  python3 poc/analytics-team/verify/C06/attack3.py 2025 [B]
Candidate mechanisms, each added beside nb_first in the frozen model:
  prev_pa_type  pitches of this type in the plate appearance just before this one (this pitcher; usually the
                neighbour's current-trip PA, watched from the on-deck circle) - "on-deck recency";
  recent15      pitches of this type among this pitcher's last 15 pitches before this PA began;
  nb_nprior     log(1 + pitches the neighbour saw in his trips before this trip) - the neighbour's PA length.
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
ti = d.ti.to_numpy(); ok = ti >= 0
I = np.zeros((len(d), T), np.float32); I[np.nonzero(ok)[0], ti[ok]] = 1
# per PA type counts, and the previous PA of the same pitcher-game
pa = d.pa.to_numpy()
Cpa = pd.DataFrame(I).groupby(pa, sort=False).sum()
pinfo = d.groupby("pa", sort=False).agg(pg=("pg", "first"), ab=("at_bat", "first"), first_row=("pc", "idxmin")).sort_values(["pg", "ab"])
prev_pa = pd.Series(pinfo.index.to_numpy()).groupby(pinfo.pg.to_numpy()).shift(1)
pmap = pd.Series(prev_pa.to_numpy(), index=pinfo.index.to_numpy())
pp = pmap.reindex(pa).to_numpy()
has = ~np.isnan(pp)
Cv = Cpa.reindex(np.where(has, pp, 0).astype(int)).to_numpy()
d["prev_pa_type"] = np.where(has & ok, Cv[np.arange(len(d)), np.clip(ti, 0, T - 1)], np.nan).astype(np.float32)
d["prev_pa_any"] = (d.prev_pa_type > 0).astype(np.float32).where(d.prev_pa_type.notna())
# pitcher stream: count of this type in his last 15 pitches before the first pitch of this PA
cs = pd.DataFrame(I).groupby(d.pg.to_numpy(), sort=False).cumsum().to_numpy() - I       # exclusive cumsum within pitcher-game
pc = d.pc.to_numpy().astype(int); pgv = d.pg.to_numpy()
first_pc = d.groupby("pa", sort=False).pc.transform("min").to_numpy().astype(int)
order = np.lexsort((pc, pgv)); css = cs[order]                                               # rows sorted by pitcher-game, then pitch count
start = np.zeros(pgv.max() + 1, int); u, first_idx = np.unique(pgv[order], return_index=True); start[u] = first_idx
assert (pc[order] == np.arange(len(d)) - start[pgv[order]]).all(), "pc is not a dense 0..n-1 per pitcher-game"
A_ = css[start[pgv] + first_pc]; B_ = css[start[pgv] + np.maximum(first_pc - 15, 0)]
d["recent15"] = np.where(ok, (A_ - B_)[np.arange(len(d)), np.clip(ti, 0, T - 1)], np.nan).astype(np.float32)
# neighbour's PA length before this trip
bpg, trip = d.bpg.to_numpy(), d.trip.to_numpy(int)
K = trip.max() + 1; nb = bpg.max() + 1
Np = np.bincount(bpg * K + trip, minlength=nb * K).reshape(nb, K).cumsum(1)
f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy()}).groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min")).sort_values(["pg", "ab"])
prv = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(1)
nbm = np.full(nb, -1); nbm[f.index.to_numpy()] = prv.fillna(-1).astype(int).to_numpy(); nbb = nbm[bpg]
d["nb_nprior"] = np.where(nbb >= 0, np.log1p(Np[np.maximum(nbb, 0), trip - 1]), np.nan).astype(np.float32)
print(f"built {SEASON} {time.time() - t0:.0f}s")

s = c06.primary_units(d); t = c06.primary_units(d, swings=False); bx = t[t.box.eq(1)]
F = lambda df, y, xs, **k: c06.fe_fit(df, y, xs, B=BR, seed=6, **k)
def show(label, r, name, scale=100.0):
    print(f"  {label:66s} {c06.fmt(r, name, scale)}  n={r['_n']}")
print(f"\n=== {SEASON}")
for g, lab in ((s, "A units"),):
    print(f"{lab}: prev_pa_any rate | nb_first=1: {g.loc[g.nb_first == 1, 'prev_pa_any'].mean():.3f}, nb_first=0: {g.loc[g.nb_first == 0, 'prev_pa_any'].mean():.3f}; "
          f"recent15 mean {g.loc[g.nb_first == 1, 'recent15'].mean():.2f} vs {g.loc[g.nb_first == 0, 'recent15'].mean():.2f}; "
          f"treated prev_pa_any {g.loc[g.treat == 1, 'prev_pa_any'].mean():.3f} vs controls {g.loc[g.treat == 0, 'prev_pa_any'].mean():.3f}")
base = ["treat", "nb_first"] + X
r = F(s, "whiff", base); show("A frozen P3: nb_first", r, "nb_first")
for extra in (["prev_pa_any"], ["prev_pa_type"], ["recent15"], ["nb_nprior"], ["prev_pa_any", "recent15", "nb_nprior"]):
    r = F(s, "whiff", base + extra); show(f"A nb_first | + {','.join(extra)}", r, "nb_first")
    for e in extra: show(f"     {e}", r, e)
    show("     own treat", r, "treat")
r = F(s, "whiff", ["treat", "prev_pa_any"] + X); show("A without nb_first: prev_pa_any", r, "prev_pa_any"); show("     own treat", r, "treat")
rb = F(bx, "swing_f", ["treat", "nb_first", "edge"] + X); show("B frozen P3b: nb_first", rb, "nb_first")
for extra in (["prev_pa_any"], ["recent15"], ["nb_nprior"]):
    rb = F(bx, "swing_f", ["treat", "nb_first", "edge"] + X + extra); show(f"B nb_first | + {','.join(extra)}", rb, "nb_first"); show(f"     {extra[0]}", rb, extra[0])
    show("     own treat", rb, "treat")
print(f"done {time.time() - t0:.0f}s")
