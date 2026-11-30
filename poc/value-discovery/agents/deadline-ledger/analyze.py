"""Trade-deadline ledger (protocol P3, ideas C10/C11), stage 2: the tests.

Run from the worktree root after prep.py:
    python3 -I poc/value-discovery/agents/deadline-ledger/analyze.py

Writes aggregate tables only (no per-player or per-team published-WAR values) to
results/ beside this file. Baseball-Reference's per-stint rows are read into memory as a
competitor and never written out.

Q1  Rate carried over (C10). Movers with two team stints in a season: does the stint-1 rate
    of each system predict stint-2 outcomes measured without any WAR (batting+running runs
    per PA; FIP-type and runs-allowed-type runs per batter faced; team ball-in-play results
    with the fielder on vs off the field)? Compared with stayers split at the same date.
Q2  Team ledger (C11/P3). For concentrated deadline team-seasons: observed change in
    neutral BaseRuns wins/162 (post minus pre, less the team-only regression-to-the-mean
    expectation) regressed on the change the pre-deadline rates predict.
"""
from __future__ import annotations

import json
import os
import pathlib

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path.cwd()
HERE = ROOT / "poc" / "value-discovery" / "agents" / "deadline-ledger"
SCR, RES = HERE / "scratch", HERE / "results"
RES.mkdir(exist_ok=True)
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
TRAIN_END = 2014
TEST = [y for y in range(2015, 2026) if y != 2020]
GAP = 3
NBOOT = 2000
# ballast (PA, outs) per system: the prior study's half-season values fitted on 1998-2014
# (poc/war/results/a1_settings.json); rWAR stints take the Baseball-Reference design's.
K = {"ours": (200, 50), "fgd": (200, 200), "brd": (200, 100), "rwar": (200, 100)}
COLS = {"ours": ("war_pos_seq", "war_pit_seq"), "fgd": ("war_pos_lw", "war_pit_fip"), "brd": ("war_pos_lw", "war_pit_ra")}
FLD = {"ours": "fld_seq", "fgd": "fld_full", "brd": "fld_full"}
LABEL = {"ours": "ours (sequencing-neutral)", "fgd": "FanGraphs design replica", "brd": "Baseball-Reference design replica", "rwar": "rWAR published stints",
	"smear": "team-smear control", "lgavg": "league-average control"}
BB2RETRO = {"LAA": "ANA", "CHW": "CHA", "CHC": "CHN", "KCR": "KCA", "LAD": "LAN", "NYY": "NYA", "NYM": "NYN", "SDP": "SDN", "SFG": "SFN",
	"STL": "SLN", "TBD": "TBA", "TBR": "TBA", "FLA": "FLO", "WSN": "WAS"}


# ----------------------------------------------------------------------------- helpers
def baseruns(o: np.ndarray, m: float) -> float:
	ab, h, tb, hr, bb, hbp = o
	a = h + bb + hbp - hr
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * (bb + hbp))
	return a * b / (b + ab - h) + hr


OCOLS = ["o_ab", "o_h", "o_tb", "o_hr", "o_walk", "o_hbp"]
DCOLS = ["d_ab", "d_h", "d_tb", "d_hr", "d_walk", "d_hbp"]


def neutral_w162(rows: pd.DataFrame) -> float:
	"""Neutral BaseRuns PythagenPat wins per 162 in a set of team-games (park and schedule
	terms removed exactly as poc/war/adjust.py neutral_targets does)."""
	m = float(rows.m.iloc[0])
	rs = baseruns(rows[OCOLS].sum().to_numpy(), m) - rows.park_b.sum() + rows.sb.sum()
	ra = baseruns(rows[DCOLS].sum().to_numpy(), m) - rows.park_p.sum() - rows.sp.sum()
	g = len(rows)
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


def wls(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float, float]:
	"""Weighted least squares y = a + b x; returns (a, b, weighted R^2)."""
	sw = w.sum()
	mx, my = (w * x).sum() / sw, (w * y).sum() / sw
	sxx = (w * (x - mx) ** 2).sum()
	b = (w * (x - mx) * (y - my)).sum() / sxx if sxx > 0 else np.nan
	a = my - b * mx
	r2 = 1 - (w * (y - a - b * x) ** 2).sum() / (w * (y - my) ** 2).sum()
	return a, b, r2


def corr(x, y):
	return float(np.corrcoef(x, y)[0, 1])


def ci(a, q=(2.5, 97.5)):
	return [round(float(np.nanpercentile(a, q[0])), 3), round(float(np.nanpercentile(a, q[1])), 3)]


