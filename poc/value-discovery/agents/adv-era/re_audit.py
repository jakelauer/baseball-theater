"""adv-era, part 2: independent rebuild of four era-check current-era numbers, plus definition and coverage checks,
plus one cheap check of an era-sensitive ledger finding the audit left open (A11/A17: who controls the running game, before and after 2023).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-era/re_audit.py
Written without running or copying era-check's code. Inputs (read-only): r3-test-choices' slim Retrosheet tables (event strings, flags),
Savant sprint-speed leaderboards and the Chadwick register ($WARDATA), Savant pitch-level 2023-2025 (lab data folder).
Run table: my own, per season, complete three-out half innings. Eras: S1 = 2016-2022 without 2020, S3 = 2023-2025; E1/E2 for pitch drain. Seed 11."""
import glob, json, re
import numpy as np, pandas as pd

SRC = "poc/value-discovery/agents/r3-test-choices/scratch"
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
SAV = "poc/value-discovery/data/savant_pitch"
OUT = "poc/value-discovery/agents/adv-era/results"
rng = np.random.default_rng(11)
COLS = ["gid", "event", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "f2", "bat_f", "pa", "pitches", "runs", "outs_pre", "outs_post",
	"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "wp", "pb", "sb2", "cs2", "pko1", "ground", "gdp", "roe"]


def era_s(y):
	return "S1 2016-2022" if 2016 <= y <= 2022 and y != 2020 else ("S3 2023-2025" if y >= 2023 else None)


# ---- sprint speed, MLBAM -> Retrosheet
reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype=str) for f in sorted(glob.glob(f"{W}/register/people-*.csv"))]).dropna()
m2r = dict(zip(reg.key_mlbam.astype(float).astype(int), reg.key_retro))
spd, sp_cov = {}, {}
for y in range(2016, 2026):
	s = pd.read_csv(f"{W}/savant/sprint_{y}.csv", encoding="utf-8-sig")
	s["rid"] = s.player_id.map(m2r)
	sp_cov[y] = {"rows": int(len(s)), "matched to retro id": round(float(s.rid.notna().mean()), 4), "min competitive runs": int(pd.to_numeric(s.competitive_runs, errors="coerce").min())}
	for r in s.dropna(subset=["rid"]).itertuples():
		spd[(y, r.rid)] = float(r.sprint_speed)


def slope(y, x, fe, cl, B=200):
	"""Slope of y on x with fixed effects fe (both demeaned within fe); cluster bootstrap over cl."""
	y = np.asarray(y, float); x = np.asarray(x, float); fe = np.asarray(fe); cl = np.asarray(cl)
	yy = y - pd.Series(y).groupby(fe).transform("mean").to_numpy(); xx = x - pd.Series(x).groupby(fe).transform("mean").to_numpy()
	k = pd.factorize(cl)[0]; nk = k.max() + 1
	a = np.bincount(k, xx * yy, nk); b = np.bincount(k, xx * xx, nk)
	bs = []
	for _ in range(B):
		w = np.bincount(rng.integers(0, nk, nk), minlength=nk)
		bs.append((w * a).sum() / (w * b).sum())
	return [round(float(a.sum() / b.sum()), 5), round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5), int(len(y))]


