"""Idea 1: on-deck debt and the intentional walk.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/ondeck.py
Fit seasons 1998-2014, test 2015-2025 (2020 left out of tests: universal DH that year).
Parts: A the table's blindness and who already pays for it; B a hitter-and-on-deck-aware state model (fit / test);
C the intentional-walk ledger (hitter keeps, gift, pitcher relief, manager line, true decision value); D the on-deck interaction term;
E pitched-around effects within hitter; F the 2022 universal-DH difference in differences; G portability; sizes and 2025 names."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/r3-test-choices")
from lib import *

YEARS = [int(a) for a in sys.argv[1:]] or list(range(1998, 2026))
K = 100.0  # shrinkage (plate appearances) for the quality used in the state model; declared before any fit, not tuned
out = {}
cols = ["season", "gid", "date", "hkey", "seq", "inning", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "pa", "iw", "walk", "k", "hbp", "single", "double", "triple", "hr",
	"runs", "rte", "s_pre", "s_post", "od_id", "od_pit", "od2_id", "outs_pre"]
d = add_re(load(cols, YEARS))
d = d.sort_values(["season", "seq"]).reset_index(drop=True)
d["hk"] = d.season * 100000 + d.hkey
print("rows", len(d), flush=True)

# ---- sums of RE24 after each plate appearance: the next hitter's own plate appearance, and everything later in the inning
cs = d.groupby("hk").dre.cumsum()
tot = d.groupby("hk").dre.transform("sum")
pa_idx = np.flatnonzero(d.pa.to_numpy() == 1)
P = d.iloc[pa_idx].copy()
P["cs"] = cs.to_numpy()[pa_idx]; P["after"] = (tot - cs).to_numpy()[pa_idx]
nxt_same = P.hk.shift(-1) == P.hk
P["next_own"] = np.where(nxt_same, P.cs.shift(-1) - P.cs, 0.0)   # RE24 booked from the end of this PA through the end of the next hitter's PA
P["later"] = P.after - P.next_own
# actual next batter for this team in this game (pinch hitters included); falls back to the lineup card
P["gteam"] = P.gid.astype(str) + P.batteam.astype(str)
P = P.sort_values(["season", "gteam", "seq"])
same = (P.gteam.shift(-1) == P.gteam).to_numpy()
P["nb"] = np.where(same, P.batter.shift(-1), P.od_id)
P["nb2"] = np.where(same & (P.gteam.shift(-2) == P.gteam).to_numpy(), P.batter.shift(-2), P.od2_id)
P["nb_f"] = np.where(same, P.bat_f.shift(-1), np.where(P.od_pit, 1.0, 0.0))
P = P.sort_values(["season", "seq"]).reset_index(drop=True)
del d, cs, tot

# ---- quality: season RE24 per PA on plate appearances that were not intentional walks, this game left out, shrunk to the class mean
P["x"] = np.where(P.iw == 1, 0.0, P.dre); P["n"] = (P.iw == 0).astype(float)
bs = P.groupby(["season", "batter"]).agg(S=("x", "sum"), N=("n", "sum"), npit=("bat_f", lambda s: (s == 1).sum()), npa=("pa", "sum")).reset_index()
bs["pit"] = bs.npit > 0.5 * bs.npa
cm = bs.groupby(["season", "pit"]).apply(lambda g: g.S.sum() / g.N.sum(), include_groups=False).rename("mu").reset_index()
bs = bs.merge(cm, on=["season", "pit"])
bs["vself"] = bs.S / bs.N.clip(lower=1)                     # raw, reflective: his own average result when pitched to
bg = P.groupby(["season", "batter", "gid"]).agg(Sg=("x", "sum"), Ng=("n", "sum")).reset_index()

def qual(ids, tag):
	"""Leave-this-game-out shrunk quality of the hitters named in `ids` (aligned with P)."""
	t = pd.DataFrame({"season": P.season.to_numpy(), "batter": np.asarray(ids, dtype=object), "gid": P.gid.to_numpy()})
	t = t.merge(bs[["season", "batter", "S", "N", "mu", "pit"]], on=["season", "batter"], how="left").merge(bg, on=["season", "batter", "gid"], how="left")
	t[["Sg", "Ng"]] = t[["Sg", "Ng"]].fillna(0.0)
	lg = P.season.map(bs.groupby("season").apply(lambda g: g.S.sum() / g.N.sum(), include_groups=False)).to_numpy()
	mu = t.mu.fillna(pd.Series(lg)).to_numpy()
	n = (t.N.fillna(0) - t.Ng).to_numpy(); s = (t.S.fillna(0) - t.Sg).to_numpy()
	P["q_" + tag] = mu + (s - mu * n) / (n + K) - lg          # relative to the league-average hitter that season
	P["pit_" + tag] = (t.pit == True).to_numpy().astype(bool)

qual(P.batter, "b"); qual(P.nb, "d"); qual(P.od_id, "o"); qual(P.od2_id, "o2")
# "d" = the hitter who actually batted next (pinch hitters included; known only after the play); "o", "o2" = the lineup card's next two hitters, what the defence saw
P["y"] = P.rte - P.re                                        # runs from this PA on, above the lineup-blind table
P["fit"] = P.season <= 2014
P["test"] = (P.season >= 2015) & (P.season != 2020)
P["od_cls"] = np.where(P.od_pit, "pitcher", "hitter")   # lineup card: the pitcher's slot is next (not outcome-dependent)

# ---- A. the table's blindness, and who is already charged for it
A = {}
for nm, m in [("fit 1998-2014", P.fit), ("test 2015-2021", P.test & (P.season <= 2021)), ("2022-2025", P.season >= 2022)]:
	for cls in ("pitcher", "hitter"):
		g = P[m & (P.od_cls == cls) & (P.s_post < 24)]
		if len(g) == 0: continue
		gg = g.groupby(["season", "gid"])[["after", "next_own", "later"]].sum()
		nn = g.groupby(["season", "gid"]).size()
		f = lambda c: boot_stat(lambda i: gg[c].to_numpy()[i].sum() / nn.to_numpy()[i].sum(), len(gg), 300)
		A[f"{nm} | next up is a {cls}"] = {"n_pa": int(len(g)), "runs_after_minus_table": f("after"), "booked_on_next_hitters_own_pa": f("next_own"), "booked_later_in_inning": f("later")}
out["A_blindness"] = A
print(pd.DataFrame(A).T.to_string(), flush=True)

# ---- B. state model: y ~ b1(state) * q_batter + b2(state) * q_next + b3(state) * q_next2, fit 1998-2014
coef = np.zeros((24, 3))
Xall = P[["q_b", "q_o", "q_o2"]].to_numpy(); yall = P.y.to_numpy(); sp = P.s_pre.to_numpy()
for s in range(24):
	m = (sp == s) & P.fit.to_numpy()
	X = Xall[m] - Xall[m].mean(0); yy = yall[m] - yall[m].mean()
	coef[s] = np.linalg.lstsq(X, yy, rcond=None)[0]
out["B_coef_by_state"] = {str(s): [round(float(v), 3) for v in coef[s]] for s in range(24)}
P["pred"] = (coef[sp] * Xall).sum(1)
P["pred_b"] = coef[sp, 0] * Xall[:, 0]; P["pred_d"] = coef[sp, 1] * Xall[:, 1]
def calib(mask, col):
	g = P[mask]; gk = pd.factorize(g.gid)[0]
	xy = np.bincount(gk, g[col] * g.y); xx = np.bincount(gk, g[col] ** 2)
	return boot_stat(lambda i: xy[i].sum() / xx[i].sum(), len(xy), 300)
out["B_calibration_slope_test"] = {"all terms": calib(P.test, "pred"), "hitter term": calib(P.test, "pred_b"), "next-hitter term": calib(P.test, "pred_d"),
	"next-hitter term, pitcher slot next only (2015-2021)": calib(P.test & P.od_pit & (P.season <= 2021), "pred_d"), "fit seasons all terms": calib(P.fit, "pred")}
print(out["B_calibration_slope_test"], flush=True)

# ---- C. the intentional-walk ledger
REp = P.groupby(["season", "s_pre"]).re.first()
I = P[P.iw == 1].copy()
I = I.merge(bs[["season", "batter", "vself", "N"]], on=["season", "batter"], how="left")
b1 = coef[I.s_pre.to_numpy(), 0]; b2 = coef[I.s_pre.to_numpy(), 1]
spo = I.s_post.to_numpy().clip(max=23); b1p = coef[spo, 0]; b2p = coef[spo, 1]
I["credit"] = I.dre                                           # what the lineup-blind table pays the hitter and charges the pitcher
I["keep"] = b1 * I.vself.fillna(0.0)                          # what he does in that state when pitched to (his own season, no shrinkage)
I["gift"] = I.credit - I.keep                                 # made by the other dugout's choice
# true value of the order to the defence (runs saved), from the fitted model with shrunk qualities
I["v_pitch"] = b1 * I.q_b + b2 * I.q_o
I["v_walk"] = I.credit + b1p * I.q_o + b2p * I.q_o2
I["decision"] = I.v_pitch - I.v_walk                          # positive = the walk saved runs in expectation (lineup card's next hitter on both sides)
I["decision_act"] = (b1 * I.q_b + b2 * I.q_d) - (I.credit + b1p * I.q_d + b2p * I.q_o2)   # the hitter who actually batted next on both sides (pinch hitters)
I["pit_d"] = I.od_pit
I["realized"] = I.y                                           # runs actually scored from the walk on, above table at the pre-walk state
C = {}
for nm, m in [("fit 1998-2014", I.fit), ("test 2015-2025 ex 2020", I.test)]:
	g = I[m]
	if len(g) == 0: continue
	C[nm] = {"n": int(len(g)), "per_season": round(len(g) / g.season.nunique(), 1), "share_next_is_pitcher": round(float(g.pit_d.mean()), 3)}
	for c in ["credit", "keep", "gift", "decision", "decision_act", "realized"]:
		C[nm][c] = boot_mean(g[c], 500)
	for cls, mm in [("next is pitcher", g.pit_d), ("next is hitter", ~g.pit_d)]:
		C[nm][cls] = {c: boot_mean(g[mm][c], 500) for c in ["credit", "gift", "decision", "realized"]}
	# does the model's decision value predict what happened? realized (runs above table from the pre-walk state) should fall with decision
	C[nm]["slope of realized runs on the model's value of the walked state"] = boot_stat(lambda i: np.polyfit(g.v_walk.to_numpy()[i], g.realized.to_numpy()[i], 1)[0], len(g), 300)
out["C_ibb"] = C
print(pd.DataFrame({k: {c: v[c] for c in ["n", "credit", "keep", "gift", "decision", "decision_act", "realized"]} for k, v in C.items()}).T.to_string(), flush=True)

hit = I.groupby(["season", "batter"]).agg(ibb=("iw", "sum"), credit=("credit", "sum"), keep=("keep", "sum"), gift=("gift", "sum"), ibb_pit_next=("od_pit", "sum")).reset_index()
hit = bs[["season", "batter", "npa", "pit"]].merge(hit, on=["season", "batter"], how="left").fillna({"ibb": 0, "credit": 0, "keep": 0, "gift": 0, "ibb_pit_next": 0})
pit = I.groupby(["season", "pitcher"]).agg(ibb=("iw", "sum"), relief=("gift", "sum"), decision=("decision", "sum")).reset_index()
bf = P.groupby(["season", "pitcher"]).size().rename("bf").reset_index()
pit = bf.merge(pit, on=["season", "pitcher"], how="left").fillna(0)
tb = I.groupby(["season", "batteam"]).gift.sum().rename("gift_received")
tp_ = I.groupby(["season", "pitteam"]).agg(ordered=("iw", "sum"), table_cost=("gift", "sum"), decision=("decision", "sum"), realized=("realized", "sum"))
team = pd.concat([tb.rename_axis(["season", "team"]), tp_.rename_axis(["season", "team"])], axis=1).fillna(0).reset_index()
team["player_total_change"] = team.table_cost - team.gift_received   # pitchers relieved minus hitters' gifts removed
team.to_parquet(f"{SCR}/ibb_team.parquet"); hit.to_parquet(f"{SCR}/ibb_hit.parquet"); pit.to_parquet(f"{SCR}/ibb_pit.parquet")

def yoy(df, key, col, minw=None, wcol=None):
	a = df[[key, "season", col] + ([wcol] if wcol else [])].copy()
	if minw: a = a[a[wcol] >= minw]
	b = a.copy(); b["season"] -= 1
	m = a.merge(b, on=[key, "season"], suffixes=("", "_next"))
	m = m[(m.season != 2019) & (m.season != 2020)]
	return [round(corr(m[col], m[col + "_next"]), 3), int(len(m))]
S = {}
reg = hit[hit.npa >= 300]
for nm, m in [("fit 1998-2014", reg.season <= 2014), ("test 2015-2025 ex 2020", (reg.season >= 2015) & (reg.season != 2020)), ("2022-2025", reg.season >= 2022)]:
	g = reg[m]
	if len(g) == 0: continue
	S[nm] = {"hitters (300+ PA)": int(len(g)), "sd_gift": round(float(g.gift.std()), 2), "sd_credit": round(float(g.credit.std()), 2), "sd_keep": round(float(g.keep.std()), 2),
		"p99_gift": round(float(g.gift.quantile(.99)), 2), "max_gift": round(float(g.gift.max()), 2), "mean_gift": round(float(g.gift.mean()), 2)}
	gp = pit[(pit.bf >= 250) & pit.season.isin(g.season.unique())]
	S[nm]["pitchers (250+ BF)"] = int(len(gp)); S[nm]["sd_pitcher_relief"] = round(float(gp.relief.std()), 2); S[nm]["max_pitcher_relief"] = round(float(gp.relief.max()), 2)
	gt = team[team.season.isin(g.season.unique())]
	S[nm]["team sd: gifts received / table cost of walks ordered / player-total change / true decision value"] = [round(float(gt[c].std()), 2) for c in ["gift_received", "table_cost", "player_total_change", "decision"]]
	S[nm]["team mean: ordered / table cost / true decision value / realized runs above table"] = [round(float(gt[c].mean()), 2) for c in ["ordered", "table_cost", "decision", "realized"]]
hit["gift_pa"] = hit.gift / hit.npa.clip(lower=1); hit["keep_pa"] = hit.keep / hit.npa.clip(lower=1)
S["year-to-year r, hitter gift per PA (300+ PA both years)"] = yoy(hit, "batter", "gift_pa", 300, "npa")
S["year-to-year r, hitter kept part per PA"] = yoy(hit, "batter", "keep_pa", 300, "npa")
S["year-to-year r, team walks ordered"] = yoy(team, "team", "ordered")
S["year-to-year r, team true decision value"] = yoy(team, "team", "decision")
team["dec_per"] = team.decision / team.ordered.clip(lower=1)
S["year-to-year r, team decision value per walk ordered"] = yoy(team, "team", "dec_per")
out["C_sizes"] = S
print(pd.Series(S).to_string(), flush=True)
if 2025 in YEARS:
	h25 = hit[hit.season == 2025].sort_values("gift", ascending=False)
	out["C_2025_hitters_most_gift"] = h25.head(5)[["batter", "npa", "ibb", "credit", "keep", "gift"]].round(2).to_dict("records")
	out["C_2025_hitters_least_gift"] = h25[h25.ibb > 0].tail(3)[["batter", "npa", "ibb", "credit", "keep", "gift"]].round(2).to_dict("records")
	p25 = pit[pit.season == 2025].sort_values("relief", ascending=False)
	out["C_2025_pitchers_most_relief"] = p25.head(5)[["pitcher", "bf", "ibb", "relief", "decision"]].round(2).to_dict("records")
	t25 = team[team.season == 2025].sort_values("decision")
	out["C_2025_teams_decision_value"] = {"worst": t25.head(3)[["team", "ordered", "table_cost", "decision"]].round(2).to_dict("records"), "best": t25.tail(3)[["team", "ordered", "table_cost", "decision"]].round(2).to_dict("records")}
best = hit[(hit.season >= 1998)].sort_values("gift", ascending=False).head(8)
out["C_alltime_hitters_most_gift"] = best[["season", "batter", "npa", "ibb", "ibb_pit_next", "credit", "keep", "gift"]].round(2).to_dict("records")

# ---- D. the interaction term: does the hitter's own mix of results expose a weak or strong next hitter more than an average hitter would?
nonibb = P.iw == 0
P["c_post"] = np.where(P.s_post < 24, coef[P.s_post.to_numpy().clip(max=23), 0], 0.0)          # how much the next hitter's quality matters in the state left
base = P[nonibb].groupby(["season", "s_pre"]).c_post.mean().rename("c_exp").reset_index()   # the same for an average hitter's mix of results
P = P.merge(base, on=["season", "s_pre"], how="left")
P["inter"] = np.where(nonibb, (P.c_post - P.c_exp) * P.q_o, 0.0)   # the blind table books this on the next hitter; an aware table would book it on this one
it = P.groupby(["season", "batter"]).agg(inter=("inter", "sum"), npa=("pa", "sum"), pa_pit_next=("od_pit", "sum")).reset_index()
print(it.sort_values("inter").head(4), it.sort_values("inter").tail(4))
r = it[it.npa >= 300]
D = {"sd_runs_per_season (300+ PA) fit": round(float(r[r.season <= 2014].inter.std()), 3), "test": round(float(r[(r.season >= 2015) & (r.season != 2020)].inter.std()), 3),
	"max_abs": round(float(r.inter.abs().max()), 2), "sd among hitters with 150+ PA ahead of a pitcher": round(float(it[it.pa_pit_next >= 150].inter.std()), 3),
	"n with 150+ PA ahead of a pitcher": int((it.pa_pit_next >= 150).sum())}
it["inter_pa"] = it.inter / it.npa
D["year-to-year r"] = yoy(it, "batter", "inter_pa", 300, "npa")
out["D_interaction"] = D
print(D, flush=True)

# ---- E. pitched around? same hitter, same season, pitcher next up against a hitter next up (games where the pitcher bats)
P["nl_rules"] = P.groupby(["season", "gid", "batteam"]).od_pit.transform("max")   # this team's pitcher slot was live in this game
P["ubb"] = ((P.walk == 1) & (P.iw == 0)).astype(float); P["woba_ev"] = np.where(P.iw == 1, np.nan, P.dre)
P["dre_walks"] = np.where((P.walk == 1), P.dre, 0.0)
Eo = {}
g = P[P.nl_rules & (P.season != 2020) & (P.season <= 2021) & ~P.pit_b]
g = g.assign(pit_d=g.od_pit)
a = g.groupby(["season", "batter", "pit_d"]).agg(n=("pa", "sum"), iw=("iw", "mean"), ubb=("ubb", "mean"), k=("k", "mean"), hr=("hr", "mean"), val=("woba_ev", "mean"), dre=("dre", "mean"), q=("q_b", "mean")).unstack("pit_d")
ok = (a[("n", True)] >= 60) & (a[("n", False)] >= 60)
a = a[ok]
for nm, m in [("fit 1998-2014", a.index.get_level_values(0) <= 2014), ("test 2015-2021", a.index.get_level_values(0) >= 2015)]:
	aa = a[m]; Eo[nm] = {"batter_seasons": int(len(aa))}
	for c, lab in [("iw", "intentional walks per PA"), ("ubb", "other walks per PA"), ("k", "strikeouts per PA"), ("hr", "home runs per PA"), ("val", "RE24 per PA when pitched to"), ("dre", "RE24 per PA, all")]:
		Eo[nm][lab] = boot_mean((aa[(c, True)] - aa[(c, False)]).to_numpy(), 1000)
# cleaner contrast: starters only (no pinch hitters), the same hitter-season batting 8th (pitcher's slot next) against batting 6th or 7th
P["sgl"] = P.single.astype(float); P["xbh"] = (P.double + P.triple + P.hr).astype(float)
gs = P[P.nl_rules & (P.season != 2020) & (P.season <= 2021) & ~P.pit_b & (P.bat_f <= 9) & (((P.lp == 8) & P.od_pit) | (P.lp.isin([6, 7]) & ~P.od_pit))]
for lab, gg, mn in [("starters, slot 8 against slots 6-7, all innings, 1998-2021", gs, 60), ("same, innings 1-5", gs[gs.inning <= 5], 40), ("same, bases empty only", gs[gs.s_pre % 8 == 0], 40)]:
	a = gg.groupby(["season", "batter", "od_pit"]).agg(n=("pa", "sum"), iw=("iw", "mean"), ubb=("ubb", "mean"), k=("k", "mean"), sgl=("sgl", "mean"), xbh=("xbh", "mean"), val=("woba_ev", "mean")).unstack("od_pit")
	a = a[(a[("n", True)] >= mn) & (a[("n", False)] >= mn)]
	Eo[lab] = {"batter_seasons": int(len(a)), **{l2: boot_mean((a[(c, True)] - a[(c, False)]).to_numpy(), 1000) for c, l2 in [("iw", "intentional walks per PA"), ("ubb", "other walks per PA"), ("k", "strikeouts per PA"), ("sgl", "singles per PA"), ("xbh", "extra-base hits per PA"), ("val", "RE24 per PA when pitched to")]}}
	print(lab, Eo[lab], flush=True)
# same pitcher faced: hitter-season by starter-or-not is too thin; instead compare against the same hitters' slot-7 PAs in the same innings
out["E_within_hitter_pitcher_next_minus_hitter_next"] = Eo
print(pd.DataFrame(Eo).to_string(), flush=True)

# ---- F. universal DH, 2022: slot-8 hitters on NL teams against AL teams (difference in differences), slot 6 as placebo
P["nlteam"] = is_nl(P.batteam.astype(object), P.season)
P["dre_iw"] = np.where(P.iw == 1, P.dre, 0.0)
P["gift_pa"] = 0.0
P.loc[P.iw == 1, "gift_pa"] = (P.dre[P.iw == 1] - coef[P.s_pre[P.iw == 1].to_numpy(), 0] * P[P.iw == 1].merge(bs[["season", "batter", "vself"]], on=["season", "batter"], how="left").vself.fillna(0).to_numpy()).to_numpy()
def did(slot, pre, post, col):
	g = P[(P.lp == slot) & P.season.isin(pre + post) & ~P.pit_b]
	g = g.assign(post=g.season.isin(post))
	u = g.groupby(["batter", "nlteam", "post"]).agg(s=(col, "sum"), n=("pa", "sum")).reset_index()
	ids = pd.factorize(u.batter)[0]; nb = ids.max() + 1
	cell = (u.nlteam.astype(int) * 2 + u.post.astype(int)).to_numpy()
	Sx = np.zeros((nb, 4)); Nx = np.zeros((nb, 4))
	np.add.at(Sx, (ids, cell), u.s.to_numpy()); np.add.at(Nx, (ids, cell), u.n.to_numpy())
	def f(i):
		r = Sx[i].sum(0) / Nx[i].sum(0)
		return (r[3] - r[2]) - (r[1] - r[0])
	r = Sx.sum(0) / Nx.sum(0)
	return {"AL pre": round(float(r[0]), 5), "AL post": round(float(r[1]), 5), "NL pre": round(float(r[2]), 5), "NL post": round(float(r[3]), 5), "did (per PA)": boot_stat(f, nb, 500), "pa": [int(v) for v in Nx.sum(0)]}
F = {}
if set([2021, 2022]).issubset(YEARS):
	for lab, pre, post in [("2021 vs 2022", [2021], [2022]), ("2018-19+2021 vs 2022-23", [2018, 2019, 2021], [2022, 2023])]:
		for slot in (8, 6):
			for col, cl in [("iw", "intentional walks"), ("ubb", "other walks"), ("dre_iw", "table credit from intentional walks"), ("gift_pa", "gift"), ("dre", "RE24 all")]:
				F[f"{lab} | slot {slot} | {cl}"] = did(slot, pre, post, col)
	out["F_did_universal_dh"] = F
	print(pd.DataFrame(F).T[["AL pre", "AL post", "NL pre", "NL post", "did (per PA)"]].to_string(), flush=True)

	# ---- G. portability: hitters who batted ahead of the pitcher before the rule change (100+ such PA in 2019+2021) and had 200+ PA in 2022-23
	P["keep_pa"] = P.dre_iw - P.gift_pa
	P["val0"] = np.where(P.iw == 1, 0.0, P.dre)
	pre = P[P.season.isin([2019, 2021])].groupby("batter").agg(n=("pa", "sum"), npit=("od_pit", "sum"), val=("val0", "sum"), credit=("dre_iw", "sum"), keep=("keep_pa", "sum"), gift=("gift_pa", "sum"), q=("dre", "mean"))
	post = P[P.season.isin([2022, 2023])].groupby("batter").agg(n=("pa", "sum"), val=("val0", "sum"), credit=("dre_iw", "sum"), keep=("keep_pa", "sum"), gift=("gift_pa", "sum"), q=("dre", "mean"))
	j = pre.join(post, lsuffix="_pre", rsuffix="_post", how="inner")
	j = j[(j.n_pre >= 200) & (j.n_post >= 200)]
	G = {}
	for nm, m in [("ahead of the pitcher 100+ PA", j.npit >= 100), ("comparison: under 10 PA ahead of a pitcher", j.npit < 10)]:
		g = j[m]; G[nm] = {"hitters": int(len(g))}
		for c, lab in [("credit", "old rule: table credit for intentional walks, per 600 PA"), ("keep", "new rule: kept part, per 600 PA"), ("gift", "gift per 600 PA"), ("val", "RE24 when pitched to, per 600 PA")]:
			dlt = (g[c + "_post"] / g.n_post - g[c + "_pre"] / g.n_pre) * 600
			G[nm][lab + " pre"] = round(float((g[c + "_pre"] / g.n_pre).mean() * 600), 3); G[nm][lab + " change"] = boot_mean(dlt.to_numpy(), 1000)
	out["G_portability"] = G
	print(pd.DataFrame(G).to_string(), flush=True)
# ---- H. how much of his intentional walks is the man behind him? logistic model of an intentional walk, fit 1998-2014
def logit_fit(X, y, it=30, l2=1e-4):
	b = np.zeros(X.shape[1])
	for _ in range(it):
		p = 1 / (1 + np.exp(-(X @ b))); g = X.T @ (y - p) - l2 * b; Hm = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(len(b))
		step = np.linalg.solve(Hm, g); b += step
		if np.abs(step).max() < 1e-7: break
	return b
bc = P.s_pre.to_numpy() % 8; oc = P.s_pre.to_numpy() // 8
open1 = np.isin(bc, [2, 4, 6])                                   # first base open with a runner in scoring position: where nearly all ordered walks happen
late = (P.inning >= 7).to_numpy().astype(float)
def design(qo, pito):
	cols_ = [np.ones(len(P))]
	for b_ in (2, 4, 6):
		for o_ in (0, 1, 2):
			cols_.append(((bc == b_) & (oc == o_)).astype(float))
	qb = P.q_b.to_numpy()
	cols_ += [qb, qo, pito, late, qb * pito, late * pito, qo * late]
	return np.column_stack(cols_)
Xa = design(P.q_o.to_numpy(), P.od_pit.to_numpy().astype(float)); Xn = design(np.zeros(len(P)), np.zeros(len(P)))
mfit = (P.fit & open1 & ~P.pit_b).to_numpy(); yv = P.iw.to_numpy().astype(float)
bl = logit_fit(Xa[mfit], yv[mfit])
P["p_act"] = np.where(open1, 1 / (1 + np.exp(-(Xa @ bl))), np.nan); P["p_neu"] = np.where(open1, 1 / (1 + np.exp(-(Xn @ bl))), np.nan)
Hh = {"coef: hitter quality, next-hitter quality, pitcher next, late, hitter x pitcher next, late x pitcher next, next quality x late": [round(float(v), 2) for v in bl[10:]]}
tt = P[P.test & open1 & ~P.pit_b]
Hh["test calibration: predicted vs actual intentional-walk rate"] = {"pitcher slot next (2015-21)": [round(float(tt[tt.od_pit].p_act.mean()), 4), round(float(tt[tt.od_pit].iw.mean()), 4), int(tt.od_pit.sum())]}
nh = tt[~tt.od_pit]; q3 = pd.qcut(nh.q_o, 3, labels=["weak next hitter", "middle", "strong next hitter"])
for lab, g_ in nh.groupby(q3, observed=True):
	Hh["test calibration: predicted vs actual intentional-walk rate"][str(lab)] = [round(float(g_.p_act.mean()), 4), round(float(g_.iw.mean()), 4), int(len(g_))]
# event-based share: of each walk he was given, the part the model lays on the man behind him (can be negative behind a strong hitter)
P["od_share"] = np.where((P.iw == 1) & open1, 1 - P.p_neu / P.p_act, 0.0)
P["od_debt"] = P.od_share * P.gift_pa                            # runs: the on-deck part of the gift
P["od_exp"] = np.where(open1, (P.p_act - P.p_neu), 0.0) * 0.16   # expected version: extra walks expected because of the next hitter x a typical gift
hd = P.groupby(["season", "batter"]).agg(npa=("pa", "sum"), ibb=("iw", "sum"), gift=("gift_pa", "sum"), od_debt=("od_debt", "sum"), od_exp=("od_exp", "sum"), pa_pit_next=("od_pit", "sum")).reset_index()
hd.to_parquet(f"{SCR}/ibb_hit_ondeck.parquet")
r3 = hd[hd.npa >= 300]
for nm, m in [("fit 1998-2014", r3.season <= 2014), ("test 2015-2021", (r3.season >= 2015) & (r3.season <= 2021) & (r3.season != 2020)), ("2022-2025", r3.season >= 2022)]:
	g_ = r3[m]; a8 = g_[g_.pa_pit_next >= 150]
	Hh[nm] = {"sd on-deck part (runs/season)": round(float(g_.od_debt.std()), 3), "sd expected version": round(float(g_.od_exp.std()), 3), "max": round(float(g_.od_debt.max()), 2), "min": round(float(g_.od_debt.min()), 2),
		"hitters with 150+ PA ahead of the pitcher: n, mean on-deck part, mean gift, mean expected version": [int(len(a8)), round(float(a8.od_debt.mean()), 2) if len(a8) else None, round(float(a8.gift.mean()), 2) if len(a8) else None, round(float(a8.od_exp.mean()), 2) if len(a8) else None],
		"share of all gift runs that is the on-deck part": round(float(g_.od_debt.sum() / g_.gift.sum()), 3)}
hd["od_pa"] = hd.od_debt / hd.npa.clip(lower=1); hd["resp_pa"] = (hd.gift - hd.od_debt) / hd.npa.clip(lower=1)
Hh["year-to-year r: on-deck part per PA / the rest of the gift per PA"] = [yoy(hd, "batter", "od_pa", 300, "npa"), yoy(hd, "batter", "resp_pa", 300, "npa")]
# does the rest of the gift (the 'respect' part) travel with a hitter who changes clubs between seasons? what he actually got in each season
tm = P.groupby(["season", "batter"]).batteam.agg(lambda s_: s_.mode().iloc[0]).rename("team").reset_index()
hd = hd.merge(tm, on=["season", "batter"]); a_ = hd[hd.npa >= 300]; b_ = a_.copy(); b_["season"] -= 1
mm = a_.merge(b_, on=["batter", "season"], suffixes=("", "_n")); mm = mm[~mm.season.isin([2019, 2020])]
Hh["rest of the gift per PA, year to year: stayed / changed clubs"] = [[round(corr(g_.resp_pa, g_.resp_pa_n), 3), int(len(g_))] for g_ in (mm[mm.team == mm.team_n], mm[mm.team != mm.team_n])]
if 2025 in YEARS:
	h25 = hd[hd.season == 2025].sort_values("od_debt")
	Hh["2025 on-deck part: most credit owed to the man behind (top 3) and least (bottom 3)"] = [h25.tail(3)[["batter", "ibb", "gift", "od_debt"]].round(2).to_dict("records"), h25.head(3)[["batter", "ibb", "gift", "od_debt"]].round(2).to_dict("records")]
h21 = hd[(hd.season <= 2021)].sort_values("od_debt").tail(5)
Hh["largest on-deck parts, 1998-2021"] = h21[["season", "batter", "npa", "pa_pit_next", "ibb", "gift", "od_debt"]].round(2).to_dict("records")
out["H_ondeck_share"] = Hh
print(pd.Series(Hh).to_string(), flush=True)

# ---- I. team accounting: per-stint team totals of the lab's WAR v2 with and without the walk line, against N2x, N0 and actual wins
try:
	tt_ = pd.read_parquet("poc/value-discovery/agents/outliers/scratch/teams.parquet")[["season", "team", "g", "real", "N0", "N2x", "pred"]]
	fs = pd.read_parquet("poc/value-discovery/agents/full-season/scratch/team.parquet")[["season", "team", "rpw"]]
	tt_ = tt_.merge(fs, on=["season", "team"]).merge(team[["season", "team", "player_total_change", "gift_received", "table_cost"]], on=["season", "team"], how="left").fillna(0)
	tt_["new"] = tt_.pred + tt_.player_total_change / tt_.rpw * 162 / tt_.g
	Ia = {}
	for nm, m in [("fit 1998-2014", tt_.season <= 2014), ("test 2015-2025 ex 2020", (tt_.season >= 2015) & (tt_.season != 2020))]:
		g_ = tt_[m]; Ia[nm] = {"team-seasons": int(len(g_)), "sd of the change in a team's player total (wins)": round(float((g_.new - g_.pred).std()), 3)}
		for tg in ["N2x", "N0", "real"]:
			tv = g_[tg].to_numpy() * (162 / g_.g.to_numpy() if tg == "real" else 1.0) if False else g_[tg].to_numpy()
			eo = (g_.pred - tv).to_numpy(); en = (g_.new - tv).to_numpy()
			Ia[nm][tg] = {"rmse players only, old": round(float(np.sqrt((eo ** 2).mean())), 4), "rmse players only, walk line taken out": round(float(np.sqrt((en ** 2).mean())), 4),
				"difference (new - old)": boot_stat(lambda i: np.sqrt((en[i] ** 2).mean()) - np.sqrt((eo[i] ** 2).mean()), len(g_), 1000), "r of old miss with the walk line": round(corr(eo, (g_.new - g_.pred).to_numpy()), 3)}
	out["I_team_accounting"] = Ia
	print(pd.DataFrame(Ia).to_string(), flush=True)
except Exception as ex:
	out["I_team_accounting"] = "failed: " + repr(ex); print(ex)
dump("ondeck" if len(YEARS) > 20 else "ondeck_partial", out)
