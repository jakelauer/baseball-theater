# Ideation: narrative truth and fan-facing callouts (NAR)

Lens: which things broadcasters and fans say are actually true, and how to tell a fan, in the moment, whether what they are watching is skill, situation or luck.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How to read this file

Short names for the files:

- `$EV` is `$WARDATA/events/<year>.parquet` (Retrosheet plays, 1998–2025, with run expectancy `re_pre`, run value `dre`, win value `dwe`, leverage `li`).
- `$PLAYS` is `$WARDATA/retrosheet/<year>plays.zip` (the raw plays, with the pitch sequence string `pitches`).
- `$RES` is `$LAB/retro_pa_residuals.parquet` (5 million plate appearances with `r_tough`, the result minus what the batter, pitcher, hands and park predicted).
- `$UNI` is `$LAB/unified_<year>.parquet` (pitch level, 35 columns, 2023–2025).
- `$PITCH` is the full Statcast file (119 columns, 2023–2025).

Terms, defined once:

- **wOBA** is one number for a plate appearance's batting value. A **point** is 0.001 of it.
- **Residual** means the result minus the fair expectation for that batter against that pitcher. Every test below is on residuals (`r_tough`), so "good hitters hit well" can never pass as a finding.
- **Carry** is the share of a fact's face value that shows up again in data it was not built on.
- **Trust label** is the word a callout is allowed to use: **Expect** (it carries, with a size), **Lean** (it carries weakly), **Describe** (true as history, predicts nothing), **Myth** (the opposite of the claim is closer to true).
- **Gap** is the difference in residual wOBA between the top and bottom tenth of a measure, from `harness.decile_gap`, with a bootstrap interval over game days.

One honest limit, checked against the schemas. The 2026 judge file holds only the 35 unified columns. Ideas that need release point, arm angle, contact depth or win expectancy from `$PITCH` cannot be judged on 2026 as it stands. Those say so under Feasibility. They would need either a held-out 2025 (develop on 2023–2024) or the 2027 season.

Every idea is developed on 2025 and earlier. 2026 is opened only at the judging step, after pre-registration. Unless stated, the idea is fresh on 2026. Where it leans on a first-pass test (T1 to T17 in `poc/analytics/LEDGER.md`), it says so.

## NAR-01: Rally anatomy (skill, sequence or luck)
- **Idea:** Split every scoring half-inning into three parts: contact the batters earned, the order the events happened to fall in, and balls that found grass. Then tell the fan which part made the runs.
- **Why it might be true:** Runs in an inning come from quality of contact, from bunching, and from where the ball landed. Only the first should say anything about the next inning.
- **Compute:** From `$UNI` take each plate appearance's `woba` and `xwoba` (expected value from exit speed `ls` and angle `la`; walks and strikeouts keep their actual value). For a half-inning (`game_pk`, `inning`, `bat_home`): **earned** = runs expected if every plate appearance were worth its `xwoba`, in the order it happened (run it through the 24 base-out states from `$EV` `re_pre`). **Sequence** = earned runs minus the average over 200 seeded shuffles of the same plate appearances. **Luck** = actual runs (sum of `dre` plus starting expectancy) minus the in-order `xwoba` runs.
- **Beats what:** Savant's expected batting average and expected wOBA per batted ball `[memory]`, which grade one ball and never the inning or the ordering.
- **Test:** Same pitcher, next inning he pitches. The earned part of the runs he just allowed should predict his next-inning `r_tough`; the sequence and luck parts should not. Develop 2023–2025, judge 2026. Pass: earned-part gap at least 10 points with an interval above zero, and both other parts within 5 points of zero.
- **Kill if:** The luck part predicts as well as the earned part, or nothing predicts (then the split is only a description, and gets a Describe label).
- **Novelty (1–5):** 4. Team-season sequencing luck exists (BaseRuns, cluster luck `[memory]`). A live three-way split of one inning, tested for carry, I have not seen `[memory]`.
- **Feasibility (1–5):** 4. All columns are in `$UNI` and present for 2026.
- **Callout?:** Yes. "Four runs this inning. One was earned by hard contact. Two came from the hits bunching together. One was a blooper. Expect him to be about normal next inning."

