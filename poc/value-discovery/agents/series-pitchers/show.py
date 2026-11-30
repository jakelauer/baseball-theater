"""Print selected rows of results/cross.csv compactly: python3 show.py <model-prefix> [outcome,...] (run inside the agent folder)."""
import sys
import pandas as pd
pd.set_option('display.width', 300); pd.set_option('display.max_rows', 500); pd.set_option('display.max_colwidth', 40)
c = pd.read_csv('results/cross.csv')
c['v'] = c.apply(lambda r: f"{r.est:+.4f} ({r.lo:+.4f},{r.hi:+.4f})", axis=1)
c['era'] = c.era.str[:8]
k = c[c.model.str.startswith(sys.argv[1]) & ~c.term.str.startswith('own_')]
if len(sys.argv) > 2:
    k = k[k.outcome.isin(sys.argv[2].split(','))]
if len(sys.argv) > 3:
    k = k[k.term.str.contains(sys.argv[3])]
k = k.assign(term=k.term.str[:30])
print(k.pivot_table(index=['outcome', 'term'], columns='era', values='v', aggfunc='first', sort=False).to_string())
