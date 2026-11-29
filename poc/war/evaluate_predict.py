"""The headline tests after the owner's direction: expected wins as the target, prediction first.

E1 (descriptive, secondary): replacement wins + summed player WAR against the team's
   EXPECTED wins in the same season (PythagenPat on real runs; BaseRuns; third-order
   style), instead of its real wins. Shows which systems' apparent accuracy against real
   wins was the absorption of sequencing and timing luck.
E2 (predictive, the headline): next season's team expected wins, one and two seasons
   ahead, from past player WAR rates and the target season's real playing time. Every
   system goes through the same three-season weighted rate with ballast tuned on training
   seasons, and the same fitted intercept and two slopes. Real wins are reported as a
   secondary target.
E3 (predictive, players): how well each system's rate this season foretells the player's
   rate next season in EVERY system's terms (so no system is only graded on itself).
E4 Aggregated real wins: with team-seasons pooled into ten bins by predicted wins, luck
   averages out; the calibration slope and the bin-mean error are an honest use of real wins.

Training seasons end in 2014. Held out: 2015-2023 (FanGraphs data ends 2023), 2020
excluded as a target and as a base season for one-year-ahead pairs.
Significance = a 95% paired-bootstrap interval of the RMSE difference that excludes zero.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import DATA, RES, TRAIN_END
from evaluate_team import REP, boot_rmse

RNG = np.random.default_rng(41)
TEST = [y for y in range(2015, 2024) if y != 2020]
TARGETS = {"expected wins: BaseRuns": "w_bsr", "expected wins: third-order style": "w_third", "expected wins: PythagenPat on real runs": "w_pyth", "real wins (secondary)": "w"}
GRID = (50, 100, 200, 300, 450, 600, 900)


def systems(ps: pd.DataFrame) -> dict[str, tuple[pd.DataFrame, str, str, str, str]]:
	ours = ps.rename(columns={"player": "pid"})
	r, f = sources.rwar(), sources.fwar()
	return {
		"rWAR": (r, "war_pos", "war_pit", "pa", "ipouts"),
		"fWAR": (f, "war_pos", "war_pit", "pa", "ipouts"),
		"ours predictive A (classic components, weighted)": (ours, "war_pos_predA", "war_pit_predA", "pa", "outs"),
		"ours predictive B (A + pressure split)": (ours, "war_pos_predB", "war_pit_predB", "pa", "outs"),
		"ours predictive C (B + situational + clutch)": (ours, "war_pos_predC", "war_pit_predC", "pa", "outs"),
		"ours predictive D (B + sample-size weights)": (ours, "war_pos_predD", "war_pit_predD", "pa", "outs"),
		"ours neutral + FIP (fWAR design replica)": (ours, "war_pos_lw", "war_pit_fip", "pa", "outs"),
		"ours sequencing-neutral (descriptive)": (ours, "war_pos_seq", "war_pit_seq", "pa", "outs"),
		"ours context RE24 (descriptive)": (ours, "war_pos_ctx", "war_pit_ctx", "pa", "outs"),
		"ours context + 0.5 timing (descriptive)": (ours, "war_pos_t50", "war_pit_t50", "pa", "outs"),
		"ours context + 1.0 timing (descriptive)": (ours, "war_pos_t100", "war_pit_t100", "pa", "outs"),
	}


def e1(sysd: dict, tg: pd.DataFrame) -> dict[str, pd.DataFrame]:
	tg = tg.set_index(["season", "team"])
	per162 = 162 / tg.g
	season = tg.index.get_level_values("season")
	train, test = season <= TRAIN_END, season.isin(TEST)
	pred = pd.DataFrame({name: (((0.5 - REP) * tg.g + df.groupby(["season", "team"])[[wp, wq]].sum().sum(axis=1).reindex(tg.index)) * per162) for name, (df, wp, wq, _, _) in sysd.items()})
	out = {}
	for tname, col in TARGETS.items():
		y = tg[col] * per162
		raw = pred.sub(y, axis=0)[test].dropna()
		cal = {}
		for c in pred.columns:
			ok = train & pred[c].notna().to_numpy()
			slope, icpt = np.polyfit(pred[c][ok], y[ok], 1)
			cal[c] = icpt + slope * pred[c] - y
		cal = pd.DataFrame(cal)[test].dropna()
		a, c2 = boot_rmse(raw), boot_rmse(cal)
		t = pd.DataFrame({"rmse_as_published": a.rmse, "rmse_calibrated": c2.rmse, "lo": c2.lo, "hi": c2.hi, "cal_vs_rWAR": c2.vs_rWAR, "cal_vs_rWAR_lo": c2.vs_rWAR_lo, "cal_vs_rWAR_hi": c2.vs_rWAR_hi,
			"cal_vs_fWAR": c2.vs_fWAR, "cal_vs_fWAR_lo": c2.vs_fWAR_lo, "cal_vs_fWAR_hi": c2.vs_fWAR_hi})
		t.loc[[i for i in t.index if "predictive" in i], "rmse_as_published"] = np.nan  # shrunk on purpose; only the calibrated number means anything
		out[tname] = t
	return out


def marcel_team(df: pd.DataFrame, war: str, pt: str, k: float, horizon: int) -> pd.Series:
	"""Team total of (target-season playing time x player's past WAR rate). The rate uses the
	three seasons ending `horizon` seasons before the target, weighted 5/4/3, with `k`
	units of replacement-level ballast."""
	py = df.groupby(["pid", "season"])[[war, pt]].sum().reset_index()
	frames = []
	for i, w in enumerate((5, 4, 3)):
		x = py.copy()
		x["season"] = x.season + horizon + i
		x["num"], x["den"] = w * x[war], w * x[pt]
		frames.append(x[["pid", "season", "num", "den"]])
	s = pd.concat(frames).groupby(["pid", "season"]).sum().reset_index()
	s["rate"] = (s.num / (s.den + 4.0 * k)).replace([np.inf, -np.inf], 0.0).fillna(0.0)
	x = df[["pid", "season", "team", pt]].merge(s[["pid", "season", "rate"]], on=["pid", "season"], how="left")
	x["proj"] = x[pt] * x.rate.fillna(0.0)
	return x.groupby(["season", "team"]).proj.sum()


def e2(sysd: dict, tg: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], dict]:
	tg = tg.set_index(["season", "team"])
	season = tg.index.get_level_values("season")
	out, settings = {}, {}
	cache: dict = {}
	for horizon in (1, 2):
		train = season.isin(range(2000 + horizon + 2, TRAIN_END + 1))
		# held-out targets whose base seasons are all after training and are not the short 2020 season
		test = season.isin([y for y in TEST if y - horizon > TRAIN_END and y - horizon != 2020])
		for tname, col in TARGETS.items():
			y = (tg[col] * 162 / tg.g).to_numpy()
			errs = {}
			for name, (df, wp, wq, ptb, ptp) in sysd.items():
				parts = []
				for war, pt in ((wp, ptb), (wq, ptp)):
					best = None
					for k in GRID:
						key = (name, war, k, horizon)
						if key not in cache:
							cache[key] = marcel_team(df, war, pt, k, horizon).reindex(tg.index).to_numpy()
						p = cache[key]
						ok = train & ~np.isnan(p)
						c = np.corrcoef(p[ok], y[ok])[0, 1]
						if best is None or c > best[0]:
							best = (c, k, p)
					parts.append(best)
				X = np.column_stack([np.ones(len(y)), parts[0][2], parts[1][2]])
				ok = train & ~np.isnan(X).any(axis=1)
				beta, *_ = np.linalg.lstsq(X[ok], y[ok], rcond=None)
				errs[name] = X @ beta - y
				settings[f"h{horizon} | {tname} | {name}"] = {"ballast_pa": parts[0][1], "ballast_outs": parts[1][1], "const_pos_pit": [round(float(v), 3) for v in beta]}
			prev = tg[col].groupby("team").shift(horizon) * 162 / tg.g.groupby("team").shift(horizon)
			p = prev.to_numpy()
			ok = train & ~np.isnan(p)
			slope, icpt = np.polyfit(p[ok], y[ok], 1)
			errs["baseline: the team's own figure " + ("last season" if horizon == 1 else "two seasons ago")] = icpt + slope * p - y
			e = pd.DataFrame(errs, index=tg.index)
			res = boot_rmse(e[test].dropna())
			res["n"] = int(e[test].dropna().shape[0])
			res["train_rmse"] = np.sqrt((e[train].dropna() ** 2).mean()).round(2)
			out[f"{horizon} season{'s' if horizon > 1 else ''} ahead | {tname}"] = res
	return out, settings


def e3(ps: pd.DataFrame) -> pd.DataFrame:
	reg = sources.register().set_index("key_retro").key_bbref
	o = ps.assign(pid=ps.player.map(reg)).dropna(subset=["pid"])
	cols = ["war_pos_predD", "war_pit_predD", "war_pos_predA", "war_pos_predB", "war_pos_seq", "war_pos_ctx", "war_pos_t50", "war_pit_predA", "war_pit_seq", "war_pit_ctx", "war_pit_t50", "war_pit_fip"]
	o = o.groupby(["pid", "season"])[cols + ["pa", "outs"]].sum().reset_index()
	r = sources.rwar().groupby(["pid", "season"])[["war_pos", "war_pit"]].sum().add_prefix("r_").reset_index()
	f = sources.fwar().groupby(["pid", "season"])[["war_pos", "war_pit"]].sum().add_prefix("f_").reset_index()
	j = o.merge(r, on=["pid", "season"]).merge(f, on=["pid", "season"])
	rows = []
	for group, pt, floor, per, preds, targets in (
		("position players, 400+ PA both seasons", "pa", 400, 600, {"rWAR": "r_war_pos", "fWAR": "f_war_pos", "ours predictive A": "war_pos_predA", "ours predictive B": "war_pos_predB", "ours predictive D": "war_pos_predD", "ours sequencing-neutral": "war_pos_seq", "ours context": "war_pos_ctx", "ours context + 0.5 timing": "war_pos_t50"},
			{"next rWAR": "r_war_pos", "next fWAR": "f_war_pos", "next ours (sequencing-neutral)": "war_pos_seq"}),
		("pitchers, 100+ IP both seasons", "outs", 300, 600, {"rWAR": "r_war_pit", "fWAR": "f_war_pit", "ours predictive A": "war_pit_predA", "ours predictive D": "war_pit_predD", "ours FIP replica": "war_pit_fip", "ours sequencing-neutral": "war_pit_seq", "ours context": "war_pit_ctx", "ours context + 0.5 timing": "war_pit_t50"},
			{"next rWAR": "r_war_pit", "next fWAR": "f_war_pit", "next ours (sequencing-neutral)": "war_pit_seq"}),
	):
		d = j[j[pt] >= floor].copy()
		for c in set(preds.values()) | set(targets.values()):
			d[c + "_rate"] = d[c] / d[pt] * per
		m = d.merge(d.assign(season=d.season - 1), on=["pid", "season"], suffixes=("", "_next"))
		m = m[m.season.isin(TEST) & (m.season + 1).isin(TEST)]
		idx = RNG.integers(0, len(m), (2000, len(m)))
		for tname, tcol in targets.items():
			y = m[tcol + "_rate_next"].to_numpy()
			rs = {p: m[c + "_rate"].to_numpy() for p, c in preds.items()}
			boot = {p: np.array([np.corrcoef(x[i], y[i])[0, 1] for i in idx]) for p, x in rs.items()}
			for p, x in rs.items():
				row = {"group": group, "target": tname, "predictor": p, "n": len(m), "r": round(float(np.corrcoef(x, y)[0, 1]), 3)}
				for ref in ("rWAR", "fWAR"):
					dd = boot[p] - boot[ref]
					row[f"r_minus_{ref}"] = round(float(np.corrcoef(x, y)[0, 1] - np.corrcoef(rs[ref], y)[0, 1]), 3)
					row[f"lo_{ref}"], row[f"hi_{ref}"] = round(float(np.percentile(dd, 2.5)), 3), round(float(np.percentile(dd, 97.5)), 3)
				rows.append(row)
	return pd.DataFrame(rows)


def e4(sysd: dict, tg: pd.DataFrame) -> pd.DataFrame:
	"""Real wins, used only in aggregate: pooled calibration slope and ten-bin mean error."""
	tg = tg.set_index(["season", "team"])
	test = tg.index.get_level_values("season").isin(TEST)
	y = (tg.w * 162 / tg.g)[test]
	rows = []
	for name, (df, wp, wq, _, _) in sysd.items():
		if "predictive" in name:
			continue
		p = (((0.5 - REP) * tg.g + df.groupby(["season", "team"])[[wp, wq]].sum().sum(axis=1).reindex(tg.index)) * 162 / tg.g)[test]
		ok = p.notna()
		slope = np.polyfit(p[ok], y[ok], 1)[0]
		bins = pd.qcut(p[ok], 10, labels=False)
		gap = (p[ok].groupby(bins).mean() - y[ok].groupby(bins).mean())
		rows.append({"system": name, "slope_real_on_predicted": round(float(slope), 3), "bin_mean_rmse_wins": round(float(np.sqrt((gap ** 2).mean())), 2), "top_bin_gap": round(float(gap.iloc[-1]), 2), "bottom_bin_gap": round(float(gap.iloc[0]), 2), "league_total_gap": round(float((p[ok] - y[ok]).mean()), 2)})
	return pd.DataFrame(rows)


def main() -> None:
	ps = pd.read_parquet(DATA / "player_season_pred.parquet")
	tg = pd.read_parquet(DATA / "team_targets.parquet")
	sysd = systems(ps)
	pd.set_option("display.width", 260)
	slug = lambda s: s.replace(" | ", "__").replace(" ", "_").replace(":", "").replace("(", "").replace(")", "")
	for name, t in e1(sysd, tg).items():
		t.round(2).to_csv(RES / f"e1_same_season__{slug(name)}.csv")
		print("\nE1", name); print(t.round(2).to_string())
	r2, settings = e2(sysd, tg)
	for name, t in r2.items():
		t.to_csv(RES / f"e2_predict__{slug(name)}.csv")
		print("\nE2", name); print(t.to_string())
	(RES / "e2_settings.json").write_text(json.dumps(settings, indent="\t") + "\n")
	t = e3(ps); t.to_csv(RES / "e3_player_prediction.csv", index=False); print("\nE3"); print(t.to_string())
	t = e4(sysd, tg); t.to_csv(RES / "e4_real_wins_aggregated.csv", index=False); print("\nE4"); print(t.to_string())


if __name__ == "__main__":
	main()