## NAR-02: The long sit (a sharper shutdown inning)
- **Idea:** The "shutdown inning after your team scores" is really a question about how long the pitcher sat. Measure the sit in opponent-pitches thrown, and test whether a long sit costs him, with a dose-response curve.
- **Why it might be true:** A pitcher cools down on the bench. A big inning by his own team means twenty or thirty minutes sitting. Scoring and sitting are tangled together; the sit is the physical cause.
- **Compute:** `$UNI`: for each starter and each inning after the first, count pitches thrown in his own team's preceding half (rows with the other `bat_home`, same `game_pk`, previous half). Outcomes in his next half: `speed` of his first five fastballs minus his game average so far; zone rate from `px`, `pz`, `sz_top`, `sz_bot`; `r_tough`-style residual of the first three batters. Control for inning, pitch count and times through the order. Separate control: runs his team scored in that half, with pitches held fixed.
- **Beats what:** The broadcast "shutdown inning" rate (did he allow a run right after his team scored), which has no baseline. Prior public work found little `[memory]`, but used runs scored, not sit length.
- **Test:** Develop 2023–2025, judge 2026. Pass: first-three-batter residual rises with sit length, top versus bottom fifth of sit at least 8 points, interval above zero, and the effect of runs scored is near zero once sit is in.
- **Kill if:** No slope with sit length, or the effect is the same in the fourth batter onward (then it is not a cool-down).
- **Novelty (1–5):** 3. The claim is old; sit length in pitches as the dose, with speed and command as the mechanism check, is the new part.
- **Feasibility (1–5):** 5. Present for 2026.
- **Callout?:** Yes. "He sat through a 34-pitch inning. Pitchers after a sit that long give up about X points more to the first three batters, then return to normal."

## NAR-03: The leadoff walk as a symptom
- **Idea:** "The leadoff walk always scores" is false as stated (a leadoff walk and a leadoff single put the same man on first). The sharper claim: a walk tells you the pitcher is off, so the batters after it do better than after a single. Test that, by kind of walk.
- **Why it might be true:** A single can come off a good pitch. A four-pitch walk cannot.
- **Compute:** `$EV`: half-innings whose first plate appearance ends with a runner on first and no out, by `walk`, `single`, `hbp`, `roe`. Outcome: mean `r_tough` (join `$RES` on `gid`, `batter`, `pitcher`, order) of the next three batters, and runs in the rest of the inning minus `re_pre` after the first batter. Split walks by pitch count from `$PLAYS` `pitches` (four pitches, five or six, seven or more). For 2023–2025 add the walk's miss distance from the zone edge from `$UNI`.
- **Beats what:** The run expectancy table (24 base-out states), which says all runners on first with nobody out are equal `[memory]`.
- **Test:** Develop 1998–2025, judge 2026. Pass: next-three-batter residual after a four-pitch leadoff walk beats after a leadoff single by at least 6 points, interval above zero.
- **Kill if:** The difference is under 3 points with a tight interval. Then the label is Myth: "a leadoff walk scores exactly as often as a leadoff single."
- **Novelty (1–5):** 3. The equal-scoring fact is well known `[memory]`. Reading the walk as a symptom, graded by how it happened, is less so.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Leadoff walk on four pitches. The runner scores no more often than after a single, about 38 percent. But the next three hitters gain X points, because the walk says he has lost the zone."

## NAR-04: The unforced walk
- **Idea:** Weight each walk by how little reason there was to give it. A walk to a weak hitter with a base open is strategy or nothing; a walk to the number nine hitter with nobody on is a red flag. Use only unforced walks as today's warning sign.
- **Why it might be true:** The first pass found strikeouts carry and hits do not (T12). Walks sit in between, because some are chosen. Removing the chosen ones should sharpen them.
- **Compute:** `$EV`: for each walk, **threat** = batter's prior-season isolated power percentile (from `player_season.parquet`); **reason** = first base open with a runner in scoring position, or next batter much weaker. Unforced score = (1 − threat) × (no reason). In-game feature: unforced walks so far minus expected, through 12 batters. Outcome: rest-of-outing `r_tough`, as in T12.
- **Beats what:** Raw walks so far, and T12's strikeouts so far.
- **Test:** Develop 1998–2025, judge on the 2026 feed. Pass: unforced walks add at least 5 points of gap on top of strikeouts-so-far, and beat raw walks. This sits close to T12, so 2026 is only partly fresh; the strikeout part has been seen there.
- **Kill if:** Raw walks do as well, or walks add nothing after strikeouts.
- **Novelty (1–5):** 4. I know of no public measure that grades a walk by who received it `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is his second walk to a bottom-of-the-order hitter with nobody on. Those are the walks that mean something."

## NAR-05: The two-out letdown
- **Idea:** Test "two-out rallies" as a pitcher behaviour: with two out and nobody on, do pitchers throw more hittable pitches, and does the next batter gain?
- **Why it might be true:** The run cost of a baserunner is lowest with two out and none on, so pitchers may ease off, on purpose or not.
- **Compute:** `$UNI`: for bases empty, compare by outs the heart-of-zone rate (middle third both ways from `px`, `pz`, `sz_top`, `sz_bot`), fastball share (`grp`), and `speed` against the pitcher's own game average. `$RES`: `r_tough` by `outs_pre` with `any_on` false. Per pitcher: his two-out-empty residual minus his other-empty residual, split-half over odd and even games.
- **Beats what:** The league table of wOBA by outs, which mixes in who bats when.
- **Test:** Develop to 2025, judge 2026. League: two-out-empty residual at least 4 points above zero-out-empty, interval above zero. Personal: split-half correlation at least 0.15 over pitchers with 300 such plate appearances.
- **Kill if:** League gap inside plus or minus 2 points. Personal trait almost surely dies like the clutch split (T3); report it once and close it.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, if the league part passes. "Two out, nobody on. Pitchers throw X percent more pitches over the heart here, and hitters cash in by Y points."

## NAR-06: Pressing (what "he's due" does to a hitter)
- **Idea:** "He's due" is dead as a forecast (T2, T14). But does a run of bad luck change the hitter? Measure whether hitters chase more after hard-hit outs.
- **Why it might be true:** A hitter who squares up three balls for three outs may expand his zone to force a result. That would be a real, caused slump following an unlucky one.
- **Compute:** `$UNI`: **luck debt** = sum of (`xwoba` − `woba`) over the batter's last 15 batted balls before today (use `harness.window_before_day`). **Chase** = swing rate on pitches more than 3 inches outside the zone, today, minus his prior-days rate. Also first-pitch swing rate. Outcome two: today's `r_tough`.
- **Beats what:** Savant's xwOBA-minus-wOBA "unlucky" leaderboards `[memory]`, which describe the debt and say nothing about behaviour.
- **Test:** Develop 2023–2025, judge 2026. Pass: top-tenth luck debt raises chase by at least 1 percentage point over the bottom tenth, within batter, interval above zero. Second mark: the outcome residual is negative, not positive (pressing, not due).
- **Kill if:** Chase does not move. Then the label on "he's due" stays Describe and "pressing" joins it.
- **Novelty (1–5):** 4. Luck as a cause of a behaviour change is not something I have seen measured `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has hit into hard outs all week. He is not due. Hitters in this spot swing at X percent more bad pitches."

