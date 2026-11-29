"""Polite fetch helper for the deep-dive prototype.

Every request identifies itself as BaseballTheater and is appended to a request log in
scratch (never the repo, because a sporty-clips address would reveal the Savant key).
Usage: python3 fetch.py <url> <out-file> [label]
"""
import json, sys, time, urllib.request, urllib.parse, os

UA = "BaseballTheater (+https://baseball.theater/about)"
LOG = os.environ.get("DD_REQUEST_LOG", "/tmp/dd-requests.jsonl")


def fetch(url, out, label="", method="GET"):
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method=method)
    host = urllib.parse.urlparse(url).netloc
    t0 = time.time()
    status, size = None, 0
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            status = r.status
            if method == "GET":
                with open(out, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        size += len(b)
            else:
                size = int(r.headers.get("content-length") or 0)
    except urllib.error.HTTPError as e:
        status = e.code
    except Exception as e:  # network policy blocks land here
        status = f"ERR {type(e).__name__}: {e}"
    # A sporty-clips path is derived from the key, so it is never logged.
    path = "<built clip name>" if "sporty-clips" in host else urllib.parse.urlparse(url).path[:120]
    with open(LOG, "a") as f:
        f.write(json.dumps({"t": time.strftime("%H:%M:%S"), "host": host, "path": path, "method": method, "status": status, "bytes": size, "label": label, "s": round(time.time() - t0, 1)}) + "\n")
    return status, size


if __name__ == "__main__":
    print(fetch(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
