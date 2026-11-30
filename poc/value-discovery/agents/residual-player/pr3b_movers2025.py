"""P-R3b: the 2025 biggest v1 -> v2 movers among fielders: how much of each move does Statcast OAA confirm?

Run from the worktree root (after pr2c_oaa_gap.py logic; self-contained):
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr3b_movers2025.py

For position players in war-v2's top/bottom-10 2025 movers whose move is fielding runs: their v2 Statcast-
rule fielding credit (fielder play in full), the part predicted from OAA (0.73 x OAA runs, the pooled
2024-25 slope) and the part no physical record explains (credit - 0.73 x OAA). Catchers are listed apart:
their move is framing, which the zone model measures pitch by pitch. OAA values themselves are not written
out (third-party data); only our credit and the residual are.
"""
import glob
from pathlib import Path
import numpy as np
import pandas as pd

LAB = Path("poc/value-discovery/agents")
WAR = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = LAB / "residual-player"
mv = pd.read_csv(LAB / "war-v2/results/moved_2025_top_bottom10.csv")
reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
o = pd.read_csv(WAR / "savant" / "oaa_2025.csv", encoding="utf-8-sig")
o["player"] = o.player_id.map(reg)
oaa = o.groupby("player").fielding_runs_prevented.sum()
sc = pd.read_parquet(LAB / "war-v2/scratch/sc_fld_2025.parquet")
cred = sc[sc.pos >= 3].groupby("player").sc_fld.sum()
cat = pd.read_parquet(LAB / "war-v2/scratch/fr_cat_2025.parquet").groupby("player").fr_cat.sum()
t = mv[mv.d_fielding_runs.abs() > 5][["player", "name", "change", "d_fielding_runs", "end"]].copy()
t["credit_fld"] = t.player.map(cred)
t["oaa_predicted"] = 0.73 * t.player.map(oaa)
t["no_record_explains"] = t.credit_fld - t.oaa_predicted
t["framing_runs"] = t.player.map(cat)
t = t.drop(columns=["player"])
t.round(1).to_csv(HERE / "results/pr3_2025_movers_fielding.csv", index=False)
pd.set_option("display.width", 200)
print(t.round(1).to_string())
q = t[t.framing_runs.isna() & t.oaa_predicted.notna()]
print("position players: share of credit the OAA prediction accounts for (sum of |pred| / sum |credit|): %.2f; corr %.2f; n %d" % (
	np.abs(q.oaa_predicted).sum() / np.abs(q.credit_fld).sum(), np.corrcoef(q.credit_fld, q.oaa_predicted)[0, 1], len(q)))
