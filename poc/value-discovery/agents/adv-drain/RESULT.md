# Adversarial check of: pitch-drain, count-ledger (pitch-drain section)

## Summary (max 250 words; the lead reads this first)

**The lab's conclusion stands. I tried hard to find the missing value and did not find it.**

I rebuilt everything from raw Retrosheet with my own code: my own pitch counts (99.85% of PAs match theirs exactly), run expectancy, lags and regressions.

- **The mechanism checks out.** One extra pitch, same result, costs the starter 0.119 batters faced (theirs 0.125); 0.146 since 2015 (theirs 0.153). A reliever on no rest is worse by +0.003 to +0.004 runs per batter (theirs +0.004 to +0.005).
- **The run value is near zero, at every horizon I tried.** Next day: +0.0049 runs per 10 bullpen pitches (theirs +0.0046). Days 1-3 combined, all seasons: **+0.0008 runs per bullpen pitch (−0.0005, +0.0019)**. Days 1-14 combined: +0.0004 (−0.0020, +0.0026). A longer window adds noise, not value.
- **The hunts for hidden value came back null or tiny:** the series level (games 2-3 against a patient lineup); a team-level design using last season's patience; the starter's own next start; relievers vanishing for 15+ days after heavy weeks (real, but probably mostly roster shuffling).
- **The "open anomaly" is an artifact.** A clean with/without test shows no boost to teammates from a patient hitter. The anomaly implied +0.13 runs per game per pitch/PA. My estimates are −0.07 (−0.17, −0.01) for 1998-2014 and −0.07 (−0.20, +0.06) for 2015-2025.
- **My best estimate for the most pitch-draining hitter:** about **+0.2 runs a season (0.02 wins)**. Even adding up every channel's most generous end, it stays under about 1.5 runs.
- The ledger's conservation identities hold when I re-derive them. Two caveats: one "sum = 0" holds by definition, and the cross-team half of the credit leaks into other clubs' totals.

## Verdict table

