"""Main run for one season: zone surface (cross-fitted), joint catcher/umpire/pitcher/batter effects,
run credit, reliability, catcher-only comparison, teammate invariance, movers, team totals, leaderboards.

Pre-declared holdout (only recent seasons exist, so the 1998-2014 fit rule cannot apply):
  - surface: 5-fold split by game (seeded); every pitch is scored by a surface fitted on other games.
  - effect penalties: fit on odd calendar days, scored on even days, and the reverse; averaged.
  - reliability: effects fitted separately on odd-day and even-day games, correlated across players.
Run from worktree root:  python3 poc/value-discovery/agents/zone-model/fit.py 2025
"""
import sys, json, time; sys.path.insert(0, 'poc/value-discovery/agents/zone-model')
from zm import *
import os

SEASON = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
# optional fixed penalties 'c,u,p,b' (chosen on both seasons by tune_effects.py); otherwise tuned on this season
FIXED = [float(v) for v in sys.argv[2].split(',')] if len(sys.argv) > 2 else None
SURF_LAM = 0.3  # chosen in tune_surface.py (30, 3, 0.3 tried)
os.makedirs(OUTD, exist_ok=True)
T0 = time.time()
def log(*a):
    print(f'[{time.time() - T0:5.0f}s]', *a, flush=True)

d = pd.read_parquet(f'{SC}/taken.parquet')
d = d[d.season == SEASON].reset_index(drop=True)
y = d.y.values.astype(float)
names = pd.read_parquet(f'{SC}/names.parquet')
mlbam = dict(zip(names.key_mlbam.dropna().astype(np.int64), names.name[names.key_mlbam.notna()]))
retro = dict(zip(names.key_retro.dropna(), names.name[names.key_retro.notna()]))

# ---- 1. surface, cross-fitted by game
off_path = f'{SC}/off_{SEASON}.npy'
if os.path.exists(off_path):
    off = np.load(off_path)
else:
    rng = np.random.default_rng(20261130); g = np.sort(d.game_pk.unique()); fm = dict(zip(g, rng.integers(0, 5, len(g))))
    off = crossfit_surface(d, y, d.game_pk.map(fm).values, lam=SURF_LAM); np.save(off_path, off)
log('surface done; out-of-fold deviance/pitch', deviance(y, off) / len(y), ' called-strike rate', y.mean(), ' mean p0', (1 / (1 + np.exp(-off))).mean())

# ---- 2. run value of strike vs ball by count
rv = run_values(d); d['rv'] = rv.reindex(d['count']).values
log('run value strike-vs-ball by count (b*3+s):', rv.round(3).to_dict())

# ---- 3. codes
fac_names = ['catcher', 'umpire', 'pitcher', 'batter']
cols = ['fielder_2', 'umphome', 'pitcher', 'batter']
codes, labels = [], []
for c in cols:
    f, u = pd.factorize(d[c]); codes.append(f.astype(np.int64)); labels.append(np.asarray(u))
odd = (d.game_date.dt.day % 2 == 1).values


def heldout_dev(lams):
    tot = 0.0
    for a in (odd, ~odd):
        th, _ = fit_effects(y[a], off[a], [c[a] for c in codes], lams)
        e = off[~a].copy()
        for t, c in zip(th, codes):
            cc = c[~a]; tt = np.zeros(c.max() + 1); tt[:len(t)] = t; e += tt[cc]
        tot += deviance(y[~a], e)
    return tot / len(y)

# ---- 4. tune penalties (all variants logged)
tune = []
base_dev = deviance(y, off) / len(y)
best = None
for lam in [10, 30, 100, 300, 1000]:
    v = heldout_dev([lam] * 4); tune.append(({'all': lam}, v)); log('lam all', lam, f'{v:.6f}  (surface only {base_dev:.6f})')
    if best is None or v < best[1]:
        best = ([lam] * 4, v)
lams = list(best[0])
for k in range(4):
    for mult in (1 / 3, 3):
        cand = list(lams); cand[k] = lams[k] * mult
        v = heldout_dev(cand); tune.append(({fac_names[k]: cand[k]}, v)); log('lam', fac_names[k], cand[k], f'{v:.6f}')
        if v < best[1]:
            best = (cand, v); lams = cand
