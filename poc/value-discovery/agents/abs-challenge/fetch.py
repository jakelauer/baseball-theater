"""Polite fetcher for the abs-challenge agent. One request per 3.5 s across ALL invocations
(lock on a timestamp file), fixed User-Agent, every request logged to scratch/requests.log.
Usage: python3 fetch.py <url> <outfile-relative-to-scratch/raw>   (skips if the file exists)
Import: from fetch import get
"""
import sys, time, pathlib, urllib.request, urllib.error, fcntl
UA = "BaseballTheater (+https://baseball.theater/about)"
HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "scratch" / "raw"; RAW.mkdir(parents=True, exist_ok=True)
STAMP = HERE / "scratch" / "last_request"; LOG = HERE / "scratch" / "requests.log"

def get(url, name, timeout=120):
    """Fetch url into scratch/raw/name (cached). Returns (path, status). Never retries a 4xx."""
    f = RAW / name
    if f.exists(): return f, "cached"
    with open(str(STAMP) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        last = float(STAMP.read_text()) if STAMP.exists() else 0
        wait = 3.5 - (time.time() - last)
        if wait > 0: time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read(); status = r.status
        except urllib.error.HTTPError as e:
            body = None; status = e.code
        except Exception as e:
            body = None; status = "ERR " + repr(e)[:80]
        STAMP.write_text(str(time.time()))
        with open(LOG, "a") as lg: lg.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{status}\t{len(body) if body else 0}\t{url}\n")
    if body is not None and status == 200:
        f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(body)
        return f, status
    return None, status

if __name__ == "__main__":
    p, s = get(sys.argv[1], sys.argv[2]); print(s, p, p.stat().st_size if p else "")
