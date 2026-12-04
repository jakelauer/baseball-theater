"""Keep every MLB Stats API game feed of one season whole, gzipped, one file per game.

Why: the first-pass extract (poc/analytics/lib/fetch_statsapi_season.py) kept about 40 pitch
columns and dropped the rest. Those dropped fields include the nine-number pitch path, hit
coordinates, non-pitch events (timeouts, mound visits, pickoffs, substitutions), challenge
detail, fielders, umpires and weather. Round 2 (round2/data.md) found that several leads need
them. The owner asked to "maximize how much data we have". So this keeps the raw feed, and
extracts are built from it later.

Polite by rule: one request per 3.5 s, BT's User-Agent, back-off on errors, resumable. The
output folder sits under poc/analytics/data/, which is git-ignored, so raw third-party data is
never committed. Writing these files is not reading outcomes: the 2026 lock is about analysis,
and nothing here inspects plays.

Usage: python3 poc/analytics-team/lib/fetch_raw_feeds.py 2026 [sportId]
"""
import gzip, json, os, sys, time, urllib.request

UA = "BaseballTheater (+https://baseball.theater/about)"
GAP = 3.5
season = int(sys.argv[1]); sport = int(sys.argv[2]) if len(sys.argv) > 2 else 1
OUT = f"/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/statsapi_raw_{sport}_{season}"
os.makedirs(OUT, exist_ok=True)
_last = [0.0]


def get(url):
    """Fetch one URL at the polite rate and return its raw bytes (decompressed)."""
    wait = GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    err = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read(); _last[0] = time.time()
                return gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw
        except Exception as e:  # back off, never hammer
            _last[0] = time.time(); time.sleep(20 * (attempt + 1)); err = e
    raise err


sched = json.loads(get(f"https://statsapi.mlb.com/api/v1/schedule?sportId={sport}&season={season}&gameType=R"))
pks = sorted({g["gamePk"] for d in sched["dates"] for g in d["games"] if g["status"].get("codedGameState") == "F"})
print(len(pks), "final games", flush=True)
done = 0
for i, pk in enumerate(pks):
    dest = os.path.join(OUT, f"{pk}.json.gz")
    if os.path.exists(dest):
        continue
    try:
        raw = get(f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live")
        with gzip.open(dest + ".tmp", "wb") as f:
            f.write(raw)
        os.replace(dest + ".tmp", dest); done += 1
        if done % 100 == 0:
            print(f"{done} fetched ({i + 1}/{len(pks)})", flush=True)
    except Exception as e:
        print("FAILED", pk, repr(e), flush=True)
open(os.path.join(OUT, "DONE"), "w").write(f"{len(pks)} games\n")
print("done", flush=True)
