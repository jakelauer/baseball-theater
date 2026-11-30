"""Idea 4: the third-base coach line (send or hold).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/coach.py
Chances: (A) runner on second, single; (B) runner on first, double; (C) runner on third, outfield fly out with under two outs.
Outcome: scored / thrown out / held. 'Send' = scored or thrown out. Baseline = league rate for the same kind of chance.
Team-season effect = what is left after the runner's own tendency (measured in his other team-seasons) is removed.
Shrinkage constants are set on 1998-2014 by the year-to-year fit and carried to 2015-2025."""
import sys, zipfile
import numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/r3-test-choices")
from lib import *

out = {}
cols = ["season", "gid", "date", "seq", "inning", "site", "batteam", "pitteam", "batter", "single", "double", "triple", "hr", "roe", "fc", "fly", "line", "ground", "sf", "bip", "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
	"run1", "run2", "run3", "brout1", "brout2", "brout3", "brout_b", "firstf", "loc", "hittype", "runs", "rte", "s_pre", "s_post", "top_bot", "score_v", "score_h", "pa"]
d = add_re(load(cols))
of = d.firstf.isin([7, 8, 9])
A = (d.single == 1) & d.br2_pre.notna() & of
B = (d.double == 1) & d.br1_pre.notna() & of
C = (d.pa == 1) & (d.bip == 1) & d.br3_pre.notna() & (d.outs_pre < 2) & of & (d.single + d.double + d.triple + d.hr + d.roe + d.fc == 0) & (d.hittype.isin(["F", "L"])) & (d.outs_post > d.outs_pre)
ch = []
for typ, m, rc, sc, oc in [("A", A, "br2_pre", "run2", "brout2"), ("B", B, "br1_pre", "run1", "brout1"), ("C", C, "br3_pre", "run3", "brout3")]:
	g = d[m].copy(); g["typ"] = typ; g["runner"] = g[rc]; g["scored"] = g[sc].notna().astype(float); g["out"] = (g[oc] > 0).astype(float)
	ch.append(g)
c = pd.concat(ch, ignore_index=True); del d
c["send"] = ((c.scored + c.out) > 0).astype(float)
c["held"] = 1 - c.send
loc = c["loc"].fillna("").astype(str)
c["depth"] = np.where(loc.str.contains("XD"), "XD", np.where(loc.str.contains("D"), "D", np.where(loc.str.contains("S"), "S", "M")))
c["side"] = np.where(loc.str.contains("L"), "L", np.where(loc.str.contains("R"), "R", "C"))
c["era"] = np.where(c.season <= 2014, 0, 1)
c["margin"] = np.clip(np.abs(c.score_v - c.score_h), 0, 4)
cell = ["typ", "outs_pre", "firstf", "hittype", "depth", "side"]
c["hittype"] = c.hittype.fillna("U").astype(str)
out["chances"] = {t: {"n": int(len(g)), "per team-season": round(len(g) / (28 * 30), 1), "send": round(float(g.send.mean()), 3), "out per send": round(float(g.out.sum() / g.send.sum()), 4), "scored": round(float(g.scored.mean()), 3)} for t, g in c.groupby("typ")}
print(out["chances"], flush=True)
# league baselines for the same kind of chance (cell means; season drift removed by centring per season and type)
for v in ["send", "out", "dre"]:
	c["e_" + v] = c.groupby(cell)[v].transform("mean")
	c["r_" + v] = c[v] - c["e_" + v]
	c["r_" + v] -= c.groupby(["season", "typ"])["r_" + v].transform("mean")
# value of a send against a hold, and of an out against a score, in runs, per cell: for splitting value into 'how often' and 'how well'
vs = c.groupby(cell + ["send"]).dre.mean().unstack("send"); vs.columns = ["v_hold", "v_send"]
c = c.merge(vs.reset_index(), on=cell, how="left")
c["val_rate"] = c.r_send * (c.v_send - c.v_hold).fillna(0)      # runs from sending more or less often than the league in the same chances
c["val_total"] = c.r_dre                                        # runs against the league's average result for the same chance
c["team"] = c.batteam.astype(str); c["ts"] = c.season.astype(str) + c.team
c["home"] = (c.top_bot == 1)

