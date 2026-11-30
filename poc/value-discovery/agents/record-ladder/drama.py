"""Game drama index (I19). Run from the worktree root after build_events.py. Seeded; writes results/drama.json and results/drama_2025_top10.csv.

Definitions
  tv  = total variation of the home win probability = sum of |win-probability change| over every plate appearance/event.
  lead_changes = times the leader switches (ties skipped), counting a walk-off that takes the lead.
  D   = (tv - mean tv of games with the same final margin and same extra-innings status) / sd of those games.
        'A 10-9 game is compared with other one-run games, not with 2-1 games.'
Tried (3, all reported): D margin cell; D2 margin x total-runs cell; D3 = tv standardised by innings played only (9, 10, 11, 12+), added AFTER seeing
that D ranks blowouts with early swings first. D3 is a post hoc choice for the 'worth a rewatch' list; D stays the 'surprising for its score' label.
"""
import json, pathlib, sys
import numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import ladder as L
RNG = np.random.default_rng(19); RES = L.RES
g = pd.read_parquet(HERE / "scratch/game_drama.parquet")
tg = pd.read_parquet(HERE / "scratch/team_game.parquet")
g = g.merge(tg[tg.home == 1][["gid", "team", "opp", "date", "number"]].rename(columns={"team": "home_t", "opp": "away_t"}), on="gid")
g["margin"] = (g.fin_h - g.fin_v).abs(); g["total"] = g.fin_h + g.fin_v
g["extras"] = g.last_inn > 9
g["walkoff"] = g.last_half_bot & (g.fin_h > g.fin_v) & (g.last_pre_diff <= 0) & (g.last_runs > 0)
g["lead_changes"] = g.lead_changes_pre + (g.walkoff & (g.last_pre_diff < 0)).astype(int)
g["home_won"] = g.fin_h > g.fin_v
g["winner_min_wp"] = np.where(g.home_won, g.wh_min, 1 - g.wh_max)       # the lowest the eventual winner's win probability ever got
out = {"games": int(len(g))}
g["cell"] = list(zip(g.margin.clip(upper=8), g.extras))
c = g.groupby("cell").tv.agg(["mean", "std"])
g["D"] = (g.tv - g.cell.map(c["mean"])) / g.cell.map(c["std"])
g["tot_bin"] = pd.cut(g.total, [-1, 4, 7, 10, 14, 99])
g["cell2"] = list(zip(g.margin.clip(upper=8), g.extras, g.tot_bin))
c2 = g.groupby("cell2", observed=True).tv.agg(["mean", "std"])
g["D2"] = (g.tv - g.cell2.map(c2["mean"])) / g.cell2.map(c2["std"])
r2 = lambda col: 1 - float(((g.tv - g[col]) ** 2).sum() / ((g.tv - g.tv.mean()) ** 2).sum())
g["e1"] = g.cell.map(c["mean"]); g["e2"] = g.cell2.map(c2["mean"])
out["tv_share_of_variance_explained_by_final_margin_and_extras_lookup"] = round(r2("e1"), 3)
out["tv_share_of_variance_explained_by_margin_extras_total_runs_lookup"] = round(r2("e2"), 3)
g["ibin"] = g.last_inn.clip(9, 12)
c3 = g.groupby("ibin").tv.agg(["mean", "std"]); g["D3"] = (g.tv - g.ibin.map(c3["mean"])) / g.ibin.map(c3["std"])
ok = g.D2.notna(); out["corr_D_vs_D2"] = round(float(np.corrcoef(g.D[ok], g.D2[ok])[0, 1]), 3); out["corr_D3_vs_D"] = round(float(np.corrcoef(g.D3, g.D)[0, 1]), 3)
out["corr_D3_vs_total_runs"] = round(float(np.corrcoef(g.D3, g.total)[0, 1]), 3); out["corr_D3_vs_margin"] = round(float(np.corrcoef(g.D3, g.margin)[0, 1]), 3)
out["tv_mean_sd"] = [round(float(g.tv.mean()), 2), round(float(g.tv.std()), 2)]
out["corr_D_vs_lead_changes"] = round(float(np.corrcoef(g.D, g.lead_changes)[0, 1]), 3)
out["corr_raw_tv_vs_total_runs"] = round(float(np.corrcoef(g.tv, g.total)[0, 1]), 3)
out["corr_D_vs_total_runs"] = round(float(np.corrcoef(g.D, g.total)[0, 1]), 3)
out["corr_D_vs_winner_min_wp"] = round(float(np.corrcoef(g.D, g.winner_min_wp)[0, 1]), 3)

