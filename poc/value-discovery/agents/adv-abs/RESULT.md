# Adversarial check of: abs-challenge (ABS challenges)

## Summary (max 250 words; the lead reads this first)

I rebuilt the target's main numbers from its raw downloads with my own code (`r1`–`r6`). Nothing was downloaded.

- **Counts, join, runs moved: confirmed exactly.** 10,557 challenges. Batters win 48.9%, catchers 58.6%, pitchers 39.7%. All 10,557 match the pitch export on an exact key with no ambiguous keys. Flipping overturned pitches gives the export's final call 100% of the time. Overturns moved 984 runs: 422 to batters, 562 to defences. The team net SD is 6.42, but coin-flip luck alone gives 5.8 of it.
- **The cost of a lost challenge is overturned as a price.** A value-function estimate puts it at **0.044 runs [0.040, 0.050]**, or about 0.039 if failures are timed mid-inning. The target says 0.029, with an interval that is far too narrow. Its rule undercounts the first loss and overcounts an early last loss. The cost depends strongly on state: 0.07 for the first loss in the early innings, 0.12 for the last, falling to 0.005 and 0.02 in the ninth. "Players are far too careful" is **weakened**. At cheap counts early, players sit near break-even. The room to gain is at high-value counts.
- **Accuracy as a skill:** for catchers this is **overturned**. After adjusting for situation, catchers' overturn rates spread more than luck allows: Var(z) = 1.75 [1.30, 2.22], so the true SD is about 5 points. For batters there is no detectable skill, but an SD above about 6 points is not excluded either. Willingness (0.70 / 0.77) and the reliability of challenge runs above average (about 0.3) are **confirmed**.
- **Framing: weakened, and a measurement-plane artefact was found.** Savant's `plate_z` is the height at the front of the plate in 2025 and at the middle in 2026, about 0.97 in lower for the same pitch. This distorts the edge-by-edge comparison; once corrected, the umpire change is real and larger. On a common pool of catchers, the repeatable SD ratio is 0.70 [0.46, 1.04] before take-backs and 0.58 [0.38, 0.86] after. The 0.6 point estimate holds, but the range should be about 0.4–0.9.
- **Credit rule:** the pitch-level mirror holds and there is no double count. But **scarcity charges (141) do not equal refunds (78)**: every team is net debited.

## Verdict table