# runner's own tendency from his OTHER team-seasons (so a team's coach cannot leak into it), shrunk
def runner_effect(df, col, k):
	tot = df.groupby("runner")[col].agg(["sum", "count"]); own = df.groupby(["runner", "ts"])[col].agg(["sum", "count"]).reset_index()
	own = own.merge(tot, on="runner", suffixes=("", "_all"))
	own["re"] = (own.sum_all - own["sum"]) / (own.count_all - own["count"] + k)
	return df[["runner", "ts"]].merge(own[["runner", "ts", "re"]], on=["runner", "ts"], how="left").re.to_numpy()

def team_table(k_run):
	c["ru_send"] = runner_effect(c, "r_send", k_run); c["ru_out"] = runner_effect(c, "r_out", k_run)
	c["x_send"] = c.r_send - c.ru_send; c["x_out"] = np.where(c.send == 1, c.r_out - c.ru_out, np.nan)
	t = c.groupby(["season", "team"]).agg(n=("send", "size"), raw_send=("r_send", "mean"), eff_send=("x_send", "mean"), eff_out=("x_out", "mean"), runner_part=("ru_send", "mean"),
		val_total=("val_total", "sum"), val_rate=("val_rate", "sum"), sends=("send", "sum"), outs=("out", "sum")).reset_index()
	return t

def pairs(t):
	b = t.copy(); b["season"] -= 1
	m = t.merge(b, on=["team", "season"], suffixes=("", "_n"))
	return m[~m.season.isin([2019, 2020])]

# choose the runner shrinkage on the fit seasons by the year-to-year correlation of the team effect (declared grid)
grid = {}
for k in (5, 15, 40):
	t = team_table(k); m = pairs(t); m = m[m.season <= 2013]
	grid[k] = round(corr(m.eff_send, m.eff_send_n), 4)
kbest = max(grid, key=grid.get)
out["runner shrinkage grid (fit seasons, year-to-year r of team send effect)"] = grid
t = team_table(kbest)
print("grid", grid, "chosen", kbest, flush=True)

# coaches: the listed third-base coach by team-season (the one with the longest listed tenure that year)
z = zipfile.ZipFile(W + "/retrosheet/biodata.zip")
co = pd.read_csv(z.open("coaches0.csv")); co = co[(co.role == "3B") & (co.year >= 1998)].copy()
co["days"] = (pd.to_datetime(co.last_g.astype("Int64").astype(str), format="%Y%m%d", errors="coerce") - pd.to_datetime(co.first_g.astype("Int64").astype(str), format="%Y%m%d", errors="coerce")).dt.days
co = co.sort_values("days", ascending=False)
ncoach = co.groupby(["year", "team"]).id.nunique().rename("n3b").reset_index()
co1 = co.drop_duplicates(["year", "team"]).rename(columns={"year": "season", "id": "coach"})[["season", "team", "coach"]].merge(ncoach.rename(columns={"year": "season"}), on=["season", "team"])
t = t.merge(co1, on=["season", "team"], how="left")
out["coach coverage"] = {"team-seasons": int(len(t)), "with a listed 3B coach": int(t.coach.notna().sum()), "with more than one listed that year": int((t.n3b > 1).sum()), "distinct coaches": int(t.coach.nunique())}
mg = pd.read_csv(zipfile.ZipFile(W + "/retrosheet/gameinfo.zip").open("gameinfo.csv"), usecols=["season", "hometeam", "site"])
t.to_parquet(f"{SCR}/coach_team.parquet")

m = pairs(t)
def rr(mm, col):
	x = mm[col].to_numpy(); y = mm[col + "_n"].to_numpy()
	return boot_stat(lambda i: corr(x[i], y[i]), len(mm), 1000) + [int(len(mm))]
