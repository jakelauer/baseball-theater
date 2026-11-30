# Round-2 tests: the second look, look-neutral pitching, and position players pitching as a context to remove

## Summary (max 250 words; the lead reads this first)

**Second look (N1): real, but about half the probe's size, and too small to matter for WAR.** Within pitcher-season, opponent-season and park-season, after controls for month, start number, rest and times through the order: a starter's 2nd+ start against a club costs **+0.0029 runs per batter (0.0013, 0.0045)** in 1998-2014. The 2015-2025 replication is **+0.0016 (−0.0007, +0.0038)**, or +0.0029 (0.0001, 0.0056) with rivalry-pair fixed effects. Calendar and fatigue explain about 45% of the probe's +0.0051.

**It is the hitters, not the club's scouting.** The effect rises with how many PAs a batter has had against this pitcher: from +0.001 after 1-2 earlier PAs to +0.009 to +0.012 after 10 or more. It is largest when the last meeting was recent (≤10 days: +0.005 in both eras), and it shows as fewer strikeouts in both eras. A starter facing a batter who has never seen him gains nothing from the batter's team-mates having seen him (+0.0001 and −0.0024). For relievers the club effect does show (+0.007 and +0.009), but fatigue is a possible confound.

**Size:** it is worth about 0.3 runs (SD) per starter-season, 1.2 at most, and the balanced schedule since 2023 has halved it. A conserving adjustment changes no 2025 leader. Not worth adding to WAR.

**Position players pitching (N4): a real context, worth fixing.** Hitters gained **+0.12 runs per PA** against position players in 2015-2025 (0.095, 0.136). That was 100 runs in 2025, and the prior study charged it as about −9 pitching WAR to those position players. A per-season baseline (the way pitchers batting are handled) improves per-stint team totals against actual wins: RMSE 5.009 → 4.976 (difference −0.053, −0.011). Per hitter it is small (SD 0.12 runs, max 0.7).

**Blowouts:** hitters do *worse*, not better, at margins of 6+ runs (−0.011 to −0.018 per PA, within player). That is about 0.16 runs SD per hitter, so it is not worth a context term.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| N1 second look exists (starters) | supported (small) | +0.0029/PA (0.0013, 0.0045) fit era with full controls; held-out +0.0016 (−0.0007, +0.0038); pair-FE +0.0024 / +0.0029, both exclude 0 |
| N1 calendar confound | partly supported | month + start-number + rest controls cut the probe's +0.0051 to +0.0029 (fit) and +0.0053 to +0.0016 (test) |
| N1 it is hitter familiarity (dose-response) | supported | batter's prior PAs this season 3-5: +0.0036 / +0.0042; 10+: +0.011 / +0.009; earlier seasons 16+: +0.004 / +0.007 (fit / test) |
| N1 it is club scouting (starters) | refuted | batter new to the pitcher, club has seen him: +0.0001 (−0.0024, +0.0026) fit; −0.0024 (−0.0057, +0.0009) test |
| N1 symmetric for relievers | inconclusive (leans yes) | prior PAs 1-2: +0.0028 (0.0004, 0.0052) fit, +0.0014 (−0.0015, +0.0043) test; club-seen +0.007 / +0.009 for new batters, but within-season reliever fatigue is not controlled |
| N1 recency | supported | last look ≤10 days ago: +0.0050 (0.0022, 0.0078) fit, +0.0054 (0.0010, 0.0098) test; longer gaps smaller |
| N1 worth a WAR adjustment | refuted | exposure SD 0.28 runs per starter-season (max 1.17) up to 2022, 0.16 since 2023; team SD 0.08 wins; no 2025 top-10 change beyond one swap at 0.01 wins |
| N2 look-neutral (trip) context | not built here; sized | times-through-order term in every model: 3rd trip +0.027 runs/PA vs 1st (both eras), ten times the second-look term; this is the part worth building |
| N3 team-mates' pitches | not run | needs Retrosheet pitch strings (zip parse); not cheap within the budget |
| N4 PPP inflation is a real context | supported | +0.0742/PA (0.0215, 0.1241) fit era, n = 548; +0.1157 (0.0954, 0.1360) test, n = 3,860; real pitchers in blowouts (margin 6+, inning 7+) −0.009 / −0.006 |
| N4 per-season PPP baseline fix helps team totals | supported (small) | per stint, 2015-2025 without 2020, n = 300: vs actual wins RMSE 5.009 → 4.976 (−0.053, −0.011); vs BaseRuns 2.312 → 2.288 (−0.045, −0.002); vs PythagenPat 2.886 → 2.896 (−0.011, +0.029) |
| N4 pitcher-side leak in the prior study | supported | PPP pitcher-seasons carry −9.1 pitching WAR (−98 runs) in 2025, and the replacement pool hands them +0.47 wins for outs as non-pitchers |
| Blowouts (6+ runs) as a hitter context | refuted as worth a term | within player hitters are worse: margin 6-8 −0.011 / −0.013, 9+ −0.018 / −0.018 per PA; SD per regular hitter 0.16 runs |

