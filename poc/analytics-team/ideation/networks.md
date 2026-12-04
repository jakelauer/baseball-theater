# Ideation: networks and social systems (NET)

The lens: a baseball season is a web of relations. Batter and pitcher. Pitcher and catcher. Catcher and umpire. Fielder and fielder. A hitter and the men around him in the order. A player and the clubhouse he joins. Each idea below asks what a player does to, or learns from, the people he is tied to.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Ground rules I checked before writing

- File names: `$WARDATA`, `$PITCH`, `$LAB` as in `COMMON.md`. `$RETRO` means `$WARDATA/retrosheet/<year>plays.zip`. `$EVENTS` means `$WARDATA/events/<year>.parquet`. `$RESID` means `$LAB/retro_pa_residuals.parquet`, whose column `r_tough` is a plate appearance's result minus the tougher baseline from the first pass.
- I read schemas and one sample row from 2025. I ran no analysis. I did not open 2026.
- What is there: `$RETRO` has the nine lineup slots (`l1`–`l9`), all fielders (`f2`–`f9`), the fielding sequence (`fseq`), assists and putouts by position (`a1`–`a9`, `po0`–`po9`), double-play chance and pivot (`dpopp`, `pivot`), hit location (`loc`), pitch string (`pitches`, `nump`) and all umpires (`umphome`, `ump1b` …). `$PITCH` has fielder ids (`fielder_2`–`fielder_9`), `arm_angle`, release, movement and swing columns.
- What is missing: `$PITCH.umpire` is empty. Any umpire idea on Statcast pitches needs a join to `$RETRO` by date, home team and game number (a 30-row team-code table). **No manager or coach ids exist in these files.** Manager ideas use the team-season as a stand-in, or need Retrosheet game logs (a new download, not assumed here).
- What the earlier studies already closed, so I do not re-propose it: lineup protection (refuted twice), lineup synergy (refuted), error contagion (refuted), third-base coach (leaning refuted), club effect on breakouts (refuted), manager wins (not shown), a starter's second look at a club (it is the hitters' own looks). Supported and so not repeated: catcher framing, umpire zone cards, runner as magnet, catcher pull on fastball share. `[read: poc/value-discovery/IDEAS.md]`
- Scale used below: "points" means thousandths of wOBA, a single number for batting value per plate appearance.
- None of these is a near-copy of a hypothesis already judged on 2026, except where noted (NET-09 and NET-18 lean on the first pass's "strikeouts today" finding as a control, not as the claim).

## NET-01: Neighbour-pooled matchup ("his twins have seen this man")
- **Idea:** Direct batter-versus-pitcher history carries 2%. So skip it. Predict a matchup from how hitters like him did against pitchers like this one, where "like" is learned only from who beat whom, with no pitch types.
- **Why it might be true:** One pair has 10 meetings. The pair's neighbourhoods have thousands. If matchups have a low-dimensional shape (say, uppercut swings against high fastballs), it shows up as structure in the batter-by-pitcher table even though no single cell is trustworthy.
- **Compute:** From `$RESID`, build the sparse matrix of mean `r_tough` by `batter` × `pitcher` over three prior seasons, weighted by count. Fit a rank 2 to 5 factorisation by alternating ridge least squares (plain numpy). Prediction for a pair is the dot product of the two factor vectors. All factors use earlier dates only (`harness.py`).
- **Beats what:** The first-pass baseline (who is batting, who is pitching, handedness) and the log5 or odds-ratio matchup method `[memory]`. Also the first pass's pitch-type matchup (T9, inconclusive).
- **Test:** Fit on 2015–2024, choose rank on 2025, freeze. On 2026 plate appearances, the top fifth minus bottom fifth of predicted interaction must show a gap in `r_tough` of at least 8 points with a bootstrap interval (over games) that excludes zero. A shuffled-factor placebo must sit at zero.
- **Kill if:** The gap is under 4 points, or the rank-1 factor is just handedness or ground-ball tendency already in the baseline.
- **Novelty (1–5):** 3. Matrix factorisation for matchups has been tried in public research `[memory]`; a version built on residuals from a tough baseline and judged on a locked season is not published anywhere I know of.
- **Feasibility (1–5):** 4. About 5 million rows, a few thousand players; minutes on one core.
- **Callout?:** Yes. "He has never faced him. Hitters who match up like him have hit this pitcher's kind 15 points better than usual."

## NET-02: Distance in the league graph as a trust label
- **Idea:** Two players' numbers are only comparable if the web of matchups ties them together well. Measure how well with resistance distance: treat every plate appearance as a wire between batter and pitcher and ask how much "current" flows between a player and the league's core.
- **Why it might be true:** A September call-up who faced three tired staffs has 120 plate appearances that say less than 120 from an everyday player in a tough division. Plate-appearance count misses that; the graph does not.
- **Compute:** From `$EVENTS` one season: weighted bipartite graph (`batter`, `pitcher`, weight = `pa` count). Build the graph Laplacian (about 1,500 nodes), take its pseudo-inverse, and read each player's mean resistance to the 200 most connected nodes. Output: one "tied-in" number per player-season.
- **Beats what:** Plate-appearance count as the reliability weight, which is what every public regression-to-the-mean method uses `[memory]`; and Baseball Prospectus's opponent-quality adjustments `[memory]`, which adjust the level but not the trust.
- **Test:** For player-seasons 2010–2024, predict next season's wOBA (or wOBA allowed) from this season's, shrunk by plate appearances. Then let the shrinkage also depend on resistance. The second model must cut squared error for the least-tied-in fifth of players by 3% or more on 2025, then on 2026.
- **Kill if:** Resistance adds nothing once plate appearances and opponent quality are in.
- **Novelty (1–5):** 5. I know of no public use of resistance distance for baseball stat reliability `[memory]`.
- **Feasibility (1–5):** 5. One matrix inversion per season.
- **Callout?:** Yes, as a caveat line. "Small sample, and a soft one: his at-bats have come against the least connected corner of the league."

## NET-03: The battery learning curve
- **Idea:** A pitcher and catcher get better together the more batters they have worked. Measure the pair's results against the count of batters they have shared, career to date.
- **Why it might be true:** Game-calling, target setting and trust are learned between two specific people. Framing is a catcher trait; this is a pair trait that grows.
- **Compute:** `$RETRO` 1998–2025: for each plate appearance take `pitcher`, `f2`, and the pair's cumulative shared plate appearances before that date. Outcome: `r_tough` from `$RESID` (joined on `gid`, `batter`, `pitcher`, order). Model: pitcher-season fixed effect, catcher-season fixed effect, plus log of shared count. Second version on `$PITCH`: called strikes and whiffs per pitch against log shared pitches.
- **Beats what:** Savant catcher framing plus the pitcher's own baseline: an additive model with no pair term.
- **Test:** Slope of residual on log shared batters, within pitcher-season and catcher-season, fit through 2024. Pass: the first 100 shared batters are at least 5 points worse than after 1,000, interval excluding zero, and the sign holds on 2025 and on 2026. Placebo: shared count with the backup catcher who is not catching today must show nothing.
- **Kill if:** Flat slope. Or the slope vanishes when April (when most new pairs form and all pitchers are building up) is controlled.
- **Novelty (1–5):** 4. "Personal catcher" stories are common; a learning curve by shared batters, with fixed effects, I have not seen published `[memory]`.
- **Feasibility (1–5):** 4. A cumulative count and a two-way fixed-effect fit by alternating means.
- **Callout?:** Yes. "First time these two have worked together. New batteries run about 5 points worse until they have a hundred batters behind them."

## NET-04: The insider effect (former teammates know your secrets)
- **Idea:** When a hitter faces his old club, the catcher and pitchers there know him well. When a catcher joins a new club, he carries a book on his old club's hitters. Test whether either knowledge is worth anything.
- **Why it might be true:** Scouting from the inside (what he chases when tired, what he cannot lay off) is richer than a report. The "revenge game" story says the hitter wins; the information story says the old club wins.
- **Compute:** `$RETRO` rosters by date give each player's team stints. Flag plate appearances where (a) the batter was a teammate of today's catcher (`f2`) within the last two seasons; (b) the batter was a teammate of today's pitcher; (c) today's catcher was, last season, on the batter's current club. Outcome `r_tough`. Compare with the same batter's plate appearances against catchers and pitchers he never played with.
- **Beats what:** The first-pass baseline. The public alternative is the "revenge game" narrative split, which no site adjusts.
- **Test:** Develop on 1998–2025 (tens of thousands of flagged plate appearances). Pass: any of the three flags shifts `r_tough` by 5 points or more with an interval excluding zero, same sign in both halves of the years, and same sign on 2026. Three variants, corrected for three looks.
- **Kill if:** All three within plus or minus 3 points. Then "revenge game" gets a "describe only" label.
- **Novelty (1–5):** 4. The catcher-carries-a-book variant (c) is new to me.
- **Feasibility (1–5):** 4. Needs a teammate table built from who appears for which club on which dates.
- **Callout?:** Yes, either way. "The catcher tonight shared a clubhouse with him for two years. That has been worth nothing" or "… worth 6 points to the defence."

## NET-05: Umpire frameability
- **Idea:** Framing is treated as a catcher's number. But it takes two: some umpires can be framed and some cannot. Give each umpire a "frameability" score: how much more a good framer gets from him than a poor one.
- **Why it might be true:** Umpires differ in how they track the ball and how much they read the glove. An umpire who sets up in the slot and watches the plate gives the glove less say.
- **Compute:** `$PITCH` 2023–2025 called pitches (`description` in called_strike or ball), within 3 inches of the zone edge by `plate_x`, `plate_z`, `sz_top`, `sz_bot`. Join `umphome` from `$RETRO` by date, home team, game number. Catcher framing skill = his edge called-strike rate above a location model, on other umpires' games only. Frameability = per-umpire slope of edge strike rate on the catcher's skill.
- **Beats what:** Savant catcher framing runs plus an umpire zone-size card (the earlier study's S9): the additive model.
- **Test:** Split-half reliability of the umpire slope (odd and even games) at least 0.3 on 2023–2025. Then on 2026: edge calls predicted with the interaction must beat the additive model in log loss, with a game-bootstrap interval excluding zero. Caution: 2026 has the challenge system, so the 2026 test runs on unchallenged calls only and that is stated.
- **Kill if:** Reliability under 0.15: frameability is noise and framing really is additive.
- **Novelty (1–5):** 4. Public models include umpire and catcher as separate terms `[memory]`; an umpire's susceptibility as a published trait I have not seen.
- **Feasibility (1–5):** 3. The umpire join is the work; about 90 umpires and 60 catchers gives thin cells, so shrink hard.
- **Callout?:** Yes. "Tonight's plate umpire is one of the hardest to frame. This catcher's glove is worth about half its usual tonight."

## NET-06: Framing spills over to the other dugout
- **Idea:** A catcher who steals the low strike in the top of the first sets tonight's zone in the umpire's head. The other team's pitcher then gets that pitch too. So a great framer may hand part of his gain to his opponent.
- **Why it might be true:** Umpires try to be consistent within a game. The umpire is a shared node: whatever shapes his zone for one side leaks to the other.
- **Compute:** Same edge-pitch set and umpire join as NET-05. For each game side, the edge strike rate above a location and umpire-season model. Regress side B's excess on the framing skill of side A's catcher (his season number leaving out this game), controlling B's own catcher. Sharper version by zone region: does A's catcher's best region (low, glove side) open for B specifically?
- **Beats what:** Savant framing runs, which credit the catcher the whole gain and assume no leak.
- **Test:** 2023–2025, about 7,000 games. Pass: leak coefficient at least 10% of own-catcher effect, interval excluding zero, and present when only innings after the first are used for side B. Confirm sign on 2026 unchallenged calls.
- **Kill if:** Leak under 5% with a tight interval. Then framing is private and the public number stands.
- **Novelty (1–5):** 5. I know of no published opponent-spillover test for framing `[memory]`.
- **Feasibility (1–5):** 3. Same join as NET-05; effect is likely small, so power must be stated first.
- **Callout?:** Yes. "He has been getting the low strike all night, and notice the other pitcher is getting it too."

## NET-07: Approach contagion when a patient hitter arrives
- **Idea:** When a club adds a hitter with an extreme approach (he almost never chases), do his new teammates start chasing less? Each trade or signing is a shock to a clubhouse network.
- **Why it might be true:** Hitters talk, share plans against tonight's starter, and copy what works. The earlier study found no club effect on breakouts, but that looked at results for whole seasons. This looks at one behaviour, around one dated arrival.
- **Compute:** `$PITCH` 2023–2025. Chase = swing (`description`) on a pitch outside the zone (`zone` 11–14). For each hitter and each 30-game window, chase rate against his own prior-season rate. Arrivals: a hitter in the top or bottom tenth of chase who first appears for a club mid-season (team from `home_team`/`away_team` and `inning_topbot`). Event study: holdover teammates' chase in the 40 games after minus the 40 before, against all other clubs on the same dates.
- **Beats what:** No public number. The honest competitor is "no change": each hitter's own chase rate carried forward.
- **Test:** Pass: teammates move toward the newcomer by at least 0.5 percentage points of chase, interval (bootstrap over arrivals) excluding zero, with random placebo dates giving zero. Develop on 2023–2025 arrivals; 2026 arrivals are the judge. Also test departures: does the effect reverse?
- **Kill if:** Placebo arrivals show the same shift, or the shift is in the same direction for patient and impatient newcomers alike.
- **Novelty (1–5):** 4. Peer effects among hitters have been studied on results `[memory]`; a dated event study on swing decisions I have not seen.
- **Feasibility (1–5):** 3. Three seasons give perhaps 40 to 60 qualifying arrivals; power is thin and must be stated.
- **Callout?:** No, more a feature story. Possibly: "Since he arrived, the hitters around him are chasing less. Across the league that usually does, or does not, happen."

## NET-08: How a pitch spreads through a staff
- **Idea:** New pitches (the sweeper, the splitter, the "kick" changeup) travel from teammate to teammate. Measure the chance a pitcher adds a pitch as a function of how many current teammates already throw it, and find the "carriers" whose arrival is followed by adoption.
- **Why it might be true:** A grip is taught hand to hand, in the bullpen and on the road. A club's pitching group teaches what it knows.
- **Compute:** `$PITCH` 2023–2025: pitcher-season pitch mix by `pitch_type`. "Adds" = under 2% last season, over 8% this season. For each adder, count teammates (same club, prior season or earlier this season) over 10% on that pitch. Compare adoption rate by teammate count against the league-wide rate for that pitch that year. Then: do adopted-with-a-teacher pitches perform better (`delta_run_exp` per 100) than adopted-alone ones?
- **Beats what:** League-wide pitch trend counts, as on Savant's pitch-usage pages `[memory]`; they show a pitch is spreading but not along which links.
- **Test:** Pass: adoption odds rise at least 30% per teammate thrower, after club fixed effects (to separate "this club teaches it to everyone" from "teammates teach it"), interval excluding zero on 2024 and 2025 adds; 2026 adds judge. Second claim: taught pitches beat untaught by 0.3 runs per 100.
- **Kill if:** The club effect absorbs it all: then it is the coaching staff, not the peer.
- **Novelty (1–5):** 4. Writers trace pitch lineages by anecdote `[memory]`; a hazard model on teammate links is new to me.
- **Feasibility (1–5):** 3. Only three Statcast seasons here, so two transitions to learn from. Pitch reclassification between seasons is a known trap.
- **Callout?:** Yes. "He added the splitter this year, the third pitcher on this staff to pick it up since his teammate arrived with it."

## NET-09: Does a long at-bat help the next hitter?
- **Idea:** Broadcasters say a ten-pitch battle helps the man on deck, who has watched everything the pitcher has. Test it as a neighbour effect, separate from plain tiredness.
- **Why it might be true:** The on-deck hitter times real pitches from close range. The earlier study valued "pitches drained" through the pitch count; this asks about the very next hitter and about information, not fatigue.
- **Compute:** `$RETRO`: previous plate appearance in the same half inning against the same pitcher, its `nump` and its count of fouls with two strikes (from `pitches`). Outcome: next hitter's `r_tough`. Controls: pitcher's total pitches so far (so a long at-bat is compared with the same pitch count reached through shorter at-bats), outs, and the pitcher's strikeouts so far today against his norm (the first pass's live sign).
- **Beats what:** Pitch count alone, which is what public "fatigue" readings use.
- **Test:** Fit 1998–2024 (pitch strings are fuller in later years; say which years are used), check 2025, judge 2026. Pass: after an at-bat of 8 or more pitches, the next hitter gains at least 5 points beyond the pitch-count control, interval excluding zero. Placebo: the hitter two spots later, who was in the dugout, should gain less.
- **Kill if:** The gain equals what total pitch count already predicts.
- **Novelty (1–5):** 3. The claim is old; the on-deck versus in-the-hole contrast as a test of information is the new part.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That was a nine-pitch at-bat. The next hitter usually gains about so many points from it" or "… gains nothing: it is a myth."

## NET-10: The dugout relay (teammates' looks at a pitch count as yours)
- **Idea:** A hitter seeing a pitcher's slider for the first time tonight does better if his teammates have already seen ten of them tonight. Information moves along the bench. Some clubs may move it better than others.
- **Why it might be true:** Hitters come back and report: "the slider is starting at the hip". The times-through-the-order penalty is about a hitter's own looks; this is about borrowed looks.
- **Compute:** `$PITCH` 2023–2025: for each pitch, (a) the batter's own prior count of this `pitch_type` from this pitcher today, (b) his teammates' prior count of it today. Outcome: whiff per swing and `delta_run_exp`. Use only pitches where (a) is zero. Controls: pitcher-season by pitch type, pitcher's total pitches, batter. Then a club-season "relay rate": the club's slope on (b).
- **Beats what:** The times-through-the-order effect, which counts only a hitter's own looks `[read: poc/analytics/SUMMARY.md]`.
- **Test:** Pass: at zero own looks, going from 0 to 10 teammate looks lowers whiff per swing by at least 1 percentage point, interval (over games) excluding zero on 2023–2024, held on 2025, judged on 2026. Club relay rate must repeat year to year at 0.2 or better to be called a team trait. Placebo: the other team's looks at their own opponent's pitches, matched by inning.
- **Kill if:** The slope is explained by the pitcher's pitch count or by inning.
- **Novelty (1–5):** 5. I have not seen borrowed familiarity measured `[memory]`.
- **Feasibility (1–5):** 4. Cumulative counts within game; 2 million pitches, three columns.
- **Callout?:** Yes. "He has not seen the splitter yet tonight, but his teammates have seen fourteen. That is worth about a point of whiff."

## NET-11: The keystone pair's learning curve
- **Idea:** A shortstop and second baseman turn more double plays the longer they have played together, beyond what each does alone.
- **Why it might be true:** The feed and the pivot are timing between two people: where he likes the ball, how fast he gets to the bag.
- **Compute:** `$RETRO` 1998–2025: plays with `dpopp` = 1 and `ground` = 1. Outcome `gdp`. Pair = (`f4`, `f6`); cumulative shared double-play chances before this date. Controls: fixed effect for each fielder-season, batter speed proxy (his career double-play rate), `loc`, pitcher. Slope on log shared chances.
- **Beats what:** The double-play runs inside Defensive Runs Saved and Outs Above Average, which are scored per fielder `[memory]`.
- **Test:** Fit through 2022, check 2023–2025 (new shift rules), judge 2026 if play-by-play is available in the lab's 2026 feed. Pass: pairs with under 50 shared chances convert at least 2 fewer per 100 than the same players in pairs with over 300, interval excluding zero.
- **Kill if:** Flat. The earlier study found the batter's speed dominates double plays, so the room left is small; a null is likely and useful.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "First week together up the middle. New pairs turn about two fewer double plays per hundred chances."

## NET-12: The tag man
- **Idea:** A caught stealing is credited to the catcher's arm. But someone catches the throw and puts the tag down. Measure the middle infielder's share: caught-stealing rate by who covered second, with the catcher, pitcher and runner held fixed.
- **Why it might be true:** A fast, sweeping tag on a throw that is off line turns safe into out. Players and coaches talk about elite taggers; no public number credits them.
- **Compute:** `$RETRO` 1998–2025: `sb2` or `cs2` events. Receiver = the fielder with the putout on a `cs2` (`po4` or `po6`). For stolen bases the receiver is not recorded, so assign by batter hand rule (second baseman covers with a right-handed batter less often …) and test that rule on the caught stealings, or estimate at the pair level: caught-stealing rate by (`f4`, `f6`) pair with catcher-season, pitcher-season and runner-season effects removed.
- **Beats what:** Savant catcher pop time and caught-stealing above average, which give the fielder nothing `[memory]`. The earlier study split steals between pitcher and catcher only.
- **Test:** Fielder (or pair) effect must repeat split-half at 0.2 or more and follow players who change clubs. Then: adding it must improve prediction of 2025 team caught-stealing rate beyond catcher and pitcher terms; 2026 judges.
- **Kill if:** Reliability near zero, or the effect does not follow movers.
- **Novelty (1–5):** 5 as a measured, tested number.
- **Feasibility (1–5):** 3. The receiver on successful steals is unobserved; the pair-level version is the fallback.
- **Callout?:** Yes. "Watch the tag. Runners are caught four points more often when he is the one covering."

## NET-13: The relay man
- **Idea:** On a ball to the gap, the out at the plate goes outfielder to infielder to catcher. The outfielder gets the arm credit. Measure the middleman.
- **Why it might be true:** The relay needs positioning, a quick transfer and an accurate throw. It is a three-node path and only the first node is rated.
- **Compute:** `$RETRO`: plays where a runner tries to take an extra base on a hit (from `br*_pre`, `br*_post`, `run*`), split by whether the ball was relayed (an infielder assist `a4`/`a6` together with an outfielder assist, read from `fseq`). Outcome: runner out, or held. Infielder effect with outfielder-season and park removed. Because relays are only seen on outs, also use the hold rate: runners' advance rate on doubles to the gap by who the relay man was (`f4`, `f6`).
- **Beats what:** Outfield arm runs (Savant arm strength, the earlier study's deterrence), which stop at the outfielder.
- **Test:** Infielder effect on runner advance must repeat at 0.15 or more across seasons and follow movers. Low bar because the sample is small.
- **Kill if:** No repeat. Likely: relay outs are a few hundred a season league-wide.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 2. Rare events, and who relayed is only known on outs.
- **Callout?:** Yes, when it happens. "That out goes in the book for the left fielder. The shortstop has now been the middleman on more of these than anyone in the league."

## NET-14: The centre fielder's shadow
- **Idea:** A great centre fielder takes gap balls that a corner outfielder could also have caught. So the corner man's range looks worse next to a ball hog and better next to a slow one.
- **Why it might be true:** Priority rules give the centre fielder any ball he can reach. Per-fielder range numbers are not adjusted for who stands beside you.
- **Compute:** `$RETRO` 1998–2025 fly balls and liners by `loc` in the gap zones (codes containing 78 or 89): share of outs made by the corner fielder (`po7` or `po9`) against the centre fielder (`po8`). For each corner outfielder-season, compare his gap share and his total outs per ball in his zones when the centre fielder changes within the season. Add `$WARDATA/savant/oaa_*.csv` for the centre fielder's rated range.
- **Beats what:** Outs Above Average, which rates each fielder against a catch probability with no neighbour term `[memory]`.
- **Test:** Within corner outfielder-season, his outs per zone ball must fall by a measurable amount per 5 runs of the centre fielder's rating, interval excluding zero. Then: correcting for the neighbour must improve year-to-year repeat of corner range for players who change clubs.
- **Kill if:** No within-season shift. The earlier study found fielders' stable credit "is not shared by teammates", which leans against this.
- **Novelty (1–5):** 3. The ball-hog question is discussed `[memory]`; a within-season neighbour swap test is the new part.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## NET-15: Twin exposure (he has never seen him, but he has seen men like him)
- **Idea:** The first time a hitter meets a pitcher, the pitcher has the edge. That edge should shrink if the hitter has seen a lot of similar pitchers. Count each hitter's past looks at this pitcher's nearest "twins".
- **Why it might be true:** Familiarity is with a look (slot, speed, shapes), not with a name. A hitter in a division full of sidearmers is not new to the next sidearmer.
- **Compute:** `$PITCH` 2023–2025: a pitcher-season vector (`arm_angle`, `release_pos_x`, `release_pos_z`, `release_extension`, fastball `release_speed`, mix shares, `pfx_x`/`pfx_z` by pitch group, `p_throws`), standardised. For each first career meeting (check against `$RETRO` back to 1998 so "first" is true), sum the batter's prior plate appearances against the pitcher's 20 nearest neighbours. Outcome `r_tough` or `xwoba`.
- **Beats what:** The first-meeting penalty as a flat league number, and the first pass's pitch-type matchup (T9).
- **Test:** Develop on 2024–2025 first meetings (twin counts need a prior season). Pass: top third of twin exposure beats bottom third by 8 points in first meetings, interval excluding zero; same on 2026. Placebo: exposure to the 20 farthest pitchers, matched on total plate appearances, shows nothing.
- **Kill if:** The gap is explained by batter experience (total career plate appearances) alone.
- **Novelty (1–5):** 4. Pitcher similarity scores exist `[memory]`; using them to transfer familiarity is new to me.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "First look at him. But he has 60 trips against pitchers with this same low slot, and hitters with that background lose less the first time."

## NET-16: Yesterday's twin, and the hangover
- **Idea:** Does a lineup hit today's starter better if yesterday's starter was his twin? And the old claim in reverse: does facing an odd pitcher (very slow, a knuckleball, a submariner) hurt a lineup the next day?
- **Why it might be true:** Timing is tuned by recent looks. A series that goes sinker, sinker should be easier than sinker, rise-ball, sidearm.
- **Compute:** `$PITCH` 2023–2025: starter vectors from NET-15. For each game, distance between today's opposing starter and yesterday's (and the mean of the last three). Outcome: lineup's mean `r_tough` against today's starter, first two times through. "Odd" = yesterday's starter in the outer 5% of distance from the league centre.
- **Beats what:** No public number; the competitor is the baseline with no memory of yesterday. The knuckleball hangover has been checked informally and found weak `[memory]`.
- **Test:** Pass: top fifth of similarity to yesterday beats the bottom fifth by 5 points, interval over games excluding zero, 2023–2025; 2026 judges. Hangover: lineups after an odd starter lose 5 points or more.
- **Kill if:** Both under 3 points. Then both stories get a "describe only" label.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Third straight day they have seen a low-slot left-hander. Lineups in that spot have hit so many points better."

## NET-17: The handoff contrast between pitchers
- **Idea:** When a reliever comes in, how different he is from the man he replaces matters for the first few hitters. Rate every pitching change by its contrast: slot, speed, hand, shapes.
- **Why it might be true:** Hitters' eyes and timing are set to the last pitcher. The first-pass ledger proposed "bullpens with varied looks" at team-season level (I2); this is the same thought measured where it would act, at the handoff, hitter by hitter.
- **Compute:** `$PITCH`: at each pitching change within a game, the distance between incoming and outgoing pitcher vectors (NET-15), and simple parts: change in `arm_angle`, in fastball `release_speed`, in `release_pos_z`, hand switch. Outcome: `r_tough`/`xwoba` and whiff per swing for the first three batters, split by whether the batter faced the outgoing pitcher today. Reliever-season fixed effect.
- **Beats what:** The reliever's own season line with the platoon edge: the sum-of-parts model.
- **Test:** Pass: within reliever, top-third contrast entrances beat bottom-third by 6 points over the first three batters, and the gain is larger for batters who had faced the outgoing pitcher. 2023–2025 develop, 2026 judge.
- **Kill if:** No gain, or the gain is the same for batters who never saw the outgoing pitcher (then it is not contrast).
- **Novelty (1–5):** 3. The idea is talked about; the within-reliever, saw-him-or-not design is the new part.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "From six-foot-seven over the top to a sidearmer. That is the biggest change of look tonight, and it is worth about so many points to the new man."

## NET-18: Does a rally survive a pitching change?
- **Idea:** "Hitting is contagious." If hits come in bunches because hitters lift each other, a rally should carry on against a new pitcher. If it is because the pitcher has lost it, the rally should reset when he leaves.
- **Why it might be true:** The first pass showed a pitcher's own form today is real. That is a common cause that looks like contagion. A pitching change cuts the common cause and leaves the social one.
- **Compute:** `$RETRO` joined to `$RESID`: for each plate appearance, the sum of `r_tough` over the lineup's previous three plate appearances in this inning. Split by whether those were against the same pitcher as now. Outcome: this plate appearance's `r_tough`.
- **Beats what:** The first pass's "results so far today" finding (T11), which is about the pitcher. Public: none; an academic paper claimed contagion from a hitting-streak teammate `[memory]`.
- **Test:** 1998–2024 fit, 2025 check, 2026 judge. Report two slopes: same pitcher and after a change. Contagion passes only if the after-change slope is at least a third of the same-pitcher slope and its interval excludes zero.
- **Kill if:** After-change slope is zero. Then the callout is: "the rally was the pitcher".
- **Novelty (1–5):** 4 for the design.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Three straight hits and here comes the new pitcher. History says the rally does not follow him" (or does).

## NET-19: Does a pitcher trust the men behind him?
- **Idea:** Pitchers may pitch differently depending on who is fielding. With a weak shortstop, more chasing strikeouts and fewer pitches to contact. Measure each pitcher's change in zone rate, pitch mix and ground-ball aim as the gloves behind him change.
- **Why it might be true:** Pitchers know who can pick it. The first-pass ledger asked whether ground-ball pitchers gain from good infields in results (I1). This asks whether the pitcher changes his own behaviour, which would be a hidden cost or gain of a fielder.
- **Compute:** `$PITCH` 2023–2025: for each pitch, the mean prior-season Outs Above Average (`$WARDATA/savant/oaa_*.csv`) of `fielder_4`, `fielder_5`, `fielder_6` (infield) and `fielder_7`–`fielder_9` (outfield). Outcomes within pitcher-season: zone rate, share of two-strike pitches out of the zone, sinker share, mean `plate_z`. Regress on the infield and outfield ratings; same pitcher, different nights.
- **Beats what:** Outs Above Average, which values a fielder only on balls hit to him.
- **Test:** Pass: within pitcher-season, a 10-run swing in infield rating moves zone rate or low-pitch share by a set amount (pre-register: 0.5 percentage points), interval excluding zero on 2023–2024, same sign 2025, judged 2026. Then value it: runs per season a poor infield costs through walks it induces.
- **Kill if:** No behavioural shift. Then fielders' value really does stop at the ball.
- **Novelty (1–5):** 5. I know of no public test of pitcher behaviour by named fielders `[memory]`.
- **Feasibility (1–5):** 4. Fielder ids are on every pitch; the Outs Above Average files are already here.
- **Callout?:** Yes. "With the backup at short tonight he is throwing fewer sinkers than usual. Pitchers do that."

## NET-20: The panic index (how fast a club's trust in a reliever moves)
- **Idea:** The first pass found a pitcher's last outing predicts nothing about today. So a club that drops a reliever's role after one blow-up is reacting to noise. Measure each club-season's reaction, and what it costs.
- **Why it might be true:** Trust between a manager and a reliever is a link that gets re-weighted after every outing. Human managers over-weight the last thing they saw.
- **Compute:** `$EVENTS` 1998–2025: for each relief appearance, entry leverage (`li` at his first batter) relative to his trailing 30-day mean. Previous outing "blow-up" = `dwe` (win probability lost) in the worst tenth. Panic index per club-season = mean drop in next-entry leverage after a blow-up, minus the drop after an average outing. Cost: leverage-weighted quality of who pitched the high-leverage spots instead.
- **Beats what:** The earlier study's manager habit rates (intentional walks, substitutions), which did not look at trust updating. Public: none.
- **Test:** Trait: split-half reliability within club-season at least 0.3, and it should follow the manager across clubs (needs a manager table, not in these files; without it, test year-to-year within club). Value: clubs in the top third of panic lose a measurable amount in late-inning `dwe` against the bottom third; fit to 2024, check 2025, judge 2026 if events exist.
- **Kill if:** Not repeatable, or the demoted relievers really do pitch worse next time (then the club knew something).
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. Leverage and win-probability change are already in `$EVENTS`.
- **Callout?:** Yes. "He gave up three on Tuesday, and this club has kept him out of big spots since. Across the league a blow-up like that predicts nothing."

## NET-21: The catcher's book (does he tailor the plan to the hitter?)
- **Idea:** Some catchers call the pitcher's standard game. Others bend the mix toward each hitter's weak spot. Measure tailoring per catcher and whether tailored calls work.
- **Why it might be true:** The earlier study found catchers pull fastball share (a habit) with no effect on results. A habit applied to everyone is not a plan. Tailoring is a three-way link: pitcher's arsenal, hitter's hole, catcher's choice.
- **Compute:** `$LAB/unified_*` 2023–2025: hitter weakness = his prior-dates `dre` per pitch by pitch group `grp` and hand. For each pitch, "tailored" = pitch group thrown more than this pitcher's count-specific norm AND it is the hitter's worst group. Catcher tailoring rate = share of such pitches, with pitcher-season removed (catcher from `$PITCH.fielder_2`, joined on `game_pk`, `at_bat`, `pitch_n`).
- **Beats what:** Savant framing and blocking, which are all that is public for catchers; game-calling has no accepted public number `[memory]`.
- **Test:** Trait: catcher tailoring repeats year to year at 0.3 or more and follows catchers who change clubs. Value: within pitcher and hitter, tailored pitches beat untailored by 0.2 runs per 100 on 2025; 2026 judges.
- **Kill if:** Tailoring follows the club, not the catcher (then it is the scouting report), or tailored pitches do no better.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Hitter weakness by pitch group is noisy (the first pass's T9 was inconclusive); shrink hard.
- **Callout?:** Yes. "This catcher goes off script more than any other. Against this hitter, that means sliders."

## NET-22: Matchup-proof hitters
- **Idea:** Sort pitchers into families by their look. Some hitters do about the same against every family; others have one family that owns them. Rate each hitter on how even he is.
- **Why it might be true:** A hitter with one hole can be hidden in the regular season and hunted in October, when clubs choose who faces him. Evenness is a property of his position in the matchup graph, not of his average.
- **Compute:** Cluster pitcher-seasons into 6 to 8 families by k-means on the NET-15 vector (numpy). Per hitter over two seasons: variance across families of his mean `r_tough`, minus the variance expected from sample size alone. Positive leftover = a real hole.
- **Beats what:** Platoon splits (the only family split published everywhere) and Savant's run value by pitch type.
- **Test:** Leftover variance must repeat across odd and even seasons at 0.2 or more. Then: in the next season, a hitter's results against his worst family must stay below his own average by at least a third of the past gap. Develop 2023–2024, check 2025, judge 2026. The first pass found hitters' own platoon splits mostly are not real, so the prior is low.
- **Kill if:** No leftover variance beyond chance: hitters do not have family holes we can see.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Low-slot right-handers are the one family that has owned him, and here comes one."

## NET-23 (meta): The interaction atlas
- **Idea:** Let the machine list every pair of roles on the field and ask, for each pair, how much of the outcome belongs to the pair and not to the two people. Run it every winter and print the pairs where a real pair effect exists.
- **Why it might be true:** Public numbers are almost all additive: a player has a value. Where the true world has a pair term, there is an undiscovered stat. NET-03, 05, 11, 12 and 14 are single entries in this atlas; the atlas finds the ones nobody thought of.
- **Compute:** Roles from `$RETRO`: batter, pitcher, catcher, each fielder `f3`–`f9`, plate umpire, each base umpire, on-deck hitter (`l*` next slot), previous hitter, runner on first, previous pitcher. For each of about 100 role pairs and each of a few outcomes (`r_tough`, strikeout, walk, ball in play out, steal attempt), fit additive effects by alternating means, then the variance of pair residuals in odd games against even games. Pair signal = covariance of a pair's odd-game and even-game residuals.
- **Beats what:** The first pass's metric tournament, which generated single-player season stats and found the ground crowded.
- **Test:** The atlas itself is judged by yield: pairs flagged on 1998–2024 (after correction for the number of pairs tried) must show pair signal above zero on 2025 at better than the false-discovery rate promised. Each flagged pair then becomes a pre-registered idea for 2026.
- **Kill if:** Flags do not repeat on 2025 at a rate better than chance.
- **Novelty (1–5):** 5 as a standing generator.
- **Feasibility (1–5):** 3. 5 million rows times 100 pairs is heavy for one core; run a few pairs per job, or sample seasons.
- **Callout?:** No. It feeds them.

## NET-24 (meta): The arrival-shock miner
- **Idea:** Every trade, call-up, injury and signing changes who a player stands next to. Each is a small experiment. Have the machine run every experiment: for every arrival, compare every measured trait of every neighbour before and after, against placebo dates.
- **Why it might be true:** Season-level studies cannot separate "he made them better" from "they were good anyway". A dated arrival can. NET-07 and NET-08 are two hand-picked cases; the miner looks at all traits and all kinds of neighbour.
- **Compute:** Stints from `$RETRO` (first and last date per player per club). Neighbours: lineup-adjacent hitters, battery mates, same-position-group teammates, adjacent fielders. Traits: the lab's per-player rolling measures from `$PITCH` (chase, zone swing, first-pitch swing, pitch mix shares, velocity, zone rate, pull-air rate). For each trait and neighbour type: mean shift toward the newcomer's level, 40 games after against 40 before, minus the same on 1,000 random placebo dates.
- **Beats what:** The earlier study's roster-change and club-effect tests, which worked on value per season.
- **Test:** A trait-by-neighbour cell is "live" if its shift beats placebo after correction for all cells tried, on 2023–2024 arrivals, and keeps its sign on 2025 arrivals. Live cells are pre-registered for 2026. Report the count tried.
- **Kill if:** The number of live cells is what chance gives, as happened with the season-stat tournament.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Three Statcast seasons limit the number of arrivals; power statement first.
- **Callout?:** No. It feeds them.

## NET-25 (meta): Map coordinates from the matchup graph as new raw material
- **Idea:** Each season, place every hitter and pitcher on a map built only from who did well against whom. Then hand the map coordinates to the metric tournament as new candidate numbers, and to writers as "who is this player's nearest neighbour".
- **Why it might be true:** The tournament found nothing because it recombined columns everyone already has. Coordinates from the graph are a different kind of input: they describe style by its effects, not by its measurements.
- **Compute:** From NET-01's factorisation, the 3 to 5 factor scores per player-season. Also the leading eigenvectors of the similarity graph from NET-15. Feed each as a candidate into `poc/analytics/poc-metric-tournament` with the same controls (wOBA, expected wOBA, strikeouts, walks, age).
- **Beats what:** The tournament's own survivors (bat speed, top-end exit velocity).
- **Test:** A coordinate passes if it adds to next-season prediction with the same sign in three season pairs, after the tournament's multiple-comparison correction, then on 2026.
- **Kill if:** Coordinates add nothing beyond the controls, or flip sign between season pairs (they may not be stable from year to year without alignment; align each year's map to the last before testing).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4 once NET-01 exists.
- **Callout?:** Indirectly. "By results, the pitcher most like him in the league is …"

## My top 5

1. **NET-10, the dugout relay.** It extends the one in-game fact the first pass confirmed (times through the order) in a direction nobody measures, it is cheap, and it yields a live line.
2. **NET-18, does a rally survive a pitching change.** One clean split on 5 million plate appearances settles a famous claim either way, and either answer is a callout.
3. **NET-19, does a pitcher trust the men behind him.** If true it is a hidden part of a fielder's value that no public system counts; the data is on every pitch already.
4. **NET-06 with NET-05, framing spillover and umpire frameability.** One join unlocks both, and a leak to the opponent would change how every catcher's framing number should be read.
5. **NET-20, the panic index.** It turns a first-pass null (last outing predicts nothing) into a measure of decision quality without needing a manager table, and fans feel it every time a reliever vanishes from big spots.
