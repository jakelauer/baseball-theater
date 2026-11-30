"""Era check, part 2: cheap current-era re-estimates of ledger findings whose size could depend on the 2020/2022/2023 rule changes.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/era-check/era_audit.py
Inputs (read-only): the prior study's processed plays ($WARDATA/events/<year>.parquet: re_pre / dre run values),
r3-test-choices' slim plays (for the pitch strings), Statcast sprint speed leaderboards, the Chadwick register.
Eras: E1 = 1998-2014, E2 = 2015-2022 (2020 out), E3 = 2023-2025 (pitch clock, bigger bases, pickoff limits, shift limits, balanced schedule).
For Statcast-joined measures: S1 = 2016-2022 (2020 out), S3 = 2023-2025. All definitions are mine and are stated in RESULT.md; nothing is tuned."""
import glob, json
import numpy as np, pandas as pd

AG = "poc/value-discovery/agents/era-check"
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
SLIM = "poc/value-discovery/agents/r3-test-choices/scratch"
SEED = 20261130
rng = np.random.default_rng(SEED)
YEARS = list(range(1998, 2026))


def era(y):
	y = np.asarray(y)
	return np.select([y <= 2014, (y <= 2022) & (y != 2020), y >= 2023], ["E1 1998-2014", "E2 2015-2022", "E3 2023-2025"], "2020")


def sera(y):
	y = np.asarray(y)
	return np.select([(y >= 2016) & (y <= 2022) & (y != 2020), y >= 2023], ["S1 2016-2022", "S3 2023-2025"], "none")


reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], low_memory=False) for f in sorted(glob.glob(f"{W}/register/people-*.csv"))]).dropna()
reg = reg.drop_duplicates("key_retro"); m2r = dict(zip(reg.key_mlbam.astype(int), reg.key_retro))
sp = []
for y in range(2016, 2026):
	s = pd.read_csv(f"{W}/savant/sprint_{y}.csv", encoding="utf-8-sig")
	s["pid"] = s.player_id.map(m2r); s["season"] = y; s["sprint"] = pd.to_numeric(s.sprint_speed, errors="coerce")
	sp.append(s[["pid", "season", "sprint"]].dropna())
SP = pd.concat(sp).drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).sprint

C = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f", "pa", "bbt", "ev", "gdp", "roe", "wp", "pb", "bk", "sb2", "cs2", "pko1", "iw",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "br1_pre", "br2_pre", "s_pre", "dre", "re_pre"]
steal, gifts, gb, ibb, ppp, starts, drain, relief = [], [], [], [], [], [], [], []
for y in YEARS:
	d = pd.read_parquet(f"{W}/events/{y}.parquet", columns=C)
	on1 = d.br1_pre.notna() & d.br2_pre.isna()
	err = d[[f"e{i}" for i in range(1, 10)]].sum(1) > 0
	# --- steals of second (runner on first, second empty)
	pa_opp = (d.pa == 1) & on1
	sb = d[d.sb2 == 1]; cs = d[d.cs2 == 1]
	steal.append({"season": y, "opp_pa": int(pa_opp.sum()), "sb": int(len(sb)), "cs": int(len(cs)), "pko1": int(d.pko1.sum()),
		"v_sb_sum": float(sb.dre.sum()), "v_cs_sum": float(cs.dre.sum())})
	# --- gift windows: each non-PA row belongs to the next plate appearance in the game; window state = its first row's state
	gk = d.gid.astype(str) + d.top_bot.astype(str)
	before = d.groupby(gk).pa.cumsum() - d.pa
	win = gk + "_" + before.astype(str)
	d["gift"] = (d.wp + d.pb + d.bk + ((d.pa == 0) & err)).astype(float)
	d["att"] = (d.sb2 + d.cs2).astype(float)
	fr = d.loc[~win.duplicated().to_numpy(), ["br1_pre", "br2_pre"]].set_index(win[~win.duplicated()].to_numpy())
	w = d.groupby(win.to_numpy(), sort=False)[["gift", "att"]].sum().rename(columns={"gift": "gifts"}).join(fr.rename(columns={"br1_pre": "first_on1", "br2_pre": "first_2b"}))
	w = w[w.first_on1.notna() & w.first_2b.isna()].copy()
	w["season"] = y
	gifts.append(w[["season", "first_on1", "gifts", "att"]].rename(columns={"first_on1": "runner"}))
	# --- grounders: double plays (runner on 1st, under two outs) and reach on error
	g = d[(d.pa == 1) & (d.bbt == "G")]
	gb.append(pd.DataFrame({"season": y, "batter": g.batter.to_numpy(), "dp_opp": (g.br1_pre.notna() & (g.outs_pre < 2)).to_numpy(), "gdp": g.gdp.to_numpy(), "roe": g.roe.to_numpy()}))
	# --- intentional walks: table credit and the gift over a pitched-to PA in the same state
	P = d[d.pa == 1]
	pv = P[P.iw == 0].groupby("s_pre").dre.mean()
	I = P[P.iw == 1]
	ibb.append({"season": y, "n": int(len(I)), "team_games": int(d.groupby(["gid", "batteam"]).ngroups), "table": float(I.dre.sum()), "gift": float((I.dre - I.s_pre.map(pv)).sum())})
	# --- position players pitching: pitcher ids with 30+ PA this season at a non-pitcher position and under 60 batters faced
	asbat = P[(P.bat_f >= 2) & (P.bat_f <= 10)].groupby("batter").size()
	bf = P.groupby("pitcher").size()
	pp = [p for p in bf.index if asbat.get(p, 0) >= 30 and bf[p] < 60]
	Q = P[P.pitcher.isin(pp)]
	ppp.append({"season": y, "bf": int(len(Q)), "dre_sum": float(Q.dre.sum()), "lg_dre_pa": float(P.dre.mean())})
	# --- starters: first pitcher of each team in each game; which start against this opponent
	f = d.drop_duplicates(["gid", "pitteam"])[["gid", "pitteam", "batteam", "pitcher"]]
	f = f.assign(season=y, date=f.gid.str[3:11])
	starts.append(f)
	# --- relievers: appearances and batters faced (for the three-batter minimum)
	ap = P.groupby(["gid", "pitteam", "pitcher"], sort=False).agg(bf=("pa", "size"), inn=("inning", "first")).reset_index()
	st = f.set_index(["gid", "pitteam"]).pitcher
	ap["starter"] = ap.set_index(["gid", "pitteam"]).index.map(st) == ap.pitcher
	rl = ap[~ap.starter]
	relief.append({"season": y, "team_games": int(d.groupby(["gid", "pitteam"]).ngroups), "relief_apps": int(len(rl)), "apps_under3": int((rl.bf < 3).sum()), "starter_bf": float(ap[ap.starter].bf.mean())})
	print(y, flush=True)
	del d, w, P

out = {}
# ---- E1 steals: attempts, success, run values, break-even (dre from the prior study's season RE tables)
S = pd.DataFrame(steal); S["era"] = era(S.season)
def steal_tab(g):
	sb, cs = g.sb.sum(), g.cs.sum(); vsb, vcs = g.v_sb_sum.sum() / sb, g.v_cs_sum.sum() / cs; s = sb / (sb + cs)
	return {"attempts per 100 opportunities": round(100 * (sb + cs) / g.opp_pa.sum(), 2), "success": round(s, 3), "run value SB / CS": [round(vsb, 3), round(vcs, 3)],
		"break-even success": round(-vcs / (vsb - vcs), 3), "net runs per attempt": round(s * vsb + (1 - s) * vcs, 4), "pickoffs at first per 100 opportunities": round(100 * g.pko1.sum() / g.opp_pa.sum(), 2)}
out["steals_by_era"] = {e: steal_tab(g) for e, g in S[S.era != "2020"].groupby("era")}
out["steals_by_season_2019_2025"] = {int(r.season): steal_tab(S[S.season == r.season]) for r in S[S.season >= 2019].itertuples()}

