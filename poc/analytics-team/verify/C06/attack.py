"""C06 build-adversary checks (verify section B). Development seasons only (2023-2025); never opens 2026.

  python3 poc/analytics-team/verify/C06/attack.py 2025 [B]

Uses the builder's frozen module unchanged (c06.build / c06.primary_units / c06.fe_fit) and adds:
  - game state from Savant $PITCH (inning, outs, runners, score) merged on game_pk / at_bat_number / pitch_number;
  - a "future diet" outcome: the hitter's whiff per swing against this type on LATER days of the season
    (strictly after tonight), a selection test that the hitter's eyes tonight cannot move;
  - swing-composition checks (whiff per pitch; location controls) for co-primary A;
  - neighbour-placebo mechanism probes.
Bootstrap reps default to 200 (seed 6) to keep runs short; percentile 95% intervals.
"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team"
sys.path.insert(0, os.path.join(ROOT, "poc/analytics-team/pocs/C06"))
import numpy as np, pandas as pd
import c06

SEASON = int(sys.argv[1]); BR = int(sys.argv[2]) if len(sys.argv) > 2 else 200
assert 2023 <= SEASON <= 2025, "development seasons only"
PITCH = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
X = c06.PRIMARY_X
t0 = time.time()
d = c06.build(SEASON, "fine")

# ---- game state and pitch shape from Savant (same season, same keys as unified: at_bat_number, pitch_number)
sv = pd.read_parquet(f"{PITCH}{SEASON}.parquet", columns=["game_pk", "at_bat_number", "pitch_number", "game_type", "inning", "outs_when_up",
                                                           "on_1b", "on_2b", "on_3b", "bat_score", "fld_score", "zone", "pfx_x", "pfx_z", "release_spin_rate"])
sv = sv[sv.game_type == "R"].drop(columns="game_type").drop_duplicates(["game_pk", "at_bat_number", "pitch_number"])
sv = sv.rename(columns={"at_bat_number": "at_bat", "pitch_number": "pitch_n"})
n0 = len(d)
d = d.merge(sv, on=["game_pk", "at_bat", "pitch_n"], how="left", suffixes=("", "_sv"))
assert len(d) == n0, "merge duplicated rows"
d["inning_sv"] = d["inning_sv"].astype("float32") if "inning_sv" in d else d["inning"]
d["outs"] = d.outs_when_up.astype("float32")
d["on_any"] = (d.on_1b.notna() | d.on_2b.notna() | d.on_3b.notna()).astype("float32")
d["risp"] = (d.on_2b.notna() | d.on_3b.notna()).astype("float32")
d["sdiff"] = (d.bat_score - d.fld_score).clip(-5, 5).astype("float32")
d["late"] = d.inning_sv.ge(7).astype("float32")
d["in_zone"] = d.zone.between(1, 9).astype("float32").where(d.zone.notna())
d["pa_pitch"] = d.pitch_n.astype("float32")
del sv

# ---- future diet: hitter's whiff/swing vs this type on later days this season (strictly after today)
sw = d[(d.ti >= 0) & d.swing]
g = sw.groupby(["batter", "ti", "date"], sort=True).agg(s=("whiff", "size"), w=("whiff", "sum")).reset_index()
g = g.sort_values(["batter", "ti", "date"], ascending=[True, True, False])
g[["fs", "fw"]] = g.groupby(["batter", "ti"], sort=False)[["s", "w"]].cumsum().to_numpy() - g[["s", "w"]].to_numpy()
d = d.merge(g[["batter", "ti", "date", "fs", "fw"]], on=["batter", "ti", "date"], how="left")
lg = np.array([c06.LEAGUE_WHIFF["fine"][t] for t in c06.TYPES["fine"]])
d["fut_whiff"] = ((d.fw + 50 * lg[d.ti.clip(0)]) / (d.fs + 50)).astype("float32")        # shrunk with 50 swings
d.loc[d.fs.isna() | (d.ti < 0), "fut_whiff"] = np.nan
# same idea, whole season except tonight (descriptive "true skill" control)
tot = sw.groupby(["batter", "ti"]).agg(S=("whiff", "size"), Wh=("whiff", "sum")).reset_index()
tod = sw.groupby(["batter", "ti", "game_pk"]).agg(s1=("whiff", "size"), w1=("whiff", "sum")).reset_index()
d = d.merge(tot, on=["batter", "ti"], how="left").merge(tod, on=["batter", "ti", "game_pk"], how="left")
d["exc_whiff"] = ((d.Wh - d.w1.fillna(0) + 50 * lg[d.ti.clip(0)]) / (d.S - d.s1.fillna(0) + 50)).astype("float32")
del sw, g, tot, tod

# ---- extra neighbour probes: the NEXT hitter (one lineup spot later) never shown it in his trips before this trip
def next_dose(d, T):
    bpg, trip, ti = d.bpg.to_numpy(), d.trip.to_numpy(int), d.ti.to_numpy(int)
    nb, K = bpg.max() + 1, trip.max() + 1
    ok = ti >= 0
    C = np.bincount((bpg[ok] * K + trip[ok]) * T + ti[ok], minlength=nb * K * T).reshape(nb, K, T).cumsum(1)
    f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy()}).groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min"))
    f = f.sort_values(["pg", "ab"])
    nxt = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(-1)
    m = np.full(nb, -1); m[f.index.to_numpy()] = nxt.fillna(-1).astype(int).to_numpy()
    nbb = m[bpg]; out = np.full(len(d), np.nan, np.float32); v = (nbb >= 0) & ok
    out[v] = C[nbb[v], trip[v] - 1, ti[v]]
    return out
# note: build() already dropped non-target rows; bpg/trip/at_bat are intact for the target season.
d["nx_dose"] = next_dose(d, 7)
d["nx_first"] = d.nx_dose.eq(0).astype("float32").where(d.nx_dose.notna())

# pitch shape relative to his own mean for this exact type tonight (a "feel" / quality proxy)
for c in ("pfx_x", "pfx_z", "release_spin_rate"):
    d[c + "_rel"] = (d[c] - d.groupby(["pg", "ptype"], sort=False)[c].transform("mean")).astype("float32")
d["pfx_x_rel"] = d.pfx_x_rel * np.where(d.stand.eq("L"), -1, 1)   # arm-side sign by batter side is not needed for a null check
print(f"built {SEASON} in {time.time() - t0:.0f}s, rows {len(d)}")

s = c06.primary_units(d)                     # A units (swings)
t = c06.primary_units(d, swings=False)       # all base-sample pitches with dose 0 or 3+
bx = t[t.box.eq(1)]
F = lambda df, y, xs, **k: c06.fe_fit(df, y, xs, B=BR, seed=6, **k)
def show(label, r, name="treat", scale=100.0, unit="pts"):
    print(f"  {label:58s} {c06.fmt(r, name, scale, unit)}  n={r['_n']}")

print(f"\n=== {SEASON}: A units {int(s.treat.sum())}/{int((1 - s.treat).sum())}, B box units {int(bx.treat.sum())}/{int((1 - bx.treat).sum())}")
print("-- A: reproduction and confounder additions (whiff per swing)")
rA = F(s, "whiff", ["treat"] + X); show("A frozen model", rA)
show("A + inning, outs, on_any, risp, sdiff", F(s, "whiff", ["treat"] + X + ["inning_sv", "outs", "on_any", "risp", "sdiff"]))
show("A + l_nprior, pa_pitch, s2_prior, b3_prior", F(s, "whiff", ["treat"] + X + ["l_nprior", "pa_pitch", "s2_prior", "b3_prior"]))
show("A cell + trip (exact times-through match)", F(s, "whiff", ["treat"] + X, cell=c06.CELL + ["trip"]))
show("A + exc_whiff (season-ex-tonight skill vs type)", F(s, "whiff", ["treat"] + X + ["exc_whiff"]))
print("-- A: swing composition (A conditions on a swing, which B says first looks change)")
show("A + edge, box, in_zone (location of the swung pitch)", F(s, "whiff", ["treat"] + X + ["edge", "box", "in_zone"]))
show("A in-zone swings only (Savant zone 1-9)", F(s[s.in_zone.eq(1)], "whiff", ["treat"] + X))
show("A out-of-zone swings only", F(s[s.in_zone.eq(0)], "whiff", ["treat"] + X))
show("whiff per PITCH (all base pitches, not just swings)", F(t, "whiff", ["treat"] + X))
show("swing rate per pitch (all base pitches)", F(t, "swing_f", ["treat"] + X))
show("swing rate, out-of-zone pitches (chase)", F(t[t.in_zone.eq(0)], "swing_f", ["treat"] + X))
show("swing rate, in-zone pitches", F(t[t.in_zone.eq(1)], "swing_f", ["treat"] + X))
print("-- selection: outcomes the hitter's eyes tonight cannot move")
show("FUTURE diet whiff/swing vs type (later days), units=A", F(s, "fut_whiff", ["treat"] + X))
show("FUTURE diet, units=A, without b_whiff in X", F(s, "fut_whiff", ["treat"] + [x for x in X if x != "b_whiff"]))
show("b_whiff (earlier-days norm) as outcome", F(s, "b_whiff", ["treat"] + [x for x in X if x != "b_whiff"]))
show("exc_whiff (season ex tonight) as outcome", F(s, "exc_whiff", ["treat"] + X))
show("NC pz of the pitch (ft x100)", F(t, "pz", ["treat"] + X))
show("NC edge (box units x100)", F(t, "edge", ["treat"] + X))
show("NC in_zone share", F(t, "in_zone", ["treat"] + X))
show("NC pfx_z rel to his tonight (in x100)", F(t, "pfx_z_rel", ["treat"] + X), scale=1200.0, unit="in/100")
show("NC spin rel to his tonight (rpm)", F(t, "release_spin_rate_rel", ["treat"] + X), scale=1.0, unit="rpm")
print("-- B: confounder additions (swing rate in the fixed box)")
XB = ["treat", "edge"] + X
show("B frozen model", F(bx, "swing_f", XB))
show("B + game state", F(bx, "swing_f", XB + ["inning_sv", "outs", "on_any", "risp", "sdiff"]))
show("B + l_nprior, pa_pitch", F(bx, "swing_f", XB + ["l_nprior", "pa_pitch"]))
show("B cell + trip", F(bx, "swing_f", XB, cell=c06.CELL + ["trip"]))
show("B + exc_whiff", F(bx, "swing_f", XB + ["exc_whiff"]))
show("B in Savant zone 1-9 only (listed zone)", F(t[t.in_zone.eq(1)], "swing_f", XB))
show("B heart: |x|<0.5, 2.0<z<3.0", F(t[(t.px.abs() < 0.5) & t.pz.between(2.0, 3.0)], "swing_f", XB))
print("-- neighbour placebo mechanism")
ra = F(s, "whiff", ["treat", "nb_first"] + X); show("A: nb_first with treat (frozen P3)", ra, "nb_first"); show("   own", ra)
show("A: nb_first WITHOUT treat", F(s, "whiff", ["nb_first"] + X), "nb_first")
show("A: nx_first (next hitter) with treat", F(s, "whiff", ["treat", "nx_first"] + X), "nx_first")
show("treat on nb_first (A units; first-stage of the overlap)", F(s, "treat", ["nb_first"] + [x for x in X]), "nb_first")
s["tx_nb"] = s.treat * s.nb_first
ri = F(s, "whiff", ["treat", "nb_first", "tx_nb"] + X); show("A interaction: treat", ri); show("A interaction: nb_first (in controls)", ri, "nb_first"); show("A interaction: treat x nb_first", ri, "tx_nb")
show("A treated only: nb_first", F(s[s.treat.eq(1)], "whiff", ["nb_first"] + X), "nb_first")
show("A control only: nb_first", F(s[s.treat.eq(0)], "whiff", ["nb_first"] + X), "nb_first")
show("A: nb_first with treat + share_today bins + l_nprior", F(s.assign(sh0=s.share_today.eq(0).astype("float32"), sh2=s.share_today.pow(2)),
     "whiff", ["treat", "nb_first", "sh0", "sh2", "l_nprior"] + X), "nb_first")
show("nb_first -> this pitch in box (all base pitches)", F(t, "box", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> edge", F(t, "edge", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> in_zone", F(t, "in_zone", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> pz (ft x100)", F(t, "pz", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> speed_rel (mph)", F(t, "speed_rel", ["treat", "nb_first"] + X), "nb_first", 1.0, "mph")
show("nb_first -> fut_whiff (hitter skill, later days)", F(s, "fut_whiff", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> exc_whiff", F(s, "exc_whiff", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> l_nprior (this hitter's earlier pitches seen)", F(s, "l_nprior", ["treat", "nb_first"] + X), "nb_first")
show("nb_first -> trip3", F(s, "trip3", ["treat", "nb_first"] + [x for x in X if x != "trip3"]), "nb_first")
show("nb_first -> chase swing (out-of-zone pitches)", F(t[t.in_zone.eq(0)], "swing_f", ["treat", "nb_first"] + X), "nb_first")
rb = F(bx, "swing_f", ["treat", "nb_first"] + XB[1:]); show("B: nb_first with treat (frozen P3b)", rb, "nb_first")
show("B: nb_first WITHOUT treat", F(bx, "swing_f", ["nb_first"] + XB[1:]), "nb_first")
show("B: nx_first (next hitter) with treat", F(bx, "swing_f", ["treat", "nx_first"] + XB[1:]), "nx_first")
print(f"\ncorr(treat, nb_first) A units: {s[['treat', 'nb_first']].dropna().corr().iloc[0, 1]:.3f}; share nb_first=1 among treated {s.loc[s.treat == 1, 'nb_first'].mean():.3f}, controls {s.loc[s.treat == 0, 'nb_first'].mean():.3f}")
print(f"trip-3 share: treated {s.loc[s.treat == 1, 'trip3'].mean():.3f}, controls {s.loc[s.treat == 0, 'trip3'].mean():.3f}; mean n_prior treated {s.loc[s.treat == 1, 'n_prior'].mean():.1f} vs {s.loc[s.treat == 0, 'n_prior'].mean():.1f}")
print(f"done {time.time() - t0:.0f}s")