win_rows, steal_rows, gb_rows, drain_rows, stealv, defs = [], [], [], [], [], {}
PITCH = re.compile(r"[BCFHIKLMOPQRSTUXY]")          # thrown pitches; V (automatic ball), A (automatic strike), N (no pitch) are not pitches
for y in range(1998, 2026):
	d = pd.read_parquet(f"{SRC}/plays_{y}.parquet", columns=COLS)
	d["pa"] = d.pa.fillna(0).astype(int)
	d["h"] = pd.factorize(d.gid.astype(str) + "|" + d.inning.astype(str) + "|" + d.top_bot.astype(str))[0]
	d["r2e"] = d.runs[::-1].groupby(d.h[::-1]).cumsum()[::-1]
	bs0 = d.br1_pre.notna().astype(int) + 2 * d.br2_pre.notna().astype(int) + 4 * d.br3_pre.notna().astype(int)
	bs1 = d.br1_post.notna().astype(int) + 2 * d.br2_post.notna().astype(int) + 4 * d.br3_post.notna().astype(int)
	d["b0"] = bs0
	d["st0"] = d.outs_pre.astype(int) * 8 + bs0
	d["st1"] = np.where(d.outs_post >= 3, 24, d.outs_post.clip(upper=2).astype(int) * 8 + bs1)
	comp = d.groupby("h").outs_post.transform("max") >= 3
	RE = d[comp].groupby("st0").r2e.mean().reindex(range(25)).fillna(0.0).to_numpy().copy(); RE[24] = 0.0
	d["v"] = d.runs + RE[d.st1] - RE[d.st0]
	ev = d.event.fillna("").astype(str)
	if y >= 2016 and y != 2020:
		e = era_s(y)
		# --- steal value from clean rows: non-PA, runner on first only, a steal or caught stealing of second and nothing else
		pure = (d.pa == 0) & (d.b0 == 1) & ev.str.match(r"^(SB2|CS2)") & ~ev.str.contains(r"E\d|WP|PB|BK|;") & ~ev.str.contains(r"SB3|SBH")
		sbr = d[pure & (d.sb2 == 1)]; csr = d[pure & (d.cs2 == 1)]
		stealv.append({"season": y, "sb": len(sbr), "cs": len(csr), "vsb": float(sbr.v.sum()), "vcs": float(csr.v.sum())})
		# their-style counting for comparison: every sb2 / cs2 row, any state, its whole row value
		alls = d[d.sb2 == 1]; allc = d[d.cs2 == 1]
		defs[y] = {"cs2 rows that are pickoff-caught-stealing (POCS)": round(float(ev[d.cs2 == 1].str.startswith("POCS").mean()), 3),
			"cs2 rows that are on a plate appearance (mostly K+CS)": round(float((allc.pa == 1).mean()), 3), "sb2 rows on a plate appearance": round(float((alls.pa == 1).mean()), 3),
			"cs2 rows with an error (runner may be safe)": round(float(ev[d.cs2 == 1].str.contains(r"E\d").mean()), 3),
			"all-rows SB value, CS value": [round(float(alls.v.mean()), 3), round(float(allc.v.mean()), 3)],
			"share of pitch-string characters that are V (automatic ball)": round(float(d.pitches.fillna("").str.count("V").sum() / max(1, d.pitches.fillna("").str.count(r"[BCFHIKLMOPQRSTUVXY]").sum())), 4)}
		# --- attempts and success by runner / pitcher / catcher: attempts of second with runner on first and 2B empty (POCS out: a pickoff, not an attempt)
		att = d[(d.b0 & 3) == 1].copy()
		att = att[((att.sb2 == 1) | ((att.cs2 == 1) & ~ev[att.index].str.startswith("POCS")))]
		po = d[((d.b0 & 3) == 1) & (d.cs2 == 1) & ev.str.startswith("POCS")]
		defs[y]["POCS of second per 100 attempts (POCS out)"] = round(100 * len(po) / max(1, len(att)), 2)
		steal_rows.append(pd.DataFrame({"season": y, "runner": att.br1_pre.to_numpy(), "pitcher": att.pitcher.to_numpy(), "catcher": att.f2.to_numpy(), "ok": att.sb2.to_numpy().astype(float)}))
		# --- PCA windows: consecutive rows of one batter in a half inning; state of the window's first row: runner on first, second empty
		wk = d.h.astype(str) + "_" + (d.batter != d.batter.shift()).cumsum().astype(str)
		gift = ((d.wp == 1) | (d.pb == 1) | ev.str.contains(r"^BK") | ((d.pa == 0) & ev.str.contains(r"E\d") & ~ev.str.startswith("FLE"))).astype(float)
		attempt = (ev.str.contains(r"SB2|CS2") & ~ev.str.startswith("POCS")).astype(float)
		g = pd.DataFrame({"wk": wk, "gift": gift, "att": attempt, "b0": d.b0, "r1": d.br1_pre})
		first = g.drop_duplicates("wk").set_index("wk")
		agg = g.groupby("wk", sort=False)[["gift", "att"]].sum()
		agg = agg.join(first[["b0", "r1"]])
		agg = agg[(agg.b0 & 3) == 1]
		win_rows.append(pd.DataFrame({"season": y, "runner": agg.r1.to_numpy(), "gift": agg.gift.to_numpy(), "att": agg.att.to_numpy()}))
		# --- grounders with a double-play chance: runner on first, under two outs, not a bunt
		gg = d[(d.pa == 1) & (d.ground == 1) & d.br1_pre.notna() & (d.outs_pre < 2)]
		gb_rows.append(pd.DataFrame({"season": y, "batter": gg.batter.to_numpy(), "runner": gg.br1_pre.to_numpy(), "st0": gg.st0.to_numpy(), "gdp": gg.gdp.to_numpy().astype(float)}))
	# --- pitch drain: starter's batters faced vs pitches in his first nine batters (Retrosheet strings)
	P = d[d.pa == 1]
	st = P.groupby(["gid", "pitteam"]).pitcher.transform("first")
	S = P[P.pitcher == st].copy()
	s_ = S.pitches.fillna("?")
	S["np"] = s_.str.count(PITCH.pattern); S["bad"] = s_.str.contains(r"[?U]") | (S["np"] == 0)
	S["k"] = S.groupby(["gid", "pitteam"]).cumcount()
	a = S.groupby(["gid", "pitteam"]).agg(pitcher=("pitcher", "first"), bf=("k", "size"), bad=("bad", "max"))
	a["p9"] = S[S.k < 9].groupby(["gid", "pitteam"]).np.sum()
	a = a[(a.bf >= 9) & ~a.bad]
	drain_rows.append(pd.DataFrame({"season": y, "pitcher": a.pitcher.to_numpy(), "bf": a.bf.to_numpy().astype(float), "p9": a.p9.to_numpy().astype(float)}))
	print(y, flush=True)
	del d, P, S

