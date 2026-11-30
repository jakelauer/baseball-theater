# Round-3 tests A: credit created by other people's choices

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Code, run from the worktree root in this order: `build.py` (about 15 minutes; writes `scratch/plays_<year>.parquet`), `ondeck.py`, `coach.py`, `infield.py`, `hold.py`, `team_check.py`. Every number below is in `results/*.json`. Fit seasons 1998-2014, test seasons 2015-2025 without 2020. Seed 20261130.

## Summary (max 250 words; the lead reads this first)

Four ideas about credit that a choice by someone else creates. One is real and worth booking, one is real and tiny, two fail.

- **Intentional walks: supported.** The run table pays the hitter 0.17 to 0.19 runs per ordered walk and charges the pitcher. The hitter's own bat in that spot is worth 0.02. The rest, the "gift", is up to 4.8 runs a season (2025: Judge 4.6 of his 8.3). When the NL lost the pitcher's bat in 2022, slot-8 hitters lost 1.3 to 1.5 ordered walks per 100 PA against the AL (interval −1.7 to −1.0).
- **"The table is blind to who bats next": refuted as a misbooking.** The gap is real (−0.10 runs with the pitcher's slot next), but −0.11 of it is already charged to the weak hitter on his own plate appearance. Only an interaction term is left: SD 0.4 to 0.5 runs a season.
- **Infield in: supported, negligible.** Measured alignment adds 7.6 points of hit rate on grounders and takes 22 points off the runner scoring. No player-season moves more than 0.8 runs.
- **Holding runners buys double plays: refuted on held-out seasons.** Effect −0.14 per unit of hold trait in 1998-2014, −0.02 (−0.17, +0.10) in 2015-2025. Worth 0.13 runs SD even at face value.
- **Third-base coach: inconclusive, leaning refuted.** Send rates follow the runner (83%). The club effect that repeats is at most 1.7 runs a team-season and does not follow the coach (r 0.11, interval −0.08 to 0.31).

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| 1a. Run table blind to the next hitter leaves unearned credit | refuted as a misbooking; real as a context | Gap −0.101 runs (−0.106, −0.097) with the pitcher's slot next; −0.112 of it lands on the next hitter's own PA; what is left is +0.011 |
| 1b. Intentional walk credit is mostly not the hitter's | supported | Credit 0.171 / 0.186 per walk (fit / test), hitter's own level 0.021 / 0.019, gift 0.150 / 0.168; hitter-season SD 0.5 runs, max 4.8 |
| 1c. The man behind causes the walk (8-hole gift) | supported | 2022 difference in differences −0.0133 walks per PA (−0.0169, −0.0104); slot-6 placebo −0.0031; same hitter 8th against 6th-7th: +0.020 per PA (0.018, 0.021) |
| 1d. Semi-intentional walks (pitched around) | refuted | Other walks, same hitter with the pitcher next: −0.001 per PA (−0.004, +0.002); 2022: −0.001 (−0.014, +0.012) |
| 1e. Hitters hit better with the pitcher on deck | inconclusive (new lead) | +0.012 runs per PA when pitched to (0.007, 0.018), strikeouts −1.05 points; cause unknown |
| 1f. The pitcher is charged for the manager's order | supported | Table charges 0.17 to 0.19 a walk; runs actually lost 0.08 to 0.09; with the pitcher next the walk *saved* 0.08 to 0.10 and the pitcher was still charged 0.15 |
| 2. Infield in: batter credited, runner debited for the defence's choice | supported, negligible size | Hit rate +0.076 (0.050, 0.099), runner scores −0.220 (−0.246, −0.196); runner SD 0.09 runs a season, batter 0.16, largest 0.8 |
| 3. Holding runners buys double plays | refuted on held-out seasons | Fit −0.141 (−0.232, −0.032); test −0.025 (−0.167, +0.100); with ball quality (2023-25) −0.069 (−0.290, +0.128) |
| 4. Third-base coach line | inconclusive, leaning refuted | Same coach year to year r 0.16 (0.08, 0.26), coach changed 0.09 (−0.04, 0.22); follows the coach to a new club r 0.11 (−0.08, 0.31) |

## Details

### Shared method

- **Data.** Retrosheet play-by-play 1998-2025, regular season, 5.32 million events. Savant pitch files 2023-2025 for alignment, exit speed and direction. Sprint-speed leaderboards 2016-2025. Retrosheet `coaches0.csv` for third-base coaches.
- **Run table.** For each season, the average runs scored from each of the 24 base-out states to the end of the half inning. A play's value is runs scored plus the change in that table (RE24). This is lineup-blind and conserving: every run in an inning lands on exactly one play.
- **Intervals** are 95% bootstrap intervals over the independent unit named in each test (games, hitters, pitchers, team-seasons). Brackets after a number are (low, high).
- **How many things were tried.** Idea 1: one state model, one walk model, one shrinkage constant (100 PA, set before fitting). Idea 2: one specification, then one fix (adding the other runners after the first run showed a double-play-depth confound). Idea 3: one specification, three outcomes. Idea 4: three shrinkage constants tried on fit seasons only (5, 15, 40 chances); 40 chosen. About 25 reported statistics in all, so one or two "significant" results by chance are expected; the conclusions rest on effects many times their interval.

### Idea 1. On-deck debt and the intentional walk

**Definitions.**
- *Next hitter*: the lineup card's next slot at the time of the play (what the defence saw). *Pitcher's slot next*: that slot holds the pitcher.
- *Quality*: a hitter's RE24 per PA that season on plate appearances that were not intentional walks, with the current game left out, pulled toward the average (of pitchers or of non-pitchers) with a weight of 100 PA.
- *Gift*: table credit for an intentional walk minus what that hitter does in that state when pitched to (his own season average, unshrunk, scaled to the state).

**1a. Who pays for the table's blindness.** With the pitcher's slot next, the state a hitter leaves yields fewer runs than the table says:

| Period | PAs | Runs after minus table | Booked on the next hitter's own PA | Booked later in the inning |
| --- | --- | --- | --- | --- |
| 1998-2014 | 127,267 | −0.101 (−0.106, −0.097) | −0.112 (−0.115, −0.110) | +0.011 (0.007, 0.015) |
| 2015-2021 | 41,998 | −0.081 (−0.090, −0.072) | −0.106 (−0.111, −0.102) | +0.026 (0.018, 0.034) |
| Any other hitter next, 1998-2014 | 2,323,699 | +0.007 | +0.007 | +0.000 |

The earlier probe's −0.133 [read: `agents/r3-analogies/RESULT.md`] is the same effect; it used the hitter who actually batted next, I use the lineup card. The whole gap is the weak hitter's own failure, and the table already charges it to him, in the same inning. Nobody holds credit he did not earn because of the table. Moving the gap "back to the pitcher-batter" would pay him for being weak.

What an on-deck-aware table would change is only an **interaction**: a hitter who reaches base more than average puts more men on for the next hitter, so the next hitter's quality is multiplied by this hitter's results. The blind table books that product on the next hitter. Size: SD 0.48 runs per season (fit) and 0.38 (test) among 300+ PA hitters; 0.98 among the 293 hitter-seasons with 150+ PA ahead of a pitcher; largest 4.3 (Juan Soto ahead of Aaron Judge, 2024). Year to year r 0.135. Whose it is, is a convention (it is a product of two players); I would leave it where it is.

**State model (needed for the walk ledger).** Runs from a PA to the end of the inning, above the table, regressed by state on the quality of the hitter, the next hitter and the one after. Fit 1998-2014. Test 2015-2025: slope of actual on predicted 0.96 (0.91, 1.01).

**1b, 1f. The intentional-walk ledger.** 20,849 ordered walks in the fit seasons, 7,251 in the test seasons.

| Per walk, runs | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| Table credit to the hitter (and charge to the pitcher) | 0.171 | 0.186 |
| Hitter's own level in that state | 0.021 | 0.019 |
| Gift | 0.150 (0.149, 0.151) | 0.168 (0.165, 0.170) |
| Runs actually scored from the walk on, above the table's value before the walk | +0.088 (0.071, 0.105) | +0.076 (0.048, 0.102) |
| Same, pitcher's slot next (17% of walks before 2022) | −0.105 (−0.134, −0.074) | −0.083 (−0.138, −0.032) |
| Same, a hitter next | +0.129 (0.109, 0.149) | +0.107 (0.074, 0.140) |

So the table over-pays. Of the 0.17 to 0.19 it gives the walked hitter, the offence really gains about 0.08; the other 0.10 comes back as debits on the hitters behind him. In front of the pitcher the walk helped the defence by about 0.1 runs, yet the walked hitter was paid 0.15 and the pitcher charged 0.15.

Sizes per season:
- Hitters (300+ PA): gift SD 0.56 (fit), 0.48 (test); 99th percentile 2.0 to 2.5; largest 4.83 (Ichiro Suzuki 2002, 27 walks).
- Pitchers (250+ batters): relief SD 0.40 (fit), 0.29 (test); largest 2.7.
- Teams: 41 walks ordered a season in 1998-2014, 24 in 2015-2025, 17 since 2022. Table cost 6.1 / 4.1 / 3.1 runs; runs actually lost 3.6 / 1.8 / 1.2. SD of a team's player total moved: 2.5 runs (fit), 1.9 (test).

2025, our stat (runs):

| Hitter | Walks ordered | Table credit | His own level | Gift |
| --- | --- | --- | --- | --- |
| Aaron Judge | 36 | 8.32 | 3.75 | 4.57 |
| José Ramírez | 22 | 5.29 | 1.13 | 4.16 |
| Shohei Ohtani | 20 | 5.21 | 1.32 | 3.89 |
| Cal Raleigh | 17 | 4.37 | 1.20 | 3.17 |
| Corey Seager | 10 | 2.59 | 0.34 | 2.25 |

Bottom of the list is every hitter never walked on purpose (zero). Pitchers relieved most in 2025: Carlos Estévez 1.95, Mason Fluharty 1.40, Tyler Alexander 1.39. Teams' modelled cost of the walks they ordered, 2025: Angels −8.0 (44 walks), Dodgers −7.0, Blue Jays −6.7; least, Nationals −1.0 (6), Astros −1.4, Mets −1.6.

**1c. How much of the gift is the man behind him.** A logistic model of "ordered walk" on first-base-open states (hitter quality, next hitter's quality, pitcher's slot next, late innings), fit 1998-2014. Test calibration with the pitcher next: predicted 15.1%, actual 14.6% (7,535 PAs). With a hitter next the model over-predicts in 2015-2025 (3.5 to 4.1% against 2.4 to 2.7%) because managers order fewer walks now [the lab found the same: `IDEAS.md` S13].
- League-wide the on-deck part is small: 6% of all gift runs in 1998-2014, 7% in 2015-2021, about zero since 2022.
- For hitters with 150+ PA ahead of the pitcher it is nearly everything: 0.86 of 1.12 gift runs (fit, 176 hitter-seasons), 0.92 of 1.18 (test, 36). Largest: Mike Matheny 2003, 3.49 of 3.78; Rey Ordóñez 2001, 3.02 of 3.25.
- The other 93% is "respect": walks he gets because he is feared. That part repeats (year to year r 0.48) and it **travels**: 0.50 for hitters who stayed, 0.35 for the 1,182 who changed clubs.

**Natural experiment, universal DH 2022** (slot 8, NL clubs against AL clubs, bootstrap over hitters):

| Per PA | AL before | AL after | NL before | NL after | Difference in differences |
| --- | --- | --- | --- | --- | --- |
| Ordered walks, 2021 vs 2022 | 0.0024 | 0.0018 | 0.0151 | 0.0013 | −0.0133 (−0.0169, −0.0104) |
| Ordered walks, 2018-19+21 vs 2022-23 | 0.0024 | 0.0017 | 0.0168 | 0.0011 | −0.0150 (−0.0174, −0.0129) |
| Other walks, 2021 vs 2022 | 0.0745 | 0.0702 | 0.0775 | 0.0719 | −0.0013 (−0.0137, +0.0119) |
| Table credit from ordered walks (runs), 2021 vs 2022 | 0.0006 | 0.0003 | 0.0027 | 0.0002 | −0.0023 (−0.0030, −0.0018) |
| Placebo slot 6, ordered walks, 2021 vs 2022 | 0.0023 | 0.0030 | 0.0044 | 0.0020 | −0.0031 (−0.0054, −0.0012) |

The slot-6 placebo is not zero: slot 6 sat two places ahead of the pitcher and in front of the weakest hitters. It is a fifth the size. In runs the slot-8 effect is 1.2 per 500 PA.

**Player-level test (portability).** Hitters with 100+ PA ahead of the pitcher in 2019 and 2021 and 200+ PA in 2022-23 (30 hitters), against 176 hitters almost never ahead of a pitcher. Per 600 PA:
- Old rule (table credit for ordered walks): −0.76 runs (−0.94, −0.59); comparison −0.07 (−0.16, +0.01).
- New rule (the part the hitter keeps): +0.14 (0.07, 0.21); comparison −0.04.
The old rule's credit vanished when only the man behind him changed. Stated assumption: the hitter is the same hitter across the rule change. That favours stable components, so the evidence is the old rule's drop, not the new rule's flatness.

**1d, 1e. Pitched around?** Same hitter, same season, starters only, batting 8th with the pitcher next against batting 6th or 7th (457 hitter-seasons, 1998-2021). Other walks −0.001 per PA (−0.004, +0.002): no semi-intentional walk effect. Strikeouts −0.0105 (−0.0151, −0.0056). Extra-base hits +0.0034 (0.0002, 0.0067). RE24 when pitched to **+0.012 per PA (0.007, 0.018)**; innings 1-5 only +0.015; bases empty only +0.008 (0.003, 0.013). That is 4 to 5 runs per 450 PA, far more than the walks. I could not find the cause. It is not pinch hitters (excluded) and not the late-inning bullpen (innings 1-5 shows it). It could be pitchers easing up or challenging the 8-hitter, or managers batting a hitter 8th on days that suit him. The 2022 check on the same 30 hitters is too noisy to settle it (−2.2 runs per 600 PA, −7.1 to +3.1). This is a lead, not a finding.

**Conservation rule proposed.** Per ordered walk, the table credit splits three ways on the batting side and the same amounts mirror on the defence:
1. *His bat*: his own level in that state. Stays with the hitter; charged to the pitcher.
2. *Respect*: the walk he would draw with an average hitter behind him. It travels with him, so by the owner's forced-error logic (the fear is his) it stays with the hitter. On the defence it is the manager's order, not the pitcher's pitch: move it from the pitcher to a named **manager line** (non-player).
3. *On-deck part*: the extra walks the man behind him caused. Context, neutralised like a park on the batting side. On the defence it also goes to the manager line.
Nothing is added: team totals including the manager line are unchanged; the players' sum changes by the manager line. Not given to the next hitter: he is not rewarded for being weak.

**Team accounting (full season, per stint; lab's WAR v2 totals from `agents/outliers/scratch/teams.parquet`).** Taking the walk line out of the players moves a team's total by SD 0.26 wins (fit) and 0.20 (test). Typical miss, old → new: against N2x 2.091 → 2.090 (fit), 2.016 → 1.981 (test; difference −0.035, interval −0.054 to −0.013); against N0 2.917 → 2.909, 2.848 → 2.852; against actual wins 4.457 → 4.485 (+0.028, interval 0.005 to 0.052), 4.896 → 4.912. No consistent change, as expected: a team test cannot judge this, and I do not report it as "does not matter".

**Strongest case against.** (1) The realized cost of a walk uses the table for the counterfactual, and managers walk hitters when they know something the model does not (platoon, a tired pitcher), so "the walk cost 0.08" is an upper bound on the manager's error. (2) "Respect" staying with the hitter is a judgment; the SOC1 proposal [read: `agents/r3-social/RESULT.md`] sends all of the gift to the manager. The travel result (0.35 across clubs) supports keeping it with the hitter; the alternative is defensible. (3) FanGraphs leaves intentional walks out of its batting weights [memory], so for one site this is partly not new.

**Fan site.** On a hitter's page: "Walked on purpose 36 times. Worth 8.3 runs by the book: 3.8 for his bat, 4.6 because nobody would pitch to him." On a manager's page: "Free passes ordered: 44. Cost: about 4 runs."

### Idea 2. Infield in

**Definition.** Savant's `if_fielding_alignment == "Strategic"` on a ground ball with a runner on third and under two outs. The flag is the right one: it is set on 7 to 10% of grounders with no runner on third, 33% with a runner on third, 72% with a runner on third in the 7th or later within a run.

**Play-level, independent measurement (2023-2025; 3,219 Strategic and 4,520 Standard grounders; bootstrap over games; same outs, same other runners, close-and-late flag in the model).**
- Hit rate +0.076 (0.050, 0.099) with expected hit rate from exit speed and angle held fixed. Raw: 0.329 against 0.254.
- Runner on third scores −0.220 (−0.246, −0.196) with exit speed and the runner's sprint speed held fixed. One foot per second of runner speed is worth +0.015: the alignment is worth fourteen feet per second.
- Run value to the offence +0.086 per grounder (0.067, 0.107). The defence gives up runs on average to stop *the* run; it is a win-probability trade.

**Retrosheet proxy, 28 seasons (7th or later within a run, against a margin of 4+).** Runner scores −0.140 (fit), −0.136 (test). Hit-rate difference in differences +0.003 (−0.012, +0.017) in 1998-2014 but +0.050 (0.032, 0.070) in 2015-2025. The hit cost is clear only in the recent seasons; the earlier probe's +0.030 [read: `agents/r3-social/RESULT.md`] mixed the two.

**Size and who holds it.** About 2,800 such grounders a season in the league; a regular runner sees five. Against a baseline that knows the alignment:
- Runner on third: SD 0.085 runs a season, largest 0.41. 2025: most over-credited by the blind baseline Corbin Carroll −0.41 (18 chances, 28% infield in); most under-credited Pete Alonso +0.25, Jacob Wilson +0.21.
- Batter: SD 0.16, largest 0.78. The batter holds twice what the runner does (the cheap hit).
- Fielding team: about 36 infield-in grounders a season, about 3 runs of run expectancy given up by the choice; between-team SD 0.6 runs. A team's share repeats (r 0.41, 60 pairs).
- Player-level check: among 411 runner-seasons with 8+ chances, score rate against share of chances with the infield in: r −0.195. The blind baseline does debit the runner for the defence's choice.

**Conservation.** Batter's hit bonus and runner's hold debit are measured against a baseline for the same state and alignment. The difference goes to the fielding side's manager line, not to the infielders.

**Against.** Under a run for everybody. It only earns its place because it is a clean, signed bias and because the alignment field makes the fix one line. Three seasons of the flag; nothing before 2023 without the proxy.

**Fan site.** A play note, not a stat: "Infield in: 33% hit, 54% the run scores. Back: 25% and 72%."

### Idea 3. Holding runners buys double plays

**Definition.** Hold trait H for a pitcher-season: steal attempts of second per chance (runner on first, second open), minus what those same runners attempt against all other pitchers. Negative is a good hold. SD 0.040; correlation with the pitcher's own H in his other seasons 0.635 (3,585 pitcher-seasons). The predictor is H from his **other** seasons.

**Result (effect on probability per unit of H; bootstrap over pitchers; controls: outs, other runners, hands, speed proxies for batter and runner).**

| Outcome | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| Double play per grounder (163,079 / 78,993 grounders) | −0.141 (−0.232, −0.032) | −0.025 (−0.167, +0.100) |
| Same, with "runner going on the pitch" in the model | −0.084 (−0.176, +0.028) | +0.042 (−0.094, +0.167) |
| Runner going on the pitch | +0.196 (0.136, 0.254) | +0.209 (0.173, 0.248) |
| First to third on a single | +0.289 (0.175, 0.394) | +0.105 (−0.035, +0.249) |
| Scores from first on a double | −0.108 (−0.294, +0.071) | −0.020 (−0.257, +0.214) |

- Savant 2023-2025 (20,413 grounders, 492 pitchers) with exit speed, direction and both sprint speeds: −0.069 (−0.290, +0.128).
- The earlier probe's four-point gap between quartiles [read: `agents/r3-social/RESULT.md`] does not hold. Right-handers 2010-2025 by same-season H: 36.2%, 34.9%, 34.6%, 34.5%. By other-season H: 35.6%, 35.2%, 34.3%, 35.0%. Left-handers show nothing.
- The one robust thing: pitchers who are run on have the runner moving on more grounders, and that is the whole double-play effect in the fit seasons. It is the steal channel the lab already valued near zero (`IDEAS.md` A17).
- Size at face value (averaging the two periods): SD 0.13 runs per pitcher-season, largest 0.5. 2025: José Soriano +0.37, Mitchell Parker +0.31, David Peterson +0.29; Edward Cabrera −0.37, Sandy Alcantara −0.32, Drew Rasmussen −0.27.
- Follows-the-pitcher test: only 11 qualifying movers; no information.

**Conservation (if anyone books it).** From the infielders' conversion credit on those double plays to the pitcher. Not recommended.

**Verdict.** Refuted by the protocol's own rule: the held-out interval covers zero and the effect goes through "runner going". First-to-third on singles is the better lead (fit clear, test same sign).

### Idea 4. Third-base coach line

**Definition.** Chances: runner on second and a single to the outfield (121,148); runner on first and a double (70,844); runner on third and an outfield fly out with under two outs (44,397). About 280 per team-season. "Send" = scored or thrown out. Baseline: league send rate for the same chance type, outs, fielder, hit type, depth and side, re-centred each season. Runner's own tendency: his send rate above baseline in his **other** team-seasons. Club effect: what is left. Coach: the listed third-base coach (785 of 840 team-seasons; 40 had more than one).

**Results.**
- A runner's send rate above baseline tracks his sprint speed: r 0.59 (1,517 runner-seasons, 2016-2025); +5.1 points per foot per second.
- The roster part of a club's send rate repeats year to year at r 0.73 (fit), 0.66 (test).
- Club effect with the runner removed, year to year, all seasons: same coach r 0.16 (0.08, 0.26; 454 pairs); coach changed 0.09 (−0.04, 0.22; 234 pairs); difference 0.07 (−0.09, +0.22). In the test seasons alone 0.22 against 0.03.
- **Follows the coach** to a new club (49 coaches, 124 club pairs, 250+ chances each): r 0.11 (−0.08, 0.31). **Follows the club** under a different coach: r 0.11 (0.03, 0.17). The coach explains no more than the club does.
- Outs per send, runner removed: not repeatable at all (r −0.04 same coach).
- Movers (903 runner pairs with 15+ chances for two clubs in adjacent seasons): his change regressed on the two clubs' difference, slope 0.17 (0.02, 0.32). Runners who stayed, against their club's own year-to-year change: 0.24. So about a fifth of a runner's send rate is his surroundings (hitters behind him, park, coach), four fifths is him. Assumption stated: the runner is the same runner in both seasons; that favours "runner".
- Value: the repeatable club spread under the same coach is 1.35 points of send rate, at most 1.7 runs a team-season if an extra send is worth an average send. The repeatable SD of *runs* on these chances is 2.2 with the same coach and 2.8 with a new one: it is the roster.
- Break-even: sends succeed 93 to 98% of the time and would pay at 47 to 91% depending on outs. That is the old finding that coaches look cautious [memory]; it says nothing about which coach, and the held runners are not the ones who were sent.
- 2025 club effect on send rate: most cautious Yankees −10.3 points (coach Luis Rojas), Blue Jays −4.3, Mariners −3.4; most aggressive Tigers +6.4 (Joey Cora), Marlins +1.9, Cubs +1.6.
- Team accounting: the lab's miss against N2x correlates −0.26 (fit) and −0.27 (test) with a club's runs on send chances, +0.14 and +0.09 against N0, and 0.00 and −0.02 against actual wins. That is the target's arithmetic (BaseRuns does not see advancement on hits), not a coach.

**Conservation (if booked).** Out of the runners' advancement credit, chance by chance, to a named non-player line. If the whole raw club effect were given to coaches, the largest runner-season would move 2.1 runs; SD 0.26.

**Verdict.** By the protocol's rule (same-coach r under 0.2 on the fit seasons: it is 0.14; follows-the-coach interval covers zero) the coach line is not supported. It cannot be called refuted: the test-season contrast (0.22 against 0.03) and the mover slope leave room for a club-level effect of up to about 1.5 runs a season. I would not take anything from runners for it.

**Fan site.** A club card, labelled as a habit not a value: "Sends: Tigers wave home 6 points more often than the league on the same hits."

## Threats

- **Next hitter is the lineup card.** Late in games the pitcher's slot is often pinch-hit for; the card overstates how weak the next hitter will be. This dilutes 1a and 1c and would make walks ahead of the pitcher look better for the defence than they were only if pinch hitters were then used, which the realized-runs rows already include.
- **Quality uses the same season.** A hitter's "own level" comes from his other games that season. It is reflective, not a projection, but it is noisy for part-timers; the kept part for a 100-PA hitter is mostly noise. The unshrunk version is used for credit, the shrunk version for the model; they differ.
- **State model coefficients are noisy** in rare states (24 states × 3 terms). The pooled test slope is fine (0.96); single-state values should not be read.
- **Gift repeatability (r 0.42) is partly the hitter's quality**, which is why I split respect from the on-deck part. The split depends on a logistic model that over-predicts walks after 2015.
- **1e (hitting better ahead of the pitcher)** is one unplanned contrast found while testing something else. Treat as exploratory.
- **Infield in.** "Strategic" also covers other special alignments; with a runner on third and under two outs it is mostly infield in, but not only. Alignment is chosen with the hitter and runner in mind, so the hit-rate effect could include who was batting; expected hit rate from contact is controlled, speed of the batter is not.
- **Hold trait.** Runner speed is proxied by his own attempt rate before 2016. The run value of a double play (0.98) compares double plays with all other grounders including hits, so the 0.13-run SD is an overestimate.
- **Coach identity is by season**, not by game; mid-season changes are assigned to the longest-serving coach. Coach changes come with manager and roster changes, so "coach changed" is not a clean contrast. Opposing outfield arms are not in the model (they average out over a club's season but not perfectly).
- **Coding risk.** One analyst, no second implementation. The on-deck gap and the slot-8 walk rates match two earlier agents' independent probes within their intervals; the double-play quartiles do not match r3-social's, and I could not check why (their sample was 162 right-hander seasons; mine is 542 because I require 40 grounders, not 120 chances).

## Next

1. **Put the walk split to the owner**: does "respect" stay with the hitter (my reading of the forced-error rule) or go to the manager with the rest? Then wire it into the WAR as a switchable, conserving step with a manager line; the code here produces every per-walk amount.
2. **Chase 1e.** Pitch-level data for 2021 (the last season with pitchers hitting) would show whether the 8-hitter sees more strikes or slower fastballs with the pitcher on deck. If real, it is a context several times larger than the walks, and it ended in 2022.
3. **Weak next hitters today.** The on-deck part is near zero since 2022 on average, but the model's next-hitter term is not zero. A per-walk "who was behind him" note is cheap.
4. **Infield in**: add the alignment to the runner-advancement and batter baselines for 2023 on (one extra cell). No further testing needed.
5. **Coach**: game-level coach data (MLB Stats API game feeds list coaches; a download the lead would have to approve) would fix the mid-season problem and allow a within-season before-and-after test. Low expected value.
6. **First to third on singles against the pitcher's hold** is the one piece of idea 3 worth a second look, with the runner-going flag from pitch strings and Savant lead distance if it becomes available.
