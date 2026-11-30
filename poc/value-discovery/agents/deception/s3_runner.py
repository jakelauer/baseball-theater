"""Test 3 (H13): does the runner on first change what the pitcher throws, and does the batter gain? Runner on 1B only (2B, 3B empty)."""
import sys, zipfile, glob; sys.path.insert(0, "poc/value-discovery/agents/deception")
from common import *
import json
d = load(2025); X = design(d)
# ---- runner traits: (1) 2025 sprint speed; (2) steal-attempt rate from 2024 Retrosheet (prior season, so not the same pitches)
sp = pd.read_csv(f"{WARDATA}/savant/sprint_2025.csv", encoding="utf-8-sig").set_index("player_id").sprint_speed
rz = pd.read_csv(zipfile.ZipFile(f"{WARDATA}/retrosheet/2024plays.zip").open("2024plays.csv"), usecols=["br1_pre", "br2_pre", "sb2", "cs2"], low_memory=False)
rz = rz[rz.br1_pre.notna() & rz.br2_pre.isna()]
att = rz.groupby("br1_pre").agg(att=("sb2", "sum"), cs=("cs2", "sum"), n=("sb2", "size")); att["rate"] = (att.att + att.cs) / att.n * 100
reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], low_memory=False) for f in sorted(glob.glob(f"{WARDATA}/register/people-*.csv"))]).dropna()
reg["key_mlbam"] = reg.key_mlbam.astype(int); retro2m = reg.drop_duplicates("key_retro").set_index("key_retro").key_mlbam
att["mlbam"] = att.index.map(retro2m); att = att.dropna(subset=["mlbam"]); att = att[att.n >= 60].set_index(att[att.n >= 60].mlbam.astype(int))
# ---- sample
d["nb1"] = d.on_1b.notna() & d.on_2b.isna() & d.on_3b.isna()
g = d.groupby(["game_pk", "at_bat_number"])
d["next_on1"] = g.on_1b.shift(-1); d["next_on2"] = g.on_2b.shift(-1); d["terminal"] = d.events.notna()
d["stable"] = d.terminal | ((d.next_on1 == d.on_1b) & d.next_on2.isna())          # next pitch of the PA sees the same lone runner
d["fb"] = d.pt.isin(["FF", "SI", "FC"]).astype(float); d["ff"] = (d.pt == "FF").astype(float)
d["in_zone"] = ((d.plate_x.abs() < 0.83) & (d.plate_z > d.sz_bot) & (d.plate_z < d.sz_top)).astype(float)
d["cnt"] = (d.balls * 3 + d.strikes).astype(int)
d["rv_bat"] = -d.rv * 100                          # batter-side run value per 100 pitches
r = d[d.nb1].copy(); r["rspeed"] = r.on_1b.map(sp); r["rate"] = r.on_1b.map(att.rate)
print("pitches with lone runner on first:", len(r), "with sprint speed:", r.rspeed.notna().sum(), "with 2024 attempt rate:", r.rate.notna().sum(), flush=True)
FAST, SLOW = 28.5, 26.5
r["fast"] = (r.rspeed >= FAST).astype(float); r["slow"] = (r.rspeed <= SLOW).astype(float)
ra = r.rate.dropna(); qh, ql = ra.quantile(.8), ra.quantile(.4)     # elite stealer = top fifth by attempt rate; comparison = bottom 40 %
r["thief"] = (r.rate >= qh).astype(float); r["nothief"] = (r.rate <= ql).astype(float)
def twoway(Z, a, b, iters=10):
    Z = Z.copy()
    for _ in range(iters):
        Z = Z - Z.groupby(a).transform("mean"); 
        if b is not None: Z = Z - Z.groupby(b).transform("mean")
    return Z
