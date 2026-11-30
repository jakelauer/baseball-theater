"""Stage 5: does the credit travel with the player? (owner correction: player-level test)

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/followup.py

Each starter carries his rate from the PREVIOUS season (a rate carried over, never WAR credited to the
new team). The day's lineup sum is split into three piles: starters who were with this club last season
(stayers), starters who were in the majors elsewhere (movers), and starters with no prior season (new).
The team's game result, within team-season, is regressed on the piles. If a credit is truly the player's
own, the movers' slope should match the stayers' slope: his teammates, park and coaches all changed.
A credit that is partly his old team's (e.g. a share of team defence) shows a lower slope for movers.
Ballast chosen on 1999-2014; reported on 2015-2025 (2021 uses 2019 as its previous season; 2020 dropped).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import PHI, RES, SEASONS, Boot, Credit, Data, demean, prior_mean, rate

FR = {"MON": "WAS", "FLO": "MIA", "ATH": "OAK"}
KB = (100, 200, 400, 800, 1600, 3200)
KP = (100, 200, 400, 800, 1600, 3200, 6400)
KF = (1000, 2000, 4000, 8000, 16000, 32000)


def main() -> None:
	d = Data()
	g = d.g
	ca = Credit(d, mode="all")
	meta = json.loads((RES / "referee_meta.json").read_text())
	a_off, a_def = meta["schedule_coef"]["off"], meta["schedule_coef"]["def"]
	dm = lambda v: demean(np.asarray(v, dtype=float), d.gts)
	so, sd = d.lgPA[d.gs] * g.opp_def_rate.to_numpy(), d.lgBF[d.gs] * g.opp_off_rate.to_numpy()
	Y_off, Y_def = dm(g.y_off.to_numpy() - a_off * so), dm(g.y_def.to_numpy() - a_def * sd)
	Ybr, Ybip, Ycat = dm(g.y_br), dm(g.y_bip), dm(g.y_cat)
	Ynon = dm(g.y_pit.to_numpy() - g.y_bip.to_numpy() - a_def * sd)
	prev = d.gs - 1
	valid = prev >= 0
	prev = np.clip(prev, 0, None)
	tr, te = d.train & valid, d.test & valid
	bt = Boot(d.gts, te)

	# who was where last season
	fr_codes = {t: i for i, t in enumerate(sorted({FR.get(t, t) for t in g.team.unique()}))}
	NFR = len(fr_codes)
	has = np.zeros((d.NS, d.NP), dtype=bool)
	withteam = set()
	ts_fr = np.array([fr_codes[FR.get(t, t)] for t in d.ts_index.get_level_values("team")])
	for t in (d.bat, d.pit, d.fld):
		has[t.s.to_numpy(), t.p.to_numpy()] = True
		withteam.update(np.unique((t.s.to_numpy().astype(np.int64) * NFR + ts_fr[t.ts.to_numpy()]) * d.NP + t.p.to_numpy()).tolist())
	withteam = np.array(sorted(withteam))
	gfr = ts_fr[d.gts]

	def classes(pcol: np.ndarray) -> np.ndarray:
		"""0 stayer, 1 mover, 2 new, for each game's starter in this column."""
		key = (prev.astype(np.int64) * NFR + gfr) * d.NP + pcol
		stay = np.isin(key, withteam)
		was = has[prev, pcol]
		return np.where(stay, 0, np.where(was, 1, 2))

	rows = []

	def run(label, target, builder, grid, note=""):
		"""builder(k) -> [n,3] piles. Pick k on train by fit of the total at slope 1."""
		def score(k):
			x = dm(builder(k).sum(1))
			return 1 - ((target[tr] - x[tr]) ** 2).sum() / (target[tr] ** 2).sum()
		k = max(grid, key=score)
		X = dm(builder(k))
		r = bt.multi(X, target)
		tot = bt.slope(X.sum(1), target)
		diff = r["_bb"][:, 1] - r["_bb"][:, 0]
		rows.append({"credit": label, "ballast": k, "slope_all": f"{tot['beta']:+.2f} ({tot['lo']:+.2f}, {tot['hi']:+.2f})",
			"slope_stayers": f"{r['beta'][0]:+.2f} ({r['lo'][0]:+.2f}, {r['hi'][0]:+.2f})", "slope_movers": f"{r['beta'][1]:+.2f} ({r['lo'][1]:+.2f}, {r['hi'][1]:+.2f})",
			"movers_minus_stayers": f"{r['beta'][1] - r['beta'][0]:+.2f} ({np.percentile(diff, 2.5):+.2f}, {np.percentile(diff, 97.5):+.2f})",
			"sd_x_stay": round(float(X[te, 0].std()), 3), "sd_x_move": round(float(X[te, 1].std()), 3), "note": note})
		print(rows[-1], flush=True)

	def bat_builder(col):
		V, PA = ca.bV[col][:, :, 0], ca.bPA[:, :, 0]
		m = prior_mean(ca.bV[col], ca.bPA, d, 150)
		cls = [classes(d.B[:, j]) for j in range(9)]
		def b(k):
			R = rate(V, PA, k, m)
			X = np.zeros((len(g), 3))
			for j in range(9):
				v = np.where(d.BPOS[:, j] == 1, 0.0, R[prev, d.B[:, j]] * d.expPA[d.gs, j])
				np.add.at(X, (np.arange(len(g)), cls[j]), v)
			return X
		return b

	def sp_builder(design, phi=PHI):
		V, BF, _, _ = ca.pit(design, phi)
		V, BF = V[:, :, 0], BF[:, :, 0]
		m = prior_mean(V[:, :, None], BF[:, :, None], d, 200)
		cls = classes(d.SP)
		e = d.lgSPBF[d.gs]
		def b(k):
			R = rate(V, BF, k, m)
			X = np.zeros((len(g), 3))
			X[np.arange(len(g)), cls] = R[prev, d.SP] * e
			return X
		return b

	def fld_builder(design, positions):
		V, O = ca.fld(design, PHI)
		V, O = V[..., 0], O[..., 0]
		m = prior_mean(V[..., None], O[..., None], d, 1000)
		cls = {pos: classes(d.F[:, pos - 2]) for pos in positions}
		def b(k):
			R = rate(V, O, k, m)
			X = np.zeros((len(g), 3))
			for pos in positions:
				j = pos - 2
				np.add.at(X, (np.arange(len(g)), cls[pos]), R[prev, d.F[:, j], j] * d.expOuts[d.gs, j])
			return X
		return b

	run("batting + baserunning, sequencing-neutral (ours)", Y_off, bat_builder("off_lw"), KB)
	run("batting + baserunning, RE24 context", Y_off, bat_builder("off_ctx"), KB)
	run("batting events only", Y_off, bat_builder("off_nobr"), KB)
	run("baserunning, credited to the runner", Ybr, bat_builder("br_raa"), KB, "target = team baserunning residual")
	run("baserunning residual, credited to the batter", Ybr, bat_builder("bq_raa"), KB, "target = team baserunning residual")
	run("starter, ours sequencing-neutral (phi 0.465)", Y_def, sp_builder("seq"), KP)
	run("starter, ours with phi = 0 (keeps all of his team's ball-in-play results)", Y_def, sp_builder("seq", 0.0), KP)
	run("starter, ours with phi = 1 (his team's ball-in-play rate fully removed)", Y_def, sp_builder("seq", 1.0), KP)
	run("starter, FanGraphs-design (K/BB/HR only)", Y_def, sp_builder("fip"), KP)
	run("starter, Baseball-Reference-design (runs less team fielding)", Y_def, sp_builder("ra"), KP)
	run("starter, K/BB/HR + batted-ball type", Ynon, sp_builder("nonbip"), KP, "target = non-residual part of defence")
	run("starter, own ball-in-play residual vs his team", Ybip, sp_builder("bipres"), KP, "target = ball-in-play residual")
	run("fielders 3-9, full plays-made rating", Ybip, fld_builder("tz", range(3, 10)), KF, "target = ball-in-play residual")
	run("fielders 3-9, ours (phi x (plays-made + team slack))", Ybip, fld_builder("seq", range(3, 10)), KF, "target = ball-in-play residual; the slack is a share of the OLD team's unexplained pot")
	run("catcher running game (steals, passed balls)", Ycat, fld_builder("cat", [2]), KF, "target = team running-game value")
	t = pd.DataFrame(rows)
	t.to_csv(RES / "t8_follow_the_player.csv", index=False)
	print(t.T.to_string())
	print("games test", int(te.sum()), "team-seasons", len(bt.u))


if __name__ == "__main__":
	main()