def register() -> pd.DataFrame:
	parts = [pd.read_csv(f, usecols=["key_retro", "key_bbref"], low_memory=False) for f in sorted((WARDATA / "register").glob("people-*.csv"))]
	reg = pd.concat(parts)
	return reg[reg.key_retro.notna() & reg.key_bbref.notna()].drop_duplicates("key_bbref")


def bbref_stints() -> pd.DataFrame:
	"""Per-stint rows of Baseball-Reference's published WAR, keyed by Retrosheet id. Competitor
	only: kept in memory, never written to the committed folder."""
	b = pd.read_csv(WARDATA / "bbref" / "war_daily_bat.txt", na_values="NULL", encoding="latin-1", low_memory=False,
		usecols=["player_ID", "year_ID", "team_ID", "stint_ID", "lg_ID", "PA", "Inn", "WAR", "runs_field"])
	p = pd.read_csv(WARDATA / "bbref" / "war_daily_pitch.txt", na_values="NULL", encoding="latin-1", low_memory=False,
		usecols=["player_ID", "year_ID", "team_ID", "stint_ID", "lg_ID", "IPouts", "WAR"])
	b, p = b[(b.year_ID >= 1998) & b.lg_ID.isin(["AL", "NL"])], p[(p.year_ID >= 1998) & p.lg_ID.isin(["AL", "NL"])]
	k = ["player_ID", "year_ID", "stint_ID", "team_ID"]
	b = b.groupby(k).agg(pa=("PA", "sum"), inn=("Inn", "sum"), war_pos=("WAR", "sum"), rfield=("runs_field", "sum"))
	p = p.groupby(k).agg(outs=("IPouts", "sum"), war_pit=("WAR", "sum"))
	d = b.join(p, how="outer").fillna(0.0).reset_index()
	d["team"] = d.team_ID.map(BB2RETRO).fillna(d.team_ID)
	reg = register()
	d["player"] = d.player_ID.map(reg.set_index("key_bbref").key_retro)
	return d.rename(columns={"year_ID": "season"})


# ----------------------------------------------------------------------------- Q2 ledger
def shares(pg_t: pd.DataFrame) -> pd.DataFrame:
	s = pg_t.groupby("player")[["pa", "outs"]].sum()
	return s / s.sum().replace(0, np.nan)


def player_rates(pre_sD: pd.DataFrame, sysname: str) -> pd.DataFrame:
	"""Pre-D rate per player, summed over every team he played for before D."""
	cp, cq = COLS[sysname]
	kp, kq = K[sysname]
	g = pre_sD.groupby("player")[["pa", "outs", cp, cq]].sum()
	return pd.DataFrame({"r_pos": g[cp] / (g.pa + kp), "r_pit": g[cq] / (g.outs + kq)})


