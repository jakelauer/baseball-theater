"""Player-level tests of the pitch ledger split. Run from the worktree root after build.py:
    python3 poc/value-discovery/agents/swing-decisions/analyze.py 2025 [2024 ...]

Writes results/*.csv (our own derived stats only) and prints a log.
Components per pitch (batting-team runs, context-neutral linear-weight ledger):
  v = ex + dec + xs + call + bip + unm   (exact)
  pitcher:  location = -ex ; stuff = -stuff (variant S carves it out of xs)
  batter:   eye = dec ; bat = xs (variant S: xs - stuff) ; bip residual and calls are not the batter's
  catcher/umpire: call (taken-pitch outcome minus its expectation)
"""
import os
import sys
import glob
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
RES = os.path.join(HERE, "results")
REG = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register"
RNG = np.random.default_rng(20251130)
COMP = ["v", "ex", "dec", "xs", "call", "bip", "unm", "stuff"]


def names():
	frames = [pd.read_csv(f, usecols=["key_mlbam", "name_first", "name_last"], dtype=str) for f in glob.glob(os.path.join(REG, "people-*.csv"))]
	p = pd.concat(frames).dropna(subset=["key_mlbam"])
	p["key_mlbam"] = p.key_mlbam.astype(float).astype(np.int64)
	return (p.name_first.fillna("") + " " + p.name_last.fillna("")).groupby(p.key_mlbam).first()


def boot_r(a, b, reps=2000):
	"""Pearson r with a bootstrap 95% interval over players."""
	a = np.asarray(a, float)
	b = np.asarray(b, float)
	r = np.corrcoef(a, b)[0, 1]
	n = len(a)
	rs = np.empty(reps)
	for i in range(reps):
		j = RNG.integers(0, n, n)
		rs[i] = np.corrcoef(a[j], b[j])[0, 1]
	return r, np.nanpercentile(rs, 2.5), np.nanpercentile(rs, 97.5), n


def sb(r):
	"""Spearman-Brown: reliability of the full season from the split-half r."""
	return 2 * r / (1 + r) if r > -1 else np.nan


def role_frame(d, role):
	"""Per-player components oriented so that positive = good for that player."""
	sign = 1.0 if role == "batter" else -1.0
	key = {"batter": "batter", "pitcher": "pitcher", "catcher": "fielder_2"}[role]
	x = d.assign(n=1.0)
	cols = {c: x[c] * sign for c in COMP}
	x = x.assign(**cols)
	x["key"] = x[key]
	# derived slices
	x["bat_S"] = x["xs"] - x["stuff"]  # variant S batter bat (sign already applied)
	x["result"] = x.v - x.ex  # what happened after the pitch was placed
	x["swing"] = x.is_swing.astype(float)
	x["pa_end"] = x.term.astype(float)
	return x


def split_half(x, comps, min_half):
	g = x.groupby(["key", "fold"])[comps + ["n"]].sum()
	rows = []
	g0 = g.xs(0, level="fold")
	g1 = g.xs(1, level="fold")
	j = g0.index.intersection(g1.index)
	g0, g1 = g0.loc[j], g1.loc[j]
	ok = (g0.n >= min_half) & (g1.n >= min_half)
	for c in comps:
		a = (g0[c] / g0.n)[ok]
		b = (g1[c] / g1.n)[ok]
		r, lo, hi, n = boot_r(a, b)
		rows.append(dict(stat=c, r=r, lo=lo, hi=hi, n=n, full_season_rel=sb(r)))
	return pd.DataFrame(rows), g0[ok], g1[ok]


