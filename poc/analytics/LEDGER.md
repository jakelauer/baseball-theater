# The idea ledger (seed)

The lab's running list of ideas: what was claimed, what it must beat, how it would be tested, and what happened. This seed continues `poc/value-discovery/IDEAS.md` (the earlier study's ledger, about 200 rows), which stays the record for everything on WAR and credit. Ideas already dead there are not repeated here unless new data re-opens them; the last section lists them so nobody re-tests them by accident.

**Status:** proposed / pre-registered / promising (passed on validation data) / supported (passed on a frozen season) / failed / descriptive (true as history, no carry).
**Grade:** A to D and X, as defined in `PLAN.md` section 6.6.
**Data:** F = MLB game feed (BT holds it); R = Retrosheet; S = Savant-only columns (private repository); M = minor-league feeds (not held).

## Tested in this run

| ID | Lane | Claim | Competitor | Result | Grade |
| -- | ---- | ----- | ---------- | ------ | ----- |
| T1 | In-game | Batter-vs-pitcher history predicts the next meeting | Who is batting, who is pitching, hands | Carry 2%; gap 5 points (0, 9) | X (descriptive) |
| T2 | In-game | A hot or cold streak predicts the next plate appearance | Same | Carry 1%; nothing | X (descriptive) |
| T3 | Context | A batter's "clutch" split is his own | Same | Carry −1% | X |
| T4 | Context | Runners-in-scoring-position and home/away splits are personal | Same, with career memory and park | Gone against the tougher baseline | X |
| T5 | Context | A batter's own platoon split beats the league's | Same | Carry 3 to 8%; weak | D |
| T6 | Context | A pitcher's own platoon split is real | Same | Carry 12 to 16%; gap 15 to 20 points, held out | C (two baselines; own adversary only) |
| T7 | In-game | Times through the order | Same | 13 points (2nd look), 21 (3rd), held out; shrinking to 9 and 13 in 2023-2025 | C |
| T8 | In-game | A starter has his own third-time penalty | League penalty | Nothing | X |
| T9 | Pitch physics | Pitch-type matchup (his results by pitch group × this pitcher's mix) | Same baseline | 2 points on 2025, 10 on 2026 (−1, 21); carry changes sign | D (not established) |
| T10 | In-game | Pitcher's fastball speed today against his norm | Same baseline | 16 points on 2025, 31 on 2026 (12, 47) | C+ |
| T10b | In-game | Pitcher's whiff rate today against his norm | Same baseline | 11 on 2025 (−8, 28), 23 on 2026 (6, 39) | C |
| T10c | In-game | A fitted five-part stuff index beats pitch count, look and results so far | That set | 7 points on 2026 (−7, 24): failed its pre-registered test | X |
| T11 | In-game | Results so far today predict the rest of his outing | Batters faced, look, role | 36 points held out (pre-registered); 21 in close games with all controls | B− (pre-registered pass; post-hoc sizing) |
| T12 | In-game | It is his strikeouts today, not his hits allowed | Same | 17 points (11, 24) post hoc on Retrosheet; pre-registered for 2026 and passed: 24 (6, 40), placebo −4 | B |
| T13 | In-game | His previous outing predicts today | Same | 5 points (−2, 11) | X |
| T14 | Contact | Batter's last 25 batted balls: exit velocity against his norm | Same baseline | −3 on 2025, 4 on 2026; nothing | X |
| T15 | Swing and contact | 210 generated hitter measures add to next season beyond wOBA, xwOBA, K, BB, age | That set | Bat speed and 90th-percentile exit velocity keep their sign in three pairs (partial r about 0.1); error cut 1.6%, interval includes zero | C; not new |
| T17 | Swing and contact | Two-strike contact adds to next season (the earlier study's unchecked finding) | That set | Partial r −0.06, p 0.38 | X at season level |
| T16 | Pitch physics | 210 generated pitcher measures add to next season | That set plus fastball speed | 9 of 158 at p < 0.05 where chance gives 8; none survive | X as a batch |

## Proposed, by lane

Each is one line here; an idea becomes a full card (hypothesis, data, test, kill line, variants) when an analyst picks it up.

### 1. Pitch physics and arsenal shape

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| A1 | A pitch's value depends on its speed gap and movement separation from the same pitcher's fastball, beyond its own shape (P08) | F | Own-shape model | Pitcher-season error with and without pair terms |
| A2 | Movement that departs from what the pitcher's arm slot "should" produce (surprise movement) earns whiffs beyond raw movement | F (arm angle S) | Raw movement | Whiff rate per pitch type, next season |
| A3 | Consistency of release point within a game predicts walks later in that game | F | Balls per pitch so far | Rest-of-outing walk rate |
| A4 | A new pitch helps the old ones: results on existing pitches improve the season a pitcher adds one | F | Year-to-year norm for pitchers with no new pitch | Matched comparison; 2027 confirm |
| A5 | Fastball "ride" matters more at the top of the zone, so location-adjusted shape beats shape alone | F | Shape alone | Run value per 100, held-out season |

### 2. Sequencing and count leverage

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| B1 | Getting to two strikes and finishing are separate pitcher skills (the earlier study found the "count battle" repeats at 0.73 for hitters) | F | Strikeout rate | Do the two parts predict next-season strikeouts better than the rate? |
| B2 | First-pitch strike value differs by batter type; some pitchers waste it on hitters who do not swing first pitch | F | League first-pitch value | Runs per 100 first pitches, held out |
| B3 | The pitch after a foul with two strikes: pitchers who change speed do better than those who repeat | F | Two-strike putaway rate | Putaway rate conditional on the previous pitch |
| B4 | Pitchers have a predictable "when behind" pitch; predictability (entropy of pitch choice given count) costs runs. The earlier study found unpredictability does not pay overall; this asks only in hitter's counts | F | Overall entropy (dead) | Run value in 2-0, 3-1 counts |

### 3. Swing decisions and contact quality

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| C1 | Two-strike contact skill (the earlier study: +0.012 runs per two-strike plate appearance per SD, never adversarially checked) | F | Strikeout rate, xwOBA | Tournament: `whiff per swing | two strikes minus other` |
| C2 | Swing decisions against the pitcher's best pitch specifically | F | Chase rate | Next-season walk and strikeout rates |
| C3 | Damage on mistakes: results on middle-middle pitches as a separate trait from results on good pitches | F | xwOBA | Reliability, then added value |
| C4 | Exit-velocity floor (10th percentile on swings in the zone) says more about a hitter's bad days than average exit velocity | F | Average and 90th percentile | Tournament candidate |
| C5 | Bat speed held constant, squared-up rate predicts ageing: hitters who lose bat speed but keep contact quality age better | S | Age curve | 2027 confirm |

### 4. Fielding and positioning

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| D1 | After the shift limits, more fielder credit follows the player to a new team (P09) | F + S | One share for all eras | Movers before and after 2023 |
| D2 | First-step direction errors are a separate skill from range | S | Outs above average | Reliability |
| D3 | Catchers differ in how pitchers' strikeout rates change with two strikes (game-calling). The earlier study leaves a suspect here: 71% of a mover gap unexplained on the last pitch | F | Framing | Pitcher two-strike results with and without a catcher, same season |
| D4 | Outfielders who hold runners (deterrence) beyond kills: the earlier study supports arms, noisily | F | Assists | Advancement attempts against average for the ball and runner |

### 5. Baserunning and pressure

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| E1 | Lead distance and jump are the skill; sprint speed is the tool. Runner value per attempt given speed | S | Sprint speed | Steal success above expected |
| E2 | Under the 2023 rules steals pay more (earlier study: +0.040 runs per attempt); teams still under-run | F | Break-even | Attempts versus break-even by team, 2023-2027 |
| E3 | Going first to third is partly the batter's (where and how hard he hit it) | F | Runner 0.85 share | Per-play rule with batted-ball data |

### 6. Durability, workload and ageing

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| F1 | Fastball speed fade across a start predicts next-start results (P07) | F | Pitch count, rest | Next-start outcome |
| F2 | Skills age at different rates: swing decisions hold, bat speed goes, sprint speed goes first. Component ageing curves predict better than one curve | F, S | Single age curve | Next-season error by age band |
| F3 | Relievers used on consecutive days lose whiffs before they lose speed | F | Days of rest | Whiff rate on zero rest, within pitcher |
| F4 | September call-ups and expanded workloads: late-season fade is a trait for young starters | F, R | Innings total | First versus second half, by age and prior workload |

### 7. Decision quality

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| G1 | ABS challenge value is a repeatable skill (earlier study: reliability 0.3 to 0.7 on one season) (P10) | F | Overturn rate | 2026 → 2027, and movers |
| G2 | Managers pull pitchers on pitch count rather than on today's signs (T10-T12); hooks on signs beat hooks on count | F | Pitch-count hook | Rest-of-inning runs after the decision |
| G3 | Third-time-through avoidance: which clubs avoid it, and does avoiding it pay after the cost to the bullpen? (Earlier study: bullpen drain is a wash) | R, F | League penalty | Team-season runs |
| G4 | Pinch-hit decisions: the pinch-hit penalty is real `[memory]`; managers who pinch-hit more do not gain | R | Platoon advantage | Realised gain per pinch-hit decision |

### 8. Context and leverage

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| H1 | A believable platoon split for each pitcher (P13) | R, F | League split; raw split | 2027 frozen |
| H2 | Day or night, turf, roof, temperature as personal splits: expected dead by T4, test once to close the lane | R, F | Tougher baseline | Carry rate |
| H3 | Pitchers who lose more than the league from the stretch | F | League men-on penalty | True split with runners on |
| H4 | The third-time penalty depends on pitch mix: pitchers with three or more real pitches lose less | F | League penalty | Penalty by number of pitches over 15% usage |

### 9. Team construction and fit

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| I1 | Ground-ball pitchers gain more from good infields (defence-staff fit; earlier study: excluded only above 1 run a team-season) | F, R | Additive credit | Interaction term, with a power statement |
| I2 | Bullpens with varied looks (arm slots, pitch shapes) out-perform their parts | F | Sum of relievers | Team bullpen residual |
| I3 | Lineups that alternate handedness gain against relievers under the three-batter minimum | R, F | Sum of hitters | Late-inning runs, 2020 on |

### 10. Umpires and the ABS zone

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| J1 | Umpire fingerprint × pitcher style: who gains from which umpire (earlier study: umpire zone repeats at 0.60; schedule effect small) | F | Umpire average | Called-strike rate above expected by pitcher type |
| J2 | Under ABS challenges, which pitch shapes lose the most called strikes | F | 2025 called-strike rates | 2026 against 2025 by location and pitch type |

### 11. Development

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| K1 | Triple-A pitch and contact measures predict a debut season better than Triple-A results (P06) | M | Results-only translation | Debuts 2026-2027 |
| K2 | The early-signal watch: physical changes by 31 May predict the rest of the season (P05) | F | Early results | 2027 frozen |
| K3 | Second-year adjustment: rookies whose chase rate falls in their second half keep their gains | F | First-year line | Year-two error |

### 12. In-game state

| ID | Claim | Data | Competitor | Test |
| -- | ----- | ---- | ---------- | ---- |
| L1 | "Is he missing bats today" as a live meter (T12): passed on 2026; next, freeze for 2027 | F | Pitch count | 2027 frozen |
| L5 | Exit velocity allowed on fastballs predicts a pitcher's next season beyond expected wOBA (post-hoc lead from the tournament: same sign in three pairs) | F | Public set | 2026 → 2027 frozen |
| L6 | A stuff index with weights fitted on three seasons (the fair retry of T10c) | F | Speed alone; strikeouts alone | 2027 frozen |
| L2 | A lineup's day: hitters collectively doing better than expected against a team today keep doing so against its relievers (the teammate placebo showed 6 points in close games; unresolved) | R, F | Other-side placebo | Its own pre-registered test |
| L3 | Batters adjust within a game: second-look results against a pitch they whiffed on in the first look | F | League second-look gain | Whiff rate on that pitch type, look 2 against look 1 |
| L4 | Catcher changes mid-game change called-strike rates at once | F | Pitcher's norm | Within-game before and after |

## Dead in the earlier study (do not re-test without new data)

Clutch and timing as value; pitch drain and bullpen drain as value; wasted runs in blowouts as a team trait; component and directional park factors; opponent-by-opponent schedule; rest, travel and weather as contexts; unpredictable pitchers and tunnelling as overall traits; hole maker, double-play breaker, throwing over deters; lineup protection; game shape as a player's value; team win curve as value; event exchange rates; workload-based positional credit; ridge "who played" and Shapley batter-pitcher splits; "a team is five teams"; manager WAR; coaching effect on breakouts; lineup order; platooning, bench, catcher continuity, closer quality and roster churn as team traits; streaks against a coin. Bounded but not excluded: defence-staff fit, lineup complementarity, holding runners buying double plays, a third-base coach line. Full evidence: `poc/value-discovery/IDEAS.md` section 5 and `REPORT.md` section 16.
