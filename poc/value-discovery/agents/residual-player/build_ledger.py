"""Step 1: one row per plate appearance (1998-2025) with the count ledger split further.

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/build_ledger.py

PA value (context-neutral linear weight lw = season mean run-expectancy change of the event class,
as in count-ledger) splits exactly:
    lw - V(0-0) = battle + last
    battle = V(count before last pitch) - V(0-0)          (count-ledger's count values, reused)
    last   = lw - V(count before last pitch)
    last   = last_nb (strikeout / walk / HBP / homer PAs only)
           + last_type (balls in play: league value of the batted-ball type minus V(count))
           + last_res (balls in play: result minus the league value of the type; fielders, park, luck)
Count before the last pitch is Retrosheet's balls/strikes fields (count-ledger checked they equal the
rebuilt count in 99.99% of PAs). Intentional walks and PAs without a usable pitch string are dropped.
Writes scratch/pa.parquet.
"""
from pathlib import Path
import zipfile
import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
LAB = Path("poc/value-discovery/agents")
HERE = LAB / "residual-player"
CV = pd.read_csv(LAB / "count-ledger/results/count_values.csv")
NB = {"K", "BB", "HBP", "HR", "XI"}

out = []
for y in range(1998, 2026):
	ev = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=[
		"gid", "date", "site", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bathand", "pithand",
		"pa", "ev0", "bbt", "dre", "f2", "f3", "outs_pre", "s_pre"])
	with zipfile.ZipFile(WARDATA / "retrosheet" / f"{y}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			raw = pd.read_csv(f, usecols=["gid", "pitches", "balls", "strikes", "gametype"], low_memory=False, encoding="latin-1")
	raw = raw[raw.gametype == "regular"].reset_index(drop=True)
	assert len(raw) == len(ev) and (raw.gid.values == ev.gid.values).all()
	ev["rb"] = pd.to_numeric(raw.balls, errors="coerce").values
	ev["rs"] = pd.to_numeric(raw.strikes, errors="coerce").values
	ps = raw.pitches.astype("string")
	ev["okp"] = (ps.notna() & (ps.str.len() > 0) & ~ps.str.contains("U", regex=False).fillna(True)).values
	pa = ev[ev.pa == 1].copy()
	pa["lw"] = pa.groupby("ev0").dre.transform("mean")
	# next batter of the same team in the same game = the man on deck
	pa["ondeck"] = pa.groupby(["gid", "batteam"]).batter.shift(-1)
	pa = pa[(pa.ev0 != "IBB") & pa.okp & pa.rb.between(0, 3) & pa.rs.between(0, 2)].copy()
	cv = CV[CV.season == y].set_index(["balls", "strikes"]).V
	v00 = cv.loc[(0, 0)]
	vc = cv.reindex(pd.MultiIndex.from_arrays([pa.rb.astype(int), pa.rs.astype(int)])).to_numpy()
	pa["battle"] = vc - v00
	pa["last"] = pa.lw - vc
	nb = pa.ev0.isin(NB).to_numpy()
	pa["isbip"] = ~nb
	bt = pa.bbt.where(pa.bbt.isin(["G", "F", "L", "B"]), "O")
	pa["bt"] = bt
	lwt = pa[~nb].groupby("bt").lw.mean()
	t = bt.map(lwt).to_numpy()
	pa["last_nb"] = np.where(nb, pa["last"], 0.0)
	pa["last_type"] = np.where(nb, 0.0, t - vc)
	pa["last_res"] = np.where(nb, 0.0, pa.lw - t)
	d = pa.last_nb + pa.last_type + pa.last_res - pa["last"]
	assert d.abs().max() < 1e-9
	pa["season"] = y
	keep = ["season", "gid", "date", "site", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "ondeck", "lp", "bathand",
			"pithand", "ev0", "bt", "f2", "f3", "outs_pre", "s_pre", "lw", "battle", "last", "last_nb", "last_type", "last_res", "isbip", "rb", "rs"]
	pa = pa[keep]
	print(y, len(pa), flush=True)
	out.append(pa)
d = pd.concat(out, ignore_index=True)
for c in ["gid", "site", "batteam", "pitteam", "batter", "pitcher", "ondeck", "bathand", "pithand", "ev0", "bt", "f2", "f3", "top_bot"]:
	d[c] = d[c].astype("category")
d["rb"] = d.rb.astype("int8"); d["rs"] = d.rs.astype("int8")
d.to_parquet(HERE / "scratch/pa.parquet", index=False)
print("rows", len(d))
