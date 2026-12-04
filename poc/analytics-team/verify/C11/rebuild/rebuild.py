"""C11 blind rebuild (verify/C11, VERIFY.md section A).

Written from the prose of pocs/C11/PREREG.md, COMMON.md and screen/NOTES.md alone. The builder's code
(pocs/C11/*.py) and DEV-RESULT.md were not read. Development seasons only (Statcast 2023-25); 2026 never opened.
Usage: python3 rebuild.py SEASON [--within]   (--within: umpire/venue/series history from this season only)
"""
import sys, zipfile, glob, json
import numpy as np, pandas as pd

SAV = '/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/%d.parquet'
RET = '/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/'
TAU_UMP, TAU_CROSS, HALF_LIFE = 0.040, 0.077, 30.0
COLS = ['game_pk', 'game_date', 'home_team', 'away_team', 'inning', 'inning_topbot', 'at_bat_number', 'pitch_number', 'batter', 'stand', 'balls', 'strikes',
        'description', 'release_pos_x', 'release_pos_y', 'release_pos_z', 'vx0', 'vy0', 'vz0', 'ax', 'ay', 'az', 'sz_top', 'sz_bot', 'home_score', 'away_score', 'game_type']


def _root(vy, ay, dy):
    a, b, c = .5 * ay, vy, -dy
    return (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a)


def mid_plate(d):
    """Plate-plane location at mid-plate (y = 17/24 ft) from the 9-parameter path.
    The velocities/accelerations are at y=50; release_pos_* is at release_pos_y, so the y=50 state is recovered by stepping back
    to release (reproduces plate_x/plate_z at the front of plate to 0.0025 ft median)."""
    tr = _root(d.vy0.values, d.ay.values, d.release_pos_y.values - 50)
    tp = _root(d.vy0.values, d.ay.values, 17 / 24 - 50)
    out = []
    for r, v, a in [('release_pos_x', 'vx0', 'ax'), ('release_pos_z', 'vz0', 'az')]:
        x50 = d[r].values - d[v].values * tr - .5 * d[a].values * tr * tr
        out.append(x50 + d[v].values * tp + .5 * d[a].values * tp * tp)
    return out


def umpires(year):
    z = zipfile.ZipFile(RET + 'retrosheet/%dplays.zip' % year)
    r = pd.read_csv(z.open('%dplays.csv' % year), usecols=['gid', 'umphome', 'date', 'gametype'])
    r = r[r.gametype == 'regular'].drop_duplicates('gid')
    r['home'] = r.gid.str[:3]; r['dh'] = r.gid.str[-1].astype(int)
    return r[['gid', 'home', 'date', 'dh', 'umphome']]


def load(year):
    d = pd.read_parquet(SAV % year, columns=COLS)
    d = d[d.game_type == 'R']
    g = d.groupby('game_pk').agg(date=('game_date', 'first'), home=('home_team', 'first'), away=('away_team', 'first')).reset_index()
    g['dateint'] = g.date.str.replace('-', '').astype(int)
    g['rank'] = g.groupby(['dateint', 'home']).game_pk.rank().astype(int) - 1
    g['n'] = g.groupby(['dateint', 'home']).game_pk.transform('count')
    g['dh'] = np.where(g.n > 1, g['rank'] + 1, 0)
    # team code crosswalk: Savant home_team -> Retrosheet home code, from the single-game days (modal match by date alone is ambiguous, so use the umpire file's own site-day counts)
    u = umpires(year)
    cw = {}
    # match on (date, dh) and pick the Retrosheet home code consistent across the season for each Savant team
    m = g.merge(u, left_on=['dateint', 'dh'], right_on=['date', 'dh'], suffixes=('', '_r'))
    # a Savant team's code is the retro code it matches most often (same-date games with same dh index share the key; the modal code wins)
    cnt = m.groupby(['home', 'home_r']).size().reset_index(name='c')
    # greedy one-to-one assignment by count
    for _, row in cnt.sort_values('c', ascending=False).iterrows():
        if row.home not in cw and row.home_r not in cw.values():
            cw[row.home] = row.home_r
    g['home_r'] = g.home.map(cw)
    g = g.merge(u[['home', 'date', 'dh', 'umphome']].rename(columns={'home': 'home_r', 'date': 'dateint'}), on=['home_r', 'dateint', 'dh'], how='left')
    nmiss = g.umphome.isna().sum()
    print('season', year, 'games', len(g), 'no umpire', nmiss, 'team map', len(cw), file=sys.stderr)
    d = d.merge(g[['game_pk', 'umphome']], on='game_pk')
    d = d[d.umphome.notna()]
    d = d[d.description.isin(['called_strike', 'ball', 'blocked_ball'])].dropna(subset=['release_pos_x', 'vx0', 'ax', 'sz_top', 'sz_bot', 'stand'])
    d = d.copy()
    d['px'], d['pz'] = mid_plate(d)
    d['y'] = (d.description == 'called_strike').astype(float).values
    d['hn'] = (d.pz - d.sz_bot) / (d.sz_top - d.sz_bot)
    d['top'] = (d.inning_topbot == 'Top').astype(int)
    d['date'] = pd.to_datetime(d.game_date)
    d['margin'] = (d.home_score - d.away_score).abs()
    return d.reset_index(drop=True), g, nmiss


