"""Step 4: test each candidate cause on the whole population, not only the breakout players.
Pre-declared hold-out (data exists only for 2023-2025): 2023->2024 changes are the EXPLORE pair, 2024->2025 the TEST pair.
A cause is "supported" only if its slope has the same sign in both and the TEST interval excludes zero.
For each stat change: slope of credit change on it (runs per 1 SD of the stat change), bootstrap interval over players,
the same slope after controlling for strikeout rate, walk rate and contact quality (expected wOBA on contact) changes
and the prior credit rate, a lead-lag slope (stat change one year, credit change the next), and an early-signal test
(stat by 31 May vs the prior season -> credit from 1 June vs the prior season, controlling for the early credit change).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s4_pop.py
"""
import json
import numpy as np, pandas as pd
from lib import RES, SCR, BAT_STATS, PIT_STATS, PIT_CHG, change_table

RNG = np.random.default_rng(20261130)
NB = 2000


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
	return np.linalg.lstsq(np.column_stack([np.ones(len(y)), X]), y, rcond=None)[0]


def slope(df: pd.DataFrame, x: str, y: str, ctrl: list[str]) -> dict:
	"""Slope of y on standardised x (with controls), 95% bootstrap interval over players, and the simple correlation."""
	d = df[[x, y] + ctrl].replace([np.inf, -np.inf], np.nan).dropna()
	if len(d) < 40 or d[x].std() == 0:
		return {"n": len(d)}
	z = ((d[x] - d[x].mean()) / d[x].std()).to_numpy()
	C = d[ctrl].to_numpy(float)
	yv = d[y].to_numpy(float)
	X = np.column_stack([z, C]) if ctrl else z[:, None]
	b = ols(X, yv)[1]
	idx = RNG.integers(0, len(d), (NB, len(d)))
	bs = np.array([ols(X[i], yv[i])[1] for i in idx])
	return {"n": len(d), "slope": b, "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5), "r": float(np.corrcoef(z, yv)[0, 1]) if not ctrl else np.nan, "sd_x": d[x].std()}


def r2(df: pd.DataFrame, xs: list[str], y: str, fit: pd.DataFrame | None = None) -> tuple[float, int]:
	"""Share of variance of y explained by xs. With `fit`, coefficients come from `fit` and are scored on df (out of sample)."""
	d = df[xs + [y]].replace([np.inf, -np.inf], np.nan).dropna()
	if len(d) < 40:
		return np.nan, len(d)
	if fit is None:
		b = ols(d[xs].to_numpy(float), d[y].to_numpy(float))
	else:
		f = fit[xs + [y]].replace([np.inf, -np.inf], np.nan).dropna()
		b = ols(f[xs].to_numpy(float), f[y].to_numpy(float))
	pred = b[0] + d[xs].to_numpy(float) @ b[1:]
	yv = d[y].to_numpy(float)
	return 1 - ((yv - pred) ** 2).sum() / ((yv - yv.mean()) ** 2).sum(), len(d)


def run(kind: str) -> tuple[pd.DataFrame, dict]:
	min_n = 300 if kind == "bat" else 180  # 300 PA or 60 IP on each side
	stats = [f"d_{c}" for c in (BAT_STATS if kind == "bat" else PIT_STATS)] + ([] if kind == "bat" else PIT_CHG)
	usual = ["d_kpct", "d_bbpct", "d_xwcon", "rate0"]
	A = change_table(kind, 2023, "full", 2024, "full", min_n)
	B = change_table(kind, 2024, "full", 2025, "full", min_n)
	A.to_parquet(SCR / f"chg_{kind}_2324.parquet", index=False)
	B.to_parquet(SCR / f"chg_{kind}_2425.parquet", index=False)
	# lead-lag: stat change 2023->2024 against credit change 2024->2025
	L = A[["mlbam"] + stats].merge(B[["mlbam", "d_rate"]], on="mlbam")
	# early signal: (early Y vs full Y-1) stat change -> (late Y vs full Y-1) credit change, controlling the early credit change
	E = []
	for y in (2024, 2025):
		e = change_table(kind, y - 1, "full", y, "early", 0, 150)
		e = e[(e.n0 >= min_n) & (e.n1 >= (120 if kind == "bat" else 60))]
		l = change_table(kind, y - 1, "full", y, "late", 0, 150)
		l = l[l.n1 >= (200 if kind == "bat" else 120)][["mlbam", "d_rate"]].rename(columns={"d_rate": "d_late"})
		E.append(e.merge(l, on="mlbam").assign(year=y))
	E = pd.concat(E, ignore_index=True)
	rows = []
	for s in stats:
		r = {"kind": kind, "stat": s}
		for lab, df, y, ctrl in (("explore", A, "d_rate", []), ("test", B, "d_rate", []), ("explore_partial", A, "d_rate", [c for c in usual if c != s]), ("test_partial", B, "d_rate", [c for c in usual if c != s]),
				("lag", L, "d_rate", []), ("early", E, "d_late", []), ("early_partial", E, "d_late", ["d_rate"])):
			o = slope(df, s, y, ctrl)
			for k, v in o.items():
				r[f"{lab}_{k}"] = v
		rows.append(r)
	T = pd.DataFrame(rows)
	fam = ({"decisions": ["d_chase", "d_zswing"], "bat_speed": ["d_bat_speed", "d_swing_len"], "swing_path": ["d_attack", "d_tilt", "d_la", "d_pull_air"], "contact_point": ["d_depth"],
			"contact_rate": ["d_zcon"], "legs": ["d_sprint"], "usual (K, BB, contact quality)": ["d_kpct", "d_bbpct", "d_xwcon"]} if kind == "bat" else
		{"new pitch / mix": ["mix_shift", "new_share", "d_fb_share", "d_brk"], "velocity": ["d_fbv"], "shape": ["shape_shift"], "release / slot": ["abs_rel_x", "abs_rel_z", "abs_arm", "d_arm", "d_ext"],
			"strike throwing": ["d_zone", "d_fps"], "usual (K, BB, contact quality)": ["d_kpct", "d_bbpct", "d_xwcon"]})
	fam["all process stats"] = sorted({c for k, v in fam.items() if not k.startswith("usual") for c in v})
	F = {}
	for k, xs in fam.items():
		if kind == "bat" and k in ("bat_speed", "swing_path", "contact_point", "all process stats"):
			a = (np.nan, 0)  # bat tracking covers only part of 2023, so no fit on the explore pair
			xs_fit = [c for c in xs if c not in ("d_bat_speed", "d_swing_len", "d_attack", "d_tilt", "d_depth")]
			oos = r2(B, xs_fit, "d_rate", A) if xs_fit else (np.nan, 0)
		else:
			a = r2(A, xs, "d_rate")
			oos = r2(B, xs, "d_rate", A)
		F[k] = {"stats": xs, "r2_explore": a[0], "r2_test_in_sample": r2(B, xs, "d_rate")[0], "r2_test_from_explore_fit": oos[0], "n_test": r2(B, xs, "d_rate")[1]}
	# breakout flags: how much more common is each change among the top tenth of gainers than among everyone?
	flags = ({"chase down 3+ pts": lambda d: d.d_chase <= -3, "bat speed up 1+ mph": lambda d: d.d_bat_speed >= 1, "launch angle up 3+ deg": lambda d: d.d_la >= 3, "pulled air up 4+ pts": lambda d: d.d_pull_air >= 4,
			"zone contact up 3+ pts": lambda d: d.d_zcon >= 3, "contact point 2+ in further out front": lambda d: d.d_depth >= 2, "attack angle up 2+ deg": lambda d: d.d_attack >= 2, "sprint up 0.5+ ft/s": lambda d: d.d_sprint >= 0.5} if kind == "bat" else
		{"new pitch (8%+ from <2%)": lambda d: d.new_pitch >= 1, "mix shift 15+ pts": lambda d: d.mix_shift >= 15, "fastball up 1+ mph": lambda d: d.d_fbv >= 1, "fastball down 1+ mph": lambda d: d.d_fbv <= -1, "shape moved 2+ in": lambda d: d.shape_shift >= 2,
			"arm angle moved 4+ deg": lambda d: d.abs_arm >= 4, "release side moved 3+ in": lambda d: d.abs_rel_x >= 3, "first-pitch strikes up 3+ pts": lambda d: d.d_fps >= 3, "zone rate up 2+ pts": lambda d: d.d_zone >= 2})
	FL = []
	for lab, df in (("explore", A), ("test", B)):
		hi, lo = df.d_rate >= df.d_rate.quantile(0.9), df.d_rate <= df.d_rate.quantile(0.1)
		for k, f in flags.items():
			v = f(df).astype(float).where(df[[c for c in df.columns if c.startswith("d_") or c in PIT_CHG]].notna().any(axis=1))
			ok = ~(f(df) | ~f(df)) if False else None
			FL.append({"kind": kind, "pair": lab, "flag": k, "all": v.mean(), "top_tenth_gainers": v[hi].mean(), "bottom_tenth": v[lo].mean(), "n": int(v.notna().sum()), "n_top": int(hi.sum()),
				"mean_change_with_flag": df.d_rate[v == 1].mean(), "mean_change_without": df.d_rate[v == 0].mean()})
	return T, {"families": F, "flags": FL, "n_explore": len(A), "n_test": len(B), "n_lag": len(L), "n_early": len(E), "sd_d_rate_test": float(B.d_rate.std())}


if __name__ == "__main__":
	pd.set_option("display.width", 260, "display.max_rows", 200, "display.max_columns", 40)
	out = {}
	for kind in ("bat", "pit"):
		T, o = run(kind)
		T.to_csv(RES / f"pop_{kind}.csv", index=False, float_format="%.3f")
		out[kind] = o
		print(kind, {k: v for k, v in o.items() if k.startswith("n_") or k.startswith("sd")})
		show = ["stat", "explore_n", "explore_slope", "explore_lo", "explore_hi", "test_n", "test_slope", "test_lo", "test_hi", "test_r", "test_partial_slope", "test_partial_lo", "test_partial_hi", "lag_n", "lag_slope", "lag_lo", "lag_hi", "early_n", "early_slope", "early_lo", "early_hi", "early_partial_slope", "early_partial_lo", "early_partial_hi"]
		print(T[[c for c in show if c in T]].round(2).to_string(index=False))
		print(pd.DataFrame(o["families"]).T.drop(columns="stats").astype(float).round(3))
		print(pd.DataFrame(o["flags"]).round(2).to_string(index=False))
	(RES / "pop_summary.json").write_text(json.dumps(out, indent=1, default=float))