## NAR-07: Ace against ace (the longer leash)
- **Idea:** "Runs will be at a premium" when two aces meet. Test whether an ace does anything different when the other starter is also an ace, and whether the true cause is the manager leaving him in longer.
- **Why it might be true:** The opposing starter never pitches to him. But a low-scoring close game changes the hook, and a longer leash means more third-time-through batters.
- **Compute:** `$EV` and `$RES`: starter quality = prior-365-day mean `r_tough` against, shrunk. Flag games where both starters are in the top fifth. Outcomes for each starter: mean `r_tough` by time through the order (`look`); batters faced; residual of the last three batters before removal. Compare with his starts against bottom-three-fifths starters.
- **Beats what:** The plain rule that each starter performs to his own projection whatever the other does.
- **Test:** Develop 1998–2025, judge 2026. Pass for the leash: ace starters face at least 1.0 more batters in ace games, score held fixed. Pass for the claim: residual through 18 batters differs by 5 points or more.
- **Kill if:** Both under their marks. Then "ace versus ace" is Describe: the low score is two good pitchers, nothing extra.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Aces in a duel are no better than usual. They are left in about one batter longer, and that batter hits X points better."

## NAR-08: The adrenaline dial
- **Idea:** Measure how much speed each pitcher adds when the moment is big ("he reached back"), whether adding it is a repeatable habit, and whether it pays or costs command.
- **Why it might be true:** Pitchers hold something back over a long outing. Leverage (how much the moment matters) is when they spend it. Closers in a four-run game are said to "lack adrenaline".
- **Compute:** `$PITCH`: per fastball, `release_speed` minus that pitcher's rolling mean for the same game. Moment size from `delta_home_win_exp` spread by base-out-inning-score state, or join `li` from `$EV`. **Reach** = slope of speed on leverage, per pitcher-season. Cuts: save chance against non-save for relievers (inning 9, lead 1–3 against lead 4+); first inning of a career debut against later first innings. Outcome: per-pitch `delta_run_exp` and zone rate when reaching.
- **Beats what:** Season average fastball speed, and the first pass's speed-today measure (T10), which ignores when the speed arrives.
- **Test:** Develop 2023–2024, check 2025, judge 2026 using `speed` in `$UNI` (leverage rebuilt from score, inning, outs). Pass: split-half reliability of Reach at least 0.3; and high-Reach pitchers' high-leverage residual beats low-Reach by 8 points.
- **Kill if:** Reliability under 0.15, or reaching back raises speed and nothing else.
- **Novelty (1–5):** 3. Speed by leverage has been looked at `[memory]`; a per-pitcher reach trait tested for payoff, and the debut cut, less so.
- **Feasibility (1–5):** 4. 2026 lacks win expectancy and base runners in the unified file; needs leverage rebuilt from the feed.
- **Callout?:** Yes. "That was 98.4, his hardest pitch tonight, with the tying run on third. He adds about 1.3 miles an hour in big spots, among the most in the league."

