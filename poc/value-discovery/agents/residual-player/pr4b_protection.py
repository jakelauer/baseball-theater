"""P-R4b: protection. Does the man on deck change what the batter ahead of him gets?

Run from the worktree root (after build_ledger.py):
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr4b_protection.py

Run value (Retrosheet 1998-2025, 2020 dropped): per PA, outcome = PA value pieces (lw - V(0-0), battle,
last_nb, last_type, last_res) and event indicators (walk, strikeout, homer). Regressor: the on-deck man's
season quality (his own leave-one-out shrunk mean PA value, runs per PA). Within batter-season (each batter
compared only with himself in the same season), with controls: opposing pitcher's leave-one-out shrunk
level, same-hand matchup, lineup slot, outs, base state, inning 7+. Estimated season by season; the era
estimate is the mean over seasons, its interval from the spread over seasons (fit 1998-2014, test 2015-2025).
Mechanism (Savant 2024-25): per pitch, fastball (FF/SI/FC) and in-zone (zones 1-9) indicators on the
on-deck man's season wOBA (leave-one-out shrunk), within batter-season, controls count, outs, bases,
pitcher hand. Who gives up what: if the batter's value depends on his protector, a conserving rule moves
slope x (protector quality - mean) per PA from the batter to the protector.
"""
from pathlib import Path
import numpy as np
import pandas as pd

LAB = Path("poc/value-discovery")
HERE = LAB / "agents/residual-player"
RNG = np.random.default_rng(13)
Y = ["tot", "battle", "last_nb", "last_type", "last_res", "bb", "k", "hr"]
est = []
SD_Q = {}
for yr in [y for y in range(1998, 2026) if y != 2020]:
	d = pd.read_parquet(HERE / "scratch/pa.parquet", columns=["season", "gid", "batter", "pitcher", "ondeck", "lp", "bathand", "pithand", "outs_pre",
		"s_pre", "inning", "ev0", "battle", "last", "last_nb", "last_type", "last_res"], filters=[("season", "==", yr)])
	for c in ["batter", "pitcher", "ondeck", "bathand", "pithand", "ev0"]:
		d[c] = d[c].astype(str)
	d["tot"] = d.battle + d["last"]
	d["bb"] = (d.ev0 == "BB").astype(float); d["k"] = (d.ev0 == "K").astype(float); d["hr"] = (d.ev0 == "HR").astype(float)
	# season quality of each batter, shrunk (k = 300 PA), leave-one-out not needed for the on-deck man (other PAs)
	g = d.groupby("batter").tot.agg(["sum", "size"])
	q = (g["sum"] / (g["size"] + 300))
	d["q"] = d.ondeck.map(q)
	d = d[d.q.notna() & (d.ondeck != "nan")].copy()
	SD_Q[yr] = q[g["size"] >= 300].std()
	gp = d.groupby("pitcher").tot
	S, n = gp.transform("sum"), gp.transform("size")
	d["opp"] = (S - d.tot) / (n - 1 + 600)
	X = pd.DataFrame({"q": d.q - d.q.mean(), "opp": d.opp, "same": (d.bathand == d.pithand).astype(float), "late": (d.inning >= 7).astype(float)})
	for s in range(2, 10):
		X[f"lp{s}"] = (d.lp == s).astype(float)
	for o in (1, 2):
		X[f"o{o}"] = (d.outs_pre == o).astype(float)
	base = d.s_pre.astype(int) // 3  # state id = bases * 3 + outs (checked: s_pre % 3 == outs_pre on every PA)
	for bcode in range(1, 8):
		X[f"b{bcode}"] = (base == bcode).astype(float)
	key = d.batter.to_numpy()
	Xd = X - X.groupby(key).transform("mean")
	A = Xd.to_numpy()
	row = {"season": yr, "n": len(d)}
	for yv in Y:
		yy = d[yv].to_numpy() - d.groupby("batter")[yv].transform("mean").to_numpy()
		beta = np.linalg.lstsq(A, yy, rcond=None)[0]
		row[yv] = beta[0]
	est.append(row)
	print(yr, len(d), {k: round(v, 4) for k, v in row.items() if k in Y}, flush=True)
	del d, X, Xd, A