cd = pd.get_dummies(r.cnt, prefix="c", dtype=float).iloc[:, 1:]; od = pd.get_dummies(r.outs_when_up, prefix="o", dtype=float).iloc[:, 1:]
r = pd.concat([r, cd, od], axis=1); ctrl = list(cd.columns) + list(od.columns) + ["hand_same"]; r["hand_same"] = r.hand_same.astype(float)
# cell-mean value of each pitch type in its count (league, lone runner on 1st) -> the "mix" part of the batter's value
r["cellv"] = r.groupby(["pt", "cnt"]).rv_bat.transform("mean")
out = {}; nv = 0
def effect(name, df, treat, ycols, fe_batter=True, B=300, minp=100):
    """Within-pitcher (and optionally within-batter) effect of `treat` (1 = fast/thief, 0 = comparison) with count/outs/handedness controls."""
    global nv; nv += 1
    df = df[df[treat].notna()].copy(); cnt = df.groupby("pitcher").size(); df = df[df.pitcher.isin(cnt[cnt >= minp].index)]
    cols = [treat] + ctrl + ycols
    Z = twoway(df[cols].astype(float), df.pitcher.values, df.batter.values if fe_batter else None)
    Z["pitcher"] = df.pitcher.values
    res = {}
    for y in ycols:
        e, lo, hi, n, ng = within_ols(Z, y, [treat] + ctrl, B=B, min_n=1, demean=False)
        res[y] = dict(coef=float(e[0]), lo=float(lo[0]), hi=float(hi[0]))
    mean_ctl = {y: float(df.loc[df[treat] <= 0, y].mean()) for y in ycols}
    res["_n_treat"] = int((df[treat] > 0).sum()); res["_n_comp"] = int((df[treat] <= 0).sum()); res["_n_rows"] = int(len(df)); res["_pitchers"] = int(ng); res["_comparison_means"] = mean_ctl
    out[name] = res; print(name, {k: (round(v["coef"], 4), round(v["lo"], 4), round(v["hi"], 4)) for k, v in res.items() if k[0] != "_"}, res["_n_treat"], res["_n_comp"], flush=True)
spd = r[(r.fast == 1) | (r.slow == 1)]
for tag, df, tr in [("sprint_fast_vs_slow", spd, "fast"), ("attempt_rate_top_vs_bottom", r[(r.thief == 1) | (r.nothief == 1)], "thief")]:
    # pitcher behaviour: all pitches
    effect(f"{tag}|behaviour", df, tr, ["fb", "ff", "in_zone", "release_speed", "plate_z"])
    # a cleaner copy of behaviour: first pitch of PA only (no pitch-to-pitch dependence)
    effect(f"{tag}|behaviour_first_pitch_only", df[df.pitch_number == 1], tr, ["fb", "ff", "in_zone", "release_speed"], minp=30)
    # batter side: per-100-pitch run value (batter's view), stable-runner, non-terminal pitches only (steals, pickoffs, WPs removed) and terminal pitches
    effect(f"{tag}|batter_value_nonterminal", df[df.stable & ~df.terminal], tr, ["rv_bat", "cellv"])
    effect(f"{tag}|batter_value_terminal_pitch", df[df.terminal], tr, ["rv_bat", "cellv"], minp=30)
    effect(f"{tag}|batter_wOBA_on_PA_end", df[df.terminal & (df.woba_denom == 1)].assign(woba100=lambda x: x.woba_value * 100), tr, ["woba100"], minp=20)
