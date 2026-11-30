"""Reconcile the runner share of the advancement leftover with MEASURED batted balls (2024-2025).

Join: Retrosheet plate appearances (prior study's processed events) to Statcast's PA-ending pitch by
(date, batter, pitcher, inning, half, k-th PA of that batter vs that pitcher in that half-inning).
2024 Statcast is read from the lead's daily raw files (regular season); 2025 from the assembled file.

On balls in play (no HR) with runners on and no error:
  ball part  Bhat = out-of-fold kNN mean of the leftover y among the 40 most similar balls (exit velocity,
               launch angle, spray angle mirrored by batter hand, distance) of the same event class,
               base configuration and two-out flag, from the OTHER game-parity fold (no ball sees itself);
  batter-speed part: remainder regressed on the batter's sprint speed (other fold's slope);
  runner remainder: y - ball part - batter-speed part, split equally among the runners on.
Questions answered: (1) per-play variance shares; (2) the fixed runner share s that best reproduces
the play-level rule's player-season credit; (3) play-validate-run's criterion (truth = batter ball part
vs runner SPEED part only) re-done with measured instead of stringer-coded balls; (4) contamination.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/adv_a_statcast.py"""
import glob
import json
import sys
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, "poc/value-discovery/agents/adv-follow")
import adv_common as C  # noqa: E402

RNG = np.random.default_rng(9)
SC = "poc/value-discovery/data/savant_pitch/"
SCOLS = ["game_date", "game_type", "batter", "pitcher", "inning", "inning_topbot", "at_bat_number", "events", "launch_speed", "launch_angle", "hc_x", "hc_y",
	"hit_distance_sc", "stand", "game_pk"]


def statcast(season):
	if season == 2025:
		d = pd.read_parquet(SC + "2025.parquet", columns=SCOLS)
	else:
		d = pd.concat([pd.read_parquet(f, columns=SCOLS) for f in sorted(glob.glob(SC + f"raw/{season}-*.parquet"))], ignore_index=True)
	d = d[(d.game_type == "R") & d.events.notna()].copy()
	for c in ["batter", "pitcher", "inning", "at_bat_number"]:
		d[c] = pd.to_numeric(d[c]).astype(np.int64)
	for c in ["launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc"]:
		d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)
	d["date"] = pd.to_datetime(d.game_date).dt.strftime("%Y%m%d").astype(np.int64)
	d["half"] = (d.inning_topbot.astype(str) == "Bot").astype(int)
	return d.drop_duplicates(["game_pk", "at_bat_number"])


def retro_all(season):
	cols = ["season", "gid", "date", "inning", "top_bot", "batter", "pitcher", "pa"]
	d = pd.read_parquet(C.WAR / "events" / f"{season}.parquet", columns=cols)
	d["row"] = np.arange(len(d))
	return d[d.pa == 1]


reg = C.register()
spd = C.sprint(reg)
# leftover table from fit years, applied to 2024-2025
allp = C.add_leftover(C.load_runners_on([y for y in range(1998, 2015)] + [2024, 2025]))
allp = allp[allp.season >= 2024]
rows = []
for season in (2024, 2025):
	r = retro_all(season)
	r["k"] = r.groupby(["gid", "inning", "top_bot", "batter", "pitcher"]).cumcount()
	s = statcast(season)
	s["batter_r"], s["pitcher_r"] = s.batter.map(reg), s.pitcher.map(reg)
	s = s.sort_values(["game_pk", "at_bat_number"])
	s["k"] = s.groupby(["game_pk", "inning", "half", "batter", "pitcher"]).cumcount()
	# Retrosheet doubleheaders share a date: use (date, batter, pitcher, inning, half, k); drop keys that are ambiguous on either side
	key = ["date", "inning", "half", "batter_r", "pitcher_r", "k"]
	r = r.rename(columns={"top_bot": "half", "batter": "batter_r", "pitcher": "pitcher_r"})
	r = r[~r.duplicated(key, keep=False)]
	s = s[~s.duplicated(key, keep=False)]
	m = r.merge(s[key + ["events", "launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc", "stand"]], on=key, how="left")
	print(f"{season}: retro PAs {len(r)}, matched {m.events.notna().mean():.4f}", flush=True)
	m["season"] = season
	rows.append(m[["season", "gid", "row", "events", "launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc", "stand"]])
