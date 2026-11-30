"""adv-kcontact: decompose the K-staff residual. N0 - v2 = (N0 - N2x) + (N2x - v2).
(N0 - N2x): real-runs Pythag minus BaseRuns+ target (sequencing / clustering of the team's runs, both sides).
(N2x - v2): the event-count target against v2 (shared-arithmetic part).
Also the over-spread check: N0 - v2 on credited wins alone. Same inputs as a5_team.py.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a5b_decomp.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
rng = np.random.default_rng(19)
exec(compile(open(HERE / "a5_team.py").read().split("def slopes")[0], "a5_team_head", "exec"))  # same team table M (own code, same folder)


def fit(y, X):
	return np.linalg.lstsq(np.column_stack([np.ones(len(y))] + X), y, rcond=None)[0][1:]


res = {}
for era, sel in (("fit", M.fit), ("test", ~M.fit), ("2023-25", M.season >= 2023)):
	x = M[sel]
	for lab, y, cols in (("N0-N2x on K staff", x.N0 - x.N2x, ["k_def_c"]), ("N2x-v2 on K staff", x.N2x - x.v2, ["k_def_c"]), ("N0-v2 on K staff", x.N0 - x.v2, ["k_def_c"]),
		("N0-v2 on credited wins", x.N0 - x.v2, ["v2c"]), ("N0-N2x on K offence", x.N0 - x.N2x, ["k_off_c"]), ("corr K staff, credited wins", None, None)):
		if y is None:
			res[f"{era} | {lab}"] = round(float(np.corrcoef(x.k_def_c, x.v2c)[0, 1]), 3)
			continue
		y = y.to_numpy()
		X = [x[c].to_numpy() for c in cols]
		b = fit(y, X)[0]
		bs = [fit(y[k], [z[k] for z in X])[0] for k in (rng.integers(0, len(y), len(y)) for _ in range(1000))]
		res[f"{era} | {lab}"] = [round(float(b), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
for k, v in res.items():
	print(k, v)
(HERE / "results" / "a5b_decomp.json").write_text(json.dumps(res, indent=1))
