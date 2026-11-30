"""Adversarial rebuild (1): challenge counts by role, join to the 2026 pitch export, original call, runs moved, team net SD.
Independent of abs-challenge's code: reads its RAW drawer JSON and raw daily pitch exports (read-only), and computes the
lab count price from the lab's 2025 Savant pitch file directly.  Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/adv-abs/r1_rebuild.py
Writes scratch/pitch26.parquet (one row per 2026 called pitch, with my own reconstruction) for later scripts."""
import glob, json, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path("poc/value-discovery")
T = ROOT / "agents/abs-challenge/scratch"
ME = ROOT / "agents/adv-abs"; (ME / "scratch").mkdir(exist_ok=True)
rng = np.random.default_rng(7)

# ---------- challenge rows from the raw JSON (30 catching-team files)
rows = []
for f in sorted(glob.glob(str(T / "raw/svc_catching-team_2026_mlb_regular_*.json"))):
    rows.extend(json.load(open(f))["data"])
raw = pd.DataFrame(rows)
print("raw rows", len(raw), "distinct play_id", raw.play_id.nunique(), "distinct play_id x team", raw.player_play_key.nunique())
c = raw.drop_duplicates("play_id")
ch = c[c.is_challengeABS_review == 1].copy()
cp = ch.challenging_player_id
ch["role"] = np.select([cp == ch.player_at_bat, cp == ch.fielder_2, cp == ch.pitcher], ["batter", "catcher", "pitcher"], "other")
print("\nchallenges", len(ch), "overturned", int(ch.is_challengeABS_overturned.sum()), f"{ch.is_challengeABS_overturned.mean():.4f}")
print(ch.groupby("role").is_challengeABS_overturned.agg(["size", "sum", "mean"]).round(4))
# consistency: batter challenges should be on original strikes, defence on original balls
print("role x original call (1 = strike):\n", pd.crosstab(ch.role, ch.original_isStrike_ump))

# ---------- 2026 called pitches, raw daily export
P = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(T / "called2026/*.parquet")))], ignore_index=True)
print("\nexport rows", len(P), "descriptions", P.description.value_counts().to_dict())
P = P[P.description.isin(["ball", "blocked_ball", "called_strike"])].dropna(subset=["plate_x", "plate_z"]).copy()
P["key"] = P.game_pk.astype(str) + "_" + P.batter.astype(str) + "_" + P.pitcher.astype(str) + "_" + P.balls.astype(str) + P.strikes.astype(str) \
    + "_" + (P.plate_x * 1000).round().astype(int).astype(str) + "_" + (P.plate_z * 1000).round().astype(int).astype(str)
ch["key"] = ch.game_pk.astype(str) + "_" + ch.player_at_bat.astype(str) + "_" + ch.pitcher.astype(str) + "_" + ch.pre_ball_count.astype(str) + ch.pre_strike_count.astype(str) \
    + "_" + (ch.plate_X * 1000).round().astype(int).astype(str) + "_" + (ch.plate_Z * 1000).round().astype(int).astype(str)
dupP = P.key.duplicated(keep=False).sum()
m = ch.merge(P[["key", "description", "game_pk", "at_bat_number", "pitch_number"]].drop_duplicates("key", keep=False), on="key", how="left", suffixes=("", "_p"))
print(f"exact-key join (game, batter, pitcher, count, location to 0.001 ft): matched {m.description.notna().sum()} of {len(ch)}; ambiguous export keys {dupP}")
um = m[m.description.isna()]
if len(um):
    # fall back to nearest location within same game/batter/pitcher/count
    P["k4"] = P.game_pk.astype(str) + "_" + P.batter.astype(str) + "_" + P.pitcher.astype(str) + "_" + P.balls.astype(str) + P.strikes.astype(str)
    um = um.assign(k4=um.game_pk.astype(str) + "_" + um.player_at_bat.astype(str) + "_" + um.pitcher.astype(str) + "_" + um.pre_ball_count.astype(str) + um.pre_strike_count.astype(str))
    f = um[["play_id", "k4", "plate_X", "plate_Z"]].merge(P[["k4", "plate_x", "plate_z", "description", "at_bat_number", "pitch_number"]], on="k4")
    f["dd"] = np.hypot(f.plate_x - f.plate_X, f.plate_z - f.plate_Z); f = f.sort_values("dd").drop_duplicates("play_id")
    print(f"   fallback nearest-location join: {len(f)} more, max distance {f.dd.max():.4f} ft")
    m = m.set_index("play_id"); f = f.set_index("play_id")
    for col in ("description", "at_bat_number", "pitch_number"): m.loc[f.index, col] = f[col]
    m = m.reset_index()
# final call in the export vs original call + overturn flag
m["final_strike"] = (m.description == "called_strike").astype(float)
exp_final = np.where(m.is_challengeABS_overturned == 1, 1 - m.original_isStrike_ump, m.original_isStrike_ump)
ok = m.description.notna()
print(f"export final call == original flipped-if-overturned: {(m.final_strike[ok] == exp_final[ok]).mean():.4f} of {ok.sum()} matched challenges")