## NAR-09: The book-on-him clock
- **Idea:** "The league will adjust to him." Measure a new player's edge as a function of how much the league has seen him: total exposure, and exposure to this one team.
- **Why it might be true:** Scouting reports need samples. A new pitcher's edge should decay with pitches seen by opponents, faster than batter-by-batter familiarity explains.
- **Compute:** `$RES` joined to `$EV` for `pitteam`/`batteam`: for each pitcher from his debut, cumulative career batters faced, and number of prior games against today's opposing team. Regress `r_tough` on log of each, within pitcher (subtract his career mean, shrunk), holding age and `look`. Mirror for batters: residual by career plate appearances and by prior series against this team.
- **Beats what:** Batter-versus-pitcher history (dead, T1) and the plain rookie ageing curve.
- **Test:** Develop 1998–2025, judge on 2026 debuts and second-year players. Pass: first-meeting-with-a-team residual at least 6 points better for the pitcher than his fourth-plus meeting, within pitcher, interval above zero.
- **Kill if:** Flat, or explained by ageing alone.
- **Novelty (1–5):** 4. Familiarity is usually studied batter by batter `[memory]`. Team-level exposure as the clock is different, and it has far more data per unit.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "This is the first time this lineup has seen him. New pitchers hold a X point edge the first time through a team, and it is gone by the third series."

## NAR-10: The settled-in meter
- **Idea:** Give "he's settling in" a number: how tightly today's pitches land around his own usual spot for that pitch type and count, tracked pitch by pitch.
- **Why it might be true:** Early wildness that shrinks is what announcers see. If command today is a state, like strikeouts today (T12), scatter should carry to the rest of the outing.
- **Compute:** `$UNI`: for each pitcher, pitch group `grp`, batter side `stand` and count class, the prior-days median target (`px`, `pz`). **Scatter** = median distance from that target over a rolling 15 pitches. **Settled** = scatter in pitches 16–30 minus scatter in pitches 1–15. Outcome: `r_tough`-style residual from batter 10 onward.
- **Beats what:** Strikeouts so far (T12) and first-pitch-strike rate so far.
- **Test:** Develop 2023–2025, judge 2026. Pass: scatter adds at least 5 points of gap beyond strikeouts-so-far; and "settled" (shrinking scatter) beats level scatter alone. Related to ledger idea A3 (release consistency), but this uses location, which 2026 has.
- **Kill if:** Scatter adds nothing after strikeouts, or shrinkage is only regression to his mean.
- **Novelty (1–5):** 3. Command measures exist (Location+ `[memory]`). A within-game trend tested for carry is the new part.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He missed his spots by 11 inches in the first. He is down to 7. Pitchers who tighten like that are worth X points the rest of the way."

## NAR-11: "He owns this guy", counted in pitches
- **Idea:** Batter-against-pitcher results carry 2 percent (T1). Retest ownership on what happens pitch by pitch in the pair: swings and misses, chases and takes, which give four to five times the sample and less luck.
- **Why it might be true:** If a hitter truly cannot pick up one pitcher's slider, it shows first in whiffs, not in hits.
- **Compute:** `$UNI` 2023–2025: for each pair before today, sum per pitch (whiff − expected whiff) and (chase − expected chase), where expected comes from the batter's rate times the pitcher's rate against the league (odds-ratio). Shrink by pitches seen. Outcome: today's plate appearance residual and today's whiff rate.
- **Beats what:** Raw head-to-head batting line (the graphic every broadcast shows).
- **Test:** Develop 2023–2025, judge 2026. Pass: carry at least 10 percent, five times T1's, and a gap of 8 points with an interval above zero for pairs with 60 or more prior pitches. Near T1 and T9; say so in the pre-registration and count it as their third variant.
- **Kill if:** Carry under 5 percent. Then ownership is Describe at every grain, and the head-to-head graphic gets that label for good.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Three seasons limits pairs.
- **Callout?:** Yes. "He is 2 for 19 against him, which means little. But he has swung through 41 percent of his sliders, and that part does carry, a bit."

## NAR-12: Swinging for the walk-off
- **Idea:** With the game on the line, do hitters swing harder and longer than their own normal, who does it most, and does it help?
- **Why it might be true:** "Trying to do too much" is a broadcast staple. Bat tracking can finally see effort.
- **Compute:** `$UNI`: `bat_speed` and `swing_len` on each swing minus the batter's prior-days mean for the same count class. Flag walk-off chances (bottom of the ninth or later, tying or winning run on base or at bat; rebuild from `inning`, `bat_home` and scores via `$PITCH` `bat_score_diff`). Outcome: whiff rate, `xwoba` on contact, and plate appearance residual, by how much extra effort.
- **Beats what:** Clutch splits (dead, T3), which see results only.
- **Test:** Develop 2023 (second half)–2025, judge 2026. Pass for the behaviour: mean extra bat speed in walk-off chances at least 0.3 miles an hour, interval above zero. Pass for the claim: extra-effort swings have a whiff rate at least 2 percentage points higher at the same pitch location.
- **Kill if:** No extra effort. Then "trying to do too much" is Myth.
- **Novelty (1–5):** 5. Effort by game state from bat tracking; I know of no public version `[memory]`.
- **Feasibility (1–5):** 4. Bat speed is in the 2026 file; score state needs the feed.
- **Callout?:** Yes. "That swing was 3 miles an hour over his normal. With the game on the line hitters do swing harder, and they miss X percent more often for it."