res = {"sprint leaderboard coverage": sp_cov, "definition checks by season": defs}
# ---- steals
V = pd.DataFrame(stealv); V["era"] = V.season.map(era_s)
St = pd.concat(steal_rows, ignore_index=True); St["era"] = St.season.map(era_s)
Wn = pd.concat(win_rows, ignore_index=True); Wn["era"] = Wn.season.map(era_s)
R = {}
for e in ["S1 2016-2022", "S3 2023-2025"]:
	v = V[V.era == e]; sb, cs = v.sb.sum(), v.cs.sum(); vsb, vcs = v.vsb.sum() / sb, v.vcs.sum() / cs
	s_all = St[St.era == e].ok.mean()
	npo = sum(defs[yy_]["POCS of second per 100 attempts (POCS out)"] * (St.season == yy_).sum() / 100 for yy_ in v.season)
	s_po = St[St.era == e].ok.sum() / (len(St[St.era == e]) + npo)
	R[e] = {"success if POCS counted as failed attempts": round(float(s_po), 3), "net runs per attempt, POCS counted": round(float(s_po * vsb + (1 - s_po) * vcs), 4),
		"attempts of 2nd per 100 windows (runner on 1st, 2B empty)": round(float(Wn[Wn.era == e].att.mean() * 100), 2), "success (attempts, POCS out)": round(float(s_all), 3),
		"clean-row run value SB / CS": [round(vsb, 3), round(vcs, 3)], "break-even": round(-vcs / (vsb - vcs), 3), "net runs per attempt at observed success": round(float(s_all * vsb + (1 - s_all) * vcs), 4),
		"clean rows used": int(sb + cs)}
	# bootstrap over seasons is too coarse; bootstrap attempts by runner for the success rate
	g = St[St.era == e]; k = pd.factorize(g.runner)[0]; nk = k.max() + 1; so = np.bincount(k, g.ok.to_numpy(), nk); n = np.bincount(k, None, nk)
	nets = []
	for _ in range(200):
		w = np.bincount(rng.integers(0, nk, nk), minlength=nk); s = (w * so).sum() / (w * n).sum(); nets.append(s * vsb + (1 - s) * vcs)
	R[e]["net runs per attempt, interval (runner bootstrap; value table fixed)"] = [round(float(np.percentile(nets, 2.5)), 4), round(float(np.percentile(nets, 97.5)), 4)]
