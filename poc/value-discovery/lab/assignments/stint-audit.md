# Audit: is every team-total test split by team stint?

Read the "Owner rule on traded players" in COMMON.md. Audit the prior study's code and data for it. Read `poc/war/assemble.py`, `credit.py`, `attribution.py`, `adjust.py`, `evaluate_team.py`, `evaluate_predict.py`, `evaluate_player.py`, `targets.py`, `presence_eval.py`, `sources.py` and the tables in `$WARDATA`.

For each test in `poc/war/REPORT.md` (4.3 other-half; 4.4; 4.5 real wins pooled; 4.6 same-season; appendix A forecasting; appendix B; the conservation ledger 3.3; the B-R conservation-gap audit), answer with code line references:
1. Is each player's WAR attached to a team by the team he played that game for (per-game or per-stint), or by a season total / last team / most-games team?
2. For the published rWAR (bbref daily files: per-stint rows with `stint_ID`/`team_ID`) and the second-hand fWAR file: were per-stint rows used, or season totals assigned to one team? For the fWAR file, does it even have stints? If not, how were multi-team players handled, and how many player-seasons and how much WAR are affected?
3. Position adjustments, replacement-level runs, park and schedule terms: are they also per stint?
4. In appendix A (forecast), prior-season WAR is intentionally a carried-over rate: confirm that playing time in the target season is per team stint.
Verify empirically, not just by reading: pick the multi-team player-seasons (e.g. deadline movers) and check that the sum over a team's players of the WAR column used in each test equals the sum computed from per-game credit restricted to that team's games. Quantify any discrepancy (runs per team-season; number of team-seasons affected).
If anything used whole seasons, write a corrected computation in your folder (do not edit `poc/war/`), re-run the affected result, and report old vs new numbers. Do not write per-player or per-team rWAR/fWAR values into your files; aggregate error metrics are fine.
