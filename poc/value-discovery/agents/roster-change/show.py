"""Print a results table in readable blocks:  python3 show.py results/r1__w_neutral.csv [column-prefix ...]"""
import sys
import pandas as pd
pd.set_option("display.width", 330); pd.set_option("display.max_colwidth", 40); pd.set_option("display.max_columns", 40)
t = pd.read_csv(sys.argv[1])
t["variant"] = t.variant.str[:36]
c = [x for x in t.columns if x != "variant" and (len(sys.argv) < 3 or any(x.startswith(p) for p in sys.argv[2:]))]
for i in range(0, len(c), 6):
	print(t[["variant"] + c[i:i + 6]].to_string(index=False)); print()
