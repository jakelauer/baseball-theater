"""How much of what happens to balls in play belongs to the fielders, and how much to the pitcher?

The "pot" of a ball in play is its run value beyond what its type (ground ball, fly, liner,
bunt) is worth on average in that base-out state. Model, per ball in play:

    pot = pitcher effect (pi_p) + team-defence effect (delta_T) + noise

Both variances are estimated as covariances between two samples whose luck is independent,
so no estimate of the (huge) per-ball noise is needed. TRAINING seasons only.

  * var(pi), three ways: (a) a pitcher's rate minus his team-mates' rate, this season
    against next season -- the primary estimate, it uses every pitcher and removes the
    team's defence; (b) the same quantity within a season, odd games against even games;
    (c) raw rate this season against next season for pitchers who changed teams.
  * var(team): a team's pot rate in its odd road games against its even road games (road
    games are spread over 29 parks, so park effects wash out). var(delta) is that minus
    the part explained by which pitchers the team had.

PHI = var(delta) / (var(delta) + var(pi)) is the fielders' share of a team's pot; the
interval comes from bootstrapping both pieces.

Writes results/phi.json. Run: python3 phi.py
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from assemble import RES, Baselines

TRAIN = (1998, 2014)
RNG = np.random.default_rng(7)


def wmean_boot(values: np.ndarray, weights: np.ndarray, n: int = 1000) -> tuple[float, np.ndarray]:
	"""Weighted mean and its bootstrap distribution (resampling rows)."""
	idx = RNG.integers(0, len(values), (n, len(values)))
	return float(np.average(values, weights=weights)), np.array([np.average(values[i], weights=weights[i]) for i in idx])


def halves(pit: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Pitcher rows and team rows with balls in play (n) and pot (s) in odd (0) and even (1) games."""
	order = pit[["season", "team", "gid"]].drop_duplicates().sort_values(["season", "team", "gid"])
	order["half"] = order.groupby(["season", "team"]).cumcount() % 2
	x = pit.merge(order, on=["season", "team", "gid"])
	p = x.pivot_table(index=["season", "team", "player"], columns="half", values=["bip", "pot_raa"], aggfunc="sum", fill_value=0.0)
	p.columns = [("n" if a == "bip" else "s") + str(h) for a, h in p.columns]
	p = p.reset_index()
	t = p.groupby(["season", "team"])[["n0", "s0", "n1", "s1"]].sum().add_prefix("T")
	return p.join(t, on=["season", "team"]), t


def main() -> None:
	b = Baselines()
	pit = b.pit[(b.pit.season >= TRAIN[0]) & (b.pit.season <= TRAIN[1])].copy()
	pit["home"] = pit.gid.str[:3]

	# (a) and (c): season-to-season
	full = pit.groupby(["season", "team", "player"]).agg(n=("bip", "sum"), s=("pot_raa", "sum")).reset_index()
	team = full.groupby(["season", "team"]).agg(N=("n", "sum"), S=("s", "sum"))
	full = full.join(team, on=["season", "team"])
	full["r"] = full.s / full.n
	full["e"] = full.r - (full.S - full.s) / (full.N - full.n)
	herf = float(((full.n / full.N) ** 2).groupby([full.season, full.team]).sum().mean())
	main_stint = full[full.n >= 100].sort_values("n").groupby(["season", "player"]).tail(1)
	pairs = main_stint.merge(main_stint.assign(season=main_stint.season - 1), on=["season", "player"], suffixes=("", "_next"))
	w = np.sqrt(pairs.n * pairs.n_next).to_numpy()
	var_pi_a, boot_a = wmean_boot((pairs.e * pairs.e_next).to_numpy(), w)
	moved = pairs[pairs.team != pairs.team_next]
	var_pi_c, boot_c = wmean_boot((moved.r * moved.r_next).to_numpy(), np.sqrt(moved.n * moved.n_next).to_numpy())

	# (b): within season, all games
	p, _ = halves(pit)
	big = p[(p.n0 >= 40) & (p.n1 >= 40)]
	e0 = big.s0 / big.n0 - (big.Ts0 - big.s0) / (big.Tn0 - big.n0)
	e1 = big.s1 / big.n1 - (big.Ts1 - big.s1) / (big.Tn1 - big.n1)
	var_pi_b, boot_b = wmean_boot((e0 * e1).to_numpy(), np.sqrt(big.n0 * big.n1).to_numpy())

	# team: road games, odd against even
	_, t = halves(pit[pit.team != pit.home])
	var_team, boot_t = wmean_boot(((t.Ts0 / t.Tn0) * (t.Ts1 / t.Tn1)).to_numpy(), np.sqrt(t.Tn0 * t.Tn1).to_numpy())

	var_delta = var_team - var_pi_a * herf
	phi = var_delta / (var_delta + var_pi_a)
	boot_delta = boot_t - boot_a * herf
	boot_phi = boot_delta / (boot_delta + boot_a)
	sd = lambda v: float(np.sqrt(max(v, 0.0)))
	se = lambda x: float(np.std(x))
	result = {
		"train_seasons": list(TRAIN),
		"phi": round(phi, 3),
		"phi_ci95": [round(float(np.percentile(boot_phi, 2.5)), 3), round(float(np.percentile(boot_phi, 97.5)), 3)],
		"var_pitcher": {
			"a_vs_teammates_season_to_season": [var_pi_a, se(boot_a), int(len(pairs))],
			"b_vs_teammates_odd_even_games": [var_pi_b, se(boot_b), int(len(big))],
			"c_raw_rate_team_changers": [var_pi_c, se(boot_c), int(len(moved))],
		},
		"var_team_road_odd_even": [var_team, se(boot_t), int(len(t))],
		"var_team_defence": var_delta,
		"pitcher_concentration_herfindahl": round(herf, 4),
		"sd_pitcher_runs_per_500_bip": round(500 * sd(var_pi_a), 2),
		"sd_team_defence_runs_per_4300_bip": round(4300 * sd(var_delta), 1),
	}
	(RES / "phi.json").write_text(json.dumps(result, indent="\t") + "\n")
	print(json.dumps(result, indent=1))


if __name__ == "__main__":
	main()
