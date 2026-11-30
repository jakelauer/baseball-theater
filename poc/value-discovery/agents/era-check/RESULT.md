# Era check: which findings hold in today's game?

## Summary (max 250 words; the lead reads this first)

**On-deck hitter quality under the DH (2022-2025): the effect is real today, but nothing needs rebooking.** A batter who leaves a state with a weak hitter on deck sees fewer runs follow than the run table says. That is −0.025 runs per PA for the weakest tenth of on-deck hitters (−0.038, −0.012). But −0.023 of that falls in the on-deck hitter's own plate appearance, which is already charged to him. What is left beyond his PA is +0.0007 per SD (−0.0014, +0.0028) once the hitter after him is controlled for. Weak on-deck hitters still draw intentional walks in front of them today: +0.48 per 100 PA per −1 SD (0.34, 0.62), same hitter. The on-deck part of walk credit is 0.04 runs SD per regular in 2025 (largest 0.26). **Verdict:** current, but negligible. The only booking needed today is r3-test-choices' intentional-walk "gift" move, which is now worth about 4 runs per team-season (8 before 2015). The pitcher-on-deck effect is **historical only**: hitters batting ahead of the pitcher before 2022 got 0.83 runs a season of walk credit that was not theirs.

**Era audit:** 22 findings checked. Stronger today: pitch drain's batters-faced cost (−0.13 → −0.18 per pitch) and steal exposure in the PCA effect. Weaker: the intentional-walk cost, the second look (repeat starts 37% → 24%), and the one-batter-reliever habits. Unchanged: the PCA effect, forced errors, pickoffs, and position players pitching (no drop after the 2023 limits). Steals turned from slightly losing to slightly winning (+0.015 runs per attempt).

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| ERA1a On-deck quality changes what the state a batter leaves is worth (2022-25) | supported as real; refuted as a misbooking | +0.0216 runs/PA per +1 SD (0.0183, 0.0251); 81% of it is the next hitter's own PA (+0.0175); beyond it +0.0042 (0.0014, 0.0064), and +0.0007 (−0.0014, +0.0028) with the hitter after next controlled |
| ERA1a' Same in AL/DH games 1998-2021 | supported, same shape | +0.0256 per SD; own PA +0.0205; beyond, controlled, +0.0006 (−0.0012, +0.0020) |
| ERA1a'' Pitcher-batting games 1998-2021 | historical only | beyond the next PA still +0.0078 per SD (0.0060, 0.0094) with control; pitcher on deck −0.092 runs after, −0.118 of it on his own PA |
| ERA1b Intentional walks cluster in front of the weakest bat today (same hitter) | supported, smaller than before | 2022-25: +0.48 per 100 PA per −1 SD (0.34, 0.62); AL/DH 1998-2021 +0.89 (0.81, 0.99); NL hitter on deck +1.06; pitcher on deck +12.7 (12.2, 13.1) |
| ERA1b' "Unintentional intentional" (four-pitch walks, 1B open) cluster in front of a weak bat | refuted, all eras | 2022-25 −0.07 (−0.18, +0.02); AL/DH −0.03 (−0.10, +0.03); pitcher on deck −0.10 (−0.29, +0.10) |
| ERA1c On-deck walk channel per hitter today | negligible | SD 0.043 runs per regular 2022-25 (n 1,133 with 300+ PA); 2025 range −0.24 to +0.08 |
| ERA1c' Pitcher-on-deck walk gift to NL hitters before 2022 | historical only, material for era comparisons | 199 hitter-seasons with 150+ PA ahead of the pitcher: mean 0.83 runs a season, 90th percentile 1.20, largest 2.44 |
| ERA2 Era audit of ledger findings | done | table below: 22 rows, 12 with a current-era number, the rest classified or cited |

## Details

### Part 1: on-deck hitter quality

