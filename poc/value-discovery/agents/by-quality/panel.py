"""by-quality, stage 5: the report panel (markdown tables from results/*.csv).

Rows = deciles of each system's own predicted wins; columns = systems; cells = mean residual A
(actual - predicted wins) with its bootstrap interval. Also the same binned by neutral expected
wins N2x and by actual wins (the last with the regression-to-the-mean built-in effect beside it).
Writes results/panel.md. Run from the worktree root:
  python3 poc/value-discovery/agents/by-quality/panel.py
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
COLS = ["v1", "v2", "v2 a1 and a2 off", "B-R published", "FanGraphs second-hand"]
SHORT = {"v1": "ours v1", "v2": "ours v2", "v2 a1 and a2 off": "v2, a1+a2 off", "B-R published": "B-R published", "FanGraphs second-hand": "FanGraphs 2nd-hand"}


def table(d: pd.DataFrame, era: str, resid: str, by: str, ci: bool = True) -> str:
	x = d[(d.era == era) & (d.residual == resid) & (d.binned_by == by)]
	head = "| decile | " + " | ".join(SHORT[c] for c in COLS) + " |\n|" + "---|" * (len(COLS) + 1) + "\n"
	body = ""
	for k in range(1, 11):
		cells = []
		for c in COLS:
			r = x[(x.system == c) & (x.decile == k)]
			if r.empty:
				cells.append("")
				continue
			r = r.iloc[0]
			cells.append(f"{r['mean']:+.1f} ({r.lo:+.1f}, {r.hi:+.1f})" if ci else f"{r['mean']:+.1f}")
		body += f"| {k} | " + " | ".join(cells) + " |\n"
	return head + body


def main() -> None:
	d = pd.read_csv(HERE / "results" / "deciles.csv")
	out = []
	for era in ("2015-2025 ex 2020", "1998-2014"):
		out.append(f"### Residual A (actual - predicted wins), by decile of the system's own prediction, {era}\n\n" + table(d, era, "A", "own prediction"))
	for era in ("2015-2025 ex 2020", "1998-2014"):
		out.append(f"### Residual E (neutral expected N2x - predicted), by decile of the system's own prediction, {era}\n\n" + table(d, era, "E_N2x", "own prediction", ci=False))
		out.append(f"### Residual E (neutral PythagenPat on real runs N0 - predicted), by decile of the system's own prediction, {era}\n\n" + table(d, era, "E_N0", "own prediction", ci=False))
		out.append(f"### Residual A by decile of neutral expected wins N2x, {era}\n\n" + table(d, era, "A", "neutral expected wins N2x", ci=False))
		out.append(f"### Residual A by decile of ACTUAL wins, {era} (selection built in: see quality.json)\n\n" + table(d, era, "A", "actual wins", ci=False))
	sim = json.loads((HERE / "results" / "quality.json").read_text())["regression to the mean built into binning by actual wins"]
	rows = "| system | era | observed slope | built-in (permutation) | built-in (analytic) | observed top-bottom | built-in top-bottom |\n|---|---|---|---|---|---|---|\n"
	for k, v in sim.items():
		s, e = k.split(" | ")
		if s in COLS:
			rows += f"| {SHORT[s]} | {e} | {v['observed slope (resid A on actual)']:+.3f} | {v['permutation built-in slope']:+.3f} | {v['analytic built-in slope var(r)/var(actual)']:+.3f} | {v['observed top-minus-bottom decile (wins)']:+.1f} | {v['permutation built-in top-minus-bottom decile (wins)']:+.1f} |\n"
	out.append("### Binning by actual wins: observed vs built-in regression to the mean\n\n" + rows)
	(HERE / "results" / "panel.md").write_text("\n\n".join(out) + "\n")
	print("\n\n".join(out))


if __name__ == "__main__":
	main()