def build_ledger() -> tuple[pd.DataFrame, dict]:
	pg = pd.read_parquet(SCR / "pg.parquet")
	mv = pd.read_parquet(SCR / "moves.parquet")
	ev = pd.read_parquet(SCR / "events.parquet")
	tg = pd.read_parquet(SCR / "tg.parquet")
	pre = pd.read_parquet(SCR / "pre.parquet")
	preteam = pd.read_parquet(SCR / "preteam.parquet")
	full = pd.read_parquet(SCR / "full.parquet")
	bbr = bbref_stints()

	# league mean rates per season (full season), for aligning one system's mover rates to
	# ours' scale in the mixed variant (stayers on ours); constants only, no player info
	lg = {}
	for s, f in full.groupby("season"):
		for n, (cp, cq) in COLS.items():
			lg[(s, n)] = (f[cp].sum() / f.pa.sum(), f[cq].sum() / f.outs.sum())
	for s, d in bbr.groupby("season"):
		lg[(s, "rwar")] = (d.war_pos.sum() / d.pa.sum(), d.war_pit.sum() / d.outs.sum())
	tg = tg.sort_values("date")
	tgg = {k: v for k, v in tg.groupby(["season", "team"])}
	pgg = {k: v for k, v in pg.groupby(["season", "team"])}
	preg = {k: v for k, v in pre.groupby(["season", "D"])}
	ptg = preteam.set_index(["season", "team", "D"])
	bbg = {k: v for k, v in bbr.groupby(["season", "player"])}
	stats = {"rwar_movers": 0, "rwar_matched": 0}
	rows = []
	for e in ev.itertuples():
		s, T, D = e.season, e.team, e.D
		lo, hi = D - pd.Timedelta(days=GAP), D + pd.Timedelta(days=GAP)
		pgt = pgg[(s, T)]
		pre_t, post_t = pgt[pgt.date < lo], pgt[pgt.date > hi]
		sh_pre, sh_post = shares(pre_t), shares(post_t)
		m = mv[(mv.season == s) & (mv.team == T) & (mv.date >= e.wstart) & (mv.date <= e.wend)]
		arr = [p for p in dict.fromkeys(m.player[m.kind == "arr"]) if p in sh_post.index]
		dep = [p for p in dict.fromkeys(m.player[m.kind == "dep"]) if p in sh_pre.index and p not in sh_post.index]
		players = sh_post.index.union(pd.Index(dep))
		act = sh_post.reindex(players).fillna(0.0)
		cf = act.copy()
		cf.loc[arr] = 0.0
		stay = [p for p in sh_post.index if p not in arr]
		for c in ("pa", "outs"):
			c_ratio = (1 - sh_pre.loc[dep, c].sum()) / max(1 - sh_post.loc[arr, c].sum(), 1e-9)
			cf.loc[stay, c] = act.loc[stay, c] * c_ratio
			cf.loc[dep, c] = sh_pre.loc[dep, c]
		dsh = act - cf  # change in share; sums to ~0 over players
		pt162 = (post_t.pa.sum() / post_t.gid.nunique() * 162, post_t.outs.sum() / post_t.gid.nunique() * 162)
		pr = preg[(s, D)]
		rates = {n: player_rates(pr, n).reindex(players).fillna(0.0) for n in COLS}
		movers = arr + dep
		row = {"season": s, "team": T, "D": D, "n_arr": len(arr), "n_dep": len(dep), "npre": e.npre, "npost": e.npost,
			"arr_share": float(sh_post.loc[arr].sum().sum()), "dep_share": float(sh_pre.loc[dep].sum().sum())}

		def pred(r: pd.DataFrame) -> float:
			return float((r.r_pos * dsh.pa).sum() * pt162[0] + (r.r_pit * dsh.outs).sum() * pt162[1])

		for n in COLS:
			row[f"full_{n}"] = pred(rates[n])  # every player on system n
		# mixed variant: stayers on ours, movers on system n (aligned to ours' league scale)
		base = rates["ours"].copy()
		for n in list(COLS) + ["rwar", "smear", "lgavg"]:
			r = base.copy()
			if n in COLS:
				sh = np.subtract(lg[(s, "ours")], lg[(s, n)])
				r.loc[movers] = rates[n].loc[movers].to_numpy() + sh
			elif n == "rwar":
				sh = np.subtract(lg[(s, "ours")], lg[(s, "rwar")])
				kp, kq = K["rwar"]
				for p in movers:
					stats["rwar_movers"] += 1
					x = bbg.get((s, p))
					if x is None:
						continue
					mine = x[x.team == T]
					if len(mine) != 1:
						continue
					sid = int(mine.stint_ID.iloc[0])
					src = x[x.stint_ID < sid] if p in arr else mine
					if p in arr and len(src) == 0:
						continue
					stats["rwar_matched"] += 1
					r.loc[p] = [src.war_pos.sum() / (src.pa.sum() + kp) + sh[0], src.war_pit.sum() / (src.outs.sum() + kq) + sh[1]]
			elif n == "smear":
				for p in movers:
					tm = T if p in dep else m[(m.player == p) & (m.kind == "arr")].other.iloc[0]
					if (s, tm, D) in ptg.index:
						t = ptg.loc[(s, tm, D)]
						r.loc[p] = [t.war_pos_seq / max(t.pa, 1), t.war_pit_seq / max(t.outs, 1)]
			else:
				r.loc[movers] = [lg[(s, "ours")][0], lg[(s, "ours")][1]]
			row[f"mix_{n}"] = pred(r)
		tt = tgg[(s, T)]
		tpre, tpost = tt[tt.date < lo], tt[tt.date > hi]
		row["T_pre"], row["T_post"] = neutral_w162(tpre), neutral_w162(tpost)
		row["T_full"] = neutral_w162(tt)
		rows.append(row)
	L = pd.DataFrame(rows)
	return L, stats