| claim (target agent) | grade | evidence (theirs → mine, independent code) |
| --- | --- | --- |
| Link 1: an extra pitch (same result) chases the starter (pitch-drain −0.125 / −0.153; count-ledger −0.14 / −0.18 early) | **confirmed** | 1998-2014: −0.119 (−0.122, −0.116), n = 2.10M starter PAs. 2015-25: −0.146 (−0.149, −0.142). Same pattern by batter number (−0.126 for batters 1-18, −0.07 for 28+). Without holding the result fixed: −0.114 / −0.141 |
| Link 2: extra pitches land on the bullpen (0.67 bullpen pitches per extra pitch) | **confirmed** | Last season's lineup patience, +0.1 pitch/PA: +4.3 pitches thrown, +3.2 by the bullpen (ratio 0.74), test era 0.88. Starter −0.31 outs |
| Link 3a: same reliever on no rest is worse (+0.0042 / +0.0048 runs per batter) | **confirmed, slightly smaller** | RE24 per batter, pitcher-season FE: +0.0029 (+0.0003, +0.0056); test +0.0041 (+0.0006, +0.0076). New: his own pitches 3-7 days ago add +0.0012 / +0.0018 per 10 pitches |
| Link 3b: yesterday's load raises bullpen runs per batter (+0.0005 to +0.0007 per 10) | **confirmed** | +0.0008 (+0.0004, +0.0012); test +0.0007 (+0.0002, +0.0012); days 4-7: 0.0000 |
| Link 3c: team runs allowed next day, +0.0046 per 10 (−0.0044, +0.0140) | **confirmed** | +0.0053 (−0.0030, +0.0172); test +0.0044 (−0.0059, +0.0155); pooled +0.0049 (−0.0020, +0.0124). Win: +0.0002 (−0.0011, +0.0014) |
| Ledger value of 0.0009 runs per bullpen pitch over 3 days | **confirmed** | Pooled days 1-3: +0.00082 (−0.00045, +0.00189), joint bootstrap |
| "Three days is too short" (assignment worry) | **refuted** | Days 1-14 sum: +0.00037 (−0.0020, +0.0026); fit −0.0008, test +0.0020; a single 7-day load is +0.0002 / +0.0015 per 10. No hidden long tail in runs |
| Managers' offset (starter rides longer) is a cost paid later | **not found** | Today's starter +0.08 outs per 10 bullpen pitches yesterday (confirmed). His next start, instrumented by lineup patience: null (+0.0001 runs per batter per +0.1 pitch/PA, −0.0008 to +0.0011). The plain regression gives at most about +0.3 runs a season for a top drainer (upper end, inflated by the pitcher's form carrying over) |
| Series-level drain (games 2-3 against a patient lineup) | **null** | Series game 2+ × opponent patience, +0.1 pitch/PA: +0.016 runs (−0.034, +0.062); bullpen pitches −0.27 (−0.80, +0.17) |
| Team design: prior-season patience of the last 3 days' opponents → today, against a *new* opponent | **null** | +0.011 runs per +0.1 pitch/PA (−0.012, +0.028); bullpen pitches today −0.14 (−0.33, +0.02); bullpen RE24 per batter −0.0006 (−0.0014, +0.0004) |
| Heavy weeks make relievers vanish (injury / demotion) | **real, small, mostly not injury** | P(no appearance for 15+ days, before mid-August) +0.54 pp per 10 pitches in 7 days (base 3.8%); test +0.78 pp (base 5.5%). Priced at most about +0.15 runs a season for a top drainer |
| Same-game value per pitch ≈ 0 (pitch-drain); "−0.1 to +1.9 runs, two of four exclude zero" (count-ledger) | **pitch-drain confirmed at trait level; count-ledger's positive direct estimates weakened** | Not re-run per pitch. My with/without test covers every same-game channel and finds no positive spillover (next row) |
| "Open anomaly": patient hitters lift later teammates by +0.031 runs per PA per pitch/PA | **overturned** | With/without, prior-season traits, FE (team-season × hitter), n = 965k hitter-games: teammates' adjusted runs per game, D × patience −0.073 (−0.168, −0.014); test −0.070 (−0.203, +0.063). Predicted if real: +0.13 |
| Conserving ledger exact (team defence nets 0; league sums 0) | **confirmed, with two caveats** | From their saved tables: max \|excused + charged\| per team-season 2.2×10⁻¹⁶; league excused + give-back 3.6×10⁻¹⁵. But the "sum 0.0" for give-back + drain + context holds by definition (context is computed as minus the other two). The cross-team part moves 0.30 runs (SD) per team-season into clubs whose games did not hold those runs |
| Cross-game credit to hitters is worth runs: refuted as material (pitch-drain) | **confirmed** | My total for a +350-pitch hitter: +0.2 runs at the point estimate (table below) |
| Pitches Drained stat reliability (0.82 split-half; 0.77 for movers) | **could not check** | Not re-run. Only my own pitch counts, which match theirs, bear on it |
| Top-3 reliever unavailable (+0.039 fit, not confirmed in test) | **could not check** | Not re-run |

## Details

### Data and code (all independent of the target agents' scripts)

- `build.py`: raw Retrosheet zips, 1998-2025 regular season; 5,322,000 events and 5,083,659 PAs (same counts as pitch-drain). Pitches = characters in the `pitches` string among A B C F H I K L M O P Q R S T U V X Y. Retrosheet's own `nump` column counts only the pitches after the last play break (the `.`), so I did not use it.
  - Agreement with pitch-drain's counts: 99.85% of PAs exactly; season totals within 0.1-0.2% (I also keep the pitches of an inning-ending non-PA event, such as a caught stealing for the third out).
  - Missing strings: 6.3% of PAs in 1998, 1.6% in 1999, filled with the season mean for that result.
- `tables.py`: my own run expectancy (24 base-out states per season) and RE24; linear weights (season mean RE24 per PA result, centred); pitcher-games (528,021) and team-games (132,972), both identical in count to theirs.
- `lib.py`: fixed-effects least squares, written from scratch. Intervals are percentile bootstraps over clusters (team-seasons for team regressions, pitcher-seasons for pitcher regressions; 50-400 draws); the fixed effects are not re-estimated inside each draw.
- `nextday.py`, `check.py`, `anomaly.py`: logs in `results/*.log`, tables in `results/*.csv`.
- Eras: fit 1998-2014, test 2015-2025 without 2020, as in COMMON. "Pooled" adds the two. Nothing was tuned on either era: I wrote each specification once and ran it once.
- **Multiple comparisons:** about 70 specifications across the scripts. An interval that just misses zero is weak evidence.

### Re-run 1: batters faced lost per extra pitch

Unit: starter PAs. Outcome: batters he still faces after this PA, centred on season × batter number. Regressor: pitches minus the season mean for that PA result. Controls: the PA's run value and runs scored. Fixed effect: starter-season. Results: −0.119 (fit), −0.146 (test).

Mine runs about 5% smaller than theirs; the likely cause is small differences in controls (my RE24 versus their linear weights) and counting. **Confirmed.**

### Re-run 2: next-game runs and the full horizon

- **Model.** Team-season fixed effects. Bullpen pitches yesterday (the earlier game of a doubleheader counts), days 2-3, days 4-7 and days 8-14, each per 10 pitches.
- **Controls:** home; the opponent's runs per game, leaving this game out; park (runs per game at the site, leaving this game out); today's starter's RE24 per batter in his other starts, shrunk; yesterday's extra innings, blowout and margin; second game of a doubleheader; games in the last 7 days.
- **Results.** Per pitch, days 1-3 (joint bootstrap): **+0.00082 (−0.00045, +0.00189)** pooled. By era: fit +0.00058, test +0.00121. Days 1-14: +0.00037 (−0.0020, +0.0026). Dropping the starter-quality control (it could react to fatigue) lowers the day-1 coefficient to +0.0027 per 10.
- **Power.** The pooled interval's half-width is about 0.0012 runs per pitch. A top drainer causes about 260 bullpen pitches a season (350 × 0.75), so this design can rule out cross-game effects above roughly 0.5 runs a season, but no smaller.

### Re-run 3: the same reliever on no rest

RE24 per batter, weighted by batters faced. Fixed effect: pitcher-season. Controls: opponent, park, home.

- Pitched yesterday: +0.0029 (fit) and +0.0041 (test).
- Two days running, on top of that: +0.0022 (−0.0035, +0.0085), not separable.
- His own pitches 3-7 days ago: +0.0012 (+0.0008, +0.0017) per 10, test +0.0018. This is real cumulative fatigue inside one pitcher.
- At team level, days 4-7 do nothing to bullpen runs per batter (0.0000). Managers route around tired arms, which fits pitch-drain's reading.

### Hunts for value the lab might have missed

1. **Longer horizon (7-14 days):** nothing (above).
2. **Starter's own next start.**
   - The plain regression (fixed effect: pitcher-season; holding today's RE24 per batter and outs) gives +0.0003 (fit) and +0.0011 (test) runs per batter next start per 10 pitches today.
   - Instrumented by today's opposing lineup's prior-season patience: the first stage is only +1.0 starter pitches per +0.1 pitch/PA (managers pull him instead). The reduced form is +0.0001 (−0.0008, +0.0011).
   - The plain number is inflated upward by the pitcher's form carrying over. Taken at face value it caps this channel at about +0.3 runs a season for a top drainer (test era), and +0.07 in the fit era.
3. **Relievers disappearing.** Chance of no appearance for 15+ days (before mid-August): +0.54 pp (fit) and +0.78 pp (test) per 10 pitches in the last 7 days, within pitcher-season.
   - The larger test-era slope fits the modern practice of shuttling tired long men to the minors after a heavy outing. That is a roster cost, not an injury.
   - Pricing a lost reliever at about 0.5-1 run gives at most about 0.0005 runs per bullpen pitch, so under about 0.15 runs a season for a top drainer.
4. **Series level.** Games 2+ of a series against a patient lineup, with two-way fixed effects (pitching team-season and opponent team-season): null (table).
5. **Team-level design (the assignment's item 4).**
   - Patience is last season's: each hitter's pitches per PA above average, shrunk, averaged over the PAs he takes in this game. In the main analyses this "rate carried over" is used only as an instrument and as a descriptor, never as credit.
   - Test: whether the patience of the last 3 days' opponents predicts today's game against a *different* club, controlling today's opponent's patience and quality, park and starter. Null, both eras. The point estimate even has today's bullpen throwing slightly *fewer* pitches.
6. **The next-day win oddity** pitch-drain flagged (−0.064 per pitch/PA in its chain test): my direct win regressions are flat (+0.0002 per 10 bullpen pitches, −0.0011 to +0.0014).

### The open anomaly (assignment item 3)

**Design.** For every regular hitter h (300+ PA for the club, with a prior season; 6,584 hitter-team-seasons), I compared the club's games in which he batted twice or more with the games he sat, while he was with the club. That gives 965,476 hitter-games; he sat 18%.

- **Outcome:** the run value of every PA by his teammates (anyone but h, replacements included). Each PA is adjusted by that batter's *prior-season* rate, so this season's leave-one-out arithmetic plays no part.
- **Regressors:** D (he plays), D × his prior-season patience, D × his prior-season quality.
- **Controls:** the opposing starter's prior-season quality and hand; lefty starter × left-side regular (platoon rest days); home.
- **Fixed effect:** team-season × hitter. Bootstrap over team-seasons.

This test catches **every** same-game channel at once: pitch counts, a tired starter, information shared with teammates, lineup turnover.

**Result.** Per +1 pitch/PA of patience, teammates' adjusted runs per game:

- 1998-2014: −0.073 (−0.168, −0.014)
- 2015-2025: −0.070 (−0.203, +0.063)
- Per teammate PA: −0.0019 / −0.0018

The anomaly, if real, predicts **+0.13**: +0.031 per PA × about 4.2 PAs a game. That value lies outside both intervals.

I do not read the negative point estimate as a real harm. It probably reflects which bench players replace patient sluggers, and how well their prior-season rates describe them.

Pitch-drain's own diagnostics point the same way. The trait loads −1.3 on the hitter's own quality, and a PA's value moves only 0.90 per unit of out-of-sample batter quality. Both suggest the sum over later PAs of a "batter-adjusted" value carries structure left over from the adjustment, not a spillover.

Assumption of this test, stated as the owner requires: his teammates play the same in the games he sits as in the games he plays. Rest days are not random. They cluster on day games, against tough starters and in platoon spots, and I control only the last two.

### My best estimate of the total value

For the most pitch-draining hitter in a season: about +350 pitches (2025 leader +357; the best ever per 600 PA is about +474). I take 0.75 bullpen pitches per pitch drained.

| channel | point | interval / bound |
| --- | --- | --- |
| next 1-3 days via the bullpen | +0.22 runs | −0.12 to +0.50 |
| (same, over 14 days) | +0.10 | −0.53 to +0.67 |
| relievers lost to roster moves | ≤ +0.15 | upper bound |
| starter's own next start | ~0 (instrumented) | ≤ +0.3 (plain regression, biased up) |
| same game (pitch-drain's per-pitch estimate, not re-run) | −0.1 | −0.7 to +0.46 |
| **total** | **about +0.2 runs (0.02 wins)** | **sum of upper ends about +1.5 runs** |

Summing the upper ends is deliberately generous: no single design supports more than about +0.7.

### Conservation (ledger re-derivation)

From pitch-drain's saved ledger tables (read-only), recomputed in `check.py`:

- **Defence:** lines 1 + 3 cancel inside every team-season (2.2×10⁻¹⁶).
- **League:** lines 1 + 2 cancel (+3.6×10⁻¹⁵).
- **Caveat 1, a plug, not a check.** The reported "give-back + drain + context = 0.0" holds by definition: `ctx = -(giveback + drain)` in `credit.py`. The real content is that 56.8 runs over 28 seasons go to a "nobody" bucket, and that A's hitters gain 42.3 runs that came out of third clubs' (C's) batters.
- **Caveat 2, a cross-team leak.** Offence team-season totals are not conserved: the SD of the net change is 0.30 runs, at most 1.03. This breaks the owner's rule that a team's WAR adds up to *its own* expected wins, if only by a tiny amount. Pitch-drain's own recommendation fixes it, and I agree: credit A only for the same-series part and send the rest to context.

## Threats

- **My re-runs share the data and the broad design with the targets.** Regressions with team-season fixed effects and the same kinds of control are independent *code*, not independent *identification*. Shared confounders would fool us both:
  - yesterday's heavy bullpen use marks a bad stretch of the rotation;
  - yesterday's opponent is usually today's.
- **Power.** Nothing here can see a cross-game effect below about 0.5 runs a season for one hitter. "Zero" means "under about half a run", not exactly zero.
- **Hidden costs not in runs.** Injuries show up only as absences, which are confounded with roster shuffling; Retrosheet has no injured-list data. A real injury cost could hide inside the 15+ day absence slope. Priced generously, it is still under about 0.15 runs.
- **Assumptions of the with/without test.** Teammates' form must be the same when he sits; rest days are not random; replacements are adjusted by shrunk prior-season rates, and rookies get a fixed −0.01.
- **Prior-season patience** is a rate carried over. It is used only as an instrument or descriptor, never as credit.
- **Bootstrap.** The fixed effects are absorbed once, not inside each draw; the two-way fixed-effect series design uses 8 alternating sweeps. Both are standard approximations.
- **Not re-checked:** the same-game per-pitch estimate, the tired-starter slope, top-3 reliever availability, Pitches Drained reliability, the mirror (deep starters) values, and count-ledger's catcher work (out of scope).

## Next

1. Tell the owner: the effect is real as a mechanism (pitches → earlier hook → bullpen load → tired relievers are worse and get held out). Managers absorb nearly all of it, and the run value is about 0.2 runs a season for the most patient hitter, with a generous ceiling near 1.5.
2. Drop the "open anomaly" as a lead: a clean test rejects it. Also stop citing count-ledger's positive trait-instrumented same-game estimates.
3. If the ledger ships, use the same-series-only version (no cross-team credit) and label the context line as a plug.
4. Only pitch-level Statcast (velocity and spin of relievers on no rest; a starter's velocity late in games after high-stress early innings) could show fatigue without relying on noisy runs. It would not change the size conclusion unless it showed something much larger than the run data allow.
5. Ship Pitches Drained and Bullpen Pitches Saved as descriptive fan stats, not WAR terms.
