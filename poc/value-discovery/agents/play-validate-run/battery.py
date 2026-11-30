"""Seam 4: catcher vs pitcher on steals, passed balls and wild pitches, against measured catcher pop time,
catcher arm, the leads pitchers allow (Statcast), and Savant's pitch-difficulty model for blocking.

Steals: every pure steal attempt of second base (event starts SB2/CS2, incl. caught stealing by pickoff
throws excluded) 2016-2025 except 2020. V = the attempt's dRE (offence view). V is regressed on
  catcher part: his season pop time to 2B, max-effort arm, exchange time (Savant poptime board)
  pitcher part: his season mean primary and secondary lead allowed on attempts (Savant pitcher running game),
                his throwing hand
  runner part : runner sprint speed (the offence's credit; defensive opponent context here)
The catcher's share of the battery's explained variance is the split that minimises misattributed credit.
Pre-declared: coefficients fitted on odd seasons, shares measured on even seasons.

Passed balls / wild pitches: per catcher-season (Savant blocking board 2018+), the events Retrosheet charges
him under each rule (PB only; PB + s x WP) against Savant's split of the same events into the catcher part
(actual minus expected PB+WP) and the pitcher part (expected, from pitch location/velocity/movement)."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.HERE / "results"
ODD, EVEN = [2017, 2019, 2021, 2023, 2025], [2016, 2018, 2022, 2024]


def num(x):
	return pd.to_numeric(x, errors="coerce")


def steals(d: pd.DataFrame, rep: dict) -> None:
	a = d[d.event.str.match(r"^(SB2|CS2)") & d.br1_pre.notna() & (d.season != 2020)].copy()
	a = a[~a.event.str.contains("SB3|SBH|CS3|CSH", regex=True)]
	sp = lib.speed().drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).spd
	pop = lib.savant_board("poptime")
	pop = pop.assign(pop2=num(pop.pop_2b_sba), arm=num(pop.maxeff_arm_2b_3b_sba), exch=num(pop.exchange_2b_3b_sba), npop=num(pop.pop_2b_sba_count))
	pop = pop[pop.npop >= 5].drop_duplicates(["pid", "season"]).set_index(["pid", "season"])
	prg = lib.savant_board("prg")
	prg = prg[prg.key_target_base.astype(str).isin(["All", "2B"])].sort_values("key_target_base").drop_duplicates(["pid", "season"], keep="last")
	prg = prg.assign(lead1=num(prg.r_primary_lead), lead2=num(prg.r_secondary_lead_sbx)).set_index(["pid", "season"])
	ki = lambda c: pd.MultiIndex.from_arrays([a[c], a.season])  # noqa: E731
	a["rs"] = sp.reindex(ki("br1_pre")).to_numpy()
	for c in ("pop2", "arm", "exch"):
		a[c] = pop[c].reindex(ki("f2")).to_numpy()
	for c in ("lead1", "lead2"):
		a[c] = prg[c].reindex(ki("pitcher")).to_numpy()
	out = {"n_attempts_all": int(len(a))}
	a = a.dropna(subset=["rs", "pop2", "arm", "exch", "lead1", "lead2"]).reset_index(drop=True)
	out["n_attempts_with_all_measures"] = int(len(a))
	out["sb_rate"] = float(a.event.str.startswith("SB").mean())
	for c in ("rs", "pop2", "arm", "exch", "lead1", "lead2"):
		a[c] = a[c] - a.groupby("season")[c].transform("mean")
	a["lhp"] = (a.pithand == "L").astype(float)
	parts = {"catcher": a[["pop2", "arm", "exch"]].to_numpy(), "pitcher": np.c_[a.lead1, a.lead2, a.lhp], "runner": a[["rs"]].to_numpy(),
		"ctx": lib.dummies(a, ["outs_pre", "season"], 1)}
	names = list(parts)
	X = np.hstack([np.ones((len(a), 1))] + [parts[n] for n in names])
	idx = np.cumsum([1] + [parts[n].shape[1] for n in names])
	y = a.dre.to_numpy()
	fit, ev = a.season.isin(ODD).to_numpy(), a.season.isin(EVEN).to_numpy()

	def shares(b, rows):
		comp = {n: X[rows, idx[i]:idx[i + 1]] @ b[idx[i]:idx[i + 1]] for i, n in enumerate(names) if n != "ctx"}
		yh = sum(comp.values())
		s = {n: float(np.cov(c, yh)[0, 1] / np.var(yh)) for n, c in comp.items()}
		s["catcher_share_of_battery"] = s["catcher"] / (s["catcher"] + s["pitcher"])
		return s

	b = lib.ols(X[fit], y[fit])
	out["coef"] = {k: float(v) for k, v in zip(["pop2_per_s", "arm_per_mph", "exch_per_s", "lead1_per_ft", "lead2_per_ft", "lhp", "runner_per_ftps"], b[1:8])}
	out["shares_test"] = shares(b, ev)
	out["shares_all"] = shares(lib.ols(X, y), np.ones(len(a), bool))
	rng = np.random.default_rng(5)
	g = pd.factorize(a.gid)[0]
	bs = []
	for _ in range(300):
		w = rng.poisson(1.0, g.max() + 1)[g].astype(float)
		bb = lib.ols(X[fit], y[fit], w[fit])
		bs.append([shares(bb, ev & (w > 0))["catcher_share_of_battery"]] + list(bb[1:8]))
	bs = np.array(bs)
	out["ci_catcher_share"] = [float(np.percentile(bs[:, 0], 2.5)), float(np.percentile(bs[:, 0], 97.5))]
	out["ci_coef"] = {k: [float(np.percentile(bs[:, i + 1], 2.5)), float(np.percentile(bs[:, i + 1], 97.5))] for i, k in enumerate(out["coef"])}
	# player-season checks: under each fixed catcher share c, credit per attempt vs own and partner measures
	ball = lib.ols(X, y)
	a["c_hat"] = X[:, idx[0]:idx[1]] @ ball[idx[0]:idx[1]]
	a["p_hat"] = X[:, idx[1]:idx[2]] @ ball[idx[1]:idx[2]]
	a["bat_hat"] = a.c_hat + a.p_hat
	cat = a.groupby(["f2", "season"]).agg(n=("dre", "size"), V=("dre", "sum"), c=("c_hat", "sum"), sys=("bat_hat", "sum"), pop=("pop2", "first"), plead=("lead2", "mean"))
	pit = a.groupby(["pitcher", "season"]).agg(n=("dre", "size"), V=("dre", "sum"), p=("p_hat", "sum"), sys=("bat_hat", "sum"), lead=("lead2", "first"), cpop=("pop2", "mean"))
	cr, pr = cat[cat.n >= 20], pit[pit.n >= 10]
	out["n_catcher_seasons"], out["n_pitcher_seasons"] = int(len(cr)), int(len(pr))
	out["corr_catcherV_vs_own_pop"] = lib.wcorr(cr.V / cr.n, cr["pop"], cr.n)
	out["corr_catcherV_vs_his_pitchers_lead"] = lib.wcorr(cr.V / cr.n, cr.plead, cr.n)
	out["corr_pitcherV_vs_own_lead"] = lib.wcorr(pr.V / pr.n, pr.lead, pr.n)
	out["corr_pitcherV_vs_his_catchers_pop"] = lib.wcorr(pr.V / pr.n, pr.cpop, pr.n)
	mis = {}
	for c in (0.0, 0.25, 0.5, 0.75, 1.0):
		e = np.r_[(c * cat.sys - cat.c).to_numpy(), ((1 - c) * pit.sys - pit.p).to_numpy()]
		mis[str(c)] = float(np.sqrt(np.mean(e ** 2)))
	out["rms_misattributed_runs_per_player_season_by_catcher_share"] = mis
	out["sd_catcher_steal_runs_season_at_c05"] = float((0.5 * cr.V).std())
	out["sd_runs_moved_c05_to_c1_catchers"] = float((0.5 * cr.V).std())
	rep["steals"] = out


def wp_pb(d: pd.DataFrame, rep: dict) -> None:
	blk = lib.savant_board("blocking")
	blk = blk.assign(pitches=num(blk.pitches), n=num(blk.n_pbwp), x=num(blk.x_pbwp), baa=num(blk.blocks_above_average), runs=num(blk.catcher_blocking_runs))
	blk = blk.dropna(subset=["pitches", "n", "x"])
	blk = blk[blk.pitches >= 1500].drop_duplicates(["pid", "season"]).set_index(["pid", "season"])
	ev = d[(d.season >= 2018) & (d.season != 2020)]
	val_pb = float(ev[ev.pb == 1].dre.mean())
	val_wp = float(ev[ev.wp == 1].dre.mean())
	c = ev.groupby(["f2", "season"]).agg(pb=("pb", "sum"), wp=("wp", "sum"))
	c = c.join(blk[["pitches", "n", "x", "baa", "runs"]].rename_axis(["f2", "season"]), how="inner")
	c["cpart"] = (c.n - c.x) / c.pitches * 1000  # catcher's own fault per 1,000 pitches (Savant)
	c["ppart"] = c.x / c.pitches * 1000  # difficulty of the pitches he caught (the pitchers')
	out = {"n_catcher_seasons": int(len(c)), "value_pb": val_pb, "value_wp": val_wp,
		"retro_pbwp_vs_savant_n_corr": lib.wcorr(c.pb + c.wp, c.n)}
	rules = {}
	for s in (0.0, 0.25, 0.5, 0.75, 1.0):
		ch = (c.pb + s * c.wp) / c.pitches * 1000
		Xr = np.c_[np.ones(len(c)), c.cpart, c.ppart]
		b = lib.ols(Xr, ch.to_numpy())
		rules[str(s)] = {"corr_with_catcher_part": lib.wcorr(ch, c.cpart), "corr_with_pitch_difficulty": lib.wcorr(ch, c.ppart),
			"slope_on_catcher_part": float(b[1]), "slope_on_pitch_difficulty": float(b[2])}
	out["rule_PB_plus_s_WP"] = rules
	# bootstrap the scorer rule (s=0) and the all-to-catcher rule (s=1) correlations over catchers
	cc = c.reset_index()
	for s in ("0.0", "1.0"):
		sv = float(s)
		ch = ((cc.pb + sv * cc.wp) / cc.pitches * 1000).to_numpy()
		out[f"ci_corr_catcher_part_s{s}"] = lib.cluster_boot(cc.f2.to_numpy(), lambda ix: lib.wcorr(ch[ix], cc.cpart.to_numpy()[ix]), B=400)
		out[f"ci_corr_difficulty_s{s}"] = lib.cluster_boot(cc.f2.to_numpy(), lambda ix: lib.wcorr(ch[ix], cc.ppart.to_numpy()[ix]), B=400)
	# runs moved per catcher-season: scorer rule (PB only) vs the Savant split (n - x) as charge, in runs
	val = (val_pb + val_wp) / 2
	c["scorer_runs"] = c.pb * val_pb
	c["model_runs"] = (c.n - c.x) * val
	c["all_runs"] = (c.pb + c.wp) * val
	out["sd_catcher_runs_scorer_rule"] = float(c.scorer_runs.std())
	out["sd_catcher_runs_savant_split"] = float(c.model_runs.std())
	out["sd_runs_moved_scorer_to_savant_split"] = float((c.scorer_runs - c.model_runs).std())
	out["mean_pb_per_season"], out["mean_wp_per_season"] = float(c.pb.mean()), float(c.wp.mean())
	out["corr_scorer_pb_vs_savant_baa"] = lib.wcorr(c.pb / c.pitches, -c.baa / c.pitches)
	rep["wp_pb"] = out


if __name__ == "__main__":
	d = lib.load(cols=["gid", "season", "event", "pitcher", "pithand", "f2", "br1_pre", "outs_pre", "dre", "wp", "pb"])
	rep: dict = {}
	steals(d, rep)
	print(json.dumps(rep, indent=1), flush=True)
	wp_pb(d, rep)
	(OUT / "battery.json").write_text(json.dumps(rep, indent=1, default=float))
	print(json.dumps(rep["wp_pb"], indent=1, default=float))
