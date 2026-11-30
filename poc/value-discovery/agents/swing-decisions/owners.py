"""Who owns each slice of a pitch: batter + pitcher (+ catcher) additive effects, conserving.

Run from the worktree root after build.py:  python3 poc/value-discovery/agents/swing-decisions/owners.py 2025

Why: in analyze.py the batter's 'eye' runs (dec) are reliable for the PITCHER too (split-half r ~0.5 over the
batters he faced), so crediting all of dec to the batter credits him for his opponents' deception. Same for
contact (xs) and for location faced (ex: some hitters are pitched around). For each slice c we fit
    c = mu + b[batter] + p[pitcher] (+ k[catcher])  + e
by ridge backfitting, ridge strength per role = noise variance / true-effect variance (method of moments from
odd/even-date halves, a fixed rule, not tuned). Then each pitch's c is ALLOCATED, exactly:
    dec : pitcher gets p ('deception'), batter gets c - p ('eye')
    xs  : pitcher gets p ('contact suppression'), batter gets c - p ('bat')
    ex  : batter gets b ('pitched around'), pitcher gets the rest ('location'). A catcher term was tried and dropped:
          the within-pitcher catcher test in analyze.py finds no reliable catcher effect on location (r~0.1), so
          the additive model's catcher term was soaking up staff/team effects.
    call: catcher k ('framing'), pitcher p, batter b, the rest to a no-player umpire/luck bucket
so the shares of every pitch sum to its c and nothing is created or counted twice.
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import names, boot_r, sb  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
RES = os.path.join(HERE, "results")

SPEC = {"dec": ["batter", "pitcher"], "xs": ["batter", "pitcher"], "ex": ["batter", "pitcher"], "call": ["batter", "pitcher", "fielder_2"]}


def mom_lambda(d, c, role, min_half=400):
	"""Noise/true variance ratio for one role from split-half covariance of raw per-player means."""
	g = d.groupby([role, "fold"])[c].agg(["sum", "size"])
	a = g.xs(0, level="fold")
	b = g.xs(1, level="fold")
	j = a.index.intersection(b.index)
	a, b = a.loc[j], b.loc[j]
	ok = (a["size"] >= min_half) & (b["size"] >= min_half)
	ma = (a["sum"] / a["size"])[ok]
	mb = (b["sum"] / b["size"])[ok]
	true_var = max(np.cov(ma, mb)[0, 1], 1e-12)
	return float(d[c].var() / true_var), float(true_var)


def fit_effects(d, c, roles, lam, iters=25):
	y = d[c].to_numpy(float)
	mu = y.mean()
	codes = {r: pd.factorize(d[r])[0] for r in roles}
	uniq = {r: pd.factorize(d[r])[1] for r in roles}
	eff = {r: np.zeros(len(uniq[r])) for r in roles}
	n = {r: np.bincount(codes[r], minlength=len(uniq[r])).astype(float) for r in roles}
	for _ in range(iters):
		for r in roles:
			others = sum(eff[o][codes[o]] for o in roles if o != r)
			res = y - mu - others
			eff[r] = np.bincount(codes[r], weights=res, minlength=len(uniq[r])) / (n[r] + lam[r])
	# centre each owner's effect to a pitch-weighted league mean of zero, so a share is 'above the average
	# pitcher/batter/catcher on these pitches'; the mean stays with the slice's default owner (conservation kept)
	per_pitch = {r: eff[r][codes[r]] - eff[r][codes[r]].mean() for r in roles}
	tables = {r: pd.DataFrame({"eff": eff[r], "n": n[r]}, index=uniq[r]) for r in roles}
	return mu, per_pitch, tables


def main():
	season = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
	d = pd.read_parquet(os.path.join(SCR, f"ledger_{season}.parquet"))
	d = d[d.v.notna() & d.model_ok].copy()
	d["fielder_2"] = d.fielder_2.fillna(-1).astype(np.int64)
	nm = names()
	log = []
	def say(*a):
		s = " ".join(str(t) for t in a)
		print(s)
		log.append(s)
	shares = pd.DataFrame(index=d.index)
	adj = pd.DataFrame(index=d.index)
	rel_rows = []
	lam_rows = []
	for c, roles in SPEC.items():
		lam = {}
		for r in roles:
			lam[r], tv = mom_lambda(d, c, r)
			lam_rows.append(dict(slice=c, role=r, ridge_pitches=lam[r], true_sd_per_pitch=np.sqrt(tv)))
		mu, pp, tabs = fit_effects(d, c, roles, lam)
		# fold-separate fits for reliability of each owner's effect
		fold_tabs = [fit_effects(d[d.fold == f], c, roles, lam)[2] for f in (0, 1)]
		for r in roles:
			a, b = fold_tabs[0][r], fold_tabs[1][r]
			j = a.index.intersection(b.index)
			ok = (a.loc[j, "n"] >= 400) & (b.loc[j, "n"] >= 400)
			rr, lo, hi, nn = boot_r(a.loc[j, "eff"][ok], b.loc[j, "eff"][ok])
			rel_rows.append(dict(slice=c, owner=r, r=rr, lo=lo, hi=hi, n=nn, full_season_rel=sb(rr)))
			say(f"{c} owner={r}: ridge={lam[r]:.0f} pitches; effect SD across players(n>=1000)={tabs[r].eff[tabs[r].n >= 1000].std() * 1000:.2f} runs/1000 pitches; split-half r of fold-fitted effects {rr:.3f} [{lo:.3f},{hi:.3f}] n={nn}")
		y = d[c].to_numpy(float)
		if c in ("dec", "xs"):
			shares[f"{c}_pitcher"] = pp["pitcher"]
			adj[f"{c}_padj"] = y - mu - pp["batter"]  # opponent-adjusted raw value, for per-stint pitcher tests
			shares[f"{c}_batter"] = y - pp["pitcher"]
		elif c == "ex":
			shares["ex_batter"] = pp["batter"]
			shares["ex_pitcher"] = y - pp["batter"]
		else:
			shares["call_catcher"] = pp["fielder_2"]
			shares["call_pitcher"] = pp["pitcher"]
			shares["call_batter"] = pp["batter"]
			shares["call_ump"] = y - pp["fielder_2"] - pp["pitcher"] - pp["batter"]
	chk = shares.sum(axis=1) - d[["dec", "xs", "ex", "call"]].sum(axis=1)
	say(f"conservation of the allocation: max |sum of shares - sum of slices| = {chk.abs().max():.2e}")
	pd.DataFrame(lam_rows).to_csv(os.path.join(RES, "owners_ridge.csv"), index=False, float_format="%.5f")
	rel = pd.DataFrame(rel_rows)
	rel.to_csv(os.path.join(RES, "owners_reliability.csv"), index=False, float_format="%.4f")
	# how much does the opponent adjustment move batter eye / bat and pitcher location?
	x = pd.concat([d[["batter", "pitcher", "fielder_2", "fold", "dec", "xs", "ex", "call", "stuff", "bat_speed", "is_swing", "bat_team", "fld_team", "game_date"]], shares, adj], axis=1)
	bt = x.groupby("batter")[["dec", "xs", "ex", "dec_batter", "xs_batter", "ex_batter", "call_batter"]].sum()
	bt["n"] = x.groupby("batter").size()
	bt = bt[bt.n >= 1500]
	say(f"batters >=1500 pitches n={len(bt)}: SD raw eye {bt.dec.std():.2f} runs, adjusted eye {bt.dec_batter.std():.2f}, corr {bt.dec.corr(bt.dec_batter):.3f}; "
		f"SD of the deception moved off batters {(bt.dec - bt.dec_batter).std():.2f}")
	say(f"  raw bat SD {bt["xs"].std():.2f}, adjusted bat SD {bt.xs_batter.std():.2f}, corr {bt["xs"].corr(bt.xs_batter):.3f}; pitched-around (ex_batter) SD {bt.ex_batter.std():.2f} runs, location faced SD {bt.ex.std():.2f}")
	pt = x.groupby("pitcher")[["ex", "ex_pitcher", "dec_pitcher", "xs_pitcher", "call_pitcher"]].sum()
	pt["n"] = x.groupby("pitcher").size()
	pt = pt[pt.n >= 1500]
	say(f"pitchers >=1500 pitches n={len(pt)}: SD (runs, pitcher-positive) location raw {pt.ex.std():.2f}, adjusted {pt.ex_pitcher.std():.2f}; deception {pt.dec_pitcher.std():.2f}; suppression {pt.xs_pitcher.std():.2f}; pitcher call share {pt.call_pitcher.std():.2f}")
	ct = x.groupby("fielder_2")[["call_catcher"]].sum()
	ct["n"] = x.groupby("fielder_2").size()
	ct = ct[ct.n >= 3000]
	say(f"catchers >=3000 pitches n={len(ct)}: SD framing {ct.call_catcher.std():.2f} runs")
	tot = x[[c for c in shares.columns]].sum()
	say("league totals of shares: " + ", ".join(f"{k}={v:.1f}" for k, v in tot.items()))
	# movers vs stayers for the pitcher's deception and suppression shares and batter's adjusted eye/bat
	cut = pd.Timestamp(f"{season}-07-31")
	x["gd"] = pd.to_datetime(x.game_date)
	mv = []
	for role, team, cols, sign in [("pitcher", "fld_team", ["dec_padj", "xs_padj", "ex_pitcher"], -1), ("batter", "bat_team", ["dec_batter", "xs_batter"], 1)]:
		teams = x.groupby(role)[team].nunique()
		for lab, ids, stint in [("movers", teams[teams == 2].index, None), ("stayers", teams[teams == 1].index, "date")]:
			y = x[x[role].isin(ids)]
			if stint is None:
				first = y.sort_values("gd").groupby(role)[team].first()
				st = (y[team] != y[role].map(first)).astype(int)
			else:
				st = (y.gd > cut).astype(int)
			g = y.assign(st=st, n=1.0).groupby([role, "st"])[cols + ["n"]].sum()
			a = g.xs(0, level="st")
			b = g.xs(1, level="st")
			j = a.index.intersection(b.index)
			a, b = a.loc[j], b.loc[j]
			ok = (a.n >= 300) & (b.n >= 300)
			for c in cols:
				rr, lo, hi, nn = boot_r((a[c] / a.n)[ok], (b[c] / b.n)[ok])
				mv.append(dict(role=role, group=lab, share=c, r=rr, lo=lo, hi=hi, n=nn))
	mv = pd.DataFrame(mv)
	mv.to_csv(os.path.join(RES, "owners_movers.csv"), index=False, float_format="%.4f")
	say(mv.to_string())
	# independent physical check of the contact seam: pitcher suppression share vs the pitch-physics 'stuff' value
	# (velocity, movement, extension, spin only; no outcome of this pitcher enters it except via league fits), and
	# batter bat share vs tracked bat speed (a measurement of the bat, not the ball)
	g = x.groupby("pitcher").agg(sup=("xs_padj", "mean"), stuff=("stuff", "mean"), n=("xs", "size"))
	g = g[g.n >= 1000]
	rr, lo, hi, nn = boot_r(g.sup, g.stuff)
	say(f"pitchers: corr(opponent-adjusted contact value allowed per pitch, physics stuff value per pitch) r={rr:.3f} [{lo:.3f},{hi:.3f}] n={nn}")
	sw = x[x.is_swing]
	g = sw.groupby("batter").agg(bat=("xs_batter", "mean"), bsp=("bat_speed", "mean"), n=("xs", "size"), nb=("bat_speed", "count"))
	g = g[(g.n >= 500) & (g.nb >= 300)]
	rr, lo, hi, nn = boot_r(g.bat, g.bsp)
	say(f"batters: corr(opponent-adjusted bat runs per swing, mean bat speed) r={rr:.3f} [{lo:.3f},{hi:.3f}] n={nn}")
	g = sw.groupby("batter").agg(eye=("dec_batter", "mean"), bsp=("bat_speed", "mean"), n=("xs", "size"), nb=("bat_speed", "count"))
	g = g[(g.n >= 500) & (g.nb >= 300)]
	rr, lo, hi, nn = boot_r(g.eye, g.bsp)
	say(f"batters: corr(eye runs per swing, mean bat speed) r={rr:.3f} [{lo:.3f},{hi:.3f}] n={nn} (eye should not need bat speed)")
	# leaderboards (runs, positive = good for the player)
	out = []
	def add(tab, col, sign, label, nmin):
		t = tab[tab.n >= nmin].copy()
		t["runs"] = sign * t[col]
		t = t.sort_values("runs", ascending=False)
		for end, part in [("top", t.head(10)), ("bottom", t.tail(10).iloc[::-1])]:
			for rank, (k_, r) in enumerate(part.iterrows(), 1):
				out.append(dict(board=label, end=end, rank=rank, player=nm.get(k_, str(k_)), mlbam=k_, runs=r.runs, pitches=int(r.n)))
	bt2 = x.groupby("batter")[["dec_batter", "xs_batter", "ex_batter"]].sum().assign(n=x.groupby("batter").size())
	pt2 = x.groupby("pitcher")[["ex_pitcher", "dec_pitcher", "xs_pitcher"]].sum().assign(n=x.groupby("pitcher").size())
	ct2 = x.groupby("fielder_2")[["call_catcher"]].sum().assign(n=x.groupby("fielder_2").size())
	add(bt2, "dec_batter", 1, "batter runs from the eye (opponent-adjusted)", 1500)
	add(bt2, "xs_batter", 1, "batter runs from the bat (opponent-adjusted)", 1500)
	add(bt2, "ex_batter", 1, "batter pitched-around runs", 1500)
	add(pt2, "ex_pitcher", -1, "pitcher runs from location", 1500)
	add(pt2, "dec_pitcher", -1, "pitcher deception runs (bad swing decisions induced)", 1500)
	add(pt2, "xs_pitcher", -1, "pitcher contact-suppression runs", 1500)
	add(ct2, "call_catcher", -1, "catcher framing runs", 3000)
	pd.DataFrame(out).to_csv(os.path.join(RES, f"owners_leaders_{season}.csv"), index=False, float_format="%.1f")
	x[["batter", "pitcher", "fielder_2"] + list(shares.columns)].to_parquet(os.path.join(SCR, f"shares_{season}.parquet"))
	open(os.path.join(RES, "owners.log"), "w").write("\n".join(log) + "\n")


if __name__ == "__main__":
	main()
