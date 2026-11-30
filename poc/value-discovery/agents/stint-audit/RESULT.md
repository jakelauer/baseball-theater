# Audit: is every team-total test split by team stint?

## Summary (max 250 words; the lead reads this first)

**Yes. No team-total test in `poc/war` books a season total to one team.** Every WAR number the prior study sums by team is built per player-game from Retrosheet's batting and fielding team for that game, then summed per (season, team, player) stint (`credit.py:99,128,166,177`, `assemble.py:235-245`). I rebuilt every team total with no player key at all, straight from per-game credit for that team's games only. It matches the sum over stint rows to within 1e-13 wins in all 840 team-seasons, for every WAR column the tests use. The one exception is the reliever-leverage variant, which is also per stint but not additive (C3). The published rWAR files and the second-hand fWAR file both have per-stint rows, and the code uses them per stint. Their playing time summed by team matches Retrosheet exactly in 824 of 840 team-seasons. The other 16 are the 8 tiebreaker games (game 163), which the sites count and the study does not; that is a game-scope issue, not a stint issue, and it is negligible.

Position, replacement, league, park and schedule terms are all per stint or per game. Appendix A's target-season playing time is per stint.

**One soft spot.** The other-half test (4.3 and 4.4) computes a traded player's half-A *rate* across both his teams. Under the owner's rule that is "a rate carried over", which is allowed. A stricter per-stint-rate re-run raises every version's error by 0.07 to 0.22 wins. The headline holds or widens: −0.28 against FanGraphs' design, −0.21 against Baseball-Reference's. But one 4.4 conclusion weakens: "fielders get nothing" stops being worse on the neutral target (+0.00, interval −0.02 to +0.02).

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| Q1 our WAR attached per game/stint in every team test | supported | C1: 0 of 3.3M credit rows carry a team not in that game; C3: stint sums = team-level rebuild to 1e-13 in 840/840 team-seasons |
| Q2a published rWAR used per stint | supported | `sources.py:40` groups by (player, year, team_ID); no TOT rows; team PA/outs match Retrosheet in 824/840 team-seasons, rest = 8 tiebreaker games |
| Q2b second-hand fWAR has stints, used per stint | supported | JEFFBAGWELL has `stint_ID`, one row per stint, `sched` = team schedule length (not stint games); 0 unmapped teams, 0 stints without a rWAR partner |
| Q3 positional / replacement / league / park / schedule per stint | supported | all built per stint row or per game (`assemble.py:227,260-276`, `adjust.py:74-75`); additive, so verified by C3 |
| Q4 Appendix A playing time per stint | supported | `evaluate_predict.py:93` joins the rate to (pid, season, **team**) rows; the rate itself is a labelled carried-over rate from prior seasons |
| Q5 other-half rate stays inside the stint | refuted (allowed, but not strict) | `attribution.py:96` rate by (season, player). Per-stint rate rerun: headline holds; "fielders get nothing" loses significance on the neutral target |
| Q6 appendix C OAA per stint | inconclusive (approximated) | Savant OAA is one row per player-season; split across stints by fielding outs (9.1% of OAA runs). Dropping it moves the slope from 1.14 to 1.11 |

## Details

### What was checked, test by test (code lines in `poc/war/`)

| REPORT test | Where the team sum happens | Key used | Per stint? |
| --- | --- | --- | --- |
| 3.3 conservation ledger | `conservation.py:41-45` | (season, team) over per-game rows and stint rows | yes |
| 3.3 B-R conservation gap | `conservation.py:96-98` | bbref per-stint rows (`runs_field`, `xRA_def_pitcher`) grouped by (season, team) | yes |
| 4.3 other half (neutral) | `adjust.py:153-178` → `attribution.project` | half-B playing time per (season, team, player); half-A **rate per (season, player)** | playing time yes; rate pooled |
| 4.4 one change at a time | `attribution.py:102-130` → `project` | same | same |
| 4.5 real wins pooled | `attribution.py:186-187` (rWAR, fWAR), `194` (ours) | (season, team) over stint rows | yes |
| 4.6 same season | `evaluate_predict.py:61` | (season, team) over stint rows | yes |
| Appendix A forecast | `evaluate_predict.py:80-95` (`marcel_team`); also `evaluate_team.py:121-125` | prior rate per (pid, season) shifted forward; target playing time per (pid, season, team) | yes (rate carried over, as intended) |
| Appendix B presence | `presence_eval.py:145-146` merges presence per (season, team, player); the team test is E2 above | yes |
| Targets | `targets.py:58-59`, `assemble.team_table` | per game by batting/pitching team | yes |

Team-constrained terms are also per stint team: the pot and fielding totals (`assemble.py:242-245`), the league adjustment of positional runs (`:264-266`), replacement shares (`:270-276`), and kappa (`:348`). Park is per game (`:120`). Schedule is per player-game row, against that game's opponent (`adjust.py:55,74-75`).

### Empirical checks (`stint_checks.py` → `results/stint_checks.json`)

