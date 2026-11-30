# Adversarial check of battery-running (r2-familiarity: skipped, see below)

## Summary (max 250 words; the lead reads this first)

I rebuilt the tables from raw Retrosheet with new code (no reuse of their files, code or solver) and re-ran their three key results.

- **Steal and WP+PB shares: confirmed.** My pitcher share for running-game runs is 0.61 [0.52, 0.71] (train) and 0.63 [0.49, 0.75] (test). Theirs: 0.60 and 0.62. For WP+PB I get 0.85 [0.80, 0.89] and 0.86 [0.82, 0.91]. Theirs: 0.83 and 0.86. Dropping knuckleball-type outliers moves it only to 0.81-0.85.
- **Caveat on 0.60:** it moves to 0.68-0.77 if pickoffs are valued at a heavy −0.45 runs. The honest range is 0.60-0.70.
- **One split to use:** the per-play catcher share of the running game is about **0.40 (range 0.35-0.50)**. The 0.35, 0.40 and 0.60 figures agree. The 0.75 is not a per-play share (see Details).
- **Runner as a magnet: weakened.** The +0.7-0.8 runs replicates only with their loose controls (mine +0.71 / +0.70). With batter-season fixed effects it falls to +0.42 / +0.50. In the test era a placebo (second base occupied, so no steal is possible) shows +0.70, as big as the effect. Lineup order is a partial confound, not the whole story. Over half of the effect is extra walks, part of it probably the stolen base itself opening first base.
- **Not checked:** r2-familiarity had no RESULT.md when I finished. I did not rerun the roster-change tests or the Statcast-based claims.

## Verdict table

| claim | grade | my number next to theirs |
|---|---|---|
| Pitcher share of steal attempts 0.85 / 0.90 | confirmed | 0.84 [0.77,0.90] / 0.90 [0.87,0.93] |
| Pitcher share of steal success ≈ 0.5 | confirmed | 0.56 [0.45,0.66] / 0.53 [0.37,0.69] (theirs 0.51 / 0.47) |
| Running-game runs pitcher share 0.60 | confirmed, with a sensitivity | 0.61 [0.52,0.71] / 0.63 [0.49,0.75]; 0.68 / 0.71 with pickoffs at −0.45 |
| WP+PB pitcher share 0.83-0.86 | confirmed | 0.85 [0.80,0.89] / 0.86 [0.82,0.91]; 0.81 / 0.85 without the highest-rate pitchers |
| Catcher SD on WP .00077 vs PB .00031 (label hides catcher skill) | confirmed | .00079 vs .00032 (train); PB itself is 0.86-0.88 pitcher by share |
| Catcher deterrence SD ≤ 0.2 runs because an attempt is break-even | confirmed (mean-value part only) | mean value of an attempt in my fixed values: about +0.002 runs |
| Magnet: +2 SD runner adds +0.7-0.8 runs | **weakened** | +0.71 / +0.70 with their controls; +0.42 / +0.50 with batter-season FE; test placebo +0.70 |
| Magnet "same in train and test" | weakened | same size only under loose controls; the placebo differs by era (0 in train, +0.70 in test) |
| "Selection bias runs the other way" in the no-attempt version | **overturned (my reading)** | no-attempt PAs give +1.0 runs; walks fall to about 0 and Ks fall 4x, which is what removing long PAs does |
| Roster-change gain +0.05 [+0.02,+0.09] for the model WP+PB split | could not check | not rerun |
| Refuted: hole maker, DP breaker | could not check | not rerun (their nulls; my magnet run saw no extra effect for the next hitter beyond noise) |
| Conservation to 1e-15 | confirmed as an identity, uninformative | holds by construction (u is defined as the residual) |
| Own effects are shrunk estimates fit on the same plays they are credited on | note | not a leak for a descriptive credit, but the b's absorb some luck |

## Details

### What I built (all new code, `poc/value-discovery/agents/adv-battery/`)

- `build_mine.py` reads the Retrosheet plays straight from the zips. It adds a PA id and a day parity.
  - I hit one bug: PA ids restart each season, so multi-season groupbys merged seasons (attempt rate came out at 0.32). Fixed in `mylib.rows`; every number below is after the fix.
- `mylib.py` is a backfitting ridge for crossed factors (alternating shrunken means), not their LSQR. True-effect variance is the weighted covariance of odd-day and even-day effects (weak prior 20), the same idea as theirs. The pitcher share is τ²_p / (τ²_p + τ²_c), with a bootstrap over players.
- Splits: train 1998-2014, test 2015-2025 without 2020. Nothing was tuned on test. I changed no settings between eras.
- Variants run: 4 outcomes × 2 eras for steals, 3 settings × 2 eras for WP+PB, WP and PB separately (2 × 2), about 10 magnet specifications × 2 eras, 3 magnet follow-ups. About 45 estimates; none corrected for multiplicity.

