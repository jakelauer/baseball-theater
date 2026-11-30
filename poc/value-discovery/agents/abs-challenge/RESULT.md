# ABS challenges: what public data exists, and whose credit is a challenge?

## Summary (max 250 words; the lead reads this first)

**The data exists, in full.** Baseball Savant publishes every 2026 MLB challenge pitch by pitch (30 requests), plus every wrong call nobody challenged. I built all **10,557 challenges** (5,686 overturned, 53.9%) and joined them to all 370,764 called pitches. Inventory: `INVENTORY.md`.

- **Size.** 4.35 challenges and 2.34 overturns a game. Overturns moved **984 runs** league-wide (33 per team): 422 to batters, 562 to defences. A flipped call is worth 0.07 runs at 0-0, 0.58 at 3-2, 1.8 at 3-2 with the bases loaded.
- **A lost challenge is cheap: 0.029 runs** [0.028, 0.031], not the 0.2 in the published break-even formula. Savant's own cost column agrees (0.030-0.032).
- **The repeatable trait is willingness, not accuracy.** Odd/even-day reliability: challenge rate r = 0.67 (batters), 0.70 (catchers); overturn rate 0.08 and 0.16. Failing is cheap, so willing challengers gain. Skill above average is small: catchers SD 1.7 runs a season, batters 0.6.
- **It is its own line.** It does not track the batter's chase rate (r = 0.03) or the catcher's framing (r = 0.08-0.17).
- **Framing shrank.** On umpires' own calls the spread among catchers fell about 27% (our method and Savant's agree). Batters' challenges then claw back 16% [9%, 21%] more. **Rescale framing credit by about 0.6 (0.45-0.75) in 2026.**
- **Credit rule (conserving):** book framing on the call that stood; add a challenge line for the challenger; charge 0.03 runs per lost challenge and refund it to teammates later hurt by uncorrectable calls.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| C1 Public challenge-level data exists for the 2026 MLB season | supported | 10,557 of 10,557 challenges fetched and matched to a called pitch; totals equal Savant's dashboard exactly |
| C2 Challenge accuracy (overturn rate) is a repeatable player skill | refuted (in 2026 samples) | odd/even r = 0.08 [-0.10, 0.24], 176 batters; 0.16 [-0.10, 0.43], 55 catchers |
| C3 Willingness to challenge is a repeatable trait | supported | challenge rate odd/even r = 0.67 [0.56, 0.76] batters; 0.70 [0.53, 0.81] catchers |
| C4 Challenge runs above average is a real, repeatable stat | supported, small | rate odd/even r = 0.26 [0.14, 0.39] batters, 0.30 [0.10, 0.52] catchers; season SD 0.58 and 1.67 runs |
| C5 A lost challenge costs about 0.2 runs | refuted | 0.029 runs [0.028, 0.031] from what scarcity actually cost; 0.15-0.18 only if the last one is lost in innings 1-3 |
| C6 Teams challenge too little | supported | most-willing quarter of batters challenge 5x as often as the least, same overturn rate (49%), +0.9 runs more per player |
| C7 Batter challenge skill tracks his eye (2025 chase rate) | refuted | r = 0.03 [-0.14, 0.19], n = 155 |
| C8 Catcher challenge skill tracks his framing | not shown | r = 0.08 to 0.17, intervals include 0, n = 42-55 |
| C9 Challenge value follows the player to a new team | inconclusive | only 8 catchers and 0 batters with two usable stints |
| C10 Framing is worth less under the challenge system | supported | observed spread 10.5 to 7.5 runs per 8,000 takes on the umpire's call; repeatable SD ratio 0.52 [0.27, 0.83]; Savant's own framing SD 6.4 to 4.6 |
| C11 Umpires changed their own calls in 2026 | supported | strike rate on pitches 1-2 inches outside the ABS zone fell from 22.3% to 16.9%; calls disagreeing with the ABS zone 7.5% to 6.6% |
| C12 Batters' challenges take back part of framing | supported | 18% of out-of-zone called strikes, 25% of their run value; per-catcher slope -0.16 [-0.21, -0.09] |
| C13 Team net challenge runs is a stable team trait | weak | SD 6.4 runs per 162 games; odd/even r = 0.33 [0.02, 0.59], n = 30 |