- **C1.** None of the 1.415M batter, 0.528M pitcher and 1.347M fielder per-game rows has a team outside that game's two teams. One player-game has the same player on both teams: Danny Jansen, `BOS202406260`, a suspended game resumed after his trade. It is correctly split 23 outs to BOS and 3 to TOR.
- **C2.** 40,470 stint rows with no duplicate keys. 3,422 multi-team player-seasons hold 7,066 stints and 3,336 wins of |war_seq|. 834 of the 840 team-seasons contain at least one such stint, so **this rule touches nearly every team**.
- **C3.** `build(by=[season, team])` has no player key, so each team's number comes only from per-game credit in that team's games. Its largest gap from the sum over stint rows, over all 840 team-seasons, is ≤ 6e-14 for war_seq, war_ctx, war_fip, war_ra, war_t50, war_t100, all pos/pit parts, rep_pos, rep_pit, posadj, PA and outs. war_lev differs by up to 2 wins because the leverage multiplier is nonlinear. That is a property of the variant, not a stint leak: the multiplier is computed per stint (`assemble.py:277-280`). **C3b:** for the 7,066 movers' stints, PA, outs, offence runs and pitching runs match their per-game rows for that team exactly.
- **C4. What the rule protects (counterfactual, not something the study did).** Booking each season total to the team where the player had the most playing time would move team totals by SD 1.75 wins (18 runs). Booking it to the last team would move them by SD 3.0 wins (31 runs), max 14 wins. Both are big next to the 0.2-win margins in 4.3.
- **C5. rWAR.** No TOT/2TM rows. 42,154 stints, 3,611 multi-team player-seasons. 1,683 rows did not map to a Retrosheet team-season, and **all are 2026**: the bbref file now carries the 2026 season, and Retrosheet ends at 2025. They fall out of every join harmlessly. No team-season lacks rWAR rows.
- **C6. Second-hand fWAR (JEFFBAGWELL, through 2023).** It **has stints**: `stint_ID`, one row per stint, 3,054 multi-team player-seasons, no aggregates. `sched` is the team's schedule length (162; 60 in 2020), so `x × sched/162` returns each stint's own value. The recovery `2 × avg − rWAR` is merged per (pid, season, team) stint (`sources.py:66-69`), and all 37,128 stints found their rWAR partner. So no multi-team player needed special handling: **0 player-seasons and 0 WAR affected**. Per-stint sanity check: the snapshot's B-R pitching WAR against today's B-R per stint has RMS gap 0.016 for traded stints and 0.029 for the rest. Traded stints are no worse.

### Published rows attached to the right team (`stint_published.py` → `results/stint_published.json`)

- **P1.** Sum each site's per-stint PA and outs by team and compare with Retrosheet's team totals. rWAR matches exactly in 824 of 840 team-seasons; fWAR in 764 of 780. The remaining 16 team-seasons are all over by about 37 to 60 PA. They are the 8 tiebreaker games ("game 163": 1998 SFN–CHN, 1999 NYN–CIN, 2007 SDN–COL, 2008 MIN–CHA, 2009 DET–MIN, 2013 TBA–TEX, 2018 MIL–CHN and COL–LAN). Retrosheet labels them `playoff` and `assemble.games()` keeps only `regular`, while both sites count them as regular season. So for those 16 team-seasons the sites' team WAR includes one extra game that the team target and our WAR do not. That is about 1/162 of a team's WAR, about 0.2 wins, against errors of 3.5 to 9 wins. Only 4 of the team-seasons are held out (2018). This is not a stint violation and needs no re-run; it is recorded as a game-scope mismatch.

### The other-half test with a per-stint rate (`stint_split_rerun.py` → `results/stint_split_rerun.csv`)

`attribution.project` (`attribution.py:96`) divides a player's half-A WAR by his half-A playing time summed over all his teams. For a deadline mover, his rate for the team-B games in half B therefore includes his team-A games. The owner's rule allows this only as "a rate carried over". The stricter version uses the rate only from half-A games for the team being scored. Setup: 4 new random splits (seed 20261130), both ways on identical splits, everything else copied from `adjust.py`/`attribution.py` (fit 1998–2014; score 2015–2025 without 2020, 300 team-seasons; 2,000-draw paired bootstrap over team-seasons). Error is wins per 162:

| Version (neutral target, schedule-adjusted) | Pooled rate (original method) | Per-stint rate | Change |
| --- | --- | --- | --- |
| FanGraphs' design | 9.02 | 9.23 | +0.22 (+0.16, +0.28) |
| Baseball-Reference's design | 8.99 | 9.17 | +0.18 (+0.12, +0.24) |
| Ours, sequencing-neutral | 8.80 | 8.96 | +0.16 (+0.10, +0.22) |
| Ours, context (RE24) | 9.07 | 9.17 | +0.10 (+0.06, +0.16) |

My pooled run is a reproduction on different splits; REPORT's 4.3 has 9.09 / 9.06 / 8.88 / 9.17.

