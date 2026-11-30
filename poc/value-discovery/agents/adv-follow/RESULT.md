# Adversarial check of follow-value and swing-decisions

## Summary (max 250 words; the lead reads this first)

I rebuilt the key numbers with my own code on the same data. The headline numbers mostly replicate. Two interpretations do not.

- **Batter vs runner (worry 1).** follow-value's 0.75 replicates (my joint model: 0.82 fit, 0.72 test; theirs 0.81 / 0.70). The 0.45 does not hold up as attribution evidence. On play-validate-run's own five play types, its loss criterion lands on **0.45 even when every player's "true" credit is set to zero**. So the optimum comes from where the unexplained luck falls, not from speed or the batted ball. With measured Statcast batted balls (2024-25) the same criterion moves to 0.60, which is again exactly the zero-truth optimum. The measured ball explains only 7.6% of the leftover beyond the event. A per-play rule (the batter gets what his measured ball and his own speed predict, the runners get the rest) passes both contamination checks (r = 0.03 each way). The fixed share that best copies it is 0.95. **Recommendation: 0.85, honest range 0.70-0.95.** Where Statcast exists, use the per-play rule.
- **φ (worry 2).** follow-value's "zero slope at φ ≈ 0.5" replicates (0.55 / 0.50), but the reading is overturned. Against an independent defence measure (Statcast team OAA), the as-coded rule needs **φ = 0.97 (0.89-1.05)**. At 0.465 the pitcher still carries 52% of the measured defence behind him. The 0.5 is a balance between two contaminations. A rule that charges the pitcher only for his measured contact clears OAA (slope −0.16, interval includes 0). Both agents support that rule.
- **swing-decisions (worry 3).** The five-way identity and the ownership conservation are exact. Independent eye reliability is 0.78, and 2024→2025 r = 0.83. But eye runs correlate −0.85 with chase rate.

## Verdict table

