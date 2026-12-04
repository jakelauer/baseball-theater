"""R04 adversary follow-up: first-PA events' placebos, and the placebo's power to see a standing gap. Dev seasons only."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import attack as A, r04 as R
e = pd.concat([A.season(s) for s in (2023, 2024)], ignore_index=True)
f = e[e.first_pa]
A.show("FIRST-PA events: next trip", f, "nx")
A.show("FIRST-PA events: event PA before the event pitch", f, "ev_pre")
A.show("FIRST-PA events: previous game", f, "prev_game")
b = f[f.nx.notna() & f.prev_game.notna()].copy(); b["d"] = b.nx - b.prev_game
A.show("FIRST-PA events: next trip minus previous game", b, "d")
A.show("LATER-PA events: previous game", e[~e.first_pa], "prev_game")
# Power of the frozen placebo rule (pooled interval must cover zero) to flag a true standing gap, judge-sized SE ~1.04
se = 1.04
for gap in (-1.0, -1.3, -2.0, -3.0):
    z = np.random.default_rng(404).normal(gap, se, 200000)
    print(f"true standing gap {gap:+.1f}: placebo interval excludes zero (rule catches it) {np.mean((z + 1.96 * se < 0) | (z - 1.96 * se > 0)):.2f}")