T = {}
for nm, era in [("fit 1998-2014", m.season <= 2013), ("test 2015-2025", m.season >= 2015)]:
	e = m[era & m.coach.notna() & m.coach_n.notna()]
	same = e.coach == e.coach_n
	T[nm] = {}
	for col, lab in [("raw_send", "raw send rate above league"), ("eff_send", "send effect, runner removed"), ("eff_out", "outs per send, runner removed"), ("runner_part", "runner part (roster)"), ("val_total", "runs on these chances")]:
		T[nm][lab] = {"same coach": rr(e[same], col), "coach changed": rr(e[~same], col), "all": rr(m[era], col)}
e = m[m.coach.notna() & m.coach_n.notna()]; same = (e.coach == e.coach_n).to_numpy()
T["all seasons pooled"] = {}
for col, lab in [("raw_send", "raw send rate above league"), ("eff_send", "send effect, runner removed"), ("eff_out", "outs per send, runner removed"), ("val_total", "runs on these chances")]:
	x = e[col].to_numpy(); y = e[col + "_n"].to_numpy()
	T["all seasons pooled"][lab] = {"same coach": rr(e[same], col), "coach changed": rr(e[~same], col), "all": rr(e, col),
		"same minus changed": boot_stat(lambda i: corr(x[i][same[i]], y[i][same[i]]) - corr(x[i][~same[i]], y[i][~same[i]]), len(e), 1000)}
out["year_to_year"] = T
print(T["all seasons pooled"], flush=True)
print(pd.DataFrame({k: {l: (v["same coach"], v["coach changed"]) for l, v in d_.items()} for k, d_ in T.items()}).to_string(), flush=True)

# follows the coach: a coach's effect with one club against the same coach's effect with another club (all seasons with each, chance-weighted)
cc = t[t.coach.notna()].copy()
for col in ["eff_send", "eff_out"]:
	cc["w_" + col] = cc[col] * cc.n
g = cc.groupby(["coach", "team"]).agg(n=("n", "sum"), ws=("w_eff_send", "sum"), wo=("w_eff_out", "sum"), first=("season", "min"), seasons=("season", "count")).reset_index()
g["eff_send"] = g.ws / g.n; g["eff_out"] = g.wo / g.n
g = g[g.n >= 250]
j = g.merge(g, on="coach", suffixes=("", "_2")); j = j[j.first < j.first_2]
F = {"coach-club pairs": int(len(j)), "coaches": int(j.coach.nunique())}
F["r send effect, club 1 vs club 2"] = boot_stat(lambda i: corr(j.eff_send.to_numpy()[i], j.eff_send_2.to_numpy()[i]), len(j), 1000)
F["r outs per send, club 1 vs club 2"] = boot_stat(lambda i: corr(j.eff_out.to_numpy()[i], j.eff_out_2.to_numpy()[i]), len(j), 1000)
# the mirror: follows the club. Same club, a different coach before and after (multi-season blocks)
g2 = g.merge(g, on="team", suffixes=("", "_2")); g2 = g2[(g2.first < g2.first_2) & (g2.coach != g2.coach_2)]
F["club pairs with different coaches"] = int(len(g2))
F["r send effect, same club under two different coaches"] = boot_stat(lambda i: corr(g2.eff_send.to_numpy()[i], g2.eff_send_2.to_numpy()[i]), len(g2), 1000)
out["follows_the_coach"] = F
print(F, flush=True)

# park check: a club's send effect at home against on the road, same season
hh = c.groupby(["season", "team", "home"]).x_send.mean().unstack("home")
out["home vs road r of team send effect (same season)"] = round(corr(hh[True], hh[False]), 3)
rs = c.groupby(["season", "site"]).r_send.mean().rename("park").reset_index()
out["sd of park-season raw send residual"] = round(float(rs.park.std()), 4)

