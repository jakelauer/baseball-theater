# Manager effects: do manager choices explain the residuals, and is a manager WAR warranted?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Code in this folder, run from the worktree root in this order: `managers.py`, `verify_api.py`, `resid.py`, `dec.py`, `analyze.py 1`, `analyze.py 2`, `analyze.py 5`, `extra.py`. Tables in `results/`.

## Summary (max 250 words; the lead reads this first)

**No manager WAR is warranted by this data. A manager decision ledger is.**

- **The gaps do not follow managers.** 783 manager-seasons (141 managers, 1998-2025 without 2020). The manager share of "actual minus credited wins" is 0.0 wins a season (interval 0 to 1.0); of "neutral expected minus credited wins", 0.15 (0 to 0.5). When a manager changes clubs (70 moves) his old gap does not come with him: r −0.05 (−0.32, +0.20) and +0.03 (−0.22, +0.24). The gaps persist a little with the *club*.
- **Some habits are real and travel:** intentional walks (r 0.44 across clubs), pinch-hitting (0.25), late defensive substitutions (0.35), steal attempts (0.26). Lineup order, rest days, platoon share and bullpen leverage matching track the roster.
- **The habits are worth little.** The part of decision value that follows the manager: SD 0.12 wins per team-season, largest 0.44. Upper bound for all nine valued families: about 0.5 wins.
- **Decisions do not explain the residuals.** Fit 1999-2014, tested 2015-2025: 0% of the actual-wins gap (−4% to +4%). An apparent 7% of the expected-wins gap falls to 0.3% once roster quality is removed.
- **Managers are fired after bad luck.** The season before a change both luck steps are negative (−0.7, −0.8 wins). Afterwards the team wins 1.75 more than similar teams that kept their manager; 1.3 of that is credited player performance.
- Bullpen leverage matching is the one "wins nobody holds" item: r 0.14 with the run-distribution step, 0.33 wins SD, not a manager trait.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| M1 The same managers show up in the actual-minus-credited gap | refuted | Manager SD 0.01 wins/162 (95% 0 to 1.0), likelihood-ratio p 0.50; mover r −0.05 (−0.32, +0.20), n 70; 7 managers beyond 2 SD against 3.7 by chance (95th percentile of chance: 7) |
| M2 The same managers show up in the neutral-expected-minus-credited gap | refuted as a manager effect; it is a club effect | Same manager and club next season r 0.31, but mover r +0.03 (−0.22, +0.24); the club keeps it after he leaves, r 0.27 (0.08, 0.47); manager SD 0.15 (0 to 0.5) |
| M3 The two luck steps (run distribution; sequencing) carry a manager effect | refuted | Manager SD 0.01 (0 to 0.75) and 0.18 (0 to 0.5); mover r −0.20 and +0.02 |
| M4 Biggest-miss teams share managers (owner's outlier method) | refuted for actual wins; club effect for expected wins | Top/bottom tenth of the actual gap: 42 and 39 shared-manager pairs against 36 by chance (p 0.20, 0.32). Expected-wins gap bottom tenth: 78 against 36, but the same seasons share *franchises* just as strongly (155 against 98) |
| M5 Decision habits follow the manager to a new club | supported for four habits | Intentional-walk value r 0.44 (0.25, 0.60); pinch-hit value 0.25 (0.09, 0.41); defensive subs with a lead 0.35 (0.14, 0.56); steal-attempt rate 0.26 (0.04, 0.44) |
| M6 Lineup order, rest days, platoon share, bullpen leverage matching are manager traits | not shown | Mover r −0.06, +0.03, +0.18 (−0.09, +0.43), −0.08; all stay with the club at least as strongly |
| M7 Decision value is large enough to matter in wins | refuted | Manager-following part: SD 0.12 wins per team-season, max 0.44. Cross-club covariance of total decision value: 3.4 runs SD (interval below zero to 5.4) |
| M8 Decisions explain the residuals out of sample | refuted | Actual gap: test R² −0.002 (−0.04, +0.04). Expected gap: 0.07 (0.02, 0.12), falling to 0.003 (−0.03, +0.04) after removing roster quality. Biggest misses: 3% |
| M9 Bullpen leverage matching explains part of the run-distribution step | supported, small | r 0.15 fit, 0.14 (0.03, 0.25) test; adding it at face value lowers the typical miss from 4.87 to 4.84 wins |
| M10 Managers are fired after bad luck | supported | Season before a change: run-distribution step −0.72 (−1.26, −0.18), sequencing step −0.76 (−1.17, −0.35); n 177 changes |
| M11 A new manager adds wins beyond what his players are credited with | not shown | Change minus matched no-change teams: actual-minus-credited +0.23 (−0.45, +0.91); wins +1.75 (0.28, 3.26), of which credited player performance +1.28 (−0.08, 2.69) |
| M12 A full manager WAR is warranted | refuted on this evidence | Everything above. A decision ledger with uncertainty is supported instead |

## Details

### Terms

- **Manager-stint**: one manager's games with one club in one season. Mid-season changes split the season by game.
- **Credited wins**: a replacement team plus the v2 WAR earned in those games, per 162 games (war-v2's code, imported). Nothing a player earned elsewhere is counted.
- **Gap A** = actual wins − credited wins. **Gap E** = neutral expected wins (BaseRuns+ with park and schedule removed, target-principles' code) − credited wins. **L1** = actual − PythagenPat (run-distribution step). **L2** = PythagenPat − BaseRuns+ (sequencing step). A = L1 + L2 + park-and-schedule + E exactly (checked).
- All gaps are centred on each season's mean. `A_adj` and `E_adj` also remove a straight line on credited wins fitted on 1998-2014, because the credited total is over-spread (good rosters get negative gaps) [read: agents/war-v2/RESULT.md].

### Manager identities

- Retrosheet's `gameinfo.csv` on disk has no manager column (checked the header).
- 1998-2016: Sean Lahman's baseballdatabank `Managers.csv`, one file from `raw.githubusercontent.com/seanlahman/baseballdatabank` (the Chadwick Bureau copy now returns 404). Licence: Creative Commons Attribution-ShareAlike 3.0 [memory; the repository's README was not retrievable]. The raw file is in `scratch/` only. That table stops at 2016.
- 2017-2025: typed in from memory [memory], in `managers.py`. The 21 mid-season changes are placed by the outgoing manager's won-lost record, and all 21 records match the team's cumulative record at that game. A sample of 36 team-dates was checked against the public MLB Stats API (36 requests, 3.5 s apart): 32 matched outright; the 4 others are not errors (two dates fall before a last-week firing; one name carries "Jr."; one is Tony La Russa's 2022 medical leave, where the API lists La Russa and I use the acting manager, Miguel Cairo).
- Acting managers during medical leave are treated as the manager (Cleveland 2021, White Sox 2022, Angels 2025). Lahman credits a few of these differently before 2017; not audited.
- Result: 930 stints, 173 managers, 840 team-seasons. Analyses use stints of 100+ games outside 2020: 783 stints, 141 managers.

### 1. Are the same managers in the gaps?

Three designs, each with a pair count: same manager and club in consecutive seasons (569 pairs), same club with a new manager (162), same manager at his next club (70 moves; three-season averages on each side).

| gap (wins per 162) | SD | stays, same club | new manager, same club | manager moves (3-season means) | club keeps it after he leaves | manager SD, maximum likelihood (95%) |
| --- | --- | --- | --- | --- | --- | --- |
| A actual − credited | 4.64 | 0.16 (0.08, 0.24) | 0.21 (0.03, 0.38) | −0.05 (−0.32, 0.20) | 0.01 | 0.01 (0, 1.0) |
| E expected − credited | 2.06 | 0.31 (0.23, 0.38) | 0.19 (0.04, 0.34) | 0.03 (−0.22, 0.24) | 0.27 (0.08, 0.47) | 0.15 (0, 0.5) |
| L1 run distribution | 4.03 | 0.09 (0.01, 0.17) | 0.09 (−0.06, 0.23) | −0.20 (−0.45, 0.06) | −0.07 | 0.01 (0, 0.75) |
| L2 sequencing | 3.06 | 0.11 (0.02, 0.20) | 0.13 (−0.02, 0.27) | 0.02 (−0.21, 0.25) | 0.16 | 0.18 (0, 0.5) |
| A, roster removed | 4.62 | 0.16 | 0.20 | −0.06 (−0.33, 0.20) | 0.00 | 0.01 (0, 1.0) |
| E, roster removed | 1.93 | 0.26 | 0.14 | 0.00 (−0.24, 0.20) | 0.20 (0.02, 0.38) | 0.00 (0, 0.25) |

- The variance model splits each gap into manager, franchise, franchise within a seven-year block (a stand-in for a front-office era) and noise. Written in numpy; intervals from the likelihood profile on a 0.25-win grid. Franchise and block SDs: A 0.78 and 1.22; E 0.56 and 0.71. Noise: A 4.4, E 1.8.
- **The block matters.** With manager and franchise only, the manager SD looks like 0.63 (A) and 0.47 (E). A long-serving manager and his club's era are the same seasons. Only the movers can separate them, and the movers say the club.
- Regression on the 70 moves, new-club gap on (his old-club gap, the new club's gap before he came): A 0.01 (−0.23, 0.24) and 0.20 (−0.03, 0.36); E −0.03 (−0.22, 0.16) and 0.21 (0.05, 0.41).
- **Survivorship check.** A manager's first three seasons against his later seasons (77 managers): A r 0.06 (−0.17, 0.28); E 0.08 (−0.17, 0.32).
- **Chance check.** Manager labels shuffled among stints within three eras, 1,000 times. Managers with 3+ seasons (87): beyond 2 SD on A, 7 observed, 3.7 by chance (95th percentile 7). On E, 13 against 3.8. On L1, 4 against 3.9. The E excess is the club effect above; it does not move with the manager.
- **Names** (`results/manager_residual_leaders.csv`). By raw mean of A: lowest Alan Trammell, Bob Geren, Grady Little, Kevin Cash (−4.6 a season over 10 seasons, z −3.2), Buddy Bell; highest John Russell, Jeff Banister, Derek Shelton, Fredi González, Phil Garner. After shrinkage every one is 0.00, because the fitted manager variance is zero. Cash has never changed clubs, and Tampa Bay sits in the bottom tenth of A in 8 seasons, so his number cannot be told apart from his club's.
- **Outlier method** (top and bottom tenth of each gap, 79 team-seasons each; `results/summary_extra.json`). Counted: pairs of outlier seasons that share a manager, against shuffled labels. A: 42 and 39 against 36 expected. L1: 28 and 27 against 35 (fewer than chance). E, bottom tenth (credited above expected): 78 against 36, led by Mike Scioscia (7), Joe Torre (6), Ron Gardenhire (5), Terry Francona (5). The same seasons share franchises just as much (Minnesota 9, Yankees 8, Angels 7; 155 pairs against 98). These are long-run strong clubs and the over-spread of the credited total.

### 2. Decisions measurable from play-by-play

Each valued family is in runs per 162 games, centred on the season-and-league mean (pitchers batting changes bunts, walks and pinch hitters). Player quality always comes from the prior season. The realised outcome of the decision is never used.

- Reused from game-ledger (its code and tables): bunts, intentional walks, steal attempts, pinch hitters, starter left in a third time through the order, reliever appearances with leverage at entry [read: agents/game-ledger/RESULT.md].
- New here (`dec.py`):
  - **Platoon, batting**: plate appearances with the platoon advantage, minus what the same hitters and the same opposing-pitcher mix would give if lined up independently. Value per advantaged plate appearance: 0.027 runs, measured within hitters on 1999-2014.
  - **Platoon, relief**: relievers' same-handed batters faced, minus the league rate for relievers of that hand.
  - **Lineup order**: plate appearances handed to better hitters. League plate appearances per game by slot (4.71 for the leadoff slot down to 3.83 for ninth) times each starter's prior-season runs per plate appearance, minus the same nine in random order. This is the plate-appearance part of lineup value only. No Markov simulation was built.
  - **Bullpen leverage matching**: (leverage at entry − 1) × batters faced × (team's average reliever quality − his quality).
  - Rates with no run value attached: defensive substitutions (a position player whose first appearance is in the field in the 7th or later), the same with a lead, starter batters faced, share of games started by the eight most-used position players (rest), lineup efficiency.

"Mover r" is the same manager's three-season average at one club against his next club (67 moves from 1999 on). "Manager coefficient" is from regressing the new-club value on his old value and the new club's value before he came. "Manager SD" is the square root of the covariance of his value across two clubs (negative means the covariance was negative).

| family | SD, runs/162 | odd/even r | next season, same club | new manager, same club | mover r (95%) | manager coefficient (95%) | manager SD, runs (95%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Intentional walks | 2.0 | 0.47 | 0.51 | 0.07 | 0.44 (0.25, 0.60) | 0.43 (0.23, 0.65) | 1.0 (0.7, 1.3) |
| Pinch hitters | 2.1 | 0.57 | 0.49 | 0.12 | 0.25 (0.09, 0.41) | 0.21 (0.05, 0.40) | 0.9 (0.6, 1.2) |
| Bunts | 1.0 | 0.38 | 0.37 | 0.07 | 0.24 (−0.02, 0.46) | 0.24 (−0.03, 0.47) | 0.4 (−0.1, 0.5) |
| Steal attempts | 1.6 | 0.72 | 0.26 | 0.16 | 0.00 (−0.20, 0.23) | 0.00 (−0.14, 0.14) | 0.1 (−0.5, 0.5) |
| Starter left in | 7.8 | 0.97 | 0.52 | 0.47 | 0.12 (−0.16, 0.42) | 0.09 (−0.12, 0.34) | 2.5 (−2.7, 4.4) |
| Lineup order | 1.5 | 0.99 | 0.37 | 0.18 | −0.06 (−0.28, 0.17) | −0.04 (−0.33, 0.21) | −0.3 (−0.6, 0.4) |
| Platoon, batting | 2.9 | 0.78 | 0.59 | 0.37 | 0.18 (−0.09, 0.43) | 0.24 (−0.05, 0.51) | 1.0 (−0.6, 1.5) |
| Platoon, relief | 1.5 | 0.70 | 0.55 | 0.28 | 0.11 (−0.13, 0.32) | 0.10 (−0.12, 0.36) | 0.4 (−0.4, 0.7) |
| Bullpen leverage matching | 3.5 | 0.74 | 0.23 | 0.05 | −0.08 (−0.27, 0.15) | −0.07 (−0.29, 0.14) | −0.7 (−1.3, 0.9) |
| **All nine** | 10.5 | 0.87 | 0.50 | 0.45 | 0.15 (−0.14, 0.40) | 0.13 (−0.10, 0.38) | 3.4 (−2.5, 5.4) |

Rates (mover r): intentional walks per game 0.41 (0.20, 0.59); steal attempts 0.26 (0.04, 0.44); bunts 0.17 (−0.08, 0.40); pinch hitters 0.22 (−0.02, 0.44); defensive subs 0.32 (0.08, 0.53), with a lead 0.35 (0.14, 0.56); starter batters faced 0.20 (−0.07, 0.43); third-time-through rate 0.24 (−0.05, 0.48); regulars' start share 0.03 (−0.18, 0.26); lineup efficiency −0.05 (−0.21, 0.18). Full table: `results/decision_families.csv`.

Reading it:
- Odd/even reliability says a number measures something real in that season. It does not say whose it is. "Starter left in" and "lineup order" are near 0.97 to 0.99 and still do not follow the manager: they measure the rotation and the hitters.
- "All nine" persists with the club under a new manager (0.45) almost as well as under the same one (0.50). It correlates 0.49 with credited wins. It is mostly roster.
- The steal *rate* travels (0.26) but steal *value* does not (0.00): the manager decides how often to run; the runners decide whether it pays.
- game-ledger found the chance of a starter going a third time through follows the new team (slope 0.49) [read: agents/game-ledger/RESULT.md]. That was a pitcher-moves test. My manager-moves test on the same habit gives 0.24 (−0.05, 0.48): same direction, not settled.

### 3. Do decisions explain residuals?

Linear regression of each gap on the decision measures, fitted on 1999-2014 (461 stints), scored on 2015-2025 (293). "Biggest misses" are the 44 test stints with the largest absolute A.

| gap | predictors | R² fit | R² test (95%) | R² test, biggest misses |
| --- | --- | --- | --- | --- |
| A | nine families | 0.041 | −0.002 (−0.043, 0.040) | 0.027 |
| A | one total | 0.000 | −0.001 | −0.002 |
| A | twelve rates | 0.048 | −0.047 (−0.134, 0.024) | 0.073 |
| E | nine families | 0.057 | 0.070 (0.022, 0.116) | 0.061 |
| E | one total | 0.031 | 0.059 (0.024, 0.091) | 0.086 |
| E | twelve rates | 0.091 | 0.009 (−0.062, 0.078) | −0.023 |
| L1 | nine families | 0.082 | −0.033 (−0.096, 0.028) | 0.009 |
| L1 | twelve rates | 0.087 | −0.109 | 0.064 |
| L2 | nine families | 0.023 | −0.020 (−0.051, 0.010) | −0.011 |
| L2 | twelve rates | 0.046 | 0.021 (−0.030, 0.074) | 0.045 |

- The only held-out hit is E. Its coefficient on total decision value is **negative** (−0.33). Decision value tracks roster quality (r 0.49 with credited wins), and strong rosters have negative E because the credited total is over-spread. With roster quality removed first, the test R² is 0.009 (−0.003, 0.020) for the total and 0.003 (−0.031, 0.038) for the nine families. It was the calibration problem again, not managers.
- Taking decision wins at face value (coefficient 1) makes every gap worse: A 4.87 → 5.10, E 2.00 → 2.43. That is expected: the outcomes of these decisions are already in the players' credited runs.
- Bullpen leverage matching against L1: r 0.15 (0.05, 0.24) fit, 0.14 (0.03, 0.25) test. About 2% of that step. It agrees with game-ledger's 0.10 to 0.14.

### 4. Conservation design

Two kinds of manager value, which must not be mixed.

**(a) Moves from players.** The outcome of the decision is already in some player's credited runs. A manager line takes its share out of those players, so the team total cannot change.

| decision | comes out of | decision value SD, wins | share that follows the manager | manager line SD, wins | largest team-season |
| --- | --- | --- | --- | --- | --- |
| Intentional walks | the pitcher (the walk and what follows are in his runs allowed) | 0.15 | 0.43 | 0.07 | 0.22 |
| Platoon, batting | hitters given the advantaged plate appearances | 0.31 | 0.24 | 0.07 | 0.24 |
| Starter left in | the starter and the relievers not used | 0.63 | 0.09 | 0.06 | 0.17 |
| Pinch hitters | the pinch hitter and the hitter replaced | 0.18 | 0.21 | 0.04 | 0.16 |
| Bunts | the batter | 0.08 | 0.24 | 0.02 | 0.07 |
| Platoon, relief | relievers | 0.15 | 0.10 | 0.01 | 0.05 |
| Steal attempts | the runner | 0.14 | 0.00 | 0.00 | 0.00 |
| Lineup order | hitters (more or fewer plate appearances) | 0.16 | 0.00 | 0.00 | 0.00 |
| **All moved** | | | | **0.12** | **0.44** |

- Rule used: manager line = (decision value above the league-typical choice) × (share that follows the manager across clubs, clipped to 0-1). The players' side loses the same amount. Largest change in any of 293 test team totals: 0.0 by construction (`extra.py`).
- Only the shares for intentional walks and pinch hitters have intervals that exclude zero. The others are point estimates.
- The player-level meaning is real even though it is small: a hitter used only with the platoon advantage has a line that partly reflects how he was used. That matters for "what does a team gain or lose with this player" more than for the manager.

**(b) Wins nobody holds in a context-neutral WAR.** Leverage (which reliever gets the big moments) is in no player's context-neutral credit. It shows up in actual wins, in the run-distribution step. A line here is *added outside* WAR; it is not a transfer. Size: 0.33 wins SD per team-season. Adding it at face value moves the typical actual-wins miss from 4.87 to 4.84. It does not follow managers (mover r −0.08) and barely repeats (0.23), so it is a team-season fact, not a manager skill.

### 5. Confounding

- **Good managers get good rosters.** Roster quality removed (`A_adj`, `E_adj`): same answers. No payroll data is on disk, so no payroll control.
- **Franchise and front office.** Within-club manager changes (162 pairs) and within-manager club changes (70) are the two columns of the table in section 1. The gap stays with the club. A front office that moves *with* a manager cannot be separated here.
- **Fired after bad luck.** 177 changes (new manager on opening day, or a change during the previous season) against 603 no-change pairs. The season before:

  | measure, wins per 162 | season before (95%) | season after | expected after, from no-change teams with the same "before" | difference (95%) |
  | --- | --- | --- | --- | --- |
  | Wins above 81 | −5.6 (−7.3, −3.9) | −1.8 | −3.5 | +1.75 (0.28, 3.26) |
  | Credited wins above 81 | −4.3 (−6.0, −2.6) | −1.7 | −3.0 | +1.28 (−0.08, 2.69) |
  | A | −1.27 (−1.91, −0.64) | −0.03 | −0.26 | +0.23 (−0.45, 0.91) |
  | L1 run distribution | −0.72 (−1.26, −0.18) | −0.28 | −0.01 | −0.27 (−0.88, 0.31) |
  | L2 sequencing | −0.76 (−1.17, −0.35) | +0.04 | −0.13 | +0.16 (−0.26, 0.56) |

  The no-change column is the placebo: it is what regression to the mean alone gives. Teams that change managers were unlucky by about 1.5 wins on the two luck steps, and that luck goes away whether or not the manager does.
- **Survivorship.** First three seasons do not predict later seasons (section 1).
- **Era.** Everything is centred by season; shuffles are within three eras.

### 6. Is a manager WAR warranted?

- **How big.** From the gaps: manager SD 0.0 to 0.15 wins a season, upper bounds 0.5 (expected-wins gap) to 1.0 (actual-wins gap). From measured decisions: 0.12 wins SD for the part that follows the manager; about 0.5 at the top of the interval for all nine families.
- **How persistent.** The gaps: not at all across clubs. Four habits: clearly.
- **Which decisions carry it.** Intentional walks and pinch-hitting; possibly platoon use and bunts.
- **Share of the team residual.** 0% of the actual-wins gap (−4% to +4%) and 0.3% (−3% to +4%) of the expected-wins gap once roster quality is out.
- **What a fan site can show honestly.** A manager decision ledger: counts and ex-ante run value for intentional walks, bunts, steals, pinch hitters, third-time-through, platoon share, defensive subs and bullpen leverage matching, each with its uncertainty, with two labels: "habits that have followed managers between clubs" and "mostly his roster". No single manager number. No ranking by team wins above credit.

### Theory rows for the lab's table

| theory | residual it targets | data used | share explained (interval) | status |
| --- | --- | --- | --- | --- |
| A manager skill sits in actual-minus-credited wins | A | manager stints, v2 per-game WAR | 0% of variance (0 to 5%: SD 0 to 1.0 of 4.6) | refuted |
| A manager skill sits in expected-minus-credited wins | E | same | 0.5% (0 to 6%); does not travel | refuted; club effect instead |
| A club or front-office-era effect sits in the gaps | A, E | franchise and 7-year blocks | A about 10% (SD 0.78 and 1.22); E about 19% (0.56 and 0.71); no intervals computed | supported as a lead, cause unknown |
| Measured in-game decisions explain the gaps | A, E, L1, L2 | nine valued families, twelve rates | A −0.2% (−4, +4); E 0.3% (−3, +4) after roster; L1 −3%; L2 −2% | refuted |
| Bullpen leverage matching explains the run-distribution step | L1 | reliever appearances, prior-season quality | about 2% (r 0.14; 0.03, 0.25) | supported, small, not a manager trait |
| Firing follows bad luck | L1, L2 before a change | 177 changes | −0.72 and −0.76 wins the season before | supported |
| A new manager adds uncredited wins | A after a change | 177 changes, 603 controls | +0.23 wins (−0.45, +0.91) | not shown |

### What was tried, and how many comparisons

- Six gap definitions × four designs (stay, successor, mover, variance model), plus the survivorship and chance checks.
- 22 decision measures × the same designs. With 22 mover intervals, about one would exclude zero by chance; six do (intentional walks as value and as rate, pinch-hit value, steal-attempt rate, defensive substitutions with and without a lead).
- 12 regressions in section 3 plus six follow-ups on E.
- Dropped: a Markov lineup simulation (not built; the plate-appearance model stands in); defensive substitutions and rest days are rates only, not valued.
- Not measurable from what is on disk: shift use before 2023 (Retrosheet has no alignment; Savant's alignment flags in the pitch files could give 2021-2025 only, not attempted); replay challenges (no public data on disk); mound visits; pitch-calling.

## Threats

- **Managers who never move.** The identification rests on 70 moves by 49 managers. Kevin Cash, Bobby Cox's late years and others cannot be separated from their clubs. A real effect of about 1 win for a handful of managers is inside the interval for A.
- **Stability assumption (owner's objection).** The mover tests assume a manager's effect is the same at both clubs. That biases toward stable traits, i.e. toward finding habits and against finding a skill that depends on the roster. Three-season averages on each side reduce, but do not remove, this.
- **What the gaps cannot see.** If a manager makes players perform better (preparation, health, effort, development), that is inside their credited WAR and invisible to every gap here. The event study hints at it (+1.28 credited wins after a change) but roster turnover arrives with a new manager, so it proves nothing.
- **2017-2025 identities are from memory.** All 21 mid-season splits reproduce the outgoing manager's record and 36 API checks agree, but 200-odd full-season rows were not individually checked. Acting-manager stints (medical leave) are a judgment call.
- **Decision baselines.** Values rest on game-ledger's ex-ante tables (fitted 1999-2014) and on prior-season quality; a manager who knows something the prior season does not (an injury, a hot matchup) is graded as wrong. Intentional-walk cost depends on the counterfactual (0.13 to 0.20 runs) [read: agents/adv-pitchlevel/RESULT.md].
- **Platoon baseline.** The batting baseline holds the roster's handedness fixed, but the front office builds the bench. The opposing manager's reliever choices are in the measure as noise.
- **Lineup model.** Plate appearances only; batting-order interactions are ignored.
- **Double counting.** None is introduced: nothing here is added to WAR. The leverage line is explicitly outside WAR.
- **Variance model.** The seven-year block is arbitrary; only that length was tried. Profile intervals are on a coarse grid. Franchise and block SDs have no intervals.
- **Coding risk.** v2 totals per game reproduce war-v2's typical misses (4.88 and 1.97 here on 100+ game stints; 4.90 and 2.02 there).

## Next

- **Follow the club effect.** The repeatable part of both gaps stays with the franchise. Candidates testable now: park factors that drift within a season block, the over-spread of credited wins at the extremes, organisation-level defence or catching not yet credited. This is where the residual is, not in the dugout.
- **Manager effect on players' own credit.** Player-level follow test: do hitters and pitchers beat or miss their own expected WAR when their manager changes, against the same players on teams that kept the manager? This is the only place a large manager effect could still hide.
- **Leverage as its own line.** Pair bullpen leverage matching with a reliever-level "context wins" line (outside WAR), since it explains a measurable 2% of the run-distribution step.
- **Shift and positioning 2021-2025** from Savant alignment flags, as a club habit; **replay challenges** would need a public challenge log.
- **Check the 2017-2025 manager table** against a published managers table when one with those seasons is available.
