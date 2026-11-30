# Fielding against pitching: is fielding light in our WAR, and does it matter more than pitching?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

The owner, verbatim (2026-11-30): "I think fielding is light on ours - but if your research says otherwise then I want to know" and "The point should be to map to wins but I just have a feeling that pitching has a lower impact than fielding".

## Summary (max 250 words; the lead reads this first)

**Fielding is under-credited in v2.2 as graded.** v2.2 uses the Retrosheet rule everywhere: fielders get 0.465 of each ball in play's result beyond its type, through a rating that does not know where the ball went.

- Its fielding gets 0.32 (0.29, 0.36) runs per run of measured fielder play, and 0.30 per run of Savant's fielding runs prevented.
- A pitcher keeps 0.55 (0.53, 0.57) of the fielder play behind him. That part does not follow him to a new team (r 0.01).

**The Statcast fielder rule (now 2023-2025) fixes most of it.** Regulars' fielding spread: 4.7 → 7.9 runs. Slope on Savant: 0.30 → 0.72. The 2025 top-22 hitters' fielding-plus-position spread: 9.4 → 13.2 runs (FanGraphs' Def 12.5).

**Seasons without tracking.** When players change teams, the team change is tracked best at a fielder share of 0.85-0.9 (default 0.465), on fit and held-out pairs alike. The correlation gain is +0.07 (−0.02, +0.16). The split never moves a team total, so all three team grades are identical at every setting.

**The owner's hypothesis is false overall.** Repeatable team spread, in runs:

- strikeouts, walks and homers: 47 (36, 56)
- contact allowed: 14 (8, 18)
- fielding, including arms and double plays: 22.5 (16, 28)

Pitching exceeds fielding by 31 (16, 45). **On balls in play, fielders lead slightly:** +8 (0, 16), sensitive to how the park is removed. Per regular: a fielder 5.0, a pitcher's contact 3.9, the pitcher's whole line 10.2.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| FP1 The Statcast fielder rule widens our fielding toward the measured spread (measurement check) | supported | Regulars 2023-25 (485): SD 4.7 → 7.9 runs; vs Savant fielding runs prevented slope 0.30 (0.26, 0.35) → 0.72 (0.64, 0.80), r 0.49 → 0.59; 2025 top-22 Def-equivalent SD 9.4 → 13.2 (FanGraphs 12.5), r 0.89 → 0.82 |
| FP2 v2.2 (Retrosheet rule, every season) under-credits fielding | supported (play level, same games) | Fielders' ball-in-play credit 0.32 (0.29, 0.36) per run of measured fielder play; 0.32 per Savant run in 2016-22 too; pitchers keep 0.55 (0.53, 0.57) of the fielder play behind them, which follows no pitcher to a new team (r 0.01) |
| FP3 Owner: pitching has a lower impact than fielding, overall | refuted | Team repeatable SD: pitching (a + b) 53 runs vs fielding (c) 22.5; difference +31 (+16, +45). Strikeouts, walks and homers alone exceed fielding by +24.5 (+13, +36). Per regular: pitcher 10.2 vs fielder 5.0 runs |
| FP4 Owner: on balls in play, fielding matters more than the contact pitchers allow | weakly supported; park-sensitive | Team: fielding (c) − contact (b) +8.4 (+0.1, +16.3) runs; fielder play alone − contact +4.1 (−5.3, +12.5); with the park rate from all defences fielding drops to 10.9 (0, 17). Per regular: fielder 5.0 (3.9, 5.8) vs pitcher contact 3.9 (3.2, 4.5); both follow movers (0.42 vs 0.32) |
| FP5 A larger fielder share (φ ≈ 0.9) for seasons without tracking | supported in direction; supporting evidence only | The movers test peaks at 0.85 (fit) and 0.9 (held out); its correlation gain over 0.465 is +0.03 (−0.04, +0.10) on fit pairs and +0.07 (−0.02, +0.16) held out. Fielders' credit matches the change at φ 0.70 (0.05, 1.57) on fit pairs and 1.15 (0.50, 2.08) held out. The pitcher's result beyond type does not carry (reliability −0.01 to 0.09). Fresh code reproduces it to 0.005 |
| FP6 A Statcast fielder weight other than 1 | inconclusive | 59 team pairs: free-regression interval −0.07 to +0.61. Savant scale would need w ≈ 1.4, but our SD already exceeds Savant's (7.4 vs 5.5) |
| FP7 The split changes how well team totals map to wins | refuted (identity) | All 10 settings give identical team totals (largest gap 1.4e-14 wins). v2.2 held out: N2x 2.17, N0 2.74, actual wins 4.80, slope 0.93 at every setting |
| FP8 (new lead) Team-level fielding repeatability sits in home games | supported, unexplained | Team fielder play repeatable SD in home games 14.3 (10.0, 17.4) runs vs road 0 (0, 7.1); adversary 11.6 vs 3.7 (0, 6.4). Individual fielders keep it on the road (4.2 vs 4.7 runs over a full season) |

## Details

All intervals are 95% bootstraps, seed 20261130 (1,000 draws over team-seasons, player-seasons or team pairs). Fit is 1998-2014. Held out is 2015-2025 without 2020. The Statcast split uses the 2023-2025 seasons, the only three with complete Savant pitch files here; I name the held-out period wherever a number depends on it. "Repeatable SD" is the spread that is not game-to-game chance. It is `sqrt(4 × cov(odd games, even games))`, a full-season figure. A component that does not repeat is mostly luck, however large its raw spread.

### What was built

Scripts, run from the worktree root under `nice -n 19 python3 -I`. Each takes under 70 seconds on one core and under 3 GB.

```
poc/value-discovery/agents/field-vs-pitch/s0_stages.py 2023   # play-validate-bip's own stage code, unchanged, output to my scratch
poc/value-discovery/agents/field-vs-pitch/s1_statcast.py      # Statcast fielder rule 2023-25 (park rate from visitors pooled 2023-25) + per-ball ledger
poc/value-discovery/agents/field-vs-pitch/q1_measure.py       # spread vs Savant and (chat-only) FanGraphs
poc/value-discovery/agents/field-vs-pitch/q2_split.py         # (a) / (b) / (c) split, spread and repeatability
poc/value-discovery/agents/field-vs-pitch/q3_phi.py           # team grade at each split; movers tests
poc/value-discovery/agents/field-vs-pitch/q4_credit.py        # where v2.2's ball-in-play credit lands; who moves at phi 0.9
poc/value-discovery/agents/field-vs-pitch/adv.py              # adversary: different code and inputs
```

`fvp.py` loads war-v21's `Rows21` unchanged and adds the 2023-2025 Statcast tables as park mode `pooled3`. v2.1's 2024-25 fielder tables and my three-season pool agree at r 0.998 per player-position, with an SD of the difference of 0.15 runs. The 2023 stage table matched 99.8% of plate appearances. "v2.2" is v2.1 plus leverage-weight's W3-full per stint. Its difference from v2.1 touches only the batting event and the schedule term, so it is the same at every φ and w.

### 1. Measurement check: is our fielding spread too narrow?

`results/q1_measure.json`. Our own numbers, 2023-2025 player-seasons. The Retrosheet rule is v2.2 as graded, and what the 2025 demo used. The Statcast rule gives fielders the measured fielder play in full, park removed, with framing in 2024-25.

| Regulars (runs a season) | Retrosheet rule | Statcast rule |
| --- | --- | --- |
| Non-catchers, 2,500+ fielding outs (485): SD of all fielding | 4.66 | 7.89 |
| Same, ball-in-play piece only | 3.68 | 7.44 |
| Same, fielding + positional | 7.13 | 10.02 |
| SS and CF (161): SD of fielding | 4.96 | 8.03 |
| Catchers, 2,000+ outs (78): SD of fielding (framing on 2024-25 under Statcast) | 1.83 | 6.56 |
| Correlation of fielding between the two rules, non-catchers | 0.71 | |

The mirror pieces (arms, double plays, errors) are the same under both rules: SD 2.6 runs.

**Against Savant's fielding runs prevented.** Savant's figure is its outs above average in runs. It is a tracking measure that knows each fielder's starting position, so it is independent of our ball-alone model. Non-catchers with 1,500+ outs:

| | n | SD Savant | SD ours | r | Slope of ours on Savant's |
| --- | --- | --- | --- | --- | --- |
| 2023-25, Retrosheet rule (ball-in-play piece) | 782 | 5.51 | 3.39 | 0.49 | 0.30 (0.26, 0.35) |
| 2023-25, Statcast rule | 782 | 5.51 | 6.81 | 0.59 | 0.72 (0.64, 0.80) |
| 2023-25, Statcast rule, all fielding | 782 | 5.51 | 7.29 | 0.58 | 0.76 (0.68, 0.85) |
| 2016-22, Retrosheet rule | 1,585 | 5.79 | 3.56 | 0.52 | 0.32 (0.29, 0.35) |

- Under the Retrosheet rule even φ = 1 would give a slope of only about 0.68: the location-free rating is compressed as well as under-shared.
- Under the Statcast rule our spread is already larger than Savant's. The slope below 1 comes from our extra noise: we have no starting positions, so positioning lands in our credit.

**FanGraphs, 2025 top-22 hitters (chat-only).** The per-player table is in the scratchpad (`v22demo/fvp_def_vs_fg_2025.csv`), not in git. I compared fielding + positional with FanGraphs' Def, which includes the positional adjustment; Off does not. The demo's numbers reproduce exactly under the Retrosheet rule: r 0.886, SD 9.44 against 12.47, our mean 1.5 runs lower. Under the Statcast rule: r 0.819, SD 13.22, our mean 1.7 runs higher. Fielding alone, against FanGraphs' Def minus our positional (an approximation): SD 5.9 → 9.9 runs against 7.2; r 0.60 → 0.63. The elite gloves the owner named mostly come up under the Statcast rule; Witt does not. FanGraphs' fielding since about 2023 rests largely on Statcast outs above average [memory], so the agreement is partly shared data.

### 2. Where run prevention comes from, and how much of it repeats

`results/q2_split.json`, `q2_team_table.csv`, `q2_player_table.csv`. The values are per plate appearance, from the defence's side, at the season's linear weights. They add up exactly to each team's runs saved at linear weights (asserted per ball and per plate appearance). The pieces:

- (a) strikeouts, walks, hit batters and home runs, priced against an average ball in play;
- (b) contact: what each ball's exit velocity and launch angle were worth;
- direction: what the spray angle added;
- (c) fielders: outs made against the chance of an out, park removed;
- the v2.1 mirror (double-play starter and pivot, outfield arms, errors);
- the park part of fielder play;
- detail: which hit or which out it was.

**Teams, 2023-2025 (90 team-seasons).** Runs per win is about 10.0.

| Piece | SD (runs) | Odd/even r | Repeatable SD, runs (95%) | Repeatable SD, wins | Year to year r (59) |
| --- | --- | --- | --- | --- | --- |
| (a) Strikeouts, walks, hit batters, homers | 53.0 | 0.64 | **47.0** (36.4, 56.2) | 4.7 | 0.55 |
| (b) Contact allowed | 20.0 | 0.33 | **14.1** (8.0, 18.4) | 1.4 | 0.51 |
| Direction | 8.7 | 0.21 | 5.2 (0, 7.3) | 0.5 | 0.17 |
| (c) Fielder play (park removed) | 25.6 | 0.33 | **18.2** (10.1, 23.4) | 1.8 | 0.43 |
| (c) Mirror: arms, double plays, errors | 8.8 | 0.12 | 4.1 (0, 6.6) | 0.4 | 0.28 |
| Park part of fielder play | 15.5 | 0.99 | 15.6 | 1.6 | 0.99 |
| Detail (which hit / which out) | 7.3 | 0.54 | 6.1 (4.8, 7.3) | 0.6 | 0.49 |
| **Pitching (a) + (b)** | 60.6 | 0.62 | **53.3** (38.5, 65.1) | 5.3 | 0.59 |
| **Fielding (c), both rows** | 29.0 | 0.42 | **22.5** (15.6, 27.7) | 2.2 | 0.43 |
| All balls in play | 45.5 | 0.54 | 38.4 (29.1, 45.6) | 3.8 | 0.62 |
| Everything | 83.2 | 0.66 | 74.4 (55.4, 90.0) | 7.4 | 0.65 |

Paired differences of repeatable SD (runs):

| Comparison | Difference (95%) |
| --- | --- |
| Pitching (a + b) − fielding (c) | +30.8 (+16.2, +45.1) |
| (a) alone − fielding (c) | +24.5 (+13.0, +35.7) |
| Fielding (c) − contact (b) | +8.4 (+0.1, +16.3) |
| Fielder play alone − contact | +4.1 (−5.3, +12.5) |

How sure is the fielding row?

- **Home and road.** The team fielder play repeats in home games: 14.3 (10.0, 17.4) runs over 81 games. On the road it does not: 0 (0, 7.1). Contact and (a) repeat about equally in both.
- **The park bound.** Take the park rate from all defences at a park, home team included. This over-adjusts, because it also removes a home team's real skill at home. Team fielder play then repeats at 10.9 (0, 17.2), year to year 0.15.
- So the team fielding signal is 11 to 18 runs, depending on how the park is removed.
- **Leakage check.** Team-level correlations: contact against fielders 0.00, (a) against fielders 0.39, fielders against detail 0.47. For pitchers, contact against the fielder play behind him is −0.01, so the contact and fielder models do not leak into each other.

**Long view, 2015-2025 without 2020 (300 team-seasons, Retrosheet only).**

| Piece | Repeatable SD (runs) | Year to year r |
| --- | --- | --- |
| (a) Strikeouts, walks, hit batters, homers | 54.6 (48.9, 59.6) | 0.61 |
| All of the ball-in-play result | 33.1 (28.3, 37.1) | 0.48 |

**Players.** Season totals, runs.

| | n | SD | Odd/even r | Repeatable SD (95%) | Road games only, doubled | Year to year r | Changed teams r |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pitchers 400+ BF: (a) | 409 | 12.3 | 0.44 | 9.6 (8.3, 10.9) | 7.9 | 0.59 | 0.59 (0.42, 0.74), n 44 |
| Pitchers: (b) contact | 409 | 5.9 | 0.28 | **3.9** (3.2, 4.5) | 4.2 | 0.45 | 0.32 (0.03, 0.56) |
| Pitchers: (a) + (b) | 409 | 13.5 | 0.40 | 10.2 (8.8, 11.6) | | 0.56 | 0.55 |
| Pitchers: fielder play behind him (not his) | 409 | 6.0 | 0.09 | 2.4 (0, 3.4) | 2.5 | 0.13 | **0.01** (−0.25, 0.27) |
| Fielders 2,500+ outs: fielder play | 502 | 7.1 | 0.28 | 4.7 (3.7, 5.5) | 4.2 | 0.40 | 0.42 (0.10, 0.68), n 32 |
| Fielders: mirror | 502 | 2.5 | 0.17 | 1.4 (0.9, 1.7) | 1.1 | 0.30 | 0.13 |
| Fielders: (c) both | 502 | 7.5 | 0.28 | **5.0** (3.9, 5.8) | 4.6 | 0.42 | 0.39 (0.15, 0.64) |

**What it says for the owner's feeling.**

- **Overall, pitching matters more.** The strikeout-walk-homer part alone is about twice the team fielding signal. A regular pitcher's repeatable line (10.2 runs) is twice a regular fielder's (5.0).
- **On balls in play, it is close to a tie, with fielders a little ahead.**
    - Per regular: fielder 5.0 against a pitcher's contact 3.9.
    - Per team: 22.5 against 14.1, or 10.9 against 14.1 under the over-adjusted park bound.
    - Both follow movers: fielders 0.42, pitchers' contact 0.32.
- **The fielder play behind a pitcher is not the pitcher's.** It repeats at 0.09 within a season, and it does not follow him to a new team at all (0.01).

### 3. Which split maps to wins best

`results/q3_phi.json`.

**Team totals (A).** Each setting moves runs only between teammates: φ ∈ {0, .25, .465, .75, 1} under the Retrosheet rule, w ∈ {.5, .75, 1, 1.25, 1.5} under the Statcast rule. The largest gap in any team total across the ten settings is 1.4e-14 wins. v2.2 held out, at every setting: N2x 2.17, N0 2.74, actual wins 4.80, slope 0.93 (matching leverage-weight's W3-full). **A team grade cannot choose the split.** That is why the decisive evidence below is at player level.

**Players who change teams (B), Retrosheet rule.**

The test, per team and pair of seasons:

- Take the change in the team's ball-in-play result beyond type, per 4,000 balls.
- Set it against what arriving players bring and departing players take away. Arrivals carry a rate earned with their other teams the season before. Departures take a rate earned with their new teams. No rate is earned in that team's own games.
- Credit at φ predicts φ × fielders' sum + (1 − φ) × pitchers' sum.

| φ | Fit 1999-2014 (478 pairs): r / slope | Held out 2015-25 (269): r / slope / RMSE |
| --- | --- | --- |
| 0 | 0.01 / 0.02 | 0.01 / 0.01 / 46.0 |
| 0.25 | 0.04 / 0.07 | 0.06 / 0.13 / 42.3 |
| 0.465 (v2.2) | 0.06 / 0.13 | 0.12 / 0.30 / 40.4 |
| 0.75 | 0.10 / 0.20 | 0.19 / 0.43 / 39.5 |
| 0.9 | 0.10 / 0.19 | **0.20** / 0.39 / 40.1 |
| 1 | 0.10 / 0.17 | 0.20 / 0.35 / 40.8 |

Correlation gain at φ 0.9 over 0.465: fit +0.03 (−0.04, +0.10); held out +0.07 (−0.02, +0.16). The best φ is 0.85 on fit pairs and 0.9 held out.

| Free regression of the change on raw movers' sums | Fielders | Pitchers |
| --- | --- | --- |
| Fit | 0.17 (0.01, 0.36) | 0.01 (−0.11, 0.15) |
| Held out | 0.36 (0.16, 0.59) | 0.02 (−0.16, 0.22) |

**Stability bias, stated.** A rate carried across a move assumes the player plays the same before and after. That favours whichever piece is more stable, which is prediction, not attribution (the owner's objection).

- I divide by each piece's year-to-year reliability among movers: fielders 0.24 (0.17, 0.31) fit and 0.31 (0.22, 0.41) held out; pitchers 0.09 and −0.01.
- Fielders' credit then matches the team change at φ 0.70 (0.05, 1.57) fit and 1.15 (0.50, 2.08) held out.
- The pitchers' version cannot be computed: their result beyond type does not repeat when they move.
- This correction assumes the non-repeating part is pure chance, which is exactly the assumption the owner rejects. So the movers test is supporting evidence. The play-level facts in section 4 carry the verdict.

**Statcast rule (C), 2023→24 and 2024→25, 59 pairs.** The correlation rises with w: −0.06 at 0.5, 0.07 at 1, 0.13 at 1.5. RMSE is lowest at 0.75. The free regression gives fielders 0.24 (−0.07, 0.61). Inconclusive.

### 4. What v2.2 does with the measured pieces, and what φ 0.9 would move

`results/q4_credit.json`.

**Pitchers 400+ BF, 2023-25.** Runs of each measured piece that stay on the pitcher under v2.2:

| Measured piece | Runs that stay on the pitcher |
| --- | --- |
| Fielder play behind him | 0.55 (0.53, 0.57) |
| Contact | 0.22 |
| Direction | 0.49 |
| Detail | 0.56 |

The contact figure is small because the batted-ball type is already his at the type average. The fielder play behind a starter has an SD of 6.0 runs, so v2.2 leaves about 3.3 runs SD of his fielders on each starter.

**Fielders 2,500+ outs.** v2.2's ball-in-play credit has a slope of 0.32 (0.29, 0.36) per run of measured fielder play, r 0.66, SD 3.5 against 7.1.

**φ 0.465 → 0.9 in v2.2, 2015-2025.** This is our own numbers; the top and bottom ten are in `results/q4_phi09_top10.csv`.

| Players | n | SD of the change (wins) | Share moving over 0.5 wins |
| --- | --- | --- | --- |
| Starters, 500+ BF | 1,114 | 0.36 | 17% |
| Fielders, 2,500+ outs | 1,649 | 0.36 | 16% |
| Shortstops and centre fielders | 514 | 0.41 | 21% |

The fielding spread goes from 5.0 to 8.2 runs. The largest gains go to glove-first regulars (Betts 2022, Kiermaier 2015, Adames 2019 and 2023). The largest losses fall on starters with strong defences behind them (Burnes 2023, Greinke 2015, Arrieta 2015) and on poor fielders.

### 5. Adversary (`adv.py`, `results/adv.json`)

**Part A, the split from the raw Savant pitch files alone.** It uses no Retrosheet, no stage tables, no kNN and no park step. Event values are Savant's `delta_run_exp`, averaged by event. Contact and out chances come from plain cells with leave-one-out.

| Repeatable SD (runs) | Main | Adversary |
| --- | --- | --- |
| Teams: (a) | 47.0 | 40.6 (29.0, 49.3) |
| Teams: contact | 14.1 | 13.6 (9.5, 16.8) |
| Teams: fielder play | 18.2 (park out) | 14.9 (10.9, 18.2) (park in) |
| Teams: fielder play, road games | 0 (0, 7.1) | 3.7 (0, 6.4) |
| Teams: fielder play, home games | 14.3 | 11.6 |
| Pitchers 400+ BF: (a) | 9.6 | 8.3 |
| Pitchers 400+ BF: contact | 3.9 | 3.4 |
| Pitchers 400+ BF: fielders behind him | 2.4 | 1.6 |

The adversary's team year-to-year r is 0.51 for both (a) and contact, and 0.50 for fielders.

- **Correction folded in.** The strikeout-walk-homer number depends on the run values: 41 to 47 runs. I quote both. The pitching-over-fielding verdict holds either way: 41 + 14 against 15 to 22.
- The fielder-play number also depends on the model: 15 against 18 runs. I quote the range.

**Part B, Savant's own fielding runs prevented, as an outside reference.**

- Players: SD 4.2 runs a season. Year to year r 0.49 for stayers and 0.34 for 555 movers, against our 0.40 and 0.42.
- Teams (traded players' rows missing): SD 17 runs, year to year 0.34.

**Part C, the movers test re-coded from war-v2's raw row tables.** It uses its own slack and its own mover sets. It reproduces the φ curve to 0.005:

| | Correlation at φ 0.465 / 0.9 / 1 | Free regression: fielders / pitchers |
| --- | --- | --- |
| Fit | 0.066 / 0.099 / 0.098 | 0.169 / 0.011 |
| Held out | 0.126 / 0.195 / 0.195 | 0.351 / 0.021 |

Part C checks the code, not the inputs: both versions read the same rows.

**Bug caught in the adversary itself.** Savant's file has no run value for intentional walks. The first run silently zeroed the whole (a) piece. It now uses the walk value and asserts no gaps.

### What was tried (multiple comparisons)

- Grids:
    - φ: 21 values on movers and 5 on team grades;
    - w: 7 values on movers and 5 on team grades;
    - three fielder-regular thresholds;
    - two park treatments, plus home-only and road-only.
- The φ grid was read on fit pairs first. 0.85 was best there, and the held-out best is 0.9. Nothing was tuned on 2015-2025.
- About 120 intervals are reported, uncorrected.

### Considered and rejected

- Half-season tests (the owner's ruling).
- A team-level grade to choose the split: identical by construction.
- Giving pitchers a "direction" share by test: spray mixes the batter's placement, the pitcher's location and the defence's positioning, and the data cannot separate them. It stays with the pitcher, as in v2.1.

## Threats

- **Same plays.** Our measured fielder play and Savant's runs prevented come from the same balls. They share luck, and they share the out-or-hit outcome. The 0.30 against 0.72 slopes compare two of our rules against one measure, which is fair. Neither says what the "true" scale is.
- **No starting positions.** Our fielder play credits positioning to the fielders on the field. Since 2023 the shift limits make positioning more uniform [memory]. Our larger-than-Savant spread is partly positioning and partly noise.
- **Park.** The team fielding signal depends on how the park is removed: 11 to 18 runs. It sits in home games. Individual fielders keep theirs on the road, and movers carry theirs, so the player-level numbers are not park artifacts. Why teams repeat at home and not on the road is unexplained (FP8).
- **(a) is not all the pitcher's.** Framing moves part of strikeouts and walks to catchers. It is about 5-7 runs SD per catcher-season, and v2.1 already books it for 2024-25. The opponents' and the parks' home-run effects also sit in (a). Road-only (a) repeats as much as home (a), so park is not driving it.
- **Era.** The split uses 2023-2025: the pitch clock, larger bases and limits on infield shifts. It is sized for today's game. Before 2023, shifting gave positioning more room [memory].
- **Small samples.** 90 team-seasons; 44 pitcher movers and 32 fielder movers in 2023-25; 59 Statcast team pairs. The Statcast weight test has no power.
- **Movers test.** Even after correction it rewards stable pieces. Its φ intervals are wide and the correlation gains span 0. It supports the play-level verdict; it does not carry it.
- **Shared inputs.** War-v2's rows (the prior's tz ratings, linear weights) and play-validate-bip's stage model underlie the main results. The adversary's Part A avoids both; Part C shares the rows.

## Next

1. **Adopt the Statcast fielder rule for 2023-2025 in v2.2.** The data now exist. It moves fielding toward measured values and conserves.
2. **For seasons without tracking, raise φ toward 0.9**, or use adv-follow's measured-contact rule where Statcast exists (2015+ once the pitch files for 2015-2022 are fetched). This is the owner's call. It moves starters and glove-first fielders by 0.36 wins SD.
3. **Explain FP8.** Why do team fielding signals repeat at home but not on the road? Candidates: a home edge at quirky walls, positioning tuned to the park, or a park rate shrunk too far. Test it with the 2016-2022 pitch files.
4. **Pull 2015-2022 Savant pitch files** to give the split eight more seasons, and the Statcast movers test real power.
