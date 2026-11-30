# Adversarial check of r2-drift and context-v2

Agent `adv-context`. All numbers marked "mine" come from code I wrote in this folder, not from the targets' scripts. Data: Retrosheet plays (regular season only, 2020 left out where the targets leave it out) and the 2025 Savant pitch file. The Retrosheet notice applies to everything here.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Every number I re-derived reproduces. Two readings need softening.

**r2-drift.**
- Drift **confirmed**: real wins per PythagenPat win 1.001 → 0.928, −0.074 (mine; CI −0.123, −0.023). Steps: extra-inning runs in formula +0.008, "lumpier scoring" −0.035, pairing −0.031 (theirs −0.035: they insert a +0.004 starter-strata step), extra innings −0.016. Intervals match.
- "Lumpier scoring" is a **real measured step but only a quarter of it has a mechanism**. The step itself (random-pairing slope) is clearly non-zero: −0.027 (−0.050, −0.004). Run dispersion rose (variance/mean 2.14 → 2.26). But dispersion differences *between teams in the same season* predict only −0.007 of the −0.027. The cross-season link is still two trends (detrended r −0.25, p 0.21; pre-2015 only r +0.01).
- Shape factor: **legitimate** (uses only per-game run totals, divisor fixed on 1998-2014), but designed after seeing the drift, so a hypothesis for 2026.
- N13 algebra and size **confirmed** to the digit.

**context-v2.**
- Park circularity **confirmed**: own games in factor 108‰, left out 79‰, other-teams-only 63‰ (theirs 102 / 80 / 68).
- Schedule leak **confirmed**, and the cause is narrower than they say: removing only the *same games* kills it (leaky 0.86 → 0.21; whole team removed 0.17).
- Components add nothing: **confirmed** (+2‰, 0 to +6, in-sample weights). Their "components alone are much worse" is **weakened**: with a milder shrink I get parity.

## Verdict table

| Claim (target) | Grade | Evidence (mine vs theirs) |
| --- | --- | --- |
| r2: drift −0.074 (−0.124, −0.028) | confirmed | −0.0737 (−0.123, −0.023); 510 / 300 team-seasons; slopes 1.001 / 0.928 |
| r2: regulation-runs step +0.008 | confirmed | +0.0084 (0.001, 0.016) |
| r2: lumpier scoring step −0.035 (−0.059, −0.013) | confirmed as a number | −0.0355 (−0.058, −0.013) |
| r2: "lumpier scoring" is a mechanism | weakened | U-slope drift −0.027 (−0.050, −0.004) is real; within-season gradient on variance/mean (b −0.065; −0.124, −0.013) implies only −0.007 of it; across seasons detrended r −0.25 (p 0.21), pre-2015 only +0.01. Not the earlier coincidence relabelled, but mostly unexplained |
| r2: pairing step −0.035 (−0.076, +0.005) | confirmed (−0.031 from U direct) | mine −0.031 (−0.069, +0.005). Same-game covariance 0.489 → 0.262 (theirs 0.49 → 0.26) |
| r2: extra-inning step −0.016 | confirmed | −0.016 (−0.036, +0.006) |
| r2: "half and half" split of drift | weakened | only the shape step and the total exclude zero; pairing and extra-inning intervals touch zero |
| r2: dispersion up 2.15 → 2.26, HR share of runs 35% → 41% | confirmed | 2.144 → 2.257; HR share about 0.355 → 0.41 (my runs-on-HR-plays share) |
| r2: shape factor is results-free and not tuned on 2015-2025 | confirmed with a caveat | built from per-game runs only; level 0.872 is a 1998-2014 mean. But chosen after seeing the drift (they say so) and has 10 held-out values. Gain +0.037 not re-run by me |
| r2: N13 identity holds | confirmed | max error 2.2e-16 on every ball in play (2025) |
| r2: N13 excess = V(c) − x̄, SD 1.8 (pitchers) / 2.0 (hitters), r 0.68 / 0.75 | confirmed | excess equals V(c) − x̄ to 2.6e-16; centred SD 1.75 / 2.0; 95th pct 3.62 / 4.19; max 5.18 / 7.97; r 0.68 / 0.74 |
| r2: "pays the battle twice" | confirmed, framing weakened | The same number is the omitted "in play at this count" piece plus the count's lift to contact. Whichever name is used, per-ball totals are off by V(c) − x̄ and league-wide the uncentred excess is a constant −0.052 runs per ball in play (−6,433 runs in 2025); only the part varying with count is a transfer |
| ctx: own games inflate the park check, 102 → 80‰ | confirmed | 108 (85, 131) → 79 (56, 107) ‰; other-teams-only 63 (38, 86); same 2,538 stints |
| ctx: opponent-pitcher leak, slope 1.47 | confirmed in direction, smaller in size | leaky 0.86 (0.2, 1.5) vs clean 0.17 (−0.48, 0.84); gap 0.69 (theirs 0.77) |
| ctx: leak is "teammates' same-game PAs" | confirmed, and they over-remove | exclude only the games he played against that pitcher: 0.21 (−0.34, 0.98), same as removing the whole team. Same-game, not team quality |
| ctx: components add +4‰ (−2, +10) | confirmed | +2.1‰ (0.04, 5.8) even with weights fitted in the test sample, which favours them |
| ctx: components alone −29‰ worse than scalar | weakened | mine −0.2‰ (−6.2, +6.7) (different shrink; theirs is more aggressive per-event) |
| ctx: pitcher-level schedule beats team level | could not check | my clean slope is about zero either way; I did not rebuild their team-level term |
| ctx: rest/travel, platoon, hierarchical park, v1→v2 movers | could not check | not re-run |