# ---- E2 PCA gifts (wild pitch, passed ball, balk, error on a non-batting play) per window with a runner alone on first, against his sprint speed
Gf = pd.concat(gifts, ignore_index=True)
Gf["sprint"] = SP.reindex(pd.MultiIndex.from_arrays([Gf.runner, Gf.season])).to_numpy()
Gf = Gf[Gf.sprint.notna()]; Gf["sera"] = sera(Gf.season); Gf = Gf[Gf.sera != "none"]


def fe_slope(df, y, x, cl, B=300):
	"""Slope of y on x after removing season means; bootstrap over cluster units cl."""
	yy = (df[y] - df.groupby("season")[y].transform("mean")).to_numpy(); xx = (df[x] - df.groupby("season")[x].transform("mean")).to_numpy()
	k = pd.factorize(df[cl])[0]; nk = k.max() + 1
	sxy = np.bincount(k, xx * yy, nk); sxx = np.bincount(k, xx * xx, nk)
	bs = [(lambda i: sxy[i].sum() / sxx[i].sum())(rng.integers(0, nk, nk)) for _ in range(B)]
	return [round(float(sxy.sum() / sxx.sum()), 5), round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5), int(len(df))]


Gf["rs"] = Gf.runner + Gf.season.astype(str)
out["pca_gifts_per_100_windows_per_ft_s"] = {}
for e, g in Gf.groupby("sera"):
	r = {"mean gifts per 100": round(float(g.gifts.mean() * 100), 3), "all windows": [v * 100 if i < 3 else v for i, v in enumerate(fe_slope(g, "gifts", "sprint", "rs"))]}
	g0 = g[g.att == 0]
	r["windows with no steal attempt"] = [v * 100 if i < 3 else v for i, v in enumerate(fe_slope(g0, "gifts", "sprint", "rs"))]
	r["attempts per 100 windows per ft/s"] = [v * 100 if i < 3 else v for i, v in enumerate(fe_slope(g, "att", "sprint", "rs"))]
	out["pca_gifts_per_100_windows_per_ft_s"][e] = r

# ---- E3/E4 grounders: double plays and reach on error against the batter's sprint speed
Gb = pd.concat(gb, ignore_index=True)
Gb["sprint"] = SP.reindex(pd.MultiIndex.from_arrays([Gb.batter, Gb.season])).to_numpy()
Gb = Gb[Gb.sprint.notna()]; Gb["sera"] = sera(Gb.season); Gb = Gb[Gb.sera != "none"]; Gb["bs"] = Gb.batter + Gb.season.astype(str)
Gb["gdp"] = Gb.gdp.astype(float); Gb["roe"] = Gb.roe.astype(float)
out["dp_per_100_dp_grounders_per_ft_s"] = {e: {"mean": round(float(g[g.dp_opp].gdp.mean() * 100), 2), "slope": [v * 100 if i < 3 else v for i, v in enumerate(fe_slope(g[g.dp_opp], "gdp", "sprint", "bs"))]} for e, g in Gb.groupby("sera")}
out["roe_per_100_grounders_per_ft_s"] = {e: {"mean": round(float(g.roe.mean() * 100), 3), "slope": [v * 100 if i < 3 else v for i, v in enumerate(fe_slope(g, "roe", "sprint", "bs"))],
	"rate >=29 ft/s vs <26": [round(float(g[g.sprint >= 29].roe.mean() * 100), 3), round(float(g[g.sprint < 26].roe.mean() * 100), 3)]} for e, g in Gb.groupby("sera")}
# value of the speed slope for a fast regular: runs per season = slope x (sprint - mean) x grounders x run value (0.74 roe, DP vs out ~0.4 from prior work cited)

# ---- E5 intentional walks
Ib = pd.DataFrame(ibb); Ib["era"] = era(Ib.season)
out["ibb_by_era"] = {e: {"per team-game": round(g.n.sum() / g.team_games.sum(), 3), "table credit per IBB": round(g.table.sum() / g.n.sum(), 3), "gift per IBB over a pitched-to PA": round(g.gift.sum() / g.n.sum(), 3),
	"gift runs per team-season": round(g.gift.sum() / g.team_games.sum() * 162, 2)} for e, g in Ib[Ib.era != "2020"].groupby("era")}

