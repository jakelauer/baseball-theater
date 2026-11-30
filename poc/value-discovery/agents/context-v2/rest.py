"""Part 3: rest, travel and day-after-night effects (I12). Are they real, and how big?

Run from the worktree root, after park.py:  python3 poc/value-discovery/agents/context-v2/rest.py

Unit: one team's batting in one game. y = its mean park-adjusted (v2h) value per plate
appearance. Two-way fixed effects (batting team-season and fielding team-season) remove team
quality on both sides, by alternating projections. Covariates, declared before looking, six per
side, for the batting team ("bat_") and for the fielding team ("fld_"):
  dan      day game after a night game on the previous calendar day
  rest     at least one day off since the previous game
  dh2      second game of a doubleheader
  travel   first game at a new site (previous game elsewhere)
  east     hours of time zone moved east since the previous game (first game at the new site)
  west     hours moved west
Neutral-site games with no known time zone are dropped, as are each team's first game.
dh2 is the same for both teams, so it enters once, as a game-level flag. Controls (not tested):
"home" (the batting team is at home; travel is far more common for visitors, so without it
travel would pick up home-field advantage) and "day" (day game, any day). Tested: 11
coefficients (dan, rest, travel, east, west for each side, plus dh2).
Fit on 1998-2014 and, separately, on 2015-2025 (2020 excluded): a real effect should show up in
both with the same sign. Effects are reported in runs per team-game (coefficient x 38 PA).
Intervals: bootstrap over batting team-seasons (300 draws).
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
RNG = np.random.default_rng(12)
# Hours relative to US Eastern during the season (Arizona does not observe daylight time: -3).
TZ = {"ANA": -3, "ARI": -3, "ATL": 0, "BAL": 0, "BOS": 0, "CHA": -1, "CHN": -1, "CIN": 0, "CLE": 0, "COL": -2, "DET": 0, "FLO": 0, "MIA": 0,
	"HOU": -1, "KCA": -1, "LAN": -3, "MIL": -1, "MIN": -1, "MON": 0, "NYA": 0, "NYN": 0, "OAK": -3, "ATH": -3, "PHI": 0, "PIT": 0, "SDN": -3,
	"SEA": -3, "SFN": -3, "SLN": -1, "TBA": 0, "TEX": -1, "TOR": 0, "WAS": 0}
COVS = ["dan", "rest", "dh2", "travel", "east", "west"]


def schedule_flags() -> pd.DataFrame:
	g = pd.read_parquet(SCRATCH / "games.parquet")
	main = g.groupby(["season", "hometeam"]).site.agg(lambda s: s.value_counts().index[0]).reset_index()
	site_tz = {r.site: TZ.get(r.hometeam) for r in main.itertuples()}
	rows = []
	for side, tcol in (("h", "hometeam"), ("v", "visteam")):
		rows.append(pd.DataFrame({"gid": g.gid, "season": g.season, "team": g[tcol], "date": pd.to_datetime(g.date.astype(str)), "number": g.number, "site": g.site, "night": g.daynight == "night"}))
	t = pd.concat(rows).sort_values(["team", "season", "date", "number", "gid"]).reset_index(drop=True)
	t["tz"] = t.site.map(site_tz)
	prev = t.groupby(["team", "season"]).shift(1)
	gap = (t.date - prev.date).dt.days
	t["dan"] = ((gap == 1) & (prev.night == True) & (~t.night)).astype(float)
	t["rest"] = (gap >= 2).astype(float)
	t["dh2"] = (gap == 0).astype(float)
	moved = (t.site != prev.site) & prev.site.notna()
	t["travel"] = moved.astype(float)
	dtz = (t.tz - prev.tz).where(moved, 0.0)
	t["tz_known"] = t.tz.notna() & (prev.tz.notna() | prev.site.isna())
	t["east"] = dtz.clip(lower=0).fillna(0.0)
	t["west"] = (-dtz).clip(lower=0).fillna(0.0)
	t["first"] = prev.site.isna()
	t["day"] = (~t.night).astype(float)
	return t[["gid", "team", "tz_known", "first", "day"] + COVS]


def demean2(M: np.ndarray, g1: np.ndarray, g2: np.ndarray, it: int = 15) -> np.ndarray:
	M = M.copy()
	for _ in range(it):
		for g in (g1, g2):
			s = np.zeros((g.max() + 1, M.shape[1]))
			np.add.at(s, g, M)
			c = np.bincount(g, minlength=g.max() + 1)[:, None]
			M -= (s / c)[g]
	return M


NAMES = [f"bat_{c}" for c in COVS if c != "dh2"] + [f"fld_{c}" for c in COVS if c != "dh2"] + ["dh2", "home (control)", "day (control)"]


def design(d: pd.DataFrame) -> np.ndarray:
	return np.column_stack([d[f"bat_{c}"] for c in COVS if c != "dh2"] + [d[f"fld_{c}"] for c in COVS if c != "dh2"] + [d.bat_dh2, d.home, d.bat_day]).astype(float)


def fit(d: pd.DataFrame) -> dict:
	X = design(d)
	y = d.y.to_numpy()[:, None]
	w = d.n.to_numpy(float)
	g1 = pd.factorize(d.season.astype(str) + d.batteam)[0]
	g2 = pd.factorize(d.season.astype(str) + d.pitteam)[0]
	M = demean2(np.hstack([y, X]), g1, g2)
	yy, XX = M[:, 0], M[:, 1:]
	sw = np.sqrt(w)
	b = np.linalg.lstsq(XX * sw[:, None], yy * sw, rcond=None)[0]
	cl = np.unique(g1)
	members = pd.Series(np.arange(len(g1))).groupby(g1).apply(np.array).to_dict()
	bs = []
	for _ in range(300):
		pick = RNG.choice(cl, len(cl))
		i = np.concatenate([members[c] for c in pick])
		bs.append(np.linalg.lstsq(XX[i] * sw[i, None], yy[i] * sw[i], rcond=None)[0])
	bs = np.array(bs)
	names = NAMES
	scale = 38.0
	out = {nm: [round(float(b[j] * scale), 3), round(float(np.percentile(bs[:, j], 2.5) * scale), 3), round(float(np.percentile(bs[:, j], 97.5) * scale), 3)] for j, nm in enumerate(names)}
	out["team-games"] = int(len(d))
	out["share of team-games flagged: " + ", ".join(COVS)] = [round(float(d[f"bat_{c}"].gt(0).mean()), 3) for c in COVS]
	return out, b


def main() -> None:
	pa = pd.read_parquet(SCRATCH / "pa.parquet", columns=["season", "gid", "batteam", "pitteam", "isp", "lw"])
	pk = pd.read_parquet(SCRATCH / "park_terms.parquet", columns=["park_v2h"])
	pa["gid"] = pa.gid.astype(str)
	pa["batteam"], pa["pitteam"] = pa.batteam.astype(str), pa.pitteam.astype(str)
	pa["a"] = pa.lw - pa.groupby(["season", "isp"]).lw.transform("mean") - pk.park_v2h.to_numpy()
	d = pa.groupby(["season", "gid", "batteam", "pitteam"]).a.agg(y="mean", n="size").reset_index()
	f = schedule_flags()
	d = d.merge(f.rename(columns={c: "bat_" + c for c in COVS + ["tz_known", "first", "day"]}), left_on=["gid", "batteam"], right_on=["gid", "team"]).drop(columns="team")
	d = d.merge(f.rename(columns={c: "fld_" + c for c in COVS + ["tz_known", "first", "day"]}), left_on=["gid", "pitteam"], right_on=["gid", "team"]).drop(columns="team")
	d = d[d.bat_tz_known & d.fld_tz_known & ~d.bat_first & ~d.fld_first]
	d["home"] = (d.gid.str[:3] == d.batteam).astype(float)
	d = d.drop(columns=["fld_day"]).rename(columns={})
	res = {}
	coefs = {}
	for tag, m in (("fit 1998-2014", d.season <= 2014), ("test 2015-2025 excl. 2020", (d.season >= 2015) & (d.season != 2020))):
		res[tag], coefs[tag] = fit(d[m])
	# size of the exposure: sd over team-seasons of each team's summed rest/travel effect (fitted on
	# the training seasons, applied to 2015-2025), batting and fielding combined, runs per season
	b = coefs["fit 1998-2014"]
	t = d[(d.season >= 2015) & (d.season != 2020)].copy()
	own_cov = [c for c in COVS if c != "dh2"]
	X_bat = t[[f"bat_{c}" for c in own_cov]].to_numpy(float)
	X_fld = t[[f"fld_{c}" for c in own_cov]].to_numpy(float)
	t["off"] = (X_bat @ b[:5]) * t.n  # runs the batting team's own condition added to its offence
	t["dfn"] = (X_fld @ b[5:10]) * t.n  # runs the fielding team's condition added to what it allowed
	own = t.groupby(["season", "batteam"]).off.sum().rename_axis(["season", "team"]) - t.groupby(["season", "pitteam"]).dfn.sum().rename_axis(["season", "team"])
	res["size: sd over team-seasons of net runs from own rest/travel exposure (training coefficients), 2015-2025"] = round(float((own - own.groupby("season").transform("mean")).std()), 2)
	res["size: range (min, max) of the same, runs"] = [round(float((own - own.groupby("season").transform("mean")).min()), 2), round(float((own - own.groupby("season").transform("mean")).max()), 2)]
	(HERE / "rest_results.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