| claim (target id) | grade | one-line evidence (theirs → mine) |
| --- | --- | --- |
| 10,557 challenges; overturned by role 48.9 / 58.6 / 39.7% (C1, §1) | confirmed | identical from raw JSON (`r1`): 4,765 / 5,613 / 179; every batter challenge is on an original strike, every defence challenge on an original ball |
| Join to the pitch export; original call = flip the overturned | confirmed | exact key (game, batter, pitcher, count, location to 0.001 ft): 10,557 / 10,557, 0 ambiguous; flip rule matches the export's final call on 100% |
| 984 runs moved (422 batters, 562 defences) at lab prices | confirmed | 984.3 / 421.9 / 562.4; lab price rebuilt from the 2025 file (all regular season; 0-0 0.072 … 3-2 0.584) |
| Team net SD 6.4 runs per 162; "weak" team trait (C13) | confirmed | 6.42 [4.91, 7.52]; random overturns at league rates on each team's own challenge list give 5.78 (5–95%: 4.8–6.8) → mostly noise |
| A lost challenge costs 0.029 [0.028, 0.031] (C5) | **overturned** | value function, controlled for wrong calls available: 0.044 [0.040, 0.050]; within-team 0.045; mid-inning timing ≈ 0.039. Their interval omits model uncertainty |
| Last challenge lost in innings 1–3 costs 0.15–0.18 | weakened | 0.117–0.122 (B2); their rule assumes the restored challenge is never lost |
| "Players are far too careful" (C6 consequence) | weakened | with state costs, break-even at 0-0 in inning 2 is 49% (first loss) / 62% (last loss); observed success at cheap counts is 53–57% (batters), 59–66% (catchers). Under-challenging holds at price ≥ 0.2 counts (break-even 8–17%, success 40–51%) and late |
| Most-willing quarter: same success (C6) | confirmed (batters), weakened (catchers) | batters flat within count bands (0.55→0.53; 0.40→0.41); catchers fall slightly (0.66→0.61; 0.57→0.51) |
| Accuracy is not a skill (C2) | **overturned for catchers**; underpowered for batters | catchers: beta-binomial true SD 0.047 [0.028, 0.068]; situation-adjusted Var(z) 1.75 [1.30, 2.22]; odd/even (calendar days) 0.31 [0.04, 0.54]. Batters: SD MLE 0.02 [0.00, 0.06]; Var(z) 1.14 [0.93, 1.35]; an SD of 0.05 would give an expected odd/even r of only 0.09 at their samples |
| Willingness r 0.67 / 0.70 (C3) | confirmed | 0.70 [0.58, 0.79] batters, 0.77 [0.63, 0.86] catchers, with my opportunity definition and split |
| Challenge runs above average reliability 0.26 / 0.30 (C4) | confirmed | 0.33 [0.19, 0.47] / 0.28 [0.04, 0.54] (with hindsight, as theirs); ranking unchanged at cost 0.044 (r = 0.994) |
| Hindsight inflates the skill stat (assignment's worry) | not supported | batters: the hindsight-free version is *more* reliable (0.42), because it keeps umpire luck, which itself repeats (r = 0.27); catchers: 0.18 vs 0.28 with hindsight |
| Edge strike rates 22.3% → 16.9% at 1–2 in outside; umpires changed (C11) | confirmed in direction, numbers corrected | 2025 `plate_z` is at the plate's front edge, 2026's at its middle (`r4b`: residual 0.00 in either way). With 2025 moved to mid-plate: 26.7% → 17.5%. The change now looks the same on every edge (top, bottom, side, corner). Without the correction, the bottom edge falsely appears to *gain* strikes |
| Framing repeatable SD ratio 0.52 [0.27, 0.83]; observed 0.71 (C10) | weakened | common zone, common pool (39 catchers with 3,000+ takes in both seasons), paired bootstrap: repeatable 0.70 [0.46, 1.04], observed 0.76 [0.56, 1.04] |
| Scale framing by 0.6 (0.45–0.75) in 2026 | weakened (point holds, range too narrow) | measured directly after batters' take-backs: observed 0.66 [0.49, 0.90], repeatable 0.58 [0.38, 0.86] |
| Batters claw back 16% of framing (C12) | confirmed, but mostly mechanical | slope −0.154 [−0.21, −0.10]; random take-backs at the same 18.2% rate give −0.108 [−0.15, −0.06], so about 70% is good framers simply having more out-of-zone strikes to lose |
| Credit rule: ledgers mirror pitch by pitch; no double count on catcher wins | confirmed | max \|defence + batting\| = 8e-17 over 367,766 called pitches; on catcher wins, framing debit + challenge line = (1−p)·P exactly |
| Credit rule: scarcity charges equal refunds "by construction" | **overturned** | charges 141.3 vs refunds 78.1; every team is net debited +0.7 to +3.0 runs; 57% of team-games have a charge and no refund |
| Credit rule as worded for the batting side | weakened (ambiguous) | read literally, batters' challenge line is debited 562 runs on challenges they never made; the symmetric reading fixes it |
| Folder hygiene | confirmed | committed: code, `RESULT.md`, `INVENTORY.md`, `out/*.csv` of our own stats (leaders 10+10 rows, umpire tax 10 rows); raw, parquet and logs are git-ignored; no rWAR/fWAR anywhere |

## Details

All scripts are in this folder and run from the worktree root under `nice -n 19`, each in under 20 seconds, on one core with less than 1.5 GB. Logs are in `scratch/`. Inputs, all read-only: the target's `scratch/raw/svc_catching-team_*.json` (challenge rows), `scratch/called2026/*.parquet` (raw daily called-pitch export), `scratch/raw/sav_pitch_2026-09-21.csv` (one full 2026 day, used only for the plane test), and the lab's `data/savant_pitch/2025.parquet`. None of the target's code was imported or executed.

### 1. Counts, join, runs (`r1_rebuild.py`)

- I re-parsed the 30 raw JSON files: 27,116 rows, all with distinct play ids. 10,557 are challenges; 5,686 were overturned (53.86%).
- Join: I built my own exact key from rounded locations, rather than the target's tolerance search. Every challenge matched one export row, and no export key was ambiguous. Original call rebuilt from the export's final call plus the overturn flag: matches Savant's `original_isStrike_ump` on 100%.
- Lab count price: mean `delta_run_exp` of a ball minus that of a called strike, by count, from 2025. The 2025 file holds only regular-season games. It reproduces the target's table exactly.
- Team net (own overturns' runs minus opponents'): SD 6.42 [4.91, 7.52] per 162 games, range −11.9 to +13.1; the nets sum to 0.
  - As a noise benchmark, I kept each team's actual challenge list and made each overturn a coin flip at the role's league rate. That alone gives an SD of 5.8. Little team skill is left in one season.
- My ABS verdict (ball touching the rectangle) agrees with the challenge outcome on 99.96% of challenges.

### 2. Cost of a lost challenge (`r2_cost.py`, `r2b_cost.py`)

**Replay.** I wrote my own replay of challenges remaining. It finds no challenge made with zero left, and 7.07% of called pitches come with none left (target 7.0%). The target's aggregate rule, rebuilt, gives 0.030 (78.1 + 69.4 runs over 4,871 failures). With each team's own capture shares, 0.030 again.

**Why that rule is not a price.** It charges a *first* loss only for the "caution" gap while holding one, and ignores that the team is now one failure from having none. It charges a *last* loss as if the restored challenge would capture at the one-left rate for the rest of the game and never be lost itself. Spreading the total over all failures gives an average, not the marginal cost a decision faces.

**My estimate: an empirical value function.**
- For every team-game and every inning 1–9, I recorded:
  - the challenges held at the inning's start;
  - the runs the team *later* gained from its own overturns;
  - the run value of all wrong calls later made against it.
- B uses mean later gains. B2 uses the capture ratio × mean wrong-call runs available, which removes "bad-umpire games".
- Cost(i) = V(i, r) − V(i, r−1), weighted by where the 4,754 regulation failures actually happened.
- Bootstrap: 300 draws over games.

| inning | first loss (2→1), B2 [95%] | last loss (1→0), B2 [95%] |
| --- | --- | --- |
| 1–2 | 0.070 [0.051, 0.090] (inning 1 uses inning 2) | 0.117 [0.097, 0.136] |
| 3 | 0.061 [0.049, 0.075] | 0.109 [0.094, 0.121] |
| 4 | 0.051 [0.039, 0.063] | 0.100 [0.089, 0.111] |
| 5 | 0.048 [0.039, 0.057] | 0.084 [0.075, 0.093] |
| 6 | 0.035 [0.026, 0.044] | 0.074 [0.066, 0.082] |
| 7 | 0.022 [0.016, 0.030] | 0.060 [0.054, 0.067] |
| 8 | 0.011 [0.005, 0.017] | 0.042 [0.037, 0.047] |
| 9 | 0.005 [0.002, 0.009] | 0.022 [0.018, 0.025] |

- **Average per failure: B 0.043 [0.037, 0.049]; B2 0.044 [0.040, 0.050]; B2 within each team, then averaged over the 30 teams, 0.045** (SD over teams 0.015).
- First losses average 0.040 and last losses 0.055.
- V is measured from the inning's start, but failures happen mid-inning. Averaging each inning's cost with the next inning's lowers the overall figure to **about 0.039** (my hand calculation from the B2 table).
- My range for the price is therefore **0.035–0.050**, against the target's 0.029 [0.028, 0.031].
- **Selection checks.**
  - The teams that run out early are the aggressive ones: team challenge rate against the share of games out of challenges by the 5th, r = 0.56.
  - But the within-team estimate is unchanged, so the gap between the two estimates is about how cost is defined, not about which teams run out.
  - Remaining bias: a team holding one because *today's* challenger is aggressive inflates V(i, 1), which makes my first-loss cost a slight underestimate.
  - Teams holding their last challenge challenge both wrong calls (16–35% vs 23–38%) and correct calls (0.7–3.0 vs 1.1–4.5 per 100) less often, with about the same success. That is real caution, not a different pool.
  - The 23 games with the system but no challenge at all are left out of my V. This lowers all V values a little and barely moves the differences.
- **Savant's own fields.** On failed challenges `sz_challenge_lost_runs` is a flat 0.21, the "0.2". `sz_challenge_runs_cost` averages 0.031 and falls with inning (0.055 in the 1st). It is a state-dependent cost, but its formula is undocumented. It agrees with the target's average, not with my marginal estimate, so "Savant agrees" shows the two methods match. It does not show that 0.03 is the right price.
- **"Far too careful."** Break-even confidence is p\* = cost / (cost + price). With B2 costs:

  | spot | first-loss p\* | last-loss p\* |
  | --- | --- | --- |
  | 0-0, 2nd inning | 0.49 | 0.62 |
  | 0-0, 5th inning | 0.40 | 0.54 |
  | 3-2, 2nd inning | 0.11 | 0.17 |
  | 3-2, 8th inning | 0.02 | 0.07 |

  Observed success by willingness quarter (`r6`):

  | who | price < 0.2 | price ≥ 0.2 |
  | --- | --- | --- |
  | batters | 0.53–0.57 | 0.40–0.46 |
  | catchers | 0.59–0.66 | 0.47–0.57 |

  So at cheap counts in early innings, challengers sit close to break-even. At expensive counts and late, the bar is far below what they achieve, so more challenges there would pay. That holds unless marginal challenges are much worse than average; for batters the willing quarters show no drop, for catchers a small one.
- Caveats:
  - All these costs are measured under 2026 behaviour. If players challenged more, they would run out more and the cost would rise.
  - A marginal price (about 0.04) and a balanced ledger charge cannot both be booked. Summed over failures, marginal costs give about 190 runs, while realised scarcity losses are about 147 (see §5).

### 3. Reliability (`r3_reliab.py`, `r6_willing.py`)

- **My opportunity definition:** a called pitch whose *original* call went against the player's side while his side held a challenge. Batters: original strikes. Catchers: original balls, with pitcher-initiated challenges removed from the catcher's count.
- **Split:** odd/even calendar day, not the target's alternate game days.
- **Pools:** batters with 250+ chances (186) and catchers with 2,000+ (54). Counts: 105,627 batter opportunities with 4,765 challenges; 236,126 catcher opportunities with 5,613.
- **Willingness:**
  - Overall: 0.70 [0.58, 0.79] for batters, 0.77 [0.63, 0.86] for catchers.
  - On wrong calls only: 0.50 / 0.62. On correct calls only: 0.50 / 0.69.
  - So willingness is a real trait on both kinds of pitch, not an artefact of which pitches a player sees.
- **Accuracy (overturned / challenged).**
  - Batters: odd/even 0.01 [−0.18, 0.20], 101 batters, about 10 challenges a half. At that size binomial noise is 0.126 per player, so a true SD of 0.05 would give an expected r of only 0.09, and an SD of 0.10 only 0.28. The test is nearly blind. Beta-binomial over 182 batters with 10+ challenges: true SD MLE 0.020, 95% profile interval [0.001, 0.062]. Situation-adjusted overdispersion Var(z) = 1.14 [0.93, 1.35].
    - **Verdict: no detectable skill; an SD above about 6 points is excluded; an SD of 4–5 points is not.**
  - Catchers: odd/even 0.31 [0.04, 0.54], 54 catchers, about 40 challenges a half. Beta-binomial over 91 catchers: true SD 0.047 [0.028, 0.068], which excludes 0. The situation mix (count, challenges left, inning) explains an SD of only 0.023 in expected accuracy. After it, Var(z) = 1.75 [1.30, 2.22]; 1 would mean no skill. Implied true SD 0.053.
    - **Catcher accuracy is a small, real trait**: roughly 54% against 63% for a catcher one SD either side of average.
    - It may belong partly to the pitching staff (location and visibility); that split is not tested.
  - The target's "refuted" came from an underpowered odd/even test read as a null.
- **Challenge runs above average** (same formula: (challenged − expected) × (price if wrong, else −cost)):
  - With hindsight (the expected value knows the miss distance, as in the target's model): batters 0.33 [0.19, 0.47], catchers 0.28 [0.04, 0.54]. Season SD 0.62 / 1.61 runs; the target's are 0.58 / 1.67.
  - Hindsight-free (expected = league mean of challenge value in the same count × inning group × challenges-left cell): batters 0.42 [0.28, 0.55], catchers 0.18 [−0.10, 0.43]. The two versions correlate at 0.76–0.81.
  - Hindsight does not inflate the batter stat. It *removes* umpire luck, and that luck is itself repeatable: the share of a batter's opportunities that are wrong calls has r = 0.27 [0.12, 0.40], which is his zone or stance.
  - At cost 0.044 instead of 0.030, season values correlate at 0.994 and the top-10 overlap is 9/10 (batters) and 10/10 (catchers). The leaderboards are robust to the cost error.

### 4. Framing and the umpire change (`r4_framing.py`, `r4b_plane.py`)

**Plane test.**
- From each pitch's own trajectory (velocity and acceleration at y = 50 ft, position at release), I computed its height at the front edge of the plate (y = 17/12 ft) and at the middle (y = 8.5/12 ft).
- In 2025 the exported `plate_z` equals the front-edge height: mean residual −0.00 in over 709,906 pitches. It sits 0.97 in above the mid-plate height.
- In 2026 (797 pitches, 2026-09-21) `plate_z` equals the mid-plate height (−0.00 in) and sits 0.97 in below the front-edge height.
- 2026 data are reported where the ABS zone is defined; 2025 data are not. Any 2025-vs-2026 comparison against the ABS zone must first move 2025 pitches about 1 in down: on average 0.98 in, SD 0.32, steeper for breaking balls. The target's "not a zone-definition artefact" check fixed the zone heights but not this.

**Edge strike rates, same batters, each batter's 2026 ABS zone, ball edge to zone edge:**

| inches outside the zone | target, 2025 → 2026 | 2025 at front edge → 2026 (mine) | 2025 moved to mid-plate → 2026 (mine) |
| --- | --- | --- | --- |
| 0–0.5 | 46.8 → 42.6 | 47.9 → 43.8 | 54.8 → 43.8 |
| 0.5–1 | 36.9 → 31.8 | 38.1 → 32.5 | 43.2 → 32.5 |
| 1–2 | 22.3 → 16.9 | 22.9 → 17.5 | **26.7 → 17.5** |
| 2–3 | 10.0 → 5.9 | 10.3 → 6.1 | 11.4 → 6.1 |
| 0.5 inside to the edge | 59.6 → 55.7 | 60.4 → 56.5 | 66.1 → 56.5 |

- My 2026 pool is games with at least one challenge, so the rates differ slightly from the target's.
- **By edge, uncorrected:**
  - top, 1–2 in outside: 52.9 → 27.3;
  - bottom, 1–2 in outside: 13.7 → 19.9, a *rise*.
  - That opposite-direction pattern is the signature of the ~1 in plane shift.
- **By edge, corrected:**
  - top: 37.5 → 27.3;
  - bottom: 33.4 → 19.9;
  - side: 25.7 → 17.6;
  - corner: 12.9 → 6.5.
- The 50% called-strike line moved from 0.85 / 0.82 / 0.46 in outside the ABS edge (top / bottom / side) in 2025 to 0.38 / 0.07 / 0.09 in 2026.
- **Umpires did tighten toward the ABS zone, evenly, and by more than the target reports.** C11 stands with corrected numbers.

**Framing spread.**
- Setup: one catcher-only measure, fit within each season. The expected-strike cells are inches to the edge (0.25 in bins) × edge region × batter side × count group, cross-fitted by calendar day. Price is the lab count price.
- Common zone: each batter's 2026 ABS zone in both seasons. Common pool: 39 catchers with 3,000+ takes in *both* seasons. Paired bootstrap over catchers (2,000 draws).

| call | observed SD (runs / 8,000 takes) | repeatable SD | odd/even r |
| --- | --- | --- | --- |
| 2025 umpire (mid-plate) | 10.43 | 9.69 | 0.76 |
| 2026 umpire's original | 7.92 | 6.76 | 0.55 |
| 2026 after batters' take-backs | 6.90 | 5.64 | 0.49 |
| 2026 final call | 6.60 | 6.00 | 0.69 |

- Ratios to 2025:

  | 2026 call | observed | repeatable |
  | --- | --- | --- |
  | original | 0.76 [0.56, 1.04] | 0.70 [0.46, 1.04] |
  | after take-backs | 0.66 [0.49, 0.90] | 0.58 [0.38, 0.86] |

  The plane correction barely moves these (front-edge version: 0.75 and 0.68), because each season's map absorbs a near-constant shift.
- The target's 0.52 [0.27, 0.83] came from different catcher pools each season, bootstrapped independently. On a common pool, the shrink on umpires' own calls is about 25–30%, and its interval reaches "no change".
- After batters' take-backs, the shrink is clear. **The recommended 0.6 is a fair point estimate; the plausible range is 0.4–0.9, not 0.45–0.75.**
- The final-call spread is *more* repeatable (r = 0.69) than the after-take-back spread. The catcher's own challenges add a repeatable piece, the willingness of §3, which is exactly why the target books it as a separate challenge line rather than as framing.
- **Claw-back slope.** I confirm −0.154 [−0.212, −0.095]. But if batters took back a *random* 18.2% of out-of-zone strikes, the slope would already be −0.108 [−0.154, −0.058]. Most of the "good framers lose more" pattern is mechanical. It describes what leaves the catcher correctly; it is not evidence that batters target good framers.
- 2025→2026 framing rate, same catchers: r = 0.50 (target 0.47).

### 5. The conserving credit rule (`r5_ledger.py`)

- I walked the five steps over all 367,766 called pitches in games with a challenge, including all 10,557 challenged ones (2,328 batter wins, 3,358 defence wins).
- **Mirror:** max |defence total + batting total| per pitch = 8e-17. The defence total equals (final call − p) × price on every pitch.
- **No double count on catcher or pitcher wins:** framing debit (−p·P) + challenge line (+P) = (1−p)·P exactly, the same as if the umpire had called the strike.
- Booking framing on the original call when a batter overturns it (Savant's way, per the target) would credit catchers with 421.9 runs of strikes that did not stand; the target's rule removes them.
- **Wording problem.** Step 3 says the batting side's call piece is booked "on the original call, and the challenge line is his".
  - Read literally (R1), the −P of every defence-won challenge sits on the *batter's* challenge line. That debits batters 562.4 runs for challenges they did not make, and the batters' challenge line totals −140.6 league-wide.
  - Fix (R2, symmetric): the batting side's call piece is recomputed on the final call when the defence wins, mirroring step 2's exception for batter wins. Then:
    - both team totals still mirror;
    - the challenge lines are +421.9 (batters) and +562.4 (defences), each only for players who challenged;
    - all 984 runs leave the umpire-call pieces and land on challengers.
  - Under R2 the batting team's call piece is "unowned umpire luck", so team-total reconciliation must carry that piece, or the defence's challenge gains have no owned counterpart.
- **Scarcity does not balance.** Charging 0.029 per failure gives 141.3 runs. Refunding price × (one-left capture share) to teammates who later face a wrong call with none left gives 78.1. The 69.4 "caution" runs inside the 0.029 have no refund target in the rule.
  - Per team-season, charges exceed refunds for **every** team, by +0.7 to +3.0 runs (mean +2.10). Runs are taken from challengers and land nowhere.
  - In 57% of team-games with a charge, there is no refund at all.
- **Balanced alternatives:**
  - (a) Charge each failure exactly its own game's later refunds. That balances per team-game by construction, and averages 0.016 runs per failure.
  - (b) Keep the marginal price for grading decisions only (should he have challenged?), out of the ledger.
  - A per-failure charge that is fixed in advance can never match realised refunds team by team.

### 6. Folder hygiene

- Committed (not git-ignored) in `abs-challenge/`: scripts, `ASSIGNMENT.md`, `INVENTORY.md`, `RESULT.md`, `agent.log` (no data), and `out/*.csv`.
- The `out/*.csv` files are all small tables of our own derived stats:
  - by-count and edge-rate summaries;
  - leaders: top 10 + bottom 10;
  - umpire tax: 10 rows each.
- `out/*.log`, `*.parquet`, `__pycache__/` and `scratch/` are ignored by `poc/value-discovery/.gitignore`.
- No rWAR or fWAR values appear anywhere. (A grep hit for "rwar" was the word "forward".)
- RESULT.md quotes a few aggregate Savant framing spreads and one leaderboard extreme, with no per-player table. That is acceptable under the rules.

### Variants I tried (multiple comparisons)

- Cost: 3 estimators (B, B2, within-team B2), plus a timing adjustment. All are reported.
- Reliability: one opportunity definition; two cost values; hindsight on and off.
- Framing: two plane treatments; one pool rule (3,000+ takes in both seasons), chosen before running.
- Nothing was tuned on outcomes. With one season, there are no held-out seasons; every split is odd/even calendar day.

## Threats

- **My cost estimate** depends on 2026 behaviour and on V measured at inning starts. Within-game selection (an aggressive challenger in today's game) biases the first-loss cost slightly down. Extra innings are folded into the "future" but not modelled separately.
- **Plane test:** only one full 2026 day (797 pitches) has kinematics. The result is exact (residual 0.00 in), and the 0.97 in offset matches the 2025 data. I assume the plane did not change during 2026; the edge rates at the challenge rows, which agree with Savant's own edge distance at r = 0.999, support this.
- **Catcher accuracy skill** could partly belong to pitchers or batteries. 91 catchers, one season.
- **Framing ratios:** 39 catchers, one season, a simple catcher-only measure without pitcher or umpire adjustment. The intervals are wide, and the target's direction survives only after take-backs at 95%.
- The 23 games with the system but no challenge are missing from my pitch file. They change V levels slightly and cannot change the ledger identities.
- **Stability assumption:** odd/even reliability assumes a player's trait is the same across the split days. That is only a test that a stat measures something real, never attribution evidence (COMMON.md). No roster or follows-the-player test was possible: 8 catcher movers.

## Next

- Re-price lost challenges by state: (inning, challenges left), and ideally score and wins. Use it in the per-decision grade. Keep it out of the ledger, or balance it per team-game (§5 option a).
- **Every 2025-vs-2026 location comparison in the lab must move 2025 pitches to mid-plate first.** This includes the `zone-model`, `umpire` and `swing-decisions` agents if they compare across 2026, and it affects any "pitch was in the zone" flag computed against 2026-style zones on older data. `r4b_plane.py` is the check, and `r4_framing.py mid` shows the conversion.
- Split catcher challenge accuracy into catcher and pitcher shares: pitch-type mix, pitcher fixed effects.
- Rewrite the target's step 3 batting-side wording as R2, and step 4 as a balanced charge, then re-run the identity script.
