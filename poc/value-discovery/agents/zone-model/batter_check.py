"""Is the batter effect 'reputation' or a zone-height measurement artifact? Fit the joint model with the
batter effect split into two: pitches in the upper half of his rulebook height (zn >= 0.5) and lower half.
A pure reputation effect has the same sign up and down; a mis-set sz_top/sz_bot gives opposite signs.
Also: correlation of the batter effect with his mean zone height in feet (sz_top - sz_bot).
Run from worktree root."""
import sys; sys.path.insert(0, 'poc/value-discovery/agents/zone-model')
from zm import *
S = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
LAMS = [30, 30, 30, 30]  # shared penalties from tune_effects.py
d = pd.read_parquet(f'{SC}/taken.parquet'); d = d[d.season == S].reset_index(drop=True)
y = d.y.values.astype(float); off = np.load(f'{SC}/off_{S}.npy')
cs = [pd.factorize(d[c])[0].astype(np.int64) for c in ['fielder_2', 'umphome', 'pitcher']]
bu, bl = pd.factorize(d.batter)
hi = (d.zn.values >= 0.5)
bh = (bu * 2 + hi).astype(np.int64)
th, _ = fit_effects(y, off, cs + [bh], LAMS)
tb = th[3]; nb = len(bl); tb = np.r_[tb, np.zeros(2 * nb - len(tb))].reshape(nb, 2)
n = np.bincount(bh, minlength=2 * nb).reshape(nb, 2)
ok = (n >= 300).all(1)
lo_, up_ = tb[ok, 0], tb[ok, 1]
print(f'batters with >=300 takes in each half-zone: {ok.sum()}')
print(f'corr(low-pitch effect, high-pitch effect) = {np.corrcoef(lo_, up_)[0, 1]:.3f}; SD low {lo_.std():.3f} high {up_.std():.3f}')
th2, _ = fit_effects(y, off, cs + [bu.astype(np.int64)], LAMS)
h = d.assign(b=bu, ht=d.sz_top - d.sz_bot, top=d.sz_top).groupby('b').agg(ht=('ht', 'mean'), top=('top', 'mean'), t=('y', 'size'))
h['eff'] = th2[3][h.index]
h = h[h.t >= 600]
print(f'n={len(h)} corr(batter effect, zone height ft) = {np.corrcoef(h.eff, h.ht)[0, 1]:.3f}; corr(effect, sz_top) = {np.corrcoef(h.eff, h.top)[0, 1]:.3f}')
# robustness: does the split (up/down) batter term change the catcher, umpire or pitcher effects?
dev1 = deviance(y, off + sum(t[c] for t, c in zip(th, cs + [bh])))
dev2 = deviance(y, off + sum(t[c] for t, c in zip(th2, cs + [bu.astype(np.int64)])))
print(f'in-sample deviance/pitch: single batter term {dev2 / len(y):.5f}, split term {dev1 / len(y):.5f}')
nc = np.bincount(cs[0])
for k, nm, mn in [(0, 'catcher', 4000), (1, 'umpire', 2000), (2, 'pitcher', 1000)]:
    nk = np.bincount(cs[k]); m = nk >= mn
    print(f'{nm}: corr of effects, single vs split batter term = {np.corrcoef(th[k][m], th2[k][m])[0, 1]:.3f}; SD ratio split/single {th[k][m].std() / th2[k][m].std():.3f} (n={m.sum()})')
