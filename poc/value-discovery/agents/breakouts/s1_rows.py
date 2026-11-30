"""Step 1: per player-game credited value from the lab's v2 (uniform non-tracking rule for every
season, so a rule change between seasons cannot create a fake shift), with dates and names.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s1_rows.py
Reads war-v2's rows (imported, never edited). Writes scratch/pg.parquet, scratch/names.parquet.
"""
import pathlib, sys, zipfile, glob
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
sys.path.insert(0, str(HERE.parent / "war-v2"))
import v2  # noqa: E402  (war-v2's library, reused as is)

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")

R = v2.Rows()
cfg = v2.v2cfg()  # v2 without the Statcast rule or framing: same rule in every season
t = v2.build(R, cfg, by=("season", "team", "player", "gid"))
t = t[["season", "team", "player", "gid", "pa", "bf", "outs", "sp_outs", "off", "pit", "fld", "posadj", "war"]]
g = pd.read_parquet(HERE.parent / "war-v2" / "scratch" / "games.parquet", columns=["gid", "date"])
t = t.merge(g, on="gid", how="left")
for c in ["pa", "bf", "outs", "sp_outs", "off", "pit", "fld", "posadj", "war"]:
	t[c] = t[c].astype("float32")
t.to_parquet(SCR / "pg.parquet", index=False)
print(len(t), t.season.min(), t.season.max())

z = zipfile.ZipFile(WAR / "retrosheet" / "biodata.zip")
bio = pd.read_csv(z.open("biofile0.csv"), low_memory=False)
print(list(bio.columns)[:12])
idc = [c for c in bio.columns if c.lower() in ("id", "playerid", "retroid")][0]
fn = [c for c in bio.columns if c.lower() in ("usename", "nickname", "first", "firstname")][0]
ln = [c for c in bio.columns if c.lower() in ("lastname", "last")][0]
bd = [c for c in bio.columns if "birth" in c.lower() and "date" in c.lower()]
names = pd.DataFrame({"player": bio[idc], "name": bio[fn].astype(str) + " " + bio[ln].astype(str)})
if bd:
	names["byear"] = pd.to_numeric(bio[bd[0]].astype(str).str[:4], errors="coerce")
reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], low_memory=False) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
reg = reg.dropna().rename(columns={"key_retro": "player", "key_mlbam": "mlbam"})
reg["mlbam"] = reg.mlbam.astype(int)
names = names.merge(reg.drop_duplicates("player"), on="player", how="left")
names.to_parquet(SCR / "names.parquet", index=False)
a = t.merge(names, on="player")
x = a[(a.name == "Jake Arrieta") & (a.season == 2015)]
print("Arrieta 2015 pit runs", x.pit.sum(), "outs", x.outs.sum())