res["steals"] = R

# ---- PCA gifts vs runner sprint speed
Wn["sp"] = [spd.get((y, r), np.nan) for y, r in zip(Wn.season, Wn.runner)]
cov = Wn.groupby("era").sp.apply(lambda s: round(float(s.notna().mean()), 3)).to_dict()
Wn = Wn[Wn.sp.notna()]
PC = {"windows with runner sprint speed (share)": cov}
for e, g in Wn.groupby("era"):
	PC[e] = {"gifts per 100 windows": round(float(g.gift.mean() * 100), 3),
		"gifts per 100 windows per ft/s (season FE, runner cluster)": [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g.gift.to_numpy(), g.sp.to_numpy(), g.season, g.runner))],
		"same, windows with no attempt": [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g[g.att == 0].gift.to_numpy(), g[g.att == 0].sp.to_numpy(), g[g.att == 0].season, g[g.att == 0].runner))],
		"attempts per 100 windows per ft/s": [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g.att.to_numpy(), g.sp.to_numpy(), g.season, g.runner))]}
	# same coverage frame both eras: runners who have sprint data in both eras
both = set(Wn[Wn.era == "S1 2016-2022"].runner) & set(Wn[Wn.era == "S3 2023-2025"].runner)
for e, g in Wn[Wn.runner.isin(both)].groupby("era"):
	PC[e]["runners seen in both eras only: gifts per 100 per ft/s"] = [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g.gift.to_numpy(), g.sp.to_numpy(), g.season, g.runner))]
res["pca"] = PC

# ---- double plays vs batter sprint speed
G = pd.concat(gb_rows, ignore_index=True); G["era"] = G.season.map(era_s)
G["sp"] = [spd.get((y, b), np.nan) for y, b in zip(G.season, G.batter)]
G["rsp"] = [spd.get((y, b), np.nan) for y, b in zip(G.season, G.runner)]
DP = {"grounders with batter sprint speed (share)": G.groupby("era").sp.apply(lambda s: round(float(s.notna().mean()), 3)).to_dict()}
G = G[G.sp.notna()]
for e, g in G.groupby("era"):
	fe = g.season.astype(str) + "_" + g.st0.astype(str)
	DP[e] = {"DP per 100": round(float(g.gdp.mean() * 100), 2),
		"DP per 100 per ft/s, season FE, batter cluster": [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g.gdp.to_numpy(), g.sp.to_numpy(), g.season, g.batter))],
		"same, season x base-out FE": [round(v * 100, 3) if i < 3 else v for i, v in enumerate(slope(g.gdp.to_numpy(), g.sp.to_numpy(), fe, g.batter))]}
	h = g[g.rsp.notna()]
	x = h.sp.to_numpy(); r_ = h.rsp.to_numpy(); yv = h.gdp.to_numpy(); fe2 = h.season.astype(str) + "_" + h.st0.astype(str)
	dmv = lambda v: v - pd.Series(v).groupby(fe2.to_numpy()).transform("mean").to_numpy()
	X = np.column_stack([dmv(x), dmv(r_)]); b = np.linalg.lstsq(X, dmv(yv), rcond=None)[0]
	DP[e]["batter and runner speeds together (per 100 per ft/s): batter, runner, n"] = [round(float(b[0] * 100), 3), round(float(b[1] * 100), 3), int(len(h))]
res["double_plays"] = DP

# ---- pitch drain (Retrosheet), eras E1/E2/E3
Dr = pd.concat(drain_rows, ignore_index=True)
Dr["era"] = np.select([Dr.season <= 2014, (Dr.season <= 2022) & (Dr.season != 2020), Dr.season >= 2023], ["E1 1998-2014", "E2 2015-2022", "E3 2023-2025"], "2020")
PD = {}
for e, g in Dr[Dr.era != "2020"].groupby("era"):
	ps = g.pitcher + g.season.astype(str)
	PD[e] = {"starts": int(len(g)), "BF per extra pitch in first nine batters (pitcher-season FE, pitcher cluster)": slope(g.bf.to_numpy(), g.p9.to_numpy(), ps, g.pitcher)[:3]}
