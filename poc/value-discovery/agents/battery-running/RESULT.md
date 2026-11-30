# The running game and the battery: who really stops runners, and who really causes wild pitches?

## Summary (max 250 words; the lead reads this first)

I estimated pitcher, catcher and runner effects together, from Retrosheet 1998-2025. The method is a crossed partial-pooling model (ridge), with variances taken from odd/even-day split halves. It was fit on 1998-2014 and repeated on 2015-2025 without 2020.

- **Deterrence is real but nearly worthless in runs.** Pitchers own 85-90% of who attempts a steal per play, catchers 10-15%. An attempt is close to break-even (−0.02 to +0.05 runs), so stopping one saves almost nothing. A catcher's deterrence SD is 0.1-0.2 runs a season. Throwing over does not deter.
- **Success is half and half.** Of whether a steal succeeds, the pitcher owns 0.51 [0.42, 0.63] (train) and 0.47 [0.32, 0.64] (test). For the combined running game per opportunity, the pitcher share is **0.60 [0.51, 0.68]** (train) and 0.62 [0.49, 0.75] (test). A full-time catcher catches about 900 opportunities, so his true SD is 1.9-2.6 runs a season. A starter's is 0.4-0.6.
- **WP+PB (wild pitches plus passed balls):** the pitcher owns 0.83-0.86 per pitch. The catcher's SD is 1.3-1.5 runs a season. The official scorer's labels hide most of the catcher's skill inside "wild pitches". The data-estimated split predicts a team's next-season WP+PB from the players' prior rates better than the labels do: Δr +0.05 [+0.02, +0.09].
- **Runner as a magnet:** batters behind high-threat runners strike out less. A +2 SD runner adds +0.7-0.8 runs a season to the batters behind him, the same in train and test.
- **Refuted:** the hole maker (no left-handed-batter asymmetry) and the DP breaker (runner reliability 0.15).
- I wrote conserving credit rules and checked conservation to 1e-15.

## Verdict table

