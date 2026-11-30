# Value-discovery ideas ledger

Living ledger of the discovery program. Lab protocol and the owner's rules: `lab/COMMON.md`. Assignments: `lab/assignments/`. Each agent's write-up, code and result tables: `agents/<name>/`.

**Status:** proposed (not yet tested) / testing / supported / refuted / inconclusive / parked (out of evidence by the owner's ruling, or blocked on data).
**Checked by:** the agent that built and tested it, then after the slash the different agent that tried to break it. `none` means no adversarial check was run.
**Idea ids:** H = hidden contributions (`brain-hidden`), M = attribution machinery (`brain-machinery`), C = targets and tests (`brain-targets`), P = pitch-level (`brain-pitch`), I = beyond WAR (`brain-beyond`), N = round two (`brain-round2`), W = the WAR itself, U = unexplained-value leads.

## 1. The WAR and how it is graded

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| W0 | Half-season "other-half" test as the headline (prior study: ours beats both site designs by ~0.2 wins) | prior study | parked: removed from the evidence by the owner | Replicated in direction, not in size (clean-room: −0.11 and −0.34 against the report's −0.21 and −0.19). Only ~0.05 of the margin was attribution. Half-to-half correlation of a player's rate is 0.3. | replicate-core, audit-war / stint-audit, known-stories |
| W1 | Team totals cannot judge a split of credit between teammates | owner | supported | Every conserving split gives the same team total to 3e-14 wins. | full-season, war-v2 / adv-fullseason |
| W2 | Full-season, per-stint team accounting against neutral expected wins and actual wins, published site numbers competing | owner | supported as the team-level test | Ours 2.3 wins typical miss vs neutral expected wins, Baseball-Reference published 3.5, FanGraphs second-hand 3.3; nobody separates on actual wins (4.9 to 5.3). | full-season / adv-fullseason |
| W3 | Our lead on expected wins is real accounting, not shared arithmetic | lab | partly: about a third survives | Lead over Baseball-Reference 1.2 to 1.5 wins on the BaseRuns-type target, 0.4 to 0.55 on Pythagorean-on-real-runs, none on actual wins. | full-season, war-v2 / adv-fullseason |
| W4 | Every team sum counts only WAR earned with that team | owner | supported | 0 of 3.3M credit rows carry a wrong team; stint sums equal game-level rebuild to 1e-13 in 840/840 team-seasons. | stint-audit / adv-fullseason |
| W5 | Baseball-Reference's published numbers do not conserve | prior study | supported, dated | Fielding credited minus defence removed from pitchers: SD 4 runs per team to 2012, 17 runs from 2013. | audit-war, full-season / adv-fullseason |
| W6 | Baseball-Reference sets replacement by league | lab (new) | supported | AL teams +3.5 wins, NL −3 through 2012; partly justified by interleague records. | full-season / adv-fullseason |
| W7 | FanGraphs' design leaves ball-in-play runs with nobody | prior study | supported for the design replica only | 20 to 28 runs SD per team-season in replicas; not measurable in the real numbers. | replicate-core, full-season / none |
| W8 | Primary target: neutral BaseRuns+ (adds steals, double plays, errors, wild pitches back) | target-principles | supported with a caution | Layers it keeps repeat 45 to 61%; chosen after results were seen and favours ours, so grade on it AND on Pythagorean-on-real-runs AND on actual wins. | target-principles / adv-fullseason |
| W9 | WAR v2: seven switchable steps, all conserving | lab | supported vs v1 on all targets | v2 2.02 / 2.85 / 4.90 wins (BaseRuns+ / Pythag-on-runs / actual) vs v1 2.21 / 2.97 / 5.02. Largest conservation drift 6e-14 runs. | war-v2 / adv-warv2 |
| W10 | The prior study booked double plays twice | war-v2 (new) | supported | 5.1 runs SD per team-season of double booking, removed in v2. | war-v2 / adv-warv2 |
| W11 | Calibration: our totals over-spread teams | prior study | supported, half fixed | Slope of actual wins on our totals 0.89 (v1), 0.91 (v2); calibrated (0.99) before 2015 with no fitted scale. | win-curve, full-season, war-v2 / adv-wincurve |
| W12 | Replacement wins handed out per plate appearance inflate good teams | win-curve, full-season | supported | Per-team-game share: miss vs expected −0.37 wins, slope 0.891 → 0.922. Player-level cost: deep starters lose some replacement credit. | win-curve, full-season, war-v2 / adv-wincurve |
| W13 | Half-inning baseline (good teams pitch more half innings than they bat) | M12 | supported as a ~5% scale with a structural reason | Explains the fitted 0.93 scale before 2015; does not fix 2015+. | win-curve / adv-wincurve |
| W14 | Wins per run fell after 2015 (drift) | win-curve | supported; cause half explained | Real wins per Pythagorean win 1.00 → 0.93, −0.005 a year. Lumpier scoring −0.035 (a quarter of it has a mechanism), pairing of runs scored and allowed −0.03, extra-inning runner −0.016. | win-curve, r2-drift / adv-wincurve, adv-context |
| W15 | Stratified expected wins ("a team is five teams") explains the drift (N5) | brain-round2 | refuted | Changes the drift by +0.004. | r2-drift / adv-context |
| W16 | A results-free season "shape factor" on runs per win | r2-drift | inconclusive (designed after seeing the drift) | Held-out slope 0.890 → 0.927; a hypothesis to confirm on 2026. | r2-drift / adv-context |
| W17 | Component and directional park factors (I7) | brain-beyond | refuted | All detail together adds +2 to +4 per mille over one well-built run factor. | context-v2 / adv-context |
| W18 | Prior park check was partly circular (player's own games in the factor) | context-v2 (new) | supported | Explained share 102 → 80 per mille with own games left out. | context-v2 / adv-context |
| W19 | Opponent-by-opponent schedule (the pitchers a hitter actually faced) | prior caveat, H12, N6 | refuted as an improvement | Apparent gain was a same-game leak; under 1 run a season either way. | context-v2 / adv-context |
| W20 | Rest and travel as a context (I12) | brain-beyond | refuted | Nothing replicates once home field is controlled. | context-v2 / adv-context |
| W21 | Platoon exposure as a context | context-v2 | refuted (it is the player's value) | 94% is his handedness. | context-v2 / none |
| W22 | Umpire as a context like a park (H14, I6, P15, M4) | brain-hidden et al. | supported as real; negligible as a WAR term | Zone trait repeats 0.60 year to year; a player's umpire schedule is 0.1 to 0.4 runs a season. | umpire, zone-model / adv-count, adv-pitchlevel |
| W23 | Second look: a starter facing the same club again that season (N1, N2) | brain-round2 | see report section 6 | Probe +0.16 runs per 25 batters. | r2-familiarity / adv-battery |
| W24 | Position players pitching as a context (N4) | brain-round2 | see report section 6 | 720 batters faced in 2025, about 100 runs of hitter credit. | r2-familiarity / adv-battery |

## 2. Who gets the credit (splits between teammates)

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| A1 | Prior rule left a pitcher's own fielders' plays on him (team-average refund) | play-validate-bip (new) | supported | Every pitcher on a team got the same deduction per ball in play (to 1e-17); a starter kept 6.7 of 7.3 runs of the fielder play behind him. | play-validate-bip / adv-bip |
| A2 | Statcast-era rule: pitcher gets the contact he allowed, fielders get plays against difficulty (H15, P12, M2) | brain-hidden, brain-pitch | supported, park-adjust first | Pitcher credit vs contact allowed r 0.84 → 0.92; fielders 0.28 → 0.73 runs per run of Statcast OAA. Fielder play carries 11 runs SD of park per team. | play-validate-bip, war-v2 / adv-bip, adv-follow |
| A3 | One global fielder share φ = 0.465 is right | prior study | refuted as a per-play rule | Against team OAA the as-coded rule needs φ ≈ 0.97; 0.5 is a balance between two contaminations. | follow-value, play-validate-bip / adv-bip, adv-follow |
| A4 | "64% of the pot is fielder play" | play-validate-bip | weakened | The share moves with model resolution (0.95 to 0.70) and equals what chance alone gives (0.67). | play-validate-bip / adv-bip |
| A5 | Ball-in-play share by batted-ball type (M5) | brain-machinery | inconclusive, not adopted | Shares differ by type but misallocation does not improve. | play-validate-bip, follow-value / adv-bip |
| A6 | Prior location-free fielder rating matches who had the play | prior study | refuted | Same responsible fielder on 55% of balls that fell; 0.28 runs per run of OAA. | play-validate-bip / adv-bip |
| A7 | Runner's share of advancement beyond the usual = 1.0 (prior) or 0 | prior study | both refuted | Runner credit at 1.0 correlates 0.21 with his hitters' ball quality; at 0 the batter's credit correlates 0.19 with his runners' speed. | play-validate-run, follow-value / adv-run, adv-follow |
| A8 | Runner's share: 0.45 (physical) vs 0.75 (portability) | lab | reconciled: 0.85, range 0.70 to 0.95; per-play rule where Statcast exists | The 0.45 optimum appears even with zero true credit (it tracks where luck falls). | play-validate-run, follow-value, lineup-card / adv-follow, adv-run, adv-lineup |
| A9 | Double plays avoided belong to the batter, not the runner on first (H10) | brain-hidden | supported | 99.6% of the speed effect is the batter's; credit follows his sprint speed r 0.43 (0.00 on the runner). | play-validate-run, battery-running, war-v2 / adv-run |
| A10 | Forced errors belong to the batter-runner or runner (owner; H8, H9, I15) | owner | supported, small | Reach on error 2.5% of grounders at 29+ ft/s vs 1.8% below 26; about 0.4 runs a season for the fastest; credit that follows the player travels (ratio 1.04). | owner-xbases, play-validate-run, follow-value / adv-xbases, adv-run |
| A11 | Steals: pitcher vs catcher 50/50 | prior study | unsettled, range stated | Catcher share 0.35 to 0.40 per play (three agents), up to 0.75 by a player-season criterion. See report. | follow-value, play-validate-run, battery-running / adv-run, adv-battery |
| A12 | Pickoffs are the pitcher's | follow-value | supported | Catcher share about 0.1. | follow-value / none |
| A13 | Wild pitches and passed balls: the scorer's label hides the catcher's skill (H7, P14) | brain-hidden, brain-pitch | supported in direction, size open | Scorer gives catchers a quarter of their measured blocking; data split predicts next-season team totals better (Δr +0.05); catcher credit vs Savant blocking 0.32 → 0.60 in v2. | battery-running, play-validate-run, war-v2 / adv-run, adv-battery |
| A14 | Catcher framing as a conserving move from pitcher to catcher (P2) | brain-pitch | supported | SD 5 to 7 runs a season; year to year r 0.64; movers keep it (0.65 to 0.68, n 12 to 13). | zone-model, swing-decisions / adv-pitchlevel |
| A15 | Catcher's share of the count battle (M3, C13) | brain-machinery | weakened: real, size uncertain, overlaps framing | ±6 to 10 runs claimed; movers 0.12 to 0.43 on independent re-estimate; 20% is framing, 72% is where taken pitches were thrown. | count-ledger / adv-count, r2-drift |
| A16 | Outfield arms: kills, and holds once speed and ball are removed (H4, M6) | brain-hidden | supported, noisy | r 0.23 to 0.25 with measured arm strength; raw hold credit fails (0.07). | play-validate-run / adv-run |
| A17 | Deterrence: stopping steal attempts (H3, M16, P9) | brain-hidden | supported as a trait, refuted as value | Pitchers own 85 to 90% of attempts; an attempt is near break-even, so 0.1 to 0.2 runs a season. | battery-running / adv-battery |
| A18 | Baserunning credit belongs to the runner, not the batter | prior study, lineup-card | supported in direction; the 1.10 vs 0.42 contrast overturned | Disputed piece alone: runner 0.98 (0.29, 1.69), batter 0.75 (0.18, 1.30). | lineup-card / adv-lineup |
| A19 | Count battle + contact credit against an all-counts average double counts (N13) | brain-round2 | supported (a trap to avoid) | Pays the battle twice on every ball in play: 1.8 runs SD per pitcher. | r2-drift / adv-context |

## 3. Tests of attribution

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| T1 | Play-level validation against independent physical records (owner) | owner | supported as the headline attribution test | No stability assumption; results in section 2. | play-validate-bip, play-validate-run, war-v2 / adv-bip, adv-run, adv-warv2 |
| T2 | Roster-change test across seasons (M11, C10) | owner, brain-machinery | supporting evidence only | Credit earned elsewhere transfers at the stayer slope (1.16 vs 1.03); team-smear control loses; too blunt to rank splits; favours stable components by construction. | roster-change / adv-roster |
| T3 | Trade-deadline ledger admitting published rWAR (C11) | brain-targets | supporting; cannot rank systems | Slope 0.8 to 0.9, R² 0.04 to 0.06; smear control fails clearly; the "third is trend" placebo reading overturned. | deadline-ledger / adv-roster |
| T4 | Lineup-card regression, who played today (C8) | brain-targets | supporting; weakened | Slope 1.10, placebo 0.00, but 63% of the fit is playing time and "X is his own" really means "X repeats". | lineup-card / adv-lineup |
| T5 | Ridge "who played" player estimator (M7, M19) | brain-machinery | refuted | Split-half r 0.01 to 0.04 for hitters and fielders. | lineup-card / adv-lineup |
| T6 | Teammate-invariance slopes (C9) | brain-targets | supported as a diagnostic, not a share estimator | The zero-slope share balances two contaminations. | follow-value / adv-follow |
| T7 | "FanGraphs-design credit travels better" | roster-change | overturned: it is stability bias | A synthetic league where our split is right by construction gives the same result (+0.68 vs +0.89 real). | roster-change / adv-roster |
| T8 | Blocked splits, placebo ladder, headroom score (C1, C5, C6, C7, C17) | brain-targets | parked | Stopped when the owner removed half-season tests. | test-blocked (stopped) / none |
| T9 | Shapley split of the batter-pitcher interaction (M8) | brain-machinery | refuted as worth building | Interaction 0.005 to 0.010 ± 0.005 runs per PA. | brain-machinery probe / none |
| T10 | Synthetic league with planted truth (C14) | brain-targets | supported as a tool | Used to expose T7. | adv-roster / none |

## 4. New stats that survived (fan-facing)

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| S1 | Extra bases created while on base, XBC+ (owner; I14) | owner | supported as a stat; only the runner's own movement is his | Year to year 0.58, sprint speed r 0.47; own advancement and steals follow movers (0.38, 0.58); teammates' bases while he is on do not repeat (0.05). | owner-xbases / adv-xbases |
| S2 | The PCA effect: defences give more away with a fast runner on | owner | supported at league level, small; 60% is steal exposure | +0.42 gifts per 100 PA per ft/s (replicated 0.417); 0.22 with no steal attempt in the PA; 1.5 to 2 runs a season at the top. | owner-xbases / adv-xbases |
| S3 | Pitches Drained (H5, P16) | brain-hidden | supported as a stat; refuted as a WAR term | Reliability 0.82, follows movers 0.77; value 0.2 to 0.3 runs a season, under 1.5 at the most generous. | pitch-drain, count-ledger / adv-drain |
| S4 | Bullpen saved by starters who go deep (mirror of S3) | owner charter | mechanism supported, value small | Best starter-season +0.9 runs. | pitch-drain / adv-drain |
| S5 | Count battle vs last pitch (M1, P1, I20) | brain-machinery | supported as a ledger; "new" claim weakened | Battle repeats 0.73 and travels 0.76; 68 to 72% of it is strikeouts, walks and first-pitch swings. | count-ledger / adv-count |
| S6 | Runs from the eye vs runs from the bat (P3) | brain-pitch | supported | Five-way per-pitch identity exact; eye runs reliability 0.75 to 0.78, 2024→2025 r 0.82 to 0.83; correlates −0.85 with chase rate. | swing-decisions / adv-follow |
| S7 | Contact physics: whose exit velocity is it (P11) | brain-pitch | supported | Bat speed 64%, squared-up contact 36%, pitch speed ~0%. | swing-decisions / none |
| S8 | Catcher framing with pitcher and umpire taken out (P2) | brain-pitch | supported | See A14; a catcher-only number has 3 to 20% from his pitchers. | zone-model / adv-pitchlevel |
| S9 | Umpire fingerprint card (I6) | brain-beyond | supported | Zone width reliability 0.63 half, 0.78 full season; Savant and Retrosheet views agree r 0.80. | umpire, zone-model / adv-count, adv-pitchlevel |
| S10 | Record ladder: actual → Pythagorean → BaseRuns → neutral (I1) | brain-beyond | supported | Steps SD 4.0, 3.3, 1.3 wins; first step is luck (r 0.02); defence side of the second is partly unexplained skill. | record-ladder, target-principles / adv-lineup |
| S11 | Single-game credit ledger (I2) | brain-beyond | supported (context-ful, not WAR) | Winners sum to +0.5, losers −0.5 in 2,425 of 2,430 games of 2025. | game-ledger / adv-pitchlevel |
| S12 | Pivotal play and regret play (I3) | brain-beyond | supported at play level | Median game's biggest swing 0.19 wins. | game-ledger / adv-pitchlevel |
| S13 | Manager habit rates (I4) and third-time-through habit (P8) | brain-beyond, brain-pitch | partly supported | Opportunity rates repeat 0.50 to 0.70; per-decision grades mostly measure the roster; intentional walks cost 0.13 to 0.20 runs each. | game-ledger / adv-pitchlevel |
| S14 | Bullpen leverage alignment (I5) | brain-beyond | supported as a stat | Reliability 0.81; +0.4 wins on average; weak link to the luck gap. | game-ledger / none |
| S15 | Honest streak meter (I16) | brain-beyond | supported (as an honest null) | Streaks match a coin-flip null; no repeatable excess (r −0.02). | record-ladder / adv-lineup |
| S16 | Runner as magnet: batters strike out less behind high-threat runners (H1) | brain-hidden | supported, small | +0.7 to 0.8 runs a season to the batters behind a +2 SD runner. | battery-running / adv-battery |
| S17 | Pitchers throw more fastballs with a fast runner on first (H13) | brain-hidden | supported; batter does not gain | +2.7 fastballs per 100 (replicated 2.67), about 4 SD by permutation. | deception / adv-pitchlevel |
| S18 | Catcher pull on fastball share (P7) | brain-pitch | supported as a trait; no result effect | r 0.35 to 0.43; results r ≈ 0. | deception / adv-pitchlevel |
| S19 | Known-stories panel (owner's cases) | owner | supported | Arrieta 2015: 2.3-win miss from a carried first-half rate; Ramirez 2008: +3.0; Sabathia 2008: +1.5. | known-stories, -2, -3 / adv-wincurve |

## 5. Refuted or dead

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| X1 | Clutch and timing in WAR | prior study | refuted (prior) | Split-half r −0.01 / 0.01; team "hitting with runners on" repeats 0 to 23%. | prior, target-principles / adv-fullseason |
| X2 | Cross-game pitch-drain credit as material value | owner charter | refuted as material | See S3. | pitch-drain / adv-drain |
| X3 | Bullpen hangover (H6) | brain-hidden | real mechanism, no measurable team cost | +0.0008 runs per bullpen pitch over three days (−0.0005, +0.0019); relievers lose 0.14 mph back-to-back. | pitch-drain, brain-round2 / adv-drain |
| X4 | Wasted runs in blowouts as a team trait (I13) | brain-beyond | refuted (luck) | Odd/even r 0.02, year to year 0.04. | win-curve, record-ladder / adv-wincurve |
| X5 | Unpredictable pitchers beat their stuff (P6) | brain-pitch | refuted | Trait repeats 0.85 but predicts results r 0.02; surprising pitches do slightly worse. | deception / adv-pitchlevel |
| X6 | Tunnelling predicts whiffs (P5) | brain-pitch | inconclusive, leaning refuted | Trait repeats 0.61, predicts whiffs r 0.06. | deception / adv-pitchlevel |
| X7 | Hole maker: held runner opens the right side (H2) | brain-hidden | refuted | No left-handed-batter asymmetry under controls. | battery-running / adv-battery |
| X8 | Double-play breaker: runner on first spoils the pivot (H10) | brain-hidden | refuted | Runner reliability 0.15; the batter's speed is what matters. | battery-running, play-validate-run / adv-run |
| X9 | Teammates' bad-defence bases while he is on belong to the runner | owner's literal stat | refuted for teammates' bases; underpowered for his own | Year to year −0.02 to 0.01. A true effect would show a mover slope of only ~0.04. | owner-xbases / adv-xbases |
| X10 | Eye runs forecast the rest of the season better than total batting | swing-decisions | refuted | R² 0.07 either way. | swing-decisions / none |
| X11 | Starter tires per extra pitch at the same batter number (part of P8) | brain-pitch | refuted | −0.00045 runs per PA per pitch (−0.0009, +0.0001). | pitch-drain / adv-drain |
| X12 | The long sit (N7); defender's shadow on pitch selection (N9) | brain-round2 | refuted at probe level | Clean nulls. | brain-round2 / none |
| X13 | First-pitch strategy (P18), two-strike survival (H17, P17) as value | brain-pitch, brain-hidden | repeatable styles, under a run a season | | count-ledger / adv-count |
| X14 | Throwing over deters runners (P9) | brain-pitch | refuted | Throw-overs do not deter. | battery-running / none |

## 6. Unexplained value: leads

Filled from `agents/residual-team`, `agents/residual-player`, `agents/outliers` and their adversarial check. See REPORT.md section 8 for the ranked table.

## 7. Proposed and not yet tested

H11 situational lift (batter avoids grounders when a double play is on) · H16 catcher pitch-sequence effects on strikeouts and walks (partly touched by A15) · H18 availability and flexibility ledger · M9 inning Shapley · M10 stretch tax · M14 Aumann–Shapley additivity audit · M15 replacement level from actual stand-ins · M17 deployment-neutral baselines · M18 shift-ban experiment · C2 one opponent model · C3 neutral-season simulator · C4 inning-replay expected wins · C12 DH-day fielding test · C15 luck budget · C16 lockbox · P4 command (miss distance from target) · P10 runner-going pitch tax · P13 positioning as its own bucket (alignment flags only; no fielder start positions in public data) · I8 shift-ban tax · I9 pitch-clock footprint (Savant's timestamp field is empty) · I10 run-chain length · I11 comeback excess · I17 player signature · I18 clip explainer · I19 drama index (built, ranking rule unsettled) · N3 information from teammates' plate appearances (probe underpowered) · N8 velocity as a fatigue meter · N11 partnerships · N12 timing disruption · N14 attempt-neutral steal errors · N15 platoon neighbours and the three-batter minimum · N16 portable and situational credit side by side.
