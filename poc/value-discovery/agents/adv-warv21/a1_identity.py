"""Adversary check 1: game-level identity  (offence leftover credited) + (defence mirror charged) = 0.
Independent of v21 code: reads war-v2's offence rows and v21's mirror tables only as data, and
re-derives the leftover per PA from the prior study's events (own arithmetic)."""
import pathlib, numpy as np, pandas as pd
AG = pathlib.Path("poc/value-discovery/agents")
xb = pd.read_parquet(AG/"war-v2/scratch/extras_bat.parquet")
mp = pd.read_parquet(AG/"war-v21/scratch/m_pit.parquet")
mf = pd.read_parquet(AG/"war-v21/scratch/m_fld.parquet")
mt = pd.read_parquet(AG/"war-v21/scratch/m_team.parquet")
# offence leftover credited per game, runner view (br_pa adv, br_dp dp, br_alone) = once each
off = (xb.br_pa + xb.br_dp + xb.br_alone).groupby([xb.gid, xb.team]).sum()
# which team's batters? defence team = opponent. map via games
g = pd.read_parquet(AG/"war-v2/scratch/games.parquet").set_index("gid")
off = off.reset_index(name="lo")
off["opp"] = np.where(off.team.values == g.hometeam.reindex(off.gid).values, g.visteam.reindex(off.gid).values, g.hometeam.reindex(off.gid).values)
off = off.groupby(["gid","opp"]).lo.sum()
# defence charged: pitcher-view pieces for battery plays (bst..bpko) counted once from pitcher rows; dp/err/of from pitcher+fielder rows; pots from team table
pit = mp[["dp","err","of","bst","bpocs","bwp","bpb","bpko"]].groupby([mp.gid, mp.team]).sum().sum(axis=1)
fld = mf[["dp","err","of"]].groupby([mf.gid, mf.team]).sum().sum(axis=1)
pot = mt.set_index(["gid","team"])[["m_pot","m_ipot"]].sum(axis=1)
ix = pot.index
dfn = pit.reindex(ix).fillna(0) + fld.reindex(ix).fillna(0) + pot
Mtot = mt.set_index(["gid","team"]).M
r1 = (dfn - Mtot).abs()
print("pieces handed out vs M, per game: max %.2e  (n games-sides %d)" % (r1.max(), len(r1)))
r2 = (dfn + off.reindex(ix).fillna(0)).abs()
print("defence mirror charged + opponent leftover credited, per game-side: max %.2e, mean %.2e" % (r2.max(), r2.mean()))
print("worst 5:"); print(r2.sort_values().tail(5))
print("league sum of mirror (uncentred) %.3f runs over %d seasons; leftover credited %.3f" % (dfn.sum(), mt.season.nunique(), off.sum()))
# fielders with no row (pieces dropped)? compare team pieces
print("pit rows 'bst'.. also in fielder pos2 view? fld cols used only dp/err/of ->", list(mf.columns))
