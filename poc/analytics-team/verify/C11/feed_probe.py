"""C11 attack: raw-feed parsing on the three 2024 sample feeds only (never 2026).
Run from the worktree root: taskset -c 0 python3 poc/analytics-team/verify/C11/feed_probe.py"""
import gzip, json, os, sys
sys.path.insert(0, "poc/analytics-team/pocs/C11")
import pandas as pd
import zone

D = "poc/analytics-team/round2/scratch/data/feeds"
reg = zone.register_umps()
for pk in (745083, 746870, 752239):
    f = json.load(gzip.open(f"{D}/{pk}.json.gz"))
    gd = f["gameData"]
    print("=" * 20, pk, gd["game"]["season"], gd["game"].get("type"), gd["teams"]["home"].get("abbreviation"), gd["datetime"].get("officialDate"))
    offs = f["liveData"]["boxscore"].get("officials", [])
    print("officials:", [(o.get("officialType"), o["official"].get("id"), o["official"].get("fullName")) for o in offs])
    # every place reviewDetails appears: play level, pitch events, non-pitch events
    for play in f["liveData"]["plays"]["allPlays"]:
        ab = play["about"]["atBatIndex"]
        if play.get("reviewDetails"):
            print(" PLAY-level reviewDetails ab", ab, play["result"].get("event"), play["reviewDetails"])
        pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]
        for e in play.get("playEvents", []):
            rd = e.get("reviewDetails")
            if not rd:
                continue
            n = pitches.index(e) + 1 if e in pitches else None
            print(f" event ab {ab} isPitch {e.get('isPitch')} pitch_n {n} type {e.get('type')} call {e['details'].get('call', {}).get('code')} "
                  f"desc {e['details'].get('description')!r} count_after {e.get('count')} rd {rd}")
            if n:   # show neighbours to see whether the count follows the final or the original call
                for k in range(max(0, n - 2), min(len(pitches), n + 1)):
                    q = pitches[k]
                    print(f"    pitch {k + 1}: call {q['details'].get('call', {}).get('code')} desc {q['details'].get('description')!r} count_after {q.get('count')}"
                          f" pX {q.get('pitchData', {}).get('coordinates', {}).get('pX')} pZ {q.get('pitchData', {}).get('coordinates', {}).get('pZ')}"
                          f" szT {q.get('pitchData', {}).get('strikeZoneTop')} szB {q.get('pitchData', {}).get('strikeZoneBottom')}")
    info = zone.feed_info(f"{D}/{pk}.json.gz")
    print("feed_info ump:", info["ump"], "reviews:", info["reviews"])
    if gd["game"].get("type") == "R" and int(gd["game"]["season"]) <= 2025:
        season = int(gd["game"]["season"])
        rg = zone.retro_games(season, reg)
        date = pd.Timestamp(gd["datetime"]["officialDate"])
        cand = rg[rg.date == date]
        print("retrosheet+chadwick umps that date:", sorted(cand.ump.dropna().astype(int).tolist())[:40])
        print("feed plate ump in that list:", info["ump"] in set(cand.ump.dropna().astype(int)))
