"""adv-warv2: independent re-derivation of war-v2's full-season, per-stint team grade.

Written without running war-v2's code. Inputs:
  - the prior study's stored per-player-stint table  $WARDATA/player_season.parquet  (raa_pos_seq, pit_seq,
    dp_raa, rep_pos, rep_pit, war_seq: schedule term OFF)
  - the prior's schedule term per player-game (war-v2's scratch rows_* `sched` column, which is the prior's
    adjust.schedule_terms output unchanged) -- summed per team here
  - my own season constants from the event files (runs per game, runs per half inning, half innings
    pitched beyond batted in home wins) and my own games/wins from gameinfo.zip
  - Baseball-Reference war_daily files, aggregated per (year, team, stint) by my own code and team map
  - target-principles' targets (N2x, N0, N2), the yardstick, imported (it is not the thing graded)

v1 team = .2942*162 + (kappa*(RAA_seq + sched)/rpw + rep_pos + rep_pit) * 162/G
v2 team = 81 + (162/G) * (RAA_seq - dp_raa + sched) / (rpw + r_hi*b)
   (v2's credit moves b1/c1/d1 cannot change a team total; its replacement hands every team-game
    1000/4860, so replacement + .2942 team = .5 exactly.)

Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-warv2/team_regrade.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
KAPPA = 0.9299  # poc/war/results/kappa.json, fitted 1998-2014
REPW = 1000.0 / 4860.0
RNG = np.random.default_rng(7)
K = ["season", "team"]

# B-R team codes -> Retrosheet codes (my own map)
BR2RS = {"ANA": "ANA", "LAA": "ANA", "CAL": "ANA", "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BOS": "BOS", "CHC": "CHN", "CHW": "CHA", "CIN": "CIN", "CLE": "CLE",
	"COL": "COL", "DET": "DET", "FLA": "FLO", "MIA": "MIA", "HOU": "HOU", "KCR": "KCA", "LAD": "LAN", "MIL": "MIL", "MIN": "MIN", "MON": "MON", "WSN": "WAS",
	"NYM": "NYN", "NYY": "NYA", "OAK": "OAK", "ATH": "ATH", "PHI": "PHI", "PIT": "PIT", "SDP": "SDN", "SEA": "SEA", "SFG": "SFN", "STL": "SLN", "TBD": "TBA",
	"TBR": "TBA", "TEX": "TEX", "TOR": "TOR"}


def games() -> pd.DataFrame:
	with zipfile.ZipFile(W / "retrosheet" / "gameinfo.zip") as z:
		g = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "gametype", "vruns", "hruns", "season"], low_memory=False, encoding="latin-1")
	return g[(g.gametype == "regular") & (g.season >= 1998) & g.vruns.notna()].copy()


def season_consts(g: pd.DataFrame) -> pd.DataFrame:
	rows = []
	hw = g.set_index("gid")
	for y in range(1998, 2026):
		e = pd.read_parquet(W / "events" / f"{y}.parquet", columns=["gid", "batteam", "pitteam", "outs_pre", "outs_post"])
		e = e[e.gid.isin(hw.index)]
		o = (e.outs_post - e.outs_pre)
		ob = o.groupby([e.gid, e.batteam]).sum()
		op = o.groupby([e.gid, e.pitteam]).sum()
		gy = g[g.season == y]
		runs = (gy.vruns + gy.hruns).sum()
		rpg = runs / len(gy)
		r_hi = runs / (ob.sum() / 3.0)
		win = gy[gy.hruns > gy.vruns]
		idx = pd.MultiIndex.from_arrays([win.gid, win.hometeam])
		b = ((op.reindex(idx) - ob.reindex(idx)) / 3.0).mean()
		rows.append({"season": y, "rpg": rpg, "rpw": 2 * rpg / rpg ** 0.287, "r_hi": r_hi, "b": b})
	return pd.DataFrame(rows).set_index("season")


def bref(g_team: pd.Series) -> pd.Series:
	cols = ["year_ID", "team_ID", "stint_ID", "WAR"]
	b = pd.read_csv(W / "bbref" / "war_daily_bat.txt", usecols=cols, low_memory=False)
	p = pd.read_csv(W / "bbref" / "war_daily_pitch.txt", usecols=cols, low_memory=False)
	x = pd.concat([b, p])
	x["WAR"] = pd.to_numeric(x.WAR, errors="coerce").fillna(0.0)
	x = x[(x.year_ID >= 1998)]
	x["team"] = x.team_ID.map(BR2RS)
	assert x.team.notna().all(), x[x.team.isna()].team_ID.unique()
	x = x.rename(columns={"year_ID": "season"})
	# Retrosheet code changes: FLO -> MIA from 2012, OAK -> ATH from 2025
	x.loc[(x.team == "FLO") & (x.season >= 2012), "team"] = "MIA"
	t = x.groupby(K).WAR.sum()
	return t


def rmse(a: np.ndarray) -> float:
	return float(np.sqrt(np.nanmean(a ** 2)))


def slope0(p: np.ndarray, r: np.ndarray) -> float:
	x, y = p - 81, r - 81
	return float((x * y).sum() / (x * x).sum())


def boot_paired(a, b, t, n=2000):
	ea, eb = a - t, b - t
	d = rmse(ea) - rmse(eb)
	bs = []
	for _ in range(n):
		i = RNG.integers(0, len(ea), len(ea))
		bs.append(rmse(ea[i]) - rmse(eb[i]))
	return [round(d, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def boot_slope(p, r, n=2000):
	bs = []
	for _ in range(n):
		i = RNG.integers(0, len(p), len(p))
		bs.append(slope0(p[i], r[i]))
	return [round(slope0(p, r), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	g = games()
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "w": (g.hruns > g.vruns).astype(int)})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "w": (g.vruns > g.hruns).astype(int)})
	tm = pd.concat([h, v]).groupby(K).w.agg(["sum", "size"]).rename(columns={"sum": "W", "size": "G"})
	tm["real"] = tm.W * 162 / tm.G
	c = season_consts(g)
	ps = pd.read_parquet(W / "player_season.parquet", columns=K + ["raa_pos_seq", "pit_seq", "dp_raa", "rep_pos", "rep_pit", "war_seq"])
	t = ps.groupby(K)[["raa_pos_seq", "pit_seq", "dp_raa", "rep_pos", "rep_pit", "war_seq"]].sum()
	sb = pd.read_parquet(AG / "war-v2" / "scratch" / "rows_bat.parquet", columns=K + ["sched"]).groupby(K).sched.sum()
	sp = pd.read_parquet(AG / "war-v2" / "scratch" / "rows_pit.parquet", columns=K + ["sched"]).groupby(K).sched.sum()
	t["sched"] = sb.add(sp, fill_value=0.0).reindex(t.index).fillna(0.0)
	t = t.join(tm)
	s = t.index.get_level_values("season")
	rpw, r_hi, b = (s.map(c[k]).to_numpy() for k in ("rpw", "r_hi", "b"))
	raa = (t.raa_pos_seq + t.pit_seq).to_numpy()
	# sanity: my rebuild of the stored war_seq team total (schedule off)
	chk = KAPPA * raa / rpw + t.rep_pos + t.rep_pit - t.war_seq
	print("my war_seq team rebuild vs stored, max abs %.2e" % float(np.abs(chk).max()))
	t["v1"] = (0.5 - REPW) * 162 + (KAPPA * (raa + t.sched) / rpw + t.rep_pos + t.rep_pit) * 162 / t.G
	t["v2"] = 81 + (162 / t.G) * (raa - t.dp_raa + t.sched) / (rpw + r_hi * b)
	t["v2_noDPfix"] = 81 + (162 / t.G) * (raa + t.sched) / (rpw + r_hi * b)
	br = bref(tm.G).reindex(t.index)
	t["BR"] = (0.5 - REPW) * 162 + br * 162 / t.G
	# B-R check against full-season's loader
	fs = pd.read_parquet(AG / "full-season" / "scratch" / "team.parquet").set_index(K)
	d = (br - (fs.rb_WAR + fs.rp_WAR).reindex(t.index)).abs()
	print("my B-R per-team sums vs full-season's: matched %d of %d, max abs %.3f wins" % (int(d.notna().sum()), len(t), float(d.max())))
	sys.path.insert(0, str(AG / "target-principles"))
	import ladder as tp  # noqa: E402
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), K)[["real", "N2x", "N0", "N2"]]
	t = t.join(T, rsuffix="_tp")
	print("my actual wins/162 vs target-principles' real: max abs %.2e" % float((t.real - t.real_tp).abs().max()))
	# the double-count size: SD per team-season of the prior's dp_raa
	out = {"dp_raa SD per team-season (runs), all 840": round(float(t.dp_raa.std()), 2),
		"season constants b (mean), implied shrink rpw/(rpw+r_hi b) (mean)": [round(float(c.b.mean()), 4), round(float((c.rpw / (c.rpw + c.r_hi * c.b)).mean()), 4)]}
	for lab, m in (("test 2015-2025 ex 2020", (s >= 2015) & (s != 2020)), ("train 1998-2014", s <= 2014)):
		x = t[m]
		r = {"n": int(len(x))}
		for sysn in ("v1", "v2", "v2_noDPfix", "BR"):
			r[sysn] = {tg_: round(rmse((x[sysn] - x[tg_]).to_numpy()), 3) for tg_ in ("N2x", "N0", "N2", "real")}
			r[sysn]["slope real on pred"] = boot_slope(x[sysn].to_numpy(), x.real.to_numpy())
		for a, bb in (("v2", "v1"), ("v2", "BR"), ("v1", "BR"), ("v2", "v2_noDPfix")):
			r[f"{a} - {bb}"] = {tg_: boot_paired(x[a].to_numpy(), x[bb].to_numpy(), x[tg_].to_numpy()) for tg_ in ("N2x", "N0", "real")}
		out[lab] = r
	# compare my per-team predictions to war-v2's stored grade (rmse values only, from results)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "team_regrade.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))
	t[["v1", "v2", "BR", "real", "N2x", "N0"]].to_parquet(HERE / "scratch" / "team_preds.parquet")


if __name__ == "__main__":
	main()
