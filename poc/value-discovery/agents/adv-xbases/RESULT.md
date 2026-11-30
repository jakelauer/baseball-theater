# Adversarial check of owner-xbases (XBC+, the PCA effect)

## Summary (max 250 words; the lead reads this first)

I re-ran the league-level PCA effect with independently written code (Retrosheet plus Statcast sprint speed, same fit/confirm split). It **reproduces**: +0.42 gifts per 100 PA per ft/s (theirs 0.42 [0.36, 0.48]; mine 0.417 [0.359, 0.475]). Extra controls (catcher, park, batting team, outs, third base, score, inning, hands, lineup slot) change nothing (0.422).

Three things weaken the write-up:
1. **About 60% of the "PCA effect" is steal exposure, not defences cracking.** Fast runners attempt more steals/pickoff throws (+3.2 attempts per 100 PA per ft/s). Given an attempt, the chance of a throwing error does not rise (−0.01 [−0.33, 0.31]). Without any attempt in the PA, the effect is 0.22 [0.17, 0.27].
2. **"Bad-defence bases do not follow the mover" is a power failure, not a clean refutation.** If the whole league-level speed effect were the runner's own, I simulate a mover slope of only ~0.04. Their mover interval [−0.03, 0.07] contains that, and contains their own stayer slope (0.06). On my own measure (gift PAs while on base) the credit does travel (movers 0.14 [0.03, 0.24], stayers 0.15).
3. **The recommended rule is not exactly conserving.** About 13% of a play's leftover run value (R² 0.87 held out) is assigned to nobody. Team-season sums of that remainder have SD 12 to 19 runs.

Coverage of sprint speed on first-base runner PAs is 98 to 99.8%, so selection there is not a concern. I did not rebuild their XBC+ reliabilities.

## Verdict table

| claim (their id) | grade | one-line evidence |
| --- | --- | --- |
| Defences give away +0.42 gifts/100 PA per ft/s with a faster runner on first | **confirmed** | mine 0.417 [0.359, 0.475]; fit 0.406, confirm 0.432; unchanged with extra controls (0.422) |
| Dose-response is not confounded by pitcher, batter, lineup slot, game state, catcher, park, scorer | **confirmed** | batter-season + pitcher-season FE (theirs), then + catcher-season, park-season, batting-team-season, outs, 3rd base, score, inning, handedness, slot: 0.42 either way |
| ...and it reflects defences giving more away | **weakened** | 0.26 of 0.42 is errors on steal/pickoff throws, driven by more attempts; per attempt, no change (−0.01); no-attempt PAs: 0.22 |
| Error on batter's own play +0.06 | confirmed | mine 0.062 [0.032, 0.091] |
| Bad-defence bases while he is on do not follow a mover (slope 0.01) = "refuted" | **weakened** | underpowered: pure-speed hypothesis predicts ~0.04, inside their interval; my gift measure follows (0.14) |
| Recommended rule is conserving ("nothing moves") | **weakened** | remainder 13% of leftover value unassigned; team-season remainder SD 12 to 19 runs |
| Sprint join coverage / selection | confirmed | 98.1 to 99.8% of first-base PAs have a sprint speed; slope same for runners with 50+ competitive runs (0.41) |
| XBC+ reliabilities (0.58 y2y etc.), slot weights, batter-outcome transfer, ROE-to-first, 2025 leaders, PCA case | could not check | not rebuilt; needs their full runner-play table |

## Details

All code here is mine (`pa_build.py`, `pca_reg.py`, `mover.py`, `mover_an.py`, `conserve.py`; outputs `pca_reg.txt`, `mover_an.txt`, `conserve.txt`). Data: Retrosheet 2016-2025 minus 2020, regular season; Statcast sprint speed joined by MLBAM to Retrosheet through the Chadwick register (0 unmatched ids).

### 1. The PCA dose-response (their worry 1)

Sample: PAs that start with a runner on first and second empty, intentional walks dropped. Mine: 384,036 (theirs 379,788 after dropping missing speed; mine 379,788 with speed, the same count). "Gift" = any wild pitch, passed ball, balk or error in the PA. Cluster-robust by runner.

| spec | gifts per 100 PA per ft/s |
| --- | --- |
| theirs: batter-season + pitcher-season FE | 0.417 [0.359, 0.475] |
| + catcher-season, park-season FE, outs, 3rd base occupied, score margin, inning, pitcher/batter hand, lineup slot | 0.422 [0.364, 0.480] |
| + batting-team-season FE instead | 0.418 [0.361, 0.476] |
| fit 2016-21 / confirm 2022-25 | 0.406 / 0.432 |
| runners with 50+ competitive runs (sprint well measured) | 0.411 [0.350, 0.472] |

So the dose-response is not an artifact of who bats behind a fast runner, who pitches, who catches, the park or the situation. Multiple comparisons: ~15 specs, all agree; none was selected.

**What it is made of (new):**
- Attempt rate (steal, caught stealing, pickoff) rises +3.2 per 100 PA per ft/s [2.99, 3.43] on a base of 6.9.
- Errors on steal/pickoff throws (0.26 of the 0.42) are exposure: per attempt the slope is −0.009 [−0.33, 0.31] (26,421 attempt PAs).
- In PAs with no attempt: gifts +0.217 [0.165, 0.269]; WP/PB/balk alone +0.146 [0.105, 0.187]. A wild pitch is only scored when a runner advances, so part of that is a scoring convention that favours fast runners, as they note.
- By speed bin (gifts not from steal throws, per 100 PA): ≤25.5 ft/s 3.77, 25.5-27 4.04, 27-28.5 4.34, >28.5 4.39. The effect flattens above 27, so a linear slope over-states the very fastest.

