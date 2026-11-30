# Adversarial check of: play-validate-bip

## Summary (max 250 words; the lead reads this first)

I rebuilt the target's main numbers with my own code. I used a different join key, a binned out model instead of nearest neighbours, and an exact chance-variance calculation instead of odd/even splits.

- **Join: confirmed.** 99.89% match. No row is used twice either way, and the two sources agree on hit or no hit 100% of the time.
- **"The prior code never takes a pitcher's own fielding luck off him": confirmed exactly.** Within a team, every pitcher's deduction per ball in play is the same constant, to 1e-17. A regular starter keeps 6.7 of 7.3 runs (RMS) of the fielder play behind him. The target says 6.3 of 7.0.
- **"64% of the pot is fielder play": weakened.** The number depends on the model's resolution: 0.95 with ball type only, 0.76 with exit velocity and launch angle, 0.70 with direction added. Cross-fitting moves it by only 0.01. That per-ball share is almost exactly the share that pure chance would produce (0.67), so it measures luck. It cannot refute the prior's φ = 0.465, which estimates something else. Verdict "φ refuted" → overturned as argued.
- **Luck.** About 90% of the variation in fielder play between starters on the same team is chance. For a regular fielder it is about half, for a team about a third (signal share 0.66, interval 0.23–0.80).
- **Park: a new problem.** Fielder play carries a park effect of about 11 runs (SD) per team-season. Coors and Fenway are the worst, Seattle the best. Removing it raises the match with team OAA from 0.61 to 0.69. "Fielders get it in full" must be park-adjusted first.
- **The recommended rule survives, with that change.** For a reflective stat, giving fielders the conversion is more defensible than leaving it on pitchers.
- **2024**, partial season (Mar 20 to Jun 10): the per-ball share replicates (0.725 vs 0.699).

## Verdict table