# continuous speed (all lone runners with a sprint speed): fb share per +1 ft/s
rc = r[r.rspeed.notna()].copy(); rc["spd"] = rc.rspeed - rc.rspeed.mean()
effect("sprint_continuous_per_ftps|behaviour", rc.assign(spd1=rc.spd), "spd", ["fb", "ff", "in_zone", "release_speed"])
# a placebo: same design, runner on third only? (no steal threat) -> speed should not matter. Use 3B-only lone runner.
d3 = d[d.on_3b.notna() & d.on_1b.isna() & d.on_2b.isna()].copy(); d3["rspeed"] = d3.on_3b.map(sp); d3 = d3[d3.rspeed.notna()]
d3["fast"] = (d3.rspeed >= FAST).astype(float); d3 = d3[(d3.fast == 1) | (d3.rspeed <= SLOW)]
cd3 = pd.get_dummies(d3.cnt, prefix="c", dtype=float).iloc[:, 1:]; od3 = pd.get_dummies(d3.outs_when_up, prefix="o", dtype=float).iloc[:, 1:]
d3 = pd.concat([d3, cd3, od3], axis=1); d3["hand_same"] = d3.hand_same.astype(float)
d3["cellv"] = 0.0
saved = ctrl; ctrl = list(cd3.columns) + list(od3.columns) + ["hand_same"]
effect("placebo_runner_on_third_only_fast_vs_slow|behaviour", d3, "fast", ["fb", "in_zone", "release_speed"], minp=40)
ctrl = saved
# how big in runs? effect x number of pitches thrown with a fast runner alone on first
e = out["sprint_fast_vs_slow|batter_value_nonterminal"]["rv_bat"]["coef"]; n_fast = int((spd.fast == 1).sum()); out["runs_scale"] = dict(coef_per_100=e, pitches_nonterminal_stable_fast=int(((spd.fast == 1) & spd.stable & ~spd.terminal).sum()),
    runs_total_all_fast_runner_pitches_league=float(e / 100 * ((spd.fast == 1) & spd.stable & ~spd.terminal).sum()))
out["variants_run"] = nv; out["n_runner_pitches"] = int(len(r)); out["thresholds"] = dict(fast=FAST, slow=SLOW, thief_cut=float(qh), comparison_cut=float(ql))
out["n_fast_pitches"] = int((r.fast == 1).sum()); out["n_slow_pitches"] = int((r.slow == 1).sum())
# leaderboard of OUR stat: pitchers' fastball-share shift with a fast runner on (pooled both folds, >=150 pitches in each group), shrunk none
dfp = spd.copy(); dfp["fbres"] = dfp.fb - dfp.groupby(["pitcher", "cnt"]).fb.transform("mean")
lb = dfp.groupby(["pitcher", "fast"]).fbres.agg(["mean", "size"]).unstack("fast").dropna(); lb = lb[(lb["size"][0] >= 60) & (lb["size"][1] >= 60)]
lb["shift"] = (lb["mean"][1] - lb["mean"][0]) * 100
# split half (odd/even game dates) reliability of that per-pitcher shift
h = dfp.groupby(["pitcher", "fold", "fast"]).fbres.agg(["mean", "size"]).unstack(["fold", "fast"]).dropna()
ok = (h["size"] >= 15).all(axis=1); h = h[ok]
s0 = h["mean"][(0, 1)] - h["mean"][(0, 0)]; s1 = h["mean"][(1, 1)] - h["mean"][(1, 0)]
out["pitcher_shift_split_half_r"] = dict(r=float(np.corrcoef(s0, s1)[0, 1]) if len(h) > 3 else None, pitchers=int(len(h)))
nm = pd.read_parquet(f"{ROOT}/data/savant_pitch/2025.parquet", columns=["pitcher", "player_name"]).drop_duplicates("pitcher").set_index("pitcher").player_name
lb["name"] = nm.reindex(lb.index).values; lb = lb.sort_values("shift"); lb2 = pd.DataFrame({"name": lb["name"], "fb_share_shift_pts": lb["shift"], "pitches_fast": lb["size"][1], "pitches_slow": lb["size"][0]})
lb2.round(2).head(10).to_csv(f"{OUT}/results/runner_fb_shift_lowest10.csv"); lb2.round(2).tail(10).to_csv(f"{OUT}/results/runner_fb_shift_highest10.csv")
print(lb2.round(2).tail(10)); print(out["pitcher_shift_split_half_r"], out["runs_scale"])
json.dump(out, open(f"{OUT}/results/s3_runner.json", "w"), indent=1)
