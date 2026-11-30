"""Three-game demo, pivotal play, regret play, season-sum sanity check for the 2025 ledger. Writes out/*.csv and out/games.md."""
import zipfile
import numpy as np
import pandas as pd
from common import *

L = pd.read_parquet(SCR / "ledger_2025.parquet")
z = zipfile.ZipFile(WARDATA / "retrosheet/allplayers.zip")
ap = pd.read_csv(z.open("allplayers.csv"), usecols=["id", "last", "first", "season"])
ap = ap[ap.season == 2025].drop_duplicates("id").set_index("id")
name = lambda i: (ap.loc[i, "first"][:1] + ". " + ap.loc[i, "last"]) if i in ap.index else i
d = load_year(2025, ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "ev", "ev0", "we_pre_bat", "dwe", "li", "runs", "score_v", "score_h", "s_pre", "pa", "outs_pre"]).reset_index(drop=True)
vis_bat = (d.top_bot == 0)
d["we_vis"] = np.where(vis_bat, d.we_pre_bat, 1 - d.we_pre_bat)  # visitor's win probability before the event
d["dwe_vis"] = np.where(vis_bat, d.dwe, -d.dwe)
last = d.groupby("gid").tail(1)
fin = last.assign(vis_final=lambda x: x.score_v + np.where(vis_bat[x.index], x.runs, 0), hom_final=lambda x: x.score_h + np.where(~vis_bat[x.index], x.runs, 0))
fin["vis_won"] = fin.vis_final > fin.hom_final
fin = fin.set_index("gid")
d = d.join(fin.vis_won, on="gid")
d["dwe_win"] = np.where(d.vis_won, d.dwe_vis, -d.dwe_vis)  # swing in the eventual winner's favour
d["we_win"] = np.where(d.vis_won, d.we_vis, 1 - d.we_vis)
winner = np.where(fin.vis_won, d.groupby("gid").batteam.first().reindex(fin.index) if False else None, None)

# ---- game stats
gs = d.groupby("gid").agg(min_we_winner=("we_win", "min"), max_swing=("dwe", lambda s: s.abs().max()), n=("dwe", "size"), last_inning=("inning", "max"))
gs["pivot_idx"] = d.assign(a=d.dwe.abs()).groupby("gid").a.idxmax()
gs["walkoff"] = [(bool(fin.loc[g, "vis_won"]) is False) and (d.loc[gs.loc[g, "pivot_idx"], "inning"] >= 9) for g in gs.index]
gs.to_csv(OUT / "game_summary_2025.csv")
pick = {
    "biggest comeback (winner's lowest win chance)": gs.min_we_winner.idxmin(),
    "longest game": gs.last_inning.idxmax(),
    "biggest single swing (walk-off or not)": gs.max_swing.idxmax(),
}
ap_lookup = {}
md = ["# Three 2025 games chosen by the data, with the ledger\n", "Games chosen by rule (not by memory of famous games): the largest comeback, the longest game, the largest single-play swing.\n"]
rows = []
for why, gid in pick.items():
    x = d[d.gid == gid]
    teams = [x.batteam.iloc[0], x.pitteam.iloc[0]]
    g = L[L.gid == gid]
    byp = g.groupby(["team", "player"]).we.sum().reset_index()
    tot = g.groupby("team").we.sum()
    ev_row = d.loc[gs.loc[gid, "pivot_idx"]]
    md.append(f"## {gid}: {why}\n")
    md.append(f"Team sums: " + ", ".join(f"{t} {v:+.3f}" for t, v in tot.items()) + f". Pivotal play: inning {ev_row.inning} ({'top' if ev_row.top_bot == 0 else 'bottom'}), {name(ev_row.batter)} vs {name(ev_row.pitcher)}, event `{ev_row.ev}`, win-probability change {ev_row.dwe:+.3f} for the batting side ({ev_row.batteam}).\n")
    for t in teams:
        b = byp[byp.team == t].copy()
        b["name"] = b.player.map(name)
        b = b.sort_values("we", ascending=False)
        top = b.head(4)
        bot = b.tail(3)
        md.append(f"**{t}** ({tot.get(t, np.nan):+.3f}): best " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(top.name, top.we)) + "; worst " + ", ".join(f"{n} {v:+.3f}" for n, v in zip(bot.name, bot.we)) + "\n")
    rows.append({"game": gid, "why": why, "sum_" + teams[0]: float(tot.get(teams[0], np.nan))})
open(OUT / "games_demo.md", "w").write("\n".join(md))
print("\n".join(md))

# ---- population: pivotal play
gs["pivot_ev"] = d.loc[gs.pivot_idx, "ev0"].to_numpy()
gs["pivot_li"] = d.loc[gs.pivot_idx, "li"].to_numpy()
q = gs.max_swing.quantile([.1, .25, .5, .75, .9, .99])
print("max single-event swing quantiles", q.round(3).to_dict())
print(gs.pivot_ev.value_counts(normalize=True).head(8).round(3).to_dict())
# does the largest |dWE| play sit in the final inning(s)?
gs["pivot_inning_from_end"] = gs.last_inning - d.loc[gs.pivot_idx, "inning"].to_numpy()
print("pivotal play in final 2 innings share", float((gs.pivot_inning_from_end <= 1).mean()))