| Claim (target's) | Grade | One-line evidence (mine vs theirs) |
| --- | --- | --- |
| Join 99.9%, no many-to-one | confirmed | Independent key: 99.885% PAs matched; 0 duplicate keys either side; 0 Savant PAs used twice; 0 games mapped to two game_pks; hit agreement 100% |
| Prior as coded never takes a pitcher's own fielding luck off him | confirmed | Within-team SD of deduction per ball ≤ 1.1e-17; deduction = 0.465 × team residual per ball exactly. Starter keeps 6.7 of 7.3 RMS runs of fielder play (theirs 6.3 of 7.0) |
| Per-play split at 0.465 leaves 3.8 runs on a starter | confirmed | Mine 3.9 |
| 64% of the pot is fielder play | weakened | Resolution-dependent: 0.95 type only, 0.78 / 0.76 EV-LA bins of 6 / 3, 0.70 with spray, 0.69 with distance; theirs (kNN) 0.64. Cross-fit vs in-sample differs by ≤ 0.017 |
| φ = 0.465 refuted (right share is 0.64) | overturned (as argued) | The per-ball share equals the chance-variance share (0.67 vs 0.70) and only measures noise; 0.465 is a share of systematic variance. Different estimands. Odd/even "replication" 0.636/0.639 is expected for any noise share |
| Team fielder play vs team OAA 0.63, slope 1.06 | confirmed | Mine 0.61 (0.35–0.77), slope 1.00 |
| About 64% of team fielder play is stable | confirmed | Chance-variance method: 0.66 (0.23–0.80); 2024 partial season 0.29 (−0.15–0.45), as expected with 40% of the balls |
| About 64% of an individual regular's fielder play is stable | weakened | Variant-B-like credit, chance method: 0.46 overall; shortstops 0.31 (n = 28), centre fielders 0.53 (n = 23) |
| Luck is not small | confirmed, strengthened | Starters: within-team spread in fielder play is 90% chance (observed variance 39.3 vs chance 35.4 runs²) |
| Supported rule: pitcher gets EV/LA expectation, fielders get plays vs difficulty in full | confirmed with a required change | Must be park-adjusted: park part of team fielder play SD 11.1 runs; park-adjusted fielder play vs OAA 0.69 (0.44–0.84) |
| Ball-based fielder rating beats prior vs OAA (0.61 vs 0.51) | could not check | Not re-run; target already marks it inconclusive; variant B was chosen partly for being closer to OAA (forking path) |
| Replacing the rating moves material WAR (SD 2.8 / 5.8 runs) | could not check independently | Direction plausible: my variant-B-like SD per regular is 7.1 runs vs the prior credit's 3.7 (theirs) |

## Details

### Code and data

- `adv_01_rebuild.py <season|2024partial>` covers the join, the resolution sweep, pitcher retention, chance variance for teams, starters and fielders, and parks. Results are in `results/adv_2025.json` and `results/adv_2024partial.json`.
- `adv_02_park_oaa.py 2025` covers park rates, the park-adjusted fielder play and the team OAA check. Results are in `results/adv_park_oaa_2025.json`.
- Seeds are fixed. Each run takes 1 core and about 1 GB.
- 2025 is the complete Savant file. For 2024 only the raw days from Mar 20 to Jun 10 existed (83 day files), so I replicated on those, paired with the same Retrosheet dates. That is not a full-season replication.
- I did not run any of the target's code.

### 1. Join

- **My key:** date + pitcher + batter + inning + the k-th PA of that batter against that pitcher in that inning. This is deliberately different from the target's key, which uses the home side's first pitcher.
- **2025:** 182,716 of 182,926 PAs matched (99.885%; target 99.89%).
  - The key is never duplicated on either side.
  - No Savant PA is matched twice.
  - No Retrosheet game maps to two game_pks.
  - Hit agreement is 100%.
  - I also checked the target's own `bip_2025.parquet`: 0 duplicate Retrosheet rows, 0 duplicate Savant PAs, one-to-one game mapping.
- **2024 partial:** 99.97%.
- **Grade: confirmed.**

### 2. The prior code's pitcher refund (read `poc/war/assemble.py` lines 242–310 and `credit.py` lines 132–158) [read: poc/war/assemble.py, poc/war/credit.py]

- The code is `pit_seq = lw_def_raa − φ × bip × (t_res / t_bip)`.
  - `lw_def_raa` holds the pitcher's own full outcomes.
  - `t_res / t_bip` is the team's average ball-in-play residual.
  - The deduction therefore depends only on how many balls in play the pitcher allowed, never on what happened behind him.
- **Recomputed from `player_season.parquet` (2025):**
  - Deduction per ball in play by team: within-team SD at most 1.1e-17.
  - Difference from 0.465 × t_res / t_bip at most 5e-17.
  - Over 99 starters, their own residual has SD 8.8 runs; the deduction has SD 1.7 runs, and the two correlate 0.49.
  - After the deduction a starter keeps 8.25 runs (RMS) of his own residual, against 8.93 with no split at all.
  - On my fielder-play piece alone, he keeps 6.7 of 7.3 runs (98 starters with 330+ in-park balls).
- **Conservation identity (re-derived):** for every 2025 team, the pitchers' total give-back equals the fielders' total pot credit (`fld_seq − cat_raa`), which equals 0.465 × t_res. Largest difference: 1.4e-14 runs. Nothing is double counted at team level; the fault is purely in how credit is spread within the team.
- **Grade: confirmed.**

### 3. Worry 1: is the 64% an artefact of the model?

**Method.**
- Value is the season linear weight of each event (same scale as the prior study).
- Pot = in-park value beyond the batted-ball type average.
- Fielder play = (out made − chance of an out) × (value of a hit − value of an out), with the chance and both values taken as cell means.
- Cells that are too thin in training (fewer than 15 balls) fall back to coarser cells.
- Every model is fitted both ways: cross-fitted over 5 game folds, and in-sample.

**2025: share = regression slope of fielder play on pot, per ball** (118,668 in-park balls):

| Model resolution | Brier skill of out model | Share of pot | Chance-variance share of pot | Team SD of fielder play | Team chance SD | Team signal SD |
| --- | --- | --- | --- | --- | --- | --- |
| Type only | 0.19 | 0.949 | 0.949 | 32.3 | 21.0 | 24.4 |
| EV × LA, 6 mph × 6° | 0.35 | 0.779 | 0.782 | 31.3 | 19.1 | 24.8 |
| EV × LA, 3 × 3 | 0.36 | 0.763 | 0.760 | 30.7 | 18.8 | 24.2 |
| + spray 15°, batter side | 0.39 | 0.699 | 0.671 | 30.4 | 17.7 | 24.7 |
| EV 2 × LA 2 × spray 5° | 0.39 | 0.699 | 0.670 | 30.2 | 17.7 | 24.5 |
| + hit distance (leaky) | 0.39 | 0.694 | 0.662 | 29.8 | 17.6 | 24.1 |
| Target (kNN, k = 50) | 0.48 | 0.64 | – | 31.3 | – | – |

In-sample fits move the share by 0.01–0.02 (for example 0.686 vs 0.699).

**What this shows.**
- **Resolution matters a lot at the coarse end.** Going from type only to exit velocity and launch angle moves the share 0.95 → 0.76. Adding direction moves it to 0.70.
- **Cross-fitting barely matters.** Under-fitting is not an artefact of the cross-fitting.
- **The target's kNN model is sharper than my bins** (Brier skill 0.48 vs 0.39), so its lower share (0.64) fits the same pattern. A better model, for example one that knows where the fielders started, would lower the share further. "64%" is therefore an upper-ish figure that depends on the model, not a constant of baseball.
- **The share is luck, not fielder skill.** In every row the per-ball share is within 0.03 of the chance-variance share. That is the variance that would occur if every fielder were exactly average and outcomes were coin flips with the model's probabilities. So "the share of the pot that is fielder play, per ball" is almost entirely a statement about outcome noise.
- **Team-level signal is stable.** It stays at about 24–25 runs SD whatever the resolution. Only the chance part moves.
- **Leakage from fielded coordinates is small.** Adding hit distance, which leaks the outcome, changes the share by only 0.005, so using "where it was fielded" as the direction leaks little at this resolution.

**Consequence.**
- The target's "φ = 0.465 is refuted; the right share is 0.64" compares two different things.
  - The prior study's 0.465 (`poc/war/results/phi.json`) is a share of systematic variance, estimated from team-vs-pitcher repeatability.
  - The 0.64 is a per-ball share that is mostly noise.
  - The odd/even "check" (0.636 vs 0.639) is what any noise-variance share would produce.
- The target's actual recommendation, per-play assignment with fielders getting their plays in full, does not need either number. Under per-play assignment the question "which φ?" disappears.
- **Graded:** "64% of the pot" weakened; "φ = 0.465 refuted" overturned as argued.

**2024 partial season** (48,437 in-park balls): shares 0.946 / 0.782 / 0.760 / 0.725 / 0.725 / 0.725 across the same rows. The pattern replicates.

### 4. Luck: who should carry it, for a reflective stat?

I sized chance exactly, with no split. If outcomes follow the model's probabilities, the variance of fielder play on a ball is p(1 − p)Δ², where Δ is the value of a hit minus the value of an out. For the individual fielder (variant B: the one who makes the out gets (1 − p)Δ; on a ball that falls each fielder is debited his own share p_j Δ), the variance is [p_j(1 − p)² + (1 − p)p_j²]Δ². "Signal share" = 1 − chance variance / observed variance.

| Unit (2025) | n | Observed SD (runs) | Chance SD | Signal share |
| --- | --- | --- | --- | --- |
| Team-season | 30 | 30.4 | 17.7 | 0.66 (bootstrap over teams 0.23–0.80) |
| Regular fielder stint (2,000+ balls on field), positions 3–9 | 145 | 7.1 | 5.2 | 0.46 |
| Regular shortstops | 28 | 7.3 | 6.0 | 0.31 |
| Regular centre fielders | 23 | 8.3 | 5.6 | 0.53 |
| Starter, within his team (330+ balls) | 98 | 6.3 | 5.9 | 0.10 |

The target gets 0.64 for individuals from odd/even dates on variant A. Mine is lower, from a different method and allocation.

**Reading.**
- Within a team, a starter's fielder-play runs are about 90% chance. The rest is probably which fielders played behind him plus a little pitcher-specific contact the exit velocity / launch angle / direction model misses.
- So the prior rule as coded, which leaves 6.7 runs (RMS) on him, books mostly chance that happened during conversions he took no part in, on top of his fielders' real skill.
- Giving it to fielders also hands them luck: about half of a regular fielder's credit and about a third of a team's.
- **Which is more defensible for a reflective stat?** I agree with the target: the fielders.
  - Reflective means crediting what happened, luck included, to whoever physically did it.
  - The conversion (out or no out, given contact the pitcher is already charged for) was physically the fielders' act. The pitcher's measured part ended at contact.
  - Neither rule removes luck. One puts it on the people who were part of the event; the other puts it on someone who was not.
- **Two conditions:**
  - (a) The chance share should be published next to fielding credit, so that a fan reads a shortstop's ±7 runs as roughly ±4 of skill.
  - (b) The park part must come out first (next section). A park effect is context, not luck and not skill, and the owner's rules require removing it.

### 5. Worry 4: park effects inside "fielder play" (new)

**Method.**
- For each park I used the fielder-play rate per ball of visiting defences only, so the home team's own fielders do not define their park.
- Variance beyond chance across 30 parks: SD 0.0073 runs per ball, against 0.0064 for chance alone.
- Rates were shrunk by empirical Bayes.
- Defences look worst at Coors (−0.017 per ball), Fenway (−0.013) and Philadelphia (−0.011), and best at Seattle (+0.007). These fit the walls and altitude [memory].
- The home defence's rate at home correlates 0.49 with the visitors' rate in the same park.

**Size.**
- About 11 runs (SD) per team-season of a team's fielder play is park.
- Park-adjusted team fielder play: SD 26.2 instead of 30.4.
- Its correlation with team OAA rises from 0.61 (0.35–0.77) to 0.69 (0.44–0.84). The park part itself correlates 0.04 with OAA, so it is not fielding.
- `assemble.py` (around line 202) books the park adjustment against the non-pot part, so the prior study's fielding also carries this.

**Caveats.**
- This is one season, and visitor mixes are unbalanced by division. Residual visitor quality is about 0.002 per ball, which leaves the park SD near 0.007.
- **Graded:** worry confirmed, and material.

### 6. Other checks

- **Owner's rules.**
  - Per stint is respected: balls stay with the pitching team.
  - No other WAR is used as a yardstick: OAA is a physical record, and rWAR/fWAR are absent.
  - No team-total test is used to judge a within-team split.
  - The odd/even correlations appear only as reality checks, and are labelled as such.
- **Multiple comparisons.** The target tried 16 rules, 2 fielder variants and k grids. It picked variant B partly because B is closer to OAA, and then reported B vs OAA. That is a forking path, which the target discloses. Its OAA superiority claim is correctly left "inconclusive".
- **"Physics rules have zero misallocation by construction."** The target says so plainly. The only independent evidence for them is OAA, which I confirm at team level.

## Threats (to my own checks)

- **Binned vs kNN.** My out model is cruder than the target's (Brier skill 0.39 vs 0.48). My shares are therefore a little higher, but the dependence on resolution and the match with the chance share do not depend on that.
- **The chance variance is model-based.** It assumes the model's probabilities are right. If the model misses true difficulty (positioning, for example), part of what I call signal is model error, so "signal" is an upper bound on fielder skill.
- **The park estimate is one season.** It takes a park's effect as the same for every fielder position. Teams that position for their own park (for example Fenway's left field) blur home and park.
- **The OAA split for traded players is by balls on the field.** This is an approximation, as in the target.
- **2024 is only a partial season.** It cannot test the starter or fielder-level numbers (no player reaches the thresholds).

## Next

- Rerun `adv_01` / `adv_02` on full 2024 (and 2021–2023) once those files are complete. Park effects especially need several seasons.
- In the physics rule, park-adjust fielder play (visitor-based, multi-year) before crediting fielders. Report each fielder's credit with its chance SD.
- Retire the φ debate for this seam. Under per-play assignment no share parameter is needed. If one is kept for the legacy rule, estimate it as a share of systematic variance, not per ball.
- Add fielder starting positions (Savant) to the out model. This shrinks the chance share and separates positioning (team or coach) from range (player).