# ---- E6 position players pitching
Pp = pd.DataFrame(ppp)
Pp["gain_pa"] = Pp.dre_sum / Pp.bf.clip(lower=1) - Pp.lg_dre_pa
out["position_players_pitching_by_season"] = {int(r.season): [int(r.bf), round(float(r.gain_pa), 3), round(float(r.dre_sum - r.lg_dre_pa * r.bf), 1)] for r in Pp[Pp.season >= 2015].itertuples()}
out["position_players_pitching_note"] = "per season: batters faced, hitter gain per PA over league, total hitter runs over league"

# ---- E7 second look: share of starts that are a starter's 2nd+ start against that club in the season
St = pd.concat(starts, ignore_index=True).sort_values(["season", "date", "gid"])
St["nth"] = St.groupby(["season", "pitcher", "batteam"]).cumcount() + 1
out["second_look_share_of_starts"] = {int(y): round(float((g.nth >= 2).mean()), 3) for y, g in St[St.season >= 2015].groupby("season")}

# ---- E8 pitch drain: starter's batters faced against pitches seen in his first nine batters, within pitcher-season
dr = []
for y in YEARS:
	s = pd.read_parquet(f"{SLIM}/plays_{y}.parquet", columns=["gid", "pitteam", "pitcher", "pa", "pitches"])
	s = s[s.pa == 1]
	n = s.pitches.fillna("").str.count(r"[BCFHKLMOPQRSTVXYI]")
	s = s.assign(np_=n.to_numpy(), season=y, miss=s.pitches.isna().to_numpy())
	first = s.drop_duplicates(["gid", "pitteam"]).set_index(["gid", "pitteam"]).pitcher
	s = s[s.set_index(["gid", "pitteam"]).index.map(first) == s.pitcher]
	s["k"] = s.groupby(["gid", "pitteam"]).cumcount()
	a = s.groupby(["gid", "pitteam", "pitcher"]).agg(bf=("pa", "size"), p9=("np_", lambda v: v.iloc[:9].sum()), tot=("np_", "sum"), miss=("miss", "max")).reset_index()
	a = a[(a.bf >= 9) & ~a.miss]; a["season"] = y
	dr.append(a)
Dr = pd.concat(dr, ignore_index=True); Dr["era"] = era(Dr.season); Dr["ps"] = Dr.pitcher + Dr.season.astype(str)
D = {}
for e, g in Dr[Dr.era != "2020"].groupby("era"):
	yy = (g.bf - g.groupby("ps").bf.transform("mean")).to_numpy(); xx = (g.p9 - g.groupby("ps").p9.transform("mean")).to_numpy()
	k = pd.factorize(g.ps)[0]; nk = k.max() + 1; sxy = np.bincount(k, xx * yy, nk); sxx = np.bincount(k, xx * xx, nk)
	bs = [(lambda i: sxy[i].sum() / sxx[i].sum())(rng.integers(0, nk, nk)) for _ in range(300)]
	D[e] = {"starts (9+ BF, pitch strings complete)": int(len(g)), "mean BF": round(float(g.bf.mean()), 2), "mean pitches": round(float(g.tot.mean()), 1),
		"pitches per PA": round(float(g.tot.sum() / g.bf.sum()), 3), "BF per extra pitch in first 9 batters (within pitcher-season)": [round(float(sxy.sum() / sxx.sum()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]}
out["pitch_drain_link"] = D

# ---- E9 reliever usage and starter length (manager habits; three-batter minimum from 2020)
Rl = pd.DataFrame(relief)
out["relief_by_season"] = {int(r.season): {"relievers per team-game": round(r.relief_apps / r.team_games, 2), "share of relief outings under 3 BF": round(r.apps_under3 / r.relief_apps, 3), "starter BF": round(r.starter_bf, 2)} for r in Rl[Rl.season >= 2015].itertuples()}
json.dump(out, open(f"{AG}/results/era_audit.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
