"""by-quality, stage 3: residuals along other team axes, every system, fit and confirm eras.

Axes (each team-season gets one value; terciles within era unless binary):
  contender   within 5 games of the last playoff spot in its league on 31 July (binary). Spots per
              league: 4 (1998-2011), 5 (2012-2019, 2021), 6 (2022-2025); divisions ignored (the line
              is the k-th best record in the league), so a weak division winner is not modelled
  buyer       v2 WAR earned WITH this team by mid-season arrivals, minus v2 WAR the team's mid-season
              departures earned ELSEWHERE after leaving. Used only to sort teams: the second part is
              never credited to this team (owner's traded-player rule)
  age         mean of the PA-weighted age of its hitters and the outs-weighted age of its pitchers
              (1 July; Retrosheet biodata)
  run_env     the season's league runs per game (era-relative terciles)
  park        the team's average park factor in its games (prior study's factor)
  pitch_tilt  v2 pitching runs minus v2 offence runs (positive = pitching-heavy)
  defence     v2 fielding runs (catchers included)
  bullpen     share of the team's outs pitched in relief
  hr_share    share of the team's runs scored on home runs
  stars       share of the team's positive WAR earned by its top three players (v2, per stint)
  league      AL vs NL (binary)
Payroll was not done: the Chadwick baseballdatabank Salaries.csv is no longer at its public raw URL
(404 on three paths, checked once each); no other source was tried, per the assignment.

For each axis, system and residual (A = actual - predicted; E_N2x, E_N0 = neutral expected - predicted):
mean residual by bin with a bootstrap interval (500 draws over team-seasons, seed 20261130), the
top-minus-bottom difference, and the same after removing each system's own quality tilt (residual
regressed on its own prediction within the era), since most axes go with team quality.
Writes results/axes.csv. Run from the worktree root:
  nice -n 19 python3 poc/value-discovery/agents/by-quality/axes.py
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

from quality import SYSTEMS, TARGETS, eras

HERE = pathlib.Path(__file__).resolve().parent
RNG = np.random.default_rng(20261130)
NB = 500


def spots(y: int) -> int:
	return 4 if y <= 2011 else (6 if y >= 2022 else (8 if y == 2020 else 5))


def team_axes(t: pd.DataFrame, pl: pd.DataFrame) -> pd.DataFrame:
	t = t.copy()
	# deadline standing
	t["l31"] = t.g31 - t.w31
	gb = np.full(len(t), np.nan)
	for (y, lg), d in t.groupby(["season", "lg"]):
		k = spots(int(y))
		d = d.assign(pct=d.w31 / d.g31).sort_values("pct", ascending=False)
		line = d.iloc[k - 1]
		gb[t.index.get_indexer(d.index)] = ((line.w31 - d.w31) + (d.l31 - line.l31)) / 2.0
	t["gb31"] = gb
	t["contender"] = (t.gb31 <= 5).astype(float)
	# buyers and sellers
	p = pl.copy()
	sf = p.groupby(["season", "player"])["first"].transform("min")
	sl = p.groupby(["season", "player"])["last"].transform("max")
	nst = p.groupby(["season", "player"]).team.transform("size")
	arr = (nst > 1) & (p["first"] > sf)
	dep = (nst > 1) & (p["last"] < sl)
	t_arr = p[arr].groupby(["season", "team"]).war.sum()
	# what each departure earned elsewhere after leaving: his season total minus what he earned up to
	# and including the stint with this team, approximated by the WAR of his later stints
	p = p.sort_values(["season", "player", "first"])
	p["after"] = p.groupby(["season", "player"]).war.transform(lambda s: s[::-1].cumsum()[::-1]) - p.war
	t_dep = p[dep].groupby(["season", "team"]).after.sum()
	k = pd.MultiIndex.from_frame(t[["season", "team"]])
	t["buyer"] = t_arr.reindex(k).fillna(0).to_numpy() - t_dep.reindex(k).fillna(0).to_numpy()
	# age
	ok = pl.age.notna()
	h = pl[ok & (pl.pa > 0)]
	ah = (h.age * h.pa).groupby([h.season, h.team]).sum() / h.pa.groupby([h.season, h.team]).sum()
	q = pl[ok & (pl.outs > 0)]
	ap = (q.age * q.outs).groupby([q.season, q.team]).sum() / q.outs.groupby([q.season, q.team]).sum()
	t["age"] = ((ah + ap) / 2).reindex(k).to_numpy()
	lgr = t.groupby("season").g_rs.transform("sum") / t.groupby("season").g.transform("sum")
	t["run_env"] = lgr
	t["park"] = t.pf
	t["pitch_tilt"] = t.v2c_pit - t.v2c_off
	t["defence"] = t.v2c_fld
	t["bullpen"] = t.v2c_rp_outs / (t.v2c_sp_outs + t.v2c_rp_outs)
	t["hr_share"] = t.g_rs_hr / t.g_rs
	pos = pl[pl.war > 0].sort_values("war", ascending=False)
	top3 = pos.groupby(["season", "team"]).war.apply(lambda s: s.iloc[:3].sum() / s.sum())
	t["stars"] = top3.reindex(k).to_numpy()
	t["league"] = (t.lg == "AL").astype(float)
	return t


AXES = ["contender", "buyer", "age", "run_env", "park", "pitch_tilt", "defence", "bullpen", "hr_share", "stars", "league"]
BINARY = {"contender", "league"}


def bins_of(x: np.ndarray, binary: bool) -> np.ndarray:
	if binary:
		return x.astype(int)
	r = pd.Series(x).rank(method="first").to_numpy()
	return np.minimum((3 * (r - 1) / len(x)).astype(int), 2)


def means(b: np.ndarray, r: np.ndarray, nb: int) -> np.ndarray:
	return np.array([r[b == k].mean() if (b == k).any() else np.nan for k in range(nb)])


def main() -> None:
	t = pd.read_parquet(HERE / "scratch" / "teams.parquet")
	pl = pd.read_parquet(HERE / "scratch" / "players_v2.parquet")
	t = team_axes(t, pl)
	t[["season", "team"] + AXES + ["gb31"]].to_parquet(HERE / "scratch" / "axes.parquet", index=False)
	E = {k: v for k, v in eras(t).items() if not k.startswith("2020")}
	rows = []
	for ax in AXES:
		for sysn in SYSTEMS:
			for en, em in E.items():
				m = em & np.isfinite(t[sysn].to_numpy()) & np.isfinite(t[ax].to_numpy())
				pred = t[sysn].to_numpy()[m]
				x = t[ax].to_numpy()[m]
				b = bins_of(x, ax in BINARY)
				nb = 2 if ax in BINARY else 3
				for rn, tn in TARGETS.items():
					r0 = t[tn].to_numpy()[m] - pred
					pc = pred - pred.mean()
					r1 = r0 - pc * (pc * (r0 - r0.mean())).sum() / (pc * pc).sum()
					for ctrl, r in (("raw", r0), ("quality removed", r1)):
						mu = means(b, r, nb)
						B = np.empty((NB, nb))
						n = len(r)
						for i in range(NB):
							j = RNG.integers(0, n, n)
							B[i] = means(b[j], r[j], nb)
						d = B[:, -1] - B[:, 0]
						row = {"axis": ax, "system": sysn, "era": en, "residual": rn, "control": ctrl, "n": int(n),
							"diff_top_minus_bottom": float(mu[-1] - mu[0]), "diff_lo": float(np.nanpercentile(d, 2.5)), "diff_hi": float(np.nanpercentile(d, 97.5)),
							"bin_x_means": "/".join(f"{x[b == k].mean():.3f}" for k in range(nb))}
						for k in range(nb):
							row[f"bin{k}"] = float(mu[k])
							row[f"bin{k}_lo"], row[f"bin{k}_hi"] = float(np.nanpercentile(B[:, k], 2.5)), float(np.nanpercentile(B[:, k], 97.5))
						rows.append(row)
	A = pd.DataFrame(rows)
	A.round(3).to_csv(HERE / "results" / "axes.csv", index=False)
	pd.set_option("display.width", 250)
	s = A[A.system.isin(["v2", "B-R published", "FanGraphs second-hand"]) & (A.residual.isin(["A", "E_N0"]))]
	print(s[["axis", "system", "era", "residual", "control", "bin0", "bin1", "bin2", "diff_top_minus_bottom", "diff_lo", "diff_hi"]].round(2).to_string(index=False))


if __name__ == "__main__":
	main()