def label(r):
	if r.walkoff: return "walk-off"
	if r.winner_min_wp <= 0.15: return "comeback"
	if r.lead_changes >= 3: return "rollercoaster"
	if r.lead_changes == 0 and r.winner_min_wp > 0.30 and not r.extras: return "wire-to-wire"
	return "back and forth" if r.lead_changes >= 1 else "ordinary"
g["shape"] = g.apply(label, axis=1)
out["shape_shares_all_games"] = {k: round(float(v), 3) for k, v in g["shape"].value_counts(normalize=True).items()}
out["mean_D_by_shape"] = {k: round(float(v), 2) for k, v in g.groupby("shape").D.mean().items()}
# team-level reliability of 'drama per game' (a stat of the schedule/team style, is it a team trait?)
tgm = pd.concat([g.assign(team=g.home_t)[["gid", "season", "team", "D", "lead_changes", "number", "date"]], g.assign(team=g.away_t)[["gid", "season", "team", "D", "lead_changes", "number", "date"]]])
tgm = tgm.sort_values(["season", "team", "date", "number"]); tgm["k"] = tgm.groupby(["season", "team"]).cumcount()
tgm = tgm[tgm.season != 2020]
tgm = tgm.merge(g[["gid", "D3"]], on="gid")
od = tgm[tgm.k % 2 == 1].groupby(["season", "team"]).D.mean(); ev = tgm[tgm.k % 2 == 0].groupby(["season", "team"]).D.mean()
out["team_mean_D_odd_even_r"] = L.boot_ci(od.to_numpy(), ev.reindex(od.index).to_numpy(), 500)
f = tgm.groupby(["season", "team"]).D.mean(); n = f.copy(); n.index = pd.MultiIndex.from_arrays([n.index.get_level_values(0) - 1, n.index.get_level_values(1)])
j = pd.concat([f.rename("x"), n.rename("n")], axis=1, join="inner").reset_index(); j = j[j.season != 2019]
out["team_mean_D_year_to_year_r"] = L.boot_ci(j.x.to_numpy(), j.n.to_numpy(), 500)
# which team-season traits go with drama (descriptive): the team's total season share of one-run games
one = g.assign(one=g.margin == 1).groupby("season").one.mean(); out["share_one_run_games_by_season_range"] = [round(float(one.min()), 3), round(float(one.max()), 3)]
# 2025 sanity
x = g[g.season == 2025].copy()
x["date_s"] = x.date.astype(str)
for c_ in ["gid", "date_s", "away_t", "home_t", "fin_v", "fin_h", "tv", "D", "lead_changes", "winner_min_wp", "shape", "last_inn"]: pass
top = x.sort_values("D", ascending=False).head(10)[["date_s", "away_t", "home_t", "fin_v", "fin_h", "last_inn", "tv", "D", "lead_changes", "winner_min_wp", "shape"]].round(2)
top.to_csv(RES / "drama_2025_top10.csv", index=False)
topraw = x.sort_values("tv", ascending=False).head(10)[["date_s", "away_t", "home_t", "fin_v", "fin_h", "last_inn", "tv", "D", "lead_changes", "shape"]].round(2)
top3 = x.sort_values("D3", ascending=False).head(10)[["date_s", "away_t", "home_t", "fin_v", "fin_h", "last_inn", "tv", "D", "D3", "lead_changes", "winner_min_wp", "shape"]].round(2)
top3.to_csv(RES / "drama_2025_top10_D3.csv", index=False); out["2025_top10_by_D3"] = top3.to_dict("records")
out["2025_top10_by_D"] = top.to_dict("records"); out["2025_top10_by_raw_tv"] = topraw.to_dict("records")
out["2025_overlap_top10_D_vs_raw_tv"] = int(len(set(top.index) & set(topraw.index)))
out["2025_games"] = int(len(x)); out["2025_shape_counts"] = {k: int(v) for k, v in x["shape"].value_counts().items()}
(RES / "drama.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
print(json.dumps(out, indent=1, default=float))
