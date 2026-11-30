# Adversarial check of: full-season, target-principles

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I rebuilt the headline numbers of both agents with my own code: my own team-game table from the event files, my own BaseRuns and BaseRuns+, my own reading and team mapping of the Baseball-Reference (B-R) files, and my own bootstraps.

**full-season holds up.** Misses against neutral expected wins (2015–2025, no 2020): ours 2.31, B-R 3.48, second-hand FanGraphs (FG) 3.30. Theirs: 2.31 / 3.47 / 3.29. Real wins pooled: 5.02 / 4.85 / 5.30, the same as theirs. Everything is summed per stint. Each site is scored on its own .294 scale. The leak sizes, the league replacement gap and the replacement-share bias all reproduce. Two corrections:

- **"The ranking is mostly arithmetic" is overstated for the published sites.** The order does flip among our own variants. But neither site overtakes ours on any expected-wins target. Against neutral PythagenPat on real runs, B-R is still worse by +0.41 (+0.08, +0.74). About two thirds of our lead over B-R depends on the target; about a third survives.
- **B-R's league tilt is partly right.** Interleague records for 1998–2012 imply an AL edge, and the neutral target carries less than half of it. With the interleague-implied gap, B-R's miss falls from 4.03 to 3.44 in the fit seasons. The ranking does not change.

**target-principles:** I reproduced three repeat shares exactly. But the primary target, BaseRuns+ (N2x), was picked after the results were seen, and it favours ours: our lead over FG grows from 1.0 to 1.5 wins. "Strip only what does not repeat" is a predictive rule. A reflective WAR should be graded on neutral Pythag on real runs (N0) **and** on N2x, plus real wins. Grading against both does change one ranking: on real wins B-R edges ours, though not significantly.

## Verdict table

| claim | their status | my grade | one-line evidence (mine vs theirs) |
| --- | --- | --- | --- |
| FS-F1 ours closest to neutral expected wins | supported | **confirmed** | 2.31 vs B-R 3.48, +1.17 (+0.82, +1.51) [theirs 2.31 / 3.47, +1.16]; FG +1.01 (+0.67, +1.35) [+1.01]; it survives my own independent park and schedule terms: 2.45 vs 3.59, +1.14 (+0.78, +1.50) |
| FS-F2 the ranking is arithmetic, not accounting | refuted ("flips with target") | **weakened** | Flip is real against our RE24 variant and the B-R-design replica only. Published B-R stays behind ours on every expected-wins target: Pythag on real runs +0.42 (+0.07, +0.76), N0-like +0.41 (+0.08, +0.74). FG is further behind there (+1.14 / +1.39) |
| FS-F3 no system matches pooled real wins better | inconclusive | **confirmed** | ours 5.02, B-R 4.85 (−0.17; −0.55, +0.23), FG 5.30 (+0.17; −0.27, +0.62); target itself 4.97 |
| FS-F4 ours over-spread | supported | **confirmed** | slope 0.891 (0.847, 0.934) [0.891 (0.848, 0.932)]; B-R 0.980, FG 0.964 |
| FS-F5 replacement by PA causes part of it | supported | **confirmed** | flat share: miss 2.31→2.00, slope 0.891→0.922; within-league corr of team replacement wins with real wins 0.647; AL−NL 1.11 wins (1998–2012) |
| FS-F6 ours conserves; FG design leaks | supported | **confirmed (by construction)** | defence identity 3.7e-14 runs; FG-design replica SD 28.1. Ours conserves because the pitcher share is defined as the remainder, so this says nothing about whether the split is right |
| FS-F7 B-R published leaks, recent | supported | **confirmed** | runs_defense − xRA_def_pitcher: 1998–2012 mean −0.9, SD 4.3; 2013+ mean −8.5, SD 17.3 [identical]. The MLB-wide season total averages −254 runs since 2013 |
| FS-F8 B-R replacement level differs by league | supported (new) | **confirmed, and it is a per-PA rate, not volume** | league-season means AL +3.67 / NL −3.14 (1998–2012), ±2.0 (2013–19), ±0.2 (2021+). Replacement wins per 600 PA: AL 2.11 vs NL 1.81; per 600 pitcher outs: 2.09 vs 1.73; equal in 2021–25 |
| FS-F8b (implicit) the league tilt is an error | "a same-season target cannot say" | **weakened: partly justified** | AL interleague win% .529 (1998–2012) implies an AL edge of +2.35 per team (+0.75, +4.0) against an MLB-average schedule. The neutral target's AL−NL gap is 1.96 wins, against the 4.7 interleague implies; B-R's is 6.86. Target with the interleague gap: B-R 4.03→3.44 (fit), 3.48→3.36 (test); ours unchanged |
| FS-F9 schedule matters at team level | supported (by construction) | **confirmed** | park-only vs park+schedule, neutral target: +0.25 (+0.17, +0.33) |
| FS-F10 FG reconstruction changes nothing | refuted | **confirmed** | 3.30 vs no-reconstruction 3.38 [3.29 / 3.38] |
| FS-F11 this test cannot judge within-team credit | refuted (cannot) | **confirmed** | correct statement of the owner's rule |
| FS per-stint / scale / tiebreak handling | implicit | **confirmed** | 840/840 B-R team-seasons matched, 780/780 FG; one row per stint in ours; 16 tiebreakers found independently from B-R's pitcher outs; B-R season WAR 997–1001; "own realised scale" variant B-R 3.48 (no handicap from the .294 constant) |
| TP-T1 real→Pythag gap does not repeat | supported | **confirmed (coding)** | split-half share 0.00 (−0.18, 0.16) train, 0.17 (−0.06, 0.35) test [0.00 / 0.18] |
| TP-T2a offence order mostly luck | supported | **confirmed (coding), weakened (concept)** | 0.23 (0.07, 0.36) / −0.00 (−0.27, 0.21) [0.23 / 0.00]; but the layer carries play-level baserunning: corr 0.25 with our team baserunning credit, slope 0.35 runs per run |
| TP-T3 basic BaseRuns strips repeatable events | refuted (i.e. use BaseRuns+) | **confirmed (coding)** | L3o share 0.47 (0.38, 0.56) / 0.46 (0.33, 0.55) [0.47 / 0.45] |
| TP primary target N2x, chosen on principle | recommendation | **weakened** | chosen after seeing results (disclosed); it moves ours from 2.31 to 2.06, and our lead over B-R from 1.17 to 1.34 and over FG from 1.01 to 1.51. Its "repeat" rule is a predictive criterion (see Details §4) |
| TP "grading on both" changes nothing | not claimed | **one ranking changes** | ours beats B-R against every expected-wins target; against real wins B-R is ahead (−0.17, n.s.) and our RE24 variant is clearly best (−0.68; −0.99, −0.37) |

