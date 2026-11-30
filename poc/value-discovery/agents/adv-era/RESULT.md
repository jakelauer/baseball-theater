# Adversarial check of: era-check

## Summary (max 250 words; the lead reads this first)

I read `era-check`'s two scripts line by line. Then I rebuilt its key numbers with my own code, on the same Retrosheet tables, plus Savant pitch data for one cross-check.

**Part 1 (on-deck hitter, 2022-25) holds.** The state-left slope is +0.0205 runs per PA per SD in my rebuild, against their +0.0216. The share that falls in the next hitter's own PA is 83% (theirs 81%). That share is measured, not built in. The part beyond his PA, with the hitter after next controlled, is +0.0002 (−0.0020, +0.0026); theirs is +0.0007. Their on-deck quality is truly out of sample: prior season, shrunk. The intentional-walk dose-response is **weaker**: +0.39 (0.28, 0.50) per 100 PA per −1 SD against their +0.48, and +0.29 (0.17, 0.43) once the batting slot is controlled. "Current but negligible" stands.

**Part 2 (era audit): four numbers confirmed, two overturned.**
- Confirmed: the PCA effect (+0.39, same as theirs), steal exposure, double plays per ft/s (−4.71 vs −4.71), and pitch drain. Savant's own pitch counts give the same pitch-drain figure (−0.182 vs −0.181).
- Pitch drain has no 2023 step. It is a 25-year trend (−0.09 in 1998, −0.17 in 2022), so the pitch clock didn't cause it.
- **Steal values overturned.** Their run values fold strikeouts (K+CS double plays) and pickoffs into the steal. The clean break-even is 0.72 → 0.74, not 0.76. Steals were not "losing" before 2023: net +0.023 → +0.040 runs per attempt (+0.004 → +0.024 if pickoff-caught-stealing counts as a failed attempt).
- **Pickoffs overturned.** About 45% of their "pickoffs" are errant pickoff throws. Real pickoffs rose after 2023 (≈0.27 → 0.39 per 100 chances).

**Part 3.** Cheap check of the steal split: the catcher's share of steal-success variance fell from 0.45 to 0.30 after 2023. The most important unchecked item is fielder credit after the shift limits.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| EC-1a on-deck state-left slope +0.0216/SD (2022-25) | confirmed | mine +0.0205 (0.0160, 0.0244), actual next batter; +0.0203 with lineup-card next hitter |
| EC-1a "81% in next hitter's own PA" | confirmed; a measurement, not an identity | the after = own + later split is bookkeeping, but the share is a regression result: mine +0.0170 of +0.0205 = 83% |
| EC-1a "+0.0007 beyond next PA, hitter after next controlled" | confirmed | mine +0.0002 (−0.0020, +0.0026); hitter-after-next coefficient +0.0149/SD carries the uncontrolled +0.0035 |
| EC-1a weakest decile −0.025 | confirmed | mine −0.023 (−0.036, −0.011); own PA −0.020, later −0.004 (−0.012, +0.006) |
| EC-1b IBB +0.48 per 100 PA per −1 SD, same hitter | weakened (direction confirmed, size 20-40% lower) | batter-season FE, mine +0.39 (0.28, 0.50); + batting-slot dummies +0.29 (0.17, 0.43); actual next batter +0.34 / +0.22 |
| EC-1c on-deck walk channel negligible today; pitcher-on-deck gift 0.83 runs before 2022 | could not check (not rebuilt) | it rests on the 1b coefficients; a smaller coefficient only makes "negligible" safer |
| EC-2 PCA effect 2023-25 +0.39 gifts/100 windows/ft/s, "holds" | confirmed | mine +0.39 (0.32, 0.49) vs 2016-22 +0.34 (0.28, 0.41); same runners in both eras 0.31 → 0.42; "holds" means no detectable change, ±25% not excluded |
| EC-2 steal exposure stronger | confirmed | attempts per 100 windows per ft/s 2.66 → 3.88 (3.54, 4.26) |
| EC-2 steals: break-even 0.76 unchanged, net −0.018 → +0.015 per attempt, "turned from losing to winning" | overturned (levels); direction of change confirmed | clean steal rows, own run table: break-even 0.72 → 0.74; net +0.023 → +0.040 (POCS out) or +0.004 → +0.024 (POCS as failure); never losing in 2016-22 |
| EC-2 pickoffs at first unchanged 0.61/0.62/0.62, "holds" | overturned (definition) | `pko1` counts errant pickoff throws (33-56% carry an error, runner safe); clean pickoffs ≈0.27 (2019-22) → ≈0.39 (2023-25) per 100 chances. The credit rule (A12) is unaffected |
| EC-2 DP per 100 grounders per ft/s −4.71 (2023-25) | confirmed | mine −4.71 (−5.23, −4.20); season × base-out FE −4.70; runner's own speed adds only −0.8 |
| EC-2 pitch drain −0.181 BF per pitch, "stronger (pitch clock)" | number confirmed; era attribution weakened | Retrosheet −0.1806 (−0.189, −0.171), Savant pitch counts −0.182 (−0.191, −0.172); season slopes trend steadily −0.09 (1998) → −0.17 (2022) → −0.18 (2023-25): no 2023 step |
| EC-2 IBB volume and gift 2023-25 (0.11 per team-game, 0.24 per walk, 4.1 runs/team) | confirmed | mine 0.106, 0.226, 3.9; the drop arrived in 2022 (0.098), the DH year |
| ADV-A11 era check: catcher share of steal-success variance | new; inconclusive leaning "falls today" | split-half true SD: pitcher 0.079 → 0.075, catcher 0.071 → 0.050; catcher share 0.45 → 0.30 (catcher interval wide: SD 0.023-0.067) |

