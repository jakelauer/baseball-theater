"""Test the raw-feed path (zone.feed_info, reconcile_feeds, flip_from_feeds) on the three 2024 sample feeds ONLY
(round2/scratch/data/feeds; never a 2026 file). Cases follow the build adversary's verify/C11/fix_feed_info.py.
Run from the worktree root: python3 poc/analytics-team/pocs/C11/test_feed_info.py"""
import copy
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

import zone  # noqa: E402

D = f"{zone.ROOT}/poc-analytics-team/poc/analytics-team/round2/scratch/data/feeds"
os.makedirs(zone.SCRATCH, exist_ok=True)


def parse(f):
    tmp = f"{zone.SCRATCH}/test_feed.json.gz"
    with gzip.open(tmp, "wt") as fh:
        json.dump(f, fh)
    info = zone.feed_info(tmp)
    os.remove(tmp)
    return info


def extract_like(f, pk):
    """The pitch rows the extract would hold (keys, final call, pitch-level review flag), as lib/fetch_statsapi_season.py writes them."""
    rows = []
    for p in f["liveData"]["plays"]["allPlays"]:
        for i, e in enumerate([e for e in p["playEvents"] if e.get("isPitch")]):
            rows.append({"game_pk": pk, "at_bat": p["about"]["atBatIndex"], "pitch_n": i + 1, "call": e["details"].get("call", {}).get("code"),
                         "review": bool(e.get("reviewDetails"))})
    return pd.DataFrame(rows)


def takes(s):
    t = s[s.call.isin(zone.TAKE_API.keys())].copy()
    t["y_final"] = t.call.map(zone.TAKE_API)
    return t


ok = True
for pk in (745083, 746870, 752239):
    f = json.load(gzip.open(f"{D}/{pk}.json.gz"))
    info = zone.feed_info(f"{D}/{pk}.json.gz")
    s = extract_like(f, pk)
    season = int(f["gameData"]["game"]["season"])
    sav = pq.read_table(f"{zone.PITCH}/{season}.parquet", columns=["game_pk", "at_bat_number", "pitch_number"], filters=[("game_pk", "=", pk)]).to_pandas()
    keys_equal = (set(zip(s.at_bat, s.pitch_n)) == set(zip(sav.at_bat_number - 1, sav.pitch_number))) if len(sav) else "n/a (Triple-A)"
    rec = zone.reconcile_feeds({pk: info}, s)
    print(pk, "plate ump", info["ump"], "| reviews", [(r["at_bat"], r["pitch_n"], r["ot"], r["rtype"], r["level"]) for r in info["reviews"]],
          "| keys equal Savant", keys_equal, "| reconcile", {k: rec[k] for k in ("feed_games_with_abs_summary", "rec_share", "call_share", "mj_present")})
    ok &= info["ump"] is not None
    if pk == 752239:   # real Triple-A ABS game: 3 challenges in absChallenges, one of them stored on the play (atBatIndex 10)
        ok &= rec["rec_share"] == 1.0 and rec["call_share"] == 1.0
        ok &= any(r["level"] == "play" and r["at_bat"] == 10 and r["pitch_n"] == 5 for r in info["reviews"])
        g = copy.deepcopy(f)
        pl = next(p for p in g["liveData"]["plays"]["allPlays"] if p["about"]["atBatIndex"] == 10)
        pl["reviewDetails"]["isOverturned"] = True
        gi = parse(g)
        tk, d = zone.flip_from_feeds(takes(extract_like(g, pk)), {pk: gi})
        row = tk[(tk.at_bat == 10) & (tk.pitch_n == 5)]
        print("   injected play-level overturn (extract review flag False):", row[["call", "review", "y_final", "y", "known"]].to_dict("records"), d)
        ok &= len(row) == 1 and bool(row.known.iat[0]) and int(row.y.iat[0]) == 1 - int(row.y_final.iat[0]) and not bool(row.review.iat[0])
    # injected: a non-ABS review overturned on the first ball -> unknown, never flipped
    g = copy.deepcopy(f)
    for p in g["liveData"]["plays"]["allPlays"]:
        ps = [e for e in p["playEvents"] if e.get("isPitch")]
        hit = [i for i, e in enumerate(ps) if e["details"].get("call", {}).get("code") == "B" and not e.get("reviewDetails")]
        if hit:
            ps[hit[0]]["reviewDetails"] = {"isOverturned": True, "reviewType": "MH", "challengeTeamId": 1}
            want = (p["about"]["atBatIndex"], hit[0] + 1)
            break
    gi = parse(g)
    tk, d = zone.flip_from_feeds(takes(extract_like(g, pk)), {pk: gi})
    row = tk[(tk.at_bat == want[0]) & (tk.pitch_n == want[1])]
    print("   injected non-ABS overturn on a ball", want, "->", row[["y_final", "y", "known"]].to_dict("records"), d["overturned_take_reviews_by_type"])
    ok &= (not bool(row.known.iat[0])) and int(row.y.iat[0]) == int(row.y_final.iat[0])
    # injected: a pitch-level ABS overturn on the first called strike -> flipped back to a ball
    g = copy.deepcopy(f)
    for p in g["liveData"]["plays"]["allPlays"]:
        ps = [e for e in p["playEvents"] if e.get("isPitch")]
        hit = [i for i, e in enumerate(ps) if e["details"].get("call", {}).get("code") == "C" and not e.get("reviewDetails")]
        if hit:
            ps[hit[0]]["reviewDetails"] = {"isOverturned": True, "reviewType": "MJ", "challengeTeamId": 1}
            want = (p["about"]["atBatIndex"], hit[0] + 1)
            break
    tk, d = zone.flip_from_feeds(takes(extract_like(g, pk)), {pk: parse(g)})
    row = tk[(tk.at_bat == want[0]) & (tk.pitch_n == want[1])]
    print("   injected pitch-level MJ overturn on a called strike", want, "->", row[["y_final", "y", "known"]].to_dict("records"))
    ok &= bool(row.known.iat[0]) and int(row.y.iat[0]) == 0
print("FEED TEST", "OK" if ok else "FAILED")