# ---------------------------------------------------------------- league model
KERNEL = np.array([1, 4, 6, 4, 1.]) / 16  # binomial, ~1 bin sd
EB = None
XB, HB = .1, .05  # 1.2 in by 5% of the batter's zone height


def _bins(d):
    ix = np.clip(((d.px.values + 2) / XB).astype(int), 0, 39)
    ih = np.clip(((d.hn.values + .5) / HB).astype(int), 0, 39)
    return ix, ih


def _smooth(a):
    k = KERNEL
    for ax in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(v, k, mode='same'), ax, a)
    return a


def count_group(b, s):
    return np.where(s == 2, 3, np.where(b == 3, 2, np.where((b == 0) & (s == 0), 0, 1)))


def band(hn):
    return np.where(hn < .3, 0, np.where(hn > .7, 2, 1))


def fit_league(tr, te):
    """Fit on tr, return the logit for te. Location grid per batter side, one shift per count group, one offset per ISO week x height band."""
    ix, ih = _bins(tr)
    grid = {}
    for st in ('L', 'R'):
        m = (tr.stand.values == st)
        N = np.zeros((40, 40)); S = np.zeros((40, 40))
        np.add.at(N, (ix[m], ih[m]), 1); np.add.at(S, (ix[m], ih[m]), tr.y.values[m])
        if EB is None:
            N, S = _smooth(N), _smooth(S)
            p = (S + .5 * 1.0) / (N + 1.0)  # shrink toward 50% by one pseudo-call: only matters in empty corners
        else:  # each bin keeps its own data, shrunk by EB pseudo-calls toward its lightly smoothed (1-2-1) neighbourhood
            k3 = np.array([1, 2, 1.]) / 4
            sm = lambda a: np.apply_along_axis(lambda v: np.convolve(v, k3, mode='same'), 1, np.apply_along_axis(lambda v: np.convolve(v, k3, mode='same'), 0, a))
            ps = (sm(S) + .5) / (sm(N) + 1.0)
            p = (S + EB * ps) / (N + EB)
        grid[st] = np.log(np.clip(p, .002, .998) / (1 - np.clip(p, .002, .998)))

    def base(d):
        a, b = _bins(d)
        out = np.empty(len(d))
        for st in ('L', 'R'):
            m = d.stand.values == st
            out[m] = grid[st][a[m], b[m]]
        return out
    ltr = base(tr)
    cg = count_group(tr.balls.values, tr.strikes.values)
    wk = tr.date.dt.isocalendar().week.values.astype(int)
    wb = wk * 3 + band(tr.hn.values)
    off_c = np.zeros(4); off_w = {}
    y = tr.y.values
    for _ in range(4):
        z = ltr + off_c[cg] + np.array([off_w.get(k, 0.) for k in wb])
        p = 1 / (1 + np.exp(-z)); r = y - p; v = p * (1 - p)
        for c in range(4):
            m = cg == c; off_c[c] += np.clip(r[m].sum() / (v[m].sum() + 5), -1.5, 1.5)
        z = ltr + off_c[cg] + np.array([off_w.get(k, 0.) for k in wb])
        p = 1 / (1 + np.exp(-z)); r = y - p; v = p * (1 - p)
        s = pd.DataFrame({'k': wb, 'r': r, 'v': v}).groupby('k').sum()
        for k, row in s.iterrows():
            off_w[k] = off_w.get(k, 0.) + float(np.clip(row.r / (row.v + 5), -1.5, 1.5))
    cgt = count_group(te.balls.values, te.strikes.values)
    wbt = te.date.dt.isocalendar().week.values.astype(int) * 3 + band(te.hn.values)
    return base(te) + off_c[cgt] + np.array([off_w.get(k, 0.) for k in wbt])


