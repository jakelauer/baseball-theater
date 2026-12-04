"""R04 frozen judge: prints PASS or FAIL with the numbers. Everything here is frozen in PREREG.md.

  python3 poc/analytics-team/pocs/R04/judge.py 2025 2026          # THE judge (the lead runs it, once)
  dry run (development seasons only):
  python3 poc/analytics-team/pocs/R04/judge.py 2023 2024 --raw 2024=poc/analytics-team/pocs/R04/scratch/raw_emul_2024

Seasons up to 2025 read the Savant export; 2026 (or a season given with --raw SEASON=DIR) reads raw Stats API live
feeds through raw_feed.py, from poc/analytics/data/statsapi_raw_1_2026/ by default, and only once its DONE file exists.
A raw season must pass the usability gate below; if it does not, it is dropped and the remaining season is judged
alone under the pre-registered single-season rule (FALLBACK in the output).
One core, under 1.5 GB, a few minutes (the raw season's JSON parsing dominates).
"""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import r04 as R

GATE_FILL = 0.90      # distance and hit coordinates filled on >= 90% of window fly balls, home runs and outs separately
GATE_ZONE = 0.95      # zone filled on >= 95% of pitches
GATE_SWING = 0.99     # pitch result (swing or take) known on >= 99% of pitches
GATE_COUNT = 0.20     # matched events within +-20% of the Savant season's matched count

ap = argparse.ArgumentParser()
ap.add_argument("seasons", type=int, nargs="+")
ap.add_argument("--raw", action="append", default=[], help="SEASON=DIR: read that season from raw live feeds in DIR")
a = ap.parse_args()
raw_dirs = {int(k): v for k, v in (x.split("=", 1) for x in a.raw)}

sha = R.c04_sha()
if sha != R.C04_SHA256:
    sys.exit(f"VOID: pocs/C04/retreat.py changed since R04 was frozen ({sha[:12]} != {R.C04_SHA256[:12]}); R04 reuses its "
             "spray_bin. The lead must check spray_bin is unchanged (or restore the file) before judging.")
print(f"R04 judge, seasons {a.seasons}; C04 retreat.py {sha[:12]} (matches freeze)")
print(f"frozen: EV >= {R.EV_MIN}, angle {R.LA_LO}-{R.LA_HI}, distance {R.D_LO}-{R.D_HI}, events {R.EVENTS}; cells season x "
      f"{R.D_STEP:.0f} ft x {R.LA_STEP:.0f} deg x spray (pull/centre/oppo, 15 deg); keep {R.SHARE_LO}-{R.SHARE_HI} home-run share "
      f"and >= {R.MIN_CELL} balls; bootstrap {R.B_DRAWS} draws over games within season, seed {R.SEED}")


def gate(season, d, e, ref_n, folder):
    """Usability checks for a season read from raw feeds. Returns (ok, list of lines)."""
    # describe-only (added after the CLEAN build review; not part of the gate's pass logic): files against DONE's count
    n_files = len([f for f in os.listdir(folder) if f.endswith(".json.gz")])
    done = open(os.path.join(folder, "DONE")).read().split()
    lines = [f"  describe {season}: game files {n_files:,} (parsed games {d.game_pk.nunique():,}) against DONE's count "
             f"{done[0] if done else 'not written'}; pitch type known on {float(d.pitch_type.notna().mean()):.3f} of pitches, "
             f"pitch class known on {float(d.grp.notna().mean()):.3f}"]
    c = d[d.events.notna() & d.events.isin(R.EVENTS) & (d.launch_speed >= R.EV_MIN) & d.launch_angle.between(R.LA_LO, R.LA_HI)]
    ok = True
    for arm, m in (("home runs", c.events == "home_run"), ("fly outs and sac flies", c.events != "home_run")):
        fd = float(c.hit_distance_sc[m].notna().mean()) if m.any() else 0.0
        fc = float((c.hc_x[m].notna() & c.hc_y[m].notna()).mean()) if m.any() else 0.0
        good = fd >= GATE_FILL and fc >= GATE_FILL; ok &= good
        lines.append(f"  gate {season}: {arm} at EV>=95, angle 20-40: n={int(m.sum())}, distance filled {fd:.3f}, coordinates filled {fc:.3f} "
                     f"({'ok' if good else 'FAIL'}; need >= {GATE_FILL})")
    fz = float(d.zone.notna().mean()); fs = float(d.swing.notna().mean())
    good = fz >= GATE_ZONE and fs >= GATE_SWING; ok &= good
    lines.append(f"  gate {season}: zone filled {fz:.3f}, swing known {fs:.3f} ({'ok' if good else 'FAIL'}; need >= {GATE_ZONE}, {GATE_SWING})")
    if ref_n:
        r = len(e) / ref_n; good = abs(r - 1) <= GATE_COUNT; ok &= good
        lines.append(f"  gate {season}: matched events {len(e)} vs Savant season {ref_n} (ratio {r:.2f}; {'ok' if good else 'FAIL'}; need within +-{GATE_COUNT:.0%})")
    return ok, lines


