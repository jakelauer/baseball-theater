"""Year-to-year persistence of each party's called-strike effect (runs per take, so playing time does not
inflate r), and for catchers the movers-vs-stayers comparison: does the effect travel when the catcher's
main team (most takes) changes between seasons? Needs fit.py run for both seasons. Run from worktree root:
  python3 poc/value-discovery/agents/zone-model/yoy.py 2024 2025"""
import sys, json; sys.path.insert(0, 'poc/value-discovery/agents/zone-model')
from zm import *
a, b = int(sys.argv[1]), int(sys.argv[2])
out = {}
tk = pd.read_parquet(f'{SC}/taken.parquet', columns=['season', 'fielder_2', 'fld_team'])
main = tk.groupby(['season', 'fielder_2']).fld_team.agg(lambda s: s.value_counts().index[0])
for nm, mn in [('catcher', 2000), ('umpire', 2000), ('pitcher', 800), ('batter', 800)]:
    A = pd.read_parquet(f'{SC}/{nm}_{a}.parquet'); B = pd.read_parquet(f'{SC}/{nm}_{b}.parquet')
    m = A.join(B, lsuffix='0', rsuffix='1', how='inner'); m = m[(m.takes0 >= mn) & (m.takes1 >= mn)]
    j0, j1 = m[f'{nm}0'] / m.takes0, m[f'{nm}1'] / m.takes1
    n0, n1 = m.naive0 / m.takes0, m.naive1 / m.takes1
    out[nm] = {'n': int(len(m)), 'min_takes': mn, 'joint_r': boot_corr(j0.values, j1.values), 'naive_r': boot_corr(n0.values, n1.values),
               'joint_minus_naive': boot_corr_diff(j0.values, j1.values, n0.values, n1.values)}
    if nm == 'catcher':
        t0 = main.loc[a].reindex(m.index); t1 = main.loc[b].reindex(m.index); mv = (t0 != t1).values
        for lab, mask in [('movers', mv), ('stayers', ~mv)]:
            out[nm][lab] = {'n': int(mask.sum()), 'joint_r': boot_corr(j0.values[mask], j1.values[mask]) if mask.sum() >= 5 else None,
                            'naive_r': boot_corr(n0.values[mask], n1.values[mask]) if mask.sum() >= 5 else None}
    print(nm, out[nm], flush=True)
json.dump(out, open(f'{OUTD}/yoy_{a}_{b}.json', 'w'), indent=1, default=float)
