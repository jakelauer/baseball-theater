"""Cal Raleigh batting linear-weight runs by month and half, 2026 from Savant batter export (scratch/r26_batter.csv).
Weights: prior study's 2025 linear weights (runs above an average plate appearance). Approximation for 2026.
Also validates the Savant->event mapping on 2025 (Savant raw days vs Retrosheet), and shows 2025 by month from Retrosheet."""
import pandas as pd, numpy as np, glob, pathlib
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
ROOT = pathlib.Path("poc/value-discovery"); ME = 663728
lw = pd.read_csv("poc/war/results/linear_weights_by_season.csv").set_index("season").loc[2025]
MAP = {"single": "1B", "double": "2B", "triple": "3B", "home_run": "HR", "walk": "BB", "intent_walk": "IBB", "hit_by_pitch": "HBP",
       "strikeout": "K", "strikeout_double_play": "K", "field_out": "OUT", "force_out": "OUT", "grounded_into_double_play": "OUT",
       "double_play": "OUT", "triple_play": "OUT", "sac_fly_double_play": "SF", "field_error": "ROE", "fielders_choice": "FC",
       "fielders_choice_out": "FC", "sac_fly": "SF", "sac_bunt": "SH", "sac_bunt_double_play": "SH", "catcher_interf": "XI"}
def pas(d):
    d = d[d.events.notna() & (d.events != "truncated_pa")].copy()
    d["cat"] = d.events.map(MAP)
    assert d.cat.notna().all(), d[d.cat.isna()].events.unique()
    d["run"] = d.cat.map(lw)
    return d
def summ(d):
    return pd.Series({"PA": len(d), "HR": (d.cat == "HR").sum(), "BB": d.cat.isin(["BB", "IBB"]).sum(), "K": (d.cat == "K").sum(),
                      "H": d.cat.isin(["1B", "2B", "3B", "HR"]).sum(), "lw_runs": d.run.sum(), "runs_per_600": 600 * d.run.sum() / len(d)})
# ---------- 2026
d = pas(pd.read_csv(ROOT / "agents/known-stories-3/scratch/r26_batter.csv", low_memory=False))
d = d.sort_values(["game_date", "game_pk", "at_bat_number"]).reset_index(drop=True)
d["month"] = d.game_date.str[:7]
dates = sorted(d.game_date.unique()); games = sorted(d.game_pk.unique())
half_game = d.game_pk.map({g: i for i, g in enumerate(sorted(games, key=lambda g: d[d.game_pk == g].game_date.iloc[0]))})
ng = len(games); d["half"] = np.where(half_game < ng / 2, "H1", "H2")
d["pahalf"] = np.where(np.arange(len(d)) < len(d) / 2, "P1", "P2")
print("2026 PA", len(d), "games", ng, "range", dates[0], dates[-1])
out = [("ALL", summ(d))]
for m, g in d.groupby("month"): out.append((m, summ(g)))
for h, g in d.groupby("half"): out.append((h + " (by his games)", summ(g)))
for h, g in d.groupby("pahalf"): out.append((h + " (by PA)", summ(g)))
T = pd.DataFrame({k: v for k, v in out}).T
T.to_csv("poc/value-discovery/agents/known-stories-3/out_2026_batting.csv", float_format="%.3f"); print(T.round(2).to_string())
# carried first-half rate
rng = np.random.default_rng(7)
def miss(h1, h2):
    r1 = h1.run.mean(); return r1 * len(h2), h2.run.sum()
for tag, a, b in [("games", d[d.half == "H1"], d[d.half == "H2"]), ("PA", d[d.pahalf == "P1"], d[d.pahalf == "P2"])]:
    c, act = miss(a, b); print(f"carried H1 rate by {tag}: predicted H2 {c:.1f} actual {act:.1f} miss {act-c:+.1f} runs ({(act-c)/10:+.2f} wins at 10 runs/win)")
# bootstrap by game for the per-game-half miss
g1 = d[d.half == "H1"].groupby("game_pk").run.agg(["sum", "size"]); g2 = d[d.half == "H2"].groupby("game_pk").run.agg(["sum", "size"])
bs = []
for _ in range(4000):
    a = g1.sample(len(g1), replace=True, random_state=int(rng.integers(1e9))); b = g2.sample(len(g2), replace=True, random_state=int(rng.integers(1e9)))
    bs.append(b["sum"].sum() - a["sum"].sum() / a["size"].sum() * b["size"].sum())
print("bootstrap (games) 90% interval of miss:", np.percentile(bs, [5, 95]).round(1))
# PA-level: how much would two equal-size random halves of his PA differ? (noise yardstick)
diffs = []
idx = np.arange(len(d)); r = d.run.to_numpy()
for _ in range(4000):
    p = rng.permutation(idx); a = r[p[:len(p)//2]]; b = r[p[len(p)//2:]]; diffs.append(b.sum() - a.mean() * len(b))
print("shuffled-halves noise yardstick (same PA, random split): SD", np.std(diffs).round(1), "5-95%", np.percentile(diffs, [5, 95]).round(1))
# monthly runs per 100 PA also streak check: sd of monthly rates vs binomial-ish expectation
# ---------- 2025 validation and monthly (Retrosheet)
raw = pd.concat([pd.read_parquet(f, columns=["game_date", "batter", "events", "game_pk", "at_bat_number"]) for f in sorted(glob.glob("poc/value-discovery/data/savant_pitch/raw/2025-*.parquet")) if len(pd.read_parquet(f, columns=["batter"]))], ignore_index=True)
s25 = pas(raw[raw.batter == ME]); last = s25.game_date.max()
ev = pd.read_parquet(f"{W}/events/2025.parquet", columns=["date", "batter", "pa", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe"])
ev = ev[(ev.batter == "ralec001") & (ev.pa == 1)].copy(); ev["date"] = pd.to_datetime(ev.date.astype(str))
evc = ev[ev.date <= pd.Timestamp(last)]
cmp = pd.DataFrame({"savant_2025_thru_" + last: {"PA": len(s25), "HR": (s25.cat == "HR").sum(), "BB": s25.cat.isin(["BB", "IBB"]).sum(), "K": (s25.cat == "K").sum(), "1B": (s25.cat == "1B").sum(), "2B": (s25.cat == "2B").sum()},
                    "retrosheet": {"PA": len(evc), "HR": evc.hr.sum(), "BB": (evc.walk + evc.iw).sum() if evc.walk.dtype != bool else (evc.walk | evc.iw).sum(), "K": evc.k.sum(), "1B": evc.single.sum(), "2B": evc.double.sum()}})
print(cmp.to_string())
