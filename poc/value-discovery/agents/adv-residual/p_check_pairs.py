"""Adversarial check of residual-player P-R1 on its own pairs table (its scratch output, read-only).
Questions: (a) does the 'context explains 55%' closure come from stayers' r falling or movers' r rising;
(b) for movers, does the change in each context term predict the change in value with slope 1 (it should, if
the term is real context that the player leaves behind); (c) collinearity among context changes at a move."""
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
P = "../residual-player/scratch/pairs_pitcher_%s.parquet"
def r(a, b): return np.corrcoef(a, b)[0, 1]
for comp in ("last", "last_nb"):
	p = pd.read_parquet(P % comp)
	steps = ["park", "opp", "role", "defence"]
	adj = p.raw - p[steps].sum(1); adjn = p.raw_n - p[[s + "_n" for s in steps]].sum(1)
	mv = p.mover.to_numpy()
	rs0, rm0 = r(p.raw[~mv], p.raw_n[~mv]), r(p.raw[mv], p.raw_n[mv])
	rs1, rm1 = r(adj[~mv], adjn[~mv]), r(adj[mv], adjn[mv])
	g0 = rs0 - rm0; g1 = rs1 - rm1
	print(f"\n== pitchers {comp}: n stay {(~mv).sum()} move {mv.sum()}")
	print(f"raw r stay {rs0:.3f} move {rm0:.3f} gap {g0:.3f}; after 4 context steps stay {rs1:.3f} move {rm1:.3f} gap {g1:.3f}; share {1-g1/g0:.2f}")
	print(f"  closure from stayers falling: {(rs0-rs1)/g0:.2f}, from movers rising: {(rm1-rm0)/g0:.2f}")
	# (b) movers: regress change in value (raw minus park/opp, i.e. before role/defence) on change in each step
	q = p[mv]
	base = (q.raw_n - q.park_n - q.opp_n) - (q.raw - q.park - q.opp)
	for s in ("role", "defence"):
		dz = (q[s + "_n"] - q[s]).to_numpy(); y = base.to_numpy()
		bs = []
		for _ in range(1000):
			i = rng.integers(0, len(q), len(q)); bs.append(np.cov(y[i], dz[i])[0, 1] / dz[i].var())
		b = np.cov(y, dz)[0, 1] / dz.var()
		print(f"  movers: slope of value change on change in {s} term = {b:.2f} (95% {np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}); expected 1 if real context; SD of change {dz.std():.4f}")
	# joint slope
	X = np.column_stack([np.ones(len(q))] + [(q[s + "_n"] - q[s]).to_numpy() for s in ("park", "role", "defence")])
	y = ((q.raw_n - q.opp_n) - (q.raw - q.opp)).to_numpy()
	beta = np.linalg.lstsq(X, y, rcond=None)[0]
	print("  movers joint slopes (park, role, defence):", np.round(beta[1:], 2))
	C = np.corrcoef(X[:, 1:].T); print("  corr of context changes (park, role, defence):", np.round(C[np.triu_indices(3, 1)], 2))
	# stayers: persistence of the defence term itself
	print(f"  stayers: year-to-year r of the defence term {r(p.defence[~mv], p.defence_n[~mv]):.2f}; of role {r(p.role[~mv], p.role_n[~mv]):.2f}")
	# placebo: does subtracting a persistent term uncorrelated with the player's own value lower stayer r? replace defence with shuffled-within-era copy that keeps stayer persistence
