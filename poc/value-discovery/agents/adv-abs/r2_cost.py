"""Adversarial rebuild (2): challenges-remaining replay and the cost of a lost challenge, three ways.
  A  the target's aggregate rule, rebuilt (runs forgone to scarcity / failed challenges)
  B  an empirical value function: V(inning, challenges left at the inning's start) = mean runs a team later gains from
     its own overturns in the rest of that game.  Cost of losing one in inning i ~ V(i, r) - V(i, r-1).
  C  B within team: each team's own V differences, averaged (removes 'aggressive teams are the ones that run out').
Run from the worktree root: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r2_cost.py"""
import glob, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path("poc/value-discovery"); T = ROOT / "agents/abs-challenge/scratch"; ME = ROOT / "agents/adv-abs"
rng = np.random.default_rng(11)
P = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(T / "called2026/*.parquet")))], ignore_index=True)
P = P[P.description.isin(["ball", "blocked_ball", "called_strike"])].dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot"]).copy()
ch = pd.read_parquet(ME / "scratch/chal26.parquet")
P = P[P.game_pk.isin(set(ch.game_pk))]
P = P.merge(ch[["game_pk", "at_bat_number", "pitch_number", "role", "challenging_player_id", "original_isStrike_ump", "is_challengeABS_overturned"]], how="left", on=["game_pk", "at_bat_number", "pitch_number"])
P["chal"] = P.role.notna().astype(int); P["ot"] = P.is_challengeABS_overturned.fillna(0).astype(int)
P["final"] = (P.description == "called_strike").astype(int)
P["orig"] = np.where(P.ot == 1, 1 - P.final, P.final)
assert (P.chal.eq(1) & (P.orig != P.original_isStrike_ump)).sum() == 0
# my ABS verdict: ball (radius 1.45 in) touches the 17-in x [sz_bot, sz_top] rectangle at mid-plate
r = 1.45 / 12; hx = 8.5 / 12
dx = np.maximum(np.abs(P.plate_x) - hx, 0); dz = np.maximum(np.maximum(P.plate_z - P.sz_top, P.sz_bot - P.plate_z), 0)
P["absz"] = (np.hypot(dx, dz) <= r).astype(int)
P["wrong"] = (P.orig != P.absz).astype(int)
c = P[P.chal == 1]
print(f"my ABS verdict agrees with the challenge result on {((c.orig != c.absz) == (c.ot == 1)).mean():.4f} of {len(c)} challenges; wrong calls {P.wrong.sum()} ({P.wrong.mean():.2%})")
price = pd.read_parquet(ME / "scratch/price.parquet").price
P["price"] = price.reindex(pd.MultiIndex.from_arrays([P.balls, P.strikes])).values
top = P.inning_topbot == "Top"
P["bat"] = np.where(top, P.away_team, P.home_team); P["fld"] = np.where(top, P.home_team, P.away_team)
P["team"] = np.where(P.orig == 1, P.bat, P.fld)                    # side the call went against (may challenge it)
P = P.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)

# ---- replay, written from scratch: per game a dict team -> left; refill to 1 at the start of inning >= 10 if 0
left = np.empty(len(P), np.int8); g = P.game_pk.values; inn = P.inning.values; tm = P.team.values; fail = ((P.chal == 1) & (P.ot == 0)).values
H = P.home_team.values; A = P.away_team.values
start_state = []          # (game, team, inning, left at the inning's first pitch)
cur = None
for i in range(len(P)):
    if g[i] != cur:
        cur = g[i]; st = {H[i]: 2, A[i]: 2}; ci = 0
    if inn[i] != ci:
        for k in range(ci + 1, inn[i] + 1):
            if k >= 10:
                for t in st:
                    if st[t] == 0: st[t] = 1
            for t in st: start_state.append((cur, t, k, st[t]))
        ci = inn[i]
    left[i] = st[tm[i]]
    if fail[i]: st[tm[i]] -= 1
