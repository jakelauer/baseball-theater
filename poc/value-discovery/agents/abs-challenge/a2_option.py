"""What is a challenge in hand worth? Cost of a lost challenge, estimated from what scarcity actually cost teams in 2026.
v = lab count price of the wrong call; 'capture share' = price-weighted share of wrong calls against a team that it fixed."""
import numpy as np, pandas as pd
from common import *
from lib import RNG
d = load2026(); G = d.game_pk.nunique()
w = d[d.wrong == 1]
cap = w[w.rem > 0].groupby(["ing", "rem"]).apply(lambda g: pd.Series({"wrong": len(g), "runs_avail": g.price.sum(), "share_fixed": g.fixed.mean(), "run_share_fixed": (g.fixed * g.price).sum() / g.price.sum()}))
print("capture of wrong calls by inning group and challenges remaining\n", cap.round(3).to_string())
tg = d.groupby(["game_pk", "agg_team"])
print("\nteam-games:", tg.ngroups, "| ended regulation with 0 left:", end=" ")
last = d[d.inning <= 9].sort_values(["game_pk", "at_bat_number", "pitch_number"]).groupby(["game_pk", "agg_team"]).agg(minrem=("rem", "min"), fails=("fail", "sum"))
print(f"{(last.minrem == 0).mean():.3f}; lost at least one: {(last.fails >= 1).mean():.3f}; mean failed challenges per team-game {last.fails.mean():.2f}")
z = d[d.rem == 0]
print(f"called pitches against a team with none left: {len(z)} ({len(z)/len(d):.2%}); wrong calls among them {z.wrong.sum()} ({z.wrong.sum()/G:.2f}/game), price {z[z.wrong==1].price.sum():.0f} runs")
# counterfactual capture: what a team with r+1 challenges would have fixed (inning-group specific shares)
s = cap.run_share_fixed
w = w.assign(s1=w.ing.map(s.xs(1, level="rem")), s2=w.ing.map(s.xs(2, level="rem")))
forgone0 = (w[w.rem == 0].price * w[w.rem == 0].s1).sum()               # had they still held one
forgone1 = (w[w.rem == 1].price * (w[w.rem == 1].s2 - w[w.rem == 1].s1)).sum()   # caution while holding the last one
fails = int(d.fail.sum()); f10 = int(((d.fail == 1) & (d.rem == 1)).sum()); f21 = fails - f10
print(f"\nfailed challenges {fails}: {f21} took a team from 2 to 1, {f10} from 1 to 0")
print(f"runs forgone while out of challenges (would-have-fixed at the 1-left rate): {forgone0:.0f}")
print(f"runs forgone to caution while holding the last one (2-left rate minus 1-left rate): {forgone1:.0f}")
print(f"=> average cost per failed challenge: {(forgone0+forgone1)/fails:.3f} runs  (last challenge: {forgone0/f10:.3f}; first: {forgone1/f21:.3f} plus its share of the risk of running out)")
# direct: for each failure, the runs later forgone in that game
d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
d["s1"] = d.ing.map(s.xs(1, level="rem")); d["s2"] = d.ing.map(s.xs(2, level="rem"))
d["fg"] = np.where(d.wrong == 1, np.where(d.rem == 0, d.price * d.s1, np.where(d.rem == 1, d.price * (d.s2 - d.s1), 0)), 0)
d["fg0"] = np.where((d.wrong == 1) & (d.rem == 0), d.price * d.s1, 0)
rev = d.iloc[::-1]
d["fut0"] = (rev.groupby(["game_pk", "agg_team"]).fg0.cumsum() - rev.fg0).iloc[::-1]     # forgone-at-zero strictly after this pitch
F = d[d.fail == 1]
print("\ncost of losing the LAST challenge, by inning it was lost (mean runs forgone afterwards), with n:")
t = F[F.rem == 1].groupby("inning").fut0.agg(["size", "mean"]).round(3); print(t[t.index <= 9].T.to_string())
tot = d.groupby(["game_pk", "agg_team"]).fg.sum()
bs = [tot.sample(len(tot), replace=True, random_state=int(RNG.integers(1 << 31))).sum() / fails for _ in range(1000)]
print(f"average cost per failed challenge {tot.sum()/fails:.3f} runs, 95% bootstrap over team-games [{np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}]")
print(f"season total forgone to scarcity: {tot.sum():.0f} runs league-wide = {tot.sum()/30:.1f} per team; overturn gains: {(d.fixed*d.price).sum():.0f} runs league-wide")
pd.Series({"cost_per_fail": tot.sum() / fails, "cost_last": forgone0 / f10}).to_json(OUT / "option_cost.json")