## Details

### 1. What I rebuilt, and how independent it is

Code in this folder. I share no code with the two agents.

- `build_games.py` builds one row per team-game from `$WARDATA/events/*.parquet`: runs, a win flag, and the batting-line counts on both sides. It matches `team_targets.parquet` exactly on runs. Wins differ only by the 18 tied games (0.5).
- `recheck.py` does the rest.
  - My own basic BaseRuns, which matches the prior study's `bsr_rs` exactly (rms 0.00 runs).
  - BaseRuns+ re-typed from target-principles' RESULT text, not their code.
  - My own team mapping of the B-R and JEFFBAGWELL files.
  - Every target, error and paired bootstrap (2,000 draws over team-seasons, seed 7).
  - The split-half shares (1,000 draws).
  - A second, fully independent neutral target with my own park and schedule terms. Park: one-year home/road runs factor, regressed halfway. Schedule: opponents' runs per game excluding the games against the team.
- From `agents/full-season/scratch/team.parquet` I took only what I cannot rebuild without the prior study's adjustment code: its park and schedule run terms, and the schedule-adjusted sums of our WAR (`war_seq_sa`, `war_ctx_sa`). Its park-only sums match my own per-stint sums of `player_season` exactly (max difference 0.0).
- `league.py` runs the interleague test. `repshare.py` checks F5. `identity.py` re-derives the conservation identity and the season totals.
- Outputs are in `results/*.json`. They are aggregates only, with no per-team or per-player published WAR.

A bug in my own code, found and fixed: the first version subtracted the wrong side of each head-to-head when it removed a team's own games from its opponents' totals. My independent neutral target then had SD 10.2 instead of 12.1. Fixed, it correlates 0.9987 with full-season's target.

### 2. full-season: the numbers

Typical miss (RMSE) in wins per 162, test 2015–2025 without 2020, 300 team-seasons (FG: 2015–2023, 240):

