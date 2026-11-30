"""Circularity check (P2 step 9): a game's own fold never feeds the rates used to predict it.

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/check_leak.py
Corrupts every credit column in fold k's games and asserts that the fold-k predictors do not move.
"""
import numpy as np

from lib import NFOLD, PHI, Credit, Data, prior_mean, rate, sp_expbf, x_bat, x_fld, x_sp


def predictors(d):
	c = Credit(d)
	V, BF, BPv, BPbf = c.pit("seq", PHI)
	FV, FO = c.fld("seq", PHI)
	# fixed prior means so the comparison isolates the rates themselves
	return (x_bat(d, rate(c.bV["off_lw"], c.bPA, 400, -0.03)), x_sp(d, rate(V, BF, 800, -0.01), BPv, BPbf, exp=sp_expbf(d)), x_fld(d, rate(FV, FO, 1000, 0.0)))


d = Data()
base = predictors(d)
rng = np.random.default_rng(7)
for k in range(NFOLD):
	keep = {}
	for name, t, cols in (("bat", d.bat, ["pa", "off_lw"]), ("pit", d.pit, ["bf", "bip", "lw_def_raa", "bipres_lw_raa"]), ("fld", d.fld, ["outs", "tz_adj", "cat_raa", "bip_on_range"])):
		m = (t.fold == k).to_numpy()
		for col in cols:
			keep[(name, col)] = t[col].to_numpy().copy()
			v = keep[(name, col)].astype(float).copy()
			v[m] = v[m] * 3 + rng.normal(size=m.sum())
			t[col] = v
	stn, stbf = d.st_n.copy(), d.st_bf.copy()
	d.st_n[..., k] += 3; d.st_bf[..., k] += 50
	new = predictors(d)
	g = d.gfold == k
	for a, b, lab in zip(base, new, ("bat", "sp", "fld")):
		assert np.allclose(a[g], b[g]), (k, lab)
		assert not np.allclose(a[~g], b[~g]), (k, lab, "corruption had no effect at all: test is vacuous")
	for name, t in (("bat", d.bat), ("pit", d.pit), ("fld", d.fld)):
		for (n2, col), v in keep.items():
			if n2 == name:
				t[col] = v
	d.st_n, d.st_bf = stn, stbf
	print("fold", k, "ok: its games' predictors are unchanged when its own data is corrupted")
print("PASS")