lams = best[0] if FIXED is None else FIXED
log('season-tuned', best[0], '; used' + (' FIXED' if FIXED else ''), 'penalties', dict(zip(fac_names, lams)), 'held-out dev', best[1])
log('implied effect SD on logit scale (1/sqrt(lam)):', {n: round(1 / np.sqrt(l), 3) for n, l in zip(fac_names, lams)})


# ---- 5. full fit and credit
def credits(mask, lams_, cds=None):
    cds = codes if cds is None else cds
    th, eta = fit_effects(y[mask], off[mask], [c[mask] for c in cds], lams_)
    contrib = [t[c[mask]] for t, c in zip(th, cds)]
    shares, p0, p1 = split_credit(off[mask], contrib)
    r = d.rv.values[mask]
    # each party's credit is centred to zero per take over the fitted pitches (an average catcher = 0);
    # the centring shifts move into the unexplained remainder, so every pitch still conserves exactly:
    # naive = catcher + umpire + pitcher + batter + noise
    out = pd.DataFrame({f'{n}_runs': s * r - np.mean(s * r) for n, s in zip(fac_names[:len(cds)], shares)})
    out['naive_runs'] = (y[mask] - p0) * r              # strikes above the surface, all given to the catcher
    out['noise_runs'] = out['naive_runs'] - out[[f'{n}_runs' for n in fac_names[:len(cds)]]].sum(axis=1)  # luck; stays with the play
    out['takes'] = 1
    return th, out


th, cr = credits(np.ones(len(d), bool), lams)
cr = pd.concat([d[['fielder_2', 'umphome', 'pitcher', 'batter', 'fld_team', 'game_date']], cr], axis=1)
cr['bat_team'] = np.where(d.inning_topbot == 'Top', d.away_team, d.home_team)
tot = cr[[f'{n}_runs' for n in fac_names] + ['naive_runs', 'noise_runs']].sum()
log('league sums of credit (runs, defence view):', tot.round(1).to_dict())

res = {'season': SEASON, 'takes': int(len(d)), 'lams': dict(zip(fac_names, lams)), 'tune': [[str(a), b] for a, b in tune], 'rv': rv.to_dict()}


def per(col, key, name_map):
    g = cr.groupby(key).agg(takes=('takes', 'sum'), runs=(col, 'sum'), naive=('naive_runs', 'sum'), **{f'{n}': (f'{n}_runs', 'sum') for n in fac_names})
    g['name'] = [name_map.get(i, str(i)) for i in g.index]
    return g


cat = per('catcher_runs', 'fielder_2', mlbam)
ump = per('umpire_runs', 'umphome', retro)
pit = per('pitcher_runs', 'pitcher', mlbam)
bat = per('batter_runs', 'batter', mlbam)
for nm, t in [('catcher', cat), ('umpire', ump), ('pitcher', pit), ('batter', bat)]:
    t.to_parquet(f'{SC}/{nm}_{SEASON}.parquet')

# spread in runs per season
reg = cat[cat.takes >= 4000]
res['catcher_sd_runs_regulars'] = float(reg.runs.std()); res['n_catcher_regulars'] = int(len(reg))
res['catcher_sd_runs_per8000'] = float((reg.runs / reg.takes * 8000).std())
res['catcher_sd_naive_regulars'] = float(reg.naive.std())
res['catcher_range'] = [float(reg.runs.min()), float(reg.runs.max())]
for nm, t, mn in [('umpire', ump, 2000), ('pitcher', pit, 1000), ('batter', bat, 1000)]:
    s = t[t.takes >= mn]; res[f'{nm}_sd_runs'] = float(s.runs.std()); res[f'n_{nm}'] = int(len(s))
log('catcher regulars (>=4000 takes):', len(reg), 'SD runs', round(reg.runs.std(), 2), 'naive SD', round(reg.naive.std(), 2))

# ---- 6. what the naive catcher-only number is made of (per catcher, >=2000 takes)
c2 = cat[cat.takes >= 2000].copy()
c2['noise'] = cr.groupby('fielder_2').noise_runs.sum().reindex(c2.index)
vn = c2.naive.var()
res['naive_share'] = {k: float(np.cov(c2.naive, c2[k])[0, 1] / vn) for k in fac_names + ['noise']}
res['corr_naive_joint'] = float(np.corrcoef(c2.naive, c2.catcher)[0, 1]); res['n_naive_cmp'] = int(len(c2))
log('share of naive catcher-only variance by source:', {k: round(v, 3) for k, v in res['naive_share'].items()}, 'corr naive vs joint', round(res['corr_naive_joint'], 3))
# catcher-only ridge model (same penalty as the joint catcher term) for a fairer "simple" comparison
th_c, cr_c = credits(np.ones(len(d), bool), [lams[0]], cds=[codes[0]])
cr_c['fielder_2'] = d.fielder_2.values
co = cr_c.groupby('fielder_2').catcher_runs.sum().reindex(c2.index)
res['catcher_only_ridge'] = {'sd_regulars': float(co.reindex(reg.index).std()), 'corr_with_joint': float(np.corrcoef(co, c2.catcher)[0, 1]),
                             'slope_joint_on_only': float(np.polyfit(co, c2.catcher, 1)[0])}
