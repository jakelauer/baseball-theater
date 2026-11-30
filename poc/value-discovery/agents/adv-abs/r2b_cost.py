"""Adversarial rebuild (2b): value-function cost of a lost challenge, with controls.
Reads scratch/pitch26.parquet written by r2_cost.py.  For every team-game and inning 1-9 it records the challenges the team
held at the inning's start, the runs it LATER gained from its own overturns (rest of game) and the run value of all wrong
calls later made against it (what was there to fix).  Then
  B   cost(i) = V(i, r) - V(i, r-1)                                    (raw value function)
  B2  cost(i) = [cap(i, r) - cap(i, r-1)] x mean available(i)          (capture ratio; removes 'bad-umpire games')
  B3  B2 within team, averaged over teams                              (removes aggressive teams)
Each is averaged over the failed challenges where they actually happened (inning, challenges held before the failure).
Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r2b_cost.py"""
import pathlib, numpy as np, pandas as pd
ME = pathlib.Path("poc/value-discovery/agents/adv-abs"); rng = np.random.default_rng(12)
P = pd.read_parquet(ME / "scratch/pitch26.parquet")
P = P.sort_values(["game_pk", "at_bat_number", "pitch_number"])
# left at the start of each inning for each team = left before its first pitch of the inning, else carry from the replay:
# simpler and exact: left at inning start = 2 - failures in earlier innings (regulation; no refill before the 10th)
F = P[P.fail == 1].groupby(["game_pk", "team", "inning"]).size().rename("nf")
teams = pd.concat([P[["game_pk", "bat"]].rename(columns={"bat": "team"}), P[["game_pk", "fld"]].rename(columns={"fld": "team"})]).drop_duplicates()
S = teams.merge(pd.DataFrame({"inning": range(1, 10)}), how="cross")
S = S.merge(F.reset_index(), how="left", on=["game_pk", "team", "inning"]).fillna({"nf": 0}).sort_values(["game_pk", "team", "inning"])
S["left"] = 2 - (S.groupby(["game_pk", "team"]).nf.cumsum() - S.nf)
assert S.left.min() >= 0
gain = P[P.fixed == 1].groupby(["game_pk", "team", "inning"]).price.sum().rename("gain")
avail = P[P.wrong == 1].groupby(["game_pk", "team", "inning"]).price.sum().rename("avail")
S = S.join(gain, on=["game_pk", "team", "inning"]).join(avail, on=["game_pk", "team", "inning"]).fillna({"gain": 0, "avail": 0})
# future = this inning and later, including extra innings
ext = P[P.inning >= 10]
eg = ext[ext.fixed == 1].groupby(["game_pk", "team"]).price.sum(); ea = ext[ext.wrong == 1].groupby(["game_pk", "team"]).price.sum()
S = S.sort_values(["game_pk", "team", "inning"])
rev = S.iloc[::-1]
S["fg"] = rev.groupby(["game_pk", "team"]).gain.cumsum().iloc[::-1] + S.set_index(["game_pk", "team"]).index.map(eg).fillna(0).values
S["fa"] = rev.groupby(["game_pk", "team"]).avail.cumsum().iloc[::-1] + S.set_index(["game_pk", "team"]).index.map(ea).fillna(0).values
fl = P[(P.fail == 1) & (P.inning <= 9)].groupby(["inning", "left"]).size()   # where failures happened (left before failing)

def est(Sx):
    g = Sx.groupby(["inning", "left"]); V = g.fg.mean().unstack(); cap = (g.fg.sum() / g.fa.sum()).unstack(); A = Sx.groupby("inning").fa.mean()
    out = {}
    for k, (vv, nm) in enumerate(((V, "B"), (cap.mul(A, axis=0), "B2"))):
        c21 = vv[2] - vv[1]; c10 = vv[1] - vv[0]
        c21 = c21.reindex(range(1, 10)); c10 = c10.reindex(range(1, 10))
        c21[1] = c21[2]; c10[1] = c10[2] if not np.isnan(c10[2]) else c10[3]          # inning 1 has no one with fewer than 2: use inning 2
        c10 = c10.fillna(c10.dropna().iloc[0])
        avg = sum(fl.get((i, 2), 0) * c21[i] + fl.get((i, 1), 0) * c10[i] for i in range(1, 10)) / fl.sum()
        out[nm] = (c21, c10, avg)
    return out
E = est(S)
games = S.game_pk.unique(); Sg = S.set_index("game_pk"); BS = []
for _ in range(300):
    BS.append(est(Sg.loc[rng.choice(games, len(games))].reset_index()))
for nm in ("B", "B2"):
    c21, c10, avg = E[nm]; a = np.array([b[nm][2] for b in BS])
    lo21 = np.percentile([b[nm][0].values for b in BS], 2.5, axis=0); hi21 = np.percentile([b[nm][0].values for b in BS], 97.5, axis=0)
    lo10 = np.percentile([b[nm][1].values for b in BS], 2.5, axis=0); hi10 = np.percentile([b[nm][1].values for b in BS], 97.5, axis=0)
    print(f"\n{nm}: average cost per failed challenge (regulation failures, weighted where they happened) {avg:.4f} [{np.percentile(a,2.5):.4f}, {np.percentile(a,97.5):.4f}]")
    for j, i in enumerate(range(1, 10)):
        print(f"   inning {i}: first loss {c21[i]:.3f} [{lo21[j]:.3f}, {hi21[j]:.3f}]   last loss {c10[i]:.3f} [{lo10[j]:.3f}, {hi10[j]:.3f}]")
# B3: within team
res = []
for t, St in S.groupby("team"):
    e = est(St); res.append((t, e["B2"][2]))
r3 = pd.DataFrame(res, columns=["team", "avg"])
print(f"\nB3 (B2 within each team, mean over 30 teams): {r3.avg.mean():.4f}, SD over teams {r3.avg.std():.4f}")
print("failures by (inning, left before):", fl.unstack().to_dict())
# How the target's aggregate rule differs: it values the first loss only by the 'caution' gap at 1 left, never by the
# raised chance of being at 0 later.  Decompose B2 average into first and last losses
c21, c10, _ = E["B2"]
n2 = sum(fl.get((i, 2), 0) for i in range(1, 10)); n1 = sum(fl.get((i, 1), 0) for i in range(1, 10))
print(f"B2 mean cost of a FIRST loss {sum(fl.get((i,2),0)*c21[i] for i in range(1,10))/n2:.4f} (n {n2}); of a LAST loss {sum(fl.get((i,1),0)*c10[i] for i in range(1,10))/n1:.4f} (n {n1})")
# break-even under state cost: share of challenges whose overturn chance would need to exceed cost/(cost+price)
print("\nbreak-even confidence p* = cost/(cost+price) with B2 costs, inning 2, 0-0 and 3-2:")
price = pd.read_parquet(ME / "scratch/price.parquet").price
for i in (2, 5, 8):
    for (b, s) in ((0, 0), (3, 2)):
        v = price[(b, s)]; print(f"   inning {i} count {b}-{s}: first-loss p* {c21[i]/(c21[i]+v):.2f}, last-loss p* {c10[i]/(c10[i]+v):.2f}")
# observed overturn rate by inning group & left & count bucket (do players clear the bar by a lot?)
c = P[P.chal == 1].assign(ig=lambda z: pd.cut(z.inning, [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"]), hi=lambda z: z.price >= 0.2)
print("\nobserved overturn rate of challenges, by inning group x left (all counts):\n", c.groupby(["ig", "left"], observed=True).ot.agg(["size", "mean"]).round(3).unstack().to_string())
