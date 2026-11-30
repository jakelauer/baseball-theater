"""by-quality, stage 2: residuals by team quality, for every system, both eras.

Residual A = actual wins - predicted wins; residual E = neutral expected wins (N2x, N0) - predicted.
Predicted wins = a replacement team (.2942 x 162) + the WAR earned in that team's games (per stint),
per 162. Each system on its own scale. Binned by deciles of (a) the system's own prediction,
(b) actual wins, (c) neutral expected wins N2x. Fit era 1998-2014 (510 team-seasons), confirm
era 2015-2025 without 2020 (300; FanGraphs through 2023: 240). 2020 shown alone, flagged.

Binning by actual wins builds in regression to the mean. The size of that built-in effect is
shown two ways: analytically (slope = var(residual)/var(actual) if the residual is unrelated to
quality) and by simulation (permute each system's residuals across team-seasons, add them to its
predictions, re-bin by the simulated actual wins; and a pure game-luck version, actual drawn
binomially from the prediction).

Intervals: 1,000 bootstrap draws over team-seasons (deciles recomputed in each draw), seed 20261130.
Writes results/deciles.csv, results/quality_slopes.csv, results/quality.json.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/by-quality/quality.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
RES = HERE / "results"
RNG = np.random.default_rng(20261130)
NB = 1000
SYSTEMS = ["v1", "v2", "v2 runs-to-wins as v1 (a1 off)", "v2 replacement per PA (a2 off)", "v2 a1 and a2 off", "v2 double plays as v1 (b0 off)",
	"v2 no schedule term", "v2 no half-inning correction", "B-R published", "FanGraphs second-hand"]
TARGETS = {"A": "real", "E_N2x": "N2x", "E_N0": "N0"}


def eras(t: pd.DataFrame) -> dict[str, np.ndarray]:
	s = t.season.to_numpy()
	return {"1998-2014": s <= 2014, "2015-2025 ex 2020": (s >= 2015) & (s != 2020), "2020 (flagged)": s == 2020}


def dec_means(x: np.ndarray, r: np.ndarray, n: int = 10) -> np.ndarray:
	o = np.argsort(x, kind="stable")
	return np.array([r[p].mean() for p in np.array_split(o, n)])


def dec_stats(x: np.ndarray, r: np.ndarray, n: int = 10) -> list[dict]:
	o = np.argsort(x, kind="stable")
	out = []
	for k, p in enumerate(np.array_split(o, n)):
		out.append({"decile": k + 1, "x_mean": float(x[p].mean()), "mean": float(r[p].mean()), "sd": float(r[p].std(ddof=1)), "rms": float(np.sqrt(np.mean(r[p] ** 2))), "n": int(len(p))})
	return out


def slope(x: np.ndarray, r: np.ndarray) -> float:
	xc = x - x.mean()
	return float((xc * (r - r.mean())).sum() / (xc * xc).sum())


def boot(x: np.ndarray, r: np.ndarray, n: int = 10) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
	"""Bootstrap decile means, slope, top-minus-bottom decile."""
	m = len(x)
	D, S = np.empty((NB, n)), np.empty(NB)
	for b in range(NB):
		i = RNG.integers(0, m, m)
		D[b] = dec_means(x[i], r[i], n)
		S[b] = slope(x[i], r[i])
	return D, S, D[:, -1] - D[:, 0]


def ci(a: np.ndarray) -> list[float]:
	return [round(float(np.percentile(a, 2.5)), 3), round(float(np.percentile(a, 97.5)), 3)]


def main() -> None:
	RES.mkdir(exist_ok=True)
	t = pd.read_parquet(HERE / "scratch" / "teams.parquet")
	E = eras(t)
	rows, srows = [], []
	sim = {}
	for sysn in SYSTEMS:
		pred_all = t[sysn].to_numpy()
		for en, em in E.items():
			m = em & np.isfinite(pred_all)
			if m.sum() < 20:
				continue
			pred = pred_all[m]
			for rn, tn in TARGETS.items():
				r = t[tn].to_numpy()[m] - pred
				for bn, x in (("own prediction", pred), ("actual wins", t.real.to_numpy()[m]), ("neutral expected wins N2x", t.N2x.to_numpy()[m])):
					st = dec_stats(x, r)
					if en.startswith("2020"):
						D = S = TB = None
					else:
						D, S, TB = boot(x, r)
					for k, d in enumerate(st):
						rows.append({"system": sysn, "era": en, "residual": rn, "binned_by": bn, **d,
							"lo": None if D is None else float(np.percentile(D[:, k], 2.5)), "hi": None if D is None else float(np.percentile(D[:, k], 97.5))})
					srows.append({"system": sysn, "era": en, "residual": rn, "binned_by": bn, "n": int(m.sum()), "slope_per_win": slope(x, r),
						"slope_lo": None if S is None else ci(S)[0], "slope_hi": None if S is None else ci(S)[1],
						"top_minus_bottom": st[-1]["mean"] - st[0]["mean"], "tmb_lo": None if TB is None else ci(TB)[0], "tmb_hi": None if TB is None else ci(TB)[1],
						"mean": float(r.mean()), "sd": float(r.std(ddof=1)), "rms": float(np.sqrt(np.mean(r ** 2)))})
			# regression to the mean built into binning by actual wins (residual A only)
			if not en.startswith("2020"):
				real = t.real.to_numpy()[m]
				r = real - pred
				analytic = float(r.var(ddof=1) / real.var(ddof=1))
				perm_s, perm_tb, bin_s, bin_tb = [], [], [], []
				g = t.g.to_numpy()[m]
				for b in range(500):
					rp = RNG.permutation(r)
					a = pred + rp
					perm_s.append(slope(a, a - pred))
					dm = dec_means(a, a - pred)
					perm_tb.append(dm[-1] - dm[0])
					p = np.clip(pred / 162.0, 0.01, 0.99)
					ab = RNG.binomial(g.astype(int), p) * 162.0 / g
					bin_s.append(slope(ab, ab - pred))
					dm = dec_means(ab, ab - pred)
					bin_tb.append(dm[-1] - dm[0])
				obs = [s for s in srows if s["system"] == sysn and s["era"] == en and s["residual"] == "A" and s["binned_by"] == "actual wins"][0]
				sim[f"{sysn} | {en}"] = {"observed slope (resid A on actual)": round(obs["slope_per_win"], 4), "analytic built-in slope var(r)/var(actual)": round(analytic, 4),
					"permutation built-in slope": round(float(np.mean(perm_s)), 4), "permutation built-in top-minus-bottom decile (wins)": round(float(np.mean(perm_tb)), 2),
					"observed top-minus-bottom decile (wins)": round(obs["top_minus_bottom"], 2),
					"game-luck-only (binomial) built-in slope": round(float(np.mean(bin_s)), 4), "game-luck-only top-minus-bottom": round(float(np.mean(bin_tb)), 2),
					"observed slope minus permutation built-in": round(obs["slope_per_win"] - float(np.mean(perm_s)), 4)}
	D = pd.DataFrame(rows)
	S = pd.DataFrame(srows)
	D.round(3).to_csv(RES / "deciles.csv", index=False)
	S.round(4).to_csv(RES / "quality_slopes.csv", index=False)
	(RES / "quality.json").write_text(json.dumps({"regression to the mean built into binning by actual wins": sim}, indent="\t") + "\n")
	pd.set_option("display.width", 250)
	show = S[(S.binned_by == "own prediction")][["system", "era", "residual", "n", "slope_per_win", "slope_lo", "slope_hi", "top_minus_bottom", "tmb_lo", "tmb_hi", "rms"]]
	print(show.round(3).to_string(index=False))
	print(S[(S.binned_by != "own prediction") & (S.residual == "A")][["system", "era", "binned_by", "slope_per_win", "slope_lo", "slope_hi", "top_minus_bottom"]].round(3).to_string(index=False))
	print(json.dumps(sim, indent=1)[:5000])


if __name__ == "__main__":
	main()
