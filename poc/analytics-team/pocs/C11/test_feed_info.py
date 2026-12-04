"""Test zone.feed_info on the three 2024 sample feeds only (round2/scratch/data/feeds; never a 2026 file).
Run from the worktree root: python3 poc/analytics-team/pocs/C11/test_feed_info.py"""
import gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, pyarrow.parquet as pq
import zone

D = f"{zone.ROOT}/poc-analytics-team/poc/analytics-team/round2/scratch/data/feeds"
ok = True
for pk in (745083, 746870, 752239):
    info = zone.feed_info(f"{D}/{pk}.json.gz")
    f = json.load(gzip.open(f"{D}/{pk}.json.gz"))
    season = int(f["gameData"]["game"]["season"])
    sav = pq.read_table(f"{zone.PITCH}/{season}.parquet", columns=["game_pk", "at_bat_number", "pitch_number"], filters=[("game_pk", "=", pk)]).to_pandas() if season <= 2025 else pd.DataFrame()
    # keys: rebuild every pitch's (at_bat, pitch_n) the way feed_info does and compare with Savant's numbering
    keys = [(p["about"]["atBatIndex"], i + 1) for p in f["liveData"]["plays"]["allPlays"] for i, e in enumerate([e for e in p["playEvents"] if e.get("isPitch")])]
    sk = set(zip(sav.at_bat_number - 1, sav.pitch_number)) if len(sav) else set()
    print(pk, season, f["gameData"].get("game", {}).get("type"), "plate ump", info["ump"], "reviews", info["reviews"],
          "pitches", len(keys), "savant", len(sav), "keys equal", set(keys) == sk if len(sav) else "n/a")
    ok &= info["ump"] is not None
    # injected overturn on the first called strike: must come back with the right key and ot = 1
    for p in f["liveData"]["plays"]["allPlays"]:
        ps = [e for e in p["playEvents"] if e.get("isPitch")]
        hit = [i for i, e in enumerate(ps) if e["details"].get("call", {}).get("code") == "C"]
        if hit:
            ps[hit[0]]["reviewDetails"] = {"isOverturned": True, "reviewType": "MJ", "challengeTeamId": 1}
            want = (p["about"]["atBatIndex"], hit[0] + 1)
            break
    tmp = f"{zone.SCRATCH}/test_inject_{pk}.json.gz"
    os.makedirs(zone.SCRATCH, exist_ok=True)
    with gzip.open(tmp, "wt") as fh:
        json.dump(f, fh)
    inj = zone.feed_info(tmp)
    os.remove(tmp)
    got = [(r["at_bat"], r["pitch_n"], r["ot"], r["rtype"], r["call"]) for r in inj["reviews"]]
    print("   injected", want, "->", got)
    ok &= (*want, 1, "MJ", "C") in got
print("FEED TEST", "OK" if ok else "FAILED")