# movers: runners with 15+ chances for each of two clubs in adjacent seasons; change in his send residual on the change in the clubs' effects measured without him
c["x_noself"] = c.r_send
tsr = c.groupby(["season", "team", "runner"]).agg(s=("r_send", "sum"), n=("r_send", "size")).reset_index()
tst = c.groupby(["season", "team"]).agg(S=("r_send", "sum"), N=("r_send", "size")).reset_index()
tsr = tsr.merge(tst, on=["season", "team"]); tsr["team_wo"] = (tsr.S - tsr.s) / (tsr.N - tsr.n); tsr["own"] = tsr.s / tsr.n
a = tsr[tsr.n >= 15]; b = a.copy(); b["season"] -= 1
mv = a.merge(b, on=["runner", "season"], suffixes=("", "_n")); mv = mv[~mv.season.isin([2019, 2020])]
def slope(mm):
	x = (mm.team_wo_n - mm.team_wo).to_numpy(); y = (mm.own_n - mm.own).to_numpy()
	return boot_stat(lambda i: np.polyfit(x[i], y[i], 1)[0], len(mm), 1000) + [int(len(mm))]
out["movers"] = {"changed clubs: slope of his change on the clubs' difference (1 = all club, 0 = all runner)": slope(mv[mv.team != mv.team_n]),
	"stayed (placebo: the club's own year-to-year change)": slope(mv[mv.team == mv.team_n])}
print(out["movers"], flush=True)

# sprint speed (2016-2025): does a physical measure of the runner explain his send residual, and is club variance left after it?
reg = pd.read_csv(W + "/register/people.csv", usecols=["key_retro", "key_mlbam"], low_memory=False) if False else None
import glob, os
rf = [f for f in glob.glob(W + "/register/*") ]
ppl = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], low_memory=False) for f in rf if f.endswith(".csv")]).dropna()
sp = pd.concat([pd.read_csv(f"{W}/savant/sprint_{y}.csv", usecols=["player_id", "sprint_speed"]).assign(season=y) for y in range(2016, 2026)])
sp = sp.merge(ppl, left_on="player_id", right_on="key_mlbam")[["season", "key_retro", "sprint_speed"]].rename(columns={"key_retro": "runner"})
s = c[c.season >= 2016].merge(sp, on=["season", "runner"], how="inner")
s["spd"] = s.sprint_speed - s.groupby("season").sprint_speed.transform("mean")
X = np.column_stack([np.ones(len(s)), s.spd])
bsend = np.linalg.lstsq(X, s.r_send.to_numpy(), rcond=None)[0]
s["x2"] = s.r_send - X @ bsend
t2 = s.groupby(["season", "team"]).agg(e2=("x2", "mean"), n2=("x2", "size"), spd=("spd", "mean"), raw=("r_send", "mean")).reset_index()
m2 = pairs(t2.merge(co1, on=["season", "team"], how="left"))
m2 = m2[m2.season != 2020]
S = {"chances matched to sprint speed": int(len(s)), "send rate per ft/s of runner speed": round(float(bsend[1]), 4), "r of runner's send residual with speed (runner-seasons 20+ chances)": None}
rsn = s.groupby(["season", "runner"]).agg(r=("r_send", "mean"), n=("r_send", "size"), spd=("spd", "first")); rsn = rsn[rsn.n >= 20]
S["r of runner's send residual with speed (runner-seasons 20+ chances)"] = [round(corr(rsn.r, rsn.spd), 3), int(len(rsn))]
S["team raw send residual vs team mean runner speed, r"] = round(corr(t2.raw, t2.spd), 3)
S["year-to-year r of team send effect after speed, same coach"] = rr(m2[(m2.coach == m2.coach_n)].rename(columns={"e2": "v", "e2_n": "v_n"}), "v")
S["year-to-year r of team send effect after speed, coach changed"] = rr(m2[(m2.coach != m2.coach_n) & m2.coach.notna() & m2.coach_n.notna()].rename(columns={"e2": "v", "e2_n": "v_n"}), "v")
out["sprint_speed_check"] = S
print(S, flush=True)

