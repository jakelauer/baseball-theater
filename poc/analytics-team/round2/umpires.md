# Round 2, lens: umpires, the zone and the challenge era

Eight ideas that build on C11 (tonight's zone) and the mid-plate finding. One is promising, one is a maybe, and six are dead. Two of the dead ones leave a useful lesson behind.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How every probe was run

- **Data:** Statcast 2023 and 2024 only, regular season, with doubleheader days dropped. 2025 and 2026 were never opened. The plate umpire and the base umpires come from the Retrosheet game records (96.6% of takes matched).
- **Takes:** 363,582 in 2023 and 358,033 in 2024. A take is a pitch the hitter did not swing at.
- **Location:** every pitch is moved to the middle of the plate using its speed at the front edge, as the NOTES require.
- **League call model:** C11's model, refitted on mid-plate location. It gives each take a league chance of being called a strike, by location, batter side and count group, fitted out of fold by game. Log loss is 0.161.
- **Surplus:** called strikes minus what the league model expects, in logit units. One logit is about 25 percentage points on a 50/50 pitch.
- **Swing residual:** a swing (1 or 0) minus the league swing rate for that location cell, batter side, strike count and three-ball flag. It is measured in points, meaning swings per 100 pitches.
- **Intervals:** 95%, from a bootstrap over games (60 to 300 draws; fewer where the run was near the time limit).
- **Limits kept:** one core, under 1 GB, under 3 minutes per run.
- **Scripts:** `poc/analytics-team/round2/scratch/umpires/` (`base.py`, `common.py`, `p_crew.py`, `p_hitters.py`, `p_burn.py`, `p_burn2.py`, `p_ump.py`, `p_well.py`, `p_squeeze.py`).

| ID | Idea | Rating |
|---|---|---|
| U1 | The miss debt (make-up calls between teams) | DEAD |
| U2 | Hitters learn tonight's zone | MAYBE |
| U3 | The battery's reaction: back to the well, and giving in after a squeeze | DEAD |
| U4 | The frozen hitter comes back swinging; the robbed hitter does not | PROMISING |
| U5 | The squat clock (fatigue) and the score | DEAD |
| U6 | The crew zone | DEAD |
| U7 | Tonight's sharpness, as a challenge budget | DEAD |
| U8 | The two-strike umpire | DEAD |

---

## U1: The miss debt

- **Claim:** After an umpire badly misses a call against one team, he pays it back. That team's hitters get a smaller zone for a while, or the other team's hitters get a bigger one.
- **Metric:** Find clear misses: a take with a league strike chance under 10% that was called a strike ("bad strike"), or over 90% that was called a ball ("bad ball"). Measure the zone surplus over the 25 takes before and the 25 takes after, in other plate appearances only. Do it separately for the same team's hitters and the other team's hitters. The built-in placebo is the same kind of pitch called correctly.
- **Best alternative:** No change, plus C11's persistence (tonight's zone stays where it is).
- **Prior art:** Published. A Journal of Applied Psychology study of the 2008–2014 playoffs found that a bad call raised the odds of a later call favouring the pitcher [read: https://www.boisestate.edu/news/2022/09/27/two-wrongs-trying-to-make-a-right-makeup-calls-are-common-for-mlb-umpires-financial-analysts-and-probably-you/, search summary]. Chen, Moskowitz and Shue (2016) showed alternation between consecutive calls [read: screen/C11.md]. A blog post looks at the very next pitch [read: https://thespade.substack.com/p/the-lost-art-of-baseballs-makeup, search summary]. None splits the debt by team with a correct-call control, which was the gap.
- **Probe (numbers):** 2,482 bad strikes, 2,198 bad balls, 8,318 control events, innings 2–7.
  - Bad strike: the make-up contrast (same team minus other team, minus the same for controls) is −0.000 logit, interval [−0.092, +0.088].
  - Bad ball: −0.127 [−0.220, −0.030]. That is the wrong sign for a make-up. After a pitcher loses a clear strike, the zone for those hitters gets a little smaller still.
  - Split-half reliability does not apply; this is an event study. Two contrasts were tried.
- **Trap check:** Tonight's zone. A bad strike happens more often on a big-zone night, so "after" looks big for the wrong reason. The before-and-after design with correct-call controls removes that. With it removed, nothing is left for bad strikes.
- **Judge plan:** None. The 2026 columns exist (`call`, `review`, `px`, `pz`), but there is no effect to judge.
- **Rating:** DEAD. The idea is published, and at the team level it is a clean zero. The interval rules out anything bigger than about 2 points on a coin-flip pitch. The bad-ball result is a loose lead only: squeezes may cluster, perhaps because a new pitcher or catcher is losing calls.

## U2: Hitters learn tonight's zone

- **Claim:** When tonight's zone is big, hitters start swinging more at edge pitches as the game goes on. They are protecting against a zone they have now seen.
- **Metric:** For each team in each game, tonight's zone is the surplus called on the *other* team's hitters, minus the umpire's season norm from his other games. That read shares no pitcher, catcher or hitter with the outcome. The outcome is the swing residual on edge pitches (league strike chance 15% to 85%), by inning group.
- **Best alternative:** The umpire's season zone (public on umpire scorecards) and no in-game learning.
- **Prior art:** I found no study of hitters changing swing decisions within a game in response to that night's zone. The nearest is a 2025 Carnegie Mellon student report on pitchers, not hitters [read: https://www.stat.cmu.edu/capstoneresearch/460files_s25/team10.pdf, search summary]. Tango's "implied zone" idea is about hitters shaping calls, the reverse direction [read: https://razzball.com/stat-chat-the-vibe-zone-and-the-vibe-based-swing-decisions/, search summary].
- **Probe (numbers):** 273,403 edge pitches in 4,569 games.
  - Reliability of the read: the two halves of a game agree at r = 0.225 over a whole game.
  - Slope, in swing points per logit of zone: innings 1–3 +0.08 [−0.44, +0.58]; innings 4–6 +0.62 [+0.13, +1.11]; innings 7–9 +0.33 [−0.18, +0.85].
  - Learning contrast (late minus early): +0.27 [−0.43, +1.00].
  - Forecast form (other team's innings 1–3 predicting innings 4–9): +0.15 [−0.07, +0.37].
  - Two-strike edge pitches, innings 4–9: +0.42 [−0.16, +1.10].
  - Seven variants were tried.
- **Trap check:** The night itself. If tracking is off by half an inch tonight, the zone looks big and swings look like chases, with no learning at all. The placebos are not clean. Far-off pitches gave −0.27 [−0.50, −0.02] and heart pitches +0.26 [+0.05, +0.51]. Both should be zero. A calibration shift would move them in the same direction, and these move apart, so the cause is unclear.
- **Judge plan:** 2026 has `ump`, `px`, `pz`, `call`, `desc` and `review`. Use the umpire's original call. Pre-register the learning contrast (innings 4–9 minus 1–3) with the far and heart placebos required to be null.
- **Rating:** MAYBE, leaning dead. The sign is right and nobody has published it. But a true one-standard-deviation zone night (about 0.29 logit) moves edge swings by about 0.2 points. One season cannot see that, and the placebos are dirty.

## U3: The battery's reaction

- **Claim (a), back to the well:** When the umpire gives a strike off the edge, the pitcher and catcher go back to that spot. **Claim (b), giving in:** When a pitcher is squeezed on a clear strike, he comes into the zone more on what follows.
- **Metric (a):** Off-zone takes with a league strike chance of 10% to 50%. Compare those called strikes ("gifts") with those called balls, matched on strike chance. Outcome: the share of that pitcher's next 12 pitches to later same-side hitters that land within 0.6 feet of the spot. Placebo: his previous 12 pitches.
- **Metric (b):** Called balls with a strike chance over 75% ("squeezed") against ordinary near-miss balls (10% to 50%), same count. Outcome: in-zone share of his next six pitches. Placebo: his previous six.
- **Best alternative:** The pitcher's own habit: he was already throwing there.
- **Prior art:** The Carnegie Mellon student report says pitchers repeat the location after a missed strike call, about 1.4 repeats against 1.0 after a correct ball [read: https://www.stat.cmu.edu/capstoneresearch/460files_s25/team10.pdf, search summary]. I did not see a before-the-call placebo in that summary.
- **Probe (numbers):**
  - (a) 16,875 gifts and 53,331 balls. After: +2.07 points [+1.85, +2.29]. Before (placebo): +2.33 [+2.08, +2.59]. First pitch of later trips only: +2.40 [+1.63, +3.00]. The base share is 12.1%.
  - (b) 7,259 squeezes and 41,523 near misses. After: +0.40 points [−0.04, +0.94]. Before (placebo): +0.72 [+0.37, +1.12]. After minus before: −0.32 [−0.99, +0.32].
  - Four variants were tried.
- **Trap check:** Selection by habit. A pitcher who lives at a spot both throws there again and earns the call there. The placebo shows exactly that. The "return" is as big before the gift as after it. The same holds for the squeeze.
- **Judge plan:** None.
- **Rating:** DEAD. Both arms are faked by what the pitcher was already doing. This also suggests the published student result is habit, not reaction.

## U4: The frozen hitter comes back swinging; the robbed hitter does not

- **Claim:** A hitter who takes strike three on a real strike swings more on his next trip to the plate, and chases more. A hitter rung up on a pitch that was really a ball does not change. Hitters can tell their own mistake from the umpire's, and they only react to their own.
- **Metric:** Called third strikes, split by the league strike chance of that pitch. "Fair" is over 65%. "Robbed" is under 35%. Outcome: his swing residual and chase residual on his next trip in the same game, each net of his own season norm. A chase is a swing at a pitch with under a 15% strike chance. Three placebos come built in: his previous trip, the next teammate's trip, and the dose (how clear the strike was).
- **Best alternative:** "No change", plus his season swing and chase rates (public on FanGraphs and Baseball Savant), plus tonight's zone from C11. On a big-zone night a sensible hitter would swing more after being robbed. This claim says the opposite.
- **Prior art:** Pitcher List's swing-mirroring series checked the *next batter's* first-pitch swing after a called strikeout and found no difference. It guessed, without measuring, that a hitter might swing early to avoid another called strikeout [read: https://pitcherlist.com/swing-mirroring-subconscious-cues-influence-batter-decisions/, search summary]. FanGraphs' follow-up pooled all strikeouts [read: https://blogs.fangraphs.com/swing-mirroring-2-eclectic-boogaloo, search summary]. I found nothing on a hitter's own next trip split by whether the call was right.
- **Probe (numbers):** 13,289 fair and 2,593 robbed called third strikes; 9,586 and 1,860 had a later trip.
  - Next trip, robbed minus fair: swing −1.70 points [−2.55, −0.62]; chase −2.18 [−3.78, −0.58].
  - Reliability across seasons: swing −1.59 in 2023 and −1.80 in 2024. Chase −1.61 and −2.73.
  - Previous trip (placebo): swing +0.22 [−0.79, +1.47]; chase +0.66 [−0.78, +2.03].
  - Next teammate's trip (placebo, no batter norm): swing +0.61 [−0.21, +1.59].
  - Dose, next-trip swing against his own norm: +0.36 when the strike chance was under 15%, +1.92 at 15–35%, +2.56 at 65–90%, +3.17 [+2.63, +3.70] over 90%. Chase: +0.03, −0.10, +1.70, +2.42.
  - First-pitch swing, fair minus robbed: +1.93 points [−0.38, +4.16]. Not established.
  - Results on the next trip: no difference found, +2.8 thousandths of a run [−17.7, +21.6]. This is a fact about behaviour, not an edge.
  - Within the same trip (after a bad called strike one or two): no effect, +0.17 [−0.52, +0.90].
  - About ten variants were tried, counting these.
- **Trap check:** Hitter type. Patient hitters take close pitches, so the robbed group chases less by nature. The first run had no batter norm and could not rule that out. With each batter's own norm removed the gap stayed, and his previous trip that night shows no gap. One caution on the levels: every later trip sits above the norm, because first-pitch swings rise through a game. So only the fair-against-robbed gap and the dose are clean, not the "+3 points" on its own.
- **Judge plan:** Primary judge is 2025, which this idea never touched. The source and columns match 2023–24. Pass: next-trip swing gap, robbed minus fair, with an interval that excludes zero and a point estimate of at least −1.0, and the previous-trip placebo interval including zero. Second read on 2026, which has `call`, `desc`, `px`, `pz`, `review`, counts and batter. There, a robbed hitter can challenge, so the robbed group shrinks and changes. Use the fair-only dose (over 90% against 65–90%) as the 2026 test, and check first whether 2026 `px` and `pz` are mid-plate.
- **Rating:** PROMISING. It is small. One season gives a z-score of about 2.5, so the pass mark must stay modest.

## U5: The squat clock and the score

- **Claim:** The longer a half-inning runs, the worse the umpire calls it. Blowouts and two-out counts move the zone too.
- **Metric:** For each take: pitches already thrown this half-inning, pitches already thrown this game, a blowout flag (margin of five or more), and a two-out flag. Outcomes: the surplus, and wrong calls beyond what the league misses at that spot. "Wrong" is judged against the rulebook box at mid-plate.
- **Best alternative:** Archsmith, Heyes, Neidell and Sampat (2021). They show umpires spend attention on big moments, lose accuracy after earlier high-stakes pitches in the same inning, and recover at the break. They control for time elapsed [read: https://www.nber.org/papers/w28922, search summary].
- **Prior art:** Published, as above. "Umpires want to go home" in blowouts is in public writing too [read: screen/C11.md, attack 9].
- **Probe (numbers):** 689,764 takes, with pitcher-game fixed effects.
  - Wrong calls: +0.24 points per 10 pitches into the half-inning [+0.12, +0.36]; +0.16 per 100 pitches into the game [+0.01, +0.26]. The base miss rate is about 8%.
  - Surplus per 10 pitches into the half-inning: −0.25 without fixed effects, +0.21 with them. The sign flips.
  - Blowout: −0.13 points on the surplus [−0.43, +0.11]. Nothing.
  - Two outs: −0.48 points on the surplus [−0.62, −0.36] with fixed effects, +0.04 without.
  - Eight coefficients were read.
- **Trap check:** Managers pull struggling pitchers, and long innings belong to wild pitchers. The sign flip on the surplus shows that trap at work. The accuracy slope survives fixed effects, but it is the published within-inning attention result.
- **Judge plan:** None.
- **Rating:** DEAD. The fatigue part is real but tiny and already published. The blowout zone is not there in 2023–24.

## U6: The crew zone

- **Claim:** The four umpires in a crew share a zone. A crew chief's habits rub off, so a crewmate's zone last night tells you something about tonight's.
- **Metric:** Each game's zone deviation is its surplus minus the plate umpire's season norm from his other games. Pair games by different plate umpires and take the covariance. Crewmates are read from the base-umpire columns.
- **Best alternative:** The park term in C11, which was "same park, next day, different umpire". Crews stay together for a series, so that term could not tell park from crew.
- **Prior art:** I found no study that separates a crew effect from an umpire effect on called strikes [read: search of baseball-reference.com/bullpen/Umpiring_crews and others; none on point].
- **Probe (numbers):** 4,542 games.
  - Same crew, same park, within 3 days: covariance 0.0276 [0.0192, 0.0329] (4,763 pairs).
  - Same crew, different park, within 8 days: 0.0004 [−0.0042, +0.0041] (13,799 pairs).
  - Different crew, same park, within 4 days: 0.0082 [0.0017, 0.0139] (5,390 pairs).
  - Different crew, same park, 5 to 8 days: 0.0080 [−0.0002, +0.0152].
  - Different crew, different park (null check): −0.0003.
  - Levels: an umpire's season zone against his crewmates' average, r = 0.164, on the edge of the shuffle band (±0.16). It was 0.246 in 2023 and 0.065 in 2024.
  - Six variants were tried.
- **Trap check:** The night and the park. Once the crew moves to a new park, crewmates share nothing. So the crew adds nothing.
- **Judge plan:** None.
- **Rating:** DEAD. But it leaves a lesson for C11. The "park" share is mostly a *series* share. A different crew at the same park a few days later keeps only about 0.008 of the 0.028. The rest goes when the visiting team leaves, so it is the two teams' catchers and hitters, or a short calibration spell, not the building. C11's alternative should use earlier games of the same series, and its wording should not credit the park.

## U7: Tonight's sharpness, as a challenge budget

- **Claim:** Some nights an umpire is simply missing more, in both directions. A team that sees it early should spend its challenges freely. That would be who benefits from the 2026 system: the dugout that reads sharpness, not just zone size.
- **Metric:** Wrong calls beyond what the league misses at those spots and counts, per expected wrong call, net of the umpire's season norm. Early (innings 1–3) in one half against late (innings 4–9) in the other half, as in C11's cross-half design.
- **Best alternative:** The umpire's season accuracy (public on umpire scorecards), and Grove's 2021 finding that the pitch mix of a game predicts its accuracy better than the umpire does [read: screen/C11.md]. For the challenge era, Baseball Savant's dashboard already publishes challenge success and runs gained by player and team [read: https://baseballsavant.mlb.com/abs, search summary].
- **Prior art:** Per-game accuracy is published after the fact. I found no in-game forecast of accuracy. Who wins challenges is heavily covered: catchers won 59%, hitters 49% and pitchers 40% in 2026 [read: https://www.ajc.com/news/2026/10/robot-umpires-flip-54-of-challenged-calls-in-abs-debut-as-teams-learn-to-time-appeals/, search summary].
- **Probe (numbers):** 4,568 games. A team's hitters see about 2.3 expected wrong calls in innings 1–3.
  - Cross-half covariance 0.0114 [0.0054, 0.0167]. As a correlation that is 0.042.
  - By season: 0.0085 [0.000, 0.0157] in 2023 and 0.0142 [0.0058, 0.0217] in 2024.
  - Slope of late excess on early excess: 0.016 to 0.032.
  - For contrast, the umpire's *season* excess-miss rate has a split-half r of 0.617 (162 umpire-seasons).
  - Four variants were tried.
- **Trap check:** Noise at in-game sample sizes. A three-inning read is about 4% reliable. Two wrong calls cannot tell you about the next four.
- **Judge plan:** 2026 has `review`, so overturned challenges could be counted. Not worth a judge.
- **Rating:** DEAD. Sharpness is a season trait of the umpire, and that is published. Tonight's sharpness is noise. Unlike zone size (C11), it does not persist within a game.

## U8: The two-strike umpire

- **Claim:** Every umpire shrinks the zone with two strikes, but some shrink it far less. Those umpires ring hitters up, and it is a lasting personal trait.
- **Metric:** For each umpire-season, his surplus on two-strike takes minus his surplus on other counts. The league's own two-strike shift is already in the model, so this is his extra. The same for three-ball counts.
- **Best alternative:** His overall zone size, and the league count effect.
- **Prior art:** Published. Green and Daniels estimated the two-strike bias umpire by umpire, and FiveThirtyEight named individual umpires [read: https://fivethirtyeight.com/features/four-strikes-and-youre-out] [read: https://homepage.divms.uiowa.edu/~dzimmer/sports-statistics/greenanddaniels.pdf, search summary].
- **Probe (numbers):** 162 umpire-seasons with at least 16 games.
  - Two strikes: split-half r = 0.293; 2023 against 2024 r = 0.428 (87 umpires). The spread across umpire-seasons is 0.39 logit, against half-season noise of about 0.31.
  - Three balls: split-half r = 0.052 and year to year 0.054. Noise.
  - Two variants were tried.
- **Trap check:** Already published, which is the trap that kills it. It is also small in a game: about three two-strike edge takes, so roughly 0.15 calls a night.
- **Judge plan:** 2026 has the columns. Two-strike edge calls are the ones most often challenged, so a judge would need the original call from `review`.
- **Rating:** DEAD as a new idea. The trait is real. It could be a known input to a strikeout callout, but it is not ours.

---

## Top 2

1. **U4, the frozen hitter.** It has the survivors' shape. It lives inside a game. It is about how a person reads his own mistake. It carries three placebos, and all three came out right: his previous trip is flat, his teammate is flat, and the effect grows with how clear the strike was. It also dodged the trap that looked most likely to kill it, hitter type, once each batter's own norm was removed. It held in both seasons separately. I found no one who has published it. An adversary's best attacks are power (one season gives a z-score near 2.5) and the 2026 challenge rule changing who counts as robbed. The judge plan answers both: 2025 is untouched for this idea, and the 2026 read uses the fair-only dose. It should be sold as a fact to describe, like C04, since no change in results was found.

2. **U2, hitters learn tonight's zone.** This is a distant second, and I expect an adversary to kill it. It is the only other idea here that is unpublished and has the right sign with a clean cross-half design. Its problems are honest ones: the effect is about a fifth of a point per typical night, and the two placebos are not null. If the lead wants a second umpire idea beyond C11, this is the one to screen. If not, the better use of this lens is the U6 lesson: fix C11's "park" term so it is a same-series term.

**Leads for the lead, not candidates:**

- C11's park share is a series share (U6).
- A pitcher's habit fakes both "back to the well" and "giving in" (U3). Any call-reaction idea needs a before-the-call placebo.
- Clear missed strikes may cluster for one battery (U1, bad-ball arm, −0.127 [−0.220, −0.030]). That is one of two contrasts, so treat it as a hint.
