"""Outliers step 3: contrast the outlier groups, then test every candidate trait on the whole
population, for repeatability, and for persistence, to guard against regression to the mean.

Inputs: scratch/teams.parquet (step 1), scratch/traits*.parquet (step 2), war-v2's game-level WAR,
target-principles' targets per half. 2020 is excluded from every list, contrast and fit (shown
separately in step 1's output). Fit 1998-2014, test 2015-2025 (ex 2020). Seed 20261130.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s3_analysis.py
Writes results/contrast.csv, results/population.csv, results/persistence.json, results/gapE.json,
results/cases.md, scratch/merged.parquet
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
sys.path.insert(0, str(AG / "war-v2"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402

SCR, RES = HERE / "scratch", HERE / "results"
KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)
NB = 2000

# trait -> (label, kind). kind: "mech" = part of the same games' record arithmetic (explains the gap
# in the same season by construction or nearly); "trait" = a team characteristic not built from results.
TRAITS = {
	"one_x": ("one-run wins above .500", "mech"),
	"xinn_x": ("extra-inning wins above .500", "mech"),
	"blow_x": ("blowout (5+) wins above .500", "mech"),
	"o_clutch": ("offence timing: WPA beyond leverage x runs (wins)", "mech"),
	"sp_clutch": ("starters' timing (wins)", "mech"),
	"pen_clutch": ("bullpen timing (wins)", "mech"),
	"pen_wpa": ("bullpen WPA (wins)", "mech"),
	"pen_lev": ("bullpen: wins from the leverage its run value came at", "mech"),
	"o_lev": ("offence: wins from the leverage its run value came at", "mech"),
	"o_risp_diff": ("hitting with RISP minus overall (on-base value/PA)", "mech"),
	"d_risp_diff": ("allowed with RISP minus overall", "mech"),
	"runs_per_br": ("runs per baserunner, offence", "mech"),
	"d_runs_per_br": ("runs per baserunner allowed", "mech"),
	"pen_align": ("bullpen alignment: best relievers in big spots (wins)", "trait"),
	"pen_runs": ("bullpen runs saved vs league", "trait"),
	"closer_v100": ("closer runs saved per 100 BF", "trait"),
	"closer_share_hi": ("closer's share of late high-leverage PA", "trait"),
	"pen_bf_share": ("bullpen share of batters faced", "trait"),
	"pen_li": ("bullpen mean leverage", "trait"),
	"n_pitchers": ("pitchers used", "trait"),
	"o_adv": ("share of PA with platoon advantage", "trait"),
	"d_adv": ("share of PA allowed with opponent platoon advantage", "trait"),
	"o_sub_share": ("PA by substitutes (pinch hitters, late subs)", "trait"),
	"o_sub_runs": ("substitutes' run value", "trait"),
	"lineups_per_game": ("distinct batting orders per game", "trait"),
	"slot_ob_corr": ("lineup slot vs on-base rate (more negative = best on-base at the top)", "trait"),
	"babip_allowed_rel": ("BABIP allowed minus league", "trait"),
	"t_fld": ("credited fielding runs (v2)", "trait"),
	"n_players": ("players used", "trait"),
	"movers_n": ("players who also played for another team that season", "trait"),
	"movers_war": ("WAR earned here by those players", "trait"),
	"top5_gshare": ("top-5 regulars' share of team games played", "trait"),
	"n_catchers10": ("catchers with 30+ innings caught", "trait"),
	"c1_share": ("main catcher's share of innings", "trait"),
	"continuity": ("share of PA+BF by last year's players", "trait"),
	"trips": ("home/road switches", "trait"),
	"dh_games": ("doubleheader games", "trait"),
	"pf": ("park factor", "trait"),
	"quality": ("team quality: v2 predicted wins - 81", "trait"),
	"t_posadj": ("positional adjustment runs in the team total", "trait"),
}


def rmse(x):
	return float(np.sqrt(np.mean(np.square(x))))


def corr(a, b):
	m = np.isfinite(a) & np.isfinite(b)
	return float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 3 else np.nan


def boot_corr(a, b, nb=NB):
	m = np.isfinite(a) & np.isfinite(b)
	a, b = a[m], b[m]
	bs = []
	for _ in range(nb):
		i = RNG.integers(0, len(a), len(a))
		bs.append(np.corrcoef(a[i], b[i])[0, 1])
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def derive(d: pd.DataFrame) -> pd.DataFrame:
	d = d.copy()
	for k in ("one", "xinn", "blow"):
		d[f"{k}_x"] = d[f"w_{k}"] - d[f"g_{k}"] / 2
	return d


def half_gaps() -> pd.DataFrame:
	"""Gap A and Gap E on odd and even calendar days, from game-level WAR and per-half targets."""
	gw = pd.read_parquet(SCR / "team_game_war.parquet")
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	lg = tp.League(tg)
	gw["half"] = gw.gid.str[9:11].astype(int) % 2
	tg["half"] = tg.gid.str[9:11].astype(int) % 2
	T = tp.targets(tg, lg, ["season", "team", "half"])[["g", "real", "N2x"]]
	w = gw.groupby(["season", "team", "half"]).war.sum().reindex(T.index)
	T["pred"] = (0.5 - v2.REP_WINPCT) * 162 + w * 162 / T.g
	T["gapA"] = T.real - T.pred
	T["gapE"] = T.N2x - T.pred
	return T.reset_index()


def main() -> None:
	teams = pd.read_parquet(SCR / "teams.parquet")
	tr = pd.read_parquet(SCR / "traits.parquet")
	d = teams.merge(tr, on=KEY, how="left")
	d = derive(d)
	d["quality"] = d.pred - 81
	d.to_parquet(SCR / "merged.parquet")
	m = d[d.season != 2020].reset_index(drop=True)
	lists = pd.read_csv(RES / "lists.csv")
	fit = (m.season <= 2014).to_numpy()
	test = (m.season >= 2015).to_numpy()

	# ---------------- B: group contrasts
	rows = []
	for gap in ("gapA", "gapE"):
		top = lists[lists.list == f"{gap}_top"][KEY].merge(m, on=KEY)
		bot = lists[lists.list == f"{gap}_bottom"][KEY].merge(m, on=KEY)
		for t, (lab, kind) in TRAITS.items():
			a, b = top[t].to_numpy(float), bot[t].to_numpy(float)
			a, b = a[np.isfinite(a)], b[np.isfinite(b)]
			sd = float(m[t].std())
			diff = a.mean() - b.mean()
			bs = [RNG.choice(a, len(a)).mean() - RNG.choice(b, len(b)).mean() for _ in range(NB)]
			pool = np.concatenate([a, b])
			perm = np.array([(lambda p: p[:len(a)].mean() - p[len(a):].mean())(RNG.permutation(pool)) for _ in range(NB)])
			rows.append({"gap": gap, "trait": t, "label": lab, "kind": kind, "top_mean": a.mean(), "bottom_mean": b.mean(), "pop_mean": float(m[t].mean()), "pop_sd": sd,
				"diff": diff, "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5), "diff_in_sd": diff / sd, "perm_p": float((np.abs(perm) >= abs(diff)).mean()),
				"top_z": (a.mean() - m[t].mean()) / sd, "bottom_z": (b.mean() - m[t].mean()) / sd})
	C = pd.DataFrame(rows)
	C.round(4).to_csv(RES / "contrast.csv", index=False)
	print("=== contrasts (top 12 minus bottom 12), |diff| >= 1 SD or p < .05")
	print(C[(C.perm_p < 0.05) | (C.diff_in_sd.abs() >= 1)][["gap", "trait", "kind", "top_mean", "bottom_mean", "diff", "lo", "hi", "diff_in_sd", "perm_p"]].round(3).to_string(index=False))
	print("traits tested per gap:", len(TRAITS), "expected p<.05 by chance per gap:", round(0.05 * len(TRAITS), 1))

	# ---------------- C + D: population, repeatability, prediction of other games
	H = half_gaps()
	h = H[H.season != 2020]
	to, te = (pd.read_parquet(SCR / f"traits_{x}.parquet") for x in ("odd", "even"))
	to, te = derive(to), derive(te)
	ho, he = h[h.half == 1].merge(to, on=KEY, suffixes=("", "_t")), h[h.half == 0].merge(te, on=KEY, suffixes=("", "_t"))
	oe = ho.merge(he, on=KEY, suffixes=("_o", "_e"))
	nxt = m[KEY + list(TRAITS) + ["gapA", "gapE"]].copy()
	nxt["season"] = nxt.season - 1
	yy = m.merge(nxt, on=KEY, suffixes=("", "_n"))
	yy = yy[yy.season != 2019]
	prow = []
	for gap in ("gapA", "gapE"):
		y = m[gap].to_numpy()
		for t, (lab, kind) in TRAITS.items():
			x = m[t].to_numpy(float)
			ok = np.isfinite(x)
			# fit slope on 1998-2014 (with team quality as a control, since over-spread tracks quality)
			X = np.column_stack([np.ones(ok.sum()), x[ok], m.quality.to_numpy()[ok]])
			fm = fit[ok]
			beta = np.linalg.lstsq(X[fm], y[ok][fm], rcond=None)[0]
			Xq = np.column_stack([np.ones(ok.sum()), m.quality.to_numpy()[ok]])
			bq = np.linalg.lstsq(Xq[fm], y[ok][fm], rcond=None)[0]
			tm = test[ok]
			e_full = y[ok][tm] - X[tm] @ beta
			e_q = y[ok][tm] - Xq[tm] @ bq
			# held-out share of gap variance explained beyond quality alone
			gain = 1 - np.sum(e_full ** 2) / np.sum(e_q ** 2)
			bs = []
			for _ in range(1000):
				i = RNG.integers(0, len(e_full), len(e_full))
				bs.append(1 - np.sum(e_full[i] ** 2) / np.sum(e_q[i] ** 2))
			r_test = boot_corr(x[ok][tm], y[ok][tm], 1000)
			rel_oe = corr(oe[t + "_o"].to_numpy(float), oe[t + "_e"].to_numpy(float)) if t + "_o" in oe else np.nan
			rel_yy = corr(yy[t].to_numpy(float), yy[t + "_n"].to_numpy(float))
			pred_oe = np.nan
			if t + "_o" in oe:
				# does the trait in odd-day games predict the gap in even-day games (and vice versa), averaged
				pred_oe = (corr(oe[t + "_o"].to_numpy(float), oe[gap + "_e"].to_numpy(float)) + corr(oe[t + "_e"].to_numpy(float), oe[gap + "_o"].to_numpy(float))) / 2
			pred_next = corr(yy[t].to_numpy(float), yy[gap + "_n"].to_numpy(float))
			prow.append({"gap": gap, "trait": t, "kind": kind, "slope_fit": beta[1], "r_fit": corr(x[ok][fm], y[ok][fm]), "r_test": r_test[0], "r_test_lo": r_test[1], "r_test_hi": r_test[2],
				"heldout_share_beyond_quality": gain, "share_lo": np.percentile(bs, 2.5), "share_hi": np.percentile(bs, 97.5),
				"rel_oddeven": rel_oe, "rel_year": rel_yy, "trait_odd_predicts_gap_even": pred_oe, "trait_predicts_next_gap": pred_next})
	P = pd.DataFrame(prow)
	P.round(4).to_csv(RES / "population.csv", index=False)
	print("=== population (fit 1998-2014, test 2015-2025)")
	print(P.round(3).to_string(index=False))

	# joint models on the population: mechanical record traits together; non-mechanical traits together
	js = {}
	for gap in ("gapA", "gapE"):
		for name, cols in (("mechanical", [t for t, v in TRAITS.items() if v[1] == "mech"]), ("team traits", [t for t, v in TRAITS.items() if v[1] == "trait" and t != "continuity"])):
			X = np.column_stack([np.ones(len(m))] + [m[c].fillna(m[c].mean()).to_numpy(float) for c in cols])
			beta = np.linalg.lstsq(X[fit], m[gap].to_numpy()[fit], rcond=None)[0]
			e = m[gap].to_numpy()[test] - X[test] @ beta
			y = m[gap].to_numpy()[test]
			bs = []
			for _ in range(1000):
				i = RNG.integers(0, len(e), len(e))
				bs.append(1 - np.sum(e[i] ** 2) / np.sum((y[i] - y[i].mean()) ** 2))
			js[f"{gap}: {name} ({len(cols)} traits) held-out R2 [lo, hi]"] = [round(1 - float(np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	# ---------------- E: persistence of the gap itself
	for gap in ("gapA", "gapE", "L_luck", "L_seq", "L_ctx"):
		js[f"year-to-year r of {gap} (all, 2019-20 and 2020-21 pairs out) [r, lo, hi]"] = boot_corr(yy[gap].to_numpy(float), yy[gap + "_n"].to_numpy(float)) if gap + "_n" in yy else None
	for c in ("L_luck", "L_seq", "L_ctx"):
		nx = m[KEY + [c]].copy()
		nx["season"] -= 1
		z = m[KEY + [c]].merge(nx, on=KEY, suffixes=("", "_n"))
		z = z[z.season != 2019]
		js[f"year-to-year r of {c} [r, lo, hi]"] = boot_corr(z[c].to_numpy(float), z[c + "_n"].to_numpy(float))
	js["odd/even-day r of gapA [r, lo, hi]"] = boot_corr(oe.gapA_o.to_numpy(), oe.gapA_e.to_numpy())
	js["odd/even-day r of gapE [r, lo, hi]"] = boot_corr(oe.gapE_o.to_numpy(), oe.gapE_e.to_numpy())
	for lst in lists.list.unique():
		gap = lst.split("_")[0]
		k = lists[lists.list == lst][KEY]
		z = k.merge(yy[KEY + [gap, gap + "_n", "continuity_n"]], on=KEY)
		bs = [z.iloc[RNG.integers(0, len(z), len(z))][gap + "_n"].mean() for _ in range(NB)]
		same = z[z.continuity_n >= 0.70]
		js[f"{lst}: n with next season, mean gap this season, mean next season [lo, hi], same-core (70%+ of PA/BF kept) n and next mean"] = [len(z), round(z[gap].mean(), 2), round(z[gap + "_n"].mean(), 2), round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2), len(same), round(same[gap + "_n"].mean(), 2) if len(same) else None]
	(RES / "persistence.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps(js, indent=1))

	# ---------------- G: what Gap E is made of (exact split)
	c = pd.read_parquet(AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	conv = d.season.map(1.0 / (c.rpw + c.r_hi * c.b_struct))
	raa162 = (d.t_off + d.t_pit + d.t_fld + d.t_posadj) * 162 / d.g
	d["E_conv"] = d.N2x - 81 - conv * d.n_rd162  # PythagenPat's curve vs v2's straight runs-to-wins line
	d["E_runs"] = conv * (d.n_rd162 - raa162)  # neutral BaseRuns+ run differential vs credited runs above average
	d["E_rep"] = d.gapE - d.E_conv - d.E_runs  # replacement handed out per team-game: 0 by construction
	d["E_posadj"] = -conv * d.t_posadj * 162 / d.g  # positional adjustments do not net to zero per team
	d["E_runs_ex_pos"] = d.E_runs - d.E_posadj
	m = d[d.season != 2020]
	gE = {"SD per 162 (ex 2020)": {k: round(float(m[k].std()), 3) for k in ("gapE", "E_conv", "E_runs", "E_posadj", "E_runs_ex_pos", "E_rep")},
		"corr with gapE": {k: round(corr(m[k].to_numpy(), m.gapE.to_numpy()), 3) for k in ("E_conv", "E_runs", "E_posadj", "E_runs_ex_pos")}}
	for k in ("pf", "quality", "n_rpg", "t_posadj", "dh_games"):
		gE[f"corr(gapE, {k}) [r, lo, hi]"] = boot_corr(m[k].to_numpy(float), m.gapE.to_numpy())
		gE[f"corr(E_runs_ex_pos, {k}) [r, lo, hi]"] = boot_corr(m[k].to_numpy(float), m.E_runs_ex_pos.to_numpy())
		gE[f"corr(E_conv, {k}) [r, lo, hi]"] = boot_corr(m[k].to_numpy(float), m.E_conv.to_numpy())
	fr = m.groupby("team").gapE.agg(["mean", "size"])
	gE["franchise mean gapE, most negative 5 and most positive 5 (28 seasons, wins/162)"] = {**fr["mean"].nsmallest(5).round(2).to_dict(), **fr["mean"].nlargest(5).round(2).to_dict()}
	gE["share of gapE variance between franchises (one-way, ex 2020)"] = round(float(m.groupby("team").gapE.transform("mean").var() / m.gapE.var()), 3)
	# expected between-franchise share under no franchise effect: ~ 1/27 of variance (27-28 seasons per team)
	sh = []
	for _ in range(500):
		p = m.gapE.sample(frac=1, random_state=int(RNG.integers(1e9))).to_numpy()
		sh.append(pd.Series(p).groupby(m.team.to_numpy()).transform("mean").var() / p.var())
	gE["same share with franchise labels shuffled (mean, 97.5%)"] = [round(float(np.mean(sh)), 3), round(float(np.percentile(sh, 97.5)), 3)]
	(RES / "gapE.json").write_text(json.dumps(gE, indent="\t") + "\n")
	print(json.dumps(gE, indent=1))
	d.to_parquet(SCR / "merged.parquet")

	# ---------------- cases: one compact profile per outlier team (all four lists)
	z = {t: (d[t] - m[t].mean()) / m[t].std() for t in TRAITS if t in d}
	lines = ["# Outlier team-seasons: profiles", "", "Generated by s3_analysis.py. Wins per 162. gapA = actual − v2 credited; gapE = neutral expected (N2x) − v2 credited.",
		"Exact split: gapA = luck (actual − Pythagorean) + sequencing (Pythagorean − BaseRuns+) + park/schedule (BaseRuns+ − neutral) + gapE.",
		"gapE = conversion (Pythagorean curve vs straight line) + runs (neutral BaseRuns+ runs vs credited runs; positional adjustment shown inside).", ""]
	for lst in lists.list.unique():
		lines += [f"## {lst}", ""]
		for _, r in lists[lists.list == lst].iterrows():
			x = d[(d.season == r.season) & (d.team == r.team)].iloc[0]
			i = x.name
			flags = sorted(((float(z[t].loc[i]), t) for t in TRAITS if t in z and np.isfinite(z[t].loc[i])), key=lambda q: -abs(q[0]))[:5]
			lines.append(f"**{int(x.season)} {x.team}** {int(x.wins)}-{int(round(x.g - x.wins))}; credited {x.pred:.1f}, actual {x.real:.1f}, neutral expected {x.N2x:.1f}; gapA {x.gapA:+.1f} = luck {x.L_luck:+.1f} + sequencing {x.L_seq:+.1f} + park/schedule {x.L_ctx:+.1f} + gapE {x.gapE:+.1f} (conversion {x.E_conv:+.1f}, runs {x.E_runs:+.1f} of which positional {x.E_posadj:+.1f}).  ")
			lines.append(f"One-run {int(x.w_one)}-{int(x.g_one - x.w_one)}, extra innings {int(x.w_xinn)}-{int(x.g_xinn - x.w_xinn)}, blowouts {int(x.w_blow)}-{int(x.g_blow - x.w_blow)}. Timing wins: offence {x.o_clutch:+.1f}, starters {x.sp_clutch:+.1f}, bullpen {x.pen_clutch:+.1f}; bullpen alignment {x.pen_align:+.1f}, bullpen runs saved {x.pen_runs:+.0f}, closer {x.closer_v100:+.1f} runs/100 BF.  ")
			lines.append(f"RISP minus overall: offence {x.o_risp_diff:+.3f}, allowed {x.d_risp_diff:+.3f}; runs per baserunner {x.runs_per_br:.3f} / allowed {x.d_runs_per_br:.3f}. Platoon advantage {x.o_adv:.2f}; subs' PA {x.o_sub_share:.3f}; players used {int(x.n_players)}; movers {x.movers_n:.0f} ({x.movers_war:+.1f} WAR here); top-5 games share {x.top5_gshare:.2f}; continuity {x.continuity:.2f}; park factor {x.pf:.3f}.  ")
			lines.append("Most unusual traits (z vs all team-seasons): " + "; ".join(f"{t} {q:+.1f}" for q, t in flags) + "")
			lines.append("")
	(RES / "cases.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
	main()
