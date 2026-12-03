# P03. The metric tournament

**Lane:** swing decisions and contact; pitch physics. **Kind:** predicts. **Status: run.** Write-up: `../poc-metric-tournament/RESULT.md`.

**Hypothesis.** A mechanical generator plus an honest harness can find season-level measurements that add to the best public numbers, and can tell them from the false positives that any search of hundreds produces.

**Data.** Pitch data 2023-2025; 2026 outcomes from the Stats API.

**Method.** 210 candidates per population from a fixed grammar. Explore on 2023 → 2024, select with false-discovery control and a reliability floor, validate on 2024 → 2025, confirm on 2025 → 2026.

**Competitor.** This season's wOBA, expected wOBA, strikeout and walk rates, age, playing time (plus fastball speed for pitchers).

**Result.** Pitchers: 9 of 158 "significant" where chance gives 8; none survive. Hitters: 14 selected, 11 keep their sign through 2026, all of them bat speed or 90th-percentile exit velocity; adding the best four cuts confirm-season squared error by 1.6% with an interval that includes zero.

**What it proves.** The machine works at small scale: it rejected the loudest false lead (sweet-spot rate) on reliability, let two false positives through out of fourteen (as a 10% rule should), and found the two measures analysts already trust. It did not find anything new at season level.

**Evidence grade.** C for bat speed and top-end exit velocity adding to the public set (consistent sign in three pairs; final check inconclusive).

**To finish.** More outcomes, a wider grammar (trends, sequences, pairs), more seasons, and a Savant-free version. About a week; about $30 of agent runs.

**Fan value.** Indirect. This is the engine, not a stat.