sc = pd.concat(rows)
d = allp.merge(sc, on=["season", "gid", "row"], how="left")
print("runners-on no-error PAs 2024-25:", len(d), "matched to Statcast:", round(d.events.notna().mean(), 4))
# agreement check on the event
ev_map = {"single": "1B", "double": "2B", "triple": "3B", "home_run": "HR", "strikeout": "K", "walk": "BB"}
mm = d.events.map(ev_map)
ok = mm.notna() & d.ev0.isin(["1B", "2B", "3B", "HR", "K", "BB"])
print("event agreement where both are hit/K/BB:", round((mm[ok] == d.ev0[ok]).mean(), 4))

b = d[(d.bip == 1) & (d.ev0 != "HR") & d.launch_speed.notna() & d.launch_angle.notna() & d.hc_x.notna()].copy()
print("balls in play with measured EV/LA/spray:", len(b), "of BIP rows", int(((d.bip == 1) & (d.ev0 != "HR")).sum()))
spray = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y))
b["spray"] = np.where(b.stand == "L", -spray, spray)
b["dist"] = b.hit_distance_sc.fillna(b.hit_distance_sc.median())
b["bases"] = b.s_pre // 3
b["two"] = (b.s_pre % 3 == 2).astype(int)
b["grp"] = b.ev0.astype(str) + "|" + b.bases.astype(str) + "|" + b.two.astype(str)
X = np.column_stack([b.launch_speed / 8.0, b.launch_angle / 8.0, b.spray / 10.0, b.dist / 30.0])
b["bhat"] = np.nan
K = int(sys.argv[1]) if len(sys.argv) > 1 else 40
for f in (0, 1):
	for g, idx in b.groupby("grp").indices.items():
		gi = b.gpar.to_numpy()[idx]
		fit, app = idx[gi != f], idx[gi == f]
		if len(app) == 0:
			continue
		if len(fit) < 10:
			b.iloc[app, b.columns.get_loc("bhat")] = 0.0
			continue
		t = cKDTree(X[fit])
		kk = min(K, len(fit))
		_, nn = t.query(X[app], k=kk)
		nn = nn.reshape(len(app), kk)
		yf = b.y.to_numpy()[fit]
		# shrink toward 0 (y is centred within event x state) by 10 pseudo-balls
		b.iloc[app, b.columns.get_loc("bhat")] = yf[nn].sum(axis=1) / (kk + 10)
b["runner"] = b.br1_pre.fillna(b.br2_pre).fillna(b.br3_pre)
b["bspd"] = pd.MultiIndex.from_arrays([b.season, b.batter]).map(spd)
# runner speed: mean over runners on
rs = []
for c in ("br1_pre", "br2_pre", "br3_pre"):
	rs.append(pd.MultiIndex.from_arrays([b.season, b[c].fillna("")]).map(spd).to_numpy(dtype=float, na_value=np.nan))
rs = np.vstack(rs)
on = np.vstack([b[c].notna().to_numpy() for c in ("br1_pre", "br2_pre", "br3_pre")])
b["rspd_sum"] = np.where(on, np.nan_to_num(rs), 0).sum(axis=0)
b["rspd_known"] = (~np.isnan(rs) | ~on).all(axis=0)
# batter-speed part (other fold's slope)
b["bsp_part"] = 0.0
b["rsp_part"] = 0.0
for f in (0, 1):
	fit = b[(b.gpar != f) & b.bspd.notna() & b.rspd_known]
	app = (b.gpar == f) & b.bspd.notna()
	A = np.column_stack([fit.bspd, fit.rspd_sum, np.ones(len(fit))])
	coef = np.linalg.lstsq(A, (fit.y - fit.bhat).to_numpy(), rcond=None)[0]
	b.loc[app, "bsp_part"] = coef[0] * b.bspd[app]
	app2 = (b.gpar == f) & b.rspd_known
	b.loc[app2, "rsp_part"] = coef[1] * b.rspd_sum[app2]
	print(f"fold {f}: remainder on batter speed {coef[0]:.4f} runs per ft/s, on runner speed (sum) {coef[1]:.4f}", flush=True)