| claim | grade | evidence (mine vs theirs) |
| --- | --- | --- |
| FV A1: joint-model runner share 0.81 fit / 0.70 test | **confirmed** (number) | Mine 0.82 (0.78-0.86) / 0.72 (0.63-0.79), from my own play-level backfit with a fit-years-only expectation table. Without the context block: 0.72 / 0.69 (theirs 0.76 fit). |
| FV A1: "about 75% belongs to the runners" | **weakened** (meaning) | It is a ratio of *persistent* skill variances (career effects, so it carries the stability assumption). The batter's per-play ball and all luck are left out. The contamination-minimum 0.75 re-derives from their JSON (0.747), but its interval 0.70-0.79 is not produced by any script. |
| FV A2: s = 1 is close | confirmed | Fixed share that best copies the measured per-play rule: 0.95 (0.90-0.95). RMS gap is 0.72 runs at s = 1 vs 0.70 at best. |
| PVR S1c: runner share 0.45 "puts least credit on the wrong man" | **overturned as attribution evidence** | With truth set to zero on their five play types, the optimum is 0.45 (RMS 1.26 at s = 0, the same as their 1.26). With measured balls: physical optimum 0.60 = zero-truth optimum 0.60. |
| PVR S1a/S1b: s = 1 and s = 0 refuted | weakened (s=1) / confirmed (s=0) | s = 0 loses on every criterion. Under the per-play measured rule, s = 1 is near the best; it loses only under the luck-driven criterion. |
| Lab question: is sprint speed a noisy proxy that biases 0.45 down? | refuted as the cause | Within a season, speed's correlation with runner credit (0.32) is at the ceiling its reliability allows (√(0.09 × 0.94) ≈ 0.29). The gap comes from the criterion and from stringer coding (0.45 coded vs 0.60 measured), not from speed. |
| FV C1: credit stops depending on defence at φ ≈ 0.55 / 0.49 | **number confirmed, meaning overturned** | Mine with their instrument: 0.547 (0.49-0.59) / 0.495 (0.40-0.57). Against team OAA 2016-25: as-coded φ0 = 0.97 (0.89-1.05). |
| FV C2: prior φ = 0.465 fine | **overturned** | At 0.465 the pitcher's credit slope on team OAA is 0.42 vs 0.82 at φ = 0. He keeps 52% of the measured defence. |
| FV C3: "φ makes no difference" is wrong in kind | confirmed | The pitcher's dependence on defence swings fully between φ = 0 and φ = 1, by both instruments. |
| PVB: per-ball 64% is fielder play; the as-coded rule leaves a pitcher's own fielders' plays on him | consistent with FV once read correctly | See worry 2. A measured-contact rule clears OAA: slope −0.16 (−0.40, 0.09); D_other 0.14 (0.00, 0.24); 60 team-seasons. |
| FV B1: forced errors are the runner's, all of it | weakened (not rebuilt) | Credit travelling shows a persistent part is his, not that all of it is. PVR and adv-run measure the speed-caused part at about 0.4 runs a season against ±1.3 credited. |
| FV D1/D3/E1 catcher shares | could not check | These are the same persistent-variance criterion as A1. PVR's competing player-level RMS optimum (0.75, per adv-run) is likely luck-driven in the same way. Not rebuilt. |
| FV E3: catcher K/BB effect ±16 runs | weakened (size) | swing-decisions' pitch-level framing SD is 5.1 runs per catcher, which supports their own doubt. |
| SD P1: five-way identity exact; PA telescopes | **confirmed** | Max error 2.2e-16 on a 50k-pitch sample. PA constant −0.002925, SD 3e-17, 182,926 PAs. Each piece matches its stated formula up to the count × hand recentring. It is exact by construction (two pieces are remainders): bookkeeping, not evidence. |
| SD: ownership model conserves | **confirmed** | The owners of each slice sum to the slice on every pitch (max error 1e-16). Totals are equal. No modelled pitch is missing. |
| SD P3: eye split-half r 0.75 | **confirmed** | Independent model (Savant run value, plain bins, day-of-year parity): 0.776 (0.73-0.82) in 2025 and 0.773 in 2024. Theirs 0.75 (0.69-0.79). |
| SD: __Y2Y_EYE__ placeholder | filled here (provisional) | 2024→2025: eye 0.83 (0.79-0.87), total value 0.55, chase rate 0.84 (n = 225). Pitcher raw decision runs 0.52 (0.40-0.64, n = 156). |
| SD: "the eye is the most repeatable batting skill" | weakened | Eye runs correlate −0.85 with chase rate. Beyond chase rate, the year-to-year r is 0.43. It is mostly chase rate priced in runs. |
| SD: deception is a pitcher trait (r 0.50) | confirmed (existence) | My raw (not opponent-adjusted) split-half: 0.37 (2024) and 0.45 (2025). Year to year 0.52. |
| SD: eye follows movers (0.54, n = 32) | weakened | n = 32, same season. The stability assumption is stated, as the owner requires. Too small to lean on. |

## Details

All my code is in this folder and runs from the worktree root. My code shares nothing with the target agents' scripts:

- `adv_common.py`: loaders, my own leftover definition, a play-level backfitting solver.
- `adv_a_joint.py`, `adv_a_statcast.py [K]`, `adv_a_zero.py`: worry 1.
- `adv_c.py`, `adv_c_measured.py`: worry 2.
- `sd_identity.py`, `sd_eye.py`: worry 3.
- Results are in `results/*.json`.

### Worry 1: why 0.75 and 0.45 differ, and which is right

**Leftover.** The leftover is a play's run value minus the usual value of that event in that base-out state. I computed it on plate appearances with runners on and no error charged (2,177,302 plays). The expectation table is pooled over 1998-2014 only, which removes follow-value's small leak of test seasons into the table. On a play with k runners, each runner's share is the leftover / k, as both agents do.

**(a) Replication of follow-value's joint model.**
- The model: leftover = batter effect + runner effect + team-season effect, fitted on single-runner plays.
- Effects are fitted separately on odd and even games. The covariance between the two halves is the variance of true effects.
- Mine converged after 240 iterations.

| period | batter SD/play | runner SD/play | runner share (90% CI) | theirs |
| --- | --- | --- | --- | --- |
| 1998-2014 | 0.0031 | 0.0067 | 0.82 (0.78-0.86) | 0.81 (0.78-0.85) |
| 2015-2025 | 0.0033 | 0.0052 | 0.72 (0.63-0.79) | 0.70 (0.63-0.78) |

