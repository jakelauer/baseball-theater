"""One polite request: PCA (MLBAM 691718) 2026 regular-season pitches as batter, from Savant's public CSV export. Raw to scratch."""
import urllib.request, pathlib
UA = "BaseballTheater (+https://baseball.theater/about)"
url = "https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfGT=R%7C&hfSea=2026%7C&player_type=batter&batters_lookup%5B%5D=691718&type=details"
req = urllib.request.Request(url, headers={"User-Agent": UA})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        b = r.read(); print("status", r.status, len(b))
except Exception as e:
    print("ERR", repr(e)); raise SystemExit
(pathlib.Path(__file__).parent / "scratch" / "pca_2026.csv").write_bytes(b)
print(b[:300])