## Details

### What I read and what I found in the code

`ondeck_dh.py` (part 1). These points are sound:
- **On-deck quality is out of sample.** It is the next hitter's prior-season rate, shrunk with K = 200, and set relative to that prior season's league.
- **The 1998 fix was right.** 1998 has no prior season, so it was dropped.
- **The split adds up.** next_own + later = after, with the events between PAs given to the next PA.
- **Intervals use the right clusters:** team-season for part (a), batter for part (b).

Two soft spots:
1. **The walk regression does not control the batting slot.** Within one hitter's season, moving him in the order changes both who bats behind him and his walk chances. With slot dummies the slope drops by about a quarter. Some of that is over-control, because the slot is also a real source of on-deck variation. So the honest range is +0.29 to +0.39 (my rebuild) up to +0.48 (theirs).
2. **"Respect" walks are still unresolved.** Each walk's gift is measured against the average pitched-to PA in that state, not against this hitter's own bat. The study says so through r3-test-choices.

`era_audit.py` (part 2). It has three definition faults:
1. **Steals.** Each steal and caught-stealing is valued by its whole row's run change. 8-9% of steals of second and 11-19% of caught-stealings are on plate-appearance rows (K+SB, K+CS double plays), so the strikeout lands in the steal's value. Caught stealing also includes 15-19% pickoff-caught-stealing (POCS). The result: CS is worth −0.40 to −0.47 per row against −0.39 on clean rows, SB 0.12 to 0.17 against 0.14 to 0.15, and the break-even and net value are biased against the runner.
2. **Pickoffs.** `pko1` flags every PO1 event, including `PO1(E…)`, where the throw went wild and the runner was safe.
3. **Pitch counts.** The regex counts `V` (automatic balls, including automatic intentional walks since 2017) as pitches. That is 0.2-0.5% of characters, so it does not matter.

The rest of the code (PCA windows, double plays, intentional walks, the second look, relief usage) matches its description.

### My rebuild: independent definitions

- **Code and run table.** I wrote new code and read none of theirs while writing it. The run table is my own: per season, built only from complete three-out half innings.
- **Next hitter.** Part 1 uses the actual next batter, pinch hitters included, as well as the lineup-card hitter. The two differ on 2.2% of PAs.
- **Quality.** Prior-season mean RE24 per PA (intentional walks and sac bunts out), shrunk with K = 200 toward the league mean. A player with no prior season gets 0 plus an indicator control.
- **Intervals.** 200 cluster-bootstrap draws: by team-season for part 1a, by batter for 1b, by runner (not runner-season) for the PCA and steals, by batter for double plays, by pitcher for pitch drain.
- **Steals.** Valued from clean rows only: a non-PA row with a runner alone on first, an SB2 or CS2, and no error, wild pitch, passed ball or other runner moving. Attempts leave out POCS; a variant counts POCS as failures.
- **Savant cross-check of pitch drain.** The starter is the first pitcher for each fielding side, from Savant 2023-25 regular-season pitches. Automatic balls and strikes are dropped. Batters faced = distinct at-bats.
- **Sprint speed.** The Savant leaderboards (minimum 5 competitive runs every year) match the register 100%. They cover 98.4% (2016-22) and 99.8% (2023-25) of runner windows, and 99-99.9% of grounders. So coverage does not confound the era comparisons.

### Numbers

Part 1, 2022-25, 560,922 PAs (theirs 561k):

| runs per PA per +1 SD of next-hitter quality | era-check | adv-era (actual next) | adv-era (lineup card) |
| --- | --- | --- | --- |
| after | +0.0216 (0.0183, 0.0251) | +0.0205 (0.0160, 0.0244) | +0.0203 (0.0164, 0.0235) |
| next hitter's own PA | +0.0175 | +0.0170 (0.0147, 0.0190) | +0.0170 |
| later | +0.0042 | +0.0035 (0.0011, 0.0059) | +0.0033 |
| later, hitter after next controlled | +0.0007 (−0.0014, +0.0028) | +0.0002 (−0.0020, +0.0026) | +0.0001 (−0.0024, +0.0022) |