**Data and groups.** These are the slim per-season play tables of r3-test-choices (Retrosheet, with the lineup card's next hitter `od_id` and the hitter after him `od2_id`). They were read only, never written. Groups:
- **NOW**: 2022-2025, universal DH.
- **ALDH**: 1998-2021 batting-team games with no pitcher in the lineup (AL home games and DH interleague). 2020 is out.
- **NLP**: 1998-2021 team-games where the pitcher bats. 2020 is out.

1998 is dropped because it has no prior season. *Resume note:* the stopped agent's run put 1998 into the pre-2022 groups with an undefined quality. That produced the NaN results in its partial file. I fixed this and re-ran everything. I also fixed reversed signs and labels in the per-hitter lists of part (c).

**On-deck quality.** This is the next hitter's **prior-season** linear-weights rate per PA, with intentional walks and sacrifice bunts left out. The rate is shrunk with K = 200 PA toward his class mean (pitchers, non-pitchers, or first-season players) and set relative to that prior season's league average. It is measured out of sample by construction. A same-season leave-this-game-out version is reported as a check; it gives larger slopes, because it is less noisy. K was declared before any run, and nothing was tuned. The SD of on-deck quality is about 0.020 runs per PA in every group.

**(a) The state a batter leaves.** I used a season-and-game-type run table (lineup-blind). The outcome is runs actually scored in the rest of the half-inning minus the table's value of the state he left. It is split into the next hitter's own PA ("next_own") and everything after it ("later"). It is demeaned by season × state. Slopes are OLS, with the bootstrap clustered by team-season (400 draws, seed 20261130). The batter's PA is excluded when he made the third out, and so are pitchers' own PAs.

| runs per PA | NOW 2022-25 (561k PA) | ALDH 1998-2021 (1.51M) | NLP, hitter on deck (1.40M) |
| --- | --- | --- | --- |
| after, per +1 SD | +0.0216 (0.0183, 0.0251) | +0.0256 (0.0235, 0.0279) | +0.0391 (0.0368, 0.0413) |
| of which next hitter's own PA | +0.0175 (0.0156, 0.0194) | +0.0205 (0.0194, 0.0216) | +0.0227 (0.0217, 0.0237) |
| of which later | +0.0042 (0.0014, 0.0064) | +0.0052 (0.0033, 0.0070) | +0.0164 (0.0143, 0.0183) |
| later, hitter after next controlled | **+0.0007 (−0.0014, +0.0028)** | +0.0006 (−0.0012, +0.0020) | +0.0078 (0.0060, 0.0094) |
| weakest decile vs all, after | −0.025 (−0.038, −0.012) | −0.031 (−0.038, −0.025) | −0.049 (−0.055, −0.043) |
| weakest decile, next own PA | −0.023 (−0.028, −0.017) | −0.026 (−0.029, −0.022) | −0.024 (−0.028, −0.021) |
| weakest decile, later | −0.002 (−0.011, +0.008) | −0.005 (−0.011, +0.001) | −0.025 (−0.030, −0.020) |

- The decile curve rises steadily in every group (weakest to strongest): today −0.025 → +0.056. It is a true dose-response.
- With a pitcher on deck (NLP), the state-demeaned gap is −0.092 runs after, −0.118 on the pitcher's own PA, and +0.026 later. That is consistent with r3-test-choices 1a (gap −0.101, −0.112 on the next PA).
- **Reading.** The table's blindness to who bats next is real today. But it is almost all the on-deck hitter's own result, and that is already booked to him. The small "later" remainder is the quality of the hitter after next, who is correlated with the next hitter through lineup construction. It is not the state the batter left. Under the DH the remainder is zero within ±0.003 runs per PA per SD. In the old NL it was not zero (+0.008), because the pitcher's slot shapes the whole bottom of the order.

**(b) Walks, same hitter, different on-deck hitter.** The sample is PAs with first base open and a runner on second and/or third, with pitchers batting excluded. Everything is demeaned within batter-season. Controls are base-out state, late innings, late-and-close, and score margin ±3. The bootstrap is over batters (300 draws). Rates are per 100 such PAs.

| per 100 PA, per −1 SD on-deck quality | NOW | ALDH | NLP |
| --- | --- | --- | --- |
| intentional walks (base rate) | +0.48 (0.34, 0.62) (1.97) | +0.89 (0.81, 0.99) (3.38) | +1.06 (0.96, 1.16) (5.40); pitcher on deck +12.7 (12.2, 13.1) |
| four-pitch walks, not intentional | −0.07 (−0.18, +0.02) | −0.03 (−0.10, +0.03) | −0.01 (−0.08, +0.06); pitcher −0.10 (−0.29, +0.10) |
| other unintentional walks | +0.21 (−0.05, +0.45) | −0.20 (−0.33, −0.03) | −0.14 (−0.28, +0.02); pitcher −0.81 (−1.23, −0.39) |

- Relative to its base rate, the intentional-walk dose-response today (+25% per SD) is about the same as in AL/DH games before (+26%). The absolute number is smaller because managers order half as many walks.
- "Pitching around" a hitter with first base open does not show up in four-pitch walks in any era. This matches r3-test-choices 1d.
- The 2022 slot-8 difference-in-differences is **not redone**. It is r3-test-choices 1c: −0.0133 ordered walks per PA (−0.0169, −0.0104) for NL slot-8 hitters after the DH arrived, with a slot-6 placebo of −0.0031 [read: `agents/r3-test-choices/RESULT.md`].

**(c) Credit at stake.** The "gift" of a walk is the walk's run value minus the average value of a pitched-to PA in the same state, by group. The on-deck walk channel is the extra intentional plus four-pitch walks predicted by the (b) coefficients for this on-deck hitter versus an average one, times the gift.
- **Hitters, 2022-2025** (1,133 hitter-seasons with 300+ PA): SD 0.043 runs a season, range −0.26 to +0.08. 2025: the hitters most helped by weak bats behind them gained 0.06 to 0.08 runs each (Pedro Pagés, Lenyn Sosa, Andrew Benintendi, Trey Sweeney, TJ Friedl). The hitters with strong bats behind them lost walk credit, the most being Francisco Lindor −0.24, Trea Turner −0.17 and Kyle Schwarber −0.16. All of this is noise-level.
- **Hitters before 2022:** mostly AL/DH games SD 0.12; mostly NL games SD 0.27, largest 2.45. For the 199 hitter-seasons with 150+ PA in front of the pitcher, the pitcher-on-deck walk credit that was not theirs averaged **0.83 runs a season** (90th percentile 1.20). The largest were Rey Ordóñez 1999 (2.44, 12 IBB), Ordóñez 2001 (1.77), Jason Kendall 2008 (1.57), Brad Ausmus 2005 (1.39), DJ LeMahieu 2014 (1.38) and Álex González 2003 (1.36). That is about 0.1 to 0.25 wins: it matters for comparing a pre-2022 NL 8-hole hitter with a modern one.
- **The "later" channel per hitter** (upper bound, using the uncontrolled slope): SD 1.07 runs a season in 2022-25, 1.72 in AL/DH games, 4.0 in NL games. With the hitter after next controlled, the today slope keeps 0.0007/0.0042 ≈ 15% of it, which is about 0.2 runs SD with an interval that covers zero. Not a proposed move.
- **Pitchers, the ordered-walk gift the table charges them** (250+ batters faced): SD 0.32 runs in 2025 (n 289, mean 1.0 IBB), largest 1.73 (Carlos Estévez, 6 IBB). 2022-25 SD 0.28; 1998-2021 SD 0.43, largest 3.3.

**Conserving on-deck-aware rule, for today.** No new on-deck term is needed. The rule is r3-test-choices' split of each *ordered* walk, with nothing added:
1. The hitter keeps what his bat is worth in that spot.
2. "Respect" (the walk he would draw with an average hitter behind him) stays with him; the owner still has to rule on this.
3. The on-deck part is neutralised like a park on the batting side.

On the defence, the ordered walk moves from the pitcher to a manager line. Team totals including the manager line do not change. Part 1 adds two things to that rule. Today the on-deck part (step 3) is 0.04 runs SD, so it can be skipped in current seasons without loss. Before 2022 in NL games, it is the 0.83-run pitcher-on-deck gift above and should be applied for era-consistent comparisons. A general "on-deck-aware run table" was **not** adopted: it cannot conserve without either charging hitters for their own quality or paying the previous hitter for who bats behind him. The measured part beyond the next PA is zero today anyway.

### Part 2: era audit

Eras: E1 1998-2014, E2 2015-2022 (2020 out), E3 2023-2025. For Statcast-joined measures: S1 2016-2022 (2020 out), S3 2023-2025. Sources: the prior study's processed plays (`events/<year>.parquet` RE24 values), the r3-test-choices slim plays (pitch strings), the Savant sprint-speed leaderboards and the Chadwick register. Code: `era_audit.py`; output: `results/era_audit.json`. My definitions differ in detail from the original agents', so compare within a row's eras, not with the ledger's own number. Bootstrap intervals are 300 draws, clustered by player-season (or pitcher-season). Steal and IBB rows are ratios of counts in the tens of thousands, with no interval computed; their between-era changes are many times larger than season-to-season wobble (see the per-season rows in the JSON).

| finding (ledger id) | era dependence | estimated on | current-era number (interval) | verdict |
| --- | --- | --- | --- | --- |
| PCA effect: gifts with a fast runner alone on first (S2) | bigger bases, pickoff limits (2023) | 2016-25 pooled, +0.42 per 100 PA per ft/s | S1 +0.34 (0.29, 0.40) → **S3 +0.39 (0.30, 0.48)** gifts per 100 windows per ft/s; no-attempt part 0.26 → 0.29 | holds today |
| Steal exposure inside the PCA effect (S2's "60%") | 2023 rules | 2016-25 | attempts per 100 windows per ft/s 2.8 (2.7, 3.0) → **4.0 (3.8, 4.3)** | stronger |
| Steal break-even and attempt value (A17 deterrence's premise) | 2023 rules | prior study, all years | attempts per 100 chances 9.0 / 7.4 / **10.0**; success 0.71 / 0.73 / **0.79**; break-even 0.76 / 0.76 / **0.76**; net runs per attempt −0.029 / −0.018 / **+0.015** | changed: break-even unchanged, attempts now slightly profitable, so deterrence costs the defence about nothing either way (still ≈ 0.1-0.2 runs) |
| Pickoffs are the pitcher's (A12) | pickoff limits (2023) | all years | pickoffs at first per 100 chances 0.61 / 0.62 / 0.62 | holds (rate unchanged; credit rule unaffected) |
| Pitcher/catcher steal split (A11) | 2023 rules | pooled | not re-estimated (needs the battery-running model) | could not check |
| Double plays avoided belong to the fast batter (A9) | shift limits (2023) | Statcast years pooled | DP per 100 DP-chance grounders per ft/s: S1 −4.25 (−4.59, −3.94) → **S3 −4.71 (−5.17, −4.30)**; base 34.4 → 33.3 | holds, slightly stronger |
| Forced errors, reach on error by speed (A10) | shift limits (2023) | Statcast years pooled | ROE per 100 grounders per ft/s 0.170 (0.132, 0.202) → **0.159 (0.110, 0.204)**; base rate 2.34 → 1.80, so +8.9% per ft/s vs +7.3% | holds; fewer errors overall, so ~0.3 runs a season at the top now vs 0.4 |
| Intentional-walk cost / gift (S13, r3-test-choices 1b) | none in kind; usage falling (automatic IBB 2017) | 1998-2025 pooled | IBB per team-game 0.25 / 0.17 / **0.11**; gift per IBB 0.20 / 0.21 / **0.24**; gift per team-season 8.2 / 5.7 / **4.1** runs | weaker (half the volume; each walk costlier) |
| 8-hole gift (SOC1, r3-test-choices 1c, R3A-6) | pitchers batting | 1998-2021 | gone after 2022 (r3-test-choices' difference-in-differences) | historical only; size: 0.83 runs a season per affected hitter |
| On-deck table blindness (R3A-6, r3-test-choices 1a) | pitchers batting for the big version | 2016-19 / 1998-2021 NL | this study: +0.0007 (−0.0014, +0.0028) per SD beyond the next PA | holds as "not a misbooking"; the large version is historical |
| Second look, repeat starts vs a club (W23) | balanced schedule (2023) | 1998-2014 / 2015-25 | share of starts that are a 2nd+ look: 0.37-0.39 (2015-22) → **0.24-0.25** (2023-25); exposure SD 0.28 → 0.16 runs [read: `agents/r2-familiarity/RESULT.md`] | weaker |
| Position players pitching as a context (W24) | 2023 restrictions | 2015-25 | batters faced 650 (2022) / 591 / 407 / **712** (2025); hitter gain per PA 0.135 / 0.147 / 0.082 / 0.141; hitter runs 88 / 87 / 33 / 100 | holds (the 2023 rule did not shrink it; it is larger than in 2015-19) |
| Pitch drain: batters faced per extra pitch in the first nine batters (S3) | pitch clock (2023) | 1998-2014 −0.125, 2015-25 −0.153 | E1 −0.130 (−0.136, −0.126), E2 −0.159 (−0.166, −0.153), **E3 −0.181 (−0.191, −0.172)** | stronger (shorter leashes); value still ≈ 0.3-0.4 runs a season, not material |
| Bullpen saved by deep starters (S4) | usage | pooled | starter batters faced 24.6 (2015) → 21.9 (2025); not re-valued | could not check (direction: fewer deep starts, so smaller totals) |
| Manager habit rates: one-batter relievers (S13) | three-batter minimum (2020) | pooled | share of relief outings under 3 batters 0.13-0.17 (2015-19) → **0.07-0.08** (2020-25); relievers per game 3.4 → 3.3 | historical for the LOOGY habit; other habit rates unchecked |
| Holding runners buys double plays (SOC2, r3-test-choices 3) | 2023 rules | 1998-2025 | already refuted on held-out seasons | n/a |
| Coasting in decided games (r3-test-shape FP5) | position players pitching | both eras | the original shows it in both eras once PPP are removed | holds (era-checked by its author) |
| Wins-per-run drift (W14) | extra-inning runner (2020) | 2015-25 | the author already sized the runner part at −0.016 | depends on the 2020 runner; part of the drift is rule-made |
| Framing, umpire zone (A14, S8, W22, S9) | ABS challenge (2026, not in data) | Statcast years | not re-estimated | era-free through 2025; will change in 2026 |
| Fielder credit vs Statcast difficulty (A2) | shift limits (2023); Statcast only | 2016-25 | not re-estimated | could not check cheaply (positioning changed in 2023; worth re-checking per era) |
| Runner's advancement share (A8), XBC+ (S1), runner as magnet (S16), fastballs with a fast runner (S17) | bigger bases (2023) | pooled | not re-estimated | could not check |
| Defence-staff fit, franchise residual, lineup complementarity (r3-test-fit) | none known | the K2 grounder arm is already 2023-25 | nulls | era-free |

Variants tried: one definition per row, declared in the code before the run. The 1998 fix and the sign fix in part (c) are the only changes after the first look. About 60 numbers are reported, so a single "interval excludes zero" should not be over-read.

## Threats

- **Quality measurement.** Prior-season quality is noisy for part-time players and missing for 10-14% of on-deck hitters (filled with a class mean). Noise shrinks the slopes toward zero. The leave-game-out check gives slopes 25-40% larger, so the per-SD sizes are lower bounds. The "beyond the next PA is zero" conclusion holds in both versions only in its controlled form, and only the prior-season version was run with the control.
- **Lineup correlation.** The "later" channel is confounded by the hitters further down the order. I controlled for only one of them. If more control removes even the NLP remainder, the historical "later" number is also lineup, not state.
- **Walk regressions** are linear probability models within batter-season. Managers' choices depend on things not in the data (platoon, bullpen state). The gift uses the table as the counterfactual.
- **Era audit definitions** are mine and simpler than the originals (for example, PCA windows rather than the owner-xbases cell design). Compare eras within a row, not with the ledger figure. Steal and IBB rows have no bootstrap intervals.
- **Retrosheet pitch strings** are incomplete in some recent games. The E3 pitch-drain sample is 14,131 starts with complete strings, which could select games.
- **2020** is out of every era contrast. 2021 counts as pre-DH NL.
- No player-level attribution test (roster change or follows-the-player) was run here. These are era checks of existing findings, not new credit splits.

## Next

1. Re-run A2 (fielder credit vs Statcast difficulty) and A11 (pitcher/catcher steal split) separately on 2023-25. Both rest on mechanics the 2023 rules changed directly, and neither was cheap enough here.
2. Wire the pre-2022 pitcher-on-deck walk gift into the era-consistent WAR as a switchable, conserving step (it goes to the manager line). It is the one on-deck piece big enough to matter, and only for historical NL hitters.
3. The owner still has to rule where "respect" walks go (r3-test-choices).
4. Recheck the second-look and the bullpen-saved stats on 2026 data under the same balanced schedule, and framing and umpire stats after ABS challenges arrive.

## Files

`ondeck_dh.py` (part 1; rebuilds `scratch/pa.parquet` if missing), `era_audit.py` (part 2), `results/ondeck_dh.json`, `results/era_audit.json`. Run from the worktree root with `nice -n 19 python3 …`. Seed 20261130.