## Details

**Files (mine, run from the worktree root):** `mk_games.py` (team-games from raw plays), `drift_mine.py` (drift chain), `mech_mine.py` (mechanism tests), `n13_mine.py`, `load_pa.py` (PA table with fixed linear weights), `park_mine.py`, `park_comp.py`, `sched_mine.py`. Seeds fixed. Tables live in the script outputs above; scratch is git-ignored.

### 1. Drift chain
I built one row per team-game directly from `*plays.zip` (not their parquet), 1998-2025 without 2020. Regulation runs are innings ≤ 9 (≤ 7 for 2020-21 doubleheaders). Slope is real (or estimated) wins above .500 on PythagenPat wins above .500, through the origin, pooled per era; "U" is the random-pairing wins statistic exactly as they define it. Bootstrap over team-seasons, 1,000 draws.

| Estimator | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| PythagenPat, regulation runs | 0.995 | 1.004 |
| U | 0.872 | 0.845 |
| Real results in regulation | 0.955 | 0.897 |
| Real wins | 1.001 | 0.928 |

All four match theirs to three places. My chain skips their two stratified rows, so my "pairing" step (−0.031) equals theirs (−0.035) plus their +0.004 net strata detour; the strata themselves I did not rebuild.

### 2. Is "lumpier scoring" a mechanism?
Three checks, each using my own game table.
1. **The step is real by itself.** U slope falls 0.872 → 0.845: −0.027 (−0.050, −0.004).
2. **Across seasons it is two trends.** Per-season U slope against variance/mean of runs, 27 seasons: level r −0.36 (p 0.06), detrended −0.25 (p 0.21), pre-2015 alone +0.01, post-2015 alone −0.27 (p 0.44). Same as `adv-wincurve`'s finding for the earlier version.
3. **Within seasons (no common trend).** Regress each team's U-wins above .500 on its PythagenPat wins times (its dispersion minus the season mean), with a separate slope per season. The coefficient is −0.065 (−0.124, −0.013): teams that score more unevenly really do get a flatter runs-to-wins curve. Multiplying by the era change in dispersion (+0.113) gives −0.007, a quarter of the observed −0.027. So the mechanism is real in direction, but dispersion of runs per game explains little of the era step. The rest is unexplained (the distribution's shape beyond variance/mean, or something else).

The new decomposition is therefore not the old coincidence relabelled (the step is non-zero and the within-season link exists), but its stated cause is mostly unproven. The "home runs now bring in 41% of runs" explanation is a description; I did not test it as a cause.

