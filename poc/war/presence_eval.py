"""Runner presence: is it a skill, how big is it, and does it help prediction?

Reads data/presence.parquet (presence.py) and answers the owner's follow-up:
  * reliability of each layer (split-half, season-to-season, career odd/even seasons),
    its link to Statcast sprint speed and to the baserunning components already in the model;
  * its size in runs per season;
  * its marginal gain in the predictive version, on the same held-out tests as REPORT.md
    section 4 (next-season team expected wins one and two seasons ahead; next-season player WAR);
  * a career leaderboard for eyeballing, and where Pete Crow-Armstrong lands.

Predictive variants (hitters; pitchers unchanged from version A):
  A   as in REPORT.md: baserunning = everything the runners did, split equally (incl. steals)
  E   steals on their own + advancement presence with the empirical slot weights
  F   E + the batter layer (did the batter beat his own bases-empty norm with this man on)
"""
from __future__ import annotations

import json
import zipfile

import numpy as np
import pandas as pd

import evaluate_team
import predictive
import sources
from assemble import DATA, RES, TRAIN_END, Baselines, build, load_kappa
from evaluate_predict import e2

RNG = np.random.default_rng(61)
TEST = [y for y in range(2015, 2026) if y != 2020]
LAYERS = {"advancement presence (slot-weighted)": "p_adv", "advancement, equal split (what the model had, less steals)": "p_adv_eq", "batter layer": "p_bat", "presence total (advancement + batter)": "p_tot", "own steals / caught stealing / pickoffs": "steal"}


def centred(pr: pd.DataFrame) -> pd.DataFrame:
	"""Runs above the league's average runner per opportunity, by season."""
	pr = pr.copy()
	pr["p_tot"] = pr.p_adv + pr.p_bat
	for c in ("p_adv", "p_adv_eq", "p_bat", "p_tot", "steal"):
		rate = pr.groupby("season")[c].transform("sum") / pr.groupby("season").opp.transform("sum")
		pr[c] = pr[c] - pr.opp * rate
	return pr


