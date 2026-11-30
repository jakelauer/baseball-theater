"""PCA 2026 batting linear-weight runs by month and half, from Savant pitch CSV (one request, scratch). Approximation:
2025 event weights (prior study) minus the 2025 league average per PA; no park, no state, no fielding/running."""
import pathlib, json, numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
rng = np.random.default_rng(2026)
lw = pd.read_csv(ROOT / "poc/war/results/linear_weights_by_season.csv").set_index("season").loc[2025]
MAP = {"single": "1B", "double": "2B", "triple": "3B", "home_run": "HR", "walk": "BB", "intent_walk": "IBB", "hit_by_pitch": "HBP", "strikeout": "K",
       "strikeout_double_play": "K", "field_out": "OUT", "force_out": "OUT", "grounded_into_double_play": "OUT", "double_play": "OUT", "fielders_choice_out": "OUT",
       "fielders_choice": "FC", "field_error": "ROE", "sac_fly": "SF", "sac_bunt": "SH", "sac_fly_double_play": "SF", "sac_bunt_double_play": "SH", "triple_play": "OUT", "catcher_interf": "XI"}
def pa_table(df):
    df = df[df.events.notna() & (df.events != "truncated_pa")].copy()
    df = df.sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last")
    unk = set(df.events) - set(MAP)
    assert not unk, unk
    df["ev"] = df.events.map(MAP); df["lw"] = df.ev.map(lw)
    return df
# league average per PA in 2025 with the same mapping (Savant 2025 file, if built; else raw daily files)
P = ROOT / "poc/value-discovery/data/savant_pitch"
cols = ["game_pk", "at_bat_number", "pitch_number", "events", "game_type"]
if (P / "2025.parquet").exists(): lg = pd.read_parquet(P / "2025.parquet", columns=cols); src = "2025.parquet"
else: lg = pd.concat([pd.read_parquet(p, columns=cols) for p in sorted((P / "raw").glob("2025-*.parquet")) if len(pd.read_parquet(p, columns=["game_pk"]))]); src = "raw days"
lgp = pa_table(lg[lg.game_type == "R"]); LG = float(lgp.lw.mean()); print("league 2025", len(lgp), "PA, mean lw/PA", round(LG, 5), src)
d = pd.read_csv(HERE / "scratch/pca_2026.csv", low_memory=False, encoding="utf-8-sig")
pa = pa_table(d); pa["date"] = pd.to_datetime(pa.game_date)
pa["raa"] = pa.lw - LG
pa["month"] = pa.date.dt.month
# team games: Cubs game number by date order
games = pa.groupby("game_pk").date.first().sort_values(); gnum = pd.Series(range(1, len(games) + 1), index=games.index)
pa["gnum"] = pa.game_pk.map(gnum)
print("PCA PA", len(pa), "games with PA", pa.game_pk.nunique())
def line(x):
    h = x.ev.isin(["1B", "2B", "3B", "HR"]).sum(); ab = (~x.ev.isin(["BB", "IBB", "HBP", "SF", "SH", "XI"])).sum()
    tb = (x.ev == "1B").sum() + 2 * (x.ev == "2B").sum() + 3 * (x.ev == "3B").sum() + 4 * (x.ev == "HR").sum()
    obp = (h + x.ev.isin(["BB", "IBB", "HBP"]).sum()) / max(1, ab + x.ev.isin(["BB", "IBB", "HBP", "SF"]).sum())
    return dict(PA=len(x), AVG=h / max(ab, 1), OBP=obp, SLG=tb / max(ab, 1), HR=int((x.ev == "HR").sum()), K=int((x.ev == "K").sum()), BB=int(x.ev.isin(["BB", "IBB"]).sum()),
                raa=float(x.raa.sum()), per600=float(x.raa.sum() / len(x) * 600))
rows = {}
for m, x in pa.groupby("month"): rows[f"month {m}"] = line(x)
for lab, x in (("first half (G1-81)", pa[pa.gnum <= 81]), ("second half (G82-162)", pa[pa.gnum > 81]), ("season", pa)): rows[lab] = line(x)
# carried-over rate
h1, h2 = pa[pa.gnum <= 81], pa[pa.gnum > 81]
carried = h1.raa.mean() * len(h2); actual = h2.raa.sum()
bs = []
for _ in range(2000):
    a = h1.raa.to_numpy()[rng.integers(0, len(h1), len(h1))].mean(); b = h2.raa.to_numpy()[rng.integers(0, len(h2), len(h2))].mean()
    bs.append((b - a) * len(h2))
ci = np.percentile(bs, [2.5, 97.5])
out = dict(rows=rows, carried_runs=float(carried), actual_runs=float(actual), miss=float(actual - carried), miss_ci=[float(ci[0]), float(ci[1])], lg_lw_per_pa=LG, n_h1=len(h1), n_h2=len(h2))
# 2025 cross-check: full credit from Retrosheet-based per-game credit
pg = pd.read_parquet(HERE / "scratch/pergame_2025.parquet"); x = pg[pg.player == "crowp001"].copy()
x["date"] = pd.to_datetime(x.date.astype(int).astype(str)); x["month"] = x.date.dt.month
cub = x.sort_values(["date", "number"]); cub["gn"] = range(1, len(cub) + 1)
c25 = {}
for lab, y in (("first half (his games 1-%d)" % (len(cub) // 2), cub[cub.gn <= len(cub) // 2]), ("second half", cub[cub.gn > len(cub) // 2]), ("season", cub)):
    c25[lab] = dict(games=len(y), pa=float(y.pa.sum()), war=float(y.war.sum()), bat=float(y.off_lw.sum()), fld=float(y.fld_seq.sum()), posadj=float(y.posadj.sum()), per600=float(y.war.sum() / y.pa.sum() * 600))
for m, y in cub.groupby("month"): c25[f"month {m}"] = dict(games=len(y), pa=float(y.pa.sum()), war=float(y.war.sum()), bat=float(y.off_lw.sum()), fld=float(y.fld_seq.sum()), posadj=float(y.posadj.sum()), per600=float(y.war.sum() / y.pa.sum() * 600))
out["c25"] = c25
json.dump(out, open(HERE / "scratch/pca.json", "w"), indent=1)
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).T.round(3)); print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in out.items() if k not in ("rows", "c25", "miss_ci")}, out["miss_ci"])
print(pd.DataFrame(c25).T.round(2))
