"""Stage 4: great-defence, bad-pitching team-seasons, 1998-2025 (Retrosheet v2.1, the lab's harness).

Question: does v2.1 (or either site) miss systematically for teams whose fielders were very good
and whose pitchers were bad? by-quality found that both sites under-credit defence-heavy and
pitching-heavy teams by 1 to 3 wins while our split showed no tilt; this tests the combination.

Groups (terciles within each era, as by-quality's axes do: 1998-2014 and 2015-2025 without 2020):
  ours   fielding = v2.1 fielding credit (fielders' range + defensive mirror + catchers), top third;
         pitching = v2.1 pitching credit, bottom third.
  indep  defence  = an independent measure: Statcast outs above average (team sum of player rows,
         fielding runs prevented; players listed for two teams in one season, "---", are left out)
         for 2016-2025; Baseball-Reference's published team fielding runs (per stint, summed; used
         only to sort teams, never as a yardstick and never printed per team) for every season;
         pitching = FIP-style runs from strikeouts, walks, hit batters and home runs allowed (the
         prior study's `pit_fip` per team with park and schedule removed, which never sees a ball in play), bottom third.
Residuals per team-season (wins per 162): A = actual - predicted, E_N0 = neutral PythagenPat on
real runs - predicted, E_N2x = neutral BaseRuns+ - predicted; predicted = .2942 x 162 + the WAR
earned in that team's games (per stint) for v2.1, Baseball-Reference published, FanGraphs
second-hand (through 2023). Reported: group mean minus everyone else's, with a 95% bootstrap
interval (2,000 draws over team-seasons, seed 20261130), raw and with each system's own quality
tilt removed (residual regressed on its own prediction within the era). Also the full 3 x 3 grid.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p4_history.py
Writes results/history.json and results/history_grid.csv (aggregates only; no per-team site values).
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(AG / "war-v21"))
sys.path.insert(0, str(AG / "target-principles"))
import v21  # noqa: E402  (war-v2.1 on its own Retrosheet rows, unchanged)
from v21 import v2  # noqa: E402
import ladder as tp  # noqa: E402

KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)
NB = 2000
NAMES = {"Angels": "ANA", "Astros": "HOU", "Athletics": "OAK", "Blue Jays": "TOR", "Braves": "ATL", "Brewers": "MIL", "Cardinals": "SLN", "Cubs": "CHN", "D-backs": "ARI",
	"Dodgers": "LAN", "Giants": "SFN", "Guardians": "CLE", "Indians": "CLE", "Mariners": "SEA", "Marlins": "MIA", "Mets": "NYN", "Nationals": "WAS", "Orioles": "BAL",
	"Padres": "SDN", "Phillies": "PHI", "Pirates": "PIT", "Rangers": "TEX", "Rays": "TBA", "Red Sox": "BOS", "Reds": "CIN", "Rockies": "COL", "Royals": "KCA",
	"Tigers": "DET", "Twins": "MIN", "White Sox": "CHA", "Yankees": "NYA"}


def oaa_team(y: int, path: pathlib.Path | None = None) -> tuple[pd.Series, float]:
	o = pd.read_csv(path or (WAR / "savant" / f"oaa_{y}.csv"), encoding="utf-8-sig")
	o["frp"] = pd.to_numeric(o.fielding_runs_prevented, errors="coerce")
	share = float(o.frp[o.display_team_name == "---"].abs().sum() / o.frp.abs().sum())
	o = o[o.display_team_name != "---"]
	code = o.display_team_name.map(NAMES)
	if y >= 2025:
		code = code.replace({"OAK": "ATH"})
	assert code.notna().all(), o.display_team_name[code.isna()].unique()
	return o.groupby(code).frp.sum(), share


def terc(x: pd.Series, era: pd.Series) -> pd.Series:
	"""0/1/2 tercile within era."""
	return x.groupby(era).transform(lambda s: np.minimum((3 * (s.rank(method="first") - 1) / len(s)).astype(int), 2))


def boot_diff(r: np.ndarray, grp: np.ndarray) -> list[float]:
	d0 = r[grp].mean() - r[~grp].mean()
	n = len(r)
	bs = []
	for _ in range(NB):
		i = RNG.integers(0, n, n)
		g = grp[i]
		if g.sum() == 0 or (~g).sum() == 0:
			continue
		bs.append(r[i][g].mean() - r[i][~g].mean())
	return [round(float(d0), 2), round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)]


def detilt(r: np.ndarray, p: np.ndarray) -> np.ndarray:
	pc = p - p.mean()
	return r - pc * (pc * (r - r.mean())).sum() / (pc * pc).sum()


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "N0", "N2x"]].copy()
	del tg
	R = v21.Rows21()
	t = v21.build21(R, v21.v21cfg(), parts=True)
	del R
	g = t.groupby(KEY)
	df = T.copy()
	df["v2.1"] = v2.team_pred(t, T.g).reindex(T.index)
	df["fld"] = g.fld.sum().reindex(T.index)
	df["fld_nocat"] = (g.f_range.sum() + g.f_mdp.sum() + g.f_mof.sum() + g.f_merr.sum() + g.f_mpot.sum()).reindex(T.index)
	df["pit"] = g.pit.sum().reindex(T.index)
	df["off"] = g.off.sum().reindex(T.index)
	del t, g
	fs = pd.read_parquet(AG / "full-season" / "scratch" / "team.parquet").set_index(KEY).reindex(T.index)
	season = T.index.get_level_values("season")
	df["B-R"] = (0.5 - v2.REP_WINPCT) * 162 + (fs.rb_WAR + fs.rp_WAR) * 162 / fs.g_site
	df["FanGraphs"] = ((0.5 - v2.REP_WINPCT) * 162 + (fs.f_pos + fs.f_pit) * 162 / fs.g_site).where(season <= 2023)
	df["br_field"] = fs.rb_runs_field
	df["fip"] = fs.pit_fip_sa
	oaa, miss = {}, {}
	for y in range(2016, 2026):
		s, sh = oaa_team(y)
		miss[y] = round(sh, 3)
		for k, v in s.items():
			oaa[(y, k)] = v
	df["oaa"] = pd.Series(oaa).reindex(T.index).to_numpy()
	df = df.reset_index()
	df = df[df.season != 2020].reset_index(drop=True)
	df["era"] = np.where(df.season <= 2014, "1998-2014", "2015-2025")
	out = {"team-seasons": int(len(df)), "OAA: share of |fielding runs prevented| on players listed for two teams (left out)": miss}
	# correlations between the defence measures (team-season level), for scale
	m = df.oaa.notna()
	out["correlation of defence measures"] = {"v2.1 fielding vs OAA runs (2016-25)": round(float(np.corrcoef(df.fld[m], df.oaa[m])[0, 1]), 3),
		"v2.1 fielding vs B-R published fielding runs (all)": round(float(np.corrcoef(df.fld, df.br_field)[0, 1]), 3),
		"OAA vs B-R fielding (2016-25)": round(float(np.corrcoef(df.oaa[m], df.br_field[m])[0, 1]), 3),
		"v2.1 pitching vs FIP-style runs (all)": round(float(np.corrcoef(df.pit, df.fip)[0, 1]), 3),
		"v2.1 fielding vs v2.1 pitching": round(float(np.corrcoef(df.fld, df.pit)[0, 1]), 3)}
	era = df.era
	df["tf"] = terc(df.fld, era)
	df["tp"] = terc(df.pit, era)
	df["tb"] = terc(df.br_field, era)
	df["tfip"] = terc(df.fip, era)
	df["to"] = np.nan
	df.loc[m, "to"] = terc(df.oaa[m], era[m])
	groups = {
		"ours: fielding top third & pitching bottom third": (df.tf == 2) & (df.tp == 0),
		"ours: fielding top third (any pitching)": df.tf == 2,
		"ours: pitching bottom third (any fielding)": df.tp == 0,
		"ours: fielding top third & pitching top third": (df.tf == 2) & (df.tp == 2),
		"indep: B-R fielding top third & FIP-style pitching bottom third": (df.tb == 2) & (df.tfip == 0),
		"indep: OAA top third & FIP-style pitching bottom third (2016-25)": (df.to == 2) & (df.tfip == 0),
	}
	res = {}
	for gname, gm in groups.items():
		gm = gm.to_numpy()
		blk = {"n in group": int(gm.sum())}
		for sysn in ("v2.1", "B-R", "FanGraphs"):
			for ename, em in (("all seasons", np.ones(len(df), bool)), ("1998-2014", (era == "1998-2014").to_numpy()), ("2015-2025", (era == "2015-2025").to_numpy())):
				ok = em & df[sysn].notna().to_numpy()
				if "OAA" in gname:
					ok &= df.oaa.notna().to_numpy()
				if gm[ok].sum() < 5:
					continue
				p = df[sysn].to_numpy()[ok]
				for rn, tn in (("A", "real"), ("E_N0", "N0"), ("E_N2x", "N2x")):
					r = df[tn].to_numpy()[ok] - p
					rq = np.empty_like(r)
					for e in np.unique(era.to_numpy()[ok]):
						j = era.to_numpy()[ok] == e
						rq[j] = detilt(r[j], p[j])
					blk[f"{sysn} | {ename} | {rn} | group minus rest"] = boot_diff(r, gm[ok])
					blk[f"{sysn} | {ename} | {rn} | quality removed"] = boot_diff(rq, gm[ok])
					blk[f"{sysn} | {ename} | {rn} | group mean"] = round(float(r[gm[ok]].mean()), 2)
				blk[f"{sysn} | {ename} | n"] = [int(gm[ok].sum()), int(ok.sum())]
		res[gname] = blk
	out["groups"] = res
	# the 3 x 3 grid (ours), mean residual per cell
	rows = []
	for (a, b), d in df.groupby(["tf", "tp"]):
		row = {"fielding tercile (0 low, 2 high)": int(a), "pitching tercile": int(b), "n": int(len(d))}
		for sysn in ("v2.1", "B-R", "FanGraphs"):
			ok = d[sysn].notna()
			for rn, tn in (("A", "real"), ("E_N0", "N0")):
				row[f"{sysn} {rn}"] = round(float((d[tn][ok] - d[sysn][ok]).mean()), 2)
		rows.append(row)
	grid = pd.DataFrame(rows)
	(HERE / "results").mkdir(exist_ok=True)
	grid.to_csv(HERE / "results" / "history_grid.csv", index=False)
	# what the group looks like (our own numbers, means): fielding, pitching, offence runs; actual and expected wins
	gm = groups["ours: fielding top third & pitching bottom third"]
	out["group profile (means; ours)"] = {k: round(float(df.loc[gm, k].mean()), 1) for k in ("fld", "pit", "off", "real", "N0", "v2.1")}
	out["rest profile (means; ours)"] = {k: round(float(df.loc[~gm, k].mean()), 1) for k in ("fld", "pit", "off", "real", "N0", "v2.1")}
	(HERE / "results" / "history.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))
	print(grid.to_string(index=False))


if __name__ == "__main__":
	main()
