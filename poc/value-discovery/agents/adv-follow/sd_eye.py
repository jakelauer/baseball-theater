"""Independent rebuild of swing-decisions' "runs from the eye" (decision runs), written from the
definition in their RESULT.md, not their code. Differences on purpose: pitch value = Savant's
delta_run_exp (a different ledger), coarser plain bins with one-level shrinkage, day-of-year parity folds.
Outputs: split-half r (odd/even dates, 400+ pitches each half) for 2024 and 2025, and 2024->2025 r
(1000+ pitches each season). 2024 is read from the lead's daily raw files (regular season, game_type R,
through 2024-09-30): the assembled 2024.parquet did not exist yet, so this is flagged as provisional.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/sd_eye.py"""
import glob
import numpy as np
import pandas as pd

BASE = "poc/value-discovery/data/savant_pitch/"
COLS = ["game_date", "game_type", "batter", "pitcher", "stand", "balls", "strikes", "plate_x", "plate_z", "sz_top", "sz_bot", "description", "delta_run_exp"]
SWING = {"foul", "hit_into_play", "swinging_strike", "foul_tip", "swinging_strike_blocked", "foul_bunt", "missed_bunt", "bunt_foul_tip"}
TAKE = {"ball", "called_strike", "blocked_ball", "hit_by_pitch"}
RNG = np.random.default_rng(11)


def load(season):
	if season == 2025:
		d = pd.read_parquet(BASE + "2025.parquet", columns=COLS)
	else:
		fs = sorted(f for f in glob.glob(BASE + f"raw/{season}-*.parquet"))
		d = pd.concat([pd.read_parquet(f, columns=COLS) for f in fs], ignore_index=True)
	for c in ["balls", "strikes", "plate_x", "plate_z", "sz_top", "sz_bot", "delta_run_exp"]:
		d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)
	d["description"] = d.description.astype(str)
	d = d[(d.game_type == "R") & d.description.isin(SWING | TAKE)].dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot", "delta_run_exp"]).copy()
	d = d[(d.balls <= 3) & (d.strikes <= 2)]
	dt = pd.to_datetime(d.game_date)
	d["fold"] = (dt.dt.dayofyear % 2).astype(int)
	d["sw"] = d.description.isin(SWING).astype(float)
	xm = np.where(d.stand == "L", -d.plate_x, d.plate_x)
	zr = (d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)
	d["xb"] = np.clip(np.floor(xm / 0.25), -8, 7).astype(int)
	d["zb"] = np.clip(np.floor(zr / 0.125), -8, 15).astype(int)
	d["cnt"] = (d.balls * 3 + d.strikes).astype(int)
	d["out_zone"] = ((np.abs(d.plate_x) > 0.83) | (zr < 0) | (zr > 1)).astype(float)
	d["v"] = d.delta_run_exp
	return d


def cell_means(fit, app, y, w, k=15.0):
	"""Mean of y (weighted by w) per (cnt, stand, xb, zb) shrunk toward (cnt, xb, zb), which is shrunk toward cnt."""
	f = fit.assign(_y=fit[y] * fit[w], _w=fit[w])
	g0 = f.groupby("cnt")[["_y", "_w"]].sum()
	m0 = g0._y / g0._w
	g1 = f.groupby(["cnt", "xb", "zb"])[["_y", "_w"]].sum().reset_index()
	g1["m1"] = (g1._y + k * g1.cnt.map(m0)) / (g1._w + k)
	g2 = f.groupby(["cnt", "stand", "xb", "zb"])[["_y", "_w"]].sum().reset_index()
	g2 = g2.merge(g1[["cnt", "xb", "zb", "m1"]], on=["cnt", "xb", "zb"])
	g2["m2"] = (g2._y + k * g2.m1) / (g2._w + k)
	a = app[["cnt", "stand", "xb", "zb"]].merge(g2[["cnt", "stand", "xb", "zb", "m2"]], on=["cnt", "stand", "xb", "zb"], how="left")
	b = app[["cnt", "xb", "zb"]].merge(g1[["cnt", "xb", "zb", "m1"]], on=["cnt", "xb", "zb"], how="left")
	out = a.m2.to_numpy(dtype=float, na_value=np.nan)
	out = np.where(np.isnan(out), b.m1.to_numpy(dtype=float, na_value=np.nan), out)
	out = np.where(np.isnan(out), app.cnt.map(m0).to_numpy(dtype=float, na_value=np.nan), out)
	return out