b["bat_part"] = b.bhat + b.bsp_part
b["rem"] = b.y - b.bat_part
vy = b.y.var()
res = {"bip_plays": int(len(b)), "var_y": vy,
	"share_var_ball_oof": float(1 - ((b.y - b.bhat) ** 2).mean() / (b.y ** 2).mean()),
	"share_var_bat_part": float(1 - ((b.y - b.bat_part) ** 2).mean() / (b.y ** 2).mean()),
	"share_var_runner_speed_on_remainder": float(1 - ((b.rem - b.rsp_part) ** 2).mean() / (b.rem ** 2).mean())}
print(res, flush=True)


def credits(df, s=None):
	"""Per player-season credit, combined over batter and runner roles. s=None: the play-level rule."""
	if s is None:
		bc, rc = df.bat_part, df.rem
	else:
		bc, rc = (1 - s) * df.y, s * df.y
	parts = [pd.DataFrame({"season": df.season, "player": df.batter, "c": bc.to_numpy()})]
	for c in ("br1_pre", "br2_pre", "br3_pre"):
		k = df[c].notna()
		parts.append(pd.DataFrame({"season": df.season[k], "player": df[c][k], "c": (rc / df.n_on)[k].to_numpy()}))
	return pd.concat(parts).groupby(["season", "player"]).c.sum()


def physical_truth(df):
	"""play-validate-run's criterion with measured balls: batter truth = ball + batter-speed parts;
	runner truth = runner-speed part only (split equally)."""
	parts = [pd.DataFrame({"season": df.season, "player": df.batter, "c": df.bat_part.to_numpy()})]
	for c in ("br1_pre", "br2_pre", "br3_pre"):
		k = df[c].notna()
		parts.append(pd.DataFrame({"season": df.season[k], "player": df[c][k], "c": (df.rsp_part / df.n_on)[k].to_numpy()}))
	return pd.concat(parts).groupby(["season", "player"]).c.sum()


grid = np.round(np.arange(0, 1.0001, 0.05), 2)
model = credits(b)
phys = physical_truth(b[b.rspd_known])
fixed = {s: credits(b, s) for s in grid}
fixed_k = {s: credits(b[b.rspd_known], s) for s in grid}
# opportunities per player-season (both roles) for a minimum-volume filter
opp = credits(b.assign(y=1.0, bat_part=1.0, rem=b.n_on * 1.0))
keep = opp[opp >= 60].index
keep_k = keep.intersection(phys.index)


def rms_curve(truth, cand, idx):
	return {float(s): float(np.sqrt(((cand[s].reindex(idx) - truth.reindex(idx)) ** 2).mean())) for s in grid}


def best_with_ci(truth, cand, idx, nboot=300):
	pl = np.array(idx.get_level_values(1))
	up, inv = np.unique(pl, return_inverse=True)
	M = np.vstack([(cand[s].reindex(idx) - truth.reindex(idx)).to_numpy() ** 2 for s in grid])
	best = grid[M.mean(axis=1).argmin()]
	bs = []
	for _ in range(nboot):
		w = np.bincount(RNG.integers(0, len(up), len(up)), minlength=len(up))[inv]
		bs.append(grid[(M * w).sum(axis=1).argmin()])
	return float(best), [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))]


res["n_player_seasons"] = int(len(keep))
res["rule_mimic_rms"] = rms_curve(model, fixed, keep)
res["rule_mimic_best"] = best_with_ci(model, fixed, keep)
res["physical_rms"] = rms_curve(phys, fixed_k, keep_k)
res["physical_best"] = best_with_ci(phys, fixed_k, keep_k)
zero = phys * 0.0
res["zero_truth_best"] = best_with_ci(zero, fixed_k, keep_k)
print("criterion with truth set to zero (pure luck allocation): best s", res["zero_truth_best"], flush=True)
res["rule_vs_physical_rms"] = float(np.sqrt(((model.reindex(keep_k) - phys.reindex(keep_k)) ** 2).mean()))
print("rule-mimic best s", res["rule_mimic_best"], "physical best s", res["physical_best"], flush=True)
print("rule-mimic RMS", {k: round(v, 2) for k, v in res["rule_mimic_rms"].items()})
print("physical RMS", {k: round(v, 2) for k, v in res["physical_rms"].items()})


