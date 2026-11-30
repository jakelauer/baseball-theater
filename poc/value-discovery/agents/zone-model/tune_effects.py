"""One set of effect penalties for both seasons: held-out deviance (odd days -> even days and reverse),
summed over 2024 and 2025, on a small shared grid. Also prints, per grid point, the sensitivity of the
catcher/pitcher split: catcher SD (runs, 4,000+ takes) and the pitcher share of the raw catcher-only
variance. Needs scratch/off_<season>.npy from fit.py. Run from worktree root."""
import sys, itertools; sys.path.insert(0, 'poc/value-discovery/agents/zone-model')
from zm import *
D = {}
for S in (2024, 2025):
    d = pd.read_parquet(f'{SC}/taken.parquet'); d = d[d.season == S].reset_index(drop=True)
    y = d.y.values.astype(float); off = np.load(f'{SC}/off_{S}.npy')
    cds = [pd.factorize(d[c])[0].astype(np.int64) for c in ['fielder_2', 'umphome', 'pitcher', 'batter']]
    rv = run_values(d).reindex(d['count']).values
    D[S] = (y, off, cds, (d.game_date.dt.day % 2 == 1).values, rv)
rows = []
for lc, lu, lp, lb in itertools.product([30, 90, 270], [30, 90], [10, 30, 90], [10, 30]):
    lams = [lc, lu, lp, lb]; dev = 0.0; n = 0; info = []
    for S, (y, off, cds, odd, rv) in D.items():
        for a in (odd, ~odd):
            th, _ = fit_effects(y[a], off[a], [c[a] for c in cds], lams)
            e = off[~a].copy()
            for t, c in zip(th, cds):
                tt = np.zeros(c.max() + 1); tt[:len(t)] = t; e += tt[c[~a]]
            dev += deviance(y[~a], e); n += (~a).sum()
        th, _ = fit_effects(y, off, cds, lams)
        sh, p0, p1 = split_credit(off, [t[c] for t, c in zip(th, cds)])
        cat = pd.DataFrame({'c': cds[0], 'cat': sh[0] * rv, 'pit': sh[2] * rv, 'nv': (y - p0) * rv, 't': 1}).groupby('c').sum()
        cat['cat'] -= cat.t * (sh[0] * rv).mean(); cat['pit'] -= cat.t * (sh[2] * rv).mean()
        c2 = cat[cat.t >= 2000]
        info.append((S, cat[cat.t >= 4000].cat.std(), np.cov(c2.nv, c2.pit)[0, 1] / c2.nv.var(), np.cov(c2.nv, c2.cat)[0, 1] / c2.nv.var()))
    rows.append(lams + [dev / n] + [v for i in info for v in i[1:]])
    print(lams, f'{dev / n:.6f}', ' '.join(f'{S}: catSD {a:.2f} pit_share {b:.3f} cat_share {c:.3f}' for S, a, b, c in info), flush=True)
r = pd.DataFrame(rows, columns=['c', 'u', 'p', 'b', 'dev', 'sd24', 'pit24', 'cat24', 'sd25', 'pit25', 'cat25']).sort_values('dev')
r.round(5).to_csv(f'{OUTD}/tune_effects.csv', index=False)
print('best', r.iloc[0].to_dict())