# ---- regret: would an average outcome have flipped the game?  Replace the play's runs by the expected runs
# of a plate appearance from the same base-out state; flipped if the winner's margin shrinks to <0.5 run
# (a 1-run margin is a flip only when the play added >= 0.5 more runs than average).
ex_runs = d[d.pa == 1].groupby("s_pre").runs.mean()
d["ex_runs"] = d.s_pre.map(ex_runs).where(d.pa == 1, 0.0)
d["winner_bats"] = (vis_bat == d.vis_won)
d["excess"] = np.where(d.winner_bats, d.runs - d.ex_runs, 0.0)
margin = (fin.vis_final - fin.hom_final).abs()
d["margin"] = d.gid.map(margin)
d["flip_gap"] = d.excess - (d.margin - 0.5)  # >= 0 means: with an average outcome here, the game flips or ties
cand = d[d.flip_gap >= 0].copy()
cand["regret"] = cand.dwe_win  # how much that play moved the winner's probability
g1 = cand.sort_values("regret", ascending=False).groupby("gid").head(1)
print("games with at least one flip-capable play:", g1.gid.nunique(), "of", d.gid.nunique())
g1 = g1.sort_values("regret", ascending=False).head(10)
g1["batter"] = g1.batter.map(name)
g1["pitcher"] = g1.pitcher.map(name)
print(g1[["gid", "inning", "batter", "pitcher", "ev", "runs", "margin", "regret"]].round(3).to_string())
g1[["gid", "inning", "batter", "pitcher", "ev", "runs", "margin", "regret"]].round(3).to_csv(OUT / "regret_top10_2025.csv", index=False)
# the loser's regret: the winner's biggest positive play by the loser's side being average -> use games where loser had WE>0.9
lose_reg = d.groupby("gid").we_win.min()
print("games where eventual winner trailed below 10% win prob:", int((lose_reg < .1).sum()), " below 5%:", int((lose_reg < .05).sum()))
pd.DataFrame([{"games": len(gs), "median_max_swing": gs.max_swing.median(), "p90_max_swing": gs.max_swing.quantile(.9), "share_pivot_final2": float((gs.pivot_inning_from_end <= 1).mean()), "games_with_flip_play": int(g1.shape[0] and cand.gid.nunique())}]).to_csv(OUT / "pivotal_summary_2025.csv", index=False)

# ---- season-sum sanity check: ledger sums vs the prior study's context-neutral batting+running runs
ps = pd.read_parquet(WARDATA / "player_season.parquet")
ps = ps[ps.season == 2025]
bat = L[L.role.isin(["bat", "run"])].groupby("player").we.sum().rename("ledger_off")
pa = ps.groupby("player")[["pa", "bat_lw_raa", "br_raa", "wpa_bat"]].sum()
m = pa.join(bat, how="inner")
m = m[m.pa >= 300]
m["neutral_runs"] = m.bat_lw_raa + m.br_raa
print("hitters n=", len(m), "corr(ledger offence, context-neutral bat+run runs)=", round(float(m.ledger_off.corr(m.neutral_runs)), 3), " corr with wpa_bat (their own whole-play batter WPA):", round(float(m.ledger_off.corr(m.wpa_bat)), 3))
pit = L[L.role == "pit"].groupby("player").we.sum().rename("ledger_pit")
pp = ps.groupby("player")[["bf", "pit_ctx"]].sum().join(pit, how="inner")
pp = pp[pp.bf >= 300]
print("pitchers n=", len(pp), "corr(ledger pitching, pit_ctx)=", round(float(pp.ledger_pit.corr(pp.pit_ctx)), 3))
# leaderboard of OUR ledger season totals
tot = L.groupby("player").we.sum()
top = tot.sort_values(ascending=False)
lb = pd.concat([top.head(10), top.tail(10)]).rename("ledger_wins").reset_index()
lb["name"] = lb.player.map(name)
lb[["name", "ledger_wins"]].round(2).to_csv(OUT / "leaderboard_ledger_2025.csv", index=False)
print(lb[["name", "ledger_wins"]].round(2).to_string())
# who is positive on a team: bar by role for a full-team season (sanity: sums to team wins above 0.5/game)
ts = L.groupby("team").we.sum()
tt = pd.read_parquet(WARDATA / "team_targets.parquet")
tt = tt[tt.season == 2025].set_index("team")
cmp = pd.DataFrame({"ledger_sum": ts}).join(tt[["w", "g"]])
cmp["wins_above_500"] = cmp.w - cmp.g / 2
print("team season: corr(ledger sum, wins - g/2)=", round(float(cmp.ledger_sum.corr(cmp.wins_above_500)), 4), " max abs diff", float((cmp.ledger_sum - cmp.wins_above_500).abs().max()))