# ---------- lab count price, computed from the lab's 2025 file
y = pd.read_parquet(ROOT / "data/savant_pitch/2025.parquet", columns=["game_type", "description", "balls", "strikes", "delta_run_exp"])
print("\n2025 file game types:", y.game_type.value_counts().to_dict())
y = y[y.description.isin(["ball", "blocked_ball", "called_strike"])]
yR = y[y.game_type == "R"]
def price_tab(z):
    t = z.assign(s=(z.description == "called_strike")).groupby(["balls", "strikes", "s"]).delta_run_exp.mean().unstack()
    return t[False] - t[True]
pr_all = price_tab(y); pr = price_tab(yR)
print("count price (regular season only):", pr.round(3).to_dict(), "| max diff vs all game types", round((pr - pr_all).abs().max(), 4))

# ---------- runs moved by overturns
m["price"] = pr.reindex(pd.MultiIndex.from_arrays([m.pre_ball_count, m.pre_strike_count])).values
o = m[m.is_challengeABS_overturned == 1]
o_bat = o[o.original_isStrike_ump == 1]; o_def = o[o.original_isStrike_ump == 0]
print(f"\nruns moved by overturns at lab price: {o.price.sum():.1f}  to batters {o_bat.price.sum():.1f}  to defences {o_def.price.sum():.1f}; Savant's own value {o.sz_challenge_overturned_runs.sum():.1f}")
print("   by role of challenger:", o.groupby("role").price.sum().round(1).to_dict())
# team net per 162: own overturns' runs minus opponents' overturns' runs
o = o.assign(gain_team=np.where(o.original_isStrike_ump == 1, o.bat_team_id, o.fld_team_id), lose_team=np.where(o.original_isStrike_ump == 1, o.fld_team_id, o.bat_team_id))
net = o.groupby("gain_team").price.sum().sub(o.groupby("lose_team").price.sum(), fill_value=0)
games = pd.concat([c[["game_pk", "bat_team_id"]].rename(columns={"bat_team_id": "t"}), c[["game_pk", "fld_team_id"]].rename(columns={"fld_team_id": "t"})])
# games per team from the pitch export (all games with the system), not only from challenge rows
P["bat_team"] = np.where(P.inning_topbot == "Top", P.away_team, P.home_team)
gp = pd.concat([P.groupby("home_team").game_pk.nunique(), P.groupby("away_team").game_pk.nunique()], axis=1).sum(axis=1)
abbr = c.drop_duplicates("bat_team_id").set_index("bat_team_id").bat_team_abbr
net.index = net.index.map(abbr)
gp = gp.rename({"AZ": "AZ", "ATH": "ATH"})
common = net.index.intersection(gp.index)
print("team abbreviation match pitch export <-> challenge rows:", len(common), "of", len(net), sorted(set(net.index) - set(gp.index)))
n162 = net[common] / gp[common] * 162
bs = [n162.sample(len(n162), replace=True, random_state=int(rng.integers(1 << 30))).std() for _ in range(2000)]
print(f"team net challenge runs per 162: SD {n162.std():.2f} [{np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}], range {n162.min():.1f} to {n162.max():.1f}; sum of nets {net.sum():.2e} (must be 0)")
# how much of that SD is pure binomial noise? simulate: each challenge overturned at its role-level rate, same challenge list
sims = []
for _ in range(300):
    flip = rng.random(len(m)) < m.groupby("role").is_challengeABS_overturned.transform("mean").values
    s = m[flip]
    g = pd.Series(np.where(s.original_isStrike_ump == 1, s.bat_team_id, s.fld_team_id)); l = pd.Series(np.where(s.original_isStrike_ump == 1, s.fld_team_id, s.bat_team_id))
    nn = s.price.groupby(g.values).sum().sub(s.price.groupby(l.values).sum(), fill_value=0); nn.index = nn.index.map(abbr)
    sims.append((nn[common] / gp[common] * 162).std())
print(f"   SD if every team's overturns were coin flips at the league rate on its own challenge list: {np.mean(sims):.2f} (5-95%: {np.percentile(sims,5):.2f}-{np.percentile(sims,95):.2f})")

m[["play_id", "game_pk", "at_bat_number", "pitch_number", "role", "challenging_player_id", "player_at_bat", "fielder_2", "pitcher", "bat_team_id", "fld_team_id",
   "original_isStrike_ump", "is_challengeABS_overturned", "price", "event_inning", "sz_challenge_runs_cost", "sz_challenge_lost_runs", "sz_challenge_overturned_runs", "edge_dist_calc"]].to_parquet(ME / "scratch/chal26.parquet")
pr.rename("price").to_frame().to_parquet(ME / "scratch/price.parquet")
# Savant's own per-challenge cost fields
lost = m[m.is_challengeABS_overturned == 0]
print(f"\nSavant per-row cost field on failed challenges: mean sz_challenge_runs_cost {lost.sz_challenge_runs_cost.mean():.3f}, sz_challenge_lost_runs {lost.sz_challenge_lost_runs.mean():.3f}; on overturned rows {o.sz_challenge_runs_cost.mean():.3f}")
