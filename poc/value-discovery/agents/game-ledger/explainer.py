"""I18: 'why this play matters' text from the play-level ledger, for the pivotal play of three 2025 games."""
import zipfile
import numpy as np
import pandas as pd
from common import *
from ledger import expectation_tables, fit_k, split_year
e_ev, e_bip = expectation_tables(YEARS)
k = fit_k(YEARS, e_ev)
L, _ = split_year(2025, e_ev, e_bip, k)
d = load_year(2025, ["gid", "inning", "top_bot", "batteam", "batter", "pitcher", "ev", "dwe", "outs_pre", "s_pre"]).reset_index(drop=True)
z = zipfile.ZipFile(WARDATA / "retrosheet/allplayers.zip")
ap = pd.read_csv(z.open("allplayers.csv"), usecols=["id", "last", "first", "season"])
ap = ap[ap.season == 2025].drop_duplicates("id").set_index("id")
nm = lambda i: (ap.loc[i, "first"][:1] + ". " + ap.loc[i, "last"]) if i in ap.index else str(i)
out = []
for gid in ["ATL202506050", "NYN202505230", "SFN202506070"]:
    x = d[d.gid == gid]
    i = x.dwe.abs().idxmax()
    e = d.loc[i]
    p = L[L.i == i].groupby(["role", "player"]).we.sum().reset_index()
    p = p[p.we.abs() > 0.005].sort_values("we", ascending=False)
    txt = f"{gid}: {'top' if e.top_bot == 0 else 'bottom'} {e.inning}, {nm(e.batter)} vs {nm(e.pitcher)}, `{e.ev}`, {e.batteam} win chance {e.dwe * 100:+.1f} points. Credit: " + "; ".join(f"{nm(r.player)} ({r.role}) {r.we * 100:+.1f}" for r in p.itertuples())
    chk = L[L.i == i].we.sum()
    out.append(txt + f"  [play-level offence credit minus defence credit check: sum of all rows = {chk:+.6f} (offence +dwe, defence -dwe cancels)]")
open(OUT / "explainer_examples.md", "w").write("\n\n".join(out))
print("\n\n".join(out))
