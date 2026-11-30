"""Step 4: does ball-in-play credit land where the physical record says it should?

Every ball that stayed in the park has a defensive value D (runs saved against the league-average
ball in play, season linear weights), cut into five pieces that add up exactly, play by play:

  T   type           the prior rule's starting point: the batted-ball type average
  CB  contact beyond type   what exit velocity + launch angle say beyond the type label   (q_in - t)
  M   placement      what the direction of the ball adds                                 (s_in - q_in)
  RF  fielder play   (out made - chance of an out) x (value of a hit - value of an out)
  RO  hit detail     everything left: single vs double on a ball that fell, double play vs one out, ...

T + CB + M + RF + RO = D exactly; the prior study's shared "pot" is D - T = CB + M + RF + RO.
Home runs are the pitcher's under every rule here, so they are left out of the pieces; the luck of
whether a well-hit ball leaves the park ("fence") is sized separately in Q3.

Each credit rule is a way of handing these pieces to the pitcher or the fielders. We measure what
each side's credit is MADE OF under each rule (same games, no carry-over), then the individual
fielder question against the from-the-ball model and Statcast OAA.

Run: python3 poc/value-discovery/agents/play-validate-bip/04_analysis.py [season ...]
Writes results/summary_<seasons>.json and results/*.csv; prints the tables used in RESULT.md.
"""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = HERE / "scratch"
RES = HERE / "results"
PHI = 0.465
SEED = 20261130
NBOOT = 1000
PIECES = ["T", "CB", "M", "RF", "RO"]
OUT: dict = {}


def corr(a, b) -> float:
	a, b = np.asarray(a, float), np.asarray(b, float)
	return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and a.std() > 0 and b.std() > 0 else float("nan")


def slope(y, x) -> float:
	x, y = np.asarray(x, float), np.asarray(y, float)
	return float(np.cov(x, y)[0, 1] / np.var(x, ddof=1))


def rms(a) -> float:
	return float(np.sqrt(np.mean(np.asarray(a, float) ** 2)))


def boot(fn, n: int, rng: np.random.Generator) -> list[float]:
	"""95% interval of fn(index array) resampling n units."""
	vals = [fn(rng.integers(0, n, n)) for _ in range(NBOOT)]
	return [round(float(np.nanpercentile(vals, 2.5)), 3), round(float(np.nanpercentile(vals, 97.5)), 3)]