### 1. Steal shares (`my_steal.py`)

Opportunity: a PA that starts with a runner on first and second open. 748k (train) and 430k (test), the same counts as theirs.

| outcome | era | pitcher share (mine) | theirs | true SD p / c / runner (mine) |
|---|---|---|---|---|
| attempt | train | 0.84 [0.77,0.90] | 0.85 | .025 / .011 / .063 |
| attempt | test | 0.90 [0.87,0.93] | 0.90 | .028 / .009 / .057 |
| success given attempt | train | 0.56 [0.45,0.66] | 0.51 | .051 / .046 / .046 |
| success given attempt | test | 0.53 [0.37,0.69] | 0.47 | .038 / .036 / .034 |
| runs (SB/CS only) | train | 0.61 [0.52,0.71] | 0.60 | .0035 / .0028 / .0041 |
| runs (SB/CS only) | test | 0.63 [0.49,0.75] | 0.62 | .0031 / .0023 / .0036 |
| runs + pickoffs at −0.45 each | train / test | 0.68 / 0.71 | n/a | |

The run values by outs were copied from their table. My ridge settings and minimum chances differ from theirs, and I land within 0.01-0.06.

### 2. WP+PB (`my_wpb.py`, `my_wpb2.py`)

Cells are game × pitcher × catcher × base state, runners on, per pitch. The pitch count is Retrosheet's own `nump` (incremental pitches in each row), not their string parser, and it gives the same overall rate (.0058 train, .0064 test).

| setting | train | test |
|---|---|---|
| all | 0.85 [0.80,0.89] | 0.86 [0.82,0.91] |
| drop top 2% WP+PB-rate pitchers (11 / 5) | 0.81 [0.76,0.87] | 0.85 [0.80,0.90] |
| doubled minimum exposure | 0.84 [0.79,0.89] | 0.88 [0.84,0.92] |
| WP events only | 0.86 [0.82,0.90] | 0.88 [0.84,0.92] |
| PB events only | 0.88 [0.64,0.95] | 0.86 [0.59,0.94] |

Catcher SD per pitch: WP .00079 and PB .00032 (train), matching theirs. So the label rule is a poor guide to the catcher's skill. Even "PB" events are mostly pitcher-driven by variance.