def eye(d):
	d = d.copy()
	d["one"] = 1.0
	d["vs"] = d.v * d.sw
	d["vt"] = d.v * (1 - d.sw)
	d["nt"] = 1 - d.sw
	for f in (0, 1):
		fit, m = d[d.fold != f], (d.fold == f).to_numpy()
		app = d[m]
		p = cell_means(fit, app, "sw", "one")
		es = cell_means(fit[fit.sw == 1], app, "v", "one")
		et = cell_means(fit[fit.sw == 0], app, "v", "one")
		d.loc[m, "p"], d.loc[m, "es"], d.loc[m, "et"] = p, es, et
	g = d.es - d.et
	d["dec"] = np.where(d.sw == 1, g * (1 - d.p), -g * d.p)
	d["dec"] -= d.groupby(["fold", "cnt"]).dec.transform("mean")
	d["chase"] = d.sw * d.out_zone
	return d


def boot_r(a, b, reps=2000):
	a, b = np.asarray(a, float), np.asarray(b, float)
	r = np.corrcoef(a, b)[0, 1]
	rs = [np.corrcoef(a[j], b[j])[0, 1] for j in (RNG.integers(0, len(a), len(a)) for _ in range(reps))]
	return r, np.percentile(rs, 2.5), np.percentile(rs, 97.5), len(a)


def per_player(d, keys):
	g = d.groupby(keys).agg(n=("v", "size"), dec=("dec", "sum"), v=("v", "sum"), oz=("out_zone", "sum"), ch=("chase", "sum"))
	g["dec_r"], g["v_r"], g["chase_r"] = g.dec / g.n, g.v / g.n, g.ch / g.oz
	return g


out = {}
for season in (2024, 2025):
	d = eye(load(season))
	print(f"{season}: pitches {len(d)}, swing rate {d.sw.mean():.3f}, league dec sum {d.dec.sum():.2e}, dec SD/pitch {d.dec.std():.4f}")
	g = per_player(d, ["batter", "fold"])
	a, b = g.xs(0, level="fold"), g.xs(1, level="fold")
	j = a.index.intersection(b.index)
	a, b = a.loc[j], b.loc[j]
	ok = (a.n >= 400) & (b.n >= 400)
	for c in ("dec_r", "v_r", "chase_r"):
		r, lo, hi, n = boot_r(a[c][ok], b[c][ok])
		print(f"  split-half {c}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	gs = per_player(d, ["batter"])
	print(f"  corr(eye per pitch, chase rate) among 1000+ pitch batters: {np.corrcoef(gs.dec_r[gs.n >= 1000], gs.chase_r[gs.n >= 1000])[0, 1]:.3f}")
	out[season] = gs
	out[(season, "p")] = per_player(d, ["pitcher"])
	# pitcher side (hitters' eye against him) split-half
	gp = per_player(d, ["pitcher", "fold"])
	a, b = gp.xs(0, level="fold"), gp.xs(1, level="fold")
	j = a.index.intersection(b.index)
	ok = (a.loc[j].n >= 400) & (b.loc[j].n >= 400)
	r, lo, hi, n = boot_r(a.loc[j].dec_r[ok], b.loc[j].dec_r[ok])
	print(f"  pitcher raw dec split-half r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	del d
a, b = out[2024], out[2025]
j = a.index.intersection(b.index)
a, b = a.loc[j], b.loc[j]
ok = (a.n >= 1000) & (b.n >= 1000)
for c in ("dec_r", "v_r", "chase_r"):
	r, lo, hi, n = boot_r(a[c][ok], b[c][ok])
	print(f"2024->2025 {c}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
# partial: does eye persist beyond chase rate?
x = pd.DataFrame({"e0": a.dec_r[ok], "e1": b.dec_r[ok], "c0": a.chase_r[ok]})
res = x.e0 - np.polyval(np.polyfit(x.c0, x.e0, 1), x.c0)
print(f"2024 eye residual on 2024 chase rate vs 2025 eye: r={np.corrcoef(res, x.e1)[0, 1]:.3f}")
sd = b.dec[ok].std()
print(f"SD of 2025 eye runs (season total) among these batters: {sd:.1f}")
# pitcher side, year to year (raw hitters' decision runs against him per pitch; not opponent-adjusted)
a, b = out[(2024, "p")], out[(2025, "p")]
j = a.index.intersection(b.index)
a, b = a.loc[j], b.loc[j]
ok = (a.n >= 1000) & (b.n >= 1000)
r, lo, hi, n = boot_r(a.dec_r[ok], b.dec_r[ok])
print(f"2024->2025 pitcher raw dec (hitters' eye against him): r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