e = pd.DataFrame(est)
sdq = pd.Series(SD_Q)
out = []
for era, m in (("fit", e.season <= 2014), ("test", e.season >= 2015)):
	q = e[m]
	for yv in Y:
		v = q[yv].to_numpy()
		se = v.std(ddof=1) / np.sqrt(len(v))
		# per season effect of a +1 SD protector over 600 PA
		sd = sdq[q.season].mean()
		out.append(dict(era=era, outcome=yv, slope=v.mean(), lo=v.mean() - 1.96 * se, hi=v.mean() + 1.96 * se, n_seasons=len(v),
						per600_at_plus1sd=v.mean() * sd * 600, sd_quality_runs_per_pa=sd))
t = pd.DataFrame(out)
t.round(5).to_csv(HERE / "results/pr4b_protection_runvalue.csv", index=False)
pd.set_option("display.width", 250)
print(t.round(4).to_string())

# ---------- Savant mechanism ----------
FB = {"FF", "SI", "FC"}
mech = []
for yr in (2024, 2025):
	s = pd.read_parquet(LAB / f"data/savant_pitch/{yr}.parquet", columns=["game_pk", "at_bat_number", "pitch_number", "batter", "inning_topbot", "pitch_type",
		"zone", "balls", "strikes", "outs_when_up", "on_1b", "on_2b", "on_3b", "p_throws", "woba_value", "woba_denom", "game_type", "events"])
	s = s[s.game_type == "R"]
	pa = s.groupby(["game_pk", "at_bat_number"]).agg(batter=("batter", "first"), half=("inning_topbot", "first"), wv=("woba_value", "max"),
		wd=("woba_denom", "max")).reset_index().sort_values(["game_pk", "at_bat_number"])
	pa["ondeck"] = pa.groupby(["game_pk", "half"]).batter.shift(-1)
	g = pa.groupby("batter")[["wv", "wd"]].sum()
	lg = g.wv.sum() / g.wd.sum()
	qual = (g.wv + 100 * lg) / (g.wd + 100) - lg
	pa["q"] = pa.ondeck.map(qual)
	s = s.merge(pa[["game_pk", "at_bat_number", "q"]], on=["game_pk", "at_bat_number"])
	s = s[s.q.notna() & s.pitch_type.notna()]
	s["fb"] = s.pitch_type.isin(FB).astype(float); s["inz"] = s.zone.between(1, 9).astype(float)
	X = pd.DataFrame({"q": s.q - s.q.mean(), "lhp": (s.p_throws == "L").astype(float)})
	for c in range(1, 12):
		X[f"c{c}"] = ((s.balls * 3 + s.strikes) == c).astype(float)
	for o in (1, 2):
		X[f"o{o}"] = (s.outs_when_up == o).astype(float)
	X["r1"] = s.on_1b.notna().astype(float); X["r2"] = s.on_2b.notna().astype(float); X["r3"] = s.on_3b.notna().astype(float)
	key = (s.batter.astype(str)).to_numpy()
	A = (X - X.groupby(key).transform("mean")).to_numpy()
	sdq_s = qual[g.wd >= 300].std()
	for yv in ("fb", "inz"):
		yy = s[yv].to_numpy() - s.groupby(key)[yv].transform("mean").to_numpy()
		beta = np.linalg.lstsq(A, yy, rcond=None)[0][0]
		# cluster bootstrap over batters (resample batters, refit by weighted normal equations)
		ub, inv = np.unique(key, return_inverse=True)
		bs = []
		for _ in range(200):
			w = np.bincount(RNG.integers(0, len(ub), len(ub)), minlength=len(ub))[inv].astype(float)
			Aw = A * w[:, None]
			bs.append(np.linalg.solve(A.T @ Aw, Aw.T @ yy)[0])
		mech.append(dict(season=yr, outcome=yv, slope_per_woba=beta, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
						 pts_per_100_at_plus1sd=beta * sdq_s * 100, sd_ondeck_woba=sdq_s, n_pitches=len(s)))
	print(mech[-2:], flush=True)
pd.DataFrame(mech).round(5).to_csv(HERE / "results/pr4b_protection_mechanism.csv", index=False)
print(pd.DataFrame(mech).round(4).to_string())