The player counts match theirs exactly (807 batters, 813 runners in the fit period). The number is solid.

**What it measures.** It measures only what persists in a player across a whole period. A batter's one-off contribution on a given play (where and how hard he hit this ball, beyond the event code) is not in it. Neither is luck. That is a stability-weighted criterion, the kind the owner warns rewards repeatability.

**(b) Measured batted balls, 2024-2025.**
- Join: Retrosheet plays matched to Statcast's PA-ending pitch on date, batter, pitcher, inning, half and order. Match rate 99.9%. The hit, strikeout and walk calls agree 100%.
- Sample: 100,651 balls in play (no home runs) with runners on, with exit velocity, launch angle and spray.
- **Ball part.** For each ball, the out-of-fold average leftover of its 40 most similar balls: same event class, base configuration and two-out flag, from the other game-parity fold. Exit velocity, launch angle, spray (mirrored by batter hand) and distance define similarity.
- **Batter-speed part.** The remainder regressed on the batter's sprint speed, using the other fold's slope.
- **Runner part.** Everything left over.

Per play:
- The measured ball explains **7.6%** of the leftover (6.8-7.6% for K = 15 / 40 / 120 neighbours).
- Runner speed explains 0.13% of what remains.
- Per player-season: batter ball part SD 0.62 runs; runner remainder SD 1.78 runs.

Contamination checks under this per-play rule:

| check | per-play rule | raw leftover, all to one side |
| --- | --- | --- |
| Runner credit vs the measured ball quality his batters gave him | r = 0.03 | 0.26 (all to runner) |
| Batter's ball part vs the speed of his runners | r = 0.03 | 0.14 (all to batter) |
| Runner credit vs his own sprint speed | r = 0.32 | 0.32 |

Three fixed-share criteria over 940 player-seasons (2024-25) with 60+ opportunities (RMS curves in `results/a_statcast_k40.json`):

| criterion | best s | 90% CI |
| --- | --- | --- |
| Copy the per-play rule's player-season credit | **0.95** | 0.90-0.95 |
| play-validate-run's criterion (truth = ball + batter-speed part for the batter, runner-speed part for the runner), with measured balls | **0.60** | 0.55-0.65 |
| The same criterion with every truth set to zero | **0.60** | 0.55-0.65 |

**(c) The 0.45 on play-validate-run's own play set.**
- Their five play types: lone runner on 1st on a single; lone runner on 2nd on a single; lone runner on 1st on a double; caught fly with a runner on 3rd; caught fly with a runner on 2nd and 3rd empty.
- Retrosheet 2016-2025: 106,791 opportunities and 1,447 player-seasons. That is fewer than theirs: I exclude error plays and require a lone runner.
- With truth set to zero, the RMS curve is 1.26 at s = 0, 0.92 at 0.5 and 1.40 at 1. The minimum is at **0.45**.
- Their reported curve: 1.26 at s = 0, 0.70 at 0.5, 1.52 at 1, best 0.45.

**Why this happens.** When the descriptors explain 3-10% of each play (their R²; mine 7.6%), the RMS criterion is almost entirely about how to share unexplained luck between the batter role and the runner role. It is minimised near Var(batter-role leftover) / (Var(batter) + Var(runner)), whatever the physics says. That makes it a luck-sharing convention, not a test of who caused what. Their stringer-coded location codes add a batter part, partly written after seeing the outcome, and pull the share down: 0.45 coded, 0.55 with coarse codes (adv-run), 0.60 measured (mine).

**Reconciliation.**

| source | runner share | what sets it |
| --- | --- | --- |
| follow-value | 0.70-0.82 | Persistent skill only. Excludes luck. Carries the stability assumption. |
| play-validate-run | 0.45-0.60 | Where luck falls. |
| Measured per-play rule | 0.95 | The measured batter part is small, and the convention gives luck to the runners. |

None of these differences comes from sprint speed being a poor proxy. Speed already reaches the ceiling its reliability allows.