## Details

### Data and definitions

- **Plays.** The prior study's processed Retrosheet plays (`$WARDATA/events`), 1998-2025: 5,083,659 plate appearances (PAs), put in true time order (`build.py`). 2020 is excluded from every fit and test.
- **Run value.** `dre` is the change in run expectancy plus runs scored on the play: the RE24 value of the PA, with + meaning good for the hitter. This is the outcome everywhere.
- **Look.** A starter's k-th start against this batting club in this season. A "repeat" is k ≥ 2.
- **Prior PAs.** This batter's PAs against this pitcher before today's game: this season (`prior_s`) and in earlier seasons (career minus this season; used only from 2003, so five seasons of history exist).
- **PPP.** A position player pitching: a pitcher-season with under 60 batters faced and at least 30 PAs that season at a non-pitching position or DH. This is the brain-round2 rule, and it recovers their count: 712 batters faced in 2025 against their 720. It misses two-way players and could catch a converted pitcher.
- **Fit/test.** Every tuned number is fitted on 1998-2014 and checked on 2015-2025.
- **Intervals.** Coefficient intervals are 95%, clustered by pitcher-season (sandwich formula). Means and team RMSE differences use a bootstrap: over games for the PPP means, over team-seasons for RMSE (2,000 draws, seeded).
- **Fixed effects.** Removed by alternating demeaning, coded in `fe.py` with numpy only.

### N1: the second look

Unit: PAs against starting pitchers. There are 2,101,644 PAs in 82,590 starts in the fit era, and 1,098,799 in 48,586 in the test era. `look.py`, `results/look_models_*.csv`.

| model | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| A0 probe replica (pitcher-season, opponent-season fixed effects only) | +0.0051 (0.0037, 0.0065) | +0.0053 (0.0033, 0.0073) |
| A1b + park-season FE, month, start no. of season, rest days, trip, home | **+0.0029 (0.0013, 0.0045)** | +0.0016 (−0.0007, +0.0038) |
| A1 by look: 2nd / 3rd / 4th+ | +0.0027 / +0.0026 / +0.0065 | +0.0018 / +0.0008 / +0.0013 |
| A2 rivalry pair FE (pitching club × batting club × season × home side) instead of opponent and park | +0.0024 (0.0005, 0.0043) | +0.0029 (0.0001, 0.0056) |
| A3 by days since last look: ≤10 / 11-30 / 31-60 / 61+ | +0.0050 / +0.0028 / +0.0022 / +0.0019 | +0.0054 / +0.0001 / +0.0026 / −0.0001 |
| A4 by trip in this game: 1st / 2nd / 3rd / 4th | +0.0051 / +0.0023 / +0.0013 / −0.0015 | +0.0016 / +0.0010 / +0.0022 / +0.0068 |
| A5 strikeout / walk+HBP / HR rate per PA | −0.43 / +0.18 / +0.09 points | −0.21 / −0.01 / +0.06 points |

- **In plain terms.** Per 25 batters, a repeat look costs about 0.07 runs (fit era) or 0.04 runs (test era). The brain's probe said 0.16; my probe replica gives 0.13.
- **Calendar.** The calendar confound was real: month and fatigue terms take out about half.
- **Dropped model.** A6 (batter seen before vs new, without batter fixed effects) is dropped as confounded. New batters in repeat looks are bench players: their −0.02 per PA comes from who they are, not from familiarity.

**Batter level** (`batter.py`, `club.py`). Fixed effects: pitcher-season, batter-season, park-season. Controls: month, trip and home.

