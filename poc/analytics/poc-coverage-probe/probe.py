"""How much tracked data does MLB's Stats API hold, by level and season? (Proposal P11, small version.)

For each level-season: one season-schedule request (game count), then two final games' feeds chosen at
random with a fixed seed; measure what share of pitches carry speed, location, spin, and what share of
balls in play carry exit velocity. About 45 requests, one per 3.5 s, BT's User-Agent. Nothing raw is kept.
Run AFTER the season fetch has finished (never two readers at once): python3 -I poc-coverage-probe/probe.py
"""
import gzip, json, os, random, time, urllib.request
UA = "BaseballTheater (+https://baseball.theater/about)"; GAP = 3.5; _last = [0.0]
def get(url):
    w = GAP - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read(); _last[0] = time.time()
            if r.headers.get("Content-Encoding") == "gzip": raw = gzip.decompress(raw)
            return json.loads(raw), len(raw)
    except Exception as e:
        _last[0] = time.time(); return None, repr(e)
LEVELS = {1: "MLB", 11: "Triple-A", 12: "Double-A", 13: "High-A", 14: "Single-A"}
PLAN = [(1, 2008), (1, 2012), (1, 2016), (1, 2021), (11, 2019), (11, 2022), (11, 2024), (11, 2026), (12, 2022), (12, 2026),
        (13, 2026), (14, 2022), (14, 2026)]
random.seed(20261203); rows = []
for sport, season in PLAN:
    sched, size = get(f"https://statsapi.mlb.com/api/v1/schedule?sportId={sport}&season={season}&gameType=R")
    if sched is None: rows.append(dict(level=LEVELS[sport], season=season, error=size)); continue
    pks = sorted({g["gamePk"] for d in sched.get("dates", []) for g in d["games"] if g["status"].get("codedGameState") == "F"})
    row = dict(level=LEVELS[sport], season=season, final_games=len(pks), sampled=0, pitches=0, speed=0, location=0, spin=0, in_play=0, exit_velocity=0, kb=[])
    for pk in random.sample(pks, min(2, len(pks))):
        feed, size = get(f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live")
        if feed is None: continue
        row["sampled"] += 1; row["kb"].append(round(size / 1e3))
        for play in feed["liveData"]["plays"]["allPlays"]:
            for e in play.get("playEvents", []):
                if not e.get("isPitch"): continue
                pd_, hd = e.get("pitchData", {}), e.get("hitData", {})
                row["pitches"] += 1; row["speed"] += pd_.get("startSpeed") is not None
                row["location"] += pd_.get("coordinates", {}).get("pX") is not None; row["spin"] += pd_.get("breaks", {}).get("spinRate") is not None
                if e.get("details", {}).get("isInPlay"): row["in_play"] += 1; row["exit_velocity"] += hd.get("launchSpeed") is not None
    for k in ("speed", "location", "spin"): row[k + "_share"] = round(row[k] / row["pitches"], 2) if row["pitches"] else None
    row["exit_velocity_share"] = round(row["exit_velocity"] / row["in_play"], 2) if row["in_play"] else None
    rows.append(row); print(row, flush=True)
json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "coverage.json"), "w"), indent=1)