# value: runs per team-season against the league's result on the same chances; split; and how much is repeatable
V = {}
for nm, era in [("fit 1998-2014", t.season <= 2014), ("test 2015-2025 ex 2020", (t.season >= 2015) & (t.season != 2020))]:
	g_ = t[era]
	# sampling noise expected in a team-season's send rate with no true effect: binomial
	p = c.send.mean(); noise = np.sqrt((c.r_send.var()) / g_.n.mean())
	V[nm] = {"team-seasons": int(len(g_)), "chances per team-season": round(float(g_.n.mean()), 1), "sd of runs on these chances (all causes)": round(float(g_.val_total.std()), 2),
		"sd of runs from send rate alone": round(float(g_.val_rate.std()), 2), "sd of send effect (rate)": round(float(g_.eff_send.std()), 4), "sd expected from chance alone (rate)": round(float(noise), 4),
		"outs on the bases at home per team-season": round(float(g_.outs.mean()), 1)}
out["value"] = V
# true (repeatable) spread = sqrt(covariance between adjacent seasons under the same coach); in runs via mean value of a send
def true_sd(mm, col):
	cv = np.cov(mm[col], mm[col + "_n"])[0, 1]
	return float(np.sign(cv) * np.sqrt(abs(cv)))
e = m[m.coach.notna() & (m.coach == m.coach_n)]
gain = float((c.v_send - c.v_hold).mean())
out["repeatable spread"] = {"send rate, same coach, sd (share of chances)": round(true_sd(e, "eff_send"), 4), "runs per team-season if a send is worth the league-average gain": round(true_sd(e, "eff_send") * float(t.n.mean()) * gain, 2),
	"league-average gain of a send over a hold on these chances (runs)": round(gain, 3), "runs on these chances, same coach, sd": round(true_sd(e, "val_total"), 2),
	"runs on these chances, coach changed, sd": round(true_sd(m[m.coach.notna() & m.coach_n.notna() & (m.coach != m.coach_n)], "val_total"), 2)}
print(V, out["repeatable spread"], flush=True)
# what an extra send is actually worth: runs per chance against the club's send effect (if aggressive clubs gain nothing, the slope is 0)
xx = t.eff_send.to_numpy(); yy = (t.val_total / t.n).to_numpy()
out["runs per chance gained per unit of send effect (slope; 0.40 would mean an extra send is worth the average send)"] = boot_stat(lambda i: np.polyfit(xx[i], yy[i], 1)[0], len(t), 1000)
print(out["runs per chance gained per unit of send effect (slope; 0.40 would mean an extra send is worth the average send)"])
# break-even: success rate needed for a send to pay, against the actual success rate, by type and outs
be = c[c.send == 1].groupby(["typ", "outs_pre"]).apply(lambda g: pd.Series({"n": len(g), "safe": 1 - g.out.mean(), "v_safe": g[g.out == 0].dre.mean(), "v_out": g[g.out == 1].dre.mean()}), include_groups=False)
vh = c[c.send == 0].groupby(["typ", "outs_pre"]).dre.mean().rename("v_hold")
be = be.join(vh); be["break_even"] = (be.v_hold - be.v_out) / (be.v_safe - be.v_out)
out["break_even"] = be.round(3).reset_index().to_dict("records")
print(be.round(3).to_string(), flush=True)
t25 = t[t.season == 2025].sort_values("eff_send")
out["2025 clubs, send effect (share of chances) and runs on these chances"] = {"most cautious": t25.head(3)[["team", "coach", "n", "eff_send", "val_total"]].round(3).to_dict("records"), "most aggressive": t25.tail(3)[["team", "coach", "n", "eff_send", "val_total"]].round(3).to_dict("records")}
# conservation: the largest amount a coach line could take from one runner-season if the repeatable club effect were all the coach's
c["coach_runs"] = c.groupby(["season", "team"]).x_send.transform("mean") * (c.v_send - c.v_hold).fillna(0)
rsum = c.groupby(["season", "runner"]).coach_runs.sum()
out["largest runner-season move if the whole raw club effect were the coach's (runs)"] = [round(float(rsum.min()), 2), round(float(rsum.max()), 2), "sd", round(float(rsum.std()), 3)]
dump("coach", out)
