"""Wild pitches + passed balls per pitch with runners on, scorer's label ignored:
  rate = season + pitcher + catcher   (weights = pitches, cells = game x battery).
Also the scorer-labelled parts (WP only, PB only) and blocked-pitch marks ('*',
2003+). Variance components by odd/even day, shares with bootstrap CIs, reliability,
mover tests, same-pitcher-different-catcher test, 2025 leaderboard.
Run from the worktree root. Writes out/wpb.txt and out/wpb_lead_2025.csv.
"""
import os, json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
os.makedirs(OUT, exist_ok=True)
log = open(f"{OUT}/wpb.txt", "w")
def P(*a):
	print(*a); print(*a, file=log); log.flush()

c = pd.read_parquet(f"{SCR}/wpb_cells.parquet")
c = c[(c.season != 2020) & (c.hp == 1) & (c.npit > 0)].reset_index(drop=True)
c["ev"] = c.wp + c.pb
for k in ["ev", "wp", "pb", "blk"]:
	c["r_" + k] = c[k] / c.npit
# run value of a WP/PB (pure rows)
r = load(TRAIN + TEST, ["season", "pa", "wp", "pb", "sb2", "cs2", "pko1", "bk", "dre", "br1_pre", "br2_pre", "br3_pre"],
         filt=lambda x: x[(x.pa == 0) & ((x.wp + x.pb) > 0) & (x.sb2 + x.cs2 + x.pko1 + x.bk == 0)])
V = r.dre.mean()
P(f"run value of a WP/PB (pure rows, 1998-2025 ex 2020): {V:.3f} runs, n={len(r)}")
FAC = {"pitcher": ("pitcher", 1), "catcher": ("f2", 1)}
CTX = ["season"]
MIN = {"pitcher": 1500, "catcher": 5000}
res = {}
for era, ys in [("train", TRAIN), ("test", TEST)]:
	df = c[c.season.isin(ys)].reset_index(drop=True)
	for y in ["r_ev", "r_wp", "r_pb"] + (["r_blk"] if True else []):
		sub = df if y != "r_blk" else df[df.season >= 2003].reset_index(drop=True)
		p = np.average(sub[y], weights=sub.npit)
		vc = varcomp(sub, y, "npit", FAC, CTX, MIN)
		lam = {k: (p * (1 - p) / v[0] if v[0] > 1e-14 else 1e9) for k, v in vc.items()}
		s, ci = share(vc["pitcher"], vc["catcher"])
		P(f"\n[{era} {y}] rate/pitch {p:.5f}; pitcher share {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}]")
		for k, v in vc.items():
			P(f"  {k:8s} tau={np.sqrt(max(v[0],0)):.5f} raw split-half r={v[1]:.3f} levels={v[2]} lambda={lam[k]:.0f}")
		res[(era, y)] = dict(p=p, lam=lam, share=(s, list(ci)), tau={k: float(np.sqrt(max(v[0], 0))) for k, v in vc.items()})
	cn = df.groupby(["season", "f2"]).npit.sum().groupby("season").apply(lambda s: s.nlargest(30).median()).median()
	pn = df.groupby(["season", "pitcher"]).npit.sum().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	for k, n in [("catcher", cn), ("pitcher", pn)]:
		P(f"  {era} SD true {k} WP+PB effect: {res[(era,'r_ev')]['tau'][k] * n * V:.2f} runs/season at {n:.0f} pitches with runners on")
	res[(era, "n")] = (cn, pn)

# tuned fits (train lambdas) for reliability and validation
lam = res[("train", "r_ev")]["lam"]
TF = {"pitcher": ("pitcher", lam["pitcher"]), "catcher": ("f2", lam["catcher"])}
for era, ys in [("train", TRAIN), ("test", TEST)]:
	df = c[c.season.isin(ys)].reset_index(drop=True)
	sh, _, _ = split_half(df, "r_ev", "npit", TF, CTX, MIN)
	P(f"\n{era} tuned split-half r (WP+PB): " + ", ".join(f"{k} {v[0]:.3f} (n={v[1]})" for k, v in sh.items()))
seasons = sorted(c.season.unique())
fits = season_fits(c, "r_ev", "npit", TF, CTX, seasons)
c["catcher"] = c.f2
for fac, col, mn in [("catcher", "f2", 3000), ("pitcher", "pitcher", 800)]:
	mt, fr = mover_test(c, "npit", fits, fac, col, mn)
	P(f"year-to-year {fac} (crossed model): " + "; ".join(f"{k} r={v[0]:.3f} [{v[1][0]:.2f},{v[1][1]:.2f}] n={v[2]}" for k, v in mt.items()))
# naive: catcher raw rate (no pitcher control) and pitcher raw
for fac, col, mn in [("catcher", "f2", 3000), ("pitcher", "pitcher", 800)]:
	nf = season_fits(c, "r_ev", "npit", {fac: (col, lam[fac])}, CTX, seasons)
	mt, _ = mover_test(c, "npit", nf, fac, col, mn)
	P(f"year-to-year {fac} (naive, alone in model): " + "; ".join(f"{k} r={v[0]:.3f} [{v[1][0]:.2f},{v[1][1]:.2f}] n={v[2]}" for k, v in mt.items()))
sl = within_test(c, "r_ev", "npit", TF, CTX, fits, grp="pitcher", tgt="catcher", min_cell=150)
P(f"same pitcher-season, different catchers: slope of residual on catcher's other-season effect = {sl[0]:.2f} [{sl[1][0]:.2f},{sl[1][1]:.2f}] ({sl[2]} pitcher-seasons, {sl[3]} cells)")
sl = within_test(c, "r_ev", "npit", TF, CTX, fits, grp="catcher", tgt="pitcher", min_cell=150)
P(f"same catcher-season, different pitchers: slope on pitcher's other-season effect = {sl[0]:.2f} [{sl[1][0]:.2f},{sl[1][1]:.2f}] ({sl[2]} catcher-seasons, {sl[3]} cells)")
# label check: how the scorer splits each player's effect
for k in ["pitcher", "catcher"]:
	tw, tp = res[("train", "r_wp")]["tau"][k], res[("train", "r_pb")]["tau"][k]
	P(f"train {k}: true SD on WP-labelled {tw:.5f}, on PB-labelled {tp:.5f}")
# leaderboard 2025
nm = names()
e = fits[2025]
n25 = c[c.season == 2025]
for fac, col in [("catcher", "f2"), ("pitcher", "pitcher")]:
	npit = n25.groupby(col).npit.sum()
	runs = (-e[fac] * npit * V).rename("runs_saved")
	t = pd.DataFrame({"name": runs.index.map(nm), "pitches_runners_on": npit, "runs_saved": runs.round(2)}).dropna()
	t = t[t.pitches_runners_on >= (2000 if fac == "catcher" else 400)].sort_values("runs_saved")
	pd.concat([t.tail(10)[::-1], t.head(10)]).to_csv(f"{OUT}/wpb_lead_2025_{fac}.csv")
	P(f"\n2025 {fac} WP+PB runs saved (crossed model), top/bottom 10:\n" + pd.concat([t.tail(10)[::-1], t.head(10)]).to_string())
json.dump({str(k): v for k, v in res.items()}, open(f"{SCR}/wpb_tune.json", "w"), default=float, indent=1)
