"""Adversarial re-check, stage 5: full-season's F5 (our replacement wins are shared by plate appearances, so good
teams and DH teams get more). Uses my own team table (recheck.py) and the prior study's per-stint rep_pos/rep_pit.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-fullseason/repshare.py
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import recheck as r  # noqa: E402
from league import is_al  # noqa: E402

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
ts, tg, mb, mp = r.team_table()
t, _b, _p = r.systems(ts)
t = r.targets(t, tg, mp)
rp = pd.read_parquet(WAR / "player_season.parquet", columns=["season", "team", "rep_pos", "rep_pit"]).groupby(["season", "team"]).sum()
t = t.join(rp, on=["season", "team"])
t["rep162"] = (t.rep_pos + t.rep_pit) * 162 / t.g
t["al"] = is_al(t.team, t.season)
t["rep_dev"] = t.rep162 - t.groupby("season").rep162.transform("mean")
t["P_flat"] = t.P_ours_seq_sa - t.rep_dev
m = ((t.season >= 2015) & (t.season != 2020)).to_numpy()
win_lg = t.real - t.groupby(["season", "al"]).real.transform("mean")
rep_lg = t.rep162 - t.groupby(["season", "al"]).rep162.transform("mean")
out = {"test: rmse vs neutral, as built / flat replacement share": [round(r.rmse((t.P_ours_seq_sa - t.T_neutral)[m]), 2), round(r.rmse((t.P_flat - t.T_neutral)[m]), 2)],
	"test: slope real wins on predicted, as built / flat": [round(float(np.polyfit(t.P_ours_seq_sa[m], t.real[m], 1)[0]), 3), round(float(np.polyfit(t.P_flat[m], t.real[m], 1)[0]), 3)],
	"all seasons no 2020: within-league corr of team replacement wins with real wins": round(float(np.corrcoef(rep_lg[t.season != 2020], win_lg[t.season != 2020])[0, 1]), 3),
	"1998-2012 AL minus NL team replacement wins per 162": round(float(t.rep162[(t.season <= 2012) & t.al].mean() - t.rep162[(t.season <= 2012) & ~t.al].mean()), 2)}
(HERE / "results" / "repshare.json").write_text(json.dumps(out, indent="\t") + "\n")
print(out)