frames, ref_n, dropped = [], None, []
for season in sorted(a.seasons):
    is_raw = season in raw_dirs or season > 2025
    try:
        d = R.load_season(season, raw_dir=raw_dirs.get(season))
    except FileNotFoundError as err:
        # not fetched yet is not "unusable": stop rather than spend the judge on the weaker single-season fallback
        sys.exit(f"NOT READY: season {season}: {err}. Wait for the DONE file. Only if the fetch is abandoned, run the "
                 f"pre-registered fallback: python3 poc/analytics-team/pocs/R04/judge.py 2025")
    d, e, pa = R.build_season(d, season, with_spray=True)
    src = "raw live feeds" if is_raw else "Savant"
    print(f"season {season} ({src}): {len(d):,} pitches, {d.game_pk.nunique():,} games; window candidates "
          f"{len(R.candidate_events(d)):,}; matched events {len(e):,} (home runs {int(e.hr.sum()):,}); with a next trip "
          f"{int(e.nx.notna().sum()):,}")
    if is_raw:
        ok, lines = gate(season, d, e, ref_n, raw_dirs.get(season) or R.RAW.format(season))
        print("\n".join(lines))
        if not ok:
            print(f"  season {season} FAILS the usability gate: dropped"); dropped.append(season); continue
    else:
        ref_n = ref_n or len(e)
    e["nx_same"], e["nx_other"] = R.class_split(d, e, pa)
    e["earlier"] = R.earlier_trips_mean(d, e, pa); e["prev_game"] = R.previous_game_mean(d, e)
    eA = R.lottery(d, season, with_spray=False)
    tm = R.trip_means(d, "r")
    eA = R.attach_trip(eA, pa, tm, "nx"); eA["season"] = season
    frames.append((season, e, eA))
    del d

if not frames: sys.exit("VOID: no usable season")
E = pd.concat([f[1] for f in frames], ignore_index=True)
EA = pd.concat([f[2] for f in frames], ignore_index=True)
seasons = [f[0] for f in frames]
fallback = len(seasons) == 1 and len(a.seasons) > 1
nx = R.game_bootstrap(E, "nx"); pv = R.game_bootstrap(E, "pv")
print("\nPRIMARY: next trip, all pitches before two strikes, swing minus league rate (class x balls x strikes x zone, within "
      "season), weighted home run minus out, swing-rate points")
for s in seasons: print(f"  {s}: {R.fmt(nx, s)}")
print(f"  pooled: {R.fmt(nx)}   n={nx['n']} events ({nx['n_hr']} home runs)")
print("PLACEBO: previous trip, same outcome")
for s in seasons: print(f"  {s}: {R.fmt(pv, s)}")
print(f"  pooled: {R.fmt(pv)}   n={pv['n']}")

print("\nSECONDARY READS (describe only, no pass mark)")
both = E[E.nx.notna() & E.pv.notna()].copy(); both["did"] = both.nx - both.pv
print(f"  S1 next minus previous trip, same event (events with both): {R.fmt(R.game_bootstrap(both, 'did'))}  n={len(both)}")
sc = E[E.nx_same.notna() & E.nx_other.notna()].copy(); sc["spec"] = sc.nx_same - sc.nx_other
print(f"  S2 same pitch class minus other classes, next trip: {R.fmt(R.game_bootstrap(sc, 'spec'))}  n={len(sc)}")
print(f"  S3 author's cells (no spray), next trip: {R.fmt(R.game_bootstrap(EA, 'nx'))}  n={int(EA.nx.notna().sum())}")
# S4 and S5 were added after the CLEAN build review (verify/R04/ATTACK.md improvement 1), before any judge run
ea = E[E.nx.notna() & E.earlier.notna()].copy(); ea["did_all"] = ea.nx - ea.earlier
print(f"  S4 next trip minus all earlier trips tonight, same event: {R.fmt(R.game_bootstrap(ea, 'did_all'))}  n={len(ea)}; "
      f"all earlier trips alone {R.fmt(R.game_bootstrap(ea, 'earlier'))}")
pg = E[E.nx.notna() & E.prev_game.notna()].copy(); pg["did_g"] = pg.nx - pg.prev_game
print(f"  S5 previous-game placebo (whole game): {R.fmt(R.game_bootstrap(E, 'prev_game'))}  n={int(E.prev_game.notna().sum())}; "
      f"next trip minus previous game, same event {R.fmt(R.game_bootstrap(pg, 'did_g'))}  n={len(pg)}")

ok, parts = R.verdict(nx, pv)
if fallback: parts.pop("each season negative", None)   # one season: its estimate is the pooled estimate
ok = all(parts.values())
tag = f"FALLBACK (season {seasons[0]} alone; dropped {dropped}) " if fallback else ""
print(f"\nRESULT {tag}{'PASS' if ok else 'FAIL'}: estimate {nx['pooled']['est']:+.2f} [{nx['pooled']['lo']:+.2f}, "
      f"{nx['pooled']['hi']:+.2f}] (needs <= {R.PASS_EST:+.1f} and upper < 0); "
      + ("" if fallback else "seasons " + ", ".join(f"{s} {nx[s]['est']:+.2f}" for s in seasons) + " (each needs < 0); ")
      + f"placebo [{pv['pooled']['lo']:+.2f}, {pv['pooled']['hi']:+.2f}] (needs to cover 0)")
for k, v in parts.items(): print(f"  {k}: {'yes' if v else 'NO'}")
