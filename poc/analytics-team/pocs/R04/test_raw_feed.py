"""Check raw_feed.py against Savant on the 2024 sample feeds (round2/scratch/data/feeds/). Development data only.

Game 752239 is a Triple-A game (Toledo), so Savant has no rows for it; only 745083 and 746870 are compared. The
parser must reproduce exactly, pitch for pitch: batter, pitcher, side, pitch type, count, the pitch result class (swing
or not), the play event, and on the in-play pitch the launch speed, angle and hit coordinates.

Two fields are NOT identical, and the test bounds and reports them instead (found 2026-12-04 on these feeds):
- distance: Stats API `totalDistance` equals Savant `hit_distance_sc` on every home run, but is 0 to 4 ft LONGER on
  other balls in play. The test requires home runs to match exactly and every other ball to be within -2..+5 ft (one popup is -1), and
  prints the mean offset on fly outs. Development measures what a +2 ft offset on outs does (develop.py, variant V9).
- zone: the feed's `pitchData.zone` is a different computation from Savant's `zone` (about 9% of pitches land in a
  neighbouring cell). R04's residual is built within each season from that season's own zones, so this changes the
  baseline's sharpness, not the home-run minus out contrast. The test requires at least 85% agreement and reports it.

Run: python3 poc/analytics-team/pocs/R04/test_raw_feed.py      (prints a table and exits non-zero on a failure)
"""
import gzip, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import raw_feed as RF  # noqa: E402
import r04  # noqa: E402

FEEDS = os.path.join(HERE, "..", "..", "round2", "scratch", "data", "feeds")
SAMPLE = os.path.join(HERE, "scratch", "savant_sample_2024.parquet")   # Savant 2024 rows of the sample games
SAV = r04.SAVANT + "2024.parquet"


def savant_rows(pks):
    if not os.path.exists(SAMPLE):
        import pyarrow.parquet as pq
        cols = ["game_pk", "at_bat_number", "pitch_number", "batter", "pitcher", "stand", "pitch_type", "description",
                "events", "balls", "strikes", "zone", "plate_x", "plate_z", "launch_speed", "launch_angle",
                "hit_distance_sc", "hc_x", "hc_y"]
        pq.read_table(SAV, columns=cols, filters=[("game_pk", "in", list(pks))]).to_pandas().to_parquet(SAMPLE)
    return pd.read_parquet(SAMPLE)


def main():
    fails = []
    raw = {}
    for f in sorted(os.listdir(FEEDS)):
        with gzip.open(os.path.join(FEEDS, f), "rt") as fh: feed = json.load(fh)
        raw[int(f.split(".")[0])] = (feed["gameData"]["game"]["type"], feed["gameData"]["venue"]["name"],
                                     RF.frame_from_rows(RF.rows_from_raw_feed(feed)))
    s = savant_rows(raw)
    for pk, (gt, venue, d) in raw.items():
        sv = s[s.game_pk == pk]
        print(f"game {pk} ({venue}, type {gt}): raw pitches {len(d)}, Savant pitches {len(sv)}")
        if len(sv) == 0:
            print("  not in Savant (not an MLB game); parser ran without error"); continue
        m = d.merge(sv, on=["game_pk", "at_bat_number", "pitch_number"], how="outer", suffixes=("_r", "_s"), indicator=True)
        both = m[m._merge == "both"]
        print(f"  matched on (at_bat_number, pitch_number): {len(both)} of raw {len(d)} / Savant {len(sv)}")
        if len(both) != len(sv) or len(both) != len(d): fails.append(f"{pk}: row match")
        hard = {
            "batter": (both.batter_r == both.batter_s),
            "pitcher": (both.pitcher_r == both.pitcher_s),
            "stand": (both.stand_r == both.stand_s),
            "pitch_type": (both.pitch_type_r.fillna("") == both.pitch_type_s.fillna("")),
            "balls": (both.balls_r == both.balls_s), "strikes": (both.strikes_r == both.strikes_s),
            "swing (class)": (r04.swing_from_call(both.call) == r04.swing_from_description(both.description)),
            "event on last pitch": (both.events_r.fillna("") == both.events_s.fillna("")),
        }
        ip = both[both.description == "hit_into_play"]
        for c in ("launch_speed", "launch_angle", "hc_x", "hc_y"):
            a, b = ip[c + "_r"].astype(float), ip[c + "_s"].astype(float)
            hard[f"{c} (in play, |diff|<=0.05)"] = ((a - b).abs() <= 0.05) | (a.isna() & b.isna())
        hard["plate_x (|diff|<=0.01 ft)"] = ((both.plate_x_r - both.plate_x_s).abs() <= 0.01) | both.plate_x_s.isna()
        dd = ip.hit_distance_sc_r.astype(float) - ip.hit_distance_sc_s.astype(float)
        hr = ip.events_s == "home_run"
        hard["distance, home runs exact"] = (dd[hr].abs() <= 0.05)
        hard["distance, others within -2..+5 ft"] = dd[~hr].between(-2.05, 5.05)
        hard["zone agreement >= 85% (one row)"] = pd.Series([(both.zone_r.fillna(-1) == both.zone_s.fillna(-1)).mean() >= 0.85])
        fo = ip[ip.events_s.isin(["field_out", "sac_fly"]) & ip.hit_distance_sc_s.between(300, 450)]
        print(f"    distance offset (feed - Savant): home runs mean {dd[hr].mean():+.2f} ft (n={int(hr.sum())}); fly outs 300-450 ft "
              f"mean {(fo.hit_distance_sc_r - fo.hit_distance_sc_s).mean():+.2f} ft (n={len(fo)}); all other balls mean {dd[~hr].mean():+.2f}")
        print(f"    zone agreement {(both.zone_r.fillna(-1) == both.zone_s.fillna(-1)).mean():.3f}")
        for k, ok in hard.items():
            n = len(ok); bad = int((~ok).sum())
            print(f"    {k:32s} agree {n - bad}/{n}")
            if bad: fails.append(f"{pk}: {k} ({bad} differ)")
        fo = ip[ip.events_s.isin(["field_out", "sac_fly", "home_run"]) & (ip.launch_angle_s >= 20)]
        print(f"    fly balls (angle >= 20) in play: {len(fo)}; distance filled raw {fo.hit_distance_sc_r.notna().sum()}, "
              f"Savant {fo.hit_distance_sc_s.notna().sum()}; coordinates filled raw {fo.hc_x_r.notna().sum()}")
    print("FAIL:\n  " + "\n  ".join(fails) if fails else "ALL CHECKS AGREE")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
