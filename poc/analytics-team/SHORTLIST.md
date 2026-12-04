# Shortlist: 24 candidates for adversarial screening

Written 4 December 2026 by the research lead's synthesis step, from the 393 ideas clustered in `poc/analytics-team/IDEAS.md`. No 2026 data was opened to write this.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How to read this

- Each candidate merges the near-duplicate cards named on its heading and keeps the sharpest version.
- "Residual" means a plate appearance's wOBA minus what the shared baseline expected for that batter, pitcher and situation (`poc/analytics/lib/pa_baseline.py`; `r_tough` in `$LAB/retro_pa_residuals.parquet`). "Points" are thousandths of wOBA.
- `$LAB`, `$PITCH` and `$WARDATA` are the data folders named in `COMMON.md`. "The 2026 columns" are the ones listed in `merge/SELECT.md`.
- Every pass mark here is a proposal for the pre-registration, not a result. Nothing below has been run. The adversary should attack the pass marks too.
- "Variants allowed" is the number of versions that may be tried on development seasons before one is frozen. Only the frozen one is judged.

## Where each can be judged

| Judge | Candidates |
|---|---|
| 2026, fresh, with the listed columns | C02, C03, C04, C05, C06, C07, C08, C09, C10, C15, C19, C20, C22, C23, C24 |
| 2026 in a reduced form, or 2026 marked not fresh | C01 (child of T12 and T10b), C11 (the challenge system changes the target), C14, C17, C18 (no release columns, so a reduced look vector) |
| Fallback only: develop on 2023 and 2024 Statcast, judge on 2025 | C12, C13, C16, C21 |

## Spread