| idea | status | one-line evidence |
|---|---|---|
| H3 / M16 deterrence split (attempts) | supported (as a split), refuted as a sizeable value | pitcher share of attempt variance 0.85 [0.80,0.91] train, 0.90 [0.87,0.94] test; deterrence SD ≤0.2 runs/season because attempt EV ≈ 0 |
| M16 success split (SB vs CS) | supported, ≈50/50 | pitcher share 0.51 [0.42,0.63] train, 0.47 [0.32,0.64] test; catchers 0.26 [0.00,0.55] pitcher share 2023-25 |
| Combined running-game split replaces 50/50 | supported as an estimate (60/40); inconclusive as an improvement | per-opportunity pitcher share 0.60 [0.51,0.68]; roster-change test r(model) − r(50/50) = [−0.005, +0.017] |
| H7 two-way WP+PB split (scorer's label ignored) | supported | pitcher share 0.83 [0.76,0.89] / 0.86 [0.79,0.92]; within-pitcher catcher slope 1.21 [0.97,1.46]; beats labels in roster-change test by +0.05 r [+0.02,+0.09] |
| P14 blocking from Retrosheet `*` marks | refuted as a catcher skill count | `*` per pitch is 83-94% pitcher variance (pitches in the dirt), scorer coverage drifts 10→27 per 1000 pitches; catcher blocking is instead the catcher effect in H7 |
| P9 pickoff-throw deterrence | refuted | pitcher's throw-over effect correlates +0.15/+0.31 with attempts allowed (wrong sign for deterrence), −0.05/+0.10 with success allowed |
| H1 throw-over magnet | inconclusive (real trait, no separate channel) | runner throw-draw odd/even r 0.97, but r 0.88-0.90 with attempt rate; its batter effect is the threat effect again |
| P10 / runner presence → batter outcome | supported, small | +0.061 [+0.040,+0.081] (train), +0.054 [+0.026,+0.082] (test) runs per PA per unit threat; +2 SD runner ≈ +0.75 runs/season; per-runner residual r 0.07 |
| P10 `>` runner-going pitch tax (literal) | not tested | `>` absent 1998-2002 and 2019, and going is the manager's call (hit-and-run), so endogenous |
| H2 hole maker | refuted | LHB grounder hit slope on threat +0.025 [−0.019,+0.080] (train), not above RHB; RHB right-side shift points to hit-and-run instead |
| H10 DP breaker | refuted | runner effect odd/even r 0.15 / 0.17, year-to-year 0.11, r −0.05 with sprint speed; SD 0.2-0.5 runs/season |

## Details

### Data and definitions

Everything is built from Retrosheet regular-season play-by-play (`build.py`, `opps.py`, `bat2.py`). Rows align 1:1 with the prior study's `events/*.parquet`, which supplies run values (`dre`).

- **Per-row pitch increments.** The `pitches` string of a later row in a PA repeats the earlier rows' pitches, so I take only what each row adds. The six counts:
  - real pitches;
  - pitcher throws to first (`1` not after `+`);
  - blocked marks (`*`);
  - runner-going marks (`>`);
  - pitchouts.
- **Marker coverage varies by season** (`markers.txt`, from `markers.py`):
  - pickoff throws are missing 2000-2002;
  - `*` and `>` are missing before 2003;
  - `>` is missing in 2019;
  - `*` marks climb from 10 to 27 per 1000 pitches as scoring practice changes.
  - Throw analyses use 2003+ only. 98.4% of rows have a pitch string (92% in 1998).
- **Steal opportunity.** A PA that *starts* with a runner on first and second open: 748k (train), 430k (test).
  - `att` = he tried for second in this PA (SB2 or CS2 while second was open). `sb` = he made it.
  - `pk` = a pickoff play at first (the Retrosheet flag mixes outs and throwing errors).
  - `rv` = the running-game run value (offense +). Values by out:

    | outs | SB | CS |
    |---|---|---|
    | 0 | +0.26 | −0.62 |
    | 1 | +0.18 | −0.43 |
    | 2 | +0.10 | −0.23 |

    Pickoff plays at the observed mean, all from pure running rows.
- **WP+PB rate.** WP+PB per real pitch thrown with any runner on base, with the scorer's WP/PB label ignored. Cells are game × pitcher × catcher, and games without pitch strings are dropped. One WP or PB = 0.262 runs (n = 47,625 pure rows).
- **Crossed model** (`lib.fit`). A linear model, y = context + Σ player effects. It is a linear probability model when y is 0/1.
  - Each player factor gets a ridge penalty λ = Var(y)/τ², where τ² is the true-effect variance. That is ordinary partial pooling. Context terms are effectively unpenalized.
  - It is solved with scipy LSQR.
  - Steal factors: runner, pitcher, catcher, batter, batting team-season. Context: season, outs, runner on third, inning bucket, score bucket.
- **True-effect variance τ²** (`lib.varcomp`). I fit on odd days and on even days with a weak prior, then take τ² as the weighted covariance of the two halves' effects. This is computed among players with enough chances in both halves.
- **Share.** The pitcher share is τ²_pitcher / (τ²_pitcher + τ²_catcher), per opportunity or per pitch. Every play has one pitcher and one catcher, so this is the natural per-play split of the battery's skill. Its 95% interval comes from 1000 bootstrap resamples of pitchers and of catchers.
- **Tuning rule.** All λ were set on 1998-2014. The test era re-estimates variances only as a replication; nothing was tuned on it.

### Steals (`steal.py` → `out/steal.txt`; `steal_val.py` → `out/steal_val.txt`; `steal_rules.py` → `out/steal_rules.txt`)

True SD per opportunity, and pitcher share:

| outcome | era | runner | pitcher | catcher | batter | pitcher share |
|---|---|---|---|---|---|---|
| attempt rate | train | .062 | .025 | .010 | .013 | 0.85 [0.80,0.91] |
| attempt rate | test | .057 | .028 | .009 | .010 | 0.90 [0.87,0.94] |
| success \| attempt | train | .041 | .046 | .045 | .019 | 0.51 [0.42,0.63] |
| success \| attempt | test | .033 | .033 | .036 | .018 | 0.47 [0.32,0.64] |
| success \| attempt | 2023-25 | .019 | .018 | .031 | .014 | 0.26 [0.00,0.55] |
| pickoff plays | train / test | | | | | 0.95 / 0.97 |
| running-game runs | train | .0037 | .0034 | .0028 | .0015 | **0.60 [0.51,0.68]** |
| running-game runs | test | .0033 | .0029 | .0023 | .0014 | 0.62 [0.49,0.75] |

**Size in runs a season** (true SD):

| era | full-time catcher | rotation starter | regular runner |
|---|---|---|---|
| train | 2.55 (900 opportunities) | 0.58 (169) | 0.55 |
| test | 1.86 | 0.41 | 0.47 |

The catcher matters more over a season only because he catches every opportunity.

**Deterrence versus success in runs** (`steal_rules.py`):

- **How deterrence is valued.** Deterrence runs = −(attempt effect) × Σ over his opportunities of the value of an attempt by *that* runner. The runner's success is measured out of sample, from seasons s−1 and s+1.
- **Why it is small.** The mean value of an attempt sits at break-even:
  - −0.020 (1998);
  - +0.003 (2014);
  - +0.020 (2021);
  - +0.048 (2023);
  - +0.035 (2025).
- **Result.** Model-estimated SDs, which are shrunk and so smaller than the true SDs:

  | player-seasons | deterrence | success |
  |---|---|---|
  | catchers, train | 0.08 | 1.31 |
  | catchers, test | 0.18 | 0.88 |
  | pitchers, train | 0.05 | 0.20 |
  | pitchers, test | 0.10 | 0.14 |

  Deterrence has doubled since the 2023 rules, because attempts now have positive value, but it is still small.

**Reliability.** Odd/even r with the tuned model, train / test:

| outcome | pitchers | catchers | runners |
|---|---|---|---|
| attempts | 0.83 / 0.79 | 0.73 / 0.73 | 0.95 / 0.94 |
| success | 0.59 / 0.39 | 0.69 / 0.54 | |
| runs | 0.52 / 0.36 | 0.65 / 0.57 | |

**Year-to-year persistence, stayers versus movers** (catchers who changed main team, pitchers likewise):

- **Catchers, running-game runs:** stayers 0.31 [0.24, 0.37], movers 0.33 [0.20, 0.44]. The effect travels with the catcher.
- **Pitchers, running-game runs:** stayers 0.18, movers 0.20. It travels with the pitcher too.
- **Catchers, attempt deterrence:** stayers 0.54 [0.48, 0.60], movers only 0.32 [0.18, 0.45]. Part of the catcher's deterrence stays with the team.
  - Adding the fielding team-season as a sixth factor (`steal_team.py`) confirms it. The team's own SD is 0.008 attempts per opportunity (r 0.32). The catcher's SD falls from 0.0105 to 0.0092 (train), and his odd/even r from 0.66 to 0.46.
  - So some "catcher deterrence" is team or coach policy, such as slide-step teaching.
  - The runs share barely moves: 0.56 [0.45, 0.68] train, 0.62 test.

**Same pitcher-season, different catchers.** I fit each season without the catcher factor and averaged the residuals per pitcher-catcher cell, demeaned within the pitcher-season. These were regressed on the catcher's effect estimated in *other* seasons.

| outcome | slope | 95% interval | pitcher-seasons |
|---|---|---|---|
| attempts | 1.07 | [0.90, 1.22] | 7,338 |
| runs | 1.13 | [0.95, 1.31] | 7,338 |
| success | 1.91 | [1.47, 2.31] | 1,513 |

The reverse test (same catcher, different pitchers): 1.28, 1.22 and 2.68. A slope near 1 means a catcher's effect carries to new pitchers at full size. Slopes above 1 mean the single-season predictors are over-shrunk, strongly so for success, which has about 60 attempts per catcher-season. They are not zero, so the split is real at the player level.

**Roster-change test of credit rules (rates carried over).** Each pitcher's and catcher's season-t rate under a rule predicts his new team-season t+1. Only that team's games count. The target is the team's running-game runs allowed per opportunity, 750 team-seasons.

| rule | all team-seasons (r) | main catcher changed (r) |
|---|---|---|
| 50/50 | 0.251 | 0.328 |
| 60/40 | 0.251 | 0.332 |
| all to pitcher | 0.184 | 0.232 |
| all to catcher | 0.238 | 0.291 |
| crossed-model rule | 0.257 | 0.337 |

Paired difference, model minus 50/50: [−0.005, +0.017]. The data cannot tell 60/40 from 50/50 at the level of team running-game totals. Both beat the extremes.

**2025 leaderboard (ours, running-game runs saved).** Full lists are in `out/steal_rules.txt`.

| | top | bottom |
|---|---|---|
| catchers | Carson Kelly +3.1, Luis Torrens +2.7, Patrick Bailey +2.5, Pedro Pagés +2.5, J. T. Realmuto +2.3 | Agustín Ramírez −2.6, Drake Baldwin −1.5, Danny Jansen −1.3 |
| pitchers | Sonny Gray +0.7 | Sandy Alcántara −0.9 |

Catcher values come almost entirely from success, not deterrence.

### WP + PB (`wpb.py` → `out/wpb.txt`; `wpb_rule.py` → `out/wpb_rule.txt`)

**Rates and shares.**

- **Rates.** 0.0058 WP+PB per pitch with runners on (train), 0.0063 (test).
- **True SD per pitch:**

  | era | pitcher | catcher | pitcher share |
  |---|---|---|---|
  | train | .0022 | .0010 | 0.83 [0.76, 0.89] |
  | test | .0023 | .0009 | 0.86 [0.79, 0.92] |

- **Per season:** catcher 1.48 / 1.31 runs (about 5,600 pitches with runners on), pitcher 0.61 / 0.54.

**Tests.**

- **Reliability (odd/even r):** pitchers 0.76 / 0.72, catchers 0.74 / 0.57.
- **Year-to-year persistence:**

  | | stayers | movers |
  |---|---|---|
  | catchers | 0.46 | 0.40 [0.26, 0.51] |
  | pitchers | 0.51 | 0.46 |

- **Same pitcher-season, different catchers:** slope 1.21 [0.97, 1.46] (4,320 pitcher-seasons).

**Scorer's label.**

- The catcher's true SD on WP-labelled events is .00077, against .00031 on PB-labelled events. Most of a catcher's failure to block is scored as a *wild pitch* and charged to the pitcher.
- Under the label rule versus the model rule, catcher credit correlates only 0.50. The SD of the change is 0.96 runs a season for catchers and 0.37 for pitchers.
- **Roster-change test, rates carried over:**

  | rule | all (r) | main catcher changed (r) |
  |---|---|---|
  | label | 0.438 | 0.373 |
  | 83/17 | 0.447 | 0.374 |
  | model | **0.490** | 0.429 |

  Paired difference, model minus label: [+0.018, +0.089]. This is the clearest player-level win in the study.

**Blocked marks (`*`).**

- Train: 0.036 per pitch. Pitcher share 0.83, odd/even r 0.89 (pitchers) and 0.86 (catchers).
- Test: 0.056 per pitch. Pitcher share 0.94.
- The marks count balls in the dirt, which are mostly the pitcher's doing, not catcher success.

**2025 (ours, WP+PB runs saved).** Full lists are in `out/wpb_lead_2025_*.csv`.

| | top | bottom |
|---|---|---|
| catchers | Danny Jansen +1.7, Shea Langeliers +1.4, Alejandro Kirk +1.3 | Agustín Ramírez −2.9, Logan O'Hoppe −1.8, Will Smith −1.6 |
| pitchers | Will Warren +0.8, Logan Webb +0.7 | Framber Valdez −0.9, MacKenzie Gore −0.8 |

### Runner as a magnet (`magnet.py bat_opps2` → `out/magnet_bat_opps2.txt`; `magnet_check.py`; `lead_magnet.py`)

**Pickoff throws drawn** (2003+). Per opportunity, the true SD is:

| | runner | pitcher | catcher |
|---|---|---|---|
| SD (throws per opportunity) | 0.24 | 0.12 | 0.05 |
| tuned odd/even r | 0.97 | 0.91 | 0.89 |

So drawing throws is a very stable runner trait. It correlates 0.88-0.90 with the runner's attempt rate, so it is essentially the same thing as steal threat. The 2025 leader is Chandler Simpson, at +0.37 throws per opportunity.

**Effect on the batter.**

- **Setup.** The outcome is the batter's context-free event value: the league-season mean `dre` of his event class. The model has batter and pitcher effects plus context and handedness, and the slope on the runner's out-of-sample threat. Threat is the runner's attempt effect, fit on the other day parity.
- **Result.** Train +0.061 [+0.040, +0.081], test +0.054 [+0.026, +0.082] runs per PA per unit of threat. The interval is a cluster bootstrap over runners. For a +2 SD runner that is +0.80 and +0.71 runs a season over about 145 PAs behind him.
- **Mechanism.** Strikeouts fall in every version: −0.044 per unit (all PAs) and −0.112 (runner stayed put). Walks rise in all PAs (+0.099 per unit) but fall when the runner stayed on first.
- **Robustness.** The run-value slope is the same (+0.058 to +0.065) when intentional walks are dropped, and when only PAs where the runner never moved are kept. The second version removes the "first base opened up" route, and its selection bias runs the other way.
- **Not a separate trait.** As a free factor, the runner effect on batter value has odd/even r of only 0.07. The effect is captured by threat; there is no extra per-runner trait beyond it.
- **Throw-draw rate as the predictor** gives +0.017 per throw per opportunity, the same signal.

**Coding lesson (an honest miss, caught).** The first version keyed PAs on the state at the *end* of the PA. That drops PAs in which the runner stole, so it favours short PAs behind fast runners. It produced a spurious "+hits" result and a fake left-handed-batter hole-maker effect. It is kept as `out/magnet_v1_biased_table.txt` and superseded.

**Hole maker H2** (corrected table). Slopes of grounder outcomes on runner threat:

| outcome | era | slope | 95% interval |
|---|---|---|---|
| LHB grounder hit rate | train | +0.025 | [−0.019, +0.080] |
| LHB grounder hit rate | test | +0.062 | [−0.014, +0.131] |
| RHB grounder hit rate | train | +0.072 | [+0.027, +0.115] |
| RHB grounder right-side share | train | +0.070 | [+0.033, +0.112] |
| RHB grounder right-side share | test | +0.068 | [+0.016, +0.120] |

There is no left-handed-batter asymmetry. Right-handed batters hit to the right side more behind runners who go, which is the hit-and-run signature, not a held runner opening the hole.

### DP breaker (`dp.py` → `out/dp.txt`)

- **Setup.** Ground balls in play, no bunts, runner on first, fewer than two outs: 186k (train), 101k (test). DP rate 0.343. A DP avoided is worth 0.98 runs.
- **True SD per chance:**

  | | runner | batter | shortstop | second baseman |
  |---|---|---|---|---|
  | train | .013 | .047 | .016 | .014 |
  | test | .006 | .051 | | |

- **Reliability.** Runner odd/even r 0.15 / 0.17, year-to-year 0.11. The runner's DP effect correlates −0.05 with Statcast sprint speed, so it is not even speed.
- **2016 slide rule.** The runner's τ is 0.0135 for 2010-15 and 0.0117 for 2016-22, a small and inconclusive change.
- **Size.** Runner SD 0.2-0.5 runs a season. The batter owns the DP at 1.7 runs a season.
- **Sanity check.** Runner attempt effect versus sprint speed: r 0.60 (2,653 runner-seasons), so the threat measure is sensible.

### Conserving credit rules (`conserve.py` → `out/conserve.txt`)

1. **Running game, per steal opportunity.**
   - The offense side is unchanged: the runner keeps his SB/CS/pickoff run value, as in the prior study.
   - The defense as a whole is charged rv − m, where m is the league-season mean.
   - The pitcher takes b_p + 0.60·u and the catcher b_c + 0.40·u. Here b_p and b_c are their crossed-model effects for the season, and u is the rest: runner, batter, situation and luck.
   - Pitcher plus catcher equals the defense total exactly. The check is 1.8e-15 runs over 810 team-seasons.
   - Deterrence enters only through b (fewer attempts), never as an added credit, so a non-attempt is never paid twice.
   - Versus 50/50, this moves catcher credit by an SD of 0.61 runs a season and pitcher credit by 0.24 (r 0.99 with the old numbers).
   - Minimal fallback: split every running event 60/40 and give pickoffs 95/5 to the pitcher.
2. **WP+PB, per pitch with runners on.**
   - Same form: the pitcher takes b_p + 0.83·u and the catcher b_c + 0.17·u.
   - The scorer's label is not used. The check is 4e-16.
   - Catcher credit moves by an SD of 0.96 runs a season.
3. **Runner threat, per PA that starts with him on first and second open.**
   - The runner takes 0.055 × (his threat) runs from that PA's batter. This is batter → runner on the same play, so the team total is unchanged.
   - Threat is centered, so slow runners give credit back.
   - 2025 range: +1.45 (Chandler Simpson) to −0.94 (Yandy Díaz).

### Variants tried (for multiple comparisons)

About 60 tested quantities:

- **Steals:** 4 outcomes × 3 eras, plus a 6-factor variant (2 outcomes × 2 eras), and 5 credit rules.
- **WP+PB:** 4 outcomes × 2 eras, and 3 rules.
- **Magnet:**
  - 4 batter outcomes;
  - 1 throw-draw slope;
  - 4 hole-maker slopes;
  - each of the above × 2 eras × 2 table definitions, one of them discarded as biased;
  - 6 robustness slopes.
- **DP:** 4 periods.

Headline intervals are 95% and not corrected for multiplicity. The headline results that replicate in the held-out era (shares, the threat slope, the WP+PB rule gain) would survive a Bonferroni-style correction. The 2023-25 success share (n = 10.9k attempts) would not.

## Threats

- **Linear probability model.** I used a linear model, not a logistic one, for rare events (WP+PB ≈ 0.6% per pitch, pickoffs 0.5%). The effects are additive in rates. A logistic model could shift shares a little where rates are extreme.
- **Variance components are estimated on regulars.** Players with at least the minimum chances in both halves are used, and regulars may differ from part-timers. The weak prior (λ = 20) biases τ² down by under 5% for the players used.
- **Team policy is partly confounded with the catcher on deterrence** (mover drop 0.54 → 0.32). It is small in runs. Modelling it leaves a coach bucket that belongs to no player, which the lead must place.
- **Scorer drift.** `*` and pickoff-throw marks change with scorers and eras. WP/PB labels are themselves scorer calls; I only use them in the label rule.
- **Selection in batter-outcome tables** (found and fixed once). The remaining selection: PAs ending with no batter outcome (third out on the bases, about 0.9%) are dropped.
- **Threat versus batter-order confounding.** Batter fixed effects remove who bats. What remains could include pitchers pitching differently out of the stretch for reasons tied to the runner's speed. That is still a runner-caused effect, so crediting the runner is consistent.
- **The roster-change test for steals has little power.** Team running-game runs are small and noisy, so "inconclusive" there is not "50/50 is right". The within-pitcher slopes are the stronger evidence that the split is real.
- **Double counting.** The runner keeps his SB/CS value, and the battery is charged the same run on the defense side. That is the standard two-sided ledger, not a double count. Deterrence is not added on top. The threat transfer moves batter credit only.
- **Not checked.** No yardstick of other WARs was used. No Statcast catcher leaderboards (pop time, blocking) were available in `$WARDATA/savant/` for sanity checks.

## Next

- **Savant pitch-level data (2021-25) for WP+PB.** Expected WP+PB from pitch location and type would separate the pitcher's balls in the dirt from the catcher's blocking per pitch. That would test whether the 83/17 share holds once location is known.
- **Pitcher time-to-plate and slide step** (not in Retrosheet) may explain the pitcher's 85-90% deterrence share. The pitch timer era (2023+) deserves its own fit once there are more seasons: the success share shifted toward catchers, 0.26 [0.00, 0.55].
- **Feed into WAR.** Plug rule M and the WP+PB model rule into the combined WAR. Then run the lab's roster-change harness on the full player value, rather than on battery sub-totals.
- **Fold the threat transfer into the owner's "extra bases created" runner ledger,** so no runner presence effect is counted twice. The other part, the runner's own advances, is already in the prior study's baserunning credit.
