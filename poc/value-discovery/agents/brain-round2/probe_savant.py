"""Exploratory Savant pitch-level probes (2025 only) for brainstorm round 2. Run from the worktree root:
    python3 poc/value-discovery/agents/brain-round2/probe_savant.py
Read-only. Prints small tables; writes nothing. One season, exploratory: nothing here is a held-out test."""
import numpy as np
import pandas as pd

F = "poc/value-discovery/data/savant_pitch/2025.parquet"
OAA = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/savant/oaa_2025.csv"
rng = np.random.default_rng(11)
cols = ["game_pk", "game_date", "game_type", "at_bat_number", "pitch_number", "pitcher", "batter", "inning", "inning_topbot",
        "pitch_type", "release_speed", "description", "zone", "woba_value", "woba_denom", "n_thruorder_pitcher",
        "pitcher_days_since_prev_game", "batter_days_since_prev_game", "bat_speed", "fielder_2", "fielder_4", "fielder_5",
        "fielder_6", "balls", "strikes", "on_3b", "plate_z", "sz_bot", "estimated_woba_using_speedangle"]
d = pd.read_parquet(F, columns=cols)
d = d[d["game_type"] == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
print("pitches", len(d))


def boot(x, y, cl, n=300):
    """Slope of y on x, cluster bootstrap over cl."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    _, inv = np.unique(cl, return_inverse=True); k = inv.max() + 1
    nn = np.bincount(inv, minlength=k).astype(float)
    sx, sy, sxx, sxy = (np.bincount(inv, v, k) for v in (x, y, x * x, x * y))

    def sl(w):
        N = (w * nn).sum(); mx = (w * sx).sum() / N; my = (w * sy).sum() / N
        return ((w * sxy).sum() / N - mx * my) / ((w * sxx).sum() / N - mx * mx)
    b = [sl(np.bincount(rng.integers(0, k, k), minlength=k)) for _ in range(n)]
    return np.round([sl(np.ones(k)), np.percentile(b, 2.5), np.percentile(b, 97.5)], 5)


swing = d["description"].isin(["swinging_strike", "swinging_strike_blocked", "foul", "foul_tip", "hit_into_play", "foul_bunt", "missed_bunt"])
whiff = d["description"].isin(["swinging_strike", "swinging_strike_blocked"])
inzone = d["zone"].between(1, 9)
d["swing"], d["whiff"], d["inzone"] = swing, whiff, inzone
d["side"] = d["game_pk"].astype(str) + d["inning_topbot"]
d["pg"] = d["side"] + "_" + d["pitcher"].astype(str)
d["prior_pitches"] = d.groupby("pg").cumcount()
first_p = d.groupby("side")["pitcher"].transform("first")
d["is_sp"] = d["pitcher"] == first_p

# ---------- (e) information value: first time through, does it help to bat after team-mates saw more pitches?
pa = d.groupby(["game_pk", "at_bat_number"], sort=False).agg(
    pitcher=("pitcher", "first"), batter=("batter", "first"), prior=("prior_pitches", "first"), tto=("n_thruorder_pitcher", "first"),
    is_sp=("is_sp", "first"), woba=("woba_value", "last"), den=("woba_denom", "last"), v0=("release_speed", "mean"),
    sw=("swing", "sum"), wh=("whiff", "sum"), n=("swing", "size"), pg=("pg", "first")).reset_index()
pa["chase_n"] = d.assign(c=(~d["inzone"])).groupby(["game_pk", "at_bat_number"], sort=False)["c"].sum().values
pa["chase_s"] = d.assign(c=(~d["inzone"]) & d["swing"]).groupby(["game_pk", "at_bat_number"], sort=False)["c"].sum().values
pa = pa[(pa["den"] == 1)]
pa["idx"] = pa.groupby("pg").cumcount() + 1  # this pitcher's k-th batter of the game
# distinct pitch types shown before this PA
d["newtype"] = ~d.duplicated(["pg", "pitch_type"])
d["types_before"] = d.groupby("pg")["newtype"].cumsum() - d["newtype"]
pa["types_before"] = d.groupby(["game_pk", "at_bat_number"], sort=False)["types_before"].first().reindex(
    pd.MultiIndex.from_frame(pa[["game_pk", "at_bat_number"]])).values
gm = pa["woba"].mean()
pa["w_adj"] = pa["woba"] - pa.groupby("batter")["woba"].transform("mean") - pa.groupby("pitcher")["woba"].transform("mean") + gm
pa["whiff_rate"] = pa["wh"] / pa["sw"].where(pa["sw"] > 0)
pa["wr_adj"] = pa["whiff_rate"] - pa.groupby("pitcher")["whiff_rate"].transform("mean") - pa.groupby("batter")["whiff_rate"].transform("mean")
f = pa[pa["is_sp"] & (pa["tto"] == 1) & pa["idx"].between(2, 9)].copy()
print("\n== (e) starters, first time through, batters 2-9; PA", len(f))
for c in ["prior", "w_adj", "types_before", "v0", "wr_adj"]:
    f[c + "_d"] = f[c] - f.groupby("idx")[c].transform("mean")  # compare hitters at the same spot in the trip
print("wOBA per extra 10 pitches already thrown (same trip index):", boot(f["prior_d"] / 10, f["w_adj_d"], f["pitcher"]))
ff = f.dropna(subset=["wr_adj_d"])
print("whiff-per-swing per extra 10 pitches already thrown:", boot(ff["prior_d"] / 10, ff["wr_adj_d"], ff["pitcher"]))
X = np.column_stack([f["prior_d"]])
r = lambda v: v - X @ np.linalg.lstsq(X, v, rcond=None)[0]
print("wOBA per extra pitch TYPE already shown (holding pitches thrown and trip index):", boot(r(f["types_before_d"].values), r(f["w_adj_d"].values), f["pitcher"]))
print("by times through (all starters), adjusted wOBA and whiff/swing:")
print(pa[pa["is_sp"]].groupby("tto").agg(pa=("woba", "size"), w_adj=("w_adj", "mean"), whiff=("wr_adj", "mean")).round(4).head(4))

# ---------- (f) fatigue you can measure
fb = d[d["pitch_type"].isin(["FF", "SI"]) & d["release_speed"].notna()].copy()
fb["dv"] = fb["release_speed"] - fb.groupby(["pitcher", "pitch_type"])["release_speed"].transform("mean")
rp = fb[~fb["is_sp"]]
g = rp.groupby(["pitcher", "game_pk"]).agg(dv=("dv", "mean"), rest=("pitcher_days_since_prev_game", "first"), n=("dv", "size")).reset_index()
g = g[g["rest"].notna() & (g["n"] >= 3)]
g["restc"] = g["rest"].clip(upper=5)
print("\n== (f1) relievers: fastball velocity vs own season mean, by days since previous game (1 = back-to-back)")
print(g.groupby("restc").agg(apps=("dv", "size"), mph=("dv", "mean"), se=("dv", "sem")).round(3))
g["b2b"] = (g["rest"] == 1).astype(float)
print("back-to-back minus rested (mph):", boot(g["b2b"], g["dv"], g["pitcher"]))
# yesterday's workload
pc = d.groupby(["pitcher", "game_pk", "game_date"]).size().rename("np").reset_index().sort_values(["pitcher", "game_date"])
pc["prev_np"] = pc.groupby("pitcher")["np"].shift(1)
g = g.merge(pc[["pitcher", "game_pk", "prev_np"]], on=["pitcher", "game_pk"])
b = g[g["rest"] == 1]
print("back-to-back only: mph per 10 pitches thrown yesterday:", boot(b["prev_np"] / 10, b["dv"], b["pitcher"]))
# whiff and xwOBA for back-to-back relievers
rpp = d[~d["is_sp"]].copy()
rpp["b2b"] = (rpp["pitcher_days_since_prev_game"] == 1).astype(float)
sw_ = rpp[rpp["swing"]]
wh_adj = sw_["whiff"].astype(float) - sw_.groupby("pitcher")["whiff"].transform("mean")
print("back-to-back: whiff per swing vs own mean:", boot(sw_["b2b"], wh_adj, sw_["pitcher"]))

sw = d[d["bat_speed"].notna()].copy()
sw = sw[sw["bat_speed"] >= sw.groupby("batter")["bat_speed"].transform(lambda s: s.quantile(0.1))]  # drop check swings
sw["db"] = sw["bat_speed"] - sw.groupby("batter")["bat_speed"].transform("mean")
gb = sw.groupby(["batter", "game_pk", "game_date"]).agg(db=("db", "mean"), rest=("batter_days_since_prev_game", "first"), n=("db", "size")).reset_index()
gb = gb.sort_values(["batter", "game_date"])
gb["date"] = pd.to_datetime(gb["game_date"])
newrun = (gb.groupby("batter")["date"].diff().dt.days != 1)
gb["streak"] = newrun.groupby(gb["batter"]).cumsum()
gb["consec"] = gb.groupby(["batter", "streak"]).cumcount() + 1
gb["cc"] = gb["consec"].clip(upper=13)
gb["ccb"] = pd.cut(gb["consec"], [0, 1, 3, 6, 9, 12, 99])
print("\n== (f2) hitters: bat speed vs own season mean, by consecutive calendar days with a swing")
print(gb.groupby("ccb", observed=True).agg(games=("db", "size"), mph=("db", "mean"), se=("db", "sem")).round(3))
print("mph per extra consecutive day:", boot(gb["cc"], gb["db"], gb["batter"]))
# catchers specifically: consecutive days caught
cg = d.groupby(["fielder_2", "game_pk", "game_date"]).size().rename("pc").reset_index()
cg = cg[cg["pc"] >= 60].rename(columns={"fielder_2": "batter"}).sort_values(["batter", "game_date"])
cg["date"] = pd.to_datetime(cg["game_date"])
cg["streak"] = (cg.groupby("batter")["date"].diff().dt.days != 1).groupby(cg["batter"]).cumsum()
cg["caught_consec"] = cg.groupby(["batter", "streak"]).cumcount() + 1
m = gb.merge(cg[["batter", "game_pk", "caught_consec"]], on=["batter", "game_pk"])
print("catchers, games caught: bat speed by consecutive days caught")
print(m.groupby(m["caught_consec"].clip(upper=4)).agg(games=("db", "size"), mph=("db", "mean"), se=("db", "sem")).round(3))

# ---------- (g) the defender's shadow: does a pitcher fill the zone more with better infielders behind him?
o = pd.read_csv(OAA)
idc = [c for c in o.columns if "player_id" in c][0]
oc = [c for c in o.columns if c in ("outs_above_average", "oaa")][0]
oaa = o.groupby(idc)[oc].sum()
for c in ["fielder_4", "fielder_5", "fielder_6"]:
    d[c + "_o"] = d[c].map(oaa)
d["if_oaa"] = d[["fielder_4_o", "fielder_5_o", "fielder_6_o"]].sum(axis=1, min_count=3)
z = d[d["if_oaa"].notna() & d["zone"].notna()].copy()
z["z"] = z["inzone"].astype(float)
for c in ["z", "if_oaa"]:
    z[c + "_d"] = z[c] - z.groupby("pitcher")[c].transform("mean")
print("\n== (g) zone rate vs season OAA of the 2B+3B+SS behind him that pitch, within pitcher; pitches", len(z),
      "| within-pitcher SD of infield OAA", round(z["if_oaa_d"].std(), 2))
print("zone-rate points per +10 infield OAA:", boot(z["if_oaa_d"] / 10, 100 * z["z_d"], z["pitcher"]))
gbp = z[z["pitch_type"].notna()].copy()
gbp["sink"] = gbp["pitch_type"].isin(["SI", "CH", "FS"]).astype(float)
gbp["sink_d"] = gbp["sink"] - gbp.groupby("pitcher")["sink"].transform("mean")
print("ground-ball pitch share (SI/CH/FS) points per +10 infield OAA:", boot(gbp["if_oaa_d"] / 10, 100 * gbp["sink_d"], gbp["pitcher"]))

# ---------- (h) blocking trust: buried breaking balls with two strikes, runner on third or not
ts = d[(d["strikes"] == 2) & d["plate_z"].notna() & d["pitch_type"].isin(["SL", "CU", "ST", "KC", "SV", "FS", "CH", "FO"])].copy()
ts["bury"] = (ts["plate_z"] < ts["sz_bot"] - 0.5).astype(float)
ts["r3"] = ts["on_3b"].notna()
allp = d[(d["strikes"] == 2) & d["plate_z"].notna()].copy()
allp["bury"] = ((allp["plate_z"] < allp["sz_bot"] - 0.5) & allp["pitch_type"].isin(["SL", "CU", "ST", "KC", "SV", "FS", "CH", "FO"])).astype(float)
allp["r3"] = allp["on_3b"].notna().astype(float)
allp["bury_d"] = allp["bury"] - allp.groupby("pitcher")["bury"].transform("mean")
print("\n== (h) two-strike pitches buried below the zone (off-speed/breaking, 6+ in. under): rate", round(allp["bury"].mean(), 4))
print("runner on third vs not, within pitcher (points):", boot(allp["r3"], 100 * allp["bury_d"], allp["pitcher"]))
cr = allp.groupby(["fielder_2"]).agg(n=("bury_d", "size"), bury=("bury_d", "mean")).reset_index()
half = allp.assign(odd=(allp["game_pk"] % 2)).groupby(["fielder_2", "odd"])["bury_d"].agg(["mean", "size"]).unstack()
half = half[(half[("size", 0)] >= 1000) & (half[("size", 1)] >= 1000)]
print("catcher 'buried pitch called/allowed' rate above his pitchers' norm: odd/even-game r", round(np.corrcoef(half[("mean", 0)], half[("mean", 1)])[0, 1], 3), "catchers", len(half),
      "| SD across catchers (points)", round(100 * cr[cr["n"] >= 2000]["bury"].std(), 2))
