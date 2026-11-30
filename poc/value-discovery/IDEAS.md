# Value-discovery ideas ledger

Living ledger of the discovery program. Lab protocol and the owner's rules: `lab/COMMON.md`. Assignments: `lab/assignments/`. Each agent's write-up, code and result tables: `agents/<name>/`.

**Status:** proposed (not yet tested) / testing / supported / refuted / inconclusive / parked (out of evidence by the owner's ruling, or blocked on data).
**Checked by:** the agent that built and tested it, then after the slash the different agent that tried to break it. `none` means no adversarial check was run.
**Idea ids:** H = hidden contributions (`brain-hidden`), M = attribution machinery (`brain-machinery`), C = targets and tests (`brain-targets`), P = pitch-level (`brain-pitch`), I = beyond WAR (`brain-beyond`), N = round two (`brain-round2`), W = the WAR itself, U = unexplained-value leads, R3A / K / FP / R / social = round three (`r3-analogies`, `r3-contrarian`, `r3-first-principles`, `r3-residuals`, `r3-physical`, `r3-social`), MG = managers, B = breakouts, KC = strikeouts against contact, ABS = ball-strike challenges, E = era check.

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
| W23 | Second look: a starter facing the same club again that season (N1, N2) | brain-round2 | supported as real; refuted as a WAR term | +0.0029 runs per batter (0.0013, 0.0045) fit, +0.0016 (−0.0007, +0.0038) held out; it is the hitters' own earlier looks, not the club's. 0.3 runs SD per starter-season; the balanced schedule (2023) halved it. | r2-familiarity / none (adv-battery finished before it landed) |
| W24 | Position players pitching as a context (N4) | brain-round2 | supported | +0.12 runs per PA for hitters (0.095, 0.136); 100 runs in 2025. A per-season baseline improves per-stint totals against actual wins (5.009 → 4.976). | r2-familiarity / none |
| W25 | WAR v2.1: defensive mirror plus four share corrections | lab | supported on real-runs and actual-wins targets; not on the event target | 2.20 / 2.72 / 4.82 (BaseRuns+ / Pythag-on-runs / actual); N0 −0.13 (−0.24, −0.02) against v2; tie with Baseball-Reference published on actual wins. The N0 gain is near-arithmetic; the mirror does not repeat odd/even after park (r −0.01). | war-v21 / adv-warv21 |
| W26 | Top-tenth over-credit is WAR in general | by-quality | supported | v2 −2.0 / −3.4 wins (fit / held out), Baseball-Reference −2.5 / −1.1, FanGraphs −1.4 / −1.4. Decided-game runs 46%, wins-per-run drift 48%. Pythagorean wins on real runs show it too after 2015 (−2.5). | by-quality / adv-residual |
| W27 | Team-game win curve ("a win counts once") | r3-first-principles, r3-contrarian K4 | supported as team-level description; not a player credit; owner to rule | Removes 24% of actual-minus-Pythagorean held out; actual-wins miss 4.90 → 4.17; both neutral targets worse by +0.7; player split depends on teammates. | r3-test-shape / adv-r3tests |
| W28 | Decided-game plays carry no wins | r3-first-principles FP5 | owner to rule | Actual wins −0.22 (−0.40, −0.03); N0 +0.53, N2x +0.44. | r3-test-shape / adv-r3tests |
| W29 | Starter quality curvature (support-neutral diminishing returns) | r3-first-principles FP1 | supported as re-pricing; owner to rule | SD 0.14 wins, year to year 0.45; held out actual −0.08, N0 −0.06, N2x −0.16. | r3-test-shape / adv-r3tests |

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
| A8 | Runner's share: 0.45 (physical) vs 0.75 (portability) | lab | reconciled: 0.85, range 0.70 to 0.95; per-play rule where Statcast exists (adopted in v2.1, see A25) | The 0.45 optimum appears even with zero true credit (it tracks where luck falls). | play-validate-run, follow-value, lineup-card / adv-follow, adv-run, adv-lineup |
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
| A20 | Defensive mirror: the defence is charged for the double plays and extra bases the offence is credited for | residual-team, outliers (found independently) | supported as bookkeeping; assignment to named fielders supported for outfield arms only | 11.3 runs SD per team-season; identity holds in 132,972 game-sides to 9e-16; outfield piece against arm strength r 0.34 (0.25, 0.43); double-play piece against OAA r 0.10. | war-v21 / adv-residual, adv-warv21 |
| A21 | Intentional walks: the hitter is paid for the next hitter's weakness, the pitcher charged for the manager's order | r3-social, r3-analogies R3A-6 | supported | Credit 0.17 to 0.19 runs per walk; the hitter's own bat there 0.02; gift up to 4.8 runs a season. 2022 universal DH: slot 8 lost 1.3 ordered walks per 100 PA (−1.7, −1.0). Who receives the gift (manager line or context) is the owner's call. | r3-test-choices / adv-r3tests |
| A22 | Run table blind to the on-deck hitter leaves unearned credit (R3A-6) | r3-analogies | refuted as a misbooking | Gap −0.10 runs with the pitcher's slot next, of which −0.11 is already charged on the weak hitter's own PA. | r3-test-choices / adv-r3tests |
| A23 | Infield in: batter credited, runner debited for the defence's choice | r3-social | supported, negligible | Hit rate +7.6 points, runner scores −22 points; nobody moves more than 0.8 runs a season. | r3-test-choices / adv-r3tests |
| A24 | Workload-based positional adjustment (K5) | r3-contrarian | refuted | 0.1 to 0.44 runs SD; the workload follows the team (r 0.56 stayers, 0.03 movers). | r3-test-fit / adv-r3tests |
| A25 | Runner share adopted in v2.1: 0.85, per-play rule in Statcast seasons | lab | supported | Runner credit against own sprint speed 0.432 → 0.481 (+0.049; +0.040, +0.059). | war-v21 / adv-warv21 |
| A26 | Wild pitches 0.85 to the pitcher (v2.1) | war-v21 | weakened: a regression for the catcher | Removes pitcher difficulty from the catcher (0.51 → 0.17) but also his own blocking (0.60 → 0.17); share closest to his blocking 0.55 (0.49, 0.61). Open between 0.15 and 0.55. | war-v21 / adv-warv21 |
| A27 | Fielding is light in v2.2; pitching matters less than fielding (owner, 30 November) | owner | first part supported; second refuted overall, near tie on balls in play | v2.2 (Retrosheet rule, φ 0.465 everywhere) gives fielders 0.32 (0.29, 0.36) runs per measured run, and pitchers keep 0.55 of the fielder play behind them, which follows no pitcher (r 0.01). The Statcast rule, now 2023-25, takes regulars' SD 4.7 → 7.9 runs (Savant slope 0.30 → 0.72). Movers favour φ 0.85-0.9 (+0.07, −0.02 to +0.16). Team repeatable SD 2023-25: strikeouts-walks-homers 47 runs, contact 14, fielding 22.5. Pitching − fielding +31 (+16, +45); fielding − contact +8 (0, +16), park-sensitive. Team fielding repeats only at home (lead). | field-vs-pitch / none (own different-code adversary) |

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
| T8 | Blocked splits, placebo ladder, headroom score (C1, C5, C6, C7, C17) | brain-targets | parked for good | Stopped when the owner removed half-season tests; left unfinished on purpose (REPORT section 18). | test-blocked (stopped) / none |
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
| S19 | Known-stories panel (owner's cases) | owner | supported | Arrieta 2015: 2.3-win miss from a carried first-half rate; Ramirez 2008: +3.0; Sabathia 2008: +1.5. Crow-Armstrong 2026 (+10 runs, −17 to +35) and Raleigh 2026 (+16.5 runs, +0.4 to +32.9) are batting-only approximations at the edge of noise. | known-stories, -2, -3 / adv-wincurve (2026 cases unchecked) |
| S20 | Intentional-walk gift | r3-social | supported | See A21. Judge 2025: 4.6 of 8.3 runs. | r3-test-choices / adv-r3tests |
| S21 | "What changed for him": velocity, pitch mix, pulled-air rate, launch-angle tightness, bat speed | breakouts | supported as description; adds nothing beyond strikeouts, walks and contact quality | Velocity +4.9 runs per 180 IP per 0.84 mph held out (2.0, 8.2). | breakouts / adv-manager |
| S22 | Early signal: velocity up or a new pitch by 31 May | breakouts | supported (pooled, not held out) | +5.4 (2.3, 7.9) and +3.6 (0.8, 6.4) runs per 180 IP beyond early results. | breakouts / adv-manager |
| S23 | Backed gains (a gain that came with better contact quality lasts) | breakouts | weakened | 72% kept against 33% (difference 0.39; 0.02, 0.81); borderline under other reasonable cuts. | breakouts / adv-manager |
| S24 | Home-field fingerprint (R3) | r3-residuals | supported as a stat; not a residual source | True SD 0.95 wins per 81 home games; franchise-persistent; tracks the park factor (r −0.65). | r3-test-fit / adv-r3tests |
| S25 | Respect: pitchers throw harder to better hitters | r3-social | probe only | +0.19 to +0.20 mph per +.100 wOBA; hitter trait odd/even r 0.55 to 0.59; under 1 run. | r3-social probe / none |
| S26 | Batter-specific called zone (K7) | r3-contrarian | probe only; probably the zone-height artefact zone-model found | Odd/even 0.31 to 0.47; tied to height (r −0.36); about 1 run SD. | r3-contrarian probe / none |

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
| X15 | Holding runners buys double plays | r3-social | refuted on held-out seasons | −0.141 (−0.232, −0.032) fit; −0.025 (−0.167, +0.100) held out; 0.13 runs SD at face value. | r3-test-choices / adv-r3tests |
| X16 | Third-base coach line (R8) | r3-social, r3-residuals | inconclusive, leaning refuted | Send rates follow the runner (83%); club effect at most 1.7 runs; follows the coach r 0.11 (−0.08, 0.31). | r3-test-choices / adv-r3tests |
| X17 | Semi-intentional walks (pitched around ahead of a weak bat) | r3-social | refuted | −0.001 per PA (−0.004, +0.002). | r3-test-choices / adv-r3tests |
| X18 | Lineup protection (zone rate by on-deck hitter) | r3-analogies, r3-social | refuted at probe level, twice | +0.0005 per +.100 wOBA (−0.004, +0.005). | probes; residual-player P-R4 / none |
| X19 | Defence-staff fit (K2) | r3-contrarian | refuted as material | Product term +0.003 (−0.010, +0.014) log-odds; 0.15 runs SD per team-season (upper 0.8). | r3-test-fit / adv-r3tests |
| X20 | Lineup complementarity (K1) and run-scoring synergy | r3-contrarian | refuted | Real runs beyond linear weights against on-base × power: −0.6 (−2.2, +1.3) fit, +0.2 (−2.2, +3.2) held out. | r3-test-fit, residual-team / adv-r3tests |
| X21 | Game shape as a player's value: starters, hitters, bullpens (FP1, FP2) | r3-first-principles | refuted as material | SD 0.06 to 0.14 wins; odd/even r −0.02 to 0.07. | r3-test-shape / adv-r3tests |
| X22 | Coasting with a big lead (FP5) | r3-first-principles | real, tiny; refuted as "easing off" | −0.005 runs per PA; bat speed +0.24 mph and exit velocity +0.73 mph when up 6+. | r3-test-shape / adv-r3tests |
| X23 | Event exchange rates (FP3) | r3-first-principles | refuted as material | Home run 10.81, walk 11.13 runs per win; hitter premium SD 0.30 runs. | r3-test-shape / adv-r3tests |
| X24 | Franchise residual is the park, the weather, the home field or the coaches (R1, R2, R3, R5, R6) | r3-residuals | refuted (weak power for park) | Each removes about 0% of the franchise piece; no interval above about 35%. | r3-test-fit / adv-r3tests |
| X25 | Home-scorer bias (K8), error contagion (K9), retaliation, sign relay from second | r3-contrarian, r3-social | refuted at probe level | Clean nulls. | probes / none |
| X26 | Weather as a hitter context (K14, R3A) | r3-contrarian, r3-analogies | real, immaterial | 0.03 runs per game per °F; 0.26 to 0.5 runs SD per hitter-season. | probes, r3-test-fit / none |
| X27 | Pinch hitters face better pitchers (K10) | r3-contrarian | real, immaterial | 0.011 runs per PA; at most about 1 run a season. | probe / none |
| X28 | Bullpen deployment explains 8 to 10% of the actual-wins gap | by-quality | overturned (circular) | 1 to 2% once the reliever's rate excludes the plays being weighted; residual-team's four-term version 6.1% (3.1, 9.0). | by-quality, residual-team / adv-residual |
| X29 | Late-season easing; deadline buyers beat their credit | by-quality | refuted (selection) | Contenders +4.0 before 1 August, +1.0 (−0.2, +2.2) after. | by-quality / adv-residual |

## 6. Unexplained value: leads

Ranked by how much repeatable residual each moves, held out (fit 1998-2014, scored 2015-2025). Gap A = actual wins minus credited (SD 4.8 wins). Gap E = neutral expected wins minus credited (SD 2.1).

| ID | Lead | Residual | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| U1 | Game-sampling noise | A | supported: luck | 85 to 87% of the miss; one-run record explains 45% of the same season and predicts other games at r 0.02. Top 12 over-performers +12.4 → −0.3 next season. | residual-team, outliers / adv-residual |
| U2 | Yardstick prices events by BaseRuns, WAR by linear weights | E | supported: target arithmetic | Held-out R² 0.41 (0.32, 0.49); adversary 0.47. | outliers / adv-residual |
| U3 | Runner advancement credited by WAR, unseen by the event target | E | supported: target blind spot | Coefficient −0.98; R² 0.59 → 0.76. | outliers / adv-residual |
| U4 | Defensive mirror | E, N0, A | supported: new credit, adopted (A20) | 9 to 15% of the real-runs residual. | residual-team, outliers / adv-residual, adv-warv21 |
| U5 | Runs to wins: one win per game, wins-per-run drift | over-spread | supported; team-level only (W26, W27) | See W14, W26, W27. | by-quality, r3-test-shape / adv-residual, adv-r3tests |
| U6 | Schedule term removes 60% of schedule strength | E | supported (accounting, not yet fixed) | Coefficient 1.02; +0.07 R². | outliers / none |
| U7 | Context that stays behind on a move (role 22%, staff 18%, park 17%) | player | supported | 55% (32, 90) of pitchers' mover gap; hitters 19%. | residual-player / adv-residual |
| U8 | Pitchers' strikeout, walk, homer last-pitch value | player | open | 71% (42, 96) of its mover gap unexplained; suspect: framing on two-strike and three-ball takes. | residual-player / none |
| U9 | Franchise remainder | E | open, unnamed | 0.28 wins SD; year to year 0.22. Staff style (double plays and steals allowed) removes 43% (16, 94), found after the fact, weak held out. | outliers, r3-test-fit / adv-r3tests |
| U10 | Fielders' credit carries a stable part OAA does not share | player | open | Year to year 0.37; not shared by teammates: positioning or a model difference. | residual-player / none |
| U11 | Hitters hit better with the pitcher on deck (pre-2022) | player | new lead, historical | +0.012 runs per PA when pitched to (0.007, 0.018). | r3-test-choices / adv-r3tests |

## 7. Managers and breakouts

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| MG1 | The same managers show up in the gaps (owner) | owner | not shown; the null is weak | Manager SD 0.0 wins (0 to 1.0); mover r −0.05 (−0.32, +0.20), n 70. 80% power needs 1.3 wins; firing-after-bad-luck biases toward zero (dropping those seasons: r +0.19; −0.07, +0.42). | manager / adv-manager |
| MG2 | Four habits follow the manager | manager | supported | Intentional walks r 0.44, defensive subs 0.35, steal attempts 0.26, pinch-hitting 0.25. | manager / adv-manager |
| MG3 | Decision value is large | manager | refuted for the nine valued families | SD 0.12 wins per team-season, max 0.44; a floor, not a bound on managers. | manager / adv-manager |
| MG4 | Managers are fired after bad luck | manager | supported | Both luck steps −0.7 to −0.8 wins the season before a change (n 177). | manager / adv-manager |
| MG5 | Manager WAR | owner | not warranted on this evidence; a decision ledger is | See MG1 to MG3. | manager / adv-manager |
| B1 | Breakout mining: 40 gains and 10 declines against articles and pitch data (owner) | owner | supported as a method | 84 pages, 127 claims, 110 of 112 quotes verified; adversary re-resolved 14 of 14. | breakouts / adv-manager |
| B2 | Any process stat adds beyond strikeouts, walks, contact quality | breakouts | refuted (this design could not find a misassignment) | 1 of 51 partial slopes non-zero held out. | breakouts / adv-manager |
| B3 | Club or coaching effect on breakouts | breakouts | refuted | Split-half r 0.13 to 0.17; next season −0.17, −0.06. | breakouts / adv-manager |
| B4 | Stance and depth in the box; health | breakouts | untestable with the lab's data | Named for 7 of 20 hitter gains and 6 of 10 declines. | none |

## 8. Era check: does it hold in today's game?

Eras: 1998-2014, 2015-2022, 2023-2025 (universal DH from 2022; shift limits, pitch clock, bigger bases and pickoff limits from 2023; three-batter minimum and extra-inning runner from 2020). Agent `era-check`; adversarial check: `adv-era` (its corrections are folded in).

| ID | Finding | Era dependence | Current-era number | Verdict |
| --- | --- | --- | --- | --- |
| E1 | 8-hole intentional-walk gift (A21's slot effect) | pitchers batting | gone after 2022; was 0.83 runs a season per affected hitter, largest 2.44 | historical only |
| E2 | Intentional walks cluster ahead of the weakest bat | none in kind | 2022-25: +0.48 per 100 PA per −1 SD of the on-deck hitter (0.34, 0.62); adversary +0.39, and +0.29 (0.17, 0.43) with the batting slot controlled; per-hitter SD 0.04 runs | holds, smaller |
| E3 | On-deck hitter quality as unearned credit | pitchers batting for the big version | beyond the next hitter's own PA: +0.0007 runs per SD (−0.0014, +0.0028) | not a misbooking in any era |
| E4 | Intentional-walk volume and gift | automatic walk 2017 | 0.11 per team-game (was 0.25); gift 0.24 runs each; 4.1 runs per team-season (was 8.2) | weaker |
| E5 | PCA effect (S2) | 2023 rules | +0.39 gifts per 100 per ft/s (0.30, 0.48), was +0.34 | holds |
| E6 | Steal exposure inside it | 2023 rules | 4.0 attempts per 100 per ft/s, was 2.8 | stronger |
| E7 | Steal attempt value | 2023 rules | era-check's levels overturned (it folded strikeout double plays and pickoffs into the steal). Clean: break-even 0.72 → 0.74; net +0.023 → +0.040 runs per attempt (+0.004 → +0.024 if a pickoff-caught-stealing counts as a failure) | more profitable, never losing; deterrence still worth little |
| E8 | Double plays avoided by fast batters (A9) | shift limits | −4.71 per 100 per ft/s (−5.17, −4.30), was −4.25 | holds, slightly stronger |
| E9 | Forced errors (A10) | shift limits | 0.159 per 100 grounders per ft/s (0.110, 0.204); fewer errors overall | holds; about 0.3 runs at the top |
| E10 | Second look (W23) | balanced schedule 2023 | repeat starts 37% → 24%; exposure SD 0.28 → 0.16 runs | weaker |
| E11 | Position players pitching (W24) | 2023 restrictions | 712 batters faced in 2025, 100 hitter runs | holds |
| E12 | Pitch drain's batters-faced cost (S3) | shorter leashes | −0.181 per extra pitch (−0.191, −0.172), was −0.130; a steady 25-year trend with no 2023 step, so not the pitch clock | stronger; value still immaterial |
| E13 | One-batter-reliever habit (S13) | three-batter minimum 2020 | share of relief outings under 3 batters 0.07 to 0.08, was 0.13 to 0.17 | historical |
| E14 | Pickoffs are the pitcher's (A12) | pickoff limits | era-check's flat 0.62 per 100 counted errant throws; clean pickoffs rose 0.27 → 0.39 per 100 chances after 2023 | credit rule holds; the rate rose |
| E17 | Catcher's share of the steal (A11) | 2023 rules | catcher share of steal-success variance 0.45 → 0.30 (wide interval) | new; leaning "smaller today" |
| E15 | Runner share (A8), XBC+, fielder credit against difficulty after the shift limits (the most important gap), runner as magnet | 2023 rules | not re-estimated | could not check |
| E16 | Framing and the umpire zone | ABS challenges 2026 | see section 10 | changes in 2026 |

## 9. Strikeout hitters and contact hitters

Agent `k-contact`; adversarial check `adv-kcontact` (headline rebuilt from raw data: 0.0199 / 0.0197 / 0.0194; its corrections are folded in).

| ID | Idea | Status | Evidence |
| --- | --- | --- | --- |
| KC1 | "A strikeout is just another out" | refuted, by a small amount | A ball in play that is not a hit is worth 0.019 runs more than a strikeout, state-standardised: +0.0194 (0.0190, 0.0198) 1998-2014; +0.0194 2015-2022; +0.0191 (0.0184, 0.0199) 2023-2025. Ledger exact to 2e-9 runs. |
| KC2 | The gap is productive outs | refuted as the main reason | Advancement +0.021 is cancelled by double plays −0.019; what is left is reaching on an error or fielder's choice, +0.017. Against outs where the batter was retired the gap is 0.000 to 0.003 (adversary); it grew from 0.005 to 0.011 over the eras with fielder's choices kept, while errors fell from 1.9% to 1.3% of balls in play, so the flat total hides two opposite trends. The price v2 actually pays is the own-mix 0.014. |
| KC3 | It reverses in double-play states | supported | Man on first: strikeout better by 0.056 (0 out) and 0.025 (1 out); first and second, 1 out: 0.038 to 0.051. Man on third, 1 out: strikeout worse by 0.36 to 0.48. |
| KC4 | Extra pitches pay for the strikeout | refuted | 1.4 more pitches; +0.0003 runs (bound −0.003 to +0.004). |
| KC5 | v2 credits the two styles fairly on average | supported | Strikeout and other out are separate classes; sacrifice flies, errors reached and double plays are the batter's. Extreme quarters differ by about half a run per 600 PA (contact slightly under-credited). |
| KC6 | Out mix × state is a hitter skill ("makes contact when it matters") | weakened to "tiny": a small skill exists over careers | Per season SD 1.0 runs per 600 PA, odd/even r 0.01, movers 0.00; pooled over careers the K rate with a man on third minus elsewhere has odd/even r 0.16 (0.06, 0.27), true SD 1.5 points, worth at most 0.25 runs per 600 PA. Team sums match the real-runs residual at slope about 1 (0.3 wins a team). Owner ruling: stays out as sequencing. |
| KC7 | Ground outs and fly outs share one price for batters (new) | supported as a small mispricing | Ground out 0.008 to 0.009 below the flat price, fly out 0.007 to 0.014 above; 0.4 runs SD per 600 PA; odd/even 0.71; movers 0.76. Fix: price the batter's out by type, as the pitcher's already is; moves 0.15 wins SD between teams. |
| KC8 | Strikeout hitters lose extra against strikeout pitchers | supported in runs, held out; not confirmed for 2023-25 | −0.0030 runs per PA per SD × SD fit, −0.0024 (−0.0034, −0.0014) held out (adversary, rates from other seasons: −0.0032; −0.0041, −0.0023); mostly how probabilities combine. 0.1 runs SD over a real schedule; 0.4 to 0.5 runs over 60 October PA for an extreme hitter. |
| KC9 | Lineup mix or spread of styles | refuted | Every interval covers zero; "contact behind on-base" has a steady sign, at most 2 to 4 runs a team-season. |
| KC10 | K-heavy offences beat their credit | only against the event target, which treats all outs alike | +0.58 / +0.68 wins per SD against BaseRuns+; +0.07 / −0.08 against real runs; +0.13 / 0.00 against actual wins. |
| KC11 | Strikeout staffs are over-credited | inconclusive; an open lead | −0.41 (−0.68, −0.15) held out against real runs. Two post hoc controls give opposite answers (−0.27 and −1.02); the post-2015 over-spread accounts for half to 85% of it. |
| KC14 | Trading two-strike whiffs for contact gains runs at the margin (the question the ledger cannot answer) | supported, 2023-25, observational | One whiff turned into contact (half fouls, half balls in play, hits included) is worth +0.25 runs. Hitters who keep contact up with two strikes gain +0.012 runs per two-strike PA per SD (0.0105, 0.0142), held out in 2025 (+0.012; 0.009, 0.015): about 3.5 runs a season per SD. Two-strike contact is only 0.03 xwOBA weaker. Moves no credit: every outcome is already booked. Found by `adv-kcontact`; not itself checked. |
| KC12 | K or power offences score in lumpier bunches and win fewer games per run | refuted within a season | Signs flip between eras. |
| KC13 | Fan stats: strikeout tax, productive-out runs, out quality | supported as descriptions | 2025 strikeout tax: Swanson 6.2 runs to Jacob Wilson 0.1. Only the double-play part and the strikeout count are traits. |

## 10. ABS challenges (2026)

Agent `abs-challenge` (inventory: `agents/abs-challenge/INVENTORY.md`); adversarial check `adv-abs` (counts and runs rebuilt exactly; its corrections are folded in). One season of data; everything here is scoped to 2026 on.

| ID | Idea | Status | Evidence |
| --- | --- | --- | --- |
| ABS1 | Public challenge-level data exists | supported | Baseball Savant publishes every 2026 challenge pitch by pitch (30 requests for the season) and a leaderboard with a CSV export; the MLB game feed carries the same per pitch (`reviewDetails`, review type `MJ`). 10,557 challenges, 5,686 overturned (53.9%); all matched to a called pitch. The bulk pitch export has no challenge column. |
| ABS2 | Size | supported | 4.35 challenges and 2.34 overturns a game; 984 runs moved (422 to batters, 562 to defences), about 33 per team gross. A flip is worth 0.07 runs at 0-0, 0.58 at 3-2, 1.8 at 3-2 with the bases loaded. |
| ABS3 | A lost challenge costs about 0.2 runs (the published break-even) | refuted; our first price also corrected | First estimate 0.029; the adversary's value-function estimate is 0.044 runs (0.040, 0.050). It depends on state: 0.07 for the first loss early, 0.12 for the last, 0.005 to 0.02 in the ninth. "Players are far too careful" holds at high-value counts and late, not at cheap counts early (break-even 49 to 62%, success 53 to 66%). |
| ABS4 | Accuracy is a skill | catchers: supported (the first "no" was a power failure); batters: not detectable | Catchers' true SD of overturn rate about 5 points (0.028, 0.068) after adjusting for situation. Batters: SD 0.02 (0.00, 0.06). |
| ABS5 | Willingness is the trait | supported | Challenge rate odd/even r 0.67 (batters), 0.70 (catchers); adversary 0.70 / 0.77. Challenge runs above average: r 0.26 / 0.30; season SD 0.6 runs (batters), 1.7 (catchers). |
| ABS6 | Challenging is the batter's eye or the catcher's framing under another name | refuted / not shown | Against 2025 chase rate r 0.03 (−0.14, 0.19); against framing r 0.08 to 0.17. |
| ABS7 | Framing is worth less under the challenge system | supported; size uncertain | On a common pool of 39 catchers the repeatable SD is 0.70 (0.46, 1.04) of 2025 before batters' take-backs and 0.58 (0.38, 0.86) after. Umpires call fewer strikes just off the zone: 26.7% → 17.5% at 1 to 2 inches, after correcting a measurement change (Savant's pitch height is at the front of the plate in 2025 and the middle in 2026). Scale framing credit by about 0.6 (0.4 to 0.9) in 2026. About 70% of the batters' take-back is mechanical. |
| ABS8 | Conserving credit rule | proposed design; conservation holds by construction | Framing booked on the call that stood; a challenge line (final minus original call, at the count price) to the challenger; a state-dependent charge per lost challenge (about 0.04 runs), refunded to teammates later hurt by calls the team could no longer fix. Pitch-level mirror holds to 8e-17 with no double count; but as first written the charges (141 runs) did not equal the refunds (78): the refund must be scaled so they match before use. |
| ABS9 | Challenge value follows the player | untestable until 2027 | 8 catchers and no batters with two usable stints. |
| ABS10 | Fan stats: challenge runs, calls fixed above average, wasted above average, left on the table, umpire tax | supported as descriptions | Calls fixed above average odd/even r 0.52 / 0.66. |

## 11. Pitchers faced per series and winning (owner's question)

Agent `series-pitchers`; adversarial check `adv-series` (rebuilt from raw data with its own code: raw correlations match to three decimals; cross-game null confirmed and shown not to be an over-control artefact: −0.02 points (−0.18, +0.15), and +0.05 (−0.08, +0.19) with no fixed effects; cleaner variation from early non-blowout starter exits and extra innings agrees; the late-inning lead survives, +0.013 (0.003, 0.023), innings 1-6 placebo −0.003). Retrosheet 1998-2025 without 2020; 131,158 team-games.

| ID | Idea | Status | Evidence |
| --- | --- | --- | --- |
| SP1 | Pitchers faced per series correlates with winning | supported as a raw fact | Per series: r +0.14 (distinct opposing pitchers per game), +0.05 (appearances), +0.16 (pitches seen per game), −0.03 (pitches per PA). Team-season: +0.20 (pitchers faced), +0.42 (pitches per game), +0.20 (pitches per PA); stronger since 2015. |
| SP2 | Facing more pitchers causes the winning | refuted: reverse causation | Holding the game's own runs fixed, the slope goes from +0.022 to −0.079 wins per pitcher faced (r −0.19). |
| SP3 | Draining the opponent's bullpen in games 1..k−1 raises win probability and runs in game k | refuted, bounded near zero | Per 10 opposing bullpen pitches yesterday: win −0.07 points (−0.24, +0.10); runs −0.006 (−0.014, +0.003). Per extra reliever: win −0.2 points (−0.6, +0.1). Games 3+: the same. The design could detect 0.2 points per 10 pitches. |
| SP4 | The next opponent of a drained bullpen wins more | refuted | Per 10 pitches of three-day load: win +0.01 points (−0.12, +0.13); most against least drained fifth −1.0 points (−3.3, +1.6). |
| SP5 | Managers offset the drain | supported | The next starter faces 0.12 more batters per 10 bullpen pitches yesterday; the bullpen throws 5 fewer. Runs off the starter +0.009, off the bullpen −0.012: a wash. |
| SP6 | Late innings (7+) after heavy relief use | inconclusive lead | +0.011 runs in innings 7+ per earlier relief appearance (0.003, 0.020); total runs and wins do not move. |
| SP7 | Patient lineups score more | supported as the hitters' own value (already credited) | Prior-season patience: +0.06 runs per game per 0.1 pitches per PA (0.01, 0.11) fit; 0.00 (−0.09, +0.08) held out. |
| SP8 | Reconciliation with S3 / X2 / X3 / E12 | the same number | In-series −0.0005 runs per bullpen pitch (−0.0012, +0.0004); extra-inning shock +0.0011 (−0.0017, +0.0043); lab +0.0008 (−0.0005, +0.0019). |
| SP9 | Fan stat: bullpen arms forced per series | survives as a count only | Odd/even reliability 0.42; link with winning falls from 0.20 to 0.04 once own runs are removed. |

## 12. Leverage weighting and opponent quality (owner's idea, 30 November)

The owner, verbatim: "we should weight things players do by the potential impact they have on outcomes in blowouts (at least) or maybe always (worth an experiment)". Follow-ups asked for a filter that does not punish players on bad teams, and for per-PA opponent quality. Each is a step on v2.1. Weights use only the pre-play state. Held out 2015-2025 without 2020; misses are N2x / N0 / actual wins (v2.1: 2.20 / 2.72 / 4.82). Details in `agents/leverage-weight/RESULT.md`.

| ID | Idea | Origin | Status | Evidence | Checked by |
| --- | --- | --- | --- | --- | --- |
| LW1 | Blowout taper: weight fades past a pre-play leading win expectancy of .90 | owner | refuted as value | +0.50 / +0.64 / −0.30 (−0.46, −0.12); top tenth −0.13 (−0.34 in fresh code). Team change predicts other games' miss r −0.01; player difference year-to-year r 0.08. | leverage-weight / none (own fresh-code re-derivation) |
| LW2 | Leverage always: 1 + k(LI − 1), k 0.75 | owner | refuted as value: re-creates win probability added | +1.63 / +0.64 / −2.13 (−2.49, −1.76); top tenth −2.0 (fresh code −1.7). Same-games r 0.85 with v2.1's miss, other games 0.06; player r 0.04. | leverage-weight / none (own fresh-code re-derivation) |
| LW2a | The reliever role part of leverage (his mean LI × his rate) | leverage-weight | supported as a repeatable role; no team value | Relievers' odd/even 0.34, year-to-year 0.35, SD 0.47 wins; held out actual −0.00, run targets +0.83 / +0.41. Deployment lead: by-quality T3. | leverage-weight / none |
| LW5 | Filter and rescale: rate on non-decided plays (not against position players), credited at full playing time | owner | refuted as value; does not conserve | +0.63 / +0.69 / −0.39; other games 0.00; year-to-year 0.02; role resets 60-165 runs per league-season. | leverage-weight / none |
| LW6 | Leverage normalised by team-season (and by player-season) | owner | refuted | Team: identical to LW2. Player: fixes both tenths (+0.50, +0.23; slope 1.00) and actual −2.17, but it is pure timing (player r 0.07, other games 0.06). | leverage-weight / none |
| LW7 | A leverage multiplier docks players on bad or great teams | owner | refuted | Player difference vs team quality without him r −0.005 / −0.002 / +0.003 (W1 / W2 / W6); 1,896 movers, slopes within ±0.0025 wins per 600 per team win. A blowout discounts both teams. | leverage-weight / none |
| LW3pp | Position players pitching as a per-play context | lab | supported, small | Zero-sum in the play; actual −0.03 (−0.05, −0.01), top tenth −0.25; 0.08 to 0.14 runs per PA. | leverage-weight / none |
| LW3 | W3-full: per-PA opponent quality both ways (log5, platoon within hand, other-games rates) replacing most of the schedule term | owner | supported as context | −0.03 / +0.03 / −0.02 (all spanning 0); slope 0.907 → 0.927; top tenth −0.78 (−1.31, −0.25). Fit seasons +0.25 on run targets (target shares the schedule arithmetic). Player year-to-year 0.49; team odd/even 0.64; predicts other games 0.10. SD 1.07 runs per hitter-season (schedule 0.89), 1.33 per pitcher (1.08). KC8 is separate and small. | leverage-weight / none |
| LW8 | Weighting fixes both ends of the team-quality tilt | owner | refuted for the bad-team end | Bottom-tenth gains (+1.1) in the main pipeline did not reproduce in fresh code (+0.0 to +0.1). W5 + W3-full moves both ends (−1.21, +1.93 with interval to −0.00) but at +0.73 on N0, with luck on actual wins. | leverage-weight / none (own fresh-code re-derivation) |

## 13. Proposed and not yet tested

H11 situational lift (batter avoids grounders when a double play is on) · H16 catcher pitch-sequence effects on strikeouts and walks (partly touched by A15) · H18 availability and flexibility ledger · M9 inning Shapley · M10 stretch tax · M14 Aumann–Shapley additivity audit · M15 replacement level from actual stand-ins · M17 deployment-neutral baselines · M18 shift-ban experiment · C2 one opponent model · C3 neutral-season simulator · C4 inning-replay expected wins · C12 DH-day fielding test · C15 luck budget · C16 lockbox · P4 command (miss distance from target) · P10 runner-going pitch tax · P13 positioning as its own bucket (alignment flags only; no fielder start positions in public data) · I8 shift-ban tax · I9 pitch-clock footprint (Savant's timestamp field is empty) · I10 run-chain length · I11 comeback excess · I17 player signature · I18 clip explainer · I19 drama index (built, ranking rule unsettled) · N3 information from teammates' plate appearances (probe underpowered) · N8 velocity as a fatigue meter · N11 partnerships · N12 timing disruption · N14 attempt-neutral steal errors · N15 platoon neighbours and the three-batter minimum · N16 portable and situational credit side by side.

Round three, proposed and untested: R3A-1 fielder conversion plus-minus (hockey-style on-field residual) · R3A-5 rule changes as planted truth · R3A-12 support-neutral start value (partly W29) · r3-physical: Steal Clock (split each steal by the pitch's flight time and location; aimed at A11), Stay-Too-Long (cost of leaving a fading pitcher in, moved to the manager), Pitcher as Ninth Fielder, Carry-Neutral (game-day air density) · R4 the official scorer's call (scorer ids exist in Retrosheet gameinfo from 2005) · R10 style-pricing audit (see section 9) · R11 debut novelty premium · K-series remainder (replacement level as more than one number; role as context) · starter's hand hands relievers a platoon edge (+7 to 10 points, probe) · opponents rest regulars against aces (0.09 regulars, probe) · payroll tier (source file missing) · manager and general-manager table for the franchise remainder.
