# P01. The callout truth test

**Lane:** in-game state / context. **Kind:** predicts. **Status: run.** Write-up: `../poc-callout-truth/RESULT.md`.

**Hypothesis.** Fact kinds differ enormously in how much of their face value carries to the next plate appearance, and the kinds fans are shown most carry least.

**Data.** Retrosheet 1998-2025 (5.0 million plate appearances); pitch data 2023-2025; the 2026 season from MLB's Stats API.

**Method.** Each fact is built from earlier days only and measured against a baseline of who is batting, who is pitching and which hands. Two numbers per kind: the carry rate and the gap between the top and bottom tenths on unseen data.

**The test.** Fit 1999-2014, held out 2015-2025; pitch-level kinds confirmed on 2026. False-discovery control across all kinds. Then a tougher baseline as a self-check.

**Competitor.** The "smart fan" baseline (season lines, platoon, home field), then the same with career memory and park.

**Result.** Batter-vs-pitcher history carries 2%, streaks 1%, clutch nothing; runners-in-scoring-position and home/away splits vanish against the tougher baseline. Survivors: times through the order (21 points by the third look, 13 in 2023-2025), the pitcher's own platoon split (15 to 20 points), fastball speed today (31 points on 2026), whiff rate today (23 on 2026). The pitch-type matchup at three-group level is not established.

**Evidence grade.** C for the survivors (pre-registered, passed on unseen data, adversary was the same agent); X for the dead kinds, with tight intervals.

**Effort spent.** About three hours of one agent. **To finish:** an independent rebuild (one Opus run, about $10), era cuts, and a 2027 freeze.

**Fan value.** Very high. It is the evidence base for wording every callout.
