"""adv-kcontact: two-strike contact priced with Savant public pitch files 2023-2025 (regular season).

Part 1 (league): on pitches thrown with two strikes, the run value (Savant delta_run_exp, the change in run
expectancy incl. count) of each terminal kind: strikeout, ball in play (all, incl. hits), non-hit ball in play;
and the value of a two-strike foul (0 by construction: count unchanged). The "convert one whiff into contact"
price = [f * 0 + (1 - f) * BIP] - K, where f = share of two-strike contact that is fouled off. Standardised over
the ball count (0-3) of two-strike swings. Bootstrap over games (200).
Part 2 (hitters, pre-declared: fit 2023-2024, confirm 2025; 2-strike approach from bat tracking only 2024-2025):
per hitter-season (>= 150 two-strike swings and >= 150 earlier-count swings):
  protect_c  = 2-strike contact rate - earlier contact rate (contact = foul or in play, per swing)
  protect_s  = 2-strike mean swing length - earlier mean swing length (2024-2025 only)
  xq_drop    = mean xwOBA (speed-angle) of 2-strike balls in play - same for earlier balls in play
  y          = runs per PA that reached two strikes (sum of delta_run_exp from the first 2-strike pitch on)
Regression of y on the approach measure with controls for earlier-count talent (xwOBAcon, contact rate,
earlier-count run value per PA). Bootstrap over hitters.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a6_savant.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SAV = HERE.parents[1] / "data" / "savant_pitch"
rng = np.random.default_rng(23)
COLS = ["game_pk", "at_bat_number", "pitch_number", "batter", "balls", "strikes", "description", "events", "delta_run_exp", "estimated_woba_using_speedangle", "swing_length", "game_type"]
SWING = {"swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play"}
WHIFF = {"swinging_strike", "swinging_strike_blocked"}
HITS = {"single", "double", "triple", "home_run"}


def load(y):
	d = pd.read_parquet(SAV / f"{y}.parquet", columns=COLS)
	d = d[d.game_type == "R"].drop(columns="game_type")
	d["season"] = y
	return d


def part1(d):
	t = d[d.strikes == 2].copy()
	sw = t[t.description.isin(SWING)]
	g, games = pd.factorize(sw.game_pk)
	ng = len(games)
	kinds = {
		"K_swinging": sw.events.isin(["strikeout", "strikeout_double_play"]) & sw.description.isin(WHIFF | {"foul_tip"}),
		"BIP_all": sw.description == "hit_into_play",
		"BIP_nonhit": (sw.description == "hit_into_play") & ~sw.events.isin(HITS),
		"foul": sw.description == "foul",
	}
	b = sw.balls.clip(0, 3).to_numpy()
	w = np.bincount(b, minlength=4) / len(b)
	S, N = {}, {}
	rv = sw.delta_run_exp.fillna(0).to_numpy()
	for k, m in kinds.items():
		m = m.to_numpy()
		key = g[m] * 4 + b[m]
		S[k] = np.bincount(key, rv[m], minlength=ng * 4).reshape(ng, 4)
		N[k] = np.bincount(key, minlength=ng * 4).reshape(ng, 4).astype(float)

	def stat(gw):
		mean = {k: (gw @ S[k]) / np.maximum(gw @ N[k], 1e-9) for k in kinds}
		f = (gw @ N["foul"]) / np.maximum(gw @ N["foul"] + gw @ N["BIP_all"], 1e-9)
		conv = f * 0 + (1 - f) * mean["BIP_all"] - mean["K_swinging"]
		return np.array([w @ mean["K_swinging"], w @ mean["BIP_all"], w @ mean["BIP_nonhit"], w @ (mean["BIP_all"] - mean["K_swinging"]), w @ (mean["BIP_nonhit"] - mean["K_swinging"]), w @ f, w @ conv])

	o = stat(np.ones(ng))
	bs = np.array([stat(np.bincount(rng.integers(0, ng, ng), minlength=ng).astype(float)) for _ in range(200)])
	names = ["K (swinging) run value", "two-strike BIP (all) run value", "two-strike non-hit BIP run value", "BIP all minus K", "non-hit BIP minus K", "foul share of two-strike contact", "convert one whiff into contact (foul or BIP mix) minus K"]
	return {n: [round(float(o[i]), 4), round(float(np.percentile(bs[:, i], 2.5)), 4), round(float(np.percentile(bs[:, i], 97.5)), 4)] for i, n in enumerate(names)}


def hitters(d):
	d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"])
	pa = ["game_pk", "at_bat_number"]
	d["two"] = d.strikes == 2
	d["reach2"] = d.groupby(pa).two.transform("max")
	d["swing"] = d.description.isin(SWING)
	d["contact"] = d.description.isin(SWING - WHIFF)
	d["bip"] = d.description == "hit_into_play"
	d["rv"] = d.delta_run_exp.fillna(0)
	rows = []
	for (y, bat), x in d.groupby(["season", "batter"]):
		s2, s0 = x[x.two & x.swing], x[~x.two & x.swing]
		if len(s2) < 150 or len(s0) < 150:
			continue
		n2pa = x[x.reach2].groupby(pa).ngroups
		n0pa = x.groupby(pa).ngroups
		b2, b0 = x[x.two & x.bip], x[~x.two & x.bip]
		rows.append({"season": y, "batter": bat, "protect_c": s2.contact.mean() - s0.contact.mean(), "protect_s": s2.swing_length.mean() - s0.swing_length.mean(),
			"xq2": b2.estimated_woba_using_speedangle.mean(), "xq0": b0.estimated_woba_using_speedangle.mean(), "c0": s0.contact.mean(), "c2": s2.contact.mean(),
			"y": x[x.two].rv.sum() / n2pa, "early": x[~x.two].rv.sum() / n0pa, "n2pa": n2pa})
	return pd.DataFrame(rows)


def reg(h, xcol, era):
	x = h.dropna(subset=[xcol, "xq0", "c0", "early", "y"])
	cols = [xcol, "xq0", "c0", "early"]
	X = np.column_stack([np.ones(len(x))] + [(x[c] - x[c].mean()) / x[c].std() for c in cols])
	y = x.y.to_numpy()
	b = np.linalg.lstsq(X, y, rcond=None)[0]
	bs = [np.linalg.lstsq(X[k], y[k], rcond=None)[0][1] for k in (rng.integers(0, len(y), len(y)) for _ in range(1000))]
	xd = x.xq2 - x.xq0
	return {"n_hitter_seasons": int(len(x)), "slope runs per 2-strike PA per SD of approach (talent controlled)": [round(float(b[1]), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)],
		"sd_of_approach": round(float(x[xcol].std()), 4), "corr approach vs xwOBAcon drop at 2 strikes": round(float(np.corrcoef(x[xcol], xd)[0, 1]), 3),
		"corr approach vs 2-strike contact rate": round(float(np.corrcoef(x[xcol], x.c2)[0, 1]), 3), "mean xwOBAcon drop at 2 strikes": round(float(xd.mean()), 4)}


if __name__ == "__main__":
	out = {}
	for y in (2023, 2024, 2025):
		d = load(y)
		out[f"part1 {y}"] = part1(d)
		print(y, out[f"part1 {y}"], flush=True)
		h = hitters(d)
		h.to_parquet(HERE / "scratch" / f"sav_h_{y}.parquet", index=False)
		del d
	H = pd.concat([pd.read_parquet(HERE / "scratch" / f"sav_h_{y}.parquet") for y in (2023, 2024, 2025)])
	out["part2 contact-protect, fit 2023-2024"] = reg(H[H.season <= 2024], "protect_c", "fit")
	out["part2 contact-protect, confirm 2025"] = reg(H[H.season == 2025], "protect_c", "test")
	out["part2 swing-length-protect, 2024 (fit)"] = reg(H[H.season == 2024], "protect_s", "fit")
	out["part2 swing-length-protect, 2025 (confirm)"] = reg(H[H.season == 2025], "protect_s", "test")
	for k, v in out.items():
		print(k, v)
	(HERE / "results" / "a6_savant.json").write_text(json.dumps(out, indent=1))
