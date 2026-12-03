"""Fetch one MLB regular season of game feeds from MLB's Stats API and keep a compact
per-pitch table (raw JSON is NOT kept; data/ is git-ignored).

Why: gives the lab a season no earlier study tuned on (2026), from the same feed BT's
ingest already reads. Polite by rule: one request per 3.5 s, BT's User-Agent, resumable.
Usage: python3 lib/fetch_statsapi_season.py 2026 [sportId]
"""
import gzip, json, os, sys, time, urllib.request
import pandas as pd

UA = "BaseballTheater (+https://baseball.theater/about)"
GAP = 3.5
season = int(sys.argv[1]); sport = int(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = os.path.join(os.path.dirname(__file__), "..", "data", f"statsapi_{sport}_{season}")
os.makedirs(OUT, exist_ok=True)
_last = [0.0]

def get(url):
    wait = GAP - (time.time() - _last[0])
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read(); _last[0] = time.time()
                if r.headers.get("Content-Encoding") == "gzip": raw = gzip.decompress(raw)
                return json.loads(raw), len(raw)
        except Exception as e:  # back off, never hammer
            _last[0] = time.time(); time.sleep(20 * (attempt + 1)); err = e
    raise err

def rows_from_feed(pk, feed):
    gd = feed["gameData"]; date = gd["datetime"].get("officialDate")
    out = []
    for play in feed["liveData"]["plays"]["allPlays"]:
        res, ab, mu = play.get("result", {}), play.get("about", {}), play.get("matchup", {})
        if not ab.get("isComplete"): continue
        base = dict(game_pk=pk, game_date=date, venue=gd["venue"]["id"], at_bat=ab.get("atBatIndex"),
                    inning=ab.get("inning"), top=ab.get("isTopInning"), batter=mu.get("batter", {}).get("id"),
                    pitcher=mu.get("pitcher", {}).get("id"), stand=mu.get("batSide", {}).get("code"),
                    p_throws=mu.get("pitchHand", {}).get("code"), event=res.get("eventType"), rbi=res.get("rbi"),
                    on1=mu.get("postOnFirst", {}).get("id"), on2=mu.get("postOnSecond", {}).get("id"),
                    on3=mu.get("postOnThird", {}).get("id"), outs_end=play.get("count", {}).get("outs"),
                    ump=None)
        pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]
        if not pitches:
            out.append({**base, "pitch_n": 0, "last": True}); continue
        b = s = 0
        for i, e in enumerate(pitches):
            pdx, det, hd = e.get("pitchData", {}), e.get("details", {}), e.get("hitData", {})
            co, br = pdx.get("coordinates", {}), pdx.get("breaks", {})
            out.append({**base, "pitch_n": i + 1, "last": i == len(pitches) - 1, "balls": b, "strikes": s,
                        "pitch_type": det.get("type", {}).get("code"), "call": det.get("call", {}).get("code"),
                        "desc": det.get("description"), "in_play": det.get("isInPlay"),
                        "speed": pdx.get("startSpeed"), "px": co.get("pX"), "pz": co.get("pZ"),
                        "sz_top": pdx.get("strikeZoneTop"), "sz_bot": pdx.get("strikeZoneBottom"),
                        "ivb": br.get("breakVerticalInduced"), "hb": br.get("breakHorizontal"),
                        "spin": br.get("spinRate"), "ext": pdx.get("extension"), "zone": pdx.get("zone"),
                        "ls": hd.get("launchSpeed"), "la": hd.get("launchAngle"), "dist": hd.get("totalDistance"),
                        "traj": hd.get("trajectory"), "review": bool(e.get("reviewDetails"))})
            c = e.get("count", {}); b, s = c.get("balls", b), c.get("strikes", s)
    return out

sched, _ = get(f"https://statsapi.mlb.com/api/v1/schedule?sportId={sport}&season={season}&gameType=R")
pks = sorted({g["gamePk"] for d in sched["dates"] for g in d["games"]
              if g["status"].get("codedGameState") == "F"})
print(len(pks), "final games", flush=True)
log = open(os.path.join(OUT, "fetch.log"), "a"); nbytes = 0; t0 = time.time(); n = 0
for pk in pks:
    dest = os.path.join(OUT, f"{pk}.parquet")
    if os.path.exists(dest): continue
    try:
        feed, size = get(f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live")
        rows = rows_from_feed(pk, feed)
        pd.DataFrame(rows).to_parquet(dest + ".tmp"); os.replace(dest + ".tmp", dest)
        nbytes += size; n += 1
        if n % 50 == 0:
            print(n, "games", round(nbytes / n / 1e3), "KB/game raw", round((time.time() - t0) / n, 2), "s/game", flush=True)
        log.write(f"{pk} {size} {len(rows)}\n"); log.flush()
    except Exception as e:
        log.write(f"{pk} ERROR {e!r}\n"); log.flush()
print("done", n, flush=True)
