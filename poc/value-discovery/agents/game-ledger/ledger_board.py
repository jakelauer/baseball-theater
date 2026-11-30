"""2025 leaderboard of the ledger: raw, and centred by role x home/away (removes the win model's missing home-field edge). Also season-sum identity."""
import zipfile
import numpy as np
import pandas as pd
from common import *
L = pd.read_parquet(SCR / "ledger_2025.parquet")
L["home"] = (L.team == L.gid.str[:3])
z = zipfile.ZipFile(WARDATA / "retrosheet/allplayers.zip")
ap = pd.read_csv(z.open("allplayers.csv"), usecols=["id", "last", "first", "season"])
ap = ap[ap.season == 2025].drop_duplicates("id").set_index("id")
name = lambda i: (ap.loc[i, "first"][:1] + ". " + ap.loc[i, "last"]) if i in ap.index else i
print("league mean credit per row by role and side (the home-field gap):")
print(L.groupby(["role", "home"]).we.agg(["mean", "sum", "count"]).round(5))
L["we_c"] = L.we - L.groupby(["role", "home"]).we.transform("mean")
raw = L.groupby("player").we.sum()
cen = L.groupby("player").we_c.sum()
n = L.groupby("player").size()
b = pd.DataFrame({"raw": raw, "centred": cen, "rows": n})
b = b[b.rows >= 800]  # roughly regulars (players with many plays involved)
b["name"] = b.index.map(name)
top, bot = b.sort_values("centred", ascending=False).head(10), b.sort_values("centred").head(10)
out = pd.concat([top, bot])[["name", "centred", "raw", "rows"]].round(2)
out.to_csv(OUT / "leaderboard_ledger_2025.csv", index=False)
print(out.to_string())
# role mix of the best (where does the credit come from)
for p in top.index[:3]:
    print(name(p), L[L.player == p].groupby("role").we_c.sum().round(2).to_dict())
