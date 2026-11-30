# Unexplained value 2: player-level residuals as leads

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Six theories tested on four player-level residuals (Retrosheet 1998-2025 without 2020; Savant 2024-25).

- **P-R1, value that stays behind on a move.** A pitcher's last-pitch value carries over at r 0.40 for stayers and 0.20 for movers. **Context explains 55% of that gap (90% interval 32-90%):** role (22%), his team's other pitchers (defence and staff, 18%) and park (17%). It holds in both eras (49%, 65%). For hitters, context explains 19% (2-43%), mostly park. About half of each gap is who moves: movers are less consistent even within a season (46-57%; not replicated for pitchers in the test era). **Sampling noise is 68-82% of movers' year-to-year change.**
- **Largest unexplained piece:** pitchers' strikeout/walk/homer last pitch. 71% (42-96%) of its mover gap is unexplained. The prime suspect is catcher framing on two-strike and three-ball takes, which play-by-play data cannot see.
- **P-R2.** The first-base "scoop" skill is a null once team-shared factors are removed (≤0.5 runs a season). Our fielders' credit is not compressed against OAA. It carries a large stable part that OAA does not share (year to year r 0.37), and teammates do not share it either: individual positioning or a model difference.
- **P-R3.** In Arrieta 2015, Manny 2008 and Sabathia 2008 the count battle did not change. The surges are strikeouts, walks and homers (36-54%) plus ball-in-play results beyond type (23-47%, each at the noise floor).
- **P-R4.** The batter's take decision is only 24-32% of the catcher's "location" share. Protection is a null.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| R1-ctx: pitchers' last-pitch mover gap is team context left behind (role, team staff/defence level, park) | **supported** | 55% (32, 90) of the gap; fit 49% (20, 95), test 65% (29, 181); r stay 0.40 / move 0.20 → 0.31 / 0.23 after context |
| R1-ctx-h: hitters' gap is context (park, opponents, lineup slot/on-deck) | supported, small | 19% (2, 43); park alone 34% (19, 76); fit 29%, test 14% |
| R1-comp: part of the gap is who moves (lower within-season reliability) | supported pooled; not replicated for pitchers | hitters 57% (26, 125), pitchers 46% (13, 97); pitchers' test era −35% (−194, 72) |
| R1-noise: movers' change is mostly sampling noise | supported | noise share of variance of change: hitters 0.82 / 0.82, pitchers 0.78 / 0.68 (fit / test); measured context changes 0-2% (hitters), 12% (7, 18) / 12% (5, 22) (pitchers) |
| R1-mix: pitch-mix change at a move (coaching) explains the change | inconclusive (no power) | movers re-allocate 15.9% of pitches vs stayers 13.7% (difference +2.1 pts, −0.5 to +5.0); link to change r −0.20 (−0.61, 0.30), n = 14 movers |
| R1-cat: catcher change explains the gap (PA-level) | inconclusive / undetectable | method-of-moments catcher variance on last-pitch value per PA ≤ 0 in every component, so the step moves nothing |
| R1-nb: pitchers' strikeout/walk/homer last-pitch gap | **unexplained (lead)** | gap 0.20 (0.13, 0.27); context 18% (1, 37), composition 11% (−13, 36), remaining 71% (42, 96) |
| R2-scoop: first basemen reduce infielders' throwing errors | **refuted as material** | naive split-half 0.30 / 0.17 is matched by a shuffled-first-baseman placebo (0.18); with a team-season control 0.11 (0.01, 0.21) / 0.06 (−0.11, 0.23), year to year ≈ 0, placebo 0.01 |
| R2-oaa-scale: fielders get 0.73 per OAA run because credit is compressed | refuted | credit SD is 1.20 (1.10, 1.31) × OAA's; slope = r 0.61 × 1.20; same in every position group (0.73-0.77) |
| R2-oaa-team: the unshared part is team positioning / park / scorer | refuted | teammate share (ICC) −0.03, permutation band (−0.05, 0.05) |
| R2-oaa-player: the unshared part is a stable player-level difference (positioning from his own start spot, or fielder assignment) | supported (existence); cause untestable | residual year to year r 0.37 (0.20, 0.51), n = 143; needs fielder starting positions |
| R3: known surges sit in the last pitch, not the count battle | supported (descriptive) | battle change −0.6 to −1.7 runs per 600 in all three; K/BB/HR line +11.7 to +30.0; context 4% (Arrieta), 14% (Sabathia), −10% (Ramirez) |
| R3-2025: biggest v2 fielding movers are confirmed by OAA | direction yes, size no | r 0.80 with 0.73×OAA, but OAA accounts for 36% of the magnitude (n = 10; selected on extremes) |
| R4-cat: the catcher's 72% "location of takes" share is the batter's take decision leaking in | **mostly refuted** | take-decision part 24% (14, 34) in 2024, 32% (23, 41) in 2025; true pitch location 76% / 68% |
| R4-cat-own: the location piece is the catcher's (calling/target) | inconclusive | all-pitch location effect odd/even r 0.29 / 0.25 (intervals touch 0), year to year 0.22 (−0.20, 0.53); framing 0.55 (0.25, 0.73) |
| R4-prot: protection (on-deck quality changes the batter's results or pitch mix) | **refuted** | +1 SD protector: +0.09 runs per 600 PA (fit, bound ±0.5), −0.04 (test); fastball share +0.16 / +0.06 pts per 100 pitches (intervals include 0) |

## Ranked theory table

Each row says which residual the theory targets, the share of that residual it explains (90% interval unless marked 95%), and the status. Under conservation every credit move is a transfer from the named giver to the named receiver.

| rank | theory (mechanism → who gives up what) | residual it targets | data used | share explained (interval) | status |
| --- | --- | --- | --- | --- | --- |
| 1 | **Team context left on the old team.** Role, team staff/defence level, park. A conserving WAR already takes park out; role and staff level are credit the pitcher should hand to his team-mates and fielders (the staff level is what follow-value's φ handles) | pitchers' last-pitch mover gap (0.194) | Retrosheet 1998-2025 | **55% (32, 90)**: role 22%, staff level 18%, park 17%, opponents −3% | supported, replicates by era |
| 2 | **Who moves.** Movers are less consistent players (less true spread), so their r is lower whatever they leave behind. No credit should move | both mover gaps | Retrosheet | hitters **57% (26, 125)**, pitchers **46% (13, 97)** | supported pooled; pitchers not replicated in test |
| 3 | **Park for hitters.** Already a context adjustment; it confirms park must come out of last-pitch value | hitters' last-pitch gap (0.114) | Retrosheet | 34% (19, 76) alone; all context 19% (2, 43) | supported fit, weak test (15%) |
| 4 | **Batter's take decision inside the catcher's location share.** Would move credit from catcher to batter | catcher's "location of takes" (72% of his battle share) | Savant 2024-25 | 24% (14, 34) / 32% (23, 41) (95%) | partly supported: the rest is real location |
| 5 | **Player-level positioning / fielder assignment.** Our ball-only model credits a fielder with his own starting spot; OAA removes it. No transfer, a choice of definition | the 63% of fielder credit variance OAA does not share | war-v2 Statcast credit, OAA 2024-25 | team-shared 0% (≤5%); stable player part 37% (20, 51) (95%) | existence supported; cause untestable |
| 6 | **Pitch-mix change / coaching at a move.** Credit would move from the pitcher to the new club's staff (non-player value) | movers' change in last-pitch value | Savant 2024-25 + Retrosheet | r² 0.04 (r −0.20, −0.61 to 0.30, 95%), n 14 | inconclusive |
| 7 | **Catcher change (PA-level).** Credit from pitcher to catcher | pitchers' mover gap | Retrosheet | 0% (no detectable catcher variance per PA) | inconclusive |
| 8 | **Lineup slot / protection.** Credit from the batter to the man on deck | hitters' gap; batter value | Retrosheet 1998-2025; Savant 2024-25 | lineup step −5% of gap; protection ≤ ±0.5 runs per 600 PA | refuted |
| 9 | **First-base scoops.** Credit from throwers (who are charged the errors) to the first baseman | infielders' throwing-error credit | Retrosheet 2000-2025 (21 coded seasons) | naive 26% of thrower-error variance; under 0.5 runs a season after team control | refuted as material |

**"Would need X" list**
- **Fielder starting positions** (Statcast tracking; not in the public search CSV). Needed to split the OAA-unshared part into positioning and assignment (rank 5).
- **Catcher glove-target location and pitch-calling logs.** Needed to split the location piece into calling, target-setting and pitcher aim (rank 4).
- **Pitch-level locations before 2015.** Needed to test whether catcher framing on two-strike and three-ball takes explains the 71% of pitchers' K/BB/HR mover gap that nothing explains. Savant 2021-23 (being downloaded) would give about 4× the movers of 2024→25.
- **Savant 2015 pitch file** (public, not downloaded). Needed to split Arrieta's ball-in-play-beyond-type line (+15 runs per 600) into his contact quality and his fielders.
- **More mover seasons with Savant** for the pitch-mix theory. 14 movers is no power.
- **Bench composition by game** (buildable from Retrosheet lineups; not done). Needed for platoon-depth value.

**What stays unexplained, and how much is at the noise floor.**
- Movers' year-to-year change in last-pitch value: 68-82% of its variance is binomial sampling noise. Measured context explains 12% for pitchers and 0-2% for hitters. What remains (pitchers 10-20%, hitters about 17%) is real change at the move or context we did not measure.
- In correlation terms, after context and composition: hitters 23% (−49, 59) of the gap is unexplained, pitchers −1% (−65, 38). Both intervals include zero.
- The one clearly non-zero remainder is pitchers' strikeout/walk/homer last pitch: 71% (42, 96).

## Details

### Definitions and the ledger (`build_ledger.py`)
- Each plate appearance's context-neutral linear weight (lw: the season's mean run-expectancy change of that event type) splits exactly into two parts:
  - the **count battle**: V(count before the last pitch) − V(0-0), using count-ledger's count values;
  - the **last pitch**: lw − V(count before the last pitch).
- I split the last pitch three ways:
  - **K/BB/HR** (`last_nb`): strikeout, walk, hit-by-pitch and homer PAs;
  - **batted-ball type** (`last_type`): the league value of a ground ball, fly, liner or bunt, minus V(count);
  - **result beyond type** (`last_res`): what happened, minus the league value of that type. This is where fielders, park and luck sit.
- The identity holds to 1e-9. The data are 5,040,465 PAs. Intentional walks and PAs without a usable pitch string are dropped.
- Retrosheet's balls and strikes fields are used as the count before the last pitch. count-ledger showed they match the rebuilt count in 99.99% of PAs.

### P-R1: the mover gap (`pr1_movers.py`, `pr1b_composition.py`, `pr1d_joint.py`, `pr1c_mix_link.py`)
**Sample.** Pairs of adjacent seasons with one team in each season and at least 300 PA or batters faced in both. Pairs touching 2020 are dropped.
- Hitters: 4,330 pairs, 718 of them movers.
- Pitchers: 2,795 pairs, 494 movers.
- The raw gaps reproduce count-ledger (hitters' last pitch 0.48 / 0.30 in the test era; mine 0.476 / 0.303).

**Context estimated per PA, within season only.** No parameter is fitted to the mover outcome.
- **Park:** site-season home/road difference over a 3-season window, shrunk to its signal share. SD per PA: 0.011 runs for the last pitch, 0.001 for the battle.
- **Opponents:** the opponent's leave-one-out season mean, shrunk. The ballast is fitted from the component's own reliability: 350-2,000 PA.
- **Role:** a within-pitcher starter-minus-reliever difference. A starter's last-pitch value is 0.020 runs per PA worse.
- **Team staff level:** the mean of the same team's other pitchers on that component, times its pooled slope (0.51-0.61).
  - For ball-in-play results this is mostly defence.
  - For K/BB/HR it is organisation, catchers and coaching.
  - These cannot be separated, so this line is "team context", not "defence".
- **Catcher:** a catcher-season effect measured on other pitchers' PAs. Its estimated signal variance was at or below zero in every component (ballast over 10⁷ PA), so it moves nothing.
- **Lineup:** within-batter slopes on the on-deck man's quality and on lineup slot.

**Joint decomposition** (`results/pr1_joint_decomposition.csv`, 1,000 player bootstraps, 90% intervals):

| who, piece | era | r stay | r move | gap | context | composition | remaining |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hitters, last pitch | all | 0.519 | 0.404 | 0.114 (0.053, 0.179) | 19% (2, 43) | 57% (26, 125) | 23% (−49, 59) |
| hitters, last pitch | fit / test | | | 0.104 / 0.173 | 29% / 14% | 72% / 36% | −1% / 50% |
| hitters, K/BB/HR | all | 0.678 | 0.582 | 0.096 (0.042, 0.151) | 19% (7, 40) | 48% (20, 100) | 33% (−31, 61) |
| pitchers, last pitch | all | 0.395 | 0.202 | 0.194 (0.118, 0.275) | 55% (32, 90) | 46% (13, 97) | −1% (−65, 38) |
| pitchers, last pitch | fit / test | | | 0.203 / 0.174 | 49% / 65% | 75% / −35% | −23% / 71% |
| pitchers, K/BB/HR | all | 0.530 | 0.332 | 0.198 (0.126, 0.270) | 18% (1, 37) | 11% (−13, 36) | 71% (42, 96) |

- **Context steps, pooled, cumulative share of the gap removed** (`results/pr1_gap_steps.csv`):
  - Pitchers' last pitch: park 17%, then opponents 15%, role 37%, staff level 55%.
  - Hitters' last pitch: park 34%, then opponents 24%, lineup 19%.
- **Ball-in-play pieces** (type, result beyond type) have small, unstable gaps whose intervals include zero. Their shares are meaningless (gap near 0) and are not used.
- **Count battle:** no gap in the test era (hitters −0.03, pitchers −0.02), as count-ledger found. It is the negative control, and it stays near zero after every step.
- **Composition** (`pr1b`): within a season a mover has a constant team, like a stayer. Lower odd/even-game reliability among movers therefore means a less consistent population. Hitters' movers' full-season reliability is 0.49 against 0.56 for stayers; pitchers' 0.33 against 0.46 (all eras).
  - The expected mover r if movers carried the stayers' true correlation is r_stay × √(R_move / R_stay).
  - Pitchers' test-era movers are not less reliable (0.41 vs 0.41), so composition explains nothing there. The pooled share leans on 1998-2014.
- **Noise floor** (`results/pr1_change_variance.csv`): the variance of the change in last-pitch value, split into sampling noise (PA-level variance / n, both seasons), measured context change and the rest:
  - pitchers who moved: 78% / 12% / 10% (fit), 68% / 12% / 20% (test);
  - stayers: 88% / 2% / 10%.
- **Pitch mix (Savant):**
  - Among 229 pitchers with 500+ pitches both seasons, movers re-allocate 2.1 points more of their pitches (−0.5 to +5.0).
  - Only 14 movers also clear 300 batters faced both seasons. The link to the change in last-pitch value is r −0.20 (−0.61, 0.30). No power.

### P-R2a: first-base scoops (`pr2_scoops.py`, run plain and with `teamfe`)
- **Chance:** a ground ball (not a bunt) fielded first by the 2B, 3B or SS that ends in one of three ways:
  - a plain throw-out at first (sequence "x3");
  - a throwing error on the throw to first ("Ex/TH1", "Ex/TH/");
  - a receiving error by the first baseman ("xE3").
- **Sample:** 21 seasons in which stringers coded "/TH" (error rate ≥0.9%). 1998, 1999, 2003, 2015, 2017 and 2018 fall to 0.2-0.5% and are dropped. That leaves about 24-27k chances a season, a throwing-error rate of 1.2%, and 0.66 runs per error against the out.
- **Model:** crossed shrunk effects: season × position, thrower-season, home site-season (the scorer), first-baseman-season, and in the strict variant an unshrunk team-season effect.
- **Results:**
  - Without the team control, split-half r is 0.30 (0.22, 0.37) in the fit era and 0.17 (0.03, 0.31) in the test era. But shuffling which first baseman played, within team-season, gives 0.18 (0.08, 0.25). The signal is shared by the whole team: infield, surface, coaching.
  - With the control, split-half r falls to 0.11 (0.01, 0.21) and 0.06 (−0.11, 0.23), and the placebo to 0.01 (−0.08, 0.09). Year to year it is 0.00 (−0.10, 0.12) in the fit era and 0.10 (−0.29, 0.37) in the test era; for movers 0.10 (−0.20, 0.37), n = 32.
  - Shrunk credit among regulars has SD 0.40 runs (range −1.3 to +1.5).
  - The first baseman's own receiving-error rate barely relates to it (r 0.10).
- **Verdict:** if the skill exists, it is worth well under a run a season.

### P-R2b: what is in the 0.73 against OAA (`pr2c_oaa_gap.py`)
- **Population:** war-v2's, 420 fielder-seasons in 2024-25 with 2,000+ outs at positions 3-9. war-v2's slope reproduces: 0.732 (0.64, 0.83).
- **The slope decomposes into correlation × spread ratio:** 0.61 × 1.20. Our credit is more spread than OAA, not less. About 63% of its variance is not shared with OAA, an SD of about 5.6 runs per regular.
- **By position group** (slope; correlation):
  - first base: 0.77; 0.71;
  - other infield: 0.74; 0.56;
  - outfield: 0.75; 0.67.
- **The unshared residual** (credit − 0.73 × OAA):
  - It is not shared by teammates (ICC −0.03; a permutation null spans −0.05 to 0.05). So it is not team positioning, park or the scorer.
  - It repeats for the player: 0.37 (0.20, 0.51), close to the credit's own 0.38. OAA's is 0.49.
- **First-base scoops** (above) are not a candidate: first base has the smallest gap.
- **Pitchers' contact gap (0.92):** not re-tested here. war-v2's own check is the reference [read: agents/war-v2/RESULT.md].

### P-R3: known stories (`pr3_stories.py`, `pr3b_movers2025.py`)
- Runs per 600 PA or batters faced, from the player's side.
- "Context" is park plus opponents (plus, for pitchers, staff/defence level and catcher). It uses the same estimators as P-R1, run on 2006-2016.
- SE is the sampling error of the change.
- The 2008 stints are Retrosheet per-team stints. No other team's games are counted for either side (owner rule on traded players).

| line | Arrieta 2015 (H1 470 → H2 398 BF) | Sabathia 2008 (CLE 506 → MIL 516 BF) | Ramirez 2008 (BOS 417 → LAN 213 PA) |
| --- | --- | --- | --- |
| count battle (own) | −0.9 (SE 2.4) | −1.7 (2.4) | −0.6 (3.3) |
| K/BB/HR last pitch (own) | **+11.7** (7.8) | **+13.1** (8.7) | **+30.0** (19.7) |
| batted-ball type (own) | +5.1 (5.2) | +5.3 (5.9) | +6.1 (8.2) |
| ball-in-play result beyond type, unexplained | **+15.0** (11.0) | +6.1 (10.3) | **+26.2** (15.1) |
| context, all lines | +1.4 | +3.7 (park +1.3, defence +0.7) | −5.7 (park on balls in play −8.5) |
| total change | +32.3 | +26.5 | +56.0 |

- In none of the three surges did the count battle change, and the battle is the repeatable part.
- About half of each surge is strikeouts, walks and homers, and a quarter to a half is balls in play landing better than their type predicts.
- That last line is what no ledger line explains. Each case sits 0.6 to 1.7 SE from zero: individually at the noise floor.
- For Arrieta, Savant 2015 could split that line into contact quality and fielders.
- **2025 v1→v2 movers** [read: agents/war-v2/results/moved_2025_top_bottom10.csv]: every top/bottom-10 move is one credit seam.
  - Fielding under the Statcast rule (10 position players).
  - Framing (3 catchers: framing runs +22.3, +12.5, −10.9).
  - Pitchers' contact rule (6 starters).
  - For the 10 position players, our credit agrees in direction with 0.73 × OAA (r 0.80), but OAA accounts for only 36% of the magnitude. The rest is the player-level unshared part of P-R2b, inflated because these players were selected for extreme moves.

### P-R4a: the catcher's count share (`pr4a_catcher_anatomy.py`)
**Method.**
- Every non-final pitch splits exactly (error < 1e-9): sw = L + dec + out.
  - L is the league value of a pitch at that location (2-inch × tenth-of-zone cells), count and batter side, fitted on the other day-parity.
  - dec is the extra value given the batter's take or swing there.
  - out is the call (framing) or the foul/whiff result.
- The catcher effect uses the same-pitcher ridge with r2-drift's penalties.
- Sample: 527k battle pitches a season; 45 and 49 catchers with 1,500+ PA.

**Results** (2024 / 2025):

| piece | catcher SD, runs | share of battle variance | odd/even r | 2024→25 r (n 33) |
| --- | --- | --- | --- | --- |
| battle | 4.8 / 4.8 | 100% | 0.06 / 0.35 | 0.51 (0.12, 0.72) |
| calls (framing) | 3.4 / 2.9 | 47% / 29% | 0.51 / 0.48 | 0.55 (0.25, 0.73) |
| location of takes | 4.5 / 4.4 | 57% / 68% | 0.18 / 0.28 | 0.24 (−0.06, 0.51) |
| of which true location | 3.6 / 3.3 | 37% / 41% | 0.20 / 0.30 | 0.30 (−0.12, 0.61) |
| of which batter's take decision | 1.7 / 2.0 | 21% / 27% | 0.02 / 0.18 | 0.42 (0.06, 0.69) |
| location of all pitches | 4.3 / 3.7 | 36% / 46% | 0.29 / 0.25 | 0.22 (−0.20, 0.53) |

- Inside "location of takes", the take decision is 24% (14, 34) and 32% (23, 41) of the catcher variance. True location is the rest.
- The location of all pitches correlates −0.30 / −0.19 with framing: framers' pitchers throw more pitches off the plate, as r2-drift found.
- The take-decision part repeats year to year (0.42) more than true location (0.30). This hints at a catcher effect on hitters' choices (sequencing). It rests on 33 catchers.

### P-R4b: protection (`pr4b_protection.py`) and the rest of P-R4
- **Protection:** a within-batter-season regression on the on-deck man's quality, with controls for opponent, same-hand matchup, slot, outs, bases and late innings. Estimated per season.
  - Run value per +1 SD protector per 600 PA: +0.09 in the fit era (slope interval implies ±0.5) and −0.04 in the test era.
  - Walk and strikeout slopes change sign between eras.
  - Savant mechanism: fastball share +0.16 / +0.06 points per 100 pitches per +1 SD (intervals −0.03 to +0.35 and −0.11 to +0.25). In-zone rate is also null.
- **Pitcher effect on his fielders:** not re-tested. brain-round2's probe was null [read: agents/brain-round2/RESULT.md, N9].
- **A hitter's effect on the next hitter through pitcher fatigue:** null in pitch-drain [read: agents/pitch-drain/RESULT.md].
- **Platoon depth:** not tested (see "would need").

### Multiple comparisons
I computed about 300 statistics:
- P-R1: 5 pieces × 2 roles × 6 steps × 3 eras, plus composition and noise tables;
- P-R2: 2 model variants, 4 groups, 6 structure checks;
- P-R4a: 11 pieces × 2 seasons;
- P-R4b: 8 outcomes × 2 eras plus 4 mechanism slopes;
- P-R3: 3 stories × 11 lines.

Only results that hold in both eras, or in both Savant seasons, are called supported. Composition fails that test for pitchers, and the table says so.

### Considered and rejected
- Half-season team tests: not used (owner rule). Odd/even splits appear only as reliability checks of a stat.

## Threats
- **"Team staff level" is not pure defence.** For K/BB/HR it is organisation, catchers, coaching and possibly selection: good staffs keep good pitchers. It explains the gap, but how its credit should be split is open.
- **Composition is fragile.** It rests on within-season odd/even reliability, a noisy quantity, and it does not replicate for pitchers in 2015-25. Context and composition are estimated jointly but are not guaranteed to be additive. Remaining shares can go negative.
- **Stability assumption.** Year-to-year r treats skill as fixed across the two seasons. A real change at the move (the owner's Arrieta point) lowers r for movers and is counted in "remaining", never as context. The noise-floor table needs no such assumption.
- **The catcher signal at PA level is invisible to the moment estimator.** That does not prove catchers do not matter (zone-model shows framing is real). It means PA outcomes alone cannot see them.
- **Scoops:** stringer coding of "/TH" varies by season, and six seasons are dropped. Scorer judgment decides throwing versus receiving errors. With team effects, a regular first baseman is identified mainly against his backups, so power is low.
- **OAA is itself a model**, and war-v2's credit is park-adjusted while OAA is not. The 2025 movers were selected on extreme credit, so a large unexplained part is expected.
- **Catcher anatomy:** the location map is crude, the ridge penalties are borrowed from r2-drift, and the year-to-year check rests on 33 catchers.
- **Stories:** per-line SEs treat lines as independent. Context pieces are shrunk estimates. Three cases are anecdotes, not a test.
- **Protection:** who is on deck depends on lineup choices (rest days, platoons, pinch hitters). That is partly endogenous, but it would bias toward finding an effect, and none is found.
- **No rWAR or fWAR is used or quoted.** OAA values are not written to any file. Only our credit and its residual are.

## Next
1. **Pitchers' K/BB/HR mover gap (71% unexplained).** Test catcher framing on the final pitch (called third strikes, ball four on a take) for pitcher movers with Savant 2021-25 once the download completes. It is the best-defined lead, and the credit would move from pitcher to catcher.
2. **Savant 2015 file:** split Arrieta's ball-in-play-beyond-type line into contact and fielders. Do the same for any 2015-25 surge.
3. **The OAA-unshared part:** if Savant fielder starting positions ever become public, test positioning directly. Until then, keep the Statcast-rule credit and show OAA beside it.
4. **Platoon depth from Retrosheet lineups:** the platoon-advantage share of a regular's PAs against bench composition (who sits against left-handed starters).
5. **Catcher take-decision effect (year to year 0.42):** replicate with 2021-23 catchers. If real, it is a sequencing/calling credit worth about ±2 runs, taken from the batters' "eye" slice.
