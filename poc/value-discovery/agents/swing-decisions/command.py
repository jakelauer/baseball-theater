"""P4 command: miss distance from inferred targets (descriptive test only).

Run from the worktree root after build.py and owners.py:  python3 poc/value-discovery/agents/swing-decisions/command.py 2025

For each pitcher x pitch type x batter hand x fold with >= 40 pitches, a 2-centre k-means on (plate_x, plate_z)
(seeded, 20 iterations) gives two 'targets'; a pitch's miss = distance in inches to the nearer centre. A pitcher's
command = pitch-weighted mean miss. Tests: odd/even split-half r; does command on one half add to the other half's
walk rate and location runs beyond that half's own walk rate?
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import boot_r  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
RES = os.path.join(HERE, "results")
RNG = np.random.default_rng(7)


def kmeans2(P, iters=20):
	c = P[RNG.choice(len(P), 2, replace=False)]
	for _ in range(iters):
		dist = ((P[:, None, :] - c[None, :, :]) ** 2).sum(-1)
		lab = dist.argmin(1)
		for k in (0, 1):
			if (lab == k).any():
				c[k] = P[lab == k].mean(0)
	return np.sqrt(((P[:, None, :] - c[None, :, :]) ** 2).sum(-1).min(1))


def main():
	season = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
	d = pd.read_parquet(os.path.join(SCR, f"ledger_{season}.parquet"),
		columns=["pitcher", "pitch_type", "stand", "fold", "plate_x", "plate_z", "model_ok", "ev_pa", "term", "ex", "v"])
	d = d[d.model_ok].copy()
	d["miss"] = np.nan
	for _, idx in d.groupby(["pitcher", "pitch_type", "stand", "fold"]).groups.items():
		if len(idx) < 40:
			continue
		P = d.loc[idx, ["plate_x", "plate_z"]].to_numpy() * 12.0
		d.loc[idx, "miss"] = kmeans2(P)
	d["bb"] = (d.term & d.ev_pa.isin(["walk", "hit_by_pitch"])).astype(float)
	d["pa"] = d.term.astype(float)
	g = d.groupby(["pitcher", "fold"]).agg(miss=("miss", "mean"), nm=("miss", "count"), bb=("bb", "sum"), pa=("pa", "sum"), locv=("ex", "mean"), n=("ex", "size"))
	g0 = g.xs(0, level="fold")
	g1 = g.xs(1, level="fold")
	j = g0.index.intersection(g1.index)
	g0, g1 = g0.loc[j], g1.loc[j]
	ok = (g0.nm >= 400) & (g1.nm >= 400)
	g0, g1 = g0[ok], g1[ok]
	lines = []
	r = boot_r(g0.miss, g1.miss)
	lines.append(f"split-half command (mean miss, inches): r={r[0]:.3f} [{r[1]:.3f},{r[2]:.3f}] n={r[3]}; league mean miss {d.miss.mean():.1f} in")
	def added(target):
		out = []
		for a, b in [(g0, g1), (g1, g0)]:
			y = (b[target] / b.pa).to_numpy() if target == "bb" else b[target].to_numpy()
			base = (a.bb / a.pa).to_numpy()
			X1 = np.column_stack([np.ones(len(y)), base])
			X2 = np.column_stack([X1, a.miss.to_numpy()])
			r1 = 1 - np.var(y - X1 @ np.linalg.lstsq(X1, y, rcond=None)[0]) / np.var(y)
			r2 = 1 - np.var(y - X2 @ np.linalg.lstsq(X2, y, rcond=None)[0]) / np.var(y)
			out.append((r1, r2))
		return np.mean(out, axis=0)
	for t in ["bb", "locv"]:
		r1, r2 = added(t)
		lines.append(f"other-half {t}: R2 from own walk rate {r1:.3f}; adding command {r2:.3f} (added sqrt R2 {np.sqrt(max(r2 - r1, 0)):.3f})")
	r = boot_r(g0.miss, g1["locv"])
	lines.append(f"corr(command half A, location value per pitch half B) r={r[0]:.3f} [{r[1]:.3f},{r[2]:.3f}] (positive = bigger misses, more runs)")
	print("\n".join(lines))
	open(os.path.join(RES, "command.log"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
	main()