| system | neutral (their terms) | neutral (my terms) | neutral BaseRuns+ (N2x-like) | raw BaseRuns | Pythag real runs | neutral Pythag real runs (N0-like) | real wins |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ours seq-neutral, park+schedule | 2.31 | 2.45 | 2.06 | 2.35 | 2.95 | 2.89 | 5.02 |
| ours seq-neutral, park only | 2.56 | 2.83 | 2.32 | 2.31 | 2.89 | 3.07 | 5.01 |
| ours RE24 | 3.43 | 3.52 | 3.13 | 3.52 | **1.30** | **0.98** | **4.33** |
| B-R published | 3.48 | 3.59 | 3.40 | 3.52 | 3.36 | 3.29 | 4.85 |
| FG second-hand (240) | 3.30 | 3.52 | 3.56 | 3.03 | 4.03 | 4.22 | 5.30 |
| FG, no reconstruction (240) | 3.38 | 3.52 | 3.50 | 3.18 | 3.96 | 4.10 | 5.37 |

Paired differences from ours (system minus ours, 95% bootstrap interval):

| vs ours | neutral | neutral, my terms | N2x-like | Pythag real runs | N0-like | real wins |
| --- | --- | --- | --- | --- | --- | --- |
| B-R | +1.17 (+0.82, +1.51) | +1.14 (+0.78, +1.50) | +1.34 (+1.04, +1.65) | +0.42 (+0.07, +0.76) | +0.41 (+0.08, +0.74) | −0.17 (−0.55, +0.23) |
| FG | +1.01 (+0.67, +1.35) | +1.10 (+0.74, +1.44) | +1.51 (+1.18, +1.85) | +1.14 (+0.76, +1.55) | +1.39 (+0.99, +1.78) | +0.17 (−0.27, +0.62) |

The fitted-line version (one intercept and slope per system, fitted on 1998–2014) gives ours 1.80, B-R 3.65 and FG 3.30 against neutral. Theirs: 1.80 / 3.67 / 3.31.

**Specific worries, answered.**

1. **Per stint, for ours and the published files: yes.**
   - `player_season` has one row per (season, team, player). My team sums equal theirs.
   - B-R rows are summed by team stint. All 840 team-seasons match, and no row outside the AL/NL falls in 1998–2025.
   - The JEFFBAGWELL rows are summed by team: 780 of 780 team-seasons for 1998–2023.
   - I found the 16 tiebreaker team-seasons independently: B-R's pitcher outs exceed Retrosheet's outs fielded by one game. The list matches theirs.
2. **Which B-R column is WAR, and the scale.**
   - The `WAR` column is right. For batters, WAR = WAA + WAR_rep exactly. For pitchers, WAR = WAA + WAA_adj + WAR_rep, to within 0.005 rounding.
   - B-R's season totals are 997–1001 WAR, so 47.67 replacement wins per 162 is its own published scale.
   - Re-scoring every system with a per-season constant that makes its predicted wins total real wins changes nothing: B-R 3.48, FG 3.30, ours 2.31. Mean errors against real wins are all within ±0.06, except the no-reconstruction FG variant at +0.34. **No system is handicapped by the constant.**
3. **`runs_defense`.** It equals the sum of the five fielding columns exactly. It also equals runs above average minus the non-fielding parts (rms 0.024 runs per row). full-season's correction of audit-war B1 stands: the positional adjustment is not in `runs_defense`.
4. **Leak sizes: confirmed to the decimal.**
   - Through 2012: mean −0.9 runs per team-season, SD 4.3. From 2013: mean −8.5, SD 17.3.
   - Since 2013 the MLB-wide season total averages −254 runs. full-season's "250 to 550 runs a league-season" in sampled seasons is consistent with that mean or above it; "league-season" probably means MLB season. A small wording point.
5. **B-R's league replacement level: confirmed, and it is a rate.**
   - It is not just the DH's extra plate appearances. Over 1998–2012, B-R gives AL position players 2.11 replacement wins per 600 PA against 1.81 in the NL (+17%), and AL pitchers 2.09 per 600 outs against 1.73.
   - Both rates are equal in 2021–25.
   - League-season means beyond a flat share: AL +3.67 / NL −3.14 (1998–2012) and ±2.0 (2013–19). This matches "+3.5 AL / −3 NL through 2012".
6. **The headline misses re-derived:**
   - Against neutral: 2.31 / 3.48 / 3.30.
   - Against Pythag on real runs: RE24 1.30, ours 2.95, B-R 3.36, FG 4.03.
   - Against real wins: ours 5.02, B-R 4.85, FG 5.30, the target itself 4.97.
   - All match within 0.01–0.02.

### 3. full-season: where I disagree