**Recommended share.**
- **0.85, honest range 0.70-0.95**, for seasons without measured batted balls. That is at or above the persistent-skill estimates, and within 0.03 runs RMS of the share that best copies the measured rule.
- Where Statcast exists (2015+), credit by the per-play rule: the batter gets what his measured ball and his own speed predict; the runners share the rest.
- Nothing supports a share below 0.6 as attribution. A share like 0.45 is only a luck-minimising convention, and the lab should say so if it chooses one.

**How much could stable-component bias explain?** The within-season, no-carry, per-play rule gives the runners more (0.95), not less, than the stability-based 0.72-0.82. So stability bias does not explain the runner-heavy answer. What changes the number is how luck is assigned.

### Worry 2: φ, follow-value vs play-validate-bip

**Pot and data.** The pot (from the defence's view) is the run value beyond the usual for the batted-ball type in that base-out state. The table is pooled over 1998-2014 and centred by season. Sample: 3,352,302 balls in play, no home runs, pitchers batting excluded, 2020 excluded. 10,836 pitcher-team-seasons have 100+ balls in play.

**Two allocation forms.** Both keep the team total.
- As coded: the pitcher keeps his own pot minus φ × his balls in play × the team's pot rate.
- Per play: the pitcher keeps (1 − φ) × his own pot.

**Intervals.** Bootstrap over team-seasons. The instruments are team-level quantities, so that is the right level. follow-value resampled pitchers, which is too narrow.

| instrument | form | φ that zeroes the pitcher's slope | slope at 0 / 0.465 / 1 |
| --- | --- | --- | --- |
| staff-mates' pot rate, 1998-2014 | as coded | 0.547 (0.49-0.59) | 0.52 / 0.08 / −0.43 |
| staff-mates' pot rate, 2015-2025 | as coded | 0.495 (0.40-0.57) | 0.47 / 0.03 / −0.48 |
| team OAA per ball in play, 2016-2025 (3,700 pitcher-seasons) | as coded | **0.97 (0.89-1.05)** | 0.82 / 0.42 / −0.03 |
| any instrument | per play | 1.0 by construction | (1 − φ) × raw |

**Why the instruments disagree.**
- Staff-mates' pot rate is not a pure measure of the defence. It also holds the staff-mates' own contact quality and luck.
- Under the as-coded rule, the pitcher is charged φ × the team rate, and the team rate contains those same staff-mates' contact and luck.
- So the zero slope near 0.5 is where two contaminations cancel: half the true defence stays on the pitcher, and he is graded against half his staff-mates' contact and luck.
- Against an independent defence measure (team OAA), the defence disappears from his credit only near φ = 1. There he is graded fully against his staff-mates: slope −0.45 on their pot rate.
- No fixed φ, in either form, is clean. That is play-validate-bip's "any single φ can be right: refuted", reached a different way.

**The rule both support.**
- The pitcher is charged the contact-expected pot of each ball, from exit velocity, launch angle, spray and distance. The fielders get the rest, in full, per play.
- In 2024-2025 (237,940 balls in play, 99.6% measured, 60 team-seasons), this pitcher credit has slope −0.16 (−0.40, 0.09) on team OAA.
- Its slope on staff-mates' pot rate is 0.14 (0.00, 0.24): small, and expected if staffs or parks share contact quality.
- Measured contact explains 22% of the pot per ball.
- So follow-value's invariance logic and play-validate-bip's physics agree on this per-play rule.
- Before 2015 there is no clean fixed φ. As coded with φ ≈ 0.5 balances the two contaminations, but it leaves about half the team defence and all of the pitcher's own fielder luck on him (play-validate-bip's 6.3 runs RMS). Report it as a compromise, not as "credit stops depending on the defence".

**Stability.** The φ slope tests use the same team-season, so no value is carried across seasons. The misreading comes from a confounded instrument, not from stability. follow-value's joint-model φ (0.60 fit vs 0.87 test, unstable) does use career effects.

### Worry 3: swing-decisions

**Identity** (`sd_identity.py`, on their saved ledger):
- On 50,000 random pitches, value = location + decision + contact + call + ball in play + unmodelled, with max error 2.2e-16.
- Each piece matches its stated formula. Decision runs = (Es − Et) × (1 − p) on a swing and −(Es − Et) × p on a take, up to a constant per fold × count. Contact is exactly zero on takes, and the call slice is exactly zero on swings.
- Every plate appearance sums to its linear-weight value minus 0.002925 runs (SD 3e-17).
- Caveat: exactness holds by construction, because the ball-in-play and call slices are remainders. It proves the bookkeeping, not the model.

