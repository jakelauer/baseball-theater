"""Part 3: how general is it? All regular players 2015-2025 (2020 excluded)."""
import json
from engine import *
d, g, comp = load()
RES = HERE / "results"
g = g[g.season != 2020].reset_index(drop=True)
d = d[d.season != 2020]; comp = comp[comp.gid.isin(g.gid)]
NS = 10


def player_halves(half):
	hm = pd.Series(half, index=g.gid)
	x = d.assign(half=d.gid.map(hm))
	t = x.groupby(["season", "player", "half"])[["pa", "pa_np", "outs", "waa_pos", "waa_pit"]].sum().unstack("half").fillna(0)
	t.columns = [f"{a}_{b}" for a, b in t.columns]
	return t


def rates(t, kind):
	if kind == "H":
		return t.waa_pos_0 / t.pa_0 * 650, t.waa_pos_1 / t.pa_1 * 650
	return t.waa_pit_0 / t.outs_0 * 540, t.waa_pit_1 / t.outs_1 * 540


ch = assign_chrono(g)
tc = player_halves(ch)
sets = {"H": tc.index[(tc.pa_np_0 >= 150) & (tc.pa_np_1 >= 150)], "P": tc.index[(tc.outs_0 >= 150) & (tc.outs_1 >= 150)]}
rng = np.random.default_rng(2026)
rands = [player_halves(assign_random(g, rng)) for _ in range(NS)]
out = {}
rows = []
for kind, idx in sets.items():
	lab = "hitters (>=150 PA each half, per 650 PA)" if kind == "H" else "pitchers (>=50 IP each half, per 180 IP)"
	r0, r1 = rates(tc.loc[idx], kind); dl = r1 - r0
	rec = {"group": lab, "n_player_seasons": len(idx), "split": "chronological", "sd_diff": dl.std(), "mean_abs_diff": dl.abs().mean(), "median_abs_diff": dl.abs().median(),
		"p90_abs_diff": dl.abs().quantile(.9), "share_abs_gt_3": (dl.abs() > 3).mean(), "corr_halves": np.corrcoef(r0, r1)[0, 1], "mean_diff": dl.mean()}
	rows.append(rec)
	cs, sds, mads, p90s, g3 = [], [], [], [], []
	for tr in rands:
		a, b = rates(tr.loc[idx], kind); x = b - a
		cs.append(np.corrcoef(a, b)[0, 1]); sds.append(x.std()); mads.append(x.abs().mean()); p90s.append(x.abs().quantile(.9)); g3.append((x.abs() > 3).mean())
	rows.append({"group": lab, "n_player_seasons": len(idx), "split": f"random (mean of {NS} seeds)", "sd_diff": np.mean(sds), "mean_abs_diff": np.mean(mads), "median_abs_diff": np.nan,
		"p90_abs_diff": np.mean(p90s), "share_abs_gt_3": np.mean(g3), "corr_halves": np.mean(cs), "mean_diff": 0.0})
	# bootstrap CI for corr and sd (over player-seasons), chronological
	brng = np.random.default_rng(5); n = len(idx); bc, bs = [], []
	for _ in range(1000):
		i = brng.integers(0, n, n); bc.append(np.corrcoef(r0.to_numpy()[i], r1.to_numpy()[i])[0, 1]); bs.append(dl.to_numpy()[i].std())
	out[kind] = {"corr_ci": np.percentile(bc, [2.5, 97.5]).tolist(), "sd_ci": np.percentile(bs, [2.5, 97.5]).tolist()}
	var_ch = dl.var(); var_rd = np.mean([ (rates(tr.loc[idx], kind)[1] - rates(tr.loc[idx], kind)[0]).var() for tr in rands])
	out[kind]["excess_sd_real_change"] = float(np.sqrt(max(var_ch - var_rd, 0)))
	out[kind]["share_var_real"] = float(max(var_ch - var_rd, 0) / var_ch)
G = pd.DataFrame(rows); G.round(3).to_csv(RES / "general_halves.csv", index=False); print(G.round(3).to_string()); print(json.dumps(out, indent=1))

# ---- team-level: how much of the other-half test's team error is within-season performance change?
def run(half_fn, label, n):
	rr = []
	for i in range(n):
		h = half_fn(); tg = targets(g, comp, h); tab = halves_tables(d, g, h)
		for dr in (0, 1):
			B = project(tab, tg, dr); s = team_error(B, tg, dr)
			Bn = project(tab, tg, dr, naive=True); sn = team_error(Bn, tg, dr)
			s["err_noreg"] = sn.err_noreg
			tot = B.pa.sum() + B.outs.sum()
			s["noA_share"] = (B[B.noA].pa.sum() + B[B.noA].outs.sum()) / tot
			s["split"] = i; s["label"] = label; rr.append(s.reset_index())
	return pd.concat(rr)
rng2 = np.random.default_rng(71)
R = pd.concat([run(lambda: assign_random(g, rng2), "random", 10), run(lambda: ch, "chronological", 1)])
R = R[R.season.isin(TEST)]
R.to_parquet(SCR / "team_runs.parquet")
trows = []
brng = np.random.default_rng(9)
for lab, x in R.groupby("label"):
	ts = x.groupby(["season", "team"])[["err", "err_oracle", "err_noreg"]].apply(lambda z: (z ** 2).mean())
	a = ts.to_numpy(); idx = brng.integers(0, len(a), (2000, len(a))); bs = np.sqrt(a[idx].mean(axis=1))
	r = {"split": lab, "team_seasons": len(ts)}
	for j, c in enumerate(["err", "err_oracle", "err_noreg"]):
		r["rmse_" + c] = np.sqrt(a[:, j].mean()); r["lo_" + c] = np.percentile(bs[:, j], 2.5); r["hi_" + c] = np.percentile(bs[:, j], 97.5)
	r["share_of_mse_beyond_same_half_accounting"] = 1 - a[:, 1].mean() / a[:, 0].mean()
	r["noA_share_of_halfB_playing_time"] = x.noA_share.mean()
	trows.append(r)
T = pd.DataFrame(trows); T.round(3).to_csv(RES / "general_team_error.csv", index=False); print(T.round(3).T.to_string())