**(a) "Mostly arithmetic" is too strong for the published sites.**
- The ranking flips only between our sequencing-neutral WAR and two systems that keep sequencing: our own RE24 variant and the replica of B-R's design.
- The published sites never overtake ours on any expected-wins target, including N0, which shares RE24's arithmetic and not ours.
- Decomposition against B-R: our lead is 1.17 on our home target and 0.41 on the most distant expected-wins target. About 0.75 wins of the margin is shared arithmetic. About 0.4 is target-independent accounting. full-season's own breakdown names the leak, runs-to-wins and the league constants.
- Against FG, our lead does not shrink on the distant target; it grows to 1.39. FG's deficit is not arithmetic.
- The summary sentence "B-R's design 2.6, ours 2.9" names the replica. A reader will take it for the published numbers, which are 3.36.

**(b) Sharing the park and schedule terms is not where the lead comes from.** With my own crude, independent park and schedule terms, every system misses by more. The lead moves by only 0.03 wins (1.17 → 1.14), and ours goes from 2.31 to 2.45. So about 0.14 of our 2.31 comes from having exactly the target's terms.

**(c) B-R's league adjustment is partly justified by data, so part of its miss belongs to the target.**
- In 1998–2012 the AL won 52.9% of 3,750 interleague games, by +0.32 runs a game.
- Against an MLB-average schedule, that implies the average AL team is +2.35 wins per 162 better than the MLB average (log5; interval +0.75 to +4.0, bootstrap over AL team-seasons). The NL mirrors it.
- The implied AL−NL gap is 4.7 wins. The neutral target carries only 1.96 of it (real wins 0.97). Its schedule term rates opponents from BaseRuns over all games, which are mostly within the league, so league strength barely shows.
- B-R's predicted gap is 6.86: the right direction, at the top of the interval.
- Moving the target's league gap to the interleague-implied value per era cuts B-R's miss from 4.03 to 3.44 (1998–2014) and from 3.48 to 3.36 (test). Ours: 2.32 / 2.33, unchanged.
- So full-season's "a same-season team target cannot say whether it is right" is too modest: interleague records can, and they say about half to two thirds of B-R's tilt is supported.
- [memory] B-R states that it sets replacement by league to reflect league quality. I did not re-read the page.

**(d) Everything else stands.** The calibration slope, the replacement share (2.31 → 2.00; corr 0.647; AL−NL 1.11 wins), the schedule term, the FG reconstruction check and the statement that this test cannot see attribution all reproduce.

### 4. target-principles

**Repeat shares re-derived.** I re-typed the formulas from the RESULT text and used my own split (odd/even games by date per team-season) and my own bootstrap:

| layer | mine train / test | theirs |
| --- | --- | --- |
| L1 conversion (real − Pythag) | 0.00 (−0.18, 0.16) / 0.17 (−0.06, 0.35) | 0.00 / 0.18 |
| L2o offence order (Pythag − BaseRuns+ offence) | 0.23 (0.07, 0.36) / −0.00 (−0.27, 0.21) | 0.23 / 0.00 |
| L3o offence non-hit events (BaseRuns+ − basic) | 0.47 (0.38, 0.56) / 0.46 (0.33, 0.55) | 0.47 / 0.45 |

These confirm the coding. They do not confirm the concept, because I used their definitions on the same events.

**Is N2x picked in a way that favours ours? Yes, measurably.** The agent says BaseRuns+ was added after both train and test numbers were seen. Against basic neutral BaseRuns, ours misses by 2.31. Against N2x-like it misses by 2.06. Its lead grows over B-R (1.17 → 1.34) and over FG (1.01 → 1.51). Their reading rule (a system wins only if it also does not lose on N0 and real wins) is the right guard. On N0 ours still beats both sites. On real wins it does not beat B-R (−0.17, not significant).

**A flaw in N2x's own logic.** The stated rule is to keep every play's outcome and strip only the arrangement of plays. But BaseRuns+ adds steals and caught stealing, not extra bases taken on hits or outs on the bases. Those land in the "order of events" layer that N2x strips. Our team baserunning credit correlates 0.25 with (real runs − BaseRuns+), slope 0.35 runs per run of credit, against 0.54 with (real runs − basic BaseRuns). So N2x still strips some play-level baserunning as "luck". It is too small to show in L2o's repeat share (about 6% of its variance), but it breaks the principle.

**Is "strip only what does not repeat" in tension with "WAR is reflective, not predictive"? Yes.**

