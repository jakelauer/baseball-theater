"""Addendum to streaks.py: 'how often does SOME team/hitter in the league reach a streak this long in a season'
(the right comparison for a headline streak: the league has 30 teams and ~250 qualified hitters, so a streak someone
reaches is far less rare than one named team reaching it). Run from the worktree root after streaks.py. Seeded."""
import json, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladder as L
from streaks_lib import p_run_at_least
tg = pd.read_parquet(L.HERE / "scratch/team_game.parquet")
out = {}
for y in (2025,):
	d = tg[tg.season == y].groupby("team").agg(n=("win", "size"), p=("win", "mean"))
	for k in (10, 12, 14):
		pw = np.array([p_run_at_least(int(r.n), r.p, k) for r in d.itertuples()]); pl = np.array([p_run_at_least(int(r.n), 1 - r.p, k) for r in d.itertuples()])
		out[f"2025_P_some_team_win_streak>={k}"] = round(float(1 - np.prod(1 - pw)), 3); out[f"2025_P_some_team_loss_streak>={k}"] = round(float(1 - np.prod(1 - pl)), 3)
# all seasons: share of seasons in which some team has a win streak >= 14 expected vs observed
ob, ex = [], []
for y, dd in tg.groupby("season"):
	d = dd.sort_values(["team", "date", "number"]); best = 0
	for t, x in d.groupby("team"):
		cur = 0
		for w in x.win.to_numpy() > 0.5: cur = cur + 1 if w else 0; best = max(best, cur)
	ob.append(best)
	s = dd.groupby("team").agg(n=("win", "size"), p=("win", "mean"))
	ex.append(1 - np.prod([1 - p_run_at_least(int(r.n), r.p, 14) for r in s.itertuples()]))
out["seasons_1998_2025_with_league_longest_win_streak>=14_observed"] = int(sum(o >= 14 for o in ob)); out["expected_number_of_such_seasons"] = round(float(sum(ex)), 1)
out["league_longest_win_streak_by_season_median_min_max"] = [int(np.median(ob)), int(min(ob)), int(max(ob))]
pathlib.Path(L.RES / "streaks_league.json").write_text(json.dumps(out, indent="\t") + "\n"); print(json.dumps(out, indent=1))