def league(d):
    fold = (d.game_pk.values % 2)
    z = np.zeros(len(d))
    for f in (0, 1):
        z[fold == f] = fit_league(d[fold != f], d[fold == f])
    d['z'] = z; d['p'] = 1 / (1 + np.exp(-z)); d['v'] = d.p * (1 - d.p); d['r'] = d.y - d.p
    return d


# ---------------------------------------------------------------- cells and live alternatives
def cells(d):
    d['per'] = np.where(d.inning <= 3, 'E', np.where(d.inning <= 9, 'L', 'X'))
    c = d[d.per != 'X'].groupby(['game_pk', 'top', 'per']).agg(r=('r', 'sum'), I=('v', 'sum'), n=('r', 'size')).reset_index()
    gm = d.groupby('game_pk').agg(r=('r', 'sum'), I=('v', 'sum'), date=('date', 'first'), ump=('umphome', 'first'), home=('home_team', 'first'), away=('away_team', 'first')).reset_index()
    return c, gm


def shrink(r, I, tau):
    return 0. if I <= 0 else (r / I) * tau / (tau + 1 / I)


def series_ids(d, gm):
    """Series: same venue (home team), gap <= 2 days to the previous game in the chain, >= 4 shared visiting batters."""
    vis = d[d.top == 1].groupby('game_pk').batter.agg(lambda s: set(s)).to_dict()
    sid = {}; cur = 0
    for h, grp in gm.sort_values(['date', 'game_pk']).groupby('home'):
        prev = None
        for _, row in grp.iterrows():
            if prev is not None and (row.date - prev.date).days <= 2 and len(vis.get(row.game_pk, set()) & vis.get(prev.game_pk, set())) >= 4 and row.away == prev.away:
                pass
            else:
                cur += 1
            sid[row.game_pk] = cur; prev = row
    return sid


def add_priors(gm, hist=None, sid=None):
    """Features from strictly earlier dates. hist: earlier-season game table (r, I, ump, date, home) prepended to the umpire/venue histories."""
    gm = gm.sort_values(['date', 'game_pk']).reset_index(drop=True)
    gm['ser'] = gm.game_pk.map(sid)
    allg = gm if hist is None else pd.concat([hist.assign(ser=-1 - np.arange(len(hist))), gm], ignore_index=True)
    allg = allg.sort_values(['date', 'game_pk']).reset_index(drop=True)
    by_ump = {}; by_home = {}; by_ser = {}
    out = {}
    dates = allg.date.values
    i = 0
    n = len(allg)
    # process by date, committing a day's games to history only after the whole day is scored
    while i < n:
        j = i
        while j < n and dates[j] == dates[i]: j += 1
        for k in range(i, j):
            row = allg.iloc[k]
            if row.game_pk not in cur_set: continue
            hu = by_ump.get(row.ump, [])
            if hu:
                rr = np.array([h[0] for h in hu][::-1]); II = np.array([h[1] for h in hu][::-1])
                w = .5 ** (np.arange(len(hu)) / HALF_LIFE)
                prior = shrink((w * rr).sum(), (w * II).sum(), TAU_UMP)
                u3 = shrink(rr[:3].sum(), II[:3].sum(), TAU_UMP)
            else:
                prior = u3 = 0.
            hp = [h for h in by_home.get(row.home, []) if h[2] != row.ump][-3:]
            p3 = shrink(sum(h[0] for h in hp), sum(h[1] for h in hp), TAU_UMP) if hp else 0.
            hs = by_ser.get(row.ser, [])
            sv = shrink(sum(h[0] for h in hs), sum(h[1] for h in hs), TAU_UMP) if hs else 0.
            out[row.game_pk] = (prior, u3, p3, sv)
        for k in range(i, j):
            row = allg.iloc[k]
            by_ump.setdefault(row.ump, []).append((row.r, row.I)); by_home.setdefault(row.home, []).append((row.r, row.I, row.ump))
            by_ser.setdefault(row.ser, []).append((row.r, row.I))
        i = j
    f = pd.DataFrame.from_dict(out, orient='index', columns=['prior', 'ump3', 'park3', 'ser']); f.index.name = 'game_pk'
    return f.reset_index()