| dose (this batter vs this pitcher) | starters, fit | starters, test | relievers, fit | relievers, test |
| --- | --- | --- | --- | --- |
| 1-2 PAs earlier this season | +0.0009 (−0.0022, +0.0040) | +0.0012 (−0.0023, +0.0048) | +0.0028 (0.0004, 0.0052) | +0.0014 (−0.0015, +0.0043) |
| 3-5 | +0.0036 (0.0017, 0.0056) | +0.0042 (0.0012, 0.0072) | +0.0056 (0.0007, 0.0105) | +0.0032 (−0.0038, +0.0102) |
| 6-9 | +0.0052 (0.0021, 0.0084) | +0.0025 (−0.0026, +0.0076) | +0.0167 (0.0011, 0.0324) | +0.0222 (−0.0028, +0.0472) |
| 10+ | +0.0113 (0.0050, 0.0176) | +0.0086 (−0.0034, +0.0206) | +0.037 (−0.027, +0.101) | −0.014 (−0.115, +0.087) |
| earlier seasons 16+ PAs (with this season's dose held) | +0.0041 (0.0006, 0.0075) | +0.0068 (0.0024, 0.0111) | +0.0042 (−0.0067, +0.0150) | +0.0088 (−0.0053, +0.0230) |

**Hitters or the club's scouting?** I restricted to PAs where this batter had never faced this pitcher this season. I then asked whether the batter's club had already seen him in an earlier game.

| batter new this season: does the club having seen him matter? | fit | test |
| --- | --- | --- |
| starters | +0.0001 (−0.0024, +0.0026) | −0.0024 (−0.0057, +0.0009) |
| relievers | +0.0068 (0.0041, 0.0096) | +0.0090 (0.0059, 0.0122) |

- **Starters.** The familiarity belongs to the hitter who saw him. The club's second-hand knowledge adds nothing.
- **Relievers.** There is a club effect, but I could not separate it from reliever overuse. A reliever's 2nd+ appearance against a club comes with more appearances so far this season, and pitcher-season fixed effects remove only his average, not fatigue as the season goes on. Treat this as an open lead, not a finding.

**How unevenly look exposure falls** (`adjust_look.py`, `results/adjust_exposure.csv`). The runs below are valued at the frozen fit-era look penalties and centred on the season's league mix.

| era | starter-seasons (15+ starts) | repeat-look share of BF | SD of share | SD runs per starter-season | range (runs) |
| --- | --- | --- | --- | --- | --- |
| 1998-2022 | 3,564 | 0.42 | 0.10 | 0.28 | −0.55 to +1.17 |
| 2023-2025 (balanced schedule) | 435 | 0.27 | 0.09 | 0.16 | −0.26 to +0.62 |

The 2023 schedule change shows clearly: the repeat share fell from about 0.42 to 0.27 in one season. The size is tiny even so: a starter's worst case is about a tenth of a win.

**The conserving adjustment, and the held-out check.**
- **Design.** For each PA by a starter, c = b(look) − (the season's league mean of b over starters' PAs), where b(look) is frozen from the 1998-2014 fit. The pitcher is credited +c and the batter −c.
  - Every PA's two bookings cancel, so the league sum is zero.
  - Centring makes the average starter neutral, like a park factor of 1.
  - No team-mate gives anything up.
- **Held-out slope.** The 2015-2025 within-pitcher slope on repeat looks goes from +0.0016 (−0.0007, +0.0038) before the adjustment to −0.0014 (−0.0036, +0.0009) after. It over-corrects, because the test-era effect is smaller than the fit-era one.
- **Team totals per stint, 2015-2025.** The adjustment moves a team by an SD of 0.08 wins (max 0.24). It makes the match to BaseRuns slightly worse: RMSE 2.312 → 2.334 (+0.012, +0.031). That is expected, because BaseRuns contains those runs. Against actual wins there is no change: 5.009 → 5.012 (−0.005, +0.012).
- **2025 leaders, our values** (`results/adjust_leaders_2025.csv`, `adjust_pitchers_2025.csv`). The top 10 is unchanged except that Skenes and Witt swap 5th and 6th, on a difference of 0.01 wins. The top-10 pitchers keep their order; each gains 0.02-0.04 wins. The largest change for any player is 0.06 wins (abboa001).

**Verdict for N1.** The second look is a real, repeatable hitter-learning effect. It is about 0.003 runs per PA and concentrates in hitters with many recent PAs against the pitcher. As a WAR context it is too small to carry: below a tenth of a win per starter-season. It would be a nice fan split ("seen him before"), not a ledger line. The trip effect (N2) is the much bigger version of the same idea: the 3rd trip costs +0.027 runs/PA against the 1st, ten times the second look. That is where look-neutral pitching should be built, with the selection caveat that only good starters get a 3rd trip.

### N4: position players pitching

`ppp.py`, `ppp_season.py`; tables `results/ppp_*.csv`.

- **Size by season.**
  - Batters faced by PPPs: 18-76 a season before 2015; 117 in 2015, 313 in 2018, 650 in 2022 and 712 in 2025.
  - Hitter runs above a real-pitcher PA: about 101 in 2025, 88 in 2022 and 87 in 2023.
- **Baselines.**
  - Fit era (1998-2014, n = 548 PAs): +0.074 runs per PA against PPPs.
  - Test era (n = 3,860): +0.116. The inflation grew as the PPPs became more frequent.
  - It is not the blowout itself. Real pitchers at margin 6+ in innings 7+ allow −0.009 (fit) and −0.006 (test) per PA, below average.
- **Who collected it in 2025** (top 10 by run value off PPPs, our numbers). schnd001 TOR 4.95 runs in 2 PAs; schmc003 SFN 4.72 in 2; martn004 CIN 4.45 in 2; higak001 TEX 4.30 in 5; caglj001 KCA 3.54 in 3; then duraj001, vienm001, langw001, dever001 and wynna001. This board is mostly big home runs with men on, in very few PAs.
- **How uneven.**
  - The fit-era-constant fix takes an SD of 0.12 runs from regular hitters (400+ PA) in 2025, 0.70 at most.
  - With the per-season baseline the totals removed are the full 100 runs in 2025, spread the same way.
  - Per team, net runs moved: SD 1.65 runs in 2025 (−2.8 to +3.7).
- **Pitcher-side baselines and replacement.**
  - Including PPP PAs in the league average flatters every real pitcher. In 2025 the cushion is 0.39 runs per 700 batters faced: about 100 runs of pitching credit spread over the league.
  - In the prior study's tables, PPP pitcher-seasons carried −98 runs and −9.1 pitching WAR in 2025, against −11 runs in 2015.
  - The replacement pool is allocated by outs, so it handed PPPs +0.47 replacement wins in 2025 for outs recorded as non-pitchers. That is a small leak; PPP outs should be outside the pitchers' replacement pool.
- **The conserving fix** (the analogue of judging pitchers at bat against pitchers).
  - Every PA against a PPP is judged against that season's mean run value against PPPs, for the hitter and the PPP alike. Every other PA is judged against the real-pitcher mean.
  - Each of the three groups sums to zero, and each PA is booked once on each side with opposite signs.
  - The hitter keeps only what he did above other hitters facing PPPs, and the PPP's debit is zero on average. Real pitchers lose the cushion; the position players' own WAR stops absorbing the runs.
  - The baseline is a same-season mean, nothing is fitted, and the fit-era-constant variant (`ppp.py`) gives the same direction.

| per-stint team totals, 2015-2025 without 2020 (n = 300) | RMSE before | RMSE after | difference (95%) |
| --- | --- | --- | --- |
| vs actual wins | 5.009 | 4.976 | −0.053, −0.011 |
| vs neutral BaseRuns wins | 2.312 | 2.288 | −0.045, −0.002 |
| vs third-order wins | 2.766 | 2.745 | −0.040, −0.002 |
| vs PythagenPat on runs | 2.886 | 2.896 | −0.011, +0.029 |
| (check) PythagenPat with PPP excess stripped from RS/RA, vs actual wins | 4.254 | 4.235 | −0.032, −0.007 |

- **What the table shows.** Three of four targets and the PythagenPat-on-actual-wins check agree: runs scored off position players buy almost no wins. Removing them from hitters makes team totals track wins slightly better. The gain is a few hundredths of a win of RMSE: real, but small.
- **"Before" totals.** The "before" numbers are the prior study's `war_seq` summed per team stint and recentred to .500 per season. I compare only the shape of the totals, not the replacement level.

### Blowouts as a context

`ppp.py`, `club.py`; `results/blowout_models.csv`.

- **Method.** PAs not against PPPs. Fixed effects: batter-season, pitcher-season, park-season. Inning dummies. Base: a margin of 0-2 runs.

| margin | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| 3-5 | −0.0031 (−0.0045, −0.0017) | −0.0028 (−0.0047, −0.0010) |
| 6-8 | −0.0110 (−0.0134, −0.0086) | −0.0131 (−0.0163, −0.0099) |
| 9+ | −0.0176 (−0.0218, −0.0135) | −0.0183 (−0.0236, −0.0129) |
| win probability under 3% or over 97% | −0.0102 (−0.0121, −0.0082) | −0.0095 (−0.0121, −0.0070) |

- **Direction.** Hitters are *worse* in blowouts, against the same pitchers. Possible reasons: less effort, aggressive pitchers filling the zone, rested benches. The effect is stable across eras.
- **Size.** About 9% of PAs are at margins of 6+. Valued at the fit-era coefficients and centred, it is 0.16 runs SD per regular hitter-season (−0.57 to +0.60). It is real, but not worth a context term.

### Variants tried (multiple comparisons)

- **Count.** About 75 coefficients across: A0-A6 (2 eras), B1-B4 (2 roles × 2 eras), the club test (8), the PPP means and team tests (about 12) and blowouts (8). With that many looks, a few intervals excluding zero by chance are expected.
- **Claims that rest on replication in both eras.** The repeat look with pair fixed effects; recency ≤10 days; strikeouts; the batter dose at 3-5 PAs; earlier-season familiarity; the starters' null club effect; the PPP excess; blowouts.
- **Single-era results, not relied on.** The 1st-trip concentration (A4, fit era only) and walks (fit era only).
- **Uninformative and discarded.** B4 (club seen and the batter's dose in the same model) was nearly collinear and gave meaningless intervals; it was replaced by the `club.py` restriction.

## Threats

- **Fatigue and calendar.** Month, start number and rest are controlled for starters, but in-season wear has no direct measure (pitch counts per start are not used). Relievers' club-seen effect has no fatigue control at all.
- **Selection into repeat looks.**
  - A starter who did badly against a club might be skipped next time (rotation shuffling), which would bias the second-look effect down.
  - Good hitters bat more often, so they reach high doses. Batter-season fixed effects absorb level, not form within a season.
  - High doses also mean the batter has played every day, so hot streaks are partly confounded with dose.
- **Look adjustment trained on the fit era over-corrects the test era.** If adopted, it should be re-estimated per season, or pooled with shrinkage.
- **The PPP definition.** It misses two-way players, and it wrongly flags Ohtani's 2020 (under 60 batters faced and many DH PAs [memory, not checked]; 2020 is outside every test). It may flag a few converted players. Before 2015 there are few PPP PAs (548), so the fit-era baseline is noisy (0.02, 0.12). The per-season fix avoids tuning but is itself noisy in early seasons.
- **PPP team test uses the prior study's `war_seq`.** The gains are a few hundredths of RMSE and depend on that system's other leaks. The fix's direction agrees with the system-free Pythag check, which is reassuring.
- **Double counting.**
  - The PPP fix and the prior study's schedule term both touch opponent quality. If the schedule term already credits a team for facing weak "pitchers", applying both double counts. Its schedule term is team-level opponent run rates, so the overlap is at most the PPP share of opponent BF (under 0.4%).
  - The look and trip contexts overlap with any times-through-order term N2 adds: build them in one model.
- **Run value is RE24 (`dre`).** It includes baserunning on the play, so it is not the linear-weights batting credit the prior study's `war_seq` uses. The signs and orders of magnitude should carry over; the exact numbers will not.
- **Coding risk.**
  - Chronological order relies on date, the double-header digit and play order.
  - `prior_s` subtracts today's trips from a running count.
  - Starters are the first pitcher per team-game, so an opener is counted as the starter.

## Next

1. **Build N2 for real.** The trip effect (+0.027 runs/PA on the 3rd trip) is the big look-context. Build it at fixed pitch count, with the second look and the batter dose as covariates in the same model, so the three do not double count. The Savant 2025 file can add the physical check: whiff rate by trip at matched velocity.
2. **Ship the PPP fix in WAR.** Use the per-season PPP baseline, real pitchers judged against real pitchers, and PPP outs removed from the pitchers' replacement pool. It is cheap, clearly reasoned, moves about 100 runs of credit in 2025, and slightly improves the match to actual wins.
3. **Reliever club effect.** Add the reliever's appearance number and the days since his last appearance as controls. If the +0.007 to +0.009 survives, relievers are hurt by clubs that have seen them, which is a usage context for managers.
4. **"Seen him before" fan split.** Publish the batter dose table as a display: hitters gain about +0.01 runs/PA after 10+ looks. It is a story, not a WAR term.
5. **N3** (team-mates' pitches seen) still needs the Retrosheet pitch strings. It is unrun, and is now lower priority, given that starters' club-level familiarity is null.
