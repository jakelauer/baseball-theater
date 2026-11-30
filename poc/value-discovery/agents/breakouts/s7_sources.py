"""Step 7: compile what the readers recorded, check every quote against the saved page text, count cause families.
A quote that is not found word for word in the saved text of its page is blanked and the claim's solidity is lowered
to "medium" (the claim itself stays, as the reader's description). Claims whose page was never fetched are "weak-snippet".
Run from the worktree root:  python3 poc/value-discovery/agents/breakouts/s7_sources.py
"""
import glob, json, re, pathlib, unicodedata
import pandas as pd
from players import PLAYERS

HERE = pathlib.Path(__file__).resolve().parent
SCR, RES = HERE / "scratch", HERE / "results"


def norm(s: str) -> str:
	s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
	s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("—", "-").replace("–", "-")
	return re.sub(r"[^a-z0-9]+", " ", s).strip()


def url_key(u: str) -> str:
	return re.sub(r"^https?://(www\.)?", "", u.strip().lower()).rstrip("/")


pages = {}
for f in sorted(glob.glob(str(SCR / "fetch" / "pages" / "*.txt"))):
	t = open(f).read()
	pages.setdefault(url_key(t.split("\n", 1)[0]), "")
	pages[url_key(t.split("\n", 1)[0])] += norm(t)
rows = []
for f in sorted(glob.glob(str(SCR / "research" / "batch*.json"))):
	rows += json.load(open(f))
S = pd.DataFrame(rows).fillna("")
grp = {}
for n, kind, mode, season, g in PLAYERS:
	grp[norm(n).split()[-1] + str(season)] = ("gain" if g == "G" else "decline", "hitter" if kind == "bat" else "pitcher", n)
def lookup(r):
	last = [w for w in norm(r.player).split() if w not in ("jr", "ii")][-1]
	return grp.get(last + str(r.season), ("?", "?", r.player))
S[["group", "role", "name"]] = S.apply(lambda r: pd.Series(lookup(r)), axis=1)
S["fetched"] = S.url.map(lambda u: url_key(u) in pages)
S["quote_ok"] = [bool(q) and url_key(u) in pages and norm(q) in pages[url_key(u)] for q, u in zip(S.quote, S.url)]
bad = S[(S.quote != "") & ~S.quote_ok]
print("claims", len(S), "players", S.name.nunique(), "| quotes", (S.quote != "").sum(), "verified", S.quote_ok.sum(), "| not verified:", len(bad), "| page not fetched:", (~S.fetched & (S.family != "none_found")).sum())
print(bad[["player", "quote", "url"]].to_string())
S.loc[(S.quote != "") & ~S.quote_ok, "solidity"] = S.loc[(S.quote != "") & ~S.quote_ok, "solidity"].replace({"strong": "medium"})
S.loc[~S.quote_ok, "quote"] = ""
S.loc[~S.fetched & (S.family != "none_found"), "solidity"] = "weak-snippet"
print("unknown group:", S[S.group == "?"].player.unique())
S.to_csv(RES / "sources.csv", index=False)
# family counts: number of PLAYERS for whom the family is claimed at least once
c = S[S.family != "none_found"].drop_duplicates(["name", "season", "family"])
tab = c.groupby(["role", "family", "group"]).size().unstack(fill_value=0)
strong = c[c.solidity == "strong"].groupby(["role", "family"]).size().rename("strong_any")
tab = tab.join(S[(S.solidity == "strong") & (S.family != "none_found")].drop_duplicates(["name", "season", "family"]).groupby(["role", "family"]).size().rename("players_with_strong_source")).fillna(0).astype(int)
tab.to_csv(RES / "family_counts.csv")
print(tab.to_string())
print(S.groupby("group").name.nunique(), S.solidity.value_counts().to_dict())
print(S[S.family == "none_found"].name.tolist())