Intentional walks, 2022-25: 97,016 PAs with first base open and a runner on 2B and/or 3B; 2,579 batter-seasons; 1.97 IBB per 100 (theirs 1.97).

Part 2, with S1 = 2016-22 (2020 out) and S3 = 2023-25:
- **Steals.** Attempts of second per 100 windows: 5.99 → 8.21. Clean SB value 0.152 → 0.138; CS value −0.390 → −0.389.
- **Pitch drain by season:** −0.088 (1998), −0.105 (2000), −0.139 (2005), −0.147 (2010), −0.142 (2015), −0.169 (2018), −0.174 (2022), −0.181, −0.176, −0.185 (2023-25). Usable starts fall to 92-94% in 2017-21, when some Retrosheet pitch strings are incomplete. That is a mild selection worry for E2 only.
- **Pickoffs, clean PO1 per 100 chances** (PO1 events × share without an error): 2016 0.39, 2019 0.27, 2022 0.27, 2023 0.39, 2024 0.39, 2025 0.39.

Steal split check (A11): runner-speed-adjusted success, random odd/even split of attempts, true spread taken from the covariance of the two halves.
- 2016-22: 15,633 attempts; 260 pitcher-seasons and 425 catcher-seasons with 5+ attempts in each half.
- 2023-25: 10,637 attempts; 220 pitcher-seasons and 224 catcher-seasons.
- Catchers see about 3 times as many attempts a season (33 → 44, against about 14 for pitchers). So per season, in runs, the catcher's spread is still about as large as the pitcher's.

### Supported ledger findings with a plausible era dependence that the audit marked "could not check"

The order is how much each matters.

1. **A2, fielder credit against Statcast difficulty (shift limits, 2023).** This is the biggest credit seam in the ledger (11 runs SD of park alone per team). The 2023 limits changed positioning directly, and the share of credit each fielder gets could move. It needs the play-validate-bip pipeline run per era. It is not cheap, and it matters most.
2. **A11 / A17, the pitcher/catcher steal split (2023 rules).** My cheap check says the catcher's per-attempt share fell from 0.45 to 0.30. The ledger's 0.35-0.40 is a pooled estimate, so it should become era-specific. A17's premise (an attempt is near break-even) survives: +0.02 to +0.04 runs per attempt, so deterrence is still worth little.
3. **A8 / A25, runner share 0.85 (bigger bases, more running).** More running and higher success could change how advancement splits between batter and runner.
4. **S16 and S17, the runner as magnet and fastballs with a fast runner (pitch clock, disengagement limits).** Pitchers' ways of answering a runner changed in 2023. Both are small.
5. **A13 / A26, wild-pitch blocking; A20's double-play piece (shift limits).** These are lower stakes.

## Threats

- **Same input tables.** I used r3-test-choices' slim Retrosheet tables for everything, as era-check did. A fault in those tables (for example in `od_id` or the event flags) would hit both of us. The Savant cross-check covers this only for pitch drain.
- **Collinearity of quality measures.** Both my quality measure (RE24 per PA) and theirs (class linear weights) are noisy, and noise shrinks every slope toward zero.
- **Slot dummies may over-control.** Adding slot dummies to the walk regression removes some real on-deck variation, so +0.29 is a floor, not a corrected value.
- **The steal split is rough.**
  - It uses split-half covariance, which is a reliability check of a descriptive stat, not an attribution test.
  - Pitchers and catchers work in shared batteries, so each one's spread partly contains the other's.
  - Runner speed is adjusted linearly, with no runner fixed effects.
  - The catcher interval in 2023-25 is wide.
- **The steal value table is fixed** in the net-per-attempt interval. Only success-rate sampling is bootstrapped.
- **Multiple comparisons.** I ran about 40 estimates, with one definition each declared before running. The robustness variants (slot dummies, actual vs lineup-card hitter, POCS in or out) are reported in full. Nothing used for a verdict was tuned.
- **Era scope.** Every current-era number here is for 2023-25 (2022-25 in part 1). 2020 is excluded everywhere.

## Next

1. Re-run A2 (fielder credit against OAA difficulty) on 2023-25 alone. It is the largest era-exposed credit seam.
2. Replace era-check's steal and pickoff rows with clean-row definitions (values and code in `re_audit.py`). Then refit A11's catcher share per era with a proper runner + pitcher + catcher model.
3. Re-label pitch drain's growth as a long trend in starter leashes, not a pitch-clock effect.
4. Add batting-slot controls to the on-deck intentional-walk model, and report the range.

## Files

All in `poc/value-discovery/agents/adv-era/`; run each from the worktree root with `nice -n 19 python3 …`.
- `re_ondeck.py` (part 1 rebuild) writes `results/re_ondeck.json`. Seed 7.
- `re_audit.py` (part 2 rebuild, definition checks, steal split) writes `results/re_audit.json`. Seed 11.
- `re_extra.py` (pitch drain by season, intentional walks by season) writes `results/re_extra.json`. Seed 13.

Each script runs in under 30 seconds on one core.
