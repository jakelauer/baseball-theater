"""Choose the surface smoothness penalty on held-out games (fold 0 of the seeded 5-fold game split).
Run from worktree root. Variants tried are all printed (counted in RESULT.md)."""
import sys, time; sys.path.insert(0, 'poc/value-discovery/agents/zone-model')
from zm import *
d = pd.read_parquet(f'{SC}/taken.parquet', columns=['game_pk', 'plate_x', 'zn', 'stand', 'count', 'y'])
y = d.y.values.astype(float)
rng = np.random.default_rng(20261130); g = np.sort(d.game_pk.unique()); fm = dict(zip(g, rng.integers(0, 5, len(g)))); folds = d.game_pk.map(fm).values
X, P = zone_design(d); tr = folds != 0; b = None
for lam in [30, 3, 0.3]:
    t = time.time(); b = fit_surface(X[tr], y[tr], P, lam=lam, beta=b)
    print(f'lam {lam}: held-out deviance/pitch {deviance(y[~tr], X[~tr] @ b) / (~tr).sum():.5f}  ({time.time() - t:.0f}s)', flush=True)