def r_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	idx = RNG.integers(0, len(x), (1000, len(x)))
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in idx]
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	b = Baselines()
	pr = centred(pd.read_parquet(DATA / "presence.parquet"))
	cols = list(LAYERS.values())
	out: dict = {}

	# ---- reliability, held-out seasons for split-half and season-to-season
	h = pr[pr.season.isin(TEST)].groupby(["season", "player", "half"])[cols + ["opp"]].sum().unstack("half").dropna()
	h = h[(h[("opp", 0)] >= 120) & (h[("opp", 1)] >= 120)]
	py = pr.groupby(["season", "player"])[cols + ["opp", "opp_open"]].sum().reset_index()
	q = py[py.opp >= 250]
	yy = q.merge(q.assign(season=q.season - 1), on=["season", "player"], suffixes=("", "_next"))
	yy_test = yy[yy.season.isin(TEST) & (yy.season + 1).isin(TEST)]
	q2 = q.assign(odd=q.season % 2)
	car = q2.groupby(["player", "odd"])[cols + ["opp"]].sum().unstack("odd").dropna()
	car = car[(car[("opp", 0)] >= 1000) & (car[("opp", 1)] >= 1000)]
	sp = []
	for f in sorted((DATA / "savant").glob("sprint_*.csv")):
		x = pd.read_csv(f)[["player_id", "sprint_speed"]]
		x["season"] = int(f.stem.split("_")[1])
		sp.append(x)
	sp = pd.concat(sp)
	reg = sources.register()
	sp["player"] = sp.player_id.map(reg.dropna(subset=["key_mlbam"]).set_index("key_mlbam").key_retro)
	sp["speed"] = pd.to_numeric(sp.sprint_speed, errors="coerce")
	qs = q.merge(sp.dropna(subset=["player", "speed"])[["season", "player", "speed"]], on=["season", "player"])
	cs = qs.groupby("player").agg(speed=("speed", "mean"), opp=("opp", "sum"), **{c: (c, "sum") for c in cols})
	cs = cs[cs.opp >= 1200]
	rows = []
	for label, c in LAYERS.items():
		r_half = np.corrcoef(h[(c, 0)] / h[("opp", 0)], h[(c, 1)] / h[("opp", 1)])[0, 1]
		rows.append({
			"layer": label, "sd_runs_per_season_regulars": round(float(q[c].std()), 2), "p5_p95_runs": f"{q[c].quantile(0.05):.1f} to {q[c].quantile(0.95):.1f}",
			"split_half_r": round(float(r_half), 3), "full_season_reliability": round(float(max(0, 2 * r_half / (1 + r_half))), 3),
			"season_to_season_r": r_ci((yy_test[c] / yy_test.opp).to_numpy(), (yy_test[c + "_next"] / yy_test.opp_next).to_numpy())[0],
			"career_odd_even_r": round(float(np.corrcoef(car[(c, 0)] / car[("opp", 0)], car[(c, 1)] / car[("opp", 1)])[0, 1]), 3),
			"r_sprint_speed_season": round(float(np.corrcoef(qs.speed, qs[c] / qs.opp)[0, 1]), 3), "r_sprint_speed_career": round(float(np.corrcoef(cs.speed, cs[c] / cs.opp)[0, 1]), 3),
		})
	rel = pd.DataFrame(rows)
	rel.to_csv(RES / "r2_presence_reliability.csv", index=False)
	pd.set_option("display.width", 250)
	print(rel.to_string())
	out["n"] = {"split-half player-seasons (120+ runner-plays per half, 2015-2025)": int(len(h)), "season pairs held out (250+ runner-plays both)": int(len(yy_test)), "careers (1,000+ runner-plays in odd and in even seasons)": int(len(car)),
		"speed, player-seasons": int(len(qs)), "speed, careers": int(len(cs)), "regular = 250+ runner-plays in a season; median runner-plays for them": float(q.opp.median())}

	# ---- against the components already in the model
	ps = predictive.derive(build(b), b)
	old = ps.groupby(["season", "player"])[["br_raa", "c_br_err", "br_oth", "c_lw_roe", "pa_np"]].sum().reset_index()
	m = q.merge(old, on=["season", "player"])
	out["correlation with existing components (regular seasons, per runner-play vs per PA rates)"] = {
		"n": int(len(m)),
		"advancement presence vs all baserunning in the model": round(float(np.corrcoef(m.p_adv / m.opp, m.br_raa / m.pa_np)[0, 1]), 3),
		"advancement presence + steals vs all baserunning in the model": round(float(np.corrcoef((m.p_adv + m.steal) / m.opp, m.br_raa / m.pa_np)[0, 1]), 3),
		"advancement presence, slot-weighted vs equal split": round(float(np.corrcoef(m.p_adv / m.opp, m.p_adv_eq / m.opp)[0, 1]), 3),
		"advancement presence vs extra bases on errors (pressure)": round(float(np.corrcoef(m.p_adv / m.opp, m.c_br_err / m.pa_np)[0, 1]), 3),
		"batter layer vs all baserunning in the model": round(float(np.corrcoef(m.p_bat / m.opp, m.br_raa / m.pa_np)[0, 1]), 3),
		"batter layer vs own steals": round(float(np.corrcoef(m.p_bat / m.opp, m.steal / m.opp)[0, 1]), 3),
	}
	# does this season's presence foretell next season's baserunning beyond this season's baserunning?
	mm = m.merge(m.assign(season=m.season - 1), on=["season", "player"], suffixes=("", "_next"))
	y = (mm.br_raa_next / mm.pa_np_next).to_numpy()
	X0 = np.column_stack([np.ones(len(mm)), mm.br_raa / mm.pa_np])
	X1 = np.column_stack([X0, mm.p_adv / mm.opp, mm.p_bat / mm.opp])
	r2 = lambda X: 1 - ((y - X @ np.linalg.lstsq(X, y, rcond=None)[0]) ** 2).sum() / ((y - y.mean()) ** 2).sum()
	out["next season's baserunning rate: variance explained"] = {"by this season's baserunning": round(float(r2(X0)), 4), "adding slot-weighted advancement and the batter layer": round(float(r2(X1)), 4)}

	# ---- leaderboard (our own metric only)
	with zipfile.ZipFile(DATA / "retrosheet" / "biodata.zip") as z:
		bio = pd.read_csv(z.open([n for n in z.namelist() if "biofile" in n.lower()][0]), low_memory=False, encoding="latin-1")
	idc = [c for c in bio.columns if c.lower() in ("id", "playerid", "retroid")][0]
	first = [c for c in bio.columns if c.lower() in ("usename", "nickname", "first")][0]
	last = [c for c in bio.columns if c.lower() in ("lastname", "last")][0]
	names = (bio[first].astype(str) + " " + bio[last].astype(str)).set_axis(bio[idc])
	names = names[~names.index.duplicated()]
	career = py.groupby("player").agg(seasons=("season", "nunique"), first=("season", "min"), last=("season", "max"), runner_plays=("opp", "sum"), **{c: (c, "sum") for c in cols}).reset_index()
	career["name"] = career.player.map(names)
	career = career[career.runner_plays >= 1500]
	career["adv_per_300"] = career.p_adv / career.runner_plays * 300
	career["total_per_300"] = career.p_tot / career.runner_plays * 300
	show = ["name", "first", "last", "runner_plays", "p_adv", "p_bat", "p_tot", "steal", "adv_per_300", "total_per_300"]
	board = pd.concat([career.sort_values("p_adv", ascending=False).head(15).assign(list="top 15 by career advancement presence (runs)"), career.sort_values("p_adv").head(15).assign(list="bottom 15 by career advancement presence (runs)"),
		career.sort_values("adv_per_300", ascending=False).head(10).assign(list="top 10 by rate (runs per 300 runner-plays)"), career.sort_values("adv_per_300").head(10).assign(list="bottom 10 by rate")])
	board[["list"] + show].round(1).to_csv(RES / "r3_presence_leaderboard.csv", index=False)
	print(board[["list"] + show].round(1).to_string())
	pca = bio[(bio[last].astype(str) == "Crow-Armstrong")][idc].tolist()
	if pca:
		me = py[py.player == pca[0]].copy()
		for c in ("p_adv", "p_tot", "steal"):
			me[c + "_pct"] = [round(float((q[q.season == s][c] / q[q.season == s].opp < v / o).mean() * 100)) for s, v, o in zip(me.season, me[c], me.opp)]
		out["Pete Crow-Armstrong"] = me[["season", "opp", "p_adv", "p_bat", "p_tot", "steal", "p_adv_pct", "p_tot_pct", "steal_pct"]].round(2).to_dict("records")
		print(out["Pete Crow-Armstrong"])

	# ---- predictive marginal gain
	kappa = load_kappa()
	stint = pr.groupby(["season", "team", "player"])[["p_adv", "p_bat", "steal"]].sum().reset_index().rename(columns={"p_adv": "c_padv", "p_bat": "c_pbat", "steal": "c_steal"})
	ps = ps.merge(stint, on=["season", "team", "player"], how="left").fillna({"c_padv": 0.0, "c_pbat": 0.0, "c_steal": 0.0})
	predictive.BAT.update({"x1": "c_padv", "x2": "c_pbat", "x3": "c_steal"})
	core = [["c_lw_k"], ["c_lw_bb"], ["c_lw_hr"], ["c_lw_bipx", "c_lw_roe"], ["dp_raa"], ["fld_full"]]
	sets = {"A": core + [["c_br_err", "br_oth"]], "E": core + [["c_steal"], ["c_padv"]], "F": core + [["c_steal"], ["c_padv"], ["c_pbat"]]}
	wp = predictive.fit_weights(ps, "pit", predictive.PIT_SETS["A"])
	rpw = ps.season.map(b.rpw)
	weights = {}
	for v, groups in sets.items():
		wb = predictive.fit_weights(ps, "bat", groups)
		weights[v] = {k: round(x, 3) for k, x in wb.items() if k in ("c_br_err", "br_oth", "c_steal", "c_padv", "c_pbat")}
		ps[f"war_pos_pred{v}"] = kappa * (sum(w * ps[c] for c, w in wb.items()) + ps.posadj) / rpw + ps.rep_pos
		ps[f"war_pit_pred{v}"] = kappa * sum(w * ps[c] for c, w in wp.items()) / rpw + ps.rep_pit
	out["fitted carry-over weights (training seasons)"] = weights
	print(weights)
	ours = ps.rename(columns={"player": "pid"})
	r, f = sources.rwar(), sources.fwar()
	name_a = "ours predictive A (as in the report)"
	sysd = {"rWAR": (r, "war_pos", "war_pit", "pa", "ipouts"), "fWAR": (f, "war_pos", "war_pit", "pa", "ipouts"), name_a: (ours, "war_pos_predA", "war_pit_predA", "pa", "outs"),
		"ours predictive E (steals + slot-weighted presence)": (ours, "war_pos_predE", "war_pit_predE", "pa", "outs"), "ours predictive F (E + batter layer)": (ours, "war_pos_predF", "war_pit_predF", "pa", "outs")}
	evaluate_team.REFS.append(name_a)
	res, _ = e2(sysd, pd.read_parquet(DATA / "team_targets.parquet"))
	trows = []
	for key, t in res.items():
		horizon, target = key.split(" | ")
		for name in t.index:
			if name.startswith("baseline"):
				continue
			row = {"ahead": horizon, "target": target, "system": name, "rmse": t.rmse[name], "train_rmse": t.train_rmse[name]}
			for ref, short in (("rWAR", "rWAR"), ("fWAR", "fWAR"), (name_a, "A")):
				row[f"vs_{short}"] = f"{t[f'vs_{ref}'][name]:+.2f} ({t[f'vs_{ref}_lo'][name]:+.2f}, {t[f'vs_{ref}_hi'][name]:+.2f})"
			trows.append(row)
	tab = pd.DataFrame(trows)
	tab.to_csv(RES / "r4_presence_team_prediction.csv", index=False)
	print(tab.to_string())

	# ---- next-season player value, position players
	regb = reg.set_index("key_retro").key_bbref
	o = ps.assign(pid=ps.player.map(regb)).dropna(subset=["pid"]).groupby(["pid", "season"])[["war_pos_predA", "war_pos_predE", "war_pos_predF", "war_pos_seq", "pa"]].sum().reset_index()
	j = o.merge(r.groupby(["pid", "season"]).war_pos.sum().rename("r").reset_index(), on=["pid", "season"]).merge(f.groupby(["pid", "season"]).war_pos.sum().rename("f").reset_index(), on=["pid", "season"])
	j = j[j.pa >= 400]
	for c in ("war_pos_predA", "war_pos_predE", "war_pos_predF", "war_pos_seq", "r", "f"):
		j[c] = j[c] / j.pa * 600
	m = j.merge(j.assign(season=j.season - 1), on=["pid", "season"], suffixes=("", "_next"))
	m = m[m.season.isin(range(2015, 2024)) & (m.season != 2020) & (m.season + 1 != 2020) & (m.season + 1 <= 2023)]
	idx = RNG.integers(0, len(m), (2000, len(m)))
	prow = []
	for tname, tc in (("next rWAR", "r_next"), ("next fWAR", "f_next"), ("next ours (sequencing-neutral)", "war_pos_seq_next")):
		yv = m[tc].to_numpy()
		boot = {p: np.array([np.corrcoef(m[p].to_numpy()[i], yv[i])[0, 1] for i in idx]) for p in ("r", "f", "war_pos_predA", "war_pos_predE", "war_pos_predF")}
		for p, label in (("r", "rWAR"), ("f", "fWAR"), ("war_pos_predA", "ours A"), ("war_pos_predE", "ours E"), ("war_pos_predF", "ours F")):
			row = {"target": tname, "predictor": label, "n": len(m), "r": round(float(np.corrcoef(m[p], yv)[0, 1]), 3)}
			for ref, short in (("r", "rWAR"), ("f", "fWAR"), ("war_pos_predA", "A")):
				dd = boot[p] - boot[ref]
				row[f"minus_{short}"] = f"{np.corrcoef(m[p], yv)[0, 1] - np.corrcoef(m[ref], yv)[0, 1]:+.3f} ({np.percentile(dd, 2.5):+.3f}, {np.percentile(dd, 97.5):+.3f})"
			prow.append(row)
	pt = pd.DataFrame(prow)
	pt.to_csv(RES / "r5_presence_player_prediction.csv", index=False)
	print(pt.to_string())
	(RES / "r6_presence_summary.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps({k: v for k, v in out.items() if k != "Pete Crow-Armstrong"}, indent=1))


if __name__ == "__main__":
	main()