# role-level views: SDs of season totals per role, and odd/even-game reliability of each role's rate
def role_tot(df, col, role):
	if role == "batter":
		g = pd.DataFrame({"season": df.season, "player": df.batter, "gpar": df.gpar, "c": df[col], "n": 1.0})
	else:
		parts = []
		for c in ("br1_pre", "br2_pre", "br3_pre"):
			k = df[c].notna()
			parts.append(pd.DataFrame({"season": df.season[k], "player": df[c][k], "gpar": df.gpar[k], "c": (df[col] / df.n_on)[k], "n": 1.0}))
		g = pd.concat(parts)
	return g


for col, role in (("bat_part", "batter"), ("rem", "runner"), ("y", "batter"), ("y", "runner")):
	g = role_tot(b, col, role)
	tot = g.groupby(["season", "player"])[["c", "n"]].sum()
	tot = tot[tot.n >= 40]
	h = g.groupby(["season", "player", "gpar"])[["c", "n"]].sum().unstack("gpar")
	h = h[(h["n"][0] >= 20) & (h["n"][1] >= 20)]
	r = np.corrcoef(h["c"][0] / h["n"][0], h["c"][1] / h["n"][1])[0, 1]
	res[f"{role}_{col}"] = {"sd_season_total": float(tot.c.std()), "split_half_r_rate": float(r), "n": int(len(tot))}
	print(role, col, res[f"{role}_{col}"], flush=True)
# contamination of the play-level rule's runner credit: does a runner's remainder rate depend on the ball quality his batters gave him?
parts = []
for c in ("br1_pre", "br2_pre", "br3_pre"):
	k = b[c].notna()
	parts.append(pd.DataFrame({"season": b.season[k], "player": b[c][k], "rem": (b.rem / b.n_on)[k], "y": (b.y / b.n_on)[k], "ballq": b.bat_part[k], "n": 1.0}))
rr = pd.concat(parts).groupby(["season", "player"]).sum()
rr = rr[rr.n >= 40]
rr = rr.join(spd.rename("own_speed"), how="left")
res["runner_rate_vs_batters_ball"] = {"rule": float(np.corrcoef(rr.rem / rr.n, rr.ballq / rr.n)[0, 1]), "raw_y_all_to_runner": float(np.corrcoef(rr.y / rr.n, rr.ballq / rr.n)[0, 1]), "n": int(len(rr))}
k = rr.own_speed.notna()
res["runner_rate_vs_own_speed"] = {"rule": float(np.corrcoef(rr.rem[k] / rr.n[k], rr.own_speed[k])[0, 1]), "raw_y": float(np.corrcoef(rr.y[k] / rr.n[k], rr.own_speed[k])[0, 1]), "n": int(k.sum())}
bb = b[b.rspd_known].groupby(["season", "batter"]).agg(bp=("bat_part", "sum"), y=("y", "sum"), rs=("rspd_sum", "sum"), n=("y", "size"))
bb = bb[bb.n >= 40]
res["batter_rate_vs_runner_speed"] = {"rule": float(np.corrcoef(bb.bp / bb.n, bb.rs / bb.n)[0, 1]), "raw_y_all_to_batter": float(np.corrcoef(bb.y / bb.n, bb.rs / bb.n)[0, 1]), "n": int(len(bb))}
print({k: res[k] for k in ("runner_rate_vs_batters_ball", "runner_rate_vs_own_speed", "batter_rate_vs_runner_speed")})
# non-BIP plays (strikeouts, walks: steals or wild pitches inside the play) share of the leftover's spread
nb = d[~((d.bip == 1) & (d.ev0 != "HR"))]
res["non_bip_share_of_leftover_sumsq"] = float((nb.y ** 2).sum() / (d.y ** 2).sum())
print("non-BIP share of leftover sum of squares:", round(res["non_bip_share_of_leftover_sumsq"], 3))
json.dump(res, open(C.HERE / "results" / f"a_statcast_k{K}.json", "w"), indent=1, default=float)