def main():
	seasons = [int(s) for s in sys.argv[1:]] or [2025]
	os.makedirs(RES, exist_ok=True)
	nm = names()
	log = []
	def say(*a):
		s = " ".join(str(t) for t in a)
		print(s)
		log.append(s)
	all_rel = []
	per_season = {}
	for season in seasons:
		d = pd.read_parquet(os.path.join(SCR, f"ledger_{season}.parquet"))
		d = d[d.v.notna()].copy()
		say(f"== {season}: pitches with ledger value {len(d)}; modelled (swing/take with location) {d.model_ok.sum()}")
		# 1. ledger agreement with Savant delta_run_exp
		k = d.delta_run_exp.notna()
		for lab, m in [("all", k), ("non-terminal", k & ~d.term), ("PA-ending", k & d.term)]:
			say(f"agreement {lab}: corr(RE24 ledger, delta_run_exp)={np.corrcoef(d.v_re[m], d.delta_run_exp[m])[0, 1]:.3f}; "
				f"corr(LW ledger, delta_run_exp)={np.corrcoef(d.v[m], d.delta_run_exp[m])[0, 1]:.3f}; n={m.sum()}")
		bs = d[k].groupby("batter")[["v_re", "delta_run_exp", "v"]].sum()
		bs = bs[d[k].groupby("batter").size() >= 1500]
		say(f"batter-season sums (>=1500 pitches, n={len(bs)}): corr RE24 ledger vs delta_run_exp {bs.v_re.corr(bs.delta_run_exp):.3f}; LW ledger vs delta_run_exp {bs.v.corr(bs.delta_run_exp):.3f}")
		# conservation
		parts = d[["ex", "dec", "xs", "call", "bip", "unm"]].sum(axis=1)
		say(f"conservation: max |v - sum(parts)| per pitch = {np.abs(d.v - parts).max():.2e}")
		pa = d.groupby("pa").agg(v=("v", "sum"), lw=("lw_pa", "first"))
		const = (pa.lw - pa.v)
		say(f"PA telescoping: sum of pitch values = LW(event) - V(0-0); V(0-0) = {-const.mean():.5f}, spread of the constant {const.std():.2e}")
		say("league totals of each part (runs): " + ", ".join(f"{c}={d[c].sum():.1f}" for c in COMP))
		say("per-pitch SD of each part: " + ", ".join(f"{c}={d[c].std():.4f}" for c in COMP))
		per_season[season] = d
		# 2. split-half reliability
		for role, comps, mh in [("batter", ["v", "dec", "xs", "bat_S", "ex", "call", "bip", "result"], 400),
				("pitcher", ["v", "ex", "stuff", "result", "dec", "xs", "call", "bip"], 400),
				("catcher", ["call", "ex", "v"], 400)]:
			x = role_frame(d, role)
			rel, _, _ = split_half(x, comps, mh)
			rel.insert(0, "role", role)
			rel.insert(0, "season", season)
			all_rel.append(rel)
			for _, r in rel.iterrows():
				say(f"split-half {season} {role:8s} {r.stat:7s} r={r.r:.3f} [{r.lo:.3f},{r.hi:.3f}] n={r.n} full-season rel={r.full_season_rel:.3f}")
	rel = pd.concat(all_rel)
	rel.to_csv(os.path.join(RES, "reliability.csv"), index=False, float_format="%.4f")
	main_season = max(seasons)
	d = per_season[main_season]
	# 3. predictive: odd-fold components -> even-fold total (both directions, averaged), batters
	x = role_frame(d, "batter")
	_, g0, g1 = split_half(x, ["v", "dec", "xs", "ex", "call", "bip"], 400)
	rows = []
	for c in ["v", "dec", "xs", "ex", "call", "bip"]:
		r1 = np.corrcoef(g0[c] / g0.n, g1.v / g1.n)[0, 1]
		r2 = np.corrcoef(g1[c] / g1.n, g0.v / g0.n)[0, 1]
		rows.append(dict(predictor=c, target="other-half batter total v per pitch", r=(r1 + r2) / 2, n=len(g0)))
	def r2fit(A, y):
		A = np.column_stack([np.ones(len(y)), A])
		coef, *_ = np.linalg.lstsq(A, y, rcond=None)
		res = y - A @ coef
		return 1 - res.var() / y.var(), coef
	for lab, cols in [("total only", ["v"]), ("eye+bat", ["dec", "xs"]), ("eye+bat+faced+bip+calls", ["dec", "xs", "ex", "call", "bip"])]:
		ra, ca = r2fit(np.column_stack([g0[c] / g0.n for c in cols]), (g1.v / g1.n).to_numpy())
		rb, cb = r2fit(np.column_stack([g1[c] / g1.n for c in cols]), (g0.v / g0.n).to_numpy())
		rows.append(dict(predictor=lab, target="other-half total, R2 (in-sample OLS, mean of both directions)", r=(ra + rb) / 2, n=len(g0)))
	pred = pd.DataFrame(rows)
	pred.to_csv(os.path.join(RES, "predictive_batter.csv"), index=False, float_format="%.4f")
	say(pred.to_string())
	# 4. year-to-year if two seasons
	if len(seasons) >= 2:
		yy = []
		a_s, b_s = seasons[-2], seasons[-1]
		sa_, sb_ = sorted([a_s, b_s])
		for role, comps in [("batter", ["v", "dec", "xs", "bat_S", "ex", "call", "bip"]), ("pitcher", ["v", "ex", "stuff", "result", "bip"]), ("catcher", ["call"])]:
			ga = role_frame(per_season[sa_], role).groupby("key")[comps + ["n"]].sum()
			gb = role_frame(per_season[sb_], role).groupby("key")[comps + ["n"]].sum()
			j = ga.index.intersection(gb.index)
			ga, gb = ga.loc[j], gb.loc[j]
			ok = (ga.n >= 1000) & (gb.n >= 1000)
			for c in comps:
				r, lo, hi, n = boot_r((ga[c] / ga.n)[ok], (gb[c] / gb.n)[ok])
				yy.append(dict(role=role, stat=c, r=r, lo=lo, hi=hi, n=n))
				say(f"year-to-year {sa_}->{sb_} {role} {c}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
		pd.DataFrame(yy).to_csv(os.path.join(RES, "year_to_year.csv"), index=False, float_format="%.4f")
	# 5. movers vs stayers (portability), batters and pitchers; main season
	mv = []
	cut = pd.Timestamp(f"{main_season}-07-31")
	dd = d.assign(gd=pd.to_datetime(d.game_date))
	for role, team_col, comps in [("batter", "bat_team", ["v", "dec", "xs", "ex"]), ("pitcher", "fld_team", ["v", "ex", "stuff", "result"])]:
		x = role_frame(dd, role)
		teams = x.groupby("key")[team_col].nunique()
		movers = teams[teams == 2].index
		stayers = teams[teams == 1].index
		xm = x[x.key.isin(movers)]
		first_team = xm.sort_values("gd").groupby("key")[team_col].first()
		xm = xm.assign(stint=(xm[team_col] != xm.key.map(first_team)).astype(int))
		xs_ = x[x.key.isin(stayers)].assign(stint=lambda t: (t.gd > cut).astype(int))
		for lab, xx in [("movers (old team vs new team)", xm), ("stayers (before vs after Jul 31)", xs_)]:
			g = xx.groupby(["key", "stint"])[comps + ["n"]].sum()
			a = g.xs(0, level="stint")
			b = g.xs(1, level="stint")
			j = a.index.intersection(b.index)
			a, b = a.loc[j], b.loc[j]
			ok = (a.n >= 300) & (b.n >= 300)
			for c in comps:
				r, lo, hi, n = boot_r((a[c] / a.n)[ok], (b[c] / b.n)[ok])
				mv.append(dict(role=role, group=lab, stat=c, r=r, lo=lo, hi=hi, n=n, median_pitches_each=float(np.median(np.minimum(a.n[ok], b.n[ok])))))
	mv = pd.DataFrame(mv)
	mv.to_csv(os.path.join(RES, "movers_stayers.csv"), index=False, float_format="%.4f")
	say(mv.to_string())
	# 6. teammate invariance: does a pitcher's location value depend on his catcher? within-pitcher catcher effects,
	# estimated on fold 0 and fold 1 separately; if catchers truly shift location value, their effects correlate.
	ti = []
	x = role_frame(d, "pitcher")
	for c in ["ex", "call", "result"]:
		effs = []
		for f in (0, 1):
			xf = x[x.fold == f]
			pc = xf.groupby(["key", "fielder_2"]).agg(s=(c, "sum"), n=("n", "sum")).reset_index()
			pm = xf.groupby("key").agg(S=(c, "sum"), N=("n", "sum"))
			pc = pc.join(pm, on="key")
			pc = pc[(pc.n >= 100) & (pc.N - pc.n >= 100)]
			pc["dev"] = pc.s / pc.n - (pc.S - pc.s) / (pc.N - pc.n)  # this catcher vs the same pitcher's other catchers
			pc["w"] = 1.0 / (1.0 / pc.n + 1.0 / (pc.N - pc.n))
			e = pc.groupby("fielder_2").apply(lambda t: pd.Series({"eff": np.average(t.dev, weights=t.w), "w": t.w.sum()}), include_groups=False)
			effs.append(e)
		j = effs[0].index.intersection(effs[1].index)
		ok = (effs[0].loc[j, "w"] >= 400) & (effs[1].loc[j, "w"] >= 400)
		r, lo, hi, n = boot_r(effs[0].loc[j, "eff"][ok], effs[1].loc[j, "eff"][ok])
		ti.append(dict(stat=c, meaning="catcher effect on pitchers' (within-pitcher) value, fold 0 vs fold 1", r=r, lo=lo, hi=hi, n=n))
		say(f"teammate invariance: catcher's within-pitcher effect on {c}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	pd.DataFrame(ti).to_csv(os.path.join(RES, "catcher_invariance.csv"), index=False, float_format="%.4f")
	# 7. count ledger slices (I20/P18): batter v by pre-pitch count group; and first-pitch decisions
	cg = {0: "first pitch 0-0", 3: "hitter ahead", 6: "hitter ahead", 9: "hitter ahead", 7: "hitter ahead", 10: "hitter ahead",
		4: "even", 8: "even", 1: "pitcher ahead", 2: "pitcher ahead", 5: "pitcher ahead", 11: "full 3-2"}
	x = role_frame(d, "batter")
	x["cg"] = x.cnt.map(cg)
	rows = []
	for gname in sorted(set(cg.values())):
		y = x[x.cg == gname]
		for c in ["v", "dec", "xs"]:
			g = y.groupby(["key", "fold"])[[c, "n"]].sum()
			a = g.xs(0, level="fold")
			b = g.xs(1, level="fold")
			j = a.index.intersection(b.index)
			a, b = a.loc[j], b.loc[j]
			tot = x.groupby(["key", "fold"]).n.sum()
			ok = (tot.xs(0, level="fold").reindex(j) >= 400) & (tot.xs(1, level="fold").reindex(j) >= 400) & (a.n >= 30) & (b.n >= 30)
			r, lo, hi, n = boot_r((a[c] / a.n)[ok], (b[c] / b.n)[ok])
			rows.append(dict(count_group=gname, stat=c, league_runs=y[c].sum(), pitches=len(y), r=r, lo=lo, hi=hi, n=n))
	cl = pd.DataFrame(rows)
	cl.to_csv(os.path.join(RES, "count_slices.csv"), index=False, float_format="%.4f")
	say(cl.to_string())
	# 8. play-level independent check: batter bat runs vs bat speed (tracked bat, not ball)
	sw = d[d.is_swing & d.bat_speed.notna() & d.model_ok]
	say(f"per-swing corr(bat runs xs, bat speed) = {np.corrcoef(sw["xs"], sw.bat_speed)[0, 1]:.3f} (n={len(sw)}); "
		f"corr(decision runs dec, bat speed) = {np.corrcoef(sw.dec, sw.bat_speed)[0, 1]:.3f}")
	bp = sw.groupby("batter").agg(xs=("xs", "mean"), dec=("dec", "mean"), bsp=("bat_speed", "mean"), n=("xs", "size"))
	bp = bp[bp.n >= 500]
	for c in ["xs", "dec"]:
		r, lo, hi, n = boot_r(bp[c], bp.bsp)
		say(f"batter level: corr(mean {c} per swing, mean bat speed) r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	# 9. leaderboards (main season), runs (positive = good for the player)
	def board(role, comps, min_n, label):
		x = role_frame(d, role)
		g = x.groupby("key")[comps + ["n", "pa_end"]].sum()
		g = g[g.n >= min_n]
		g["name"] = g.index.map(nm)
		out = []
		for c in comps:
			s = g.sort_values(c, ascending=False)
			for rank, (k_, r) in enumerate(s.head(10).iterrows(), 1):
				out.append(dict(board=label, stat=c, end="top", rank=rank, player=r["name"], mlbam=k_, runs=r[c], pitches=int(r.n)))
			for rank, (k_, r) in enumerate(s.tail(10).iloc[::-1].iterrows(), 1):
				out.append(dict(board=label, stat=c, end="bottom", rank=rank, player=r["name"], mlbam=k_, runs=r[c], pitches=int(r.n)))
		return pd.DataFrame(out)
	lb = pd.concat([board("batter", ["dec", "xs", "v"], 1500, "batter"), board("pitcher", ["ex", "stuff", "result", "v"], 1500, "pitcher"),
		board("catcher", ["call"], 3000, "catcher")])
	lb.to_csv(os.path.join(RES, f"leaders_{main_season}.csv"), index=False, float_format="%.1f")
	open(os.path.join(RES, "analyze.log"), "w").write("\n".join(log) + "\n")


if __name__ == "__main__":
	main()