## NAR-13: Is the rally the pitcher or the lineup? (the new-arm experiment)
- **Idea:** When men keep reaching, fans call it momentum. Use pitching changes as a natural experiment: if the rally premium vanishes when a fresh pitcher enters, it was the old pitcher; if it stays, it belongs to the lineup.
- **Why it might be true:** "Hitting is contagious" and "he's lost it" predict different things at the moment of a change.
- **Compute:** `$EV` with `$RES`: within a half-inning, **streak** = consecutive batters reached before this one. Residual of the next batter by streak length (0, 1, 2, 3+), split by whether `pitcher` changed just before him. Baseline for a new reliever: his own normal residual when entering with men on.
- **Beats what:** The first pass's unresolved "lineup's day" lead (L2), and run expectancy, which assumes no memory.
- **Test:** Develop 1998–2025, judge 2026. Pass: after 3 or more straight reaches, same-pitcher next-batter residual at least 8 points above zero; after a change, the lineup share is the fraction that remains. Pre-register both numbers.
- **Kill if:** No premium even with the same pitcher (then rallies are pure sequence, and NAR-01 owns them).
- **Novelty (1–5):** 5. Splitting momentum between the two sides with the pitching change as the lever is new to me `[memory]`.
- **Feasibility (1–5):** 5. Caution: managers change pitchers for a reason (matchups), which `r_tough` mostly absorbs; check with changes forced by pitch-count habits.
- **Callout?:** Yes. "Three straight hits. History says about four fifths of that is the pitcher and one fifth the lineup, so the new arm resets most of it."

## NAR-14: After the error
- **Idea:** "He has to pick up his fielder." Test whether pitchers do worse after an error behind them than after a hit that left the same runners and outs.
- **Why it might be true:** Frustration, extra pitches, and pitching from the stretch when he should be in the dugout.
- **Compute:** `$EV`: plays with any of `e1`–`e9` or `roe` set that extend the inning or add a runner. Match each to hits leaving the same `outs_post` and runner state. Outcome: next two batters' `r_tough` (from `$RES`), and runs in the rest of the inning minus expectancy. Per pitcher: his after-error gap, split-half.
- **Beats what:** Unearned runs, the only public number that connects errors to a pitcher, which assigns him zero blame.
- **Test:** Develop 1998–2025, judge 2026. Pass: after-error residual at least 5 points above after-matched-hit, interval above zero.
- **Kill if:** Gap inside plus or minus 2 points. Then say so: pitchers are the same after an error.
- **Novelty (1–5):** 3. Asked before in passing `[memory]`; the matched-hit control makes it clean.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Error behind him. Pitchers allow X points more to the next two hitters than after a clean single in the same spot."

## NAR-15: Pitching to the score, by the pitch
- **Idea:** "He's just pitching to the score" is an excuse for runs allowed with a big lead. Measure whether pitchers really change what they throw with a lead, who changes most, and whether the changers' lines mislead.
- **Why it might be true:** With a five-run lead a walk costs more than a solo home run, so throwing strikes is correct. Older studies on run totals found no such skill `[memory]`; pitch data can see the behaviour itself.
- **Compute:** `$PITCH`: per pitcher, slope of zone rate and fastball share on `fld_score` − `bat_score` (capped at ±6), within count. **Adapter score** = that slope. Outcome: residual wOBA and home runs allowed by lead, for high and low adapters; and whether an adapter's big-lead runs predict his next start less than his close-game runs.
- **Beats what:** Earned run average and FIP (fielding-independent pitching), which treat all runs alike.
- **Test:** Develop 2023–2024, check 2025. Pass: adapter score split-half at least 0.3; high adapters allow more damage with big leads (5+ points) and that damage carries less. 2026 needs score state from the feed.
- **Kill if:** No one changes, or the change does not alter results.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Up six, he has thrown 71 percent strikes, 9 above his norm. He really is pitching to the score, and runs here say little about his next start."

## NAR-16: The grind dividend
- **Idea:** "That ten-pitch at-bat will pay off." Test three payoffs of a long plate appearance: for the same batter later, for the teammates right behind him, and against the pitcher's remaining outing.
- **Why it might be true:** The batter saw the whole arsenal, the on-deck hitters watched it, and the pitcher spent pitches.
- **Compute:** `$UNI`: plate appearances of 8 or more pitches (`pitch_n` max). Matched controls: same pitcher, same inning band, plate appearances of 3–5 pitches with the same result class. Outcomes: (a) that batter's next plate appearance residual against the same pitcher; (b) next two batters' residual; (c) pitcher's rest-of-outing residual with total pitch count held fixed. Retrosheet `$PLAYS` `pitches` length extends this to 1998.
- **Beats what:** Pitch count alone (the common explanation), and pitches per plate appearance as a hitter stat.
- **Test:** Develop to 2025, judge 2026. Pass: any one payoff at least 6 points with pitch count controlled, interval above zero, after correcting for three tests.
- **Kill if:** All three inside plus or minus 3 points once pitch count is in.
- **Novelty (1–5):** 3. The claim is tested now and then `[memory]`; the three-way split with pitch count removed is sharper.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Eleven pitches for an out. The payoff is real but small: the next two hitters gain about X points, and it is the information, not the pitch count."