def rtm_fit(tg: pd.DataFrame, ev: pd.DataFrame) -> dict:
	"""Team-only regression to the mean: T_post - 81 = b (T_pre - 81), fitted on 1998-2014 over
	ALL team-seasons, split at that season's median deadline pivot date (same block lengths)."""
	out = {}
	xs, ys, ws = [], [], []
	for s, d in tg[tg.season <= TRAIN_END].groupby("season"):
		Ds = ev.D[ev.season == s]
		if len(Ds) == 0:
			continue
		D = Ds.sort_values().iloc[len(Ds) // 2]
		for t, x in d.groupby("team"):
			a, bb = x[x.date < D - pd.Timedelta(days=GAP)], x[x.date > D + pd.Timedelta(days=GAP)]
			if len(a) < 20 or len(bb) < 20:
				continue
			xs.append(neutral_w162(a) - 81); ys.append(neutral_w162(bb) - 81); ws.append(min(len(a), len(bb)))
	xs, ys, ws = map(np.array, (xs, ys, ws))
	b = float((ws * xs * ys).sum() / (ws * xs * xs).sum())
	out["b"] = b
	out["n_team_seasons"] = int(len(xs))
	return out


def placebo_candidates(L: pd.DataFrame, tg: pd.DataFrame, mv: pd.DataFrame, b: float) -> list[np.ndarray]:
	"""For each event, the regression-to-mean-adjusted observed change around every eligible
	fake pivot date F: inside one segment of the season on one side of the real pivot (so no
	real deadline change falls between its pre and post), F at least 30 days from any counted
	move of that team, each side >= 20 games. Computed once; seeds then sample one F each."""
	tgg = {k: v.sort_values("date") for k, v in tg.groupby(["season", "team"])}
	big = mv[mv.w >= 0.01]
	out = []
	for r in L.itertuples():
		tt = tgg[(r.season, r.team)]
		mdates = big[(big.season == r.season) & (big.team == r.team)].date.to_numpy()
		vals = []
		for seg in (tt[tt.date < r.D - pd.Timedelta(days=GAP)], tt[tt.date > r.D + pd.Timedelta(days=GAP)]):
			for F in seg.date.unique():
				if len(mdates) and np.min(np.abs((mdates - np.datetime64(F)) / np.timedelta64(1, "D"))) < 30:
					continue
				a, bb = seg[seg.date < F - pd.Timedelta(days=GAP)], seg[seg.date > F + pd.Timedelta(days=GAP)]
				if len(a) >= 20 and len(bb) >= 20:
					ta, tb = neutral_w162(a), neutral_w162(bb)
					vals.append((tb - ta) - (b - 1) * (ta - 81))
		out.append(np.array(vals))
	return out


def placebo_obs(cands: list[np.ndarray], seed: int) -> np.ndarray:
	rng = np.random.default_rng(seed)
	return np.array([c[rng.integers(len(c))] if len(c) else np.nan for c in cands])


def score_ledger(L: pd.DataFrame, cols: list[str], mask: np.ndarray, label: str) -> list[dict]:
	"""beta, R^2 with bootstrap CIs, and paired differences against ours, on a subset."""
	d = L[mask]
	y, w = d.obs_adj.to_numpy(), np.minimum(d.npre, d.npost).to_numpy().astype(float)
	rng = np.random.default_rng(2026)
	idx = rng.integers(0, len(d), (NBOOT, len(d)))
	res = {}
	for c in cols:
		x = d[c].to_numpy()
		a, bta, r2 = wls(x, y, w)
		bs = np.array([wls(x[i], y[i], w[i])[1:] for i in idx])
		res[c] = (a, bta, r2, bs)
	rows = []
	ref = cols[0]
	for c in cols:
		a, bta, r2, bs = res[c]
		rows.append({"set": label, "predictor": c, "n_team_seasons": int(len(d)), "sd_pred_wins162": round(float(d[c].std()), 3),
			"alpha": round(float(a), 2), "beta": round(float(bta), 3), "beta_ci": ci(bs[:, 0]), "r2": round(float(r2), 4), "r2_ci": ci(bs[:, 1]),
			f"beta_minus_{ref}": round(float(bta - res[ref][1]), 3), "dbeta_ci": ci(bs[:, 0] - res[ref][3][:, 0]),
			f"r2_minus_{ref}": round(float(r2 - res[ref][2]), 4), "dr2_ci": ci(bs[:, 1] - res[ref][3][:, 1])})
	return rows


def q2() -> dict:
	tg = pd.read_parquet(SCR / "tg.parquet")
	ev = pd.read_parquet(SCR / "events.parquet")
	mv = pd.read_parquet(SCR / "moves.parquet")
	L, stats = build_ledger()
	rt = rtm_fit(tg, ev)
	b = rt["b"]
	L["obs"] = L.T_post - L.T_pre
	L["obs_adj"] = L.obs - (b - 1) * (L.T_pre - 81)
	L.to_parquet(SCR / "ledger.parquet", index=False)  # scratch only: contains rWAR-derived predictions
	mix = ["mix_ours", "mix_fgd", "mix_brd", "mix_rwar", "mix_smear", "mix_lgavg"]
	fullc = ["full_ours", "full_fgd", "full_brd"]
	prim = (L[mix + fullc].abs() >= 0.5).any(axis=1).to_numpy()
	test, train = L.season.isin(TEST).to_numpy(), (L.season <= TRAIN_END).to_numpy()
	allm = np.ones(len(L), bool)
	rows = []
	for lab, msk in (("primary set, test 2015-2025", prim & test), ("primary set, train 1998-2014", prim & train), ("primary set, all seasons", prim & allm),
			("all events, test 2015-2025", test), ("all events, all seasons", allm)):
		rows += score_ledger(L, mix, msk, lab + " | mixed (stayers on ours)")
		rows += score_ledger(L, fullc, msk, lab + " | full (every player on the system)")
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "q2_ledger.csv", index=False)
	# placebo pivots, seeds 1-20, regress placebo obs on the real predictors
	pl = []
	cands = placebo_candidates(L, tg, mv, b)
	for seed in range(1, 21):
		po = placebo_obs(cands, seed)
		for c in ["mix_ours", "mix_rwar", "full_ours"]:
			for lab, msk in (("primary, all seasons", prim), ("primary, test", prim & test)):
				ok = msk & ~np.isnan(po)
				w = np.minimum(L.npre, L.npost).to_numpy().astype(float)[ok]
				a, bta, r2 = wls(L[c].to_numpy()[ok], po[ok], w)
				pl.append({"seed": seed, "predictor": c, "set": lab, "beta": bta, "r2": r2, "n": int(ok.sum())})
	pl = pd.DataFrame(pl)
	pls = pl.groupby(["set", "predictor"]).agg(beta_mean=("beta", "mean"), beta_sd=("beta", "std"), beta_min=("beta", "min"), beta_max=("beta", "max"), r2_mean=("r2", "mean"), n=("n", "mean")).round(3).reset_index()
	pls.to_csv(RES / "q2_placebo.csv", index=False)
	# power summary
	pw = {"events_kept": int(len(L)), "primary_set": int(prim.sum()), "primary_test": int((prim & test).sum()), "primary_train": int((prim & train).sum()),
		"mean_arrivals": round(float(L.n_arr.mean()), 2), "mean_departures": round(float(L.n_dep.mean()), 2),
		"mean_arrival_share": round(float(L.arr_share.mean()), 3), "rwar_mover_rows": stats["rwar_movers"], "rwar_matched_share": round(stats["rwar_matched"] / max(stats["rwar_movers"], 1), 3),
		"rtm": rt, "sd_obs_adj_primary": round(float(L.obs_adj[prim].std()), 2), "sd_obs_adj_all": round(float(L.obs_adj.std()), 2),
		"sd_pred_primary": {c: round(float(L[c][prim].std()), 3) for c in mix + fullc},
		"corr_pred_between_systems_primary": L.loc[prim, mix + fullc].corr().round(3).to_dict()}
	# rough analytic SE of beta for a predictor with sd_pred, n, residual sd
	n, sx, sy = prim.sum(), L.mix_ours[prim].std(), L.obs_adj[prim].std()
	pw["approx_se_beta_primary"] = round(float(sy / (sx * np.sqrt(n))), 2)
	# leaderboard (ours only): top/bottom 10 deadline events by our predicted change, 2021-2025
	rec = L[L.season >= 2021].sort_values("full_ours")
	lb = pd.concat([rec.tail(10).iloc[::-1], rec.head(10)])[["season", "team", "D", "n_arr", "n_dep", "full_ours", "obs", "obs_adj"]].round(2)
	lb["D"] = lb.D.dt.strftime("%Y-%m-%d")
	lb.to_csv(RES / "q2_leaderboard_ours_2021_2025.csv", index=False)
	(RES / "q2_power.json").write_text(json.dumps(pw, indent="\t", default=str) + "\n")
	pd.set_option("display.width", 250)
	pd.set_option("display.max_columns", 30)
	print(tab.to_string()); print(pls.to_string()); print(json.dumps({k: v for k, v in pw.items() if k != "corr_pred_between_systems_primary"}, indent=1, default=str)); print(lb.to_string())
	return pw


if __name__ == "__main__":
	import sys
	what = sys.argv[1] if len(sys.argv) > 1 else "all"
	if what in ("all", "q2"):
		q2()
	if what in ("all", "q1"):
		import sys as _s
		_s.path.insert(0, str(HERE))
		import q1
		q1.main()