I did not rerun their roster-change comparison (label vs model, Δr +0.05). Their ordering rests on one test with 750 team-seasons. It also uses carried-over rates, which rewards stable components (the owner's objection). The share itself is solid; the claim that the model beats the label is **not checked**.

### 3. Reconciling the catcher share (your worry 1)

All four statements are about different things. Per play, the catcher's share of the running game is 0.35-0.40:

| source | quantity | catcher share |
|---|---|---|
| battery-running | variance of true per-opportunity run effect | 0.40 (0.38 mine) |
| follow-value | joint model on SB+CS | 0.40 (0.28-0.51) |
| play-validate-run | share of battery's explained variance by pop time and leads | 0.35 (0.25-0.47) |
| adv-run | player-season loss curve | 0.75 best, 0.5 within 5% |

The first three agree. The 0.75 is not a statement about a play. It comes from judging a constant share by the squared error of whole-season credits. That depends on how many plays each player has (a catcher about 780-900 opportunities, a pitcher about 150), on luck, and on how catchers and pitchers are weighted.

I ran a plain variance model with my SDs (`my_split_sim.py`, no Statcast):

- Best constant catcher share: 0.50 judged on catchers alone, 0.75 judged on pitchers alone, **0.60** pooled over 60 catchers and 360 pitchers, 0.50 with equal weights.
- The curve is flat from about 0.45 to 0.70: pooled RMS 0.90 at 0.45 and 0.86 at 0.60. The extreme 0.75 is not special.

So 0.75 appears or disappears with the weighting. It reflects "give the pitcher less of his noisy seasonal credit", which is shrinkage, not causation.

**What the credit rule needs:** a per-play split for the residual, because the credit is made play by play, with each player's own measured effect (b) added in first. Their b + share·u form does exactly this and conserves by construction.

**Recommended split:** pitcher 0.60 / catcher 0.40 on running-game runs.

- Range: catcher 0.35-0.50. Pitcher share 0.60-0.70 if heavy pickoff values are used.
- Success alone is 0.50/0.50. Attempts alone are 0.85-0.90 pitcher.
- Do not cite 0.75 as a per-play share.

### 4. Runner as a magnet (`my_magnet.py`, `my_magnet2.py`)

Setup, written fresh: PAs that start with a runner on first and second open (keyed on the start state, so stolen-base PAs stay in). Threat = the runner's attempts per opportunity measured on the other day parity, shrunk (60 chances). Slope of the batter's outcome on threat, within batter (batter FE), pitcher FE and a season × outs × runner-on-third state. Outcome value = league-season mean of `dre` per event class (the same idea as theirs, my coding; event class from their table with row alignment asserted). Cluster-robust SE by runner. Unit: a +2 SD runner over 145 PAs.

| specification | train | test |
|---|---|---|
| (a') batter + pitcher FE, state | **+0.71** (se 0.15) | **+0.70** (se 0.20) |
| (b') + batter-season FE | +0.42 (se 0.15) | +0.50 (se 0.20) |
| (c') + inning, batter lineup slot, slot gap to runner | +0.49 (se 0.17) | +0.69 (se 0.20) |
| placebo: runner on first AND second (no steal of second) | +0.01 (se 0.26) | **+0.70** (se 0.32) |
| next hitter only vs later hitters (fixed-weight value) | +0.32 vs +0.19 | +0.41 vs +0.10 |

What this says:
- **Their size replicates** under their kind of controls (+0.71 vs their +0.80; +0.70 vs +0.71).
- **Lineup order is a partial confound.** Moving from career to batter-season fixed effects cuts the effect by about 40% (train) and 30% (test). It stays positive at 2.7 and 2.5 standard errors. The slot controls change little on top of that.
- **Where it comes from** (train, +2 SD runner): walks +0.49, fewer non-K outs +0.31, fewer Ks +0.14, home runs −0.17. Walks and K match their direction (K −0.0017 per SD, theirs −0.044 per unit).
- **Mechanical walks.** The PA is keyed on the start state, so a PA in which the runner steals second ends with first base open. The pitcher can then pitch around the batter. That is the runner's own doing, but it is not distraction. I did not separate it cleanly.
- **Placebo.** In train it is flat. In test it is as large as the effect, so in the test era a runner on first with second occupied also sees batters do better. Some of the effect may be a general "fast runner on a good offence" pattern that batter FE does not remove.
- **Their "no-attempt" robustness is biased the other way.** Keeping only PAs where the runner never went gives +1.0 / +1.07 runs. But walks fall to ≈0 and strikeouts fall 4x (−0.0076 per SD). That is what removing long PAs does: a runner is more likely to go in a long PA, and K and BB PAs are long. I would not read it as support.

**Corrected statement:** a +2 SD runner is associated with about **+0.4 to +0.7 runs a season** for the batters behind him (all PAs, batter-season FE or looser). It is directionally real but not isolated from team and lineup context in the test era. I would not credit it to the runner at the full 0.055 per PA. Half of it, at most, until a cleaner design exists.

Reliability, not rerun: their runner threat odd/even r 0.95 matches the 0.82 pitcher / 0.67 catcher / high runner reliability I see in the tuned model; I did not recompute the per-runner magnet r 0.07.

### 5. Conservation (re-derived)

Credit: pitcher = b_p + 0.6u, catcher = b_c + 0.4u, with u = (rv − m) − b_p − b_c. The sum equals rv − m for any share, so the check is an identity. It cannot detect a leak. What could leak is that rv values an event the offense side also pays (the standard two-sided ledger, which they say is intended) and that b_p, b_c are fit on the plays they are paid for. I did not find a double count.

## Threats

- **Same-games grading of effects.** Their b's are fit on the plays they credit. That is acceptable for descriptive credit, but it makes the shares partly depend on the estimator's ridge strength. My different solver and settings gave the same shares to within 0.01-0.06, so I think this is small.
- **Shared inputs.** I copied their SB/CS run values by out and used their event-class labels for the magnet outcome. Everything else is independent. A wrong run value would shift both studies.
- **Confidence intervals** are bootstrapped over players for shares and clustered by runner for the magnet. They ignore uncertainty in the variance estimator itself.
- **My magnet threat** is a raw shrunk attempt rate, not their crossed-model attempt effect. It is noisier, which should attenuate; my loose-control slope still matched theirs, so I think that is small.
- **Pickoffs.** The −0.45 pickoff value is my approximation. Retrosheet's flag mixes outs and errors.
- **Multiple comparisons:** about 45 of my estimates, not corrected. The headline items (shares) replicate in both eras. The magnet placebo failure in test is one of about six tests.
- **r2-familiarity:** its folder had code and a results folder but no RESULT.md when I finished. I did not check it.
- **My split simulation** uses a linear model with my SDs (σ 0.077 runs per opportunity, regular catchers 776 opportunities, pitchers 148). It shows why the answer depends on weighting; it does not prove which weighting is right.

## Next

- Rerun adv-battery's checks on r2-familiarity once its RESULT.md exists (second-look effect with pitcher-season and opponent controls; position-player pitching sizes).
- Magnet: split walks after a stolen base from walks in PAs where the runner stayed, using the pitch string (pitches thrown before the steal). Use a placebo on the same runner but a different base state. Add team-season fixed effects.
- Rerun the roster-change comparison for WP+PB (label vs model) on actual stretches, not carried rates.
- Have the lead choose the pickoff run value (a one-line change that moves the pitcher share by 0.08).
