"""Re-derive follow-value's joint-model runner share (batter + runner + team-season effects on
single-runner plays; true-effect variance from the covariance of odd-game and even-game estimates)
with independent code (play-level backfitting, fit-years-only expectation table), plus the contamination
slopes. Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/adv_a_joint.py"""
import json
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-follow")
import adv_common as C  # noqa: E402

RNG = np.random.default_rng(5)


def var_true(e0, e1, n0, n1, nmin=150, nboot=500):
	d = pd.DataFrame({"e0": e0, "e1": e1, "n0": n0, "n1": n1}).dropna()
	d = d[(d.n0 >= nmin) & (d.n1 >= nmin)]
	w = np.sqrt(d.n0 * d.n1).to_numpy()
	a = d.e0.to_numpy() - np.average(d.e0, weights=w)
	b = d.e1.to_numpy() - np.average(d.e1, weights=w)
	v = float(np.average(a * b, weights=w))
	bs = np.array([np.average(a[i] * b[i], weights=w[i]) for i in (RNG.integers(0, len(d), len(d)) for _ in range(nboot))])
	r = float(np.corrcoef(a, b)[0, 1])
	return v, bs, len(d), r


d = C.add_leftover(C.load_runners_on([y for y in range(1998, 2026) if y != 2020]))
print("runners-on, no-error PAs:", len(d))
out = {}
for name, (lo, hi) in (("fit_1998_2014", (1998, 2014)), ("test_2015_2025", (2015, 2025))):
	s = d[(d.season >= lo) & (d.season <= hi) & (d.n_on == 1)].copy()
	s["runner"] = s.br1_pre.fillna(s.br2_pre).fillna(s.br3_pre)
	s["ts"] = s.season.astype(str) + s.batteam
	res = {}
	for ctx in (True, False):
		blocks = ["batter", "runner"] + (["ts"] if ctx else [])
		est = {}
		for h in (0, 1):
			e, n, it = C.backfit(s[s.gpar == h], "y", blocks)
			est[h] = (e, n)
		vb = var_true(est[0][0]["batter"], est[1][0]["batter"], est[0][1]["batter"], est[1][1]["batter"])
		vr = var_true(est[0][0]["runner"], est[1][0]["runner"], est[0][1]["runner"], est[1][1]["runner"])
		bb, br = np.clip(vb[1], 0, None), np.clip(vr[1], 0, None)
		sh = br / (bb + br)
		res["context" if ctx else "no_context"] = {"V_batter": vb[0], "sd_batter": float(np.sqrt(max(vb[0], 0))), "n_batters": vb[2], "r_batter": vb[3],
			"V_runner": vr[0], "sd_runner": float(np.sqrt(max(vr[0], 0))), "n_runners": vr[2], "r_runner": vr[3],
			"runner_share": vr[0] / (vr[0] + vb[0]), "ci90": [float(np.percentile(sh, 5)), float(np.percentile(sh, 95))], "iters": it}
		print(name, "context" if ctx else "no_context", {k: (round(v, 5) if isinstance(v, float) else v) for k, v in res["context" if ctx else "no_context"].items()}, flush=True)
	res["single_runner_plays"] = len(s)
	out[name] = res
json.dump(out, open(C.HERE / "results" / "a_joint.json", "w"), indent=1, default=float)
