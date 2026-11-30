"""N4: position players pitching (PPP), and blowouts as a possible context.

Run from the worktree root after build.py:
    python3 poc/value-discovery/agents/r2-familiarity/ppp.py
A PPP pitcher-season: under 60 batters faced in the season and at least 30 PAs that season while
playing a non-pitching position or DH (build.py). Run value is dre (+ = hitter).

Fix proposed (pre-declared, not tuned on 2015-2025): each PA against a PPP is judged against the
PPP baseline, the way a pitcher's own PAs at bat are judged against pitchers. The baseline is the
mean run value per PA against PPPs in 1998-2014 (fit era); its excess over a real pitcher's PA is
taken from the hitter and given back to the PPP (his debit shrinks by the same runs). Each PA is
booked once on each side with opposite signs, so the league sum is zero. Writes results/ppp_*.csv.
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fe import codes, demean, dummies, ols_pre  # noqa: E402

HERE = Path("poc/value-discovery/agents/r2-familiarity")
RES = HERE / "results"
WD = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
rng = np.random.default_rng(11)
COLS = ["season", "gid", "site", "inning", "batteam", "pitteam", "batter", "pitcher", "dre", "ppp", "score_v", "score_h", "we_pre_bat", "bat_f"]
P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=COLS)
P["margin"] = (P["score_v"] - P["score_h"]).abs()
pd.set_option("display.width", 220)

# ---------- 1. size by season
real = P[P["ppp"] == 0]
pp = P[P["ppp"] == 1]
by = pd.DataFrame({
	"ppp_bf": pp.groupby("season").size(),
	"ppp_pitchers": pp.groupby("season")["pitcher"].nunique(),
	"dre_vs_ppp": pp.groupby("season")["dre"].mean(),
	"dre_vs_real": real.groupby("season")["dre"].mean(),
	"dre_vs_real_blowout": real[real["margin"] >= 6].groupby("season")["dre"].mean(),
}).fillna(0)
by["excess_per_pa"] = by["dre_vs_ppp"] - by["dre_vs_real"]
by["runs_above_avg"] = by["excess_per_pa"] * by["ppp_bf"]
print("== PPP by season\n", by.round(4).to_string())
by.round(5).to_csv(RES / "ppp_by_season.csv")
fit = pp[pp["season"] <= 2014]
base_ppp = fit["dre"].mean()
base_real = real[real["season"] <= 2014]["dre"].mean()
EX = base_ppp - base_real
blow = real[(real["season"] <= 2014) & (real["margin"] >= 6)]["dre"].mean()
print(f"\nfit era 1998-2014: {len(fit)} PAs vs PPP, mean dre {base_ppp:+.4f}; real pitchers {base_real:+.4f}; real pitchers with margin>=6 {blow:+.4f}")
test = pp[(pp["season"] >= 2015) & (pp["season"] != 2020)]
print(f"test era 2015-2025 (no 2020): {len(test)} PAs vs PPP, mean dre {test['dre'].mean():+.4f}; real {real[(real['season'] >= 2015) & (real['season'] != 2020)]['dre'].mean():+.4f}")


def boot_mean(x, cl, n=1000):
	"""Mean with a cluster bootstrap over games."""
	x = np.asarray(x, float)
	u, inv = np.unique(cl, return_inverse=True)
	s = np.bincount(inv, x)
	c = np.bincount(inv).astype(float)
	b = []
	for _ in range(n):
		w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
		b.append((w * s).sum() / (w * c).sum())
	return x.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)


for nm, d in [("fit", fit), ("test", test)]:
	m, lo, hi = boot_mean(d["dre"], d["gid"])
	print(f"  {nm}: dre per PA vs PPP {m:+.4f} ({lo:+.4f}, {hi:+.4f})  [game bootstrap]")
# matched comparison: real pitchers in the same games' late blowout innings? use margin>=6, inning>=7 league-wide
for nm, sel in [("fit", (real["season"] <= 2014)), ("test", (real["season"] >= 2015) & (real["season"] != 2020))]:
	mm = real[sel & (real["margin"] >= 6) & (real["inning"] >= 7)]["dre"].mean()
	print(f"  {nm}: real pitchers, margin>=6, inning>=7: {mm:+.4f} per PA")

# ---------- 2. who collected it: hitter-side excess (judged against the PPP baseline)
P["adj_bat"] = np.where(P["ppp"] == 1, -EX, 0.0)  # runs taken from the hitter per PA
s25 = P[(P["season"] == 2025) & (P["ppp"] == 1)]
top = s25.groupby(["batter", "batteam"], observed=True).agg(pa_vs_ppp=("dre", "size"), runs_vs_ppp=("dre", "sum")).reset_index()
top["excess_runs"] = top["pa_vs_ppp"] * EX
top["above_ppp_baseline"] = top["runs_vs_ppp"] - top["pa_vs_ppp"] * base_ppp
print("\n== 2025 top 10 hitters by run value collected against PPPs\n", top.sort_values("runs_vs_ppp", ascending=False).head(10).round(2).to_string(index=False))
top.sort_values("runs_vs_ppp", ascending=False).head(10).round(2).to_csv(RES / "ppp_top10_2025.csv", index=False)
# spread over regular hitters (400+ PA in the season) and teams
reg = P[P["season"] >= 2015].groupby(["season", "batter"], observed=True).agg(pa=("dre", "size"), adj=("adj_bat", "sum")).reset_index()
reg = reg[reg["pa"] >= 400]
print("\nper regular hitter (400+ PA), runs removed by the fix, by season: SD / max")
print(reg.groupby("season")["adj"].agg(sd="std", most="min", mean="mean").round(2).to_string())
tb = P[P["season"] >= 2015].groupby(["season", "batteam"], observed=True)["adj_bat"].sum()
tp = P[(P["season"] >= 2015) & (P["ppp"] == 1)].groupby(["season", "pitteam"], observed=True).size() * EX
tostr = lambda x: pd.Series(x.to_numpy(), index=pd.MultiIndex.from_arrays([x.index.get_level_values(0), x.index.get_level_values(1).astype(str)], names=["season", "team"]))
tb, tp = tostr(tb), tostr(tp)
team = pd.DataFrame({"bat": tb, "pit": tp.reindex(tb.index).fillna(0)})
team["net_runs"] = team["bat"] + team["pit"]
print("\nper team-season, net runs moved by the fix (batting loss + PPP gain): SD by season")
print(team.groupby("season")["net_runs"].agg(["std", "min", "max"]).round(2).to_string())

# ---------- 3. pitcher-side baselines and replacement level
lg_all = P.groupby("season")["dre"].mean()
lg_real = real.groupby("season")["dre"].mean()
shift = (lg_real - lg_all)
print("\nleague mean run value per PA: all PAs vs excluding PPP; runs per 700 BF for an average pitcher")
print(pd.DataFrame({"all": lg_all, "real_only": lg_real, "runs_per_700bf": 700 * shift}).loc[2015:].round(5).to_string())
ps = pd.read_parquet(WD / "player_season.parquet", columns=["season", "team", "player", "bf", "outs", "rp_outs", "sp_outs", "rep_pit", "war_pit_seq", "pit_seq", "war_seq", "war_pos_seq", "pa"])
pppkeys = pp[["season", "pitcher"]].drop_duplicates().astype({"pitcher": str}).rename(columns={"pitcher": "player"})
pk = ps.merge(pppkeys, on=["season", "player"])
rep = pk.groupby("season")[["bf", "outs", "rep_pit", "war_pit_seq", "pit_seq"]].sum()
print("\nPPP pitcher-seasons in the prior study's tables: outs, replacement wins handed to them, their pitching WAR")
print(rep.loc[2015:].round(2).to_string())
rep.round(3).to_csv(RES / "ppp_replacement.csv")

# ---------- 4. team totals per stint against expected and actual wins, 2015-2025 without 2020
tt = pd.read_parquet(WD / "team_targets.parquet")
tg = tt.groupby("season")[["rs", "g"]].sum()
rpg = 2 * tg["rs"] / tg["g"]
rpw = 2 * rpg / rpg ** 0.287
war = ps.groupby(["season", "team"])["war_seq"].sum()
X = tt.set_index(["season", "team"]).join(war.rename("war")).join(team)
X = X[(X.index.get_level_values(0) >= 2015) & (X.index.get_level_values(0) != 2020)].copy()
X[["bat", "pit", "net_runs"]] = X[["bat", "pit", "net_runs"]].fillna(0)
X["rpw"] = rpw.reindex(X.index.get_level_values(0)).to_numpy()
lgw = X.groupby(level=0)["war"].transform("mean")
X["wins_sys"] = X["g"] / 2 - lgw + X["war"]  # replacement-level total recentred to .500 per season (shape-only comparison)
X["wins_fix"] = X["wins_sys"] + X["net_runs"] / X["rpw"]
# Pythagorean check with PPP excess stripped from runs scored and allowed
ex_bat = -X["bat"]  # runs above a real-pitcher PA that this team scored off PPPs
ex_pit = X["pit"]  # runs its own PPPs allowed above a real pitcher
x_exp = rpg.reindex(X.index.get_level_values(0)).to_numpy() ** 0.287
pyth = lambda rs, ra: X["g"] * rs ** x_exp / (rs ** x_exp + ra ** x_exp)
X["pyth_raw"] = pyth(X["rs"], X["ra"])
X["pyth_strip"] = pyth(X["rs"] - ex_bat, X["ra"] - ex_pit)


def rmse_ci(a, b, y, n=2000):
	"""RMSE of a and b against y, and the bootstrap interval of RMSE(b) - RMSE(a) over team-seasons."""
	a, b, y = (np.asarray(v, float) for v in (a, b, y))
	ra, rb = np.sqrt(np.mean((a - y) ** 2)), np.sqrt(np.mean((b - y) ** 2))
	d = []
	for _ in range(n):
		i = rng.integers(0, len(y), len(y))
		d.append(np.sqrt(np.mean((b[i] - y[i]) ** 2)) - np.sqrt(np.mean((a[i] - y[i]) ** 2)))
	return ra, rb, np.percentile(d, 2.5), np.percentile(d, 97.5)


print("\n== team totals per stint, 2015-2025 without 2020, n =", len(X))
out = []
for tgt in ["w_bsr", "w_pyth", "w_third", "w"]:
	ra, rb, lo, hi = rmse_ci(X["wins_sys"], X["wins_fix"], X[tgt])
	out.append(dict(test="WAR seq total, before vs after PPP fix", target=tgt, rmse_before=ra, rmse_after=rb, diff_lo=lo, diff_hi=hi))
ra, rb, lo, hi = rmse_ci(X["pyth_raw"], X["pyth_strip"], X["w"])
out.append(dict(test="PythagenPat on runs, raw vs PPP excess stripped", target="w", rmse_before=ra, rmse_after=rb, diff_lo=lo, diff_hi=hi))
O = pd.DataFrame(out)
print(O.round(4).to_string(index=False))
O.round(5).to_csv(RES / "ppp_team.csv", index=False)
print("SD of the team change in wins:", round(float((X["net_runs"] / X["rpw"]).std()), 3), "max abs", round(float((X["net_runs"] / X["rpw"]).abs().max()), 3))

# ---------- 5. blowouts as a context: hitter run value by score margin, within batter and pitcher
rows = []
for per, sel in [("1998-2014", (P["season"] <= 2014)), ("2015-2025", (P["season"] >= 2015) & (P["season"] != 2020))]:
	d = P[sel & (P["ppp"] == 0)].reset_index(drop=True)
	mb = np.select([d["margin"] <= 2, d["margin"] <= 5, d["margin"] <= 8], [0, 1, 2], 3)
	M, mn = dummies(mb, [1, 2, 3], "margin")
	I, inn = dummies(np.minimum(d["inning"].to_numpy(), 10), [2, 3, 4, 5, 6, 7, 8, 9, 10], "inn")
	gb = ((d["we_pre_bat"] < 0.03) | (d["we_pre_bat"] > 0.97)).to_numpy(float)
	cl = codes(d["pitcher"].cat.codes, d["season"])
	fes = [cl, codes(d["batter"].cat.codes, d["season"]), codes(d["site"].cat.codes, d["season"])]
	names = ["dre"] + mn + ["garbage_we"] + inn
	Z = demean(np.column_stack([d["dre"].to_numpy(float), M, gb, I]), fes)
	r, _ = ols_pre(Z[:, 0], np.column_stack([Z[:, 1:4], Z[:, 5:]]), cl, mn + inn)
	r2, _ = ols_pre(Z[:, 0], Z[:, 4:], cl, ["garbage_we"] + inn)
	share6 = float((d["margin"] >= 6).mean())
	for k in mn:
		b, s = r[k]
		rows.append(dict(period=per, term=k, beta=b, lo=b - 1.96 * s, hi=b + 1.96 * s))
	b, s = r2["garbage_we"]
	rows.append(dict(period=per, term="win prob <3% or >97%", beta=b, lo=b - 1.96 * s, hi=b + 1.96 * s))
	print(f"\n{per}: share of PAs with margin >= 6: {share6:.3f}; share win prob extreme {gb.mean():.3f}")
	del Z, d
B = pd.DataFrame(rows)
print("== hitter run value per PA by margin (base: margin 0-2), batter-season, pitcher-season, park-season FE, inning dummies")
print(B.round(5).to_string(index=False))
B.round(5).to_csv(RES / "blowout_models.csv", index=False)