log('catcher-only ridge vs joint', res['catcher_only_ridge'])

# ---- 7. reliability: odd vs even days, joint effects and naive
rel = {}
halves = []
for a in (odd, ~odd):
    _, o = credits(a, lams)
    o = pd.concat([d.loc[a, ['fielder_2', 'umphome', 'pitcher', 'batter']].reset_index(drop=True), o], axis=1)
    halves.append(o)
for nm, key, mn in [('catcher', 'fielder_2', 1000), ('umpire', 'umphome', 1000), ('pitcher', 'pitcher', 400), ('batter', 'batter', 400)]:
    A = [h.groupby(key).agg(t=('takes', 'sum'), r=(f'{nm}_runs', 'sum'), nv=('naive_runs', 'sum')) for h in halves]
    m = A[0].join(A[1], lsuffix='0', rsuffix='1', how='inner'); m = m[(m.t0 >= mn) & (m.t1 >= mn)]
    r0 = m.r0 / m.t0; r1 = m.r1 / m.t1  # runs per take (rate), so playing-time differences do not inflate r
    n0 = m.nv0 / m.t0; n1 = m.nv1 / m.t1
    rel[nm + '_joint_minus_naive'] = boot_corr_diff(r0.values, r1.values, n0.values, n1.values)
    rel[nm] = {'n': int(len(m)), 'min_takes_each_half': mn, 'joint_rate_r': boot_corr(r0.values, r1.values), 'naive_rate_r': boot_corr(n0.values, n1.values)}
    log('odd/even reliability', nm, rel[nm])
res['reliability'] = rel

# ---- 8. teammate invariance: split each catcher's pitches by a seeded random half of PITCHERS
rng = np.random.default_rng(7)
pu = np.unique(codes[2]); grp = rng.integers(0, 2, len(pu)); pg = grp[codes[2]] == 1
inv = []
for a in (pg, ~pg):
    _, o = credits(a, lams)
    o['fielder_2'] = d.fielder_2.values[a]
    inv.append(o.groupby('fielder_2').agg(t=('takes', 'sum'), r=('catcher_runs', 'sum'), nv=('naive_runs', 'sum')))
inv_c = []
for a in (pg, ~pg):  # same split for the catcher-only ridge (same penalty), the fair 'simple' comparison
    _, o = credits(a, [lams[0]], cds=[codes[0]])
    o['fielder_2'] = d.fielder_2.values[a]
    inv_c.append(o.groupby('fielder_2').agg(r=('catcher_runs', 'sum')))
m = inv[0].join(inv[1], lsuffix='0', rsuffix='1', how='inner')
m = m.join(inv_c[0].rename(columns={'r': 'c0'})).join(inv_c[1].rename(columns={'r': 'c1'}))
m = m[(m.t0 >= 1000) & (m.t1 >= 1000)]
res['pitcher_split_invariance'] = {'n': int(len(m)), 'joint_rate_r': boot_corr((m.r0 / m.t0).values, (m.r1 / m.t1).values),
                                   'naive_rate_r': boot_corr((m.nv0 / m.t0).values, (m.nv1 / m.t1).values),
                                   'catcher_only_ridge_rate_r': boot_corr((m.c0 / m.t0).values, (m.c1 / m.t1).values),
                                   'joint_minus_catcher_only_r': boot_corr_diff((m.r0 / m.t0).values, (m.r1 / m.t1).values, (m.c0 / m.t0).values, (m.c1 / m.t1).values),
                                   'catcher_only_mean_abs_gap_per8000': float(((m.c0 / m.t0 - m.c1 / m.t1).abs() * 8000).mean()),
                                   'joint_mean_abs_gap_per8000': float(((m.r0 / m.t0 - m.r1 / m.t1).abs() * 8000).mean()),
                                   'naive_mean_abs_gap_per8000': float(((m.nv0 / m.t0 - m.nv1 / m.t1).abs() * 8000).mean())}
