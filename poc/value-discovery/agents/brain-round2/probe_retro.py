"""Exploratory Retrosheet probes for brainstorm round 2. Run from the worktree root:
    python3 poc/value-discovery/agents/brain-round2/probe_retro.py
Read-only on $WARDATA/events. Prints small tables; writes nothing. Exploratory only: no
held-out discipline is claimed (seasons used are stated per probe)."""
import numpy as np
import pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events"
COLS = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f",
        "pa", "dre", "we_pre_bat", "runs", "score_v", "score_h", "pithand", "bathand"]
rng = np.random.default_rng(7)


def boot_slope(x, y, cl, n=300):
    """Slope of y on x with a cluster bootstrap (cl = cluster codes). Returns slope, lo, hi."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    codes, inv = np.unique(cl, return_inverse=True)
    k = len(codes)
    sx = np.bincount(inv, x, k); sy = np.bincount(inv, y, k); sxx = np.bincount(inv, x * x, k)
    sxy = np.bincount(inv, x * y, k); nn = np.bincount(inv, minlength=k).astype(float)

    def sl(w):
        N = (w * nn).sum(); mx = (w * sx).sum() / N; my = (w * sy).sum() / N
        return ((w * sxy).sum() / N - mx * my) / ((w * sxx).sum() / N - mx * mx)
    b = [sl(np.bincount(rng.integers(0, k, k), minlength=k)) for _ in range(n)]
    return sl(np.ones(k)), np.percentile(b, 2.5), np.percentile(b, 97.5)


def load(y):
    d = pd.read_parquet(f"{W}/{y}.parquet", columns=COLS)
    d["tb"] = (d["top_bot"].astype(str).isin(["1", "b", "B", "bot"])).astype(int) if d["top_bot"].dtype == object else d["top_bot"].astype(int)
    return d


garb, sit, tax, look = [], [], [], []
for y in range(1998, 2026):
    if y == 2020:
        continue
    d = load(y)
    pa = d[d["pa"] == 1]
    # ---- (b) position players pitching, garbage time, margin shape
    npos = pa[pa["bat_f"] != 1].groupby("batter").size()
    bf = pa.groupby("pitcher").size()
    pos_p = [p for p in bf.index if bf[p] < 60 and npos.get(p, 0) >= 30]
    ppp = pa[pa["pitcher"].isin(pos_p)]
    g = d.groupby("gid").agg(v=("score_v", "max"), h=("score_h", "max"))  # pre-play scores: close enough for shape
    fin = d.groupby("gid").tail(1)
    m = (fin["score_v"] - fin["score_h"]).abs()
    lop = (pa["we_pre_bat"] < 0.03) | (pa["we_pre_bat"] > 0.97)
    garb.append(dict(season=y, pos_bf=len(ppp), pos_dre_per_pa=ppp["dre"].mean() if len(ppp) else np.nan,
                     pos_runs=ppp["dre"].sum(), garbage_pa_share=lop.mean(),
                     garbage_run_share=pa.loc[lop, "runs"].sum() / pa["runs"].sum(),
                     blow5=(m >= 5).mean(), close1=(m <= 1).mean()))
    if y < 2010 or y > 2019:
        continue
    # ---- half-inning table
    d["hi"] = d["gid"].astype(str) + "_" + d["inning"].astype(str) + "_" + d["tb"].astype(str)
    hp = pa.assign(hi=d.loc[pa.index, "hi"]).groupby(["gid", "inning", "tb", "hi", "batteam", "pitteam"], sort=False).agg(
        npa=("pa", "sum"), dre=("dre", "sum"), p_first=("pitcher", "first"), p_last=("pitcher", "last")).reset_index()
    # ---- (a) the long sit: pitcher's half-inning after his own team's long turn at bat
    hp["seq"] = hp["inning"] * 2 + hp["tb"]
    hp = hp.sort_values(["gid", "seq"])
    prev_off = hp[["gid", "seq", "npa", "batteam"]].rename(columns={"npa": "sit_pa", "batteam": "sit_team"})
    prev_off["seq"] += 1  # the half-inning right after
    x = hp.merge(prev_off, on=["gid", "seq"])
    x = x[x["sit_team"] == x["pitteam"]]
    prev_def = hp[["gid", "seq", "p_last", "npa"]].rename(columns={"p_last": "p_prev", "npa": "prev_def_pa"})
    prev_def["seq"] += 2
    x = x.merge(prev_def, on=["gid", "seq"])
    x = x[(x["p_prev"] == x["p_first"]) & x["inning"].between(2, 6)]
    tot = hp.groupby(["gid", "batteam"])["npa"].sum().rename("team_pa").reset_index().rename(columns={"batteam": "sit_team"})
    ninn = hp.groupby(["gid", "batteam"])["npa"].size().rename("team_inn").reset_index().rename(columns={"batteam": "sit_team"})
    x = x.merge(tot, on=["gid", "sit_team"]).merge(ninn, on=["gid", "sit_team"])
    x["other_pa_rate"] = (x["team_pa"] - x["sit_pa"]) / (x["team_inn"] - 1).clip(lower=1)
    x["season"] = y
    sit.append(x[["season", "gid", "p_first", "inning", "npa", "dre", "sit_pa", "other_pa_rate", "prev_def_pa"]])
    # ---- (c) lineup tax: quality of the hitters a starter actually faced vs that club's season average
    brate = pa.groupby("batter")["dre"].agg(["sum", "size"])
    brate["r"] = brate["sum"] / (brate["size"] + 100)  # light ballast so cup-of-coffee hitters do not dominate
    trate = pa.assign(r=pa["batter"].map(brate["r"])).groupby("batteam")["r"].mean()
    first_p = pa.groupby(["gid", "pitteam"], sort=False)["pitcher"].first().rename("sp").reset_index()
    s = pa.merge(first_p, on=["gid", "pitteam"])
    s = s[s["pitcher"] == s["sp"]]
    s = s.assign(q=s["batter"].map(brate["r"]) - s["batteam"].map(trate))
    t = s.groupby("pitcher").agg(bf=("pa", "size"), q=("q", "mean"), own=("dre", "mean"), hand=("pithand", "first")).reset_index()
    t["season"] = y
    tax.append(t[t["bf"] >= 400])
    # ---- (d) nth look across the season: a starter's k-th start against the same club
    gs = s.groupby(["gid", "pitcher", "batteam"], sort=False).agg(bf=("pa", "size"), dre=("dre", "sum")).reset_index()
    gs["k"] = gs.groupby(["pitcher", "batteam"]).cumcount() + 1
    gs["season"] = y
    look.append(gs)

G = pd.DataFrame(garb)
pd.set_option("display.width", 200)
print("== (b) position players pitching / garbage time / margin shape, by season")
print(G.round(4).to_string(index=False))
era = lambda s: np.where(s <= 2014, "1998-2014", "2015-2025")
print(G.groupby(era(G["season"]))[["pos_bf", "pos_runs", "garbage_pa_share", "garbage_run_share", "blow5", "close1"]].mean().round(4))

S = pd.concat(sit)
S["ps"] = S["p_first"].astype(str) + S["season"].astype(str)
S["rate"] = S["dre"] / S["npa"]
print("\n== (a) the long sit, starters' innings 2-6, 2010-2019; n half-innings", len(S))
S["bin"] = pd.cut(S["sit_pa"], [0, 3, 4, 5, 6, 8, 30])
print(S.groupby("bin", observed=True).agg(n=("dre", "size"), runs_next_half=("dre", "mean")).round(4))
for c in ["dre", "sit_pa", "other_pa_rate", "prev_def_pa"]:
    S[c + "_d"] = S[c] - S.groupby("ps")[c].transform("mean")
# partial out the game's run environment (own team's other innings) and the pitcher's previous inning length
X = np.column_stack([S["other_pa_rate_d"], S["prev_def_pa_d"]])
res = lambda v: v - X @ np.linalg.lstsq(X, v, rcond=None)[0]
print("slope, runs allowed in next half-inning per extra teammate PA in the sit (pitcher-season demeaned, env controlled):",
      np.round(boot_slope(res(S["sit_pa_d"].values), res(S["dre_d"].values), S["ps"].values), 4))
print("same, raw (no controls):", np.round(boot_slope(S["sit_pa"].values, S["dre"].values, S["ps"].values), 4))

T = pd.concat(tax)
print("\n== (c) lineup tax, starter-seasons with 400+ BF as starter, 2010-2019; n", len(T))
print("SD of lineup-faced quality minus club average, runs per 800 BF:", round(T["q"].std() * 800, 2),
      "| LHP mean", round(T.loc[T["hand"] == "L", "q"].mean() * 800, 2), "RHP mean", round(T.loc[T["hand"] == "R", "q"].mean() * 800, 2))
print("corr with starter's own runs allowed per PA:", round(np.corrcoef(T["q"], T["own"])[0, 1], 3),
      "| slope (lineup quality per run/PA of pitcher quality):", np.round(boot_slope(T["own"].values, T["q"].values, T["pitcher"].values), 4))
T = T.sort_values(["pitcher", "season"])
T["q_next"] = T.groupby("pitcher")["q"].shift(-1)
T["s_next"] = T.groupby("pitcher")["season"].shift(-1)
tt = T[T["s_next"] == T["season"] + 1]
print("year-to-year r of the lineup tax:", round(np.corrcoef(tt["q"], tt["q_next"])[0, 1], 3), "n", len(tt))
print("top/bottom tenth of starters by own quality: lineup tax runs/800 BF:",
      round(T[T["own"] <= T["own"].quantile(0.1)]["q"].mean() * 800, 2), round(T[T["own"] >= T["own"].quantile(0.9)]["q"].mean() * 800, 2))

L = pd.concat(look)
L["ps"] = L["pitcher"].astype(str) + L["season"].astype(str)
L["ts"] = L["batteam"].astype(str) + L["season"].astype(str)
L["rate"] = L["dre"] / L["bf"]
pm = L.groupby("ps").apply(lambda g: g["dre"].sum() / g["bf"].sum(), include_groups=False).rename("pm")
tm = L.groupby("ts").apply(lambda g: g["dre"].sum() / g["bf"].sum(), include_groups=False).rename("tm")
L = L.join(pm, on="ps").join(tm, on="ts")
L["adj"] = L["rate"] - L["pm"] - L["tm"] + L["dre"].sum() / L["bf"].sum()
L["kk"] = L["k"].clip(upper=4)
print("\n== (d) nth start against the same club in a season, 2010-2019 (runs allowed per 25 BF, pitcher-season and club-season adjusted)")
print(L.groupby("kk").apply(lambda g: pd.Series({"starts": len(g), "runs_per_25bf": 25 * np.average(g["adj"], weights=g["bf"])}), include_groups=False).round(3))
L["k2"] = (L["kk"] >= 2).astype(float)
print("slope 2nd+ look vs 1st (runs per BF):", np.round(boot_slope(L["k2"].values, L["adj"].values, L["ps"].values), 5))