# ---------------------------------------------------------------- test (a)
def cov_tables(c, gm, min_info=0.5):
    """Deviation per cell = cell surplus - the umpire's mean over his OTHER games, early from odd-indexed games, late from even-indexed."""
    gm = gm.sort_values(['date', 'game_pk']).copy()
    gm['idx'] = gm.groupby('ump').cumcount()
    ref = {}
    for u, g in gm.groupby('ump'):
        for par, nm in ((1, 'E'), (0, 'L')):
            s = g[g.idx % 2 == par]
            tr, tI = s.r.sum(), s.I.sum()
            for _, row in g.iterrows():
                r_, I_ = tr, tI
                if row.idx % 2 == par: r_, I_ = tr - row.r, tI - row.I
                ref[(row.game_pk, nm)] = r_ / I_ if I_ > 0 else np.nan
    c = c.copy()
    c['s'] = c.r / c.I
    c['dev'] = c.s - [ref[(g, p)] for g, p in zip(c.game_pk, c.per)]
    c = c[c.I >= min_info]
    w = c.pivot_table(index='game_pk', columns=['per', 'top'], values='dev')
    w = w.dropna()
    w.columns = ['%s%s' % ('ET LT'.split()[0] if False else p, 'T' if t else 'B') for p, t in w.columns]
    return w


def cov_stats(w, demean=False):
    if demean: w = w - w.mean()
    cross = ((w.ET * w.LB) + (w.EB * w.LT)) / 2
    same = ((w.ET * w.LT) + (w.EB * w.LB)) / 2
    return cross, same


def boot_a(w, B=1000, seed=11):
    cross, same = cov_stats(w)
    cr, sa = cross.values, same.values
    rng = np.random.default_rng(seed); n = len(w)
    bc, bs = [], []
    for _ in range(B):
        i = rng.integers(0, n, n); bc.append(cr[i].mean()); bs.append(sa[i].mean())
    bc, bs = np.array(bc), np.array(bs)
    return dict(n_games=n, cross=cr.mean(), cross_ci=list(np.percentile(bc, [2.5, 97.5])), same=sa.mean(), same_ci=list(np.percentile(bs, [2.5, 97.5])),
                ratio=cr.mean() / sa.mean(), ratio_boot=list(np.percentile(bc / bs, [2.5, 97.5])),
                cross_demeaned=cov_stats(w, True)[0].mean())


# ---------------------------------------------------------------- test (b)
def logit_fit(X, off, y, ridge=1e-6, it=25):
    b = np.zeros(X.shape[1])
    for _ in range(it):
        z = off + X @ b; p = 1 / (1 + np.exp(-z))
        gdt = X.T @ (y - p) - ridge * b; H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b))
        st = np.linalg.solve(H, gdt); b += st
        if abs(st).max() < 1e-9: break
    return b


def crossfit_ll(X, off, y, folds):
    ll = np.zeros(len(y))
    for f in (0, 1):
        tr, te = folds != f, folds == f
        b = logit_fit(X[tr], off[tr], y[tr])
        z = off[te] + X[te] @ b; p = 1 / (1 + np.exp(-z))
        ll[te] = -(y[te] * np.log(p) + (1 - y[te]) * np.log(1 - p))
    return ll