**Ownership conservation** (708,745 modelled pitches): the owners of each slice (pitcher, batter, catcher, umpire bucket) sum to the slice on every pitch (max error ≤ 1.1e-16). No modelled pitch is missing.

**Eye runs, independent rebuild** (`sd_eye.py`):
- The definitions follow their RESULT text. The models are my own:
  - pitch value = Savant's `delta_run_exp`, not their linear-weight ledger;
  - plain 0.25 ft × 1/8-of-zone bins, shrunk toward the same bin without batter hand, then toward the count;
  - folds by day-of-year parity.
- 2024 comes from the lead's daily raw files (regular season, all days through 2024-09-30). The assembled `2024.parquet` did not exist yet, so the 2024 figures are provisional.
- Results:
  - Split-half eye: 0.776 (0.73-0.82, n = 327) in 2025 and 0.773 (n = 351) in 2024. Theirs 0.75.
  - Total value per pitch: 0.29 in 2025 (theirs 0.27).
  - **2024→2025** (1,000+ pitches each season, n = 225): eye 0.83 (0.79-0.87), total 0.55, chase rate 0.84.
  - Pitcher raw decision runs year to year: 0.52 (0.40-0.64, n = 156).
  - Eye correlates −0.85 with chase rate in both seasons. The part of 2024 eye not explained by 2024 chase rate correlates 0.43 with 2025 eye.
- Reading: eye runs are real and highly repeatable, but mostly a run-valued chase rate. Its repeatability is not a new finding about value.
- Their RESULT.md still has five unfilled placeholders: `__Y2Y_DATA__`, `__Y2Y_EYE__`, `__Y2Y_EYE_ROW__`, `__Y2Y_DEC_ROW__`, `__Y2Y_TABLE__`. The numbers above can stand in until their `yoy.py` runs on the finished 2024 file.

## Threats

- **My batted-ball model** is a 40-neighbour average. A richer model could raise the ball part above 7.6%. That would lower the copy-the-rule share and raise neither of the others. Across K = 15 to 120 the shares did not move.
- **The leftover splits equally among runners.** The batter-runner's own extra bases on the play (taking second on the throw) sit inside the leftover and go to the runners on base under every rule here. That misattribution does not depend on the share. A destination-level split (each runner's own advance, from Retrosheet's runner-destination fields) is the real fix.
- **Who gets luck is a convention.** The 0.95 assumes unexplained luck goes to the runners. No test can settle that. I give a range for this reason.
- **Team OAA** omits traded players' rows ('---'), which adds noise but should not move the zero point. If OAA's difficulty model leaked some pitcher contact quality, the 0.97 would be biased. I cannot rule that out.
- **2024 Statcast was read from daily raw files** before the lead assembled it. The regular season looked complete through Sept 30, but I did not validate it against the final file.
- **Multiple comparisons.** About 25 headline estimates. I tuned nothing toward a target. The neighbour count was varied three ways and is reported in full.
- **Not rebuilt:** follow-value B, D and E; their mover and roster tests (T1, T3); swing-decisions' contact physics, command and count slices; their ownership-model reliabilities.
- No rWAR or fWAR was used or written.

## Next

- Split the advancement leftover by runner destination (batter-runner included). Then rerun the per-play rule with Statcast for 2016-2025, once the seasons arrive, to replace 0.85 with a measured per-play credit.
- Adopt the measured-contact pitcher rule for 2015+. Before that, keep φ ≈ 0.5 labelled as a compromise. Test a pre-Statcast proxy: Retrosheet `loc` and hit type as the contact expectation, checked against team OAA in 2016-2025.
- Re-run play-validate-run's steal and blocking optima with the zero-truth control. adv-run's player-level catcher share of 0.75 may be luck-driven too.
- swing-decisions: run `yoy.py` on the finished 2024 file. Report eye runs beside chase rate, and an "eye beyond chase" piece.