## NAR-17: Seeing it well today
- **Idea:** Grade a hitter's swing and take choices today, pitch by pitch, against his own norm, and test whether a good-eye day carries to his later plate appearances the way a pitcher's strikeouts do.
- **Why it might be true:** Results streaks are dead (T2). But decisions are many per game and less noisy, and picking up a given pitcher's release could be a state for the day.
- **Compute:** `$UNI`: league value of swinging against taking by location and count (fit on prior seasons from `dre`). Decision score for each pitch = value of what he did minus value of the other choice. **Eye today** = mean decision score over his first two plate appearances minus his prior-days mean. Outcome: residual in plate appearances three onward, split by same pitcher or a reliever.
- **Beats what:** "He's 2 for 2 today" (dead), and season chase rate.
- **Test:** Develop 2023–2025, judge 2026. Pass: top-against-bottom-fifth gap at least 6 points for later plate appearances against the same pitcher, interval above zero; smaller against relievers (which would show it is about reading that pitcher).
- **Kill if:** Under 3 points. Then a hitter has no "seeing it well" day that we can see.
- **Novelty (1–5):** 4. Swing-decision values exist by season (SEAGER and similar `[memory]`); a within-game state test is new to me.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He has laid off five borderline pitches tonight. That says a little about his next trip against this pitcher, and nothing once the bullpen comes in."