P["left"] = left
print("challenges made with 0 left (should be 0):", int(((P.chal == 1) & (P.left == 0)).sum()), "| negative states:", int((P.left < 0).sum()))
P["fixed"] = ((P.chal == 1) & (P.ot == 1)).astype(int); P["fail"] = fail.astype(int)
G = P.game_pk.nunique(); nf = int(P.fail.sum())
print(f"games {G}, failed challenges {nf}, called pitches with 0 left {(P.left==0).mean():.2%}")

# ---- A: the target's aggregate rule
P["ig"] = pd.cut(P.inning, [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"]).astype(str)
w = P[P.wrong == 1]
sh = w[w.left > 0].groupby(["ig", "left"]).apply(lambda z: (z.fixed * z.price).sum() / z.price.sum(), include_groups=False)
s1 = w.ig.map(sh.xs(1, level="left")); s2 = w.ig.map(sh.xs(2, level="left"))
f0 = (w.price * s1)[w.left == 0].sum(); f1 = (w.price * (s2 - s1))[w.left == 1].sum()
print(f"\nA (target's rule): forgone at 0 left {f0:.1f}, caution at 1 left {f1:.1f}, per failed challenge {(f0+f1)/nf:.4f}  [target: 78, 65, 0.029]")
# A, but with each TEAM's own capture shares (aggressive teams are the ones that run out)
tsh = w[w.left > 0].groupby(["team", "ig", "left"]).apply(lambda z: (z.fixed * z.price).sum() / z.price.sum(), include_groups=False)
k1 = pd.MultiIndex.from_arrays([w.team, w.ig, np.ones(len(w), int)]); k2 = pd.MultiIndex.from_arrays([w.team, w.ig, np.full(len(w), 2)])
ts1 = pd.Series(tsh.reindex(k1).values, index=w.index).fillna(s1); ts2 = pd.Series(tsh.reindex(k2).values, index=w.index).fillna(s2)
g0 = (w.price * ts1)[w.left == 0].sum(); g1 = (w.price * (ts2 - ts1))[w.left == 1].sum()
print(f"A with team-specific capture shares: forgone at 0 {g0:.1f}, caution {g1:.1f}, per failed challenge {(g0+g1)/nf:.4f}")

# ---- B: value function on inning starts
S = pd.DataFrame(start_state, columns=["game_pk", "team", "inning", "left"])
gain = P[P.fixed == 1].groupby(["game_pk", "team", "inning"]).price.sum().rename("gain").reset_index()
S = S.merge(gain, how="left", on=["game_pk", "team", "inning"]).fillna({"gain": 0})
S = S.sort_values(["game_pk", "team", "inning"])
S["future"] = S.iloc[::-1].groupby(["game_pk", "team"]).gain.cumsum().iloc[::-1]
S = S[S.inning <= 9]
V = S.groupby(["inning", "left"]).future.agg(["size", "mean"]).unstack("left")
print("\nB: V(inning, left) = mean runs a team still gains from its own overturns from this inning on (n in brackets)")
for i in range(1, 10):
    row = V.loc[i]; print(f"  inning {i}: " + "  ".join(f"left {k}: {row[('mean', k)]:.3f} [{int(row[('size', k)]) if not np.isnan(row[('size', k)]) else 0}]" for k in (2, 1, 0)))
games = S.game_pk.unique()
def costs(Sx):
    v = Sx.groupby(["inning", "left"]).future.mean().unstack("left")
    return (v[2] - v[1]), (v[1] - v[0])
c21, c10 = costs(S)
B = []
for _ in range(400):
    gs = rng.choice(games, len(games)); idx = pd.Index(gs)
    Sb = S.set_index("game_pk").loc[idx].reset_index(); a, b = costs(Sb); B.append(pd.concat([a, b], axis=1).values)
B = np.array(B); lo = np.nanpercentile(B, 2.5, axis=0); hi = np.nanpercentile(B, 97.5, axis=0)
print("  cost of a lost challenge by inning (V difference) [95% bootstrap over games]:")
for j, i in enumerate(c21.index):
    print(f"    inning {i}: first (2->1) {c21[i]:.3f} [{lo[j,0]:.3f}, {hi[j,0]:.3f}]   last (1->0) {c10[i]:.3f} [{lo[j,1]:.3f}, {hi[j,1]:.3f}]")
# weight the V-differences by where failures actually happened
Fl = P[P.fail == 1]; Fl = Fl[Fl.inning <= 9]
wt = Fl.groupby(["inning", "left"]).size()
num = sum(wt.get((i, 2), 0) * c21[i] + wt.get((i, 1), 0) * c10[i] for i in range(1, 10)); den = wt.sum()
bw = [sum(wt.get((i, 2), 0) * B[k, i - 1, 0] + wt.get((i, 1), 0) * B[k, i - 1, 1] for i in range(1, 10)) / den for k in range(len(B))]
print(f"  B average cost per failed challenge (regulation), weighted by where they were lost: {num/den:.4f} [{np.percentile(bw,2.5):.4f}, {np.percentile(bw,97.5):.4f}]")
# B is biased: teams that START an inning with fewer challenges lost them earlier, i.e. are more aggressive challengers.
# C: within team.  each team's own V differences, then average over teams weighted by its failures
cc = []
for t, St in S.groupby("team"):
    v = St.groupby(["inning", "left"]).future.agg(["mean", "size"]).unstack("left")
    for i in range(2, 10):
        if i not in v.index: continue
        n2, n1, n0 = (v[("size", k)].get(i, 0) if ("size", k) in v.columns else 0 for k in (2, 1, 0))
        m2, m1, m0 = (v[("mean", k)].get(i, np.nan) if ("mean", k) in v.columns else np.nan for k in (2, 1, 0))
        cc.append((t, i, m2 - m1 if min(n2, n1) >= 5 else np.nan, m1 - m0 if min(n1, n0) >= 5 else np.nan))
cc = pd.DataFrame(cc, columns=["team", "inning", "c21", "c10"])
ci = cc.groupby("inning")[["c21", "c10"]].mean()
print("\nC: within-team V differences, mean over teams (innings 2-9; teams with 5+ team-games in both states):")
print(ci.round(3).T.to_string())
num = sum(wt.get((i, 2), 0) * ci.c21.get(i, np.nan) + wt.get((i, 1), 0) * ci.c10.get(i, np.nan) for i in range(2, 10))
den = sum(wt.get((i, k), 0) for i in range(2, 10) for k in (1, 2))
print(f"  C average cost per failed challenge (innings 2-9): {num/den:.4f}")

# ---- selection check: are the teams that run out early the aggressive ones?
tg = P.groupby(["game_pk", "team"]).agg(chal=("chal", "sum"), fails=("fail", "sum"))
rate = P.groupby("team").chal.sum() / P[P.left > 0].groupby("team").size()
early0 = S[(S.inning == 5)].assign(out=lambda z: z.left == 0).groupby("team").out.mean()
print(f"\nteams: challenge rate per opportunity vs share of games out of challenges by the 5th: r = {np.corrcoef(rate[early0.index], early0)[0,1]:.2f}")
# within the same state, do teams holding 1 challenge at a rate like teams holding 2?  (caution check, same inning group)
o = P[P.left > 0]
print("challenge rate on WRONG calls by inning group and challenges left:\n", (100 * o[o.wrong == 1].groupby(["ig", "left"]).chal.mean()).round(1).unstack().to_string())
print("challenge rate on CORRECT calls:\n", (100 * o[o.wrong == 0].groupby(["ig", "left"]).chal.mean()).round(2).unstack().to_string())
P[["game_pk", "at_bat_number", "pitch_number", "game_date", "inning", "balls", "strikes", "batter", "pitcher", "fielder_2", "stand", "plate_x", "plate_z", "sz_top", "sz_bot",
   "bat", "fld", "team", "chal", "ot", "role", "challenging_player_id", "orig", "final", "absz", "wrong", "price", "left", "fixed", "fail"]].to_parquet(ME / "scratch/pitch26.parquet")
