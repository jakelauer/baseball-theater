"""Pull the JSON blobs embedded in a saved Savant ABS page into a dict."""
import re, json, pathlib
RAW = pathlib.Path(__file__).resolve().parent / "scratch" / "raw"
def blobs(name):
    t = (RAW / name).read_text(errors="ignore")
    s = max(re.findall(r"<script[^>]*>(.*?)</script>", t, flags=re.S), key=len)
    out = {}; dec = json.JSONDecoder()
    for m in re.finditer(r"\n\s*(?:const|let|var)\s+(\w+)\s*=\s*(?=[\[{\"\d])", s):
        try: out[m.group(1)], _ = dec.raw_decode(s, m.end())
        except Exception: pass
    return out
if __name__ == "__main__":
    import sys
    for n in sys.argv[1:]:
        b = blobs(n); print("=====", n)
        for k, v in b.items():
            if isinstance(v, list):
                print(k, "list", len(v)); 
                if v: print("   ", json.dumps(v[0])[:1800])
            elif isinstance(v, dict):
                print(k, "dict", list(v.keys())[:30]); 
                for kk, vv in v.items():
                    if isinstance(vv, list) and vv: print("   ", kk, len(vv), json.dumps(vv[0])[:900])
                    else: print("   ", kk, json.dumps(vv)[:300])
            else: print(k, v)
