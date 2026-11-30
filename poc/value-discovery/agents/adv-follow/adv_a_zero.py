"""Where does a player-season RMS criterion put its optimum when the 'truth' is zero for everyone?
That optimum depends only on how the unexplained leftover is spread over batter and runner roles.
Computed on play-validate-run's five play types (Retrosheet 2016-2025 excl. 2020): single with a lone
runner on 1st, single with a lone runner on 2nd, double with a lone runner on 1st, caught fly with a
runner on 3rd (< 2 outs), caught fly with a runner on 2nd and 3rd empty (< 2 outs).
Player-seasons with >= 60 opportunities as batter or runner (their filter).
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/adv_a_zero.py"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-follow")
import adv_common as C  # noqa: E402

d = C.add_leftover(C.load_runners_on([y for y in range(1998, 2026) if y != 2020]))
d = d[d.season >= 2016]
bases, outs = d.s_pre // 3, d.s_pre % 3
fly = d.ev.isin(["OUTF", "SF"]) | (d.ev0 == "SF")
m = (((d.ev0 == "1B") & (bases == 1)) | ((d.ev0 == "1B") & (bases == 2)) | ((d.ev0 == "2B") & (bases == 1))
	| (fly & (bases.isin([4, 5, 6, 7])) & (outs < 2) & d.br3_pre.notna()) | (fly & (bases == 2) & (outs < 2)))
x = d[m].copy()
x["runner"] = x.br3_pre.where(x.br3_pre.notna() & fly[m], x.br1_pre.fillna(x.br2_pre))
print("opportunities", len(x))
bt = x.groupby(["season", "batter"]).y.agg(["sum", "size"])
rt = x.groupby(["season", "runner"]).y.agg(["sum", "size"])
bt.index.names = rt.index.names = ["season", "player"]
allp = bt.join(rt, how="outer", lsuffix="_b", rsuffix="_r").fillna(0)
allp = allp[(allp.size_b + allp.size_r) >= 60]
grid = np.round(np.arange(0, 1.0001, 0.05), 2)
rms = {float(s): float(np.sqrt((((1 - s) * allp.sum_b + s * allp.sum_r) ** 2).mean())) for s in grid}
best = min(rms, key=rms.get)
print("player-seasons", len(allp), "zero-truth best s", best)
print({k: round(v, 2) for k, v in rms.items() if k in (0.0, 0.25, 0.4, 0.45, 0.5, 0.75, 1.0)})
