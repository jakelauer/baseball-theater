"""Stage 3: v2.1 on a feed-built season: conservation, team grade, team components.

Loads war-v2.1's library (v21.py, imported unchanged) on this season's rows by pointing its
folders at scratch/run_<label>/, then
  * runs war-v2.1's own conservation asserts (conserve21.main, unchanged; it fails loudly);
  * builds v1, v2, v2.1 (Retrosheet-style rules) and v2.1 with the Statcast fielder rule and
    framing, per team (per stint: rows are player-games, so only WAR earned in that team's games);
  * grades each against the three targets (neutral BaseRuns+ N2x, neutral PythagenPat on real runs
    N0, actual wins), using target-principles' ladder on this season's team-game table;
  * writes the per-team component table (our own numbers only) for the case study.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p3_grade.py 2026
Writes scratch/run_<label>/teams.parquet, players.parquet, grade.json, results/conservation.json.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "war-v21"))
sys.path.insert(0, str(AG / "target-principles"))
import v21  # noqa: E402  (war-v2.1, unchanged)
from v21 import v2  # noqa: E402
import ladder as tp  # noqa: E402

KEY = ["season", "team"]
LABELS = {"2026": 2026, "2025f": 2025, "2025h": 2025}
RNG = np.random.default_rng(20261130)


def point(label: str) -> tuple[pathlib.Path, int]:
	season = LABELS[label]
	run = HERE / "scratch" / f"run_{label}"
	v2.SCR = run / "v2"
	v21.SCR = run / "v21"
	v2.SC_YEARS = v2.FR_YEARS = (season,)
	return run, season


def configs() -> dict[str, dict]:
	return {
		"v1": v21.V1,
		"v2": v21.V2,
		"v2.1": v21.v21cfg(),
		"v2.1 Statcast rule + framing": v21.v21cfg(**v21.SC),
		"v2.1 Statcast rule, no framing": v21.v21cfg(bip="statcast"),
	}


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def slope0(p: np.ndarray, r: np.ndarray) -> float:
	x, y = p - 81.0, r - 81.0
	return float((x * y).sum() / (x * x).sum())


def team_parts(t: pd.DataFrame) -> pd.DataFrame:
	"""Team components in runs above average (our own split): offence, pitching, fielding by piece."""
	g = t.groupby(KEY)
	out = pd.DataFrame({
		"off": g.off.sum(), "pit": g.pit.sum(), "fld": g.fld.sum(), "posadj": g.posadj.sum(), "raa": g.raa.sum(), "war": g.war.sum(), "waa": g.waa.sum(), "rep": g.rep.sum(),
		"f_range": g.f_range.sum(), "f_cat": g.f_cat.sum(), "f_mirror": (g.f_mdp.sum() + g.f_mof.sum() + g.f_merr.sum() + g.f_mpot.sum()),
		"p_give": g.p_give.sum(), "p_own": g.p_own.sum(), "p_fr": g.p_fr.sum(), "p_m": g.p_mbat.sum() + g.p_mfld.sum(), "p_wp": g.p_wp.sum(),
	})
	# fielders proper (positions 3-9 range + mirror) vs catchers (framing, running game, wild pitches, catcher mirror)
	return out


def main() -> None:
	label = sys.argv[1]
	run, season = point(label)
	(run / "results").mkdir(exist_ok=True)
	# ---- war-v2.1's own conservation asserts, on these rows
	spec = importlib.util.spec_from_file_location("conserve21_run", AG / "war-v21" / "conserve21.py")
	c21 = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(c21)
	c21.HERE = run
	c21.main()
	cons = json.loads((run / "results" / "conservation.json").read_text())
	R = v21.Rows21()
	tg = pd.read_parquet(run / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)
	games = T.g
	preds, parts, players = {}, {}, {}
	for name, cfg in configs().items():
		t = v21.build21(R, cfg, parts=True)
		preds[name] = v2.team_pred(t, games).reindex(T.index)
		parts[name] = team_parts(t).reindex(T.index)
		players[name] = t
	out = {"season": season, "teams": int(len(T)), "games per team": [float(T.g.min()), float(T.g.max())]}
	# league identities worth stating
	t = players["v2.1"]
	out["league sums (runs): offence, pitching, fielding, position"] = [round(float(t[c].sum()), 6) for c in ("off", "pit", "fld", "posadj")]
	out["league WAR (wins)"] = round(float(t.war.sum()), 3)
	out["largest change in a team total, v2.1 Statcast configuration vs v2.1 (wins)"] = round(float((preds["v2.1 Statcast rule + framing"] - preds["v2.1"]).abs().max()), 9)
	grade = {}
	for name, p in preds.items():
		row = {}
		for tn in ("N2x", "N0", "N2", "real"):
			e = (p - T[tn]).to_numpy()
			row["rmse_" + tn] = round(rmse(e), 3)
			row["mean_" + tn] = round(float(e.mean()), 3)
			row["corr_" + tn] = round(float(np.corrcoef(p - 81, T[tn] - 81)[0, 1]), 4)
		row["slope_real_on_pred"] = round(slope0(p.to_numpy(), T.real.to_numpy()), 3)
		bs = [slope0(p.to_numpy()[i], T.real.to_numpy()[i]) for i in (RNG.integers(0, len(p), len(p)) for _ in range(2000))]
		row["slope_ci"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
		grade[name] = row
	out["grade (wins per 162; one season, 30 teams)"] = grade
	# target itself vs actual wins, for scale
	out["target vs actual wins (RMSE)"] = {tn: round(rmse((T[tn] - T.real).to_numpy()), 3) for tn in ("N2x", "N0", "N2")}
	# paired differences with intervals (bootstrap over the 30 teams)
	pdd = {}
	for a, b in (("v2.1", "v2"), ("v2.1 Statcast rule + framing", "v2.1"), ("v2.1", "v1")):
		for tn in ("N2x", "N0", "real"):
			ea, eb = (preds[a] - T[tn]).to_numpy(), (preds[b] - T[tn]).to_numpy()
			bs = [rmse(ea[i]) - rmse(eb[i]) for i in (RNG.integers(0, len(ea), len(ea)) for _ in range(2000))]
			pdd[f"{a} - {b} | {tn}"] = [round(rmse(ea) - rmse(eb), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	out["paired RMSE differences [diff, 2.5%, 97.5%]"] = pdd
	out["conservation (war-v2.1 asserts, all passed)"] = {"mirror + opponents' leftover": cons["team mirror (no player key) + opponents' offence leftover, largest abs per team-season (runs)"],
		"largest offence drift over steps (runs)": max(v["offence drift (runs)"] for v in cons["steps"].values()),
		"largest defence drift over Retrosheet-rule steps (runs)": max(v["defence drift (runs)"] for k, v in cons["steps"].items() if "Statcast" not in k),
		"largest defence drift, Statcast configurations (runs; war-v2 tolerance 0.5)": max(v["defence drift (runs)"] for k, v in cons["steps"].items() if "Statcast" in k),
		"stint vs no-key (wins)": max(v["stint vs no-key team (wins)"] for v in cons["steps"].values())}
	# ---- team table
	tab = T[["g", "real", "N0", "N2x", "N2", "P0", "rs", "ra", "plus_rs", "plus_ra", "d_babip", "d_k", "o_babip"]].copy()
	for name, p in preds.items():
		tab["pred " + name] = p
	for name in ("v2.1", "v2.1 Statcast rule + framing"):
		tab = tab.join(parts[name].add_prefix(name + " | "))
	tab.reset_index().to_parquet(run / "teams.parquet", index=False)
	for name in ("v2.1", "v2.1 Statcast rule + framing"):
		players[name].to_parquet(run / f"players_{name.replace(' ', '_').replace('+', 'and')}.parquet", index=False)
	(run / "grade.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