## Details

### Data and method

- **Fetched** (2026-11-30): 250 requests, 295 MB downloaded, 132 MB kept in `scratch/`. 236 to baseballsavant.mlb.com, 7 to statsapi.mlb.com, 3 to builds.mlbstatic.com (the page's own script), 2 to www.mlb.com, 2 to tangotiger.com (robots.txt read; the article itself returned HTTP 429 and was not retried). One request per 3.5 seconds or slower, fixed User-Agent (`fetch.py`).
- **Background facts verified** `[read: https://www.mlb.com/news/abs-challenge-system-mlb-2026, 2026-11-30]`: two challenges per team, kept when successful; batter, pitcher or catcher only; used in every 2026 game at an MLB park and in the postseason; the zone is 17 inches wide, 27% to 53.5% of the batter's height, measured at the middle of the plate. Details and the one unverified item are in `INVENTORY.md`.
- **Challenge table** (`build.py`): one row per challenge from Savant's per-team drawer service, 30 files. Fields: game, date, inning, outs, count, score, batter, pitcher, catcher, who challenged (player id, so role), the umpire's original call, overturned or upheld, pitch location, the batter's ABS zone edges, distance to the zone edge.
- **Join** (`prep.py`): each challenge matched to the Savant pitch export by game, batter, pitcher, count and location (all 10,557 matched). This adds base runners and pitch order. The export shows the *final* call; the original call is rebuilt by flipping overturned pitches.
- **ABS verdict for every called pitch**, from location and the batter's zone (ball radius 1.45 inches). It reproduces Savant's edge distance (r = 0.999) and agrees with the actual challenge outcome on 99.7% of challenged pitches.
- **Challenges remaining**, replayed per team per game (start 2, lose one on an upheld challenge, the extra-inning rule). No challenge occurs at zero by our count. Our list of unchallenged wrong calls with a challenge available has 16,894 pitches; Savant's has 16,559 (Savant excludes position-player pitching and outages; we do not).
- **Run prices.** "Lab price" = the lab's count table (`zone-model`, 2025): the run value of a strike call instead of a ball, 0.072 at 0-0 up to 0.584 at 3-2. Savant's own value uses count and base-out state (RE288). Both are reported.
- **Split.** Only one season exists. Pre-declared rule: models are fitted on odd game days and applied to even days, and the reverse. Reliability is odd-day against even-day rates. Intervals are 95% bootstraps over players, catchers or team-games (2,000 draws, seeded). Odd/even reliability shows a stat measures something real; it is not evidence that credit is attributed correctly.
- Coverage: 2,429 games in the pitch export, 2,425 of them with the system (the four neutral-site games had none).

### 1. League facts (`a1_basic.py`)

| who challenged | challenges | overturned [95%] | mean value of an overturn (lab / Savant) |
| --- | --- | --- | --- |
| batter | 4,765 | 48.9% [47.4, 50.3] | 0.181 / 0.189 runs |
| catcher | 5,613 | 58.6% [57.3, 59.8] | 0.167 / 0.182 |
| pitcher | 179 | 39.7% [32.8, 47.0] | 0.173 / 0.183 |

- Umpires made **24,303 calls that disagree with the ABS zone**: 10.0 a game, 6.6% of called pitches. Challenges fixed 5,686 of them (23.4%).
- With a challenge in hand, batters fixed 19.5% of the wrong strikes against them (27% of their run value); defences fixed 31.4% of wrong balls (38% of the value). Players pick the valuable ones.
- Batters challenge correct calls far more often: 25.7 failed challenges per 1,000 correct strike calls, against 10.6 per 1,000 correct ball calls for defences.
- Half of all challenges are within 1 inch of the zone edge; 80% within 2 inches.
- **Runs moved by overturns: 984** at lab prices (1,050 at Savant's). Batters gained 422, defences 562. So challenges handed defences a net 140 runs league-wide, about 0.03 runs a game: a small league-wide shift that an era adjustment absorbs.
- **By count** (`out/by_count.csv`): players challenge 1.9% of called pitches at 0-0 and 9.3% at 3-2. The overturn rate falls as the stakes rise: 60% at 0-0, 41% at 3-2.
- **By base-out state** (Savant values): a 3-2 overturn is worth 0.45 runs with the bases empty (n = 236), 0.62 with one on, 0.93 with two on, **1.80 with the bases loaded** (n = 16). All counts: 0.07 (empty, two out) to 0.5-0.6 (bases loaded).
- **By inning:** the overturn rate falls from 61% in innings 1-3 to 41% in the ninth, as teams spend what is left.
- **Win value.** Challenges come in slightly bigger spots than average: a run is worth 0.1005 wins at overturned challenges against 0.0964 for all called pitches. The 984 runs are about **99 wins** league-wide, 3.3 per team gross.
- **Team ledger.** Own overturns minus opponents' overturns: SD **6.4 runs per 162 games**, range -11.9 to +13.1. Odd/even r = 0.33 [0.02, 0.59]: mostly noise in one season, some real team effect.

### 2. What a lost challenge costs (`a2_option.py`)

- 71% of team-games lose at least one challenge; 25% end regulation with none. Teams face 7.0% of called pitches with none left.
- With none left, a team suffers 0.71 uncorrectable wrong calls a game, worth 233 runs league-wide. Had those teams still held one, they would have fixed about 78 runs of it (using the share teams holding one actually fix, by inning group).
- Teams holding their last challenge fix less than teams holding two (for example 26% against 35% of the run value in innings 4-6). That caution cost about 65 runs.
- Total cost of scarcity: **143 runs league-wide, 4.8 per team**, against 984 gained. Divided by 4,871 lost challenges: **0.029 runs each** [0.028, 0.031].
- It depends on when. Losing the *last* one costs 0.15-0.18 runs in innings 1-3, 0.09 in innings 5-6, 0.04 in the eighth, 0.01 in the ninth.
- **Cross-check.** Savant's documentation gives the break-even as 0.2 / (0.2 + run value) `[read: https://baseballsavant.mlb.com/abs-metrics-documentation]`, and its per-pitch field charges 0.21 per lost challenge. But Savant's leaderboard also has a `runs_cost` column that averages 0.030-0.032 per lost challenge, matching ours. The 0.2 figure fits only an early lost last challenge.
- **Consequence.** At a 0.03 cost a 0-0 challenge pays if the player is 29% sure; at 3-2, 5% sure. Actual success is 60% and 41%. Players are far too careful. The most-willing quarter of batters challenge 8.2 times per 100 chances against 1.6 for the least-willing, with the same 49% success, and average +0.6 against -0.3 runs above average.

### 3. Who challenges well (`a3_skill.py`)

Definitions, per player, over his **challenge opportunities** (called pitches that went against his side while it held a challenge; 106,551 for batters, 238,021 for catchers):

- **Calls Fixed Above Average (CFAA):** wrong calls he got overturned, minus what an average player would have fixed on the same pitches.
- **Wasted Above Average:** his failed challenges minus the average player's on the same pitches.
- **Challenge Runs Above Average (CRAA):** (challenged minus expected) x (lab price if the call was wrong, minus 0.029 if it was right), summed.
- "Expected" is a league model of the chance a pitch is challenged, given how far the call was wrong or right, the count price, challenges left, inning, and whether the miss was high/low or off the side. Cross-fitted on odd/even days.

| odd/even reliability [95%] | batters (187 with 250+ chances) | catchers (55 with 2,000+) |
| --- | --- | --- |
| challenge rate (willingness) | 0.67 [0.56, 0.76] | 0.70 [0.53, 0.81] |
| wasted above average | 0.55 [0.42, 0.66] | 0.67 [0.50, 0.79] |
| calls fixed above average | 0.52 [0.39, 0.63] | 0.66 [0.53, 0.77] |
| **CRAA per chance** | **0.26 [0.14, 0.39]** | **0.30 [0.10, 0.52]** |
| overturn rate (accuracy) | 0.08 [-0.10, 0.24] | 0.16 [-0.10, 0.43] |

- Players differ reliably in *how often* they challenge. They do not differ measurably in *how often they are right*. A player who challenges more fixes more calls and wastes more, both.
- CRAA is a real but small stat. Season SD: batters **0.58 runs** (range -1.3 to +1.8); catchers **1.67 runs** (-2.5 to +4.9). After removing noise the true spread is about 0.4 and 1.1 runs. CRAA tracks willingness (r = 0.70 batters, 0.59 catchers) more than accuracy (0.39, 0.29).
- Gross value is larger: a regular catcher's challenges gain his team about 6-14 runs over no challenges at all; a team's defence gains 16 on average, its batters 12. Every team gets this, so it mostly cancels.
- Teams: catching-team CRAA ranges -2.1 to +8.7 runs (odd/even r = 0.45 [0.25, 0.64]); batting-team -2.6 to +3.6 (r = 0.31 [-0.02, 0.59]). Team policy is visible (the announcement notes some clubs forbid pitchers to challenge).
- Pitchers: 179 challenges, 39.7% overturned, +9 runs net league-wide. Too few for player stats.
- **Check against Savant's own "runs above average"** (its model, its prices): r = 0.90 [0.87, 0.93] for batters and 0.92 [0.88, 0.96] for catchers. Challenge counts agree for 99-100% of players.

**Our Challenge Runs Above Average, 2026** (chances, wrong calls available, challenges, fixed, failed, CRAA, calls fixed above average):

| catchers, top 10 | chances | wrong | chal | fixed | failed | CRAA | CFAA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Jonah Heim | 3750 | 164 | 100 | 65 | 35 | +4.9 | +21.7 |
| Ryan Jeffers | 3685 | 173 | 108 | 66 | 42 | +4.9 | +22.2 |
| Hunter Goodman | 4544 | 193 | 113 | 77 | 36 | +4.8 | +27.2 |
| Austin Wells | 5145 | 215 | 131 | 82 | 49 | +4.3 | +25.5 |
| Joe Mack | 4282 | 172 | 118 | 75 | 43 | +4.1 | +26.1 |
| Victor Caratini | 3341 | 160 | 127 | 75 | 52 | +3.3 | +31.8 |
| Dillon Dingler | 5475 | 229 | 108 | 71 | 37 | +3.3 | +14.0 |
| Alejandro Kirk | 3441 | 135 | 97 | 60 | 37 | +2.9 | +23.8 |
| Nick Fortes | 3556 | 168 | 107 | 65 | 42 | +2.7 | +18.9 |
| William Contreras | 5425 | 284 | 185 | 105 | 80 | +2.5 | +28.5 |

Bottom five catchers: Carter Jensen -2.5, Danny Jansen -1.5, Francisco Alvarez -1.2, Pedro Pagés -0.9, Samuel Basallo -0.9.

Batters, top five: Nolan Schanuel +1.8, Jose Altuve +1.6, Bryce Harper +1.5, Xander Bogaerts +1.5, Luke Keaschall +1.4. Bottom five: Jo Adell -1.3, José Fermín -1.1, Francisco Lindor -1.1 (1 challenge in 283 chances), Chandler Simpson -1.1, Yandy Díaz -1.0 (0 challenges in 411 chances). Full top and bottom tens: `out/leaders_batter.csv`, `out/leaders_defence.csv`.

**Does it track an independent measure?** Ten batter comparisons and six catcher comparisons were run, so one or two nominal hits are expected by chance.
- Batter CRAA rate against his **2025 chase rate** (swings at pitches outside the zone, a different season, 155 batters): r = 0.03 [-0.14, 0.19]. Calls fixed above average: 0.09 [-0.06, 0.24]. Overturn rate: -0.07 [-0.23, 0.09]. **Null.** A good eye for swinging is not a good eye for challenging, as far as one season shows.
- Free swingers waste slightly more challenges (wasted above average against chase 0.18 [0.01, 0.34]; against in-zone swing rate 0.21 [0.04, 0.36]). Suggestive only.
- Catcher CRAA rate against his framing: 0.12 [-0.13, 0.37] (2025 framing, n = 42), 0.08 [-0.15, 0.34] (2026). **Not related** within what 55 catchers can show.
- **Movers:** 8 catchers with two usable stints (r = 0.03 [-0.71, 0.80]: no information) and no batters. The follows-the-player test cannot be run until 2027.

### 4. Framing under the challenge system (`a4_framing.py`, `a6_savant_framing.py`)

Method: one simple catcher-only measure for all three seasons. A strike-chance map by location within the batter's zone, batter side and count, cross-fitted on odd/even days; framing = (strike called minus expected) x lab price, summed per catcher, average catcher = 0. This raw measure spreads wider than the lab's joint model (A14: SD 5-7 runs), which also removes pitcher and umpire shares; the ratios are what carry over.

| season, which call | catchers (4,000+ takes) | observed SD, runs per 8,000 takes | repeatable SD [95%] | odd/even r |
| --- | --- | --- | --- | --- |
| 2024, umpire | 41 | 10.4 | 9.3 [6.9, 11.1] | 0.69 |
| 2025, umpire | 43 | 10.5 | 9.8 [6.7, 12.4] | 0.78 |
| 2026, umpire's original call | 44 | 7.5 | 5.1 [2.7, 6.8] | 0.33 |
| 2026, after batters' challenges | 44 | 6.6 | 4.4 [2.2, 5.9] | 0.32 |
| 2026, final call | 44 | 6.4 | 4.1 [1.5, 5.7] | 0.30 |

- **Framing shrank before any challenge was made.** On the umpire's own calls the observed spread fell 29% and the repeatable spread to **0.52 [0.27, 0.83]** of 2025 (2025 against 2024: 1.05 [0.70, 1.50]).
- **Not a zone-definition artefact.** Redoing 2025 with the same fixed ABS zones 2026 uses gives 9.6 observed, 9.1 repeatable.
- **Savant's own framing leaderboard agrees in direction** `[read: https://baseballsavant.mlb.com/catcher_framing?year=2026, "original call" setting]`: the SD of its framing runs among qualified catchers is 6.39 (2024), 6.38 (2025), **4.63 (2026)**, a ratio of 0.73; its best catcher went from +25 to +9. Per pitch its SD fell less (ratio 0.90, intervals overlap).
- **Year to year:** our framing rate carried over at r = 0.67 [0.47, 0.80] from 2024 to 2025 and 0.47 [0.28, 0.66] from 2025 to 2026 (Savant's: 0.63, then 0.55). Framing is still a skill; less of it shows.
- **Why: umpires changed** (`out/edge_strike_rates.csv`). Same batters, same ABS zones, 2025 against 2026 original calls. Pitches just outside the zone are called strikes less often: 46.8% to 42.6% (0-0.5 inch out), 36.9% to 31.8% (0.5-1), 22.3% to 16.9% (1-2), 10.0% to 5.9% (2-3). Just inside the edge the strike rate also fell (59.6% to 55.7%). Calls that disagree with the ABS zone fell from 7.5% to 6.6% of called pitches. The "contestable" room, mean p x (1 - p), fell from 0.055 to 0.049. Whether umpires were re-trained to the ABS zone or adapted to being checked is not in the data.
- **Then challenges take some back.** Umpires gave 12,840 strikes on pitches outside the ABS zone (5.3 a game, 1,663 runs). Batters took back **18.0% of them, 25.3% of their run value**. Umpires missed 11,463 strikes inside the zone (4.7 a game, 1,599 runs); defences restored 29.3%, 35.2% of the value.
- Per catcher, the runs batters took back rise with his framing: slope **-0.16 [-0.21, -0.09]**. A good framer keeps about 84% of what he earned from the umpire. The ranking barely changes (r = 0.96).
- **Share of framing still alive in 2026:** about 0.52 x 0.84 = **0.45 of the 2025 repeatable spread [0.22, 0.73]** on our measure. Using the observed-spread ratios instead (0.71 ours, 0.73 Savant's) x 0.84 gives 0.60. **Recommendation: multiply the WAR's framing credit by 0.6 for 2026 (plausible 0.45 to 0.75), so A14's SD of 5-7 runs becomes 3-4.** Better: re-fit the lab's joint framing model on 2026 calls after batter take-backs, which gives each catcher his own number rather than a scale factor.
- Most borderline pitches are never challenged: 77% of wrong calls stand. Framing is reduced, not gone.

### 5. Who owns the credit: a conserving rule

A won challenge moves runs from one team to the other, compared with the umpire's call. Candidates for the credit: the challenger (a decision), the batter's eye or the catcher's zone knowledge (C7 and C8 say these are not the same thing as challenging), and what used to be booked as framing or umpire luck. Proposed rule, per called pitch:

1. **The pitcher's location credit is unchanged.** It never depended on the call.
2. **The "call" piece is booked on the call that stood**, with one exception in step 3. Today this piece is (call minus expected) x price, split among catcher framing, the umpire's zone, the pitcher's share and luck (`zone-model`), with the mirror image on the batter's side (`swing-decisions`' "call" piece).
   - When a **batter** wins a challenge, the strike never happened. The defence's call piece for that pitch is recomputed as a ball, with the same owners in the same shares. The catcher loses the framing credit for a strike that did not count. This is where the 16% claw-back leaves the catcher.
3. **A new challenge line: final call minus original call, x price, to the challenger.**
   - Batter wins: +price to the batter. It comes out of the defence's call piece (step 2), so the two teams' ledgers still mirror each other.
   - Catcher (or pitcher) wins: +price to him. The original missed call stays booked as it was (framing debit, umpire, luck), so nothing is counted twice. A catcher who fails to get an in-zone strike from the umpire and then wins it back nets (1 - p) x price, the same as if the umpire had called it. Savant's documentation describes the same arithmetic for the catcher `[read: abs-metrics-documentation]`; the difference is that Savant keeps the catcher's framing on the original call even when a batter overturns it, which would credit a strike that did not stand.
   - On the batter's side, the mirror: his "call" piece (so far unowned umpire luck) is booked on the original call, and the challenge line is his.
4. **A lost challenge costs the challenger 0.029 runs** (better: by inning and challenges left, 0.01 to 0.18). That charge is not added on top: it is **refunded to teammates** who later face a wrong call their team can no longer fix, at (price x the share a team holding one would have fixed). League-wide the charges (143 runs) equal the refunds by construction. This is value crossing plays, credited under conservation, as the owner's rule requires.
5. **Above average.** Like every other line, the challenge line enters WAR against the average player at the same opportunities: that is CRAA. The gross (about 33 runs per team) is a league-wide change in the run environment.

**What shrinks when the line is added:** catcher framing (by the take-backs, and by using 2026's smaller spread); the unowned umpire-luck part of the batter's and the defence's call piece (the fixed calls leave it: wrong-call runs standing fell from 3,262 gross to 2,281); nothing from pitcher location.

**Tests of the rule that could be run:** conservation (challenger gains equal the other side's losses pitch by pitch, by construction; scarcity charges equal refunds); play-level check against an independent measurement (the overturn follows the tracked location in 99.7% of challenges); reliability (C3, C4); independence from eye and framing (C7, C8). **Not testable yet:** follows-the-player and roster-change tests (one season, 8 movers).

### 6. Fan-facing stats

- **Challenge Runs** (gross) and **Challenge Runs Above Average**: the tables above.
- **Calls Fixed Above Average**: reliable (0.52 batters, 0.66 catchers) and easy to explain. Best paired with **Wasted Above Average**, because the two travel together.
- **Left on the table**: wrong calls against a player or team that nobody challenged while a challenge was available: 16,894 league-wide, about 2,000 runs at Savant's prices.
- **Umpire tax** (`a5_wrongcalls.py`): runs a player lost or was gifted by calls that disagree with the ABS zone, before and after challenges. Batters: SD 2.3 runs on original calls, 1.8 after challenges; odd/even r = 0.24 [0.10, 0.37], so partly a property of the hitter (his zone, his stance), mostly luck. 2026 extremes after challenges: Mike Trout -4.2, Matt McLain -3.5; Matt Olson +5.3, Pete Crow-Armstrong +4.9. For catchers this is framing measured against the ABS zone (SD 6.3, r = 0.34).
- A plain card per game: challenges left, who challenged, how far the pitch missed in inches, what the flip was worth.

### Tried and dropped

- **Win value by leverage** beyond the wins-per-run factor by inning and score gap: not built (no public leverage index on the challenge rows).
- **Spring training with against without:** on the one 2025 spring day sampled, only 7 of 12 games had pitch locations, and those are the parks with the system. No untreated comparison group exists in public data.
- **Triple-A before against after:** Savant offers Triple-A challenges for 2025 and 2026 only; no tracked "before".
- **A table of challenge success by model-expected probability:** dropped, because the model is told whether the call was wrong, so the table is circular.
- Variants tried: two opportunity thresholds for batters (400 and 250 chances; 250 reported, 400 gave 36 batters and r = 0.00 [-0.30, 0.30] for CRAA); the partial season was used to debug scripts before the download finished, and no threshold or model was changed on the full data other than that one.

## Threats

- **One season, and a learning season.** Willingness is the trait that pays in 2026 because players under-challenge. If teams learn that a lost challenge is cheap, behaviour changes, the cost of scarcity rises, and the 0.029 figure and the leaderboards will move. Everything here is era-scoped to 2026 on.
- **The 0.029 cost is a counterfactual.** It assumes a team with one more challenge would have fixed wrong calls at the rate teams holding one actually did. It ignores wins (a late, close game is worth more) and any deterrent effect.
- **Count-only prices.** Lab prices ignore base runners; Savant's base-out prices give 7% more in total and much more at 3-2 with men on. The player rankings agree with Savant's at r = 0.90-0.92, so this affects size more than order.
- **Hindsight in the skill model.** "Expected" knows whether each call was wrong. A player's visibility of the pitch (catcher's glove side, breaking balls) is not modelled, so some "skill" may be opportunity.
- **Framing comparison across seasons** rests on a simple catcher-only measure with different catcher pools; the repeatable-SD ratio has a wide interval (0.27-0.83). Savant's per-pitch SD fell only 10%. The direction is solid; the size is not.
- **Cause of the umpire change is unknown**, and if umpire evaluation changed in 2026 the shift may be permanent or may keep moving.
- **Source risk.** The per-challenge rows come from an undocumented Savant endpoint that the leaderboard page calls; it could change. The game feed is the durable source for 2026 on; its 2025 per-pitch flags looked incomplete in the three games sampled.
- **Tracking error.** About half of all challenges are within an inch of the edge. We take the ABS verdict as truth; any measurement error in it is credited as skill or luck.
- **Coding risk.** Challenges remaining were rebuilt, not read. Checks: zero challenges at zero remaining; our unchallenged-wrong-call list within 2% of Savant's.
- **Multiple comparisons.** About 16 independent-measure correlations and 14 reliability figures were computed; isolated nominal hits (free swingers wasting challenges) should not be leaned on.
- Names and totals are as of 2026-11-30 and could be revised by MLB.

## Next

- **Re-fit the lab's joint framing model (zone-model) on 2026** with the call that stood after batter take-backs, and add the challenge line to the pitch ledger (`swing-decisions`, `count-ledger`) so the five-way split becomes six-way and still sums exactly.
- **Follows-the-player and roster-change tests in 2027**, once movers exist; Triple-A 2025 to MLB 2026 for the same players is available now (Savant has both) and would test whether willingness travels across levels: about 60 more requests.
- **State-dependent cost of a lost challenge** in wins (inning, score, challenges left), which also gives a proper "should he have challenged?" grade per decision.
- **Postseason 2026** (191 challenges, 61.8% overturned) and spring 2026: fetched as totals only.
- **Umpires:** which umpires are overturned most, and whether their 2026 zones moved toward the ABS zone individually (ties to the `umpire` agent's fingerprint card).
- **Accumulate from the product's own game feed** from 2027 so the site does not depend on Savant's endpoint.