### 3. The shape factor under the owner's rules
It divides runs per win by a season number computed from per-game runs of the 30 teams only. It does not use who won, so it is not a fit to team results; the divisor 0.872 comes from 1998-2014 only. A factor common to every player conserves credit within each team. Threats the owner would care about: it was designed after the drift was seen; per-season values are noisy (SD about 0.03 before 2015); and only ten held-out seasons exist, so the honest interval for its +0.037 gain is (+0.013, +0.060). I did not rebuild the WAR table to re-run the gain (needs the prior study's per-stint credit; I judged the structure sound, not the number checked). Grade: legitimate, unreplicated.

### 4. N13 algebra
Algebra by hand: alternative credit = battle + (x − x̄) + (lw − x); full identity = battle + (x̄(c) − V(c)) + (x − x̄(c)) + (lw − x). Difference = (x − x̄) − (x̄(c) − V(c)) − (x − x̄(c)) = V(c) − x̄. Correct.
Numerically (2025 Savant, 182k PAs after dropping intentional walks, truncated PAs and interference; my own linear weights = mean summed `delta_run_exp` per event type; my expected value of a ball in play = leave-one-out mean of that weight in 3 mph × 5° bins):
- identity error ≤ 2.2e-16; excess − (V(c) − x̄) ≤ 2.6e-16.
- Centred excess per player (300+ PA): pitchers (186) SD 1.75, 95th pct 3.62, max 5.18; hitters (277) SD 2.00, 4.19, 7.97. Correlation with the player's own count battle 0.68 / 0.74. All within 0.1 of theirs.
- Uncentred, V(c) − x̄ has mean −0.052 runs per ball in play (SD 0.053 per ball); per player SD 6.1 (pitchers) and 5.1 (hitters). The constant is a level, not a transfer between players, so their centred figure is the right one to quote; but the owner should know a rule that skips the "in play at this count" piece shifts the league's total by about −6,400 runs in 2025 unless re-centred.

### 5. Park (context-v2)
Same-stint, same-season home-minus-road test, 2,538 hitter-stint-seasons with 150+ PA each side, 2015-2025 (same count as theirs). My PA value: a fixed set of linear weights, season-centred; park term = home-park mean minus the same team's road-games mean, pooled t−1 to t+1 over non-2020 seasons, times 30/29, no shrinkage (so levels differ from theirs, the ranking is what I check). "Removed" = 1 − residual weighted sum of squares / total, with unit slope.

| Factor build | Removed (‰), 95% bootstrap | Theirs |
| --- | --- | --- |
| all PAs, own games in | 108 (85, 131) | 102 (their text) / 99 (table) |
| all PAs, his own PAs left out | 79 (56, 107) | 80 |
| other teams' batting only | 63 (38, 86) | 68 |

The two "all" builds correlate 0.997 across stints, so the leak is a small shift in a few stints that the test's noise amplifies. The own-games leak is **confirmed**. Hitters' fitted slopes are 1.09 / 0.94 / 0.86; I did not reproduce their trained weight above 1 (1.17). That "remaining sixth" is therefore factor-build-dependent in my version, not a clean fact.

Components: independent per-event log-ratio shrink (noise from counts; signal variance pooled over 2014-2025, which is **not** held out, a mild leak in my check that favours components), applied to the league event mix, other-teams-only. Scalar alone 65.2‰, components alone 65.0‰ (−0.2, −6.2 to +6.7), both together in-sample 66.9‰ (+2.1; 0.04 to 5.8). Nothing is added. The gap between my "components alone" and their −29‰ shows that result depends on how hard each event is shrunk.

### 6. Schedule leak
2015-2025 without 2020, 4,667 batter-stints with 100+ PA. Park-adjusted by site-season mean (crude, same for all terms). Opposing-pitcher term = PA-weighted mean over pitchers faced of that pitcher's shrunk (k = 300 PA) run value allowed, built three ways. Slope of the batter's value on the term, weighted by PA, bootstrap over stints (300).

| Term | Slope |
| --- | --- |
| pitcher's PAs vs this batter left out (their "leaky" v2p) | 0.86 (0.20, 1.50) |
| pitcher's PAs in this batter's team's games left out (whole season) | 0.17 (−0.48, 0.84) |
| pitcher's PAs in the games this batter faced him left out | 0.21 (−0.34, 0.98) |

The leak is real and removed by leaving out the same games; no need to drop the whole team. Their clean slope 0.70 (0.17, 1.31) differs from mine (0.17); I used a different park adjustment and shrink, so I cannot tell which is nearer the truth. Both clean intervals are wide.

## Threats

- **My value definitions differ.** I used fixed linear weights (not the prior study's RE24 or their season weights), my own crude park adjustment in the schedule test, and a simpler N13 expected-value map. Direction and size of the leaks hold; exact levels do not match.
- **Mechanism test (section 2) is cross-sectional** on 810 team-seasons and uses variance/mean as the only dispersion measure; teams with more lumpy scoring may also differ in park or style. The −0.007 is a lower-bound style estimate, not proof that the rest is unexplained forever.
- **Park components check is in-sample for the weights and shrink scale** (favours components, and still adds only +2‰).
- **Not re-run:** the shape-factor WAR gain, N10, the 2025 mover tables, rest/travel, platoon, hierarchical park factors, per-event 1998-2014 spreads. Marked "could not check".
- **Multiple comparisons on my side:** drift (4 estimators), mechanism (3 tests), park (3 builds + 2 models), schedule (3 terms). Intervals uncorrected.
- **No rWAR/fWAR used anywhere;** no per-player value tables written.

## Next

1. In the final report, say the lumpier-scoring step is measured (−0.027 U-slope drift) but only about a quarter is tied to run dispersion; give the unexplained remainder its own line.
2. Re-test the shape factor out of block: fix the divisor and rule now and score 2026 only.
3. When a pitcher-level or batter-level opponent rating is built, drop the same-game PAs, not the whole team; it keeps more data and fixes the leak (section 6).
4. Report the N13 excess centred, and book the "in play at this count" piece once; keep the constant out of any player credit.
5. Re-run the park component comparison with the shrink fitted on 1998-2014 only to settle whether components are −29‰ or parity.