log('pitcher-split invariance', res['pitcher_split_invariance'])

# ---- 9. movers: catcher x team effects; does the effect travel?
ct, ctl = pd.factorize(pd.Series(list(zip(d.fielder_2, d.fld_team))))
thm, crm = credits(np.ones(len(d), bool), lams, cds=[ct.astype(np.int64)] + codes[1:])
crm['ct'] = ct
st = crm.groupby('ct').agg(t=('takes', 'sum'), r=('catcher_runs', 'sum'), nv=('naive_runs', 'sum'))
st['catcher'] = [ctl[i][0] for i in st.index]; st['team'] = [ctl[i][1] for i in st.index]
st['first'] = d.groupby(ct).game_date.min().reindex(st.index).values
st = st[st.t >= 300].sort_values(['catcher', 'first'])
mv = st[st.catcher.duplicated(keep=False)]
rows = []
for cid, g in mv.groupby('catcher'):
    g = g.sort_values('first')
    rows.append({'catcher': mlbam.get(cid, str(cid)), 'teams': '->'.join(g.team), 'takes': list(g.t.astype(int)),
                 'runs_per8000': list((g.r / g.t * 8000).round(1)), 'naive_per8000': list((g.nv / g.t * 8000).round(1))})
res['movers'] = rows
if len(rows) >= 3:
    a = np.array([r['runs_per8000'][0] for r in rows]); b = np.array([r['runs_per8000'][-1] for r in rows])
    an = np.array([r['naive_per8000'][0] for r in rows]); bn = np.array([r['naive_per8000'][-1] for r in rows])
    res['movers_r'] = {'n': len(rows), 'joint': boot_corr(a, b), 'naive': boot_corr(an, bn)}
log('movers', res.get('movers_r'), rows)

# ---- 10. team totals: framing moved from pitchers to catchers (within team); umpire context per team
tm = cr.groupby('fld_team').agg(catcher_framing=('catcher_runs', 'sum'), naive=('naive_runs', 'sum'), ump_def=('umpire_runs', 'sum'), pitcher=('pitcher_runs', 'sum'))
tm['ump_off'] = cr.groupby('bat_team').umpire_runs.sum().reindex(tm.index)
tm['ump_net'] = tm.ump_def - tm.ump_off  # runs the team's games' plate umpires saved it, net of what they saved its opponents
tm['bat_rep_off'] = -cr.groupby('bat_team').batter_runs.sum().reindex(tm.index)
res['team'] = {'sd_catcher_framing': float(tm.catcher_framing.std()), 'range_catcher_framing': [float(tm.catcher_framing.min()), float(tm.catcher_framing.max())],
               'sd_ump_net': float(tm.ump_net.std()), 'range_ump_net': [float(tm.ump_net.min()), float(tm.ump_net.max())],
               'sd_pitcher': float(tm.pitcher.std()), 'sd_bat_rep_off': float(tm.bat_rep_off.std())}
tm.round(2).to_csv(f'{OUTD}/team_{SEASON}.csv')
log('team', res['team'])

# ---- 11. leaderboards (our stat only)
def board(t, mn, col='runs', sign=1, extra=()):
    s = t[t.takes >= mn].copy(); s['val'] = sign * s[col]
    s = s.sort_values('val', ascending=False)
    keep = ['name', 'takes', 'val'] + list(extra)
    return pd.concat([s.head(10)[keep].assign(end='top'), s.tail(10)[keep].assign(end='bottom')])

cat['pitcher_part'] = cat['pitcher']; cat['umpire_part'] = cat['umpire']
board(cat, 2000, extra=('naive', 'pitcher_part', 'umpire_part')).round(1).to_csv(f'{OUTD}/lb_catcher_{SEASON}.csv', index=False)
board(ump, 2000).round(1).to_csv(f'{OUTD}/lb_umpire_{SEASON}.csv', index=False)
board(pit, 1000).round(1).to_csv(f'{OUTD}/lb_pitcher_{SEASON}.csv', index=False)
board(bat, 1000, sign=-1).round(1).to_csv(f'{OUTD}/lb_batter_{SEASON}.csv', index=False)  # runs GAINED by the batter
json.dump(res, open(f'{OUTD}/summary_{SEASON}.json', 'w'), indent=1, default=float)
log('done')