## NAR-18: Late on the heater
- **Idea:** Measure "he's late on the fastball" directly, from where in front of the plate he meets the ball today against his own normal, and test whether pitchers and results follow.
- **Why it might be true:** Timing is a daily state (fatigue, a minor injury, a pitcher with deception). Late contact means opposite-field, weaker contact, and smart pitchers keep throwing fastballs.
- **Compute:** `$PITCH`: `intercept_ball_minus_batter_pos_y_inches` on swings at fastballs, minus the batter's prior-days mean at similar speed and height. Where that column is empty, use spray angle from `hc_x`, `hc_y` on contacted fastballs. **Late today** = that gap over his first two plate appearances. Outcomes: his later-plate-appearance residual against fastballs; and the opponent's fastball share to him afterwards.
- **Beats what:** Savant's season-level intercept point and attack angle `[memory]`.
- **Test:** Develop 2024, check 2025 (the column's coverage must be checked first). Pass: late-today top fifth loses 8 points on later fastballs against the bottom fifth.
- **Kill if:** No carry within the game.
- **Novelty (1–5):** 5. A same-day timing state from contact depth is, as far as I know, unpublished `[memory]`.
- **Feasibility (1–5):** 2. The depth column is not in the 2026 file; spray angle is, as a weaker stand-in. Judge would be 2025 or 2027.
- **Callout?:** Yes. "He has met three fastballs four inches deeper than usual tonight. He is late, and they will keep coming."

## NAR-19: Mistake, or tip your cap
- **Idea:** For every hit, say whether the pitcher made a mistake or the hitter beat a good pitch, and test that only the mistakes say anything about the pitcher's rest of the night.
- **Why it might be true:** Hits allowed carry nothing (T12), perhaps because they mix two things: bad pitches (a state) and good hitting (not his fault).
- **Compute:** `$UNI`: fit on prior seasons the league expected damage (`xwoba` on contact times contact chance) by pitch group, location (`px`, `pz` scaled to the zone), count and side. **Pitch grade** = that expectation. A hit on a pitch in the worst fifth of grades is a mistake; in the best fifth, tip your cap. In-game features through 12 batters: mistake pitches thrown (hit or not), and hits on good pitches. Outcome: rest-of-outing residual.
- **Beats what:** Hits allowed so far (dead), strikeouts so far (T12), and Savant's meatball percentage `[memory]`, a season count.
- **Test:** Develop 2023–2025, judge 2026. Pass: mistake pitches thrown add at least 5 points beyond strikeouts-so-far; hits on good pitches add nothing (within 3 points of zero). Close to ledger idea C3 but from the pitcher's side and within a game.
- **Kill if:** Mistakes thrown do not carry either.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Tip your cap: that was a slider on the corner, a hit 8 percent of the time. He has thrown only two real mistakes tonight."

## NAR-20: Does good pitching beat good hitting?
- **Idea:** Test the oldest saying as an interaction: when a top hitter meets a top pitcher, who does better than the standard blend of their numbers predicts?
- **Why it might be true:** The standard blend (the odds-ratio or log5 method `[memory]`) assumes skills simply combine. Elite stuff may take away the things elite hitters feed on, or the reverse.
- **Compute:** `$RES`: prior-365-day quality deciles for batter and pitcher (shrunk mean wOBA, earlier days only via `harness.prior_cum`). Mean `r_registered` and `r_tough` in the 10 × 10 grid; the test is the corner cells against the grid's additive fit. Repeat for strikeout rate with `k`.
- **Beats what:** The odds-ratio matchup method.
- **Test:** Develop 1998–2025, judge 2026. Pass: top-against-top cell departs from the blend by at least 5 points, same sign in at least 20 of 28 seasons.
- **Kill if:** Departure under 2 points. Then the label is Describe: "neither wins; they meet in the middle."
- **Novelty (1–5):** 2. Studied before with mixed answers `[memory]`; a clean residual version with a 2026 judge is still worth one run.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Best hitter, best pitcher. Over 28 seasons, the pitcher wins this kind of meeting by X points more than the numbers say."

## NAR-21: Honest no-hit odds
- **Idea:** When a no-hitter is alive, give a calibrated chance that he finishes it, built from his strikeouts, pitch count and the lineup left, not from the fact that he has allowed no hits.
- **Why it might be true:** Hits allowed so far carry nothing; strikeouts do (T12). So two no-hit bids through six are very different bets, and the booth treats them alike.
- **Compute:** `$EV`: every start hitless through 5, 6, 7 and 8 innings since 1998. Chance of finishing = product over remaining batters of (1 − hit chance), where hit chance comes from the batter-pitcher baseline, shifted by strikeouts-so-far against his norm, `look`, and a removal hazard by pitch count (pitch counts from `$PLAYS` `pitches`). Fit the shifts by logistic regression written by hand.
- **Beats what:** The plain base rate ("X percent of bids through six get finished") and the league hit rate applied to remaining outs.
- **Test:** Develop 1998–2025; judge on all 2026 bids through five. Pass: lower Brier score (mean squared error of a probability) than both alternatives, and a calibration slope between 0.8 and 1.2. Few events, so report the interval honestly.
- **Kill if:** No better than the base rate. Then the callout uses the base rate and says so.
- **Novelty (1–5):** 3. Live win probability exists everywhere; a calibrated no-hit chance that uses today's state I have not seen published `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "No-hitter through six. The usual chance from here is about 1 in 20. Tonight it is nearer 1 in 9: eleven strikeouts, 78 pitches."

## NAR-22: The revenge game
- **Idea:** Test "he always hits against his old team", once, properly, and give it its label.
- **Why it might be true:** Motive, and inside knowledge of his old pitchers. Against: his old team knows him just as well.
- **Compute:** `$EV`: for each batter and pitcher, the team he played for in the prior season or earlier in the same season (`batteam`, `pitteam` history). Flag plate appearances against that team within 365 days of leaving. Outcome: `r_tough`. Split by how he left where it can be told (mid-season change against winter change).
- **Beats what:** The raw "career against former team" line.
- **Test:** Develop 1998–2025, judge 2026. Pass: 5 points or more, interval above zero. I expect it to fail.
- **Kill if:** Inside plus or minus 3 points: label Describe, and the callout engine never words it as a reason.
- **Novelty (1–5):** 2.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, as a debunk. "First game against his old club. Across 28 seasons that has been worth nothing."

## NAR-23: Take a strike after the four-pitch walk
- **Idea:** Test a piece of dugout wisdom as a decision: after a four-pitch walk, should the next hitter take the first pitch?
- **Why it might be true:** The pitcher has just missed four times, so the next one may miss too. Or he grooves a get-me-over fastball, and taking it wastes the best pitch of the at-bat.
- **Compute:** `$UNI`: first pitches (`balls` 0, `strikes` 0) to the batter right after a four-pitch walk, against all other first pitches by the same pitcher with a runner on first. Zone rate, heart rate, fastball share; `dre` of that pitch for swing and for take; final plate appearance `woba` by swung or took.
- **Beats what:** League first-pitch swing value (ledger idea B2 is the general case; this is one named situation).
- **Test:** Develop 2023–2025, judge 2026. Pass: heart-of-zone rate at least 3 percentage points higher than control, and swinging beats taking by 10 points of final wOBA. Either direction is a finding.
- **Kill if:** The pitch is no different from any other first pitch.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. A few thousand cases a season.
- **Callout?:** Yes. "Four-pitch walk, and the book says take a strike. The book is wrong: this first pitch is over the heart X percent more often."

## NAR-24: The claim compiler (meta)
- **Idea:** Write every broadcast saying in one small grammar, "after TRIGGER, SUBJECT does OUTCOME over WINDOW", and let the machine test all of them the same way each season, with the count of everything tried.
- **Why it might be true:** NAR-02, 03, 05, 13, 14, 16 and 23 are the same test with a different trigger. One engine makes the next hundred claims nearly free, and lets an agent add sayings in plain words.
- **Compute:** Triggers from `$EV` columns: leadoff walk, error, double play (`gdp`), home run (`hr`), strikeout with the bases loaded, runner caught stealing (`cs2`–`csh`), stranded runners at inning end, lead change (`score_v`, `score_h`), long sit. Subjects: same pitcher, same lineup, the other team's next half. Outcomes: mean `r_tough`, runs minus `re_pre`. Windows: next batter, rest of inning, next half-inning. Every cell is run through `harness.decile_gap` or a difference of means with the bootstrap over days, then `harness.bh` over the whole batch.
- **Beats what:** One-off blog studies of single sayings; and the first pass's hand-built seven facts.
- **Test:** Develop 1998–2024; hold out 2025; the survivors (expect few) are pre-registered for 2026. Pass for the engine: survivors' 2025 effects average at least half their development size, and the count of survivors beats the chance count.
- **Kill if:** Survivors match chance, as the 420-stat tournament did. That is itself the product: a table of sayings with Describe and Myth labels.
- **Novelty (1–5):** 4. A grammar-driven truth table for sayings, re-run yearly, is new `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, it feeds all of them. "Home run as a rally killer: tested on 5 million plate appearances. Myth."

## NAR-25: Grade the labels themselves (meta)
- **Idea:** Treat every callout the site shows as a forecast and score it. Each trust label claims a size; at season's end check whether "Expect about 15 points" came in at about 15.
- **Why it might be true:** The first pass misread its own best finding four times. A label is only worth showing if its stated size holds on new games.
- **Compute:** For each claim family, store the frozen expected effect and interval. On the judged season compute the realised gap with the same recipe. **Label calibration** = share of families whose realised effect falls inside the stated 80 percent interval (should be near 80). **Shrink factor** per family = realised over stated, fed back as next year's prior. Label bands: Expect (carry above 25 percent and interval clear of zero), Lean (5–25), Describe (under 5), Myth (opposite sign, clear of zero).
- **Beats what:** Unlabelled facts on every broadcast and site; and the two-word scheme (Expect, Describe) in proposal P04.
- **Test:** Freeze labels for all first-pass facts and all NAR survivors on 2025-and-earlier data. Judge on 2026 for the fresh ones, 2027 for all. Pass: 60–95 percent of families inside their intervals, and no Expect family comes in with the wrong sign.
- **Kill if:** Coverage under 50 percent: the labels are overconfident and the bands must widen before fans see them.
- **Novelty (1–5):** 4. Forecasters score themselves; nobody scores fun facts `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, on a "how we did" page. "Last season we told you 14 things to expect. Twelve came in as stated."

## NAR-26: The unsaid-truth miner (meta)
- **Idea:** Run the claim compiler backwards. Search game states for places where results depart most from the fair baseline and that no saying covers, then have an agent put each survivor into a sentence a broadcaster could say.
- **Why it might be true:** Sayings were invented by people watching a few hundred games. Five million plate appearances may hold regularities nobody named.
- **Compute:** `$RES` joined to `$EV`: build a few hundred binary states from pairs of simple facts (inning band × outs × runners × score band × `look` × previous event × pitcher just entered × batter's previous result today). For each, mean `r_tough` with a bootstrap over days. Rank by size times stability across three eras (1998–2006, 2007–2015, 2016–2024). Keep the top 20 after `harness.bh`; check each against 2025. An agent then writes the sentence and names the nearest existing saying, if any.
- **Beats what:** Proposal P12 (the residual atlas), which maps residuals by player and context; this one maps them by game story and ends in a sentence.
- **Test:** Survivors on 2025 are pre-registered for 2026. Pass: at least 3 states hold at half size or more on 2025 where chance gives fewer than 1.
- **Kill if:** Nothing beyond chance. Then the baseline is already good, and the sayings we have are the whole list.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Under 15 minutes if the states are built as bit columns once.
- **Callout?:** Yes. "Here is one nobody says: the batter after a caught stealing hits X points worse."

## My top 5

1. **NAR-13, the new-arm experiment.** It answers "is momentum real" with a lever nobody has pulled, runs on 5 million plate appearances today, and whichever way it falls gives a sentence fans will repeat.
2. **NAR-24, the claim compiler.** Six of my ideas are one test with different triggers, so building the engine first makes them nearly free and gives the site a truth table for every saying.
3. **NAR-01, rally anatomy.** It is the most direct answer to "skill, situation or luck" in the moment, every column exists for 2026, and nothing public splits a single inning this way.
4. **NAR-19, mistake or tip your cap.** It may explain why hits allowed carry nothing, and it turns every hit into a fair, calibrated sentence about who was at fault.
5. **NAR-21, honest no-hit odds.** The highest-attention moment in a regular-season game currently gets a number with no basis; the first pass already found the ingredient (strikeouts, not hits) that should make ours better.
