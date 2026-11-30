"""N1/N2 applied: a conserving look-neutral adjustment, sized and tested on held-out seasons.

Run from the worktree root after look.py:
    python3 poc/value-discovery/agents/r2-familiarity/adjust_look.py
The look penalty b(k) per PA (k = the starter's k-th start against this club this season) is
taken from look.py's 1998-2014 fit (model A1) and frozen. For every PA a starter throws:
    c = b(k) - (league mean of b over all starters' PAs that season)
The pitcher is credited +c runs (the context cost him c), the batter -c (it handed him c).
Each PA's two bookings cancel, so the league sums to zero; centring makes the average starter's
look mix neutral, like a park factor of 1. Nothing is taken from a team-mate.
Held-out check: the 2015-2025 within-pitcher slope on repeat looks, with the hitter's credit
before (dre) and after (dre - c). Writes results/adjust_*.csv.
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
rng = np.random.default_rng(5)
M = pd.read_csv(RES / "look_models_1998-2014.csv")
a1 = M[(M["model"].str.startswith("A1 look")) & (M["period"] == "1998-2014") & M["term"].str.startswith("look=")]
b = {1: 0.0, **{int(t.split("=")[1]): v for t, v in zip(a1["term"], a1["beta"])}}
print("frozen look penalties (runs per PA, fit 1998-2014):", {k: round(v, 5) for k, v in b.items()})

COLS = ["season", "gid", "site", "batteam", "pitteam", "batter", "pitcher", "dre", "month", "sp", "tto", "look", "start_no", "days_rest", "home_bat", "ppp"]
P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=COLS, filters=[("sp", "==", 1)])
P = P[P["ppp"] == 0].reset_index(drop=True)
P["lk"] = P["look"].clip(upper=4).astype(int)
P["braw"] = P["lk"].map(b)
P["c"] = P["braw"] - P.groupby("season")["braw"].transform("mean")
P["rep"] = (P["look"] >= 2).astype(float)

# ---- exposure: repeat-look share and runs per starter-season
st = P.groupby(["season", "pitcher", "pitteam"], observed=True).agg(bf=("dre", "size"), rep=("rep", "mean"), c=("c", "sum"), starts=("gid", "nunique")).reset_index()
st = st[st["starts"] >= 15]
era = np.select([st["season"] <= 2022], ["1998-2022"], "2023-2025")
print("\nrepeat-look share of starters' BF, and runs of context per starter-season (15+ starts):")
E = st.assign(era=era).groupby("era").agg(n=("c", "size"), rep_share=("rep", "mean"), rep_sd=("rep", "std"), runs_sd=("c", "std"), runs_min=("c", "min"), runs_max=("c", "max"))
print(E.round(3).to_string())
E.round(4).to_csv(RES / "adjust_exposure.csv")
yr = st.groupby("season").agg(rep_share=("rep", "mean"), runs_sd=("c", "std"))
print(yr.round(3).T.to_string())
# split-half reliability of exposure is not needed: it is a schedule fact, not a skill.

# ---- held-out slope before / after (2015-2025, no 2020), model A1b's design
d = P[(P["season"] >= 2015) & (P["season"] != 2020)].reset_index(drop=True)
for c in ["pitcher", "batteam", "site"]:
	d[c + "_i"] = d[c].cat.codes
snb = np.minimum((d["start_no"] - 1) // 5, 5).to_numpy()
dr = d["days_rest"]
drb = np.select([dr.isna(), dr <= 4, dr == 5], [0, 1, 2], 3)
cols = [d["dre"].to_numpy(float), (d["dre"] - d["c"]).to_numpy(float), d["rep"].to_numpy(float)]
names = []
for v, lev, pre in [(d["month"].to_numpy(), [5, 6, 7, 8, 9], "m"), (snb, [1, 2, 3, 4, 5], "s"), (drb, [0, 2, 3], "r"), (d["tto"].clip(upper=3).to_numpy(), [1, 2, 3], "t")]:
	Mx, nm = dummies(v, lev, pre)
	cols.append(Mx)
	names += nm
cols.append(d["home_bat"].to_numpy(float))
cl = codes(d["pitcher_i"], d["season"])
Z = demean(np.column_stack(cols), [cl, codes(d["batteam_i"], d["season"]), codes(d["site_i"], d["season"])])
out = []
for j, lab in [(0, "before (dre)"), (1, "after (dre - c)")]:
	r, _ = ols_pre(Z[:, j], Z[:, 2:], cl, ["rep"] + names + ["home"])
	be, se = r["rep"]
	out.append(dict(credit=lab, slope_rep=be, lo=be - 1.96 * se, hi=be + 1.96 * se))
	print(f"held-out 2015-2025 slope on repeat look, hitter credit {lab}: {be:+.5f} ({be - 1.96 * se:+.5f}, {be + 1.96 * se:+.5f})")
pd.DataFrame(out).to_csv(RES / "adjust_heldout.csv", index=False)
del Z, d

# ---- team totals per stint against targets, 2015-2025 without 2020
tt = pd.read_parquet(WD / "team_targets.parquet")
tg = tt.groupby("season")[["rs", "g"]].sum()
rpg = 2 * tg["rs"] / tg["g"]
rpw = 2 * rpg / rpg ** 0.287
pit_c = P.groupby(["season", "pitteam"], observed=True)["c"].sum()
bat_c = -P.groupby(["season", "batteam"], observed=True)["c"].sum()
tostr = lambda x: pd.Series(x.to_numpy(), index=pd.MultiIndex.from_arrays([x.index.get_level_values(0), x.index.get_level_values(1).astype(str)], names=["season", "team"]))
net = (tostr(pit_c) + tostr(bat_c)).rename("net")
ps = pd.read_parquet(WD / "player_season.parquet", columns=["season", "team", "player", "war_seq", "war_pit_seq", "war_pos_seq", "pa", "bf", "sp_outs"])
X = tt.set_index(["season", "team"]).join(ps.groupby(["season", "team"])["war_seq"].sum().rename("war")).join(net)
X = X[(X.index.get_level_values(0) >= 2015) & (X.index.get_level_values(0) != 2020)].copy()
X["rpw"] = rpw.reindex(X.index.get_level_values(0)).to_numpy()
X["dw"] = X["net"].fillna(0) / X["rpw"]
X["wins_sys"] = X["g"] / 2 - X.groupby(level=0)["war"].transform("mean") + X["war"]
X["wins_fix"] = X["wins_sys"] + X["dw"]
print("\nteam-season change in wins from the adjustment: SD", round(float(X["dw"].std()), 3), "max abs", round(float(X["dw"].abs().max()), 3))
rows = []
for tgt in ["w_bsr", "w_pyth", "w_third", "w"]:
	y = X[tgt].to_numpy()
	a, f = X["wins_sys"].to_numpy(), X["wins_fix"].to_numpy()
	ra, rb = np.sqrt(np.mean((a - y) ** 2)), np.sqrt(np.mean((f - y) ** 2))
	dd = []
	for _ in range(2000):
		i = rng.integers(0, len(y), len(y))
		dd.append(np.sqrt(np.mean((f[i] - y[i]) ** 2)) - np.sqrt(np.mean((a[i] - y[i]) ** 2)))
	rows.append(dict(target=tgt, rmse_before=ra, rmse_after=rb, diff_lo=np.percentile(dd, 2.5), diff_hi=np.percentile(dd, 97.5)))
T = pd.DataFrame(rows)
print(T.round(4).to_string(index=False))
T.round(5).to_csv(RES / "adjust_team.csv", index=False)

# ---- 2025 leaders, our own values (player-season, stints summed for the leaderboard only)
p25 = P[P["season"] == 2025]
pc = p25.groupby("pitcher", observed=True)["c"].sum()
bc = -p25.groupby("batter", observed=True)["c"].sum()
pc.index, bc.index = pc.index.astype(str), bc.index.astype(str)
L = ps[ps["season"] == 2025].groupby("player")[["war_pit_seq", "war_pos_seq", "war_seq"]].sum()
L["d_pit"] = pc.reindex(L.index).fillna(0) / rpw[2025]
L["d_bat"] = bc.reindex(L.index).fillna(0) / rpw[2025]
L["war_adj"] = L["war_seq"] + L["d_pit"] + L["d_bat"]
L["rank_before"] = L["war_seq"].rank(ascending=False, method="min")
L["rank_after"] = L["war_adj"].rank(ascending=False, method="min")
top = L.sort_values("war_adj", ascending=False).head(10)
print("\n2025 top 10 by our sequencing-neutral WAR, after the look adjustment\n", top.round(2).to_string())
top.round(3).to_csv(RES / "adjust_leaders_2025.csv")
sp = L[L["war_pit_seq"] != 0].copy()
sp["rb"] = (sp["war_pit_seq"]).rank(ascending=False, method="min")
sp["ra"] = (sp["war_pit_seq"] + sp["d_pit"]).rank(ascending=False, method="min")
t10 = sp.sort_values("ra").head(10)
print("\n2025 top 10 pitchers by pitching WAR after the adjustment\n", t10[["war_pit_seq", "d_pit", "rb", "ra"]].round(2).to_string())
t10[["war_pit_seq", "d_pit", "rb", "ra"]].round(3).to_csv(RES / "adjust_pitchers_2025.csv")
print("largest absolute player changes, 2025 (wins):", L[["d_pit", "d_bat"]].sum(axis=1).abs().sort_values().tail(5).round(3).to_dict())
