"""Player-level checks and sanity leaderboards for the win-curve lab.

Run from the worktree root after build.py and calib.py:
    python3 -I poc/value-discovery/agents/win-curve/players.py

P1  "Wasted" playing time as a player trait? For each hitter stint (>= 300 PA) the share of
    his PA that began in a decided state (batting side's win expectancy >= .95 or <= .05).
    Split-half (odd/even team games) reliability, and year-to-year persistence for stayers
    (one stint each year, same team) vs movers (one stint each year, different teams). A
    share that follows the team and not the player is a team property and should not be
    priced into anyone's WAR.
P2  Leaderboards for 2025 (our stats only): teams by excess wasted runs; players by WAR
    as built vs the recommended conversion (replacement per game share + innings-aware
    scale). Top and bottom 10.
Writes results/players.json and results/leaderboard_2025.md.
"""
from __future__ import annotations

import io
import json
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calib  # noqa: E402
import wasted  # noqa: E402

S, RES, W = HERE / "scratch", HERE / "results", calib.W
RNG = np.random.default_rng(17)


def boot_r(a: np.ndarray, b: np.ndarray) -> list[float]:
	r = float(np.corrcoef(a, b)[0, 1])
	idx = RNG.integers(0, len(a), (2000, len(a)))
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in idx]
	return [round(r, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3), len(a)]


def p1() -> dict:
	b = pd.read_parquet(S / "batter_season.parquet")
	out = {}
	x = b[(b.pa_odd >= 150) & (b.pa_even >= 150)]
	out["split_half_r_decided_share (stints with >=150 PA each half)"] = boot_r((x.pa_dec_odd / x.pa_odd).to_numpy(), (x.pa_dec_even / x.pa_even).to_numpy())
	one = b[b.pa >= 300].copy()
	nst = b.groupby(["season", "batter"]).size()
	one = one[one.set_index(["season", "batter"]).index.map(nst).to_numpy() == 1]
	one["share"] = one.pa_dec / one.pa
	# team's decided share in that season, for an "excess over team" version
	tg = pd.read_parquet(S / "team_game.parquet")
	tm = b.groupby(["season", "team"])[["pa", "pa_dec"]].sum()
	one["team_share"] = one.set_index(["season", "team"]).index.map(tm.pa_dec / tm.pa).to_numpy()
	one["excess"] = one.share - one.team_share
	nxt = one.assign(season=one.season - 1)[["season", "batter", "team", "share", "excess", "team_share"]]
	pr = one.merge(nxt, on=["season", "batter"], suffixes=("", "_n"))
	pr = pr[~pr.season.isin([2019, 2020])]
	for lab, m in (("stayers", pr.team == pr.team_n), ("movers", pr.team != pr.team_n)):
		q = pr[m]
		out[f"year_to_year_r_share_{lab}"] = boot_r(q.share.to_numpy(), q.share_n.to_numpy())
		out[f"year_to_year_r_excess_over_team_{lab}"] = boot_r(q.excess.to_numpy(), q.excess_n.to_numpy())
		out[f"year_to_year_r_team_share_{lab} (control: team's own share)"] = boot_r(q.team_share.to_numpy(), q.team_share_n.to_numpy())
	out["sd_share"] = round(float(one.share.std()), 4)
	out["mean_share"] = round(float(one.share.mean()), 4)
	return out


def names() -> pd.Series:
	with zipfile.ZipFile(W / "retrosheet" / "allplayers.zip") as z:
		a = pd.read_csv(io.BytesIO(z.read("allplayers.csv")), usecols=["id", "last", "first", "season"], encoding="latin-1")
	a = a[a.season >= 2024].drop_duplicates("id")
	return (a["first"].astype(str) + " " + a["last"].astype(str)).set_axis(a.id)


def p2() -> str:
	d = calib.team_frame()
	b = 0.895  # innings slope fitted on 1998-2014 (results/calib.json)
	conv = (1 / (d.rpw + d.r_hi * b)).groupby(level="season").first()
	_, rep_players = calib.rep_fix()
	ps = pd.read_parquet(W / "player_season.parquet", columns=["season", "team", "player", "raa_pos_seq", "pit_seq", "war_seq", "pa", "outs"])
	ps = ps[ps.season == 2025]
	key = pd.MultiIndex.from_frame(ps[["season", "team", "player"]])
	rn = rep_players.loc["pos"].rep_new.reindex(key).fillna(0).to_numpy() + rep_players.loc["pit"].rep_new.reindex(key).fillna(0).to_numpy()
	ps["war_new"] = conv[2025] * (ps.raa_pos_seq + ps.pit_seq) + rn
	nm = names()
	ps["name"] = ps.player.map(nm).fillna(ps.player)
	tot = ps.groupby(["player", "name"])[["war_seq", "war_new", "pa", "outs"]].sum().reset_index()
	lines = ["# 2025 sanity leaderboards (our own stats)", "", "Players: WAR summed over 2025 team stints. `as built` = prior study's sequencing-neutral WAR (scale 0.93, replacement per PA). `recommended` = innings-aware runs-to-wins (1 / (rpw + runs per half inning x 0.895)) and replacement wins by per-game share. Park-adjusted, not schedule-adjusted.", ""]
	for lab, asc in (("Top 10", False), ("Bottom 10", True)):
		t = tot.sort_values("war_new", ascending=asc).head(10)
		lines += [f"## {lab} players, recommended", "", "| Player | PA | Outs | as built | recommended | change |", "| --- | --- | --- | --- | --- | --- |"]
		lines += [f"| {r.name} | {int(r.pa)} | {int(r.outs)} | {r.war_seq:.1f} | {r.war_new:.1f} | {r.war_new - r.war_seq:+.1f} |" for r in t.itertuples()]
		lines.append("")
	tg = pd.read_parquet(S / "team_game.parquet")
	tg = tg[tg.tie == 0]
	t = wasted.team_table(tg, ["season", "team"])
	t["x_margin"] = wasted.excess(t, "margin")
	t = t.loc[2025].assign(xw162=lambda x: x.x_margin * 162, res=lambda x: x.res)
	lines += ["## 2025 teams: excess wasted runs (margin definition)", "", "Net runs per 162 games scored beyond a 4-run winning margin (minus the same allowed in losses), beyond what the team's run differential predicts. Positive = piled runs into blowouts. `W - Pyth` = actual minus PythagenPat wins per 162 (same season, so the link is partly arithmetic; the trait does not repeat, see RESULT.md).", "", "| Team | excess wasted runs /162 | W - Pyth /162 |", "| --- | --- | --- |"]
	for lab, asc in (("most", False), ("least", True)):
		for r in t.sort_values("xw162", ascending=asc).head(10).itertuples():
			lines.append(f"| {r.Index} ({lab}) | {r.xw162:+.1f} | {r.res:+.1f} |")
	return "\n".join(lines) + "\n"


def main() -> None:
	out = p1()
	(RES / "players.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))
	md = p2()
	(RES / "leaderboard_2025.md").write_text(md)
	print(md)


if __name__ == "__main__":
	main()