- **Themes:** 18 of the 30 themes, plus Meta.
- **In-game callouts:** 18 of the 24 (all but C09, C12, C14, C20, C23, C24 speak during a game; C14 and C20 are pre-game callouts).
- **"Huh, nobody does that":** C04, C07, C09, C12, C13, C20, C22.
- **From the weird lens:** C13 (led by WRD-01) and C06 (its test is WRD-11's). Weird-lens cards are also merged into C01, C08, C11 and C24.
- **Meta, and runnable:** C23 (a measured table) and C24 (a generator with a built-in honesty gate).

---

## C01: The near-miss meter   (from: MAC-14, OSP-06, WRD-05, SPA-23, MAC-13)
- **Claim:** A pitcher whose two-strike pitches keep getting fouled off, and whose whiffs are near misses, is about to stop missing bats, and that predicts the rest of his outing beyond his strikeouts so far.
- **Metric:** Two arms, each against the pitcher's own earlier-days norm, through his first 12 batters. Arm A, spoil rate: fouls at two strikes divided by two-strike pitches, from Retrosheet `pitches` strings 1998–2025 (`$WARDATA/retrosheet`), or from `strikes`, `call`, `desc` in the 2026 columns. Arm B, false shots: whiffs plus mis-hits (exit speed well below what the bat speed should give) per swing, from `$PITCH` `description`, `bat_speed`, `launch_speed`, with mean `miss_distance` on whiffs as a second term.
- **Best alternative to beat:** T12, the strikeout shortfall through 12 batters, and T10b, whiff rate today. Both are computed the first-pass way and entered in the same model. Pitch count and times through the order are controls.
- **Primary test:** Rest-of-outing residual. Arm A: top fifth minus bottom fifth of spoil rate, with strikeouts so far and pitch count in the model, at least 6 points, same sign in 1998–2006, 2007–2015 and 2016–2025. Arm B: the false-shot coefficient's game-bootstrap interval excludes zero with whiff-today and the T12 term in the model, fitted on 2024, checked on 2025. One variant per arm.
- **Judge:** Arm A on 2026 (all columns exist). Arm B on 2026 only in reduced form (`bat_speed` and `ls` are in `unified_2026`; miss distance is not), with the full version judged on 2025. **Not fresh:** this is a child of T12 and T10b, both already judged on 2026. It must be registered as a variant of them and can only win head to head.
- **Callout:** "He has had eleven two-strike pitches fouled off already. When hitters spoil that many, the strikeouts usually dry up."
- **Risks the adversary should hit hardest:**
  - It may be T12 in different clothes: spoil rate and strikeout shortfall could correlate so highly that nothing is added.
  - Mis-hits are close to "hits allowed", which the first pass showed adds nothing.
  - Only 5 to 10 whiffs and a dozen two-strike pitches per starter through 12 batters: is the signal above its own noise?
  - Foul-heavy lineups: is it the opponent, not the pitcher? Check with the opposing hitters' own foul norms.

## C02: Command today   (from: INF-18, NAR-10, SPA-02, SIG-08, FIN-13)
- **Claim:** How far a pitcher's locations today sit from his own usual pattern predicts the walks and damage in the rest of his outing, beyond his ball rate so far.
- **Metric:** `$LAB/unified_2023..2025` `px`, `pz`, `ptype`, `stand`, `balls`, `strikes`, `pitcher`, `game_pk`. For each pitcher, pitch type, batter side and count class, his earlier-days location centre and spread. Today's score is the divergence of his first 15 batters' location cloud from that norm (Gaussian, per cell, pitch-weighted). No catcher target is needed. Secondary read on Retrosheet `pitches` strings: a burst flag when at least 5 of the last 6 pitches were balls beyond what the counts predict.
- **Best alternative to beat:** Balls per pitch so far today, plus the T12 strikeout shortfall and batters faced. Public rival: Location+ (season level, no in-game version), described not rebuilt.
- **Primary test:** Rest-of-outing residual and walk rate, top third minus bottom third of the divergence score through 15 batters, controlling for balls per pitch so far, batters faced and T12. Pass: at least 8 points, game-bootstrap interval excluding zero. Fit on 2023–2024, check on 2025. Two variants allowed (full divergence; scatter only). The burst flag is a separate secondary test on 1998–2018 against 2019–2025, matched within pitcher on ball rate so far and pitch count.
- **Judge:** 2026. Every column is in the 2026 file. Location was never judged in the first pass, so this is fresh, though it uses the same "today against his norm" template as T10 and T12.
- **Callout:** "His slider is landing a foot from where he usually puts it. When his command drifts like this, the next few innings tend to go badly."
- **Risks the adversary should hit hardest:**
  - It may be a walk counter: does it survive balls per pitch so far?
  - A game plan for tonight's lineup moves locations on purpose. Divergence is not always a miss.
  - Mixing pitcher-games guarantees that balls look clustered. The burst test must be within game.
  - The same bad-day state as T12 may already hold all of it.

## C03: Handling time: the foul-ball experiment   (from: ECO-21, BOD-02, BOD-27, NET-09, NAR-16)
- **Claim:** Pitches thrown earlier in the same half-inning, with no rest between batters, hurt a pitcher against the next batter beyond his game pitch count, and foul balls prove it is fatigue and not a bad day.
- **Metric:** Retrosheet `pitches`, `nump`, `pitcher`, `inning`, `gid` (`$WARDATA/retrosheet/<year>plays.zip`), joined to residuals in `$LAB/retro_pa_residuals.parquet`. For each plate appearance: pitches already thrown this half-inning, and within those, the foul balls hit by earlier batters. Fouls add pitches without adding baserunners or runs.
- **Best alternative to beat:** Game pitch count plus times through the order, both in the model. Also the first pass's results-so-far read (T11), since a long inning is partly a bad day.
- **Primary test:** Next-batter residual on earlier fouls this half-inning, controlling game pitch count, look, outs, runners and results so far. Pass: batters who follow 4 or more earlier fouls do at least 6 points better than batters who follow none, interval excluding zero, same sign on the check years. Develop on 1998–2019, check on 2021–2025. Two variants (fouls only; all pitches this inning). One side arm: after a single plate appearance of 9 or more pitches, does the next batter gain?
- **Judge:** 2026. It needs only `pitch_n`, `desc`, `inning`, `pitcher`, `at_bat` and outcomes, all present.
- **Callout:** "That is 27 pitches this inning, nine of them fouls. Hitters facing a pitcher this deep into one inning do about ten points better."
- **Risks the adversary should hit hardest:**
  - Fouls are not random: a pitcher who cannot finish hitters gives up fouls (the C01 state). The foul design may not cut the bad-day leak after all.
  - The earlier study found pitches drained by long at-bats dead as value (S3). Is this the same null from the other side?
  - Managers pull pitchers in long innings, so the batters who face a tired pitcher are a selected set.
  - Collinearity with game pitch count: check the estimate inside narrow pitch-count bands.

## C04: Running from a pitch   (from: FIN-12, GT-05, COG-15, COG-17)
- **Claim:** After one of his pitches is hit for a home run, a pitcher throws that pitch less than after an equally hard-hit out, and hitters profit from the retreat.
- **Metric:** `$LAB/unified_2023..2025` `ls`, `la`, `event`, `ptype` (grouped), `pitcher`, `stand`, `balls`, `strikes`, `dre`. Trigger: a ball hit 100 mph or harder on pitch group g. Treated: it was a home run. Placebo: it was caught, in the same exit-speed and launch-angle band. Outcome 1: share of group g in his next 15 pitches, in the same counts and batter side, against his own norm. Outcome 2: run value (`dre`) on those 15 pitches against his norm.
- **Best alternative to beat:** "No change": the pitcher's season mix by count and side. The first pass's finding that one result carries about 2% (T1, T2) is the yardstick for calling the retreat an over-reaction. Nothing public measures this.
- **Primary test:** Home run minus loud out. Gate: a retreat of at least 3 usage points, game-bootstrap interval excluding zero. Then the primary outcome: batters gain at least 0.5 runs per 100 pitches over the next 15 pitches after the home run, relative to after the loud out, interval excluding zero. Fit on 2023–2024, check on 2025. One window (15 pitches), one trigger threshold.
- **Judge:** 2026. `ls`, `la`, `event`, `pitch_type` and `dre` are all present. Fresh.
- **Callout:** "That homer came off the slider. He has thrown two since. Pitchers usually run from the pitch that got hit, even when it was only bad luck."
- **Risks the adversary should hit hardest:**
  - A home run is real information that the pitch is flat today. Does the retreat follow the pitch's shape today (`ivb`, `hb`, `speed` against norm) once that is controlled?
  - Score and base state change after a home run and not after an out. Match on them.
  - Survivorship: pitchers are pulled after home runs, so the "next 15 pitches" sample is selected.
  - The retreat may be real and cost nothing. Then it is a Describe fact, not a measure.

## C05: The fear tax   (from: COG-18, OSP-17)
- **Claim:** After a home run, the same hitter is challenged less in his next plate appearance than after an equally well-struck out, and the extra caution hands him walks.
- **Metric:** `$LAB/unified_2023..2025` consecutive plate appearances by a batter in one game: `xwoba`, `event`, `zone`, `ptype`, `balls`, `strikes`, `woba`. Treated: previous trip was a home run. Placebo: previous trip was an out with xwOBA of 0.9 or more. Outcomes in the next trip: in-zone rate, fastball rate, walk rate, residual.
- **Best alternative to beat:** "No change", with the earlier study's respect probe (S25) as the nearest prior work, and the hitter's own season zone rate as the baseline.
- **Primary test:** Matched within batter-season and count. Primary outcome is the walk rate and residual in the next plate appearance, home run minus loud out. Pass: a walk-rate gap of at least 1.5 percentage points, interval excluding zero, with the zone-rate shift in the predicted direction. Fit on 2023–2024, check on 2025. One variant.
- **Judge:** 2026. All columns present. Fresh.
- **Callout:** "He homered last time up. Pitchers give a man who just went deep fewer strikes than one who just lined out to the wall, and it shows up as walks."
- **Risks the adversary should hit hardest:**
  - After a home run the score, the pitcher and the leverage have often changed. The loud out leaves the old pitcher in.
  - A new pitcher has not "seen" the home run. Split by same pitcher or new pitcher: the effect should live in the same-pitcher half.
  - The hitter may change too (swinging for another one). Separate his chase rate from the pitcher's zone rate.
  - Small effect on a few thousand pairs a season: is the interval honest?

## C06: Has he shown it yet? Learning by dose   (from: WRD-11, COG-04, ECO-14, MAC-21, INF-03, GT-10)
- **Claim:** The third-time-through penalty is mostly a count of how many of each pitch type this hitter has seen tonight, so a pitch he has not yet been shown still plays as new, even late in the game.
- **Metric:** `$LAB/unified_2023..2025` `game_pk`, `batter`, `pitcher`, `at_bat`, `pitch_n`, `ptype` (grouped), `dre`, whiff from `call`. For every pitch: how many pitches of the same group, and of other groups, this batter has already seen from this pitcher today.
- **Best alternative to beat:** Times through the order as a trip number (T7, about 13 and 21 points), plus pitch count. The ledger's pitch-count version (H4) is the rival explanation.
- **Primary test:** In second and third trips, pitch groups the pitcher throws at least 15% of the time. Compare run value and whiff per swing on first-sight-today pitches against pitches of a group seen three or more times, within pitcher-game, group, count and location bin, holding pitch count. Then refit the trip penalty with the same-group dose added. Pass: the dose term absorbs at least a third of the third-trip coefficient, and first-sight pitches beat repeat pitches with an interval excluding zero. Fit on 2023–2024, check on 2025. Two variants (same-group count; same-group and other-group counts).
- **Judge:** 2026. All columns present. The trip penalty itself (T7) was judged on 2026, but the per-type dose was not. Fresh as a decomposition.
- **Callout:** "Third time through, but he has not shown this hitter the changeup yet. A pitch a hitter has not seen tonight still plays like it is the first inning."
- **Risks the adversary should hit hardest:**
  - Selection: a pitcher unveils a pitch when the hitter and count suit it, and withholds one that is not working.
  - Same-group dose is nearly collinear with pitch count and trip number. Is there enough independent variation?
  - Pitchers with more pitch types are different pitchers. Keep the comparison within pitcher-game.
  - Public work on a gradual penalty exists. Is "by pitch type" enough to be new?

## C07: Does the dugout share?   (from: GT-11, INF-23, NET-10, COG-05)
- **Claim:** Part of the times-through penalty is second-hand: a hitter does better against a pitch type the more of it his teammates have already been shown tonight, even with no looks of his own.
- **Metric:** `$LAB/unified_2023..2025`, same keys as C06. Per pitch: own-seen count of that pitch group, and team-seen count (thrown to anyone on his team earlier tonight). Outcomes: run value, whiff per swing, and correct swing or take decision. Starting lineups and pinch hitters come from batting order in `at_bat` sequence.
- **Best alternative to beat:** Times through the order counted on the hitter's own looks only (T7), plus pitch count as the fatigue control.
- **Primary test:** The natural experiment is the pinch hitter: team-seen high, own-seen zero. Compare his first plate appearance against that pitcher with a starter's first plate appearance (both zero own looks), by pitches of each group already thrown to the lineup, with pitcher-game effects. Pass: the team-seen coefficient is at least a third of the own-seen coefficient, both intervals excluding zero, on 2023–2024 and again on 2025. One variant.
- **Judge:** 2026. All columns present. Fresh.
- **Callout:** "The lineup has seen 14 sliders tonight. This pinch hitter has seen none himself, but hitters in his spot still handle it better than the leadoff man did in the first."
- **Risks the adversary should hit hardest:**
  - Team-seen rises with pitch count and inning. It may be pitcher fatigue wearing a different label.
  - Pinch hitters are chosen for the matchup, and they carry a known pinch-hit penalty.
  - Late in a game the pitcher is usually a reliever with few pitches shown. The usable sample may be small.
  - A zero is still a clean answer (the penalty is personal). Make sure the test can detect a third.

## C08: The league fear map   (from: SPA-04, WRD-07, FIN-15, ECO-05, OSP-10)
- **Claim:** A change in where and how carefully the league pitches a hitter, measured against what the same pitchers do to everyone else, shows up before the change in his results.
- **Metric:** `$LAB/unified_2023..2025` `px`, `pz`, `sz_top`, `sz_bot`, `ptype`, `balls`, `strikes`, `pitcher`, `batter`, `game_date`. For each pitch, the expected in-zone rate, fastball rate and location cell from that pitcher against all hitters of that side in that count. A hitter's map is actual minus expected, over a rolling 30 days. The headline number is his challenge share: pitches in the heart of the zone in hitter's counts, above expected.
- **Best alternative to beat:** His rolling 30-day xwOBA and bat speed, plus the raw zone rate he sees (published by FanGraphs). All three go in the model.
- **Primary test:** First a gate: does the change in challenge share lead his future 30-day residual, or only lag his past one? If the lead side is zero, stop. Then: the top fifth of challenge-share risers against the bottom fifth over the next 30 days, beyond last-30 xwOBA and bat speed. Pass: at least 8 points, hitter-bootstrap interval excluding zero. Fit on 2023–2024, check on 2025. Two variants (challenge share only; challenge share plus inside share).
- **Judge:** 2026. All columns present. Fresh.
- **Callout:** "Over the last three weeks pitchers have started coming right at him. The league usually knows something before the box score does."
- **Risks the adversary should hit hardest:**
  - Reverse causation: pitchers react to his results, so the map lags. The gate must be strict.
  - His own chase and swing habits change where he is pitched. Take them out.
  - The earlier study refuted lineup protection through zone rate (X18). Who bats behind him also moves the map.
  - Season-level hitter ground is crowded (T15). Keep this as a within-season leading sign.

## C09: Reputation lag   (from: GT-15, GT-14)
- **Claim:** Hitters keep taking pitches against a pitcher according to last year's control, so a pitcher who has newly found the zone collects free called strikes for weeks until the scouting catches up.
- **Metric:** `$LAB/unified_2023..2025` `zone`, `call`, `balls`, `strikes`, `pitcher`, `game_date`. Per pitcher: last season's in-zone rate and his rolling last-30-days rate (earlier days only). Outcome: opponents' take rate on in-zone pitches in hitter's counts (2-0, 2-1, 3-0, 3-1), against the league curve of take rate by pitcher zone rate. The mirror for hitters: the zone rate a hitter is shown against what his current damage warrants.
- **Best alternative to beat:** Called-strike-plus-whiff rate (CSW), the public early sign of a pitcher's change, computed from `call`. And the last-30-days zone rate alone.
- **Primary test:** Pitchers whose zone rate moved at least 4 points between seasons (2023 to 2024, 2024 to 2025). Regress weekly in-zone take rate on both last season's and the last 30 days' zone rate. Pass: last season's rate keeps a positive coefficient for at least three weeks, interval excluding zero, and "unclaimed reputation" predicts next-month called strikes beyond CSW. One variant.
- **Judge:** 2026, using pitchers whose zone rate moved from 2025 to 2026. All columns present. Fresh.
- **Callout:** "Hitters are still taking against him like he is wild. He is not any more. That is close to a free strike every at-bat."
- **Risks the adversary should hit hardest:**
  - Few pitchers move 4 points, and those who do often changed their pitch mix too, which changes take rates by itself.
  - Opponent mix: early-season opponents differ from later ones.
  - Regression to the mean in zone rate can fake a "lag".
  - The hitter mirror is circular: his in-zone damage depends on the pitches he is shown.

## C10: Path to the count   (from: COG-12, MAC-15)
- **Claim:** The same count reached by different pitch paths leads to different outcomes, so a count is not the complete summary every public table treats it as.
- **Metric:** Retrosheet `pitches` strings 1998–2025 (`$WARDATA/retrosheet`), joined to residuals. At each two-strike count, path features: fouls so far, any swinging strike, any called strike taken, and the ordered path at 1-2 and 2-2. Outcome: the rest-of-plate-appearance residual.
- **Best alternative to beat:** Run value by count (the standard count tables), computed from the same data, with batter and pitcher baselines in. Batter-season whiff rate is added to block selection into paths.
- **Primary test:** Final-outcome log loss at a fixed count, count only against count plus path. Pass: at least one path feature moves expected wOBA by 10 points at a fixed count, with the same sign in 1998–2006, 2007–2015 and 2016–2025, and the best and worst ordered paths at 1-2 differ by at least 15 points on 2020–2025 after being ranked on 1998–2019. Three path features, counted.
- **Judge:** 2026. The path is rebuilt from `pitch_n`, `call` and `desc`. Fresh.
- **Callout:** "It is one and two, but he got here on two swings and misses, not two fouls. Hitters who reach this count that way do about fifteen points worse."
- **Risks the adversary should hit hardest:**
  - Selection: free swingers reach 1-2 by whiffs and contact hitters by fouls. Is it the path or the people?
  - With batter and pitcher effects fully in, does anything remain?
  - Some public count-path work exists. Check before calling it new.
  - A league fact is likely; a per-player trait is not. Do not let it be sold as one.

## C11: Tonight's zone by the third inning   (from: MAC-17, WRD-23, SIG-19, SPA-12)
- **Claim:** The strike zone an umpire calls in the first three innings tells you tonight's zone for the rest of the game, well beyond his career tendency, and it moves strikeouts and walks.
- **Metric:** `$LAB/unified_2023..2025` called pitches `px`, `pz`, `sz_top`, `sz_bot`, `stand`, `balls`, `strikes`, `call`, with the plate umpire joined from the Retrosheet game-information file. A league called-strike model on location, count and side gives each call's expected rate. Tonight's surplus is called minus expected over innings 1 to 3, overall and by edge region (top, bottom, inside, outside), shrunk by the number of calls.
- **Best alternative to beat:** The umpire's career surplus from earlier games only (what public umpire scorecards rest on), plus both catchers' season framing.
- **Primary test:** Innings 1–3 surplus predicts innings 4–9 surplus with the career surplus in the model. Pass: an added slope of at least 0.3, interval excluding zero, and lower log loss on later calls than the career-only forecast. Then strikeouts minus walks in innings 4 and later by early-surplus third. Built on 2023–2024, checked on 2025. Two variants (overall; by edge region).
- **Judge:** 2025 is the primary judge. 2026 has the columns (`ump`, `px`, `pz`, `call`, `review`), but the 2026 challenge system changes which calls stand, so 2026 is reported separately as a second read. The ledger's pitcher-umpire fit (J1) is a cousin and is untested.
- **Callout:** "The low strike has been there all night: seven called below the knees through three. Expect that to hold, and it favours the sinkerballer."
- **Risks the adversary should hit hardest:**
  - The two catchers and two pitchers in the game make "tonight's zone". Is it the umpire or the battery?
  - Tracking calibration at a park on a night shifts `pz` for everyone and would look like a zone.
  - The pass may be close to automatic. The real question is the size beyond career tendency and whether strikeouts move.
  - Under challenges, do early calls still predict late calls?

## C12: The zone is a box   (from: PHY-10, SPA-09)
- **Claim:** Some pitches cross the front of the plate as strikes and the middle or back as balls, or the reverse, and a model that knows the whole path predicts calls better than every flat-plane model in public use.
- **Metric:** `$PITCH/2023..2025.parquet` `vx0`, `vy0`, `vz0`, `ax`, `ay`, `az`, `release_pos_y`, `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `description`. Rebuild each taken pitch's path from the front of the plate to the back. Label it: through the box, front only, back only, or never. Per pitcher and pitch type, the share of each label.
- **Best alternative to beat:** A flat-plane called-strike model on `plate_x`, `plate_z`, count and side, fitted on the same data. That is the basis of public framing and umpire accuracy numbers.
- **Primary test:** Fit the flat model on 2023–2024 takes. On 2025 takes within 2 inches of the edge, compare log loss with and without the path label, paired bootstrap over games. Pass: lower log loss with interval excluding zero, and back-only takes called strikes at least 5 percentage points more often than flat-matched pitches. One variant. First step before anything: confirm which plane `plate_x` and `plate_z` are measured at.
- **Judge:** Fallback: develop on 2023–2024, judge on 2025. The 2026 columns have no acceleration or velocity components, so the path cannot be rebuilt there. The ledger already froze a cousin for 2026 (J2, which pitch shapes lose called strikes under challenges). If this passes on 2025, its labels become J2's sharper pre-registration once 2026 trajectories are fetched.
- **Callout:** Not a live callout. On a pitcher's page: "His curveball clips the front of the zone and drops out the back. Umpires give it to him. The challenge system will not."
- **Risks the adversary should hit hardest:**
  - The path label is nearly a function of pitch type and height. Does it add anything once those are in?
  - Rebuilt paths over 17 inches carry tracking error larger than the effect.
  - If the flat coordinates are already at the middle plane, half the idea changes sign.
  - Catchers receive breaking balls differently. Is it the path or the catch?

## C13: Ball of the day   (from: WRD-01, PHY-01)
- **Claim:** How much tonight's pitches slow down between hand and plate measures tonight's air and tonight's baseballs, and forecasts how far fly balls carry for the rest of the game better than the weather report.
- **Metric:** `$PITCH/2023..2025.parquet` `vx0`, `vy0`, `vz0`, `ax`, `ay`, `az`, `pitch_type`, `pitcher`, `game_pk`, `inning`. Per pitch: the deceleration along the flight path, gravity removed, divided by speed squared. The game's drag number is the median over four-seam fastballs in innings 1 to 3, both teams, each pitch minus its own pitcher's season median at that park. Outcome: `hit_distance_sc` on fly balls from inning 4 on, after `launch_speed`, `launch_angle`, spray (`hc_x`, `hc_y`) and park.
- **Best alternative to beat:** A weather model: game-time temperature, wind and sky from the Retrosheet game-information file, plus park-by-month means. That is what public carry tools rest on.
- **Primary test:** Kill first: the innings 1–3 drag number must correlate at least 0.3 with the innings 4–9 number in the same game. Then, on 2025 (fitted on 2023–2024), the drag number must explain fly-ball distance beyond temperature, wind and park. Pass: at least 3 feet per standard deviation with the sign physics predicts, game-bootstrap interval excluding zero. Second mark: home runs per fly ball differ between the top and bottom fifth of games. One variant.
- **Judge:** Fallback: develop on 2023–2024, judge on 2025. The 2026 columns hold release speed only, with no acceleration or plate speed, so drag cannot be measured there.
- **Callout:** "The ball is carrying tonight. Going by how the pitches are holding their speed, a fly ball is travelling about six feet farther than usual here."
- **Risks the adversary should hit hardest:**
  - Per-park, per-night tracking calibration looks exactly like drag. Both would move every pitcher together.
  - If temperature and altitude already explain it, the pitches add nothing. The earlier study found weather real but small (X26).
  - Six feet is about one standard deviation of nothing if the within-game repeat is weak.
  - Season and month drag studies exist. The new part is only the per-game, mid-game forecast.

## C14: A platoon split from geometry   (from: PHY-22)
- **Claim:** A pitcher's left-right split can be forecast from his arm slot and how his pitches approach each side, before he has faced enough hitters to measure it.
- **Metric:** `$PITCH/2023..2025.parquet` per pitcher and pitch type: `arm_angle`, `release_pos_x`, horizontal approach angle (from the rebuilt path), `api_break_x_batter_in`, `pfx_z`, and usage by `stand`. A hand-written ridge regression of the observed wOBA split on those features, fitted on pitchers with enough of both sides.
- **Best alternative to beat:** The standard method: his observed split shrunk toward the league's by sample size (The Book's approach; first-pass proposal P13). Also the league-average split alone.
- **Primary test:** Pitchers with under 150 career batters faced on the short side. Plate-appearance log loss for three forecasts: league, shrunk observed, geometry. Pass: geometry has the lowest log loss with a pitcher-bootstrap interval on the difference excluding zero, and geometry plus shrunk observed beats shrunk observed alone for everyone. Fitted on 2023–2024, checked on 2025. Two variants (full geometry; movement and usage only).
- **Judge:** 2026 in reduced form: `hb`, `ivb`, `speed`, `ext`, `pitch_type` and `stand` are present, arm angle and release side are not. The reduced variant is judged on 2026 debut pitchers, the full one on 2025. It stands on T6 (a pitcher's own split is real), which was judged on 2026, but it is a different claim: a forecast for pitchers with no history.
- **Callout:** "He has faced nine left-handed hitters in the majors. From his arm slot and his slider, expect lefties to hit him about thirty points better."
- **Risks the adversary should hit hardest:**
  - Arm slot and platoon is old lore. Is the tested forecast new, or only the packaging?
  - Splits are very noisy targets. Can a few hundred new pitchers separate three forecasts?
  - New pitchers are used selectively (same-side matchups), which biases the observed split.
  - Without arm angle, is the 2026 version the same measure at all?

## C15: The bat speed tape   (from: FIN-21, BOD-11, COG-09, NAR-17)
- **Claim:** A hitter's bat speed in his first two trips tonight, against his own normal, predicts his later trips tonight, where his results so far do not.
- **Metric:** `$LAB/unified_2024..2025` `bat_speed`, `swing_len`, `balls`, `strikes`, `speed`, `batter`, `game_pk`, `at_bat`. On competitive swings (his top 90%), adjust for count and pitch speed. Today's reading is the mean over his first two plate appearances minus his mean over the prior 60 days.
- **Best alternative to beat:** Rolling xwOBA and rolling exit velocity (T14, which failed), and his results so far today ("he is 2 for 2"). A teammate-swap placebo checks it is the man, not the night.
- **Primary test:** Residual in his third and later plate appearances, top fifth minus bottom fifth of today's reading. Pass: at least 10 points, game-bootstrap interval excluding zero, and the teammate placebo near zero. Fitted on 2024, checked on 2025. One variant. A side arm scores swing-and-take decisions over the same two trips, counted as a second variant.
- **Judge:** 2026. `bat_speed` and `swing_len` are in `unified_2026`, and 2026 bat speed has not been used in any test. It is the hitter's twin of T10 but a different signal on a different player, so it is fresh.
- **Callout:** "His bat is two miles an hour quicker than usual tonight. When a hitter's swing is that live early, his later at-bats run about ten points better."
- **Risks the adversary should hit hardest:**
  - About four to eight swings in two trips. Is the reading mostly noise?
  - Bat speed moves with pitch location, count and the score (coasting, X22). The adjustment must be done before, not after.
  - Every hitter day-state tested so far failed (T2, T14). Why would this one differ?
  - Tonight's pitcher drives bat speed (hard throwers, soft throwers). Compare within pitcher faced.

## C16: The catcher's legs   (from: PHY-15, BOD-12, BOD-15)
- **Claim:** A catcher's bat slows as the pitches he has caught tonight and this week pile up, by more than any other hitter's bat slows over the same innings.
- **Metric:** `$PITCH/2024..2025.parquet` `bat_speed`, `fielder_2`, `batter`, `game_pk`, `inning`, `batter_days_since_prev_game`. For each catcher plate appearance: pitches he has caught tonight before it, and in the trailing 3 and 7 days. His bat speed against his own count-and-location norm. The same slope for non-catcher teammates in the same games and innings is subtracted.
- **Best alternative to beat:** The flat positional view ("catchers hit worse") and rest-day rules of thumb. Also plain inning number, since every hitter's swing may change late.
- **Primary test:** Difference in differences: catchers' bat-speed slope on pitches caught tonight minus non-catchers' same-inning slope. Pass: a gap of at least 0.3 mph per 100 pitches caught, catcher-bootstrap interval excluding zero, and the weekly dose adds beyond tonight's. Then the link to results: later-trip residual by pitches-caught third. Fitted on 2024, checked on 2025. Two variants (tonight; tonight plus trailing week).
- **Judge:** Fallback: 2024 to develop, 2025 to judge. `bat_speed` is in the 2026 file but the catcher's identity is not among the 2026 columns. If the lead adds the fielding position to the 2026 extract before pre-registration, without reading outcomes, 2026 can judge it.
- **Callout:** "He has caught 140 pitches tonight and 600 this week. A catcher's bat at this point is usually about half a mile an hour slow."
- **Risks the adversary should hit hardest:**
  - Pitches caught tonight is nearly the inning. The non-catcher control must really be the same innings and the same pitchers faced.
  - Late innings bring hard-throwing relievers, which changes every swing.
  - Managers rest tired catchers, so high weekly doses are a selected, sturdier group.
  - A real slowdown may not move results at all. Then it is a Describe fact.

## C17: Twin exposure   (from: NET-15)
- **Claim:** The edge a pitcher has the first time a hitter meets him shrinks when the hitter has already seen a lot of pitchers who look like him.
- **Metric:** `$PITCH/2023..2025.parquet` pitcher-season look vector: `arm_angle`, `release_pos_x`, `release_pos_z`, `release_extension`, fastball `release_speed`, mix shares, `pfx_x` and `pfx_z` by pitch group, `p_throws`, standardised. For each first career meeting (checked against Retrosheet back to 1998), the batter's prior plate appearances against the pitcher's 20 nearest look-alikes. Outcome: residual.
- **Best alternative to beat:** The first-meeting penalty as one flat league number, and the batter's total career plate appearances (plain experience). The first pass's pitch-type matchup (T9) is the nearest rival.
- **Primary test:** First meetings, top third against bottom third of twin exposure, controlling career plate appearances. Pass: at least 8 points, interval excluding zero. Placebo: exposure to the 20 farthest pitchers, matched on plate appearances, shows nothing. Develop on 2024–2025 first meetings. One variant, one neighbour count (20).
- **Judge:** 2026 in reduced form. The look vector without arm angle and release point (`speed`, `ivb`, `hb`, `ext`, mix, `p_throws`) can be built from the 2026 columns, and vectors for known pitchers are frozen from 2025. If the reduced vector does not reproduce the full result on 2025, fall back to 2025 as judge.
- **Callout:** "First look at him. But this hitter has 60 trips against pitchers with the same low slot, and hitters with that background lose less the first time."
- **Risks the adversary should hit hardest:**
  - Twin exposure may just be experience. The farthest-twin placebo must be matched tightly.
  - Familiarity with a named pitcher carries only 2% (T1). Why would familiarity with a look carry more?
  - First meetings are few and skewed to rookies and call-ups on one side or the other.
  - Hitters with many looks at a common type are better hitters who stayed in the league.

## C18: Handoff contrast   (from: NET-17, COG-29, ECO-02, INF-26)
- **Claim:** A reliever does better over his first few batters the more his look differs from the pitcher he replaced, and only against batters who actually faced the man before him.
- **Metric:** `$PITCH/2023..2025.parquet` at each pitching change: the distance between outgoing and incoming pitchers in `arm_angle`, `release_pos_z`, fastball `release_speed`, movement and hand, plus the overlap of their arsenals weighted by the pitches each batter saw tonight. Outcome: residual and whiff rate for the reliever's first three batters, with a reliever effect removed.
- **Best alternative to beat:** The reliever's season line with the platoon edge, and the times-through-the-order reset that any new pitcher gets. The ledger's team-season version (I2) is untested.
- **Primary test:** Difference in differences: the contrast slope for batters who faced the outgoing pitcher tonight minus the slope for batters who did not (pinch hitters and those who missed him). Pass: top third minus bottom third of contrast worth at least 8 points more for batters who saw him, interval excluding zero. Fitted on 2023–2024, checked on 2025. Two variants (look distance; arsenal overlap).
- **Judge:** 2026 in reduced form: speed, `ivb`, `hb`, `ext`, `pitch_type` and hand are present; arm angle and release height are not. The reduced contrast is frozen for 2026, and the full version is judged on 2025.
- **Callout:** "From a 97 mile-an-hour over-the-top righty to a sidearm lefty at 88. Relievers who look this different from the man before them get a bigger first-batter edge."
- **Risks the adversary should hit hardest:**
  - A reliever's own contrast barely varies: he mostly follows the same kinds of starters. Is there enough within-reliever variation?
  - Managers pick the reliever for the matchup. Contrast and platoon edge travel together.
  - Batters who did not see the outgoing pitcher are pinch hitters, a different population.
  - Public speed-contrast pieces exist. The saw-him-or-not split is the only new part.

## C19: Pitcher or lineup? The rally after a pitching change   (from: NET-18, NAR-13)
- **Claim:** When several batters in a row reach, most of what carries to the next batter is the pitcher having a bad day, and the share that survives a pitching change is the lineup's real momentum.
- **Metric:** `$WARDATA/events/<year>.parquet` joined to `$LAB/retro_pa_residuals.parquet`, 1998–2025. Within a half-inning: the sum of the previous three batters' residuals, and whether the pitcher changed before this batter. Outcome: this batter's residual. A game-environment control: the other team's mean residual in the same game (same air, park and umpire).
- **Best alternative to beat:** The first pass's results-so-far read (T11, T12), which says it is the pitcher, and plain run expectancy, which says nothing carries. The first pass's teammate placebo (L2) is the nearest prior test.
- **Primary test:** Slope of the next batter's residual on the previous three, same pitcher against after a change, with the environment control in. Momentum passes only if the after-change slope is at least a third of the same-pitcher slope, interval excluding zero. The pitcher passes if the same-pitcher premium is at least 8 points. Develop on 1998–2019, check on 2021–2025. One variant. A side read limits changes to the pitcher's usual pitch-count range, so they are less driven by the rally.
- **Judge:** 2026. It needs only the pitcher, the batting sequence and outcomes. The pitcher half rests on T11 and T12 (judged). The after-change half is fresh.
- **Callout:** "Three straight hits, and now a new pitcher. Once the pitcher changes, a rally like this carries almost nothing to the next batter." (Or the opposite, if the data says so.)
- **Risks the adversary should hit hardest:**
  - Managers change pitchers for reasons the residual does not see. The fresh pitcher is a chosen matchup.
  - Air, park and umpire survive the change and mimic momentum. Is the other-team control enough?
  - The new pitcher often inherits runners and pitches from the stretch to the heart of the order.
  - A null on momentum is the expected result (clutch and streaks carried nothing). Make sure the test could have found a third.

## C20: The lineup slot as a price   (from: FIN-14, ECO-18, COG-25)
- **Claim:** When a manager moves a hitter up the order, or shrinks his role, without the results to explain it, the club knows something, and the hitter's next month follows the move.
- **Metric:** `$WARDATA/events/<year>.parquet` 1998–2025: starting slot per game from `lp` at each batter's first plate appearance, and a played-or-sat flag. Price = expected plate appearances for the slot. Signal = the change in his 15-game mean price against the previous 30 games, after removing what his own rolling residual explains and after subtracting the mean slot change of the other regulars (which absorbs a team-mate's injury). The role version adds his share of same-hand starts and substitutions.
- **Best alternative to beat:** A projection from his own record (the Marcel method), and his own baseline. Lineup order was dead as value in the earlier study; this tests it as information.
- **Primary test:** Next-30-game residual, top fifth minus bottom fifth of the signal. Pass: at least 8 points, hitter-bootstrap interval excluding zero. Fit on 1998–2019, check on 2021–2025. Two variants (slot only; slot plus role).
- **Judge:** 2026. Starting slots are rebuilt from the batting sequence in `at_bat`, `batter`, `inning` and `top`. Fresh.
- **Callout:** "He has moved from seventh to third in three weeks without the numbers to explain it. When managers do that, the hitter usually out-hits his line afterwards."
- **Risks the adversary should hit hardest:**
  - Managers move hitters on results, and results revert. Residualising on rolling results must be done with earlier days only.
  - Opposing starter's hand drives the slot. A run of lefties moves a platoon bat up with no information in it.
  - Returning from injury moves a man up the order as he gets healthy. That is real but not secret.
  - The pass mark of 8 points from a managerial hunch is large. A 3-point truth would still be interesting; decide in advance what counts.

## C21: Late tonight: the third-time penalty, read from the bat   (from: SPA-25, SIG-12, PHY-07, OSP-07, NAR-18, PHY-23, BOD-30)
- **Claim:** Hitters start a game late on a pitcher and catch up, and the hitters who close their timing gap are the ones who produce the third-time-through penalty.
- **Metric:** `$PITCH/2024..2025.parquet` on every swing, fouls included: `attack_direction` and `intercept_ball_minus_batter_pos_y_inches`, each against that hitter's own norm for the pitch group, speed and location. Divided by plate speed, contact depth becomes milliseconds early or late. Per batter-pitcher-game: timing error in trip 1, and its change by trips 2 and 3. Per pitcher: the timing error he causes per mph of speed change.
- **Best alternative to beat:** Times through the order as a flat league step (T7), and results so far against this pitcher today. For the pitcher trait: his fastball-changeup speed gap.
- **Primary test:** Kill first: a hitter's mean timing error in trip 1 must correlate with trip 2 above 0.05 against a shuffled-games null. Then third-trip residual for hitters who were late and closed the gap against hitters who stayed late. Pass: at least 15 points between the groups, game-bootstrap interval excluding zero, and the timing term absorbs at least a quarter of the third-trip coefficient. Developed on 2024, judged on 2025. Two variants (bat direction; contact depth).
- **Judge:** Fallback, and a thin one: bat-path columns begin in mid-2023, so there is one full development season (2024) and one judging season (2025). None of these columns is in the 2026 file.
- **Callout:** "First time up he was late on the fastball by about a foot. He has closed half of that. Hitters who catch up like this are the ones who hurt a starter the third time through."
- **Risks the adversary should hit hardest:**
  - Whiffs carry no contact point, so the worst-timed swings are missing. The readout is selected on making contact.
  - Is the readout valid at all? Contact depth also moves with pitch location and intent (going the other way).
  - One development season means almost no room to learn before judging.
  - Hitters who "closed the gap" are hitters who made better contact, which is close to the outcome itself.

## C22: Height tailoring   (from: SPA-13)
- **Claim:** Some pitchers re-aim for each hitter's strike zone and some throw to the same spot whoever is up, and the ones who do not re-aim pay for it against very tall and very short hitters.
- **Metric:** `$LAB/unified_2023..2025` `pz`, `sz_top`, `sz_bot`, `ptype`, `balls`, `strikes`, `pitcher`, `batter`. Per pitcher and pitch group: the slope of pitch height on the hitter's season-mean zone midpoint (not the per-pitch estimate, which is noisy and drags the slope toward zero), with count as a control. A slope of 1 is full tailoring; 0 is none.
- **Best alternative to beat:** Location+ and zone rate, which score each pitch against the zone but do not isolate this habit. In the model: the pitcher's overall residual and his walk rate.
- **Primary test:** Gate: odd-game against even-game reliability of the slope of at least 0.4. Then the interaction: against hitters in the tallest and shortest fifths, low-slope pitchers minus high-slope pitchers on residual. Pass: at least 8 points, pitcher-bootstrap interval excluding zero. Fitted on 2023–2024, checked on 2025. One variant.
- **Judge:** 2026. `pz`, `sz_top`, `sz_bot` and `pitch_type` are present. Fresh, and nothing like it was in the first pass.
- **Callout:** "He throws his high fastball to the same spot whoever is up. Against a hitter this short, that spot is a ball."
- **Risks the adversary should hit hardest:**
  - The recorded zone top and bottom are set per hitter by the tracking system and may be coarse or stale. Is there real variation?
  - Hitter height correlates with hitter type (power, chase), so "extreme height" may stand in for something else.
  - If every pitcher has about the same slope, there is no trait. Report the spread first.
  - The catcher sets the target. Is this a pitcher trait or a catcher trait? The 2026 columns cannot tell.

## C23: The half-life table (meta)   (from: FIN-04, SIG-01, MAC-10, OSP-03, FIN-16)
- **Claim:** Every trait has its own time scale, and a table of those scales tells the machine, for each stat, which window a callout may quote and how fast a known effect is fading.
- **Metric:** `$LAB/unified_2023..2025` per player-game departures from his own norm for `speed`, `spin`, whiff rate, chase rate, zone rate, `bat_speed`, `swing_len`, `ls`, `xwoba`, and the plate-appearance residual. For each trait: the variance ratio at 2, 5, 10, 20 and 40 games (variance of k-game sums over k times the one-game variance, with sampling noise removed by shuffles), and the forgetting rate that best predicts the next game. Second table, from `$LAB/retro_pa_residuals.parquet` 1998–2025: the yearly size of about 30 known effects (times through the order, platoon, home, and so on) with a fitted decay.
- **Best alternative to beat:** Stabilisation points (FanGraphs and Baseball Prospectus), which give one sample size per stat and no horizon. Operationally: "last 5 games", "season to date", and one tuned exponentially weighted mean shared by all traits. For the effects table: a constant multi-year average.
- **Primary test:** For each trait, the window the table names forecasts the next 10 games. Pass: it beats both "last 5 games" and "season to date" for at least 70% of traits, and beats the single shared forgetting rate overall, with a player-bootstrap interval. For the effects table: the decay forecast of each effect's next-season size beats the flat average in mean squared error across effects. Table fitted on 2023–2024, checked on 2025. No variants: the grid of horizons is fixed in advance.
- **Judge:** 2026 for the trait table: every listed trait can be built from the 2026 columns. The effects table is only partly fresh, because several of its effects (T3 to T7) were already read on 2026. Judge that half on the effects not yet read, or on 2027.
- **Callout:** Not a callout. It decides the window every other callout uses: "over his last ten starts" for a trait that trends at ten, never for one that snaps back in two.
- **Risks the adversary should hit hardest:**
  - Beating "no carry" and "full carry" is a strawman. The shared tuned forgetting rate is the real rival.
  - If every variance ratio is within noise of 1, nothing trends and season-to-date is always right. That null must be reportable.
  - Injuries and role changes create fake "trends" in physical traits.
  - Projection systems already weight recent data. Is the in-season map new, or a re-derivation?

## C24: The claim compiler, with planted truths (meta)   (from: NAR-24, WRD-30, GT-25, MAC-03, MAC-04)
- **Claim:** A machine that turns sayings and decisions into tests of one fixed shape, each with a predicted direction, a placebo twin and planted effects of known size, will find real effects where the 420-stat tournament found only chance.
- **Metric:** Two grammars over `$WARDATA/events` and `$LAB/retro_pa_residuals.parquet` (1998–2025) and `$LAB/unified_2023..2025`. Grammar one, sayings: "after TRIGGER, SUBJECT does OUTCOME over WINDOW" (triggers such as a leadoff walk, an error, a double play, a caught stealing; outcomes are residuals and runs against expectancy). Grammar two, decisions: a table of mixed choices (state, two actions, payoff, decider) where both options should pay equally, such as the 0-2 waste pitch or the steal attempt. Every batch also carries decoys (the same player's other games) and planted effects of 5, 10 and 20 points added to known rows. The output per claim is a carry rate and a label: Expect, Describe or Myth.
- **Best alternative to beat:** The first pass's tournament (P03) with one batch correction, which produced 9 hits where chance gives 8. And one-off blog studies of single sayings.
- **Primary test:** Three gates, in order. One: the pipeline, run blind, recovers the planted 10-point effects at least 80% of the time and flags decoys no more than 5% of the time. Two: it rediscovers the known live facts (times through the order, the pitcher's platoon split) and rejects the known dead ones (clutch, hot streaks). Three: of the claims that pass on 1998–2019 in a first batch of about 40, at least half keep their sign and half their size on 2021–2025, which is well above the chance rate the decoys measure. The batch list is frozen before running; no variants.
- **Judge:** 2026. Triggers and outcomes come from `event`, runners, `outs_end` and the batting sequence, all present. Sayings the first pass already judged on 2026 (T1 to T4, T7) are used only as gate two and are not counted as discoveries.
- **Callout:** The output is the callout rulebook: "Leadoff walks score more often than leadoff singles: Myth." "After a pickoff throw, the next pitch is a ball more often: Expect, about two points."
- **Risks the adversary should hit hardest:**
  - It is the tournament again. The only defences are the predicted directions and the planted effects. Do they hold up?
  - Trigger definitions have many small choices. Each choice is a hidden variant unless frozen.
  - Survivors may be tiny and true, which is a rulebook, not a new measure. Is that what the owner wants from this slot?
  - The earlier study already probed some sayings (retaliation, error contagion). Those cannot be counted as new.

---

## Why these 24

The first pass said where the room is: inside the game, in behaviour, and in how true a popular fact is. So the list leans there. Seven candidates are natural experiments on how people in the game react to results and reputations (C04, C05, C07, C08, C09, C19, C20). They are the most likely to be new, and they run on plain columns that the locked 2026 season can judge. Five extend the two facts that are known to be real, the third-time penalty and the pitcher's platoon split, by asking for their mechanism or for a forecast before the sample exists (C06, C07, C14, C18, C21). Four are live reads of a pitcher or hitter tonight, chosen to use signals the first pass never judged: location, bat speed, load inside one inning (C02, C03, C15), with one honest head-to-head against what already passed (C01). Four are the boldest physical ideas, kept even though only 2025 can judge them, because they are the ones a fan would repeat: tonight's air read from the pitches, the zone as a box, the catcher's legs, timing read from the bat (C12, C13, C16, C21). C10, C11, C17 and C22 each open a question every public table assumes away. The two meta candidates are there because they make everything else cheaper: one sets the window every callout may quote, and the other is a generator that has to prove it can find a planted effect before its discoveries count. Fifteen of the 24 are fresh on 2026 with the columns we have. Four cannot be judged on 2026 at all, and the list says so.

## Strong ideas left out and why

- **The long sit** (four cards, one scored 4 of 5). The value-discovery study already tested it and found clean nulls (X12). A 28-season re-run would firm up a Describe label, and C24's grammar can do that as one of its claims.
- **The spy on second** (three cards). A clean-looking natural experiment around electronic pitch calling, but the earlier study refuted sign relay at probe level (X25), and the 2022 and 2023 rule changes land in the same years.
- **The rarity dividend.** A pitch is worth more when its shape is rare in this batter's recent diet. A good idea and the closest cut. It lost its slot to C17, which asks the same familiarity question with a sharper placebo. It should be the first substitute.
- **The lineup's plan.** A whole lineup deviating together on first-pitch swings. A plan probably exists; a 10-point payoff probably does not. First substitute for C07.
- **Body pitch count, mechanics drift and the multi-channel alarm.** These are composites of physical channels on top of speed today. That is the shape that failed its 2026 test (T10c), and they need release columns the 2026 file lacks.
- **The two-throw game and the stall tell.** A new-rules question with a pre-2023 placebo. But step-offs are not coded, the league rise after two throws is probably already public, the earlier study found deterrence worth little, and the 2026 columns carry no pickoff throws.
- **Risk-shifting when behind.** Hitters swinging harder when trailing late is likely real as behaviour. The personal trait and the value claim sit in the clutch family, which carried nothing, and the earlier study already found bat speed moves with the score.
- **Bullpen resources.** A win probability that knows who is rested. The earlier study found no measurable team cost of bullpen hangover (X3), and the availability rule leaks unless built with great care.
- **Fundamentals lead price, and season change points.** Near-copies of a proposal the first pass already froze for 2027 (P05, K2). They are not fresh, and they are already in the queue.
- **Fielding, positioning and manager-value ideas** (about 25 cards). This is the value-discovery study's ground. Its findings there were mostly bounded or dead, and the held hit locations are coarse.