Plain reading: fast runners cause the gifts mainly by running more; the "defence rattled by speed" part is roughly 0.2 per 100 PA per ft/s. Their size (about 2.5 gifts a season for +3 ft/s) is right, but most of it is the runner's own steal attempts, which XBC+ already credits in its steals bucket. **Crediting the gifts bucket to the runner on top of the steals bucket would double count the throw errors**; their rule says own steals and own bad-defence bases are separate buckets, and their own bad-defence definition includes "errors on pickoffs and steal throws". Whether those fall in both is something I did not check in their code.

### 2. Is the null a power failure? (their worry 2)

I could not rebuild their bases-based statistic, so I built a simpler own-measure: per player-season, the share of PAs that began with him on a base in which any gift occurred (3 base slots, a PA counts once per runner). 1,528 consecutive-season pairs (2016-25, 150+ opportunities each): 333 movers, 1,195 stayers. Intervals are bootstraps over players (500 draws).

| | slope on his own old rate | new team-mates' rate |
| --- | --- | --- |
| stayers | 0.154 [0.083, 0.215] | n/a |
| movers | 0.135 [0.033, 0.241] | 0.447 [0.145, 0.748] |

So **on this measure the gifts do follow him** (its steal-throw component is his own behaviour), and the team-mate baseline also matters. This differs from their 0.01, which uses bases, runs, and a stricter bad-defence definition. The "refuted" depends on the definition.

Power simulation (my sample): suppose a player's true gift rate is exactly the league-level speed line (slope 0.0020 per ft/s per opportunity, SD of speed 1.39 ft/s) and nothing else. Variance from speed would be 7.7e-6 against binomial noise 1.6e-4 per player-season. Simulated mover slope: **0.042, SD 0.054** (300 draws). So in my sample a speed-only world and a null world are both well inside noise. Their sample is about 3.7 times larger in movers (1,247), so the SD of their slope is roughly 0.03, and a speed-only world (slope ~0.04) sits about one SE from their 0.01. Their interval [−0.03, 0.07] contains the speed-only value and their own stayer slope (0.06 [0.03, 0.10]). Correct statement: "cannot tell apart from zero or from a pure speed effect", not "refuted". The conclusion that credit should not be given for team-mates' bases is separately supported by their other rows (team-mates' bad-defence bases: year-to-year ≈ 0).

### 3. Sprint coverage and selection (their worry 3)

Of 384,036 runner-on-first PAs, 98.1 to 98.2% have a sprint speed in 2016-2021 and 99.7 to 99.9% in 2022-2025; 4,248 missing PAs from 653 runners, a median of 3 PAs per missing runner-season (call-ups and one-off runners). Median competitive runs of joined runners: 167 (5th percentile 39). The slope for runners with under 25 runs is 0.34 [−0.21, 0.88] (only 8,783 PAs). The selection worry applies to player-season analyses (reliability, movers), where regulars are chosen by playing time. Speed-based league-level slopes are not materially affected. The 1998-2014 proxy "q" I did not check.

### 4. Conservation of the recommended rule (their worry 4)

I rebuilt the rule on plate-appearance plays with a man on (2016-2025 minus 2020; 715,614 plays). Cell = batting-event class x bases x outs; leftover = actual run change (`dre`, the prior study's) minus the cell mean; a regression of the leftover value on leftover bases and outs by origin base and outs (cell means and weights fit on 2016-19, scored on 2021-25).

- Leftover run value explained by the runners'/batter's leftover bases and outs: R² **0.898 in fit, 0.87 held out** (theirs: 0.90). Matches.
- Unexplained remainder per play: SD 0.069 (fit) / 0.075 (held out), mean ~0.
- The rule credits the explained part and nobody gets the rest. Team-season sum of the remainder: SD **18.9 runs in-sample, 11.6 held out** (with a +6 mean shift from era drift), against 22 and 18.5 for the team-season sum of the leftover itself. Independent play-level noise alone would give about 3.6, so the remainder is team-correlated.
- The identity that is exact: leftover sums to 0 by cell (max error 3e-13, in fit). Their `load_rr` also re-centres every bucket to zero by season and base, so "sums to zero across the league" is true by construction, not a check.

So the claim "nothing moves, the team total does not change" is true only of the idealised bases-bucket accounting. Valued in runs, the credits do not sum to the team's real leftover run value. A conserving version needs a rule for the remainder. I did not diagnose its source (my reconstruction may differ from theirs, though the 0.90 R² agrees).

### Not re-run

XBC+ reliabilities, slot weights, batter-outcome transfer, ROE-on-grounders with fielder fixed effects, 2025 leaderboards and PCA's own numbers. Reason: they need the full runner-play table, which does not exist outside their scratch folder, and this budget went to the four specific worries.

## Threats

- My gift measure differs from their bases measure: opposite mover conclusions show definition sensitivity, not that either is wrong.
- The power simulation assumes the speed line carries the whole effect and is stable year to year; real speed changes within player would cut the expected slope.
- Conservation: my cell classes are coarser (hit-type letter, no ball location); the remainder SD may be partly mine. Fit seasons for the cell means and weights are 2016-19 only.
- The no-attempt split conditions on a post-treatment outcome (attempts), so 0.22 is a lower-bound style estimate of the non-steal effect, not a causal one.
- Clustering is by runner; pitcher and batter FE are included but I did not two-way cluster.
- 2025 leaders and Crow-Armstrong figures not checked.

## Next

- Rebuild their mover test with two definitions side by side (bases vs gift events) and report minimum detectable slopes.
- Check in their `components.py` whether throw errors on steal attempts land in both "own steals" and "own bad-defence bases".
- Find the source of the team-correlated remainder (RE state interactions, DP, runs on a single).
- Re-estimate the PCA effect on Statcast pitch data (pickoff throws, pitch locations, pitch-outs) once seasons are complete.