- Repeatability measures whether something will happen again. That is the definition of a predictive stat.
- A reflective stat credits what happened, whether or not it repeats. Arrieta's 2015 second half (the owner's example) would score badly on a repeat test and must still be credited in full.
- target-principles half-concedes this: "a hot streak that did not repeat was still played". It then adds a second clause, "not a record of what happened on individual plays". That second clause does all the work.
- By the repeat rule alone, defensive order of events (repeats 0.20–0.39) is ambiguous. So are ball-in-play results (0.40–0.83). They keep the second and strip the first only because of the second clause.

**The principled reflective version.**

- Strip a layer only when it is not the value of any play under the accounting the WAR promises. Keep it whatever its repeatability.
- The owner's binding list of contexts to remove is park, schedule, league and era. **Base-out sequencing is not on that list.** The owner's luck-stripped example ("BaseRuns + PythagenPat") strips it. But the owner's own inventiveness example credits value "depending on which bases are occupied/open", which is base-state context.
- So whether sequencing counts as performance is a design choice for the owner, not something repeatability can settle.
- Runs-to-wins conversion (L1) is the one layer that is clearly not any player's play. It belongs to the game state, and the owner asked for expected wins. Strip it.
- Ball-in-play outcomes and steals, double plays and errors are plays. Keep them. That rules out P4 and basic BaseRuns on principle, with no repeatability needed.

**Which target should a reflective WAR be graded on?**

- **Primary: neutral PythagenPat on real runs (N0).** It keeps every run that actually scored, including sequencing and every baserunning advance. It strips only the owner's contexts and the runs-to-wins conversion.
- **Co-primary: N2x**, if the owner confirms that WAR should be neutral to base-out context. That is the prior study's sequencing-neutral design.
- **Always also real wins**, per team and pooled (owner: "It should be graded against both").
- Report each system's shared-arithmetic margin, as target-principles proposes.

**Does grading against both neutral and actual wins change any ranking? Yes, one.** Ours beats both sites on every expected-wins target. On real wins:

- B-R leads ours by 0.17 (interval −0.55 to +0.23).
- FG trails by 0.17 (−0.27 to +0.62).
- Our RE24 variant is the only significant leader (−0.68; −0.99, −0.37).

full-season showed the same at 3- and 5-year windows: no differences beyond the intervals among the three. So against actual wins, the sequencing-neutral design has no measured advantage over B-R. Its advantage is confined to expected-wins targets, and about a third of it survives the target least like its own arithmetic.

### What I tried

- 7 targets × 6 systems × 3 season sets, plus the fitted-line and own-scale variants.
- 3 repeat layers.
- 1 interleague league-gap target.
- 1 replacement-share variant.

One bug in my code was found and fixed (§1). There was no tuning; every number is from one run of the final code. The intervals are not corrected for multiple comparisons; the conclusions rest on margins several intervals wide, or on explicit nulls.

## Threats

- **Not fully independent.** The schedule-adjusted sums of our WAR and full-season's park and schedule terms were taken as inputs. My own neutral target guards the second, not the first. Our WAR itself is the prior study's. A bug inside `poc/war` would be shared with both agents.
- **My park and schedule terms are crude.** They use a one-year factor and runs, not BaseRuns, for opponent quality. They are meant as a robustness probe, not a better target.
- **The interleague estimate** assumes interleague games represent league strength. Home-park and DH rules in interleague games bias it slightly. Log5 halving is an approximation. The interval is wide (+0.75 to +4.0 per team).
- **Repeat shares** were re-derived from the same definitions on the same events, so this checks coding, not concept.
- **The B-R file** is today's revised history, and JEFFBAGWELL is second-hand (as both agents say).
- **Bootstraps** are over team-seasons, which treats franchises within an era as independent. Windows were not re-checked.

## Next

1. Adopt the reading rule with **N0 as primary for a reflective WAR**, N2x co-primary only on the owner's say-so, and real wins always alongside. Put the "is base-out sequencing performance?" question to the owner explicitly, quoting their two examples.
2. Add interleague-estimated league strength to the neutral target's schedule term. Without it, the target is partly league-blind before 2013 and penalises B-R's league adjustment.
3. Extend BaseRuns+ (or switch to a Markov target) so it counts extra bases taken and outs on the bases. Then N2x would stop stripping play-level baserunning.
4. Fix our replacement share to flat-per-team-game, as full-season recommends. Confirmed: miss 2.31 → 2.00, slope 0.89 → 0.92.