def load(years: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Returns (in-park balls with their pieces, all batted balls for the home-run side note)."""
	allb = pd.concat([pd.read_parquet(SCR / f"stages_{y}.parquet") for y in years], ignore_index=True)
	allb["odd"] = (allb.date % 2).astype(int)
	allb["stint"] = allb.season.astype(str) + "|" + allb.pitteam + "|" + allb.pitcher
	allb["team"] = allb.season.astype(str) + "|" + allb.pitteam
	s_in = allb.p * allb.vo + (1 - allb.p) * allb.vh
	hr_val = allb.season.map(allb[allb.ev0 == "HR"].groupby("season").lw.mean())
	allb["FENCE"] = -((~allb.inpark).astype(float) - allb.ph) * (hr_val - s_in)
	d = allb[allb.inpark].reset_index(drop=True)
	s_in = d.p * d.vo + (1 - d.p) * d.vh
	d["T"] = -(d.lw_bbt - d.groupby("season").lw_bbt.transform("mean"))
	d["CB"] = -(d.q_in - d.lw_bbt)
	d["M"] = -(s_in - d.q_in)
	d["RF"] = (d.made.astype(float) - d.p) * (d.vh - d.vo)
	d["RO"] = -(d.lw - s_in) - d.RF
	for c in ("CB", "M", "RF", "RO"):  # centre per season (cross-fitted means are already within a few thousandths of zero)
		print(f"  league mean of {c} before centring: {d[c].mean():+.5f} runs per ball")
		d[c] -= d.groupby("season")[c].transform("mean")
	d["D"] = d[PIECES].sum(axis=1)
	d["pot"] = d.D - d["T"]  # the prior study's shared pot (sequencing-neutral version): in-park value beyond type
	d["C"] = d["T"] + d.CB
	d["XW"] = -(d.xw_runs - d.xw_runs.mean())
	d["tgame"] = d.gid + "|" + d.pitteam
	d["pgame"] = d.gid + "|" + d.pitcher
	d["inpark"] = True
	return d, allb


# ------------------------------------------------------------------ credit rules
def rule_shares(d: pd.DataFrame, phis: dict[str, float]) -> dict[str, pd.DataFrame]:
	"""For each rule, the PITCHER's part of each piece on each play (fielders get the piece minus this).
	Every rule is linear in the pieces, so it can be applied piece by piece."""
	x = d[PIECES].to_numpy()
	pot_piece = np.array([0, 1, 1, 1, 1])[None, :]  # T is never in the pot
	rules: dict[str, np.ndarray] = {}
	team_mean = d[PIECES].groupby(d.team).transform("mean").to_numpy()
	for name, phi in phis.items():
		rules[f"prior-as-coded phi={name}"] = x - phi * pot_piece * team_mean  # pitcher keeps his own outcome, gives back phi x the TEAM-average pot per ball
		rules[f"per-play phi={name}"] = x - phi * pot_piece * x
	rules["physics-1: pitcher = contact (EV+LA) only"] = x * np.array([1, 1, 0, 0, 0])[None, :]
	rules["physics-2: fielders = fielder plays only"] = x * np.array([1, 1, 1, 0, 1])[None, :]
	rules["physics-3: fielders = fielder plays + placement"] = x * np.array([1, 1, 0, 0, 1])[None, :]
	return {k: pd.DataFrame(v, columns=PIECES, index=d.index) for k, v in rules.items()}


def q1(d: pd.DataFrame, allb: pd.DataFrame, rng: np.random.Generator) -> None:
	print("\n=== Q1. Pitcher vs fielders ===")
	n_team = d.team.nunique()
	var = d[PIECES].var()
	print("per-ball variance of each piece (runs^2) and share of the total:")
	print(pd.DataFrame({"var": var.round(4), "share of D": (var / d.D.var()).round(3), "share of the pot": (var / d.pot.var()).round(3)}).to_string())
	print("sum of piece variances / var(D):", round(float(var.sum() / d.D.var()), 3), "(1.0 means the pieces are uncorrelated)")
	OUT["piece_variance_share"] = (var / d.D.var()).round(4).to_dict()
	OUT["n_balls"], OUT["n_team_seasons"] = int(len(d)), int(n_team)

	st = d.groupby("stint")[PIECES + ["D", "pot", "C", "XW"]].sum()
	st["n"] = d.groupby("stint").size()
	starters = st[st.n >= 330]
	tm = d.groupby("team")[PIECES + ["D", "pot", "C"]].sum()
	print(f"\npitcher-team stints: {len(st)}; 'regular starter' = at least 330 balls in play with one team: {len(starters)} (median {int(starters.n.median())} balls)")
	sd_tbl = pd.DataFrame({
		"per starter-season (SD, runs)": starters[PIECES].std().round(2),
		"per team-season (SD, runs)": tm[PIECES].std().round(1),
	})
	print("\nhow big each piece is:")
	print(sd_tbl.to_string())
	OUT["piece_sd"] = sd_tbl.to_dict()
	print("team pot SD (runs):", round(float(tm.pot.std()), 1), "| starter pot SD:", round(float(starters.pot.std()), 2))

	# --- phi the physical record implies, fitted on odd dates, checked on even dates
	print("\nshare of the in-park pot that is each piece, per ball (regression slope of piece on pot):")
	ip = d
	rows = []
	for label, sub in [("all", ip)] + [(g, ip[ip.bbt == g]) for g in ("G", "F", "L", "B")]:
		row = {"type": label, "n": len(sub)}
		for target, cols in (("fielder plays (RF)", ["RF"]), ("RF + placement", ["RF", "M"]), ("everything but contact (M+RF+RO)", ["M", "RF", "RO"])):
			y = sub[cols].sum(axis=1)
			fit = slope(y[sub.odd == 1], sub.pot[sub.odd == 1])
			chk = slope(y[sub.odd == 0], sub.pot[sub.odd == 0])
			row[target] = f"{fit:.3f} / {chk:.3f}"
		rows.append(row)
	print(pd.DataFrame(rows).to_string(index=False), "\n(first number fitted on odd dates, second on even dates)")
	OUT["phi_physical"] = rows
	phi_type = {g: slope(ip.RF[(ip.bbt == g) & (ip.odd == 1)], ip.pot[(ip.bbt == g) & (ip.odd == 1)]) for g in ("G", "F", "L", "B")}
	phi_all = slope(ip.RF[ip.odd == 1], ip.pot[ip.odd == 1])

	phis = {"0": 0.0, "0.25": 0.25, "0.465": PHI, "0.75": 0.75, "1": 1.0, f"{phi_all:.2f} (physical fit)": phi_all}
	rules = rule_shares(d, phis)
	# phi by batted-ball type, fitted on odd dates
	x = d[PIECES].to_numpy()
	ph = d.bbt.map(phi_type).fillna(0.0).to_numpy()[:, None] * np.array([0, 1, 1, 1, 1])[None, :]
	rules["per-play phi by type " + str({k: round(v, 2) for k, v in phi_type.items()})] = pd.DataFrame(x - ph * x, columns=PIECES, index=d.index)

	print("\n--- what each side's credit is made of, by rule ---")
	print("target: pitcher <- T + CB (contact he allowed); fielders <- RF (plays made vs difficulty). M and RO are nobody's by physics; shown where they land.")
	tab = []
	even = d.odd == 0
	for name, P in rules.items():
		F = d[PIECES] - P
		Pst = P.groupby(d.stint).sum().loc[starters.index]
		Ftm = F.groupby(d.team).sum()
		Pg = P.sum(axis=1).groupby(d.pgame).sum()
		Cg = d.C.groupby(d.pgame).sum()
		Fg = F.sum(axis=1).groupby(d.tgame).sum()
		RFg = d.RF.groupby(d.tgame).sum()
		Psum = Pst.sum(axis=1)
		Fsum = Ftm.sum(axis=1)
		row = {
			"rule": name,
			# pitcher: tracking of contact quality allowed
			"P~C corr play": corr(P.sum(axis=1), d.C), "P~C corr game": corr(Pg, Cg), "P~C corr starter-season": corr(Psum, starters.C), "P~C slope starter-season": slope(Psum, starters.C),
			# fielders: tracking of fielder plays
			"F~RF corr team-game": corr(Fg, RFg), "F~RF corr team-season": corr(Fsum, tm.RF), "F~RF slope team-season": slope(Fsum, tm.RF),
			# misallocation, runs
			"starter: fielder-play runs on him (RMS)": rms(Pst.RF), "starter: contact runs taken from him (RMS)": rms(starters.CB - Pst.CB),
			"starter: placement on him": rms(Pst.M), "starter: hit detail on him": rms(Pst.RO),
			"starter: total gap to T+CB": rms(Psum - starters.C),
			"team fielders: contact runs on them (RMS)": rms(Ftm.CB), "team fielders: fielder-play runs missing (RMS)": rms(tm.RF - Ftm.RF),
			"team fielders: placement on them": rms(Ftm.M), "team fielders: hit detail on them": rms(Ftm.RO), "team fielders: total gap to RF": rms(Fsum - tm.RF),
			"team fielders: credit SD": float(Fsum.std()),
		}
		# even-date check of the two headline gaps (for rules with a fitted phi)
		Pe = P[even].groupby(d.stint[even]).sum().reindex(starters.index).fillna(0.0)
		Ce = d.C[even].groupby(d.stint[even]).sum().reindex(starters.index).fillna(0.0)
		row["starter gap to T+CB, even dates only"] = rms(Pe.sum(axis=1) - Ce)
		tab.append(row)
	tab = pd.DataFrame(tab).set_index("rule")
	pd.set_option("display.width", 250)
	print(tab.round(3).T.to_string())
	RES.mkdir(exist_ok=True)
	tab.round(4).to_csv(RES / "q1_rules.csv")
	OUT["q1_rules"] = tab.round(4).T.to_dict()

	# intervals for the headline rows
	print("\n95% intervals (bootstrap over starters / team-seasons):")
	ci = {}
	for name in ("prior-as-coded phi=0.465", "per-play phi=0.465", "physics-2: fielders = fielder plays only"):
		P = rules[name]
		Pst = P.groupby(d.stint).sum().loc[starters.index]
		Ftm = (d[PIECES] - P).groupby(d.team).sum()
		ps, c, prf, cbm = Pst.sum(axis=1).to_numpy(), starters.C.to_numpy(), Pst.RF.to_numpy(), (starters.CB - Pst.CB).to_numpy()
		fs, rf, fc = Ftm.sum(axis=1).to_numpy(), tm.RF.to_numpy(), Ftm.CB.to_numpy()
		ci[name] = {
			"P~C corr starter-season": boot(lambda i: corr(ps[i], c[i]), len(ps), rng),
			"starter: fielder-play runs on him": boot(lambda i: rms(prf[i]), len(ps), rng),
			"starter: contact runs taken": boot(lambda i: rms(cbm[i]), len(ps), rng),
			"starter: total gap to T+CB": boot(lambda i: rms(ps[i] - c[i]), len(ps), rng),
			"F~RF corr team-season": boot(lambda i: corr(fs[i], rf[i]), len(fs), rng),
			"team fielders: contact runs on them": boot(lambda i: rms(fc[i]), len(fs), rng),
			"team fielders: total gap to RF": boot(lambda i: rms(fs[i] - rf[i]), len(fs), rng),
		}
		print(name, json.dumps(ci[name]))
	OUT["q1_ci"] = ci

	# own contact table vs Savant's xwOBA, per starter
	# all batted balls (home runs included, as Savant's xwOBA is built), summed per pitcher stint
	a = allb.assign(Q=-(allb.q - allb.q.mean()), XWR=-(allb.xw_runs - allb.xw_runs.mean())).dropna(subset=["XWR"]).groupby("stint")[["Q", "XWR"]].sum()
	a = a[allb.groupby("stint").size().reindex(a.index) >= 350]
	print("\ncontact quality measured two ways, per regular starter, all batted balls: corr(own table, Savant xwOBA) =", round(corr(a.Q, a.XWR), 3), "| RMS difference", round(rms(a.Q - a.XWR - (a.Q - a.XWR).mean()), 2), "runs | SD of own", round(float(a.Q.std()), 2))
	OUT["own_vs_xwoba_starter"] = {"n": len(a), "corr": corr(a.Q, a.XWR), "rms_diff": rms(a.Q - a.XWR - (a.Q - a.XWR).mean()), "sd_own": float(a.Q.std())}
	# split-half (odd/even date) reliability of the pieces: is it real, not is it rightly credited
	rel = {}
	for c in PIECES:
		a = d[c][d.odd == 1].groupby(d.stint[d.odd == 1]).sum().reindex(starters.index).fillna(0) / np.maximum(d.stint[d.odd == 1].value_counts().reindex(starters.index).fillna(1), 1)
		b = d[c][d.odd == 0].groupby(d.stint[d.odd == 0]).sum().reindex(starters.index).fillna(0) / np.maximum(d.stint[d.odd == 0].value_counts().reindex(starters.index).fillna(1), 1)
		ta = d[c][d.odd == 1].groupby(d.team[d.odd == 1]).mean()
		tb = d[c][d.odd == 0].groupby(d.team[d.odd == 0]).mean()
		rel[c] = {"starter odd/even corr": round(corr(a, b), 3), "team odd/even corr": round(corr(ta, tb.reindex(ta.index)), 3)}
	print("odd/even-date correlation of each piece's per-ball rate (descriptive only):")
	print(pd.DataFrame(rel).to_string())
	OUT["piece_reliability"] = rel
	# leaderboards of our own stat: contact beyond type per starter (runs saved)
	top = starters.assign(contact_beyond_type=starters.CB).sort_values("contact_beyond_type")[["n", "contact_beyond_type", "RF", "M", "RO"]].round(1)
	pd.concat([top.head(10), top.tail(10)]).to_csv(RES / "starters_contact_beyond_type_top_bottom10.csv")
	print("\nstarters, contact beyond type (runs saved; + good), bottom 5 and top 5:")
	print(pd.concat([top.head(5), top.tail(5)]).to_string())


# ------------------------------------------------------------------ individual fielders
def register() -> pd.Series:
	parts = [pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WARDATA / "register/people-*.csv")))]
	r = pd.concat(parts).dropna()
	return r.drop_duplicates("key_retro").set_index("key_retro").key_mlbam.astype(int)


def fielder_long(d: pd.DataFrame) -> pd.DataFrame:
	"""One row per (in-park ball, position): the player there, his chance p_j, whether he made the out, physics runs."""
	ip = d
	parts = []
	for j in range(1, 10):
		who = ip.pitcher if j == 1 else ip[f"f{j}"]
		made_j = (ip.made & (ip.firstf == j)).astype(float)
		parts.append(pd.DataFrame({
			"i": ip.index, "season": ip.season, "team": ip.pitteam, "player": who, "pos": j, "odd": ip.odd, "pj": ip[f"p{j}"], "made_j": made_j,
			"phys": (made_j - ip[f"p{j}"]) * (ip.vh - ip.vo), "bbt": ip.bbt,
			# variant B (the UZR idea): the fielder who makes the out gets the whole (1 - p); on a ball that falls each fielder is debited his own chance p_j
			"physB": (made_j * (1 - ip.p) - (1 - ip.made.astype(float)) * ip[f"p{j}"]) * (ip.vh - ip.vo),
		}))
	return pd.concat(parts, ignore_index=True)


def q2(d: pd.DataFrame, years: list[int], rng: np.random.Generator) -> pd.DataFrame:
	print("\n=== Q2. Which fielder ===")
	L = fielder_long(d)
	tz = pd.concat([pd.read_parquet(SCR / f"tz_{y}.parquet").assign(season=y) for y in years], ignore_index=True)
	key = d[["season", "row"]].reset_index().rename(columns={"index": "i"})
	tz = tz.merge(key, on=["season", "row"], how="inner")  # matched balls only

	# (a) on balls that fell: who does each method hold responsible?
	miss = d[~d.made & (d.roe == 0)]
	pj = miss[[f"p{j}" for j in range(1, 10)]].to_numpy()
	psum = pj.sum(axis=1)
	tzm = tz[tz.i.isin(miss.index)]
	wprior = np.zeros((len(miss), 9))
	pos_of = pd.Series(np.arange(len(miss)), index=miss.index)
	np.add.at(wprior, (pos_of.loc[tzm.i].to_numpy(), tzm.pos.to_numpy() - 1), tzm.w.to_numpy())
	has = (psum > 0.02) & (wprior.sum(axis=1) > 0)
	wphys = pj / np.where(psum > 0, psum, 1)[:, None]
	overlap = np.minimum(wprior, wphys).sum(axis=1)
	top1 = wprior.argmax(axis=1) == wphys.argmax(axis=1)
	rowsA = []
	for label, m in [("all", has)] + [(g, has & (miss.bbt == g).to_numpy()) for g in ("G", "F", "L")]:
		rowsA.append({"type": label, "balls that fell": int(m.sum()), "mean chance of an out (p)": round(float(psum[m].mean()), 3),
			"same most-responsible fielder": round(float(top1[m].mean()), 3), "overlap of responsibility": round(float(overlap[m].mean()), 3),
			"overlap, weighted by p": round(float(np.average(overlap[m], weights=psum[m])), 3)})
	print("balls that fell for hits: prior rule's charged fielder vs the from-the-ball model")
	print(pd.DataFrame(rowsA).to_string(index=False))
	OUT["q2_who"] = rowsA
	allmiss = d[~d.made]
	pm = allmiss.p.to_numpy()
	bins = [0, 0.05, 0.25, 0.5, 0.75, 1.0001]
	share = pd.Series(1.0, index=pd.cut(pm, bins, right=False)).groupby(level=0, observed=False).sum() / len(pm)
	phys_debit = pd.Series(pm * (allmiss.vh - allmiss.vo).to_numpy(), index=pd.cut(pm, bins, right=False)).groupby(level=0, observed=False).sum()
	print("\nballs that fell, by how catchable they were (chance of an out from the ball alone):")
	print(pd.DataFrame({"share of the prior rule's missed chances (each counts 1)": share.round(3), "share of the physics model's debits": (phys_debit / phys_debit.sum()).round(3)}).to_string())
	OUT["q2_miss_by_catchability"] = {"prior_share": {str(k): round(float(v), 4) for k, v in share.items()}, "physics_share": {str(k): round(float(v), 4) for k, v in (phys_debit / phys_debit.sum()).items()}}

	# play-level: prior tz vs physics for the same fielder on the same ball
	Lk = L.set_index(["i", "pos"]).phys
	tzp = tz.groupby(["i", "pos"]).tz.sum()
	both = pd.concat([tzp.rename("tz"), Lk.rename("phys")], axis=1).fillna({"tz": 0.0}).dropna()
	charged = both[both.tz != 0]
	print(f"\nplay level, same fielder same ball: corr(prior tz, physics) over all fielder-balls {corr(both.tz, both.phys):.3f}; over balls where the prior rule charged or credited him {corr(charged.tz, charged.phys):.3f}")
	OUT["q2_play_corr"] = {"all": corr(both.tz, both.phys), "charged": corr(charged.tz, charged.phys)}

	# (b) season level per fielder (team stint), positions 3-9
	F = L[L.pos >= 3].groupby(["season", "team", "player"]).agg(phys=("phys", "sum"), physB=("physB", "sum"), exp_outs=("pj", "sum"), outs=("made_j", "sum"), balls_on=("pj", "size")).reset_index()
	half = L[L.pos >= 3].pivot_table(index=["season", "team", "player"], columns="odd", values="phys", aggfunc="sum", fill_value=0.0)
	half.columns = ["phys_even", "phys_odd"]
	F = F.merge(half.reset_index(), on=["season", "team", "player"])
	mainpos = L[L.pos >= 3].groupby(["season", "team", "player", "pos"]).size().rename("n").reset_index().sort_values("n").groupby(["season", "team", "player"]).tail(1)[["season", "team", "player", "pos"]]
	F = F.merge(mainpos, on=["season", "team", "player"])
	tzs = tz[tz.pos >= 3].groupby(["season", "pitteam", "player"]).tz.sum().rename("tz_raw").reset_index().rename(columns={"pitteam": "team"})
	tzh = tz[tz.pos >= 3].merge(d[["odd"]], left_on="i", right_index=True).pivot_table(index=["season", "pitteam", "player"], columns="odd", values="tz", aggfunc="sum", fill_value=0.0)
	tzh.columns = ["tz_even", "tz_odd"]
	F = F.merge(tzs, on=["season", "team", "player"], how="left").merge(tzh.reset_index().rename(columns={"pitteam": "team"}), on=["season", "team", "player"], how="left").fillna(0.0)
	ps = pd.read_parquet(WARDATA / "player_season.parquet", columns=["season", "team", "player", "tz_adj", "fld_seq", "cat_raa", "bip_on_range", "t_res", "t_tz", "t_bipon"])
	ps = ps[ps.season.isin(years)]
	F = F.merge(ps, on=["season", "team", "player"], how="left")
	F["prior_credit"] = F.fld_seq - F.cat_raa  # what the carried-forward WAR actually credits: PHI x (rating + team slack)
	# the same team pool, but individual ratings from the physics model instead of the prior rating
	tphys = F.groupby(["season", "team"]).phys.transform("sum")
	F["swap_credit"] = PHI * (F.phys + (F.t_res - tphys) * F.bip_on_range / F.t_bipon)
	F["swapB_credit"] = PHI * (F.physB + (F.t_res - F.groupby(["season", "team"]).physB.transform("sum")) * F.bip_on_range / F.t_bipon)
	reg = F[F.balls_on >= 2000]
	print(f"\nfielder-team stints (positions 3-9): {len(F)}; regulars (on the field for 2,000+ in-park balls, about 80 full games): {len(reg)}")
	cmp_rows = {
		"corr(prior rating, physics)": corr(reg.tz_adj, reg.phys), "corr(prior rating raw, physics)": corr(reg.tz_raw, reg.phys),
		"corr(physics, physics variant B)": corr(reg.phys, reg.physB), "SD physics variant B (runs)": float(reg.physB.std()), "corr(prior rating, variant B)": corr(reg.tz_adj, reg.physB),
		"SD prior rating (runs)": float(reg.tz_adj.std()), "SD physics (runs)": float(reg.phys.std()),
		"SD of difference prior rating - physics (runs)": float((reg.tz_adj - reg.phys).std()),
		"SD of prior CREDIT (after phi and team slack)": float(reg.prior_credit.std()),
		"SD of change in credit if physics replaces the rating, same team pool (runs)": float((reg.swap_credit - reg.prior_credit).std()),
		"max abs change (runs)": float((reg.swap_credit - reg.prior_credit).abs().max()),
		"SD of change if fielders get physics plays in full (physics-2) vs prior credit (runs)": float((reg.phys - reg.prior_credit).std()),
		"variant B: SD of change in credit, same team pool (runs)": float((reg.swapB_credit - reg.prior_credit).std()), "variant B: max abs change (runs)": float((reg.swapB_credit - reg.prior_credit).abs().max()),
		"variant B: SD of change if fielders get it in full vs prior credit (runs)": float((reg.physB - reg.prior_credit).std()),
		"share of regulars whose credit moves 3+ runs (variant B, same pool)": float(((reg.swapB_credit - reg.prior_credit).abs() >= 3).mean()),
		"share of regulars whose credit moves 5+ runs if fielders get variant B in full": float(((reg.physB - reg.prior_credit).abs() >= 5).mean()),
		"odd/even corr physics": corr(reg.phys_odd, reg.phys_even), "odd/even corr prior raw": corr(reg.tz_odd, reg.tz_even),
	}
	for k, v in cmp_rows.items():
		print(f"  {k}: {v:.3f}")
	r1, r2 = reg.tz_adj.to_numpy(), reg.phys.to_numpy()
	sw = (reg.swap_credit - reg.prior_credit).to_numpy()
	cmp_rows["ci corr(prior rating, physics)"] = boot(lambda i: corr(r1[i], r2[i]), len(reg), rng)
	cmp_rows["ci SD of swap change"] = boot(lambda i: float(np.std(sw[i], ddof=1)), len(reg), rng)
	print("  intervals:", cmp_rows["ci corr(prior rating, physics)"], cmp_rows["ci SD of swap change"])
	bypos = reg.groupby("pos").apply(lambda g: pd.Series({"n": len(g), "corr prior~physics": corr(g.tz_adj, g.phys), "corr prior~B": corr(g.tz_adj, g.physB), "SD prior rating": g.tz_adj.std(), "SD prior credit": g.prior_credit.std(), "SD physics": g.phys.std(), "SD B": g.physB.std(),
		"SD swap change in credit": (g.swap_credit - g.prior_credit).std(), "SD swap change (B)": (g.swapB_credit - g.prior_credit).std(), "SD full B - prior credit": (g.physB - g.prior_credit).std()}), include_groups=False)
	print(bypos.round(2).to_string())
	OUT["q2_fielder_season"] = cmp_rows
	OUT["q2_by_pos"] = bypos.round(3).to_dict()

	# (c) against Statcast OAA (knows where the fielder started). Player-season level: sum stints.
	r = register()
	P = F.groupby(["season", "player"]).agg(phys=("phys", "sum"), physB=("physB", "sum"), tz_adj=("tz_adj", "sum"), tz_raw=("tz_raw", "sum"), prior_credit=("prior_credit", "sum"), balls_on=("balls_on", "sum"), exp_outs=("exp_outs", "sum"), outs=("outs", "sum")).reset_index()
	P["player_id"] = P.player.map(r)
	oaa = pd.concat([pd.read_csv(WARDATA / f"savant/oaa_{y}.csv", encoding="utf-8-sig").assign(season=y) for y in years])[["season", "player_id", "primary_pos_formatted", "fielding_runs_prevented", "outs_above_average"]]
	J = P.merge(oaa, on=["season", "player_id"], how="inner")
	J["phys_outs"] = J.outs - J.exp_outs
	Jr = J[J.balls_on >= 2000]
	print(f"\nagainst Statcast OAA: {len(J)} player-seasons matched, {len(Jr)} regulars")
	oa = {}
	for label, g in [("all regulars", Jr), ("infield", Jr[Jr.primary_pos_formatted.isin(["1B", "2B", "3B", "SS"])]), ("outfield", Jr[Jr.primary_pos_formatted.isin(["LF", "CF", "RF"])])]:
		a, b, c, o, b2 = g.tz_adj.to_numpy(), g.phys.to_numpy(), g.fielding_runs_prevented.to_numpy(float), g.prior_credit.to_numpy(), g.physB.to_numpy()
		oa[label] = {
			"n": len(g), "corr(prior rating, OAA runs)": round(corr(a, c), 3), "ci1": boot(lambda i: corr(a[i], c[i]), len(g), rng),
			"corr(physics, OAA runs)": round(corr(b, c), 3), "ci2": boot(lambda i: corr(b[i], c[i]), len(g), rng),
			"corr(physics variant B, OAA runs)": round(corr(b2, c), 3), "SD(variant B - OAA runs)": round(float((b2 - c).std()), 2), "corr(physics outs above expected, OAA outs)": round(corr(g.phys_outs, g.outs_above_average), 3),
			"corr difference (variant B - prior) ci": boot(lambda i: corr(b2[i], c[i]) - corr(a[i], c[i]), len(g), rng), "slope variant B on OAA runs": round(slope(b2, c), 3),
			"corr difference (physics - prior) ci": boot(lambda i: corr(b[i], c[i]) - corr(a[i], c[i]), len(g), rng),
			"SD OAA runs": round(float(c.std()), 2), "SD(prior rating - OAA runs)": round(float((a - c).std()), 2), "SD(physics - OAA runs)": round(float((b - c).std()), 2),
			"SD(prior CREDIT - OAA runs)": round(float((o - c).std()), 2), "slope prior credit on OAA runs": round(slope(o, c), 3), "slope physics on OAA runs": round(slope(b, c), 3), "slope prior rating on OAA runs": round(slope(a, c), 3),
		}
		print(label, json.dumps(oa[label]))
	OUT["q2_oaa"] = oa
	# team level: fielders' credit vs the two physical measures of what the fielders did
	Fo = F.merge(P[["season", "player", "balls_on"]].rename(columns={"balls_on": "tot_on"}), on=["season", "player"]).merge(P.merge(oaa, on=["season", "player_id"])[["season", "player", "fielding_runs_prevented"]], on=["season", "player"], how="left")
	Fo["oaa_share"] = Fo.fielding_runs_prevented.fillna(0.0) * Fo.balls_on / Fo.tot_on  # a traded player's OAA split by time on the field (approximation)
	T = Fo.groupby(["season", "team"]).agg(oaa=("oaa_share", "sum"), prior_credit=("prior_credit", "sum"), tz_adj=("tz_adj", "sum")).reset_index()
	T["key"] = T.season.astype(str) + "|" + T.team
	T = T.set_index("key").join(d.groupby("team")[["RF", "pot", "CB", "M", "RO"]].sum())
	tl = {"n": len(T), "corr(team fielder-play runs RF, team OAA runs)": corr(T.RF, T.oaa), "slope RF on OAA": slope(T.RF, T.oaa), "corr(prior fielders' credit, team OAA runs)": corr(T.prior_credit, T.oaa), "slope prior credit on OAA": slope(T.prior_credit, T.oaa),
		"corr(prior fielders' credit, RF)": corr(T.prior_credit, T.RF), "slope prior credit on RF": slope(T.prior_credit, T.RF), "corr(team contact beyond type CB, team OAA)": corr(T.CB, T.oaa),
		"SD team OAA runs": float(T.oaa.std()), "SD RF": float(T.RF.std()), "SD prior credit": float(T.prior_credit.std())}
	a, b, c = T.RF.to_numpy(), T.oaa.to_numpy(), T.prior_credit.to_numpy()
	tl["ci corr(RF, OAA)"] = boot(lambda i: corr(a[i], b[i]), len(T), rng)
	tl["ci slope prior credit on OAA"] = boot(lambda i: slope(c[i], b[i]), len(T), rng)
	tl["ci slope prior credit on RF"] = boot(lambda i: slope(c[i], a[i]), len(T), rng)
	print("\nteam-season level:", json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in tl.items()}))
	OUT["q2_team"] = tl
	# game level: the prior rating summed over a team's fielders in one game vs the fielder-play piece in that game
	tzg = tz.merge(d[["tgame"]], left_on="i", right_index=True).groupby("tgame").tz.sum()
	rfg = d.groupby("tgame")[["RF", "CB", "M", "RO"]].sum().join(tzg).fillna(0.0)
	gl = {k: round(corr(rfg.tz, rfg[k]), 3) for k in ("RF", "CB", "M", "RO")}
	print("team-game level: corr of the prior rating (sum over the team's fielders) with each piece:", gl, "| slope on RF", round(slope(rfg.tz, rfg.RF), 3), "| slope on CB", round(slope(rfg.tz, rfg.CB), 3))
	OUT["q2_game"] = gl
	# typical shortstop
	ss = reg[reg.pos == 6]
	print(f"\nregular shortstops ({len(ss)}): SD prior credit {ss.prior_credit.std():.2f}, SD physics {ss.phys.std():.2f}, SD(prior rating - physics) {(ss.tz_adj - ss.phys).std():.2f}, SD swap change {(ss.swap_credit - ss.prior_credit).std():.2f} runs")
	OUT["q2_shortstop"] = {"n": len(ss), "sd_prior_credit": float(ss.prior_credit.std()), "sd_physics": float(ss.phys.std()), "sd_rating_minus_physics": float((ss.tz_adj - ss.phys).std()), "sd_swap_change": float((ss.swap_credit - ss.prior_credit).std())}
	# difficulty that the prior rating books on the fielder: expected outs from the ball vs the flat cell rate
	lead = reg.assign(name=reg.player, plays_above_expected_runs=reg.physB.round(1), prior_rating_runs=reg.tz_adj.round(1), change_in_credit=(reg.swapB_credit - reg.prior_credit).round(1))[["season", "team", "name", "pos", "plays_above_expected_runs", "prior_rating_runs", "change_in_credit"]]
	pd.concat([lead.sort_values("plays_above_expected_runs").tail(10), lead.sort_values("plays_above_expected_runs").head(10)]).to_csv(RES / "fielders_physics_top_bottom10.csv", index=False)
	pd.concat([lead.sort_values("change_in_credit").tail(10), lead.sort_values("change_in_credit").head(10)]).to_csv(RES / "fielders_biggest_credit_change_top_bottom10.csv", index=False)
	print("\nbiggest changes in credit if the physics rating (variant B) replaced the prior rating (runs, same team pool):")
	print(pd.concat([lead.sort_values("change_in_credit").tail(5), lead.sort_values("change_in_credit").head(5)]).to_string(index=False))
	return F


def q3(d: pd.DataFrame, allb: pd.DataFrame, F: pd.DataFrame) -> None:
	print("\n=== Q3. Luck ===")
	# how much of the fielder-play piece is repeatable within the season (odd vs even dates)?
	t1 = d.RF[d.odd == 1].groupby(d.team[d.odd == 1]).sum()
	t0 = d.RF[d.odd == 0].groupby(d.team[d.odd == 0]).sum()
	r_half = corr(t1, t0.reindex(t1.index))
	r_full = 2 * r_half / (1 + r_half)
	tm = d.groupby("team")[PIECES].sum()
	print(f"team fielder-play runs, odd vs even dates: corr {r_half:.3f} -> about {r_full:.0%} of the full-season spread (SD {tm.RF.std():.1f} runs) is a stable team trait, the rest is not")
	reg = F[F.balls_on >= 2000]
	rr = corr(reg.phys_odd, reg.phys_even)
	print(f"individual regulars: corr {rr:.3f} -> about {2 * rr / (1 + rr):.0%} of the spread (SD {reg.phys.std():.1f} runs) is stable")
	OUT["q3"] = {"team_RF_half_corr": r_half, "team_RF_stable_share": r_full, "team_RF_sd": float(tm.RF.std()), "fielder_half_corr": rr, "fielder_stable_share": 2 * rr / (1 + rr), "fielder_sd": float(reg.phys.std()),
		"team_M_sd": float(tm.M.std()), "team_RO_sd": float(tm.RO.std())}
	fs = allb.groupby("stint").FENCE.sum()
	n = allb.groupby("stint").size()
	ft = allb.groupby("team").FENCE.sum()
	f1 = allb.FENCE[allb.odd == 1].groupby(allb.team[allb.odd == 1]).sum()
	f0 = allb.FENCE[allb.odd == 0].groupby(allb.team[allb.odd == 0]).sum()
	print(f"fence luck (same contact and direction, out of the park or not), all on the pitcher under every rule: SD {fs[n >= 350].std():.1f} runs per regular starter, {ft.std():.1f} per team-season; odd/even corr by team {corr(f1, f0.reindex(f1.index)):.2f} (a home park effect would show as a positive value)")
	OUT["q3"].update({"fence_sd_starter": float(fs[n >= 350].std()), "fence_sd_team": float(ft.std()), "fence_team_half_corr": corr(f1, f0.reindex(f1.index))})
	sd = d.groupby("stint")[PIECES].sum()
	sd = sd[d.groupby("stint").size() >= 330]
	print("pieces nobody physically controls (M placement, RO hit detail): SD per team-season", round(float(tm.M.std()), 1), round(float(tm.RO.std()), 1), "| per starter", round(float(sd.M.std()), 1), round(float(sd.RO.std()), 1))


def main() -> None:
	years = [int(a) for a in sys.argv[1:]] or [2025]
	rng = np.random.default_rng(SEED)
	d, allb = load(years)
	print("seasons", years, "| batted balls", len(allb), "| in park", len(d), "| games", d.gid.nunique())
	q1(d, allb, rng)
	F = q2(d, years, rng)
	q3(d, allb, F)
	RES.mkdir(exist_ok=True)
	(RES / f"summary_{'_'.join(map(str, years))}.json").write_text(json.dumps(OUT, indent="\t", default=str) + "\n")


if __name__ == "__main__":
	main()