def test_b(d, c, gm, feats, seed_fold=5, B=1000, seed=11):
    # early read: other half's innings 1-3 surplus minus the prior, shrunk
    ce = c[c.per == 'E'].set_index(['game_pk', 'top'])
    L = d[(d.inning >= 4) & (d.inning <= 9) & (d.p > .1) & (d.p < .9)].merge(feats, on='game_pk')
    key = list(zip(L.game_pk, 1 - L.top))
    r = np.array([ce.r.get(k, np.nan) if k in ce.index else np.nan for k in key]); I = np.array([ce.I.get(k, np.nan) if k in ce.index else np.nan for k in key])
    S = r / I
    early = (S - L.prior.values) * TAU_CROSS / (TAU_CROSS + 1 / I)
    L['early'] = early
    L = L[np.isfinite(L.early)].copy()
    L['mg'] = np.minimum(L.margin.values, 8) / 8
    y = L.y.values; off = L.z.values; one = np.ones(len(L))[:, None]
    gid = L.game_pk.values
    rng = np.random.default_rng(seed_fold)
    ug = np.unique(gid); fg = dict(zip(ug, rng.integers(0, 2, len(ug)))); folds = np.array([fg[g] for g in gid])
    def M(cols): return np.column_stack([one] + [L[c].values[:, None] for c in cols])
    ll0 = crossfit_ll(M([]), off, y, folds)
    llc = crossfit_ll(M(['prior']), off, y, folds)
    lla = crossfit_ll(M(['prior', 'ump3', 'park3', 'ser', 'mg']), off, y, folds)
    llf = crossfit_ll(M(['prior', 'ump3', 'park3', 'ser', 'mg', 'early']), off, y, folds)
    # coefficient on early in the full fit (all data) for the record
    bfull = logit_fit(M(['prior', 'ump3', 'park3', 'ser', 'mg', 'early']), off, y)
    # paired game bootstrap
    df = pd.DataFrame({'g': gid, 'gain': lla - llf, 'car': ll0 - llc}).groupby('g').agg(gs=('gain', 'sum'), cs=('car', 'sum'), n=('gain', 'size'))
    gs, cs, nn = df.gs.values, df.cs.values, df.n.values
    rng = np.random.default_rng(seed); k = len(df); bg, br = [], []
    for _ in range(B):
        i = rng.integers(0, k, k); a = gs[i].sum() / nn[i].sum(); cc = cs[i].sum() / nn[i].sum(); bg.append(a); br.append(a / cc if cc > 0 else np.nan)
    gain, career = gs.sum() / nn.sum(), cs.sum() / nn.sum()
    return dict(n_calls=len(L), n_games=k, gain=gain, gain_ci=list(np.percentile(bg, [2.5, 97.5])), career=career, ratio=gain / career,
                ratio_ci=list(np.nanpercentile(br, [2.5, 97.5])), coef_full=dict(zip(['int', 'prior', 'ump3', 'park3', 'ser', 'mg', 'early'], bfull.round(4).tolist())),
                alt_vs_league=float((ll0 - lla).mean()))


def run(year, within=False):
    d, g, nmiss = load(year); d = league(d)
    c, gm = cells(d); sid = series_ids(d, gm)
    hist = None
    if not within and year > 2023:
        dh, _, _ = load(year - 1); dh = league(dh); ch, gh = cells(dh); hist = gh
    global cur_set
    cur_set = set(gm.game_pk)
    feats = add_priors(gm, hist, sid)
    w = cov_tables(c, gm)
    res = {'year': year, 'within_only': within, 'games_no_ump': int(nmiss), 'n_takes': int(len(d)), 'n_games': int(gm.shape[0]),
           'mean_cell_info': float(c.I.mean()), 'a': boot_a(w)}
    res['b'] = test_b(d, c, gm, feats)
    return res


if __name__ == '__main__':
    yr = int(sys.argv[1]); within = '--within' in sys.argv
    tag = ''
    if '--blur' not in sys.argv: EB = 3.0
    else: tag = '_blur'
    if within: tag += '_within'
    r = run(yr, within)
    r['grid'] = 'binomial-5 kernel' if EB is None else 'EB=3 shrink to 1-2-1 neighbourhood'
    print(json.dumps(r, indent=1, default=float))
    json.dump(r, open('scratch/res_%d%s.json' % (yr, tag), 'w'), indent=1, default=float)