| Comparison (neutral target) | Pooled | Per-stint |
| --- | --- | --- |
| Ours seq-neutral vs FanGraphs' design | −0.22 (−0.35, −0.10) | **−0.28 (−0.42, −0.15)** |
| Ours seq-neutral vs Baseball-Reference's design | −0.19 (−0.28, −0.11) | **−0.21 (−0.30, −0.13)** |
| Context (RE24) vs Baseball-Reference's design | +0.08 (−0.00, +0.15) | +0.00 (−0.07, +0.08) |
| 4.4 "fielders get nothing" vs seq-neutral | +0.09 (+0.05, +0.13) | **+0.00 (−0.02, +0.02)** |
| 4.4 "fielders get nothing" vs seq-neutral, raw target, unadjusted | +0.09 (+0.05, +0.13) | +0.04 (+0.02, +0.07) |
| 4.4 "nobody credited for baserunning" vs seq-neutral | −0.02 (−0.07, +0.02) | −0.03 (−0.08, +0.02) |
| 4.4 neutral batting with seq-neutral pitching vs seq-neutral | +0.16 (+0.11, +0.21) | +0.15 (+0.10, +0.20) |

Reading it:

- Keeping the rate inside the stint makes every version worse. It throws away part of a traded player's sample, so his rate falls back toward replacement through the ballast. That is expected and is not a correction of an error.
- The headline, ours against both designs, holds and widens slightly.
- One credit-split conclusion depends on the method. With pooled rates, "pitcher keeps every ball in play" is significantly worse. With per-stint rates it is not, on the neutral target, and is only slightly worse on the raw one. The likely reason is that a pooled rate carries a traded pitcher's old team's defence into his new team's games. A split that gives fielders their share removes that defence from the pitcher. So much of REPORT 4.4's evidence that "fielders must get something" is a **portability** effect from players who changed teams. That is exactly the player-level test the owner's correction asks for, and it argues for the split. But it means the team-total test alone, within a stint, cannot tell the split apart. Following COMMON.md, this must not be read as "the split does not matter"; it should be judged by a player-follows-value test.

Variants tried: 7 versions × 2 targets × 2 rate modes, one run, no tuning on held-out seasons. The intervals are not corrected for multiple comparisons.

### Statcast OAA in appendix C

The Savant OAA leaderboard has one row per player-season. `evaluate_player.py:140-143` splits a traded fielder's season OAA runs across his stints by fielding outs. That is an approximation, not true per-stint credit. 514 of 5,481 matched player-seasons are affected, carrying 9.1% of the OAA runs. Dropping those apportioned values entirely moves the team slope (pot on summed OAA, 270 team-seasons, 2016–2025 without 2020) from 1.14 (0.90, 1.38) to 1.11 (0.85, 1.37). The conclusion stands. Per-stint OAA would need Savant's per-team rows or play-level data.

### Not team-total tests, noted for completeness

`evaluate_player.p5` (`:175`, `:192`) labels a pitcher "changed teams" by the team where he had the most batters faced or outs. Players moved mid-season are then labelled by one team. This is a player-level test, outside this audit's list, but anyone reusing it for roster-change tests should switch to stints.

## Threats

- **Circular check.** C1 and C3 confirm that the study's per-game team is used consistently. Both come from Retrosheet's `batteam`/`pitteam`, so if Retrosheet credited a player to the wrong team in a game, nothing here would see it. P1's exact match against two independent sites' per-stint playing time makes that very unlikely.
- **Team-code mapping** was checked only through PA and outs agreement and unmapped codes. It is clean for 1998–2025.
- **The per-stint rerun** used 4 splits, not REPORT's 4 or 6 with the same seeds, so its levels differ slightly from REPORT's. Only the paired differences on identical splits are claims.
- **2026 rows in the bbref file**: harmless now, but any future code that keeps seasons after the Retrosheet range without a join would pick them up.
- **Tiebreaker games**: 16 team-seasons where the sites' totals cover one game more than the target. Bounded at about 0.2 wins; not corrected, because there is no per-game rWAR.

## Next

- Rerun 4.4's pitcher/fielder split as a **player-follows-value test**: do traded pitchers' pot-adjusted rates carry to the new team better than raw rates? The per-stint result says that is where the evidence really sits.
- Decide which rate the other-half test should report as primary. Per-stint is the stricter reading of the owner's rule, and the headline survives it. Pooled has more data but carries the old team's context.
- Get per-stint OAA (Savant play-level fielding from `data/savant_pitch`) to replace the outs-share split in appendix C.
- Optionally add the 8 tiebreaker games to the study (or drop them from the sites' stints) so the game scope matches exactly.

Scripts (run from the worktree root, `python3 -I poc/value-discovery/agents/stint-audit/<script>`): `stint_checks.py`, `stint_published.py`, `stint_split_rerun.py [n_splits]` (about 3 minutes for 4 splits). No rWAR/fWAR values per player or team are written; all outputs are aggregates.
