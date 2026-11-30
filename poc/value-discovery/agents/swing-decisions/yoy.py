"""Year-to-year repeatability of the owner shares (owners.py output) between two seasons.

Run from the worktree root after owners.py for both seasons:  python3 poc/value-discovery/agents/swing-decisions/yoy.py 2024 2025
Per player and season: share runs per pitch; players with >= 1000 modelled pitches in both seasons.
"""
import os
import sys
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import boot_r  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
RES = os.path.join(HERE, "results")
COLS = {"batter": ["dec_batter", "xs_batter", "ex_batter", "call_batter"], "pitcher": ["ex_pitcher", "dec_pitcher", "xs_pitcher", "call_pitcher"], "fielder_2": ["call_catcher"]}


def main():
	a, b = (int(s) for s in sys.argv[1:3])
	sa = pd.read_parquet(os.path.join(SCR, f"shares_{a}.parquet"))
	sb_ = pd.read_parquet(os.path.join(SCR, f"shares_{b}.parquet"))
	rows = []
	for role, cols in COLS.items():
		ga = sa.groupby(role)[cols].mean().assign(n=sa.groupby(role).size())
		gb = sb_.groupby(role)[cols].mean().assign(n=sb_.groupby(role).size())
		j = ga.index.intersection(gb.index)
		ga, gb = ga.loc[j], gb.loc[j]
		ok = (ga.n >= 1000) & (gb.n >= 1000)
		for c in cols:
			r, lo, hi, n = boot_r(ga[c][ok], gb[c][ok])
			rows.append(dict(seasons=f"{a}->{b}", owner=role, share=c, r=r, lo=lo, hi=hi, n=n))
			print(f"{a}->{b} {role} {c}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	pd.DataFrame(rows).to_csv(os.path.join(RES, "owners_year_to_year.csv"), index=False, float_format="%.4f")


if __name__ == "__main__":
	main()