# ---- pitch drain from Savant pitch data, 2023-2025 (independent pitch counts)
for y in (2023, 2024, 2025):
	s = pd.read_parquet(f"{SAV}/{y}.parquet", columns=["game_type", "game_pk", "pitcher", "inning", "inning_topbot", "at_bat_number", "pitch_number", "description"])
	s = s[(s.game_type == "R") & ~s.description.isin(["automatic_ball", "automatic_strike"])]
	s = s.sort_values(["game_pk", "at_bat_number", "pitch_number"])
	s["side"] = s.inning_topbot
	stp = s.groupby(["game_pk", "side"]).pitcher.transform("first")
	s = s[s.pitcher == stp]
	ab = s.groupby(["game_pk", "side", "at_bat_number"]).size().rename("n").reset_index()
	ab["k"] = ab.groupby(["game_pk", "side"]).cumcount()
	a = ab.groupby(["game_pk", "side"]).agg(bf=("k", "size"))
	a["p9"] = ab[ab.k < 9].groupby(["game_pk", "side"]).n.sum()
	a = a.join(s.groupby(["game_pk", "side"]).pitcher.first())
	a = a[a.bf >= 9]; a["season"] = y
	PD.setdefault("_sav", []).append(a.reset_index()[["season", "pitcher", "bf", "p9"]])
	del s
Sv = pd.concat(PD.pop("_sav"), ignore_index=True)
ps = Sv.pitcher.astype(str) + Sv.season.astype(str)
PD["E3 2023-2025 from Savant pitch data"] = {"starts": int(len(Sv)), "BF per extra pitch in first nine batters": slope(Sv.bf.to_numpy().astype(float), Sv.p9.to_numpy().astype(float), ps, Sv.pitcher)[:3]}
res["pitch_drain"] = PD

# ---- cheap check (A11 / A17): who controls the running game, before and after the 2023 rules?
# Per player-season true spread from an odd/even split of attempts (covariance of the two halves), success residual after runner speed.
St["sp"] = [spd.get((y, r), np.nan) for y, r in zip(St.season, St.runner)]
St = St[St.sp.notna()].copy()
RG = {}
for e, g in St.groupby("era"):
	g = g.copy()
	# expected success from runner speed (linear, within era)
	b = np.polyfit(g.sp, g.ok, 1); g["res"] = g.ok - np.polyval(b, g.sp)
	g["half"] = rng.integers(0, 2, len(g))
	out = {"attempts": int(len(g)), "success per ft/s of runner": round(float(b[0]), 4)}
	for who in ["pitcher", "catcher"]:
		t = g.groupby([who, "season", "half"]).res.agg(["mean", "count"]).unstack("half").dropna()
		t = t[(t[("count", 0)] >= 5) & (t[("count", 1)] >= 5)]
		cv = float(np.cov(t[("mean", 0)], t[("mean", 1)])[0, 1])
		# bootstrap players
		m0, m1 = t[("mean", 0)].to_numpy(), t[("mean", 1)].to_numpy(); bsv = []
		for _ in range(200):
			i = rng.integers(0, len(t), len(t)); bsv.append(np.cov(m0[i], m1[i])[0, 1])
		natt = float(g.groupby([who, "season"]).size().loc[lambda s: s >= 10].mean())
		out[who] = {"player-seasons (5+ attempts each half)": int(len(t)), "true SD of success rate": round(float(np.sign(cv) * np.sqrt(abs(cv))), 4),
			"covariance interval": [round(float(np.percentile(bsv, 2.5)), 5), round(float(np.percentile(bsv, 97.5)), 5)], "mean attempts per player-season (10+)": round(natt, 1)}
	vp, vc = max(out["pitcher"]["true SD of success rate"], 0) ** 2, max(out["catcher"]["true SD of success rate"], 0) ** 2
	out["catcher share of success variance (pitcher + catcher)"] = round(vc / (vp + vc), 3) if vp + vc > 0 else None
	RG[e] = out
res["running_game_split"] = RG
json.dump(res, open(f"{OUT}/re_audit.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "definition checks by season"}, indent=1, default=str))
print(json.dumps(res["definition checks by season"], default=str))
