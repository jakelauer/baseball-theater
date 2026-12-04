# The idea space: 393 ideas from 14 lenses, clustered

Written 4 December 2026 by the research lead's synthesis step. Source: the four condensed card decks in `poc/analytics-team/merge/cards-{a,b,c,d}.md`, which hold one row per idea. The full idea text is in `poc/analytics-team/ideation/<lens>.md`.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How to read this

- There are 30 themes. Each cuts across lenses. Then come **Meta: the discovery machine** and **Parked**.
- Each bullet is one idea, or several near-duplicates merged on one line with `=`. The best-scoring member is first and bold.
- "Promise" is the condenser's 1 to 5 score from the card decks: the chance the idea is both new and better than the named alternative on this data. It is a harsh scale. Most ideas are 1 or 2.
- Inside a theme, lines run from highest promise to lowest.
- T-codes (T1 to T17) are the first pass's judged tests. X-, S- and MG-codes are the value-discovery study's findings. Ledger codes (A3, H4, J1 and so on) are first-pass ideas written down but not yet tested.
- A line ending "Shortlisted as C07" went forward to `SHORTLIST.md`.

**Coverage check.** Every one of the 393 idea IDs appears exactly once in this file, in a theme, in Meta or in Parked. I checked this with `poc/analytics-team/merge/check_ideas.py`, which reads the IDs from the four card decks and counts each one here. It also checks that every ID named in `SHORTLIST.md` exists. Run it from the worktree root: `python3 poc/analytics-team/merge/check_ideas.py`.

**Two corrections to the decks.** First, one deck scored "the long sit" 4 out of 5, but the value-discovery study already tested it and found clean nulls (X12). I have treated it as tested. Second, one card says game start times are not held. They are, in the Retrosheet game-information file, so that idea is computable.

## The shape of the space, in brief

- About a third of the ideas are in-game state reads. Many are children of the two findings that already passed (strikeouts today, speed today). They are likely to work and unlikely to be new.
- The freshest ground is behaviour: how pitchers, hitters and managers react to results, reputations and each other. It runs on plain columns, so 2026 can judge it.
- The boldest physical ideas (tonight's air, the zone as a box, timing read from the bat) need Statcast columns the 2026 file lacks. Their judge is 2025.
- Season-level traits, matchup sheets, fielding credit and manager value are crowded or already found dead. They are clustered here and mostly left alone.

## Theme 1: Missing bats today: putaway and swing-quality reads

Live reads of whether a pitcher is beating hitters today, built from the pitches that nearly were strikeouts or nearly were contact. They all extend the one in-game finding that passed its test: strikeouts today, not hits allowed, tell you about the rest of the outing.

**Already shown:** The first pass confirmed this family on 2026 (T12, strikeouts short through 12 batters, about 24 points; T10b, whiffs today, about 23 points). A fitted five-part index (T10c) failed. So anything here is a variant on judged ground and must beat T12 head to head, not pitch count.

**Members (20):**

- **MAC-14** Spoil meter (promise 4). Two-strike fouls are the nearest miss to a strikeout. New signal, 28 seasons of pitch strings. *Shortlisted as C01.*
- **OSP-06** False-shot rate today (promise 4) = WRD-05 Whiff quality (3), SPA-23 Near misses (3), MAC-13 Miss distance today (2). Whiffs plus mis-hits, and how far the bat missed. More informative swings per outing than strikeouts alone. *Shortlisted as C01.*
- **NAR-19** Mistake or tip your cap (promise 3) = OSP-11 Blunders and luck debt (2), OSP-25 Luck meter (1). Count the mistakes thrown, not the hits they became. The luck-debt versions repackage ERA minus expected ERA.
- **SIG-27** Wiener-filter read (promise 2) = WRD-16 Surprise in bits (2), OSP-02 Today's performance rating (2), INF-17 Evidence meter (2), MAC-26 Evolved formulas (2). Five ways to reweight the same box-score read. Each is T12 with extra arithmetic, and likely correlates above 0.95 with it.
- **NAR-04** Unforced walk (promise 2) = NAR-03 Leadoff walk as a symptom (2). Walks nobody forced, and the four-pitch leadoff walk, as symptoms.
- **SIG-07** Switch or dial (promise 2) = SIG-18 Audited surprise meter (2). Is form a switch or a dial? Hidden-state models of the outing.
- **INF-09** Pattern lock (promise 2). A pitcher who drops a pitch mid-game.
- **WRD-09** Tipping alarm (promise 2). A lineup whose decisions on one pitch type are too good may know what is coming.
- **NAR-21** Honest no-hit odds (promise 2). Honest odds that a no-hit bid finishes.

## Theme 2: Command today: where the ball is going

Location-only reads of a pitcher's control tonight against his own usual pattern, plus two ideas about how he aims in the first place. None needs a catcher's target.

**Already shown:** The first pass judged speed, whiffs and strikeouts on 2026 but never judged location. The ledger's release-consistency idea (A3) is a cousin and is still untested. This is the freshest in-game ground that 2026's columns can judge.

**Members (11):**

- **INF-18** Command today (promise 4) = NAR-10 Settled-in meter (3), SPA-02 Miss ellipse, live (2). Distance of today's location cloud from his own norm, by pitch type and count. The sharpest version uses the full shape, not just scatter. *Shortlisted as C02.*
- **SIG-08** Bursts of balls (promise 3). Do balls come in bursts beyond what the count explains? Largest sample in the whole deck. *Shortlisted as C02.*
- **FIN-13** Command volatility clusters (promise 3). Miss distance clusters like market volatility. *Shortlisted as C02.*
- **SPA-13** Height tailoring (promise 3). Does a pitcher re-aim for each hitter's height, or throw to one spot for everyone? Nothing like it is published. *Shortlisted as C22.*
- **SPA-03** Drift arrow (promise 2). Which way the whole cloud drifted today.
- **PHY-03** Command in milliseconds (promise 2) = SIG-02 Noise colour of release (2). Split release wobble into timing error and posture error. Release is only measured to about an inch.
- **SPA-01** Aim-point regret (promise 2). Where should he aim, given his own scatter?
- **OSP-04** Second-serve rating (promise 2). Results on must-strike counts. Likely collapses into walk rate.

## Theme 3: Delivery signs and effort: the body inside a game

Reading fatigue from the delivery itself: arm slot, extension, spin per mph, and how close to his ceiling a pitcher is throwing. Most are children of the speed-today finding.

**Already shown:** Speed today against his norm held on 2026 (T10, about 31 points). Adding more physical channels did not help: the fitted stuff index failed (T10c). Every idea here contains T10's signal, so none is fully fresh on 2026, and most need release columns the 2026 file lacks.

**Members (19):**

- **BOD-26** Body pitch count (promise 3) = PHY-04 Mechanics drift (3), SIG-04 Multi-channel change alarm (2). Read the delivery backward into an equivalent pitch count, or as one drift distance. A composite, like the one that failed.
- **SIG-03** Common-mode correction (promise 3). Subtract what every other pitcher in the same game shares before calling one pitcher's speed off. A clean sharpening of T10.
- **BOD-04** Arm slot sag (promise 3) = BOD-06 Extension loss leads (2), BOD-05 Each pitcher's own tell (2). Slot sag, extension loss, and each pitcher's own first tell.
- **BOD-07** Movement per spin (promise 2) = SIG-13 Spin falling from speed (2). Movement per spin and spin per mph as grip fatigue.
- **ECO-20** Effort ratio (promise 2) = BOD-08 Reserve (2), MAC-20 Reserve (2). Reserve: the gap between cruising speed and his own ceiling.
- **NAR-08** Adrenaline dial (promise 2) = OSP-16 Reaching back (2). Reaching back when the moment is big. Already written about publicly.
- **SIG-15** Fatigue time constant (promise 2). Drain within innings and recovery between them.
- **BOD-01** High-effort pitches (promise 2) = PHY-14 Joules thrown (1). Workload in effort units or joules. Likely tracks pitch count above 0.97.
- **PHY-13** Slide-step tax (promise 2). The physical cost of pitching from the stretch.
- **WRD-15** Angry fastball (promise 1). The first fastball after a home run. One pitch is noise.

## Theme 4: Load inside the inning: handling time, the sit and long at-bats

Fatigue and cooling at the scale of one half-inning: pitches thrown with no rest, time spent sitting while his own team bats, and what a long plate appearance costs the pitcher or buys the next hitter.

**Already shown:** The value-discovery study tested the long sit and found clean nulls (X12), and found pitches drained by long at-bats dead as value (S3). The first pass showed a bad inning is partly a bad day (T11, T12). So the sit ideas are not shortlisted, and the survivor is the design that cuts the bad-day leak: foul balls.

**Members (14):**

- **ECO-21** Handling time (promise 4) = BOD-02 Stress inning dose curve (3). Pitches already thrown this inning predict the next batter beyond the game count. Fouls add pitches without adding runners, which isolates fatigue. *Shortlisted as C03.*
- **BOD-03** The long sit (promise 4) = NAR-02 The long sit (2), BOD-19 Sit down, get back up (2), SIG-14 Sit-down tax (1). The long sit, four ways. Refuted at probe level in the earlier study; a 28-season re-run would only firm up a Describe label.
- **BOD-27** Long at-bat tax (promise 2) = NET-09 Long at-bat helps next hitter (2), NAR-16 Grind dividend (2). The long at-bat: who tires, and does the next hitter gain? Folded into the handling-time test as one arm. *Shortlisted as C03.*
- **OSP-23** Pitches gained (promise 2). Golf-style bookkeeping of pitches gained.
- **BOD-17** The pitcher who ran the bases (promise 2) = WRD-17 Winded battery (1). Pitchers and catchers who just ran the bases.
- **BOD-16** Sprint debt (promise 1) = WRD-18 Wasted sprints (1). Sprint debt and wasted sprints. Their own authors expect nulls.

## Theme 5: Workload, recovery, absence and ageing across days

What carries from one day to the next and one season to the next: how fast an arm recovers, what drifts before a pitcher disappears, how skills come back after time off, and what ages first.

**Already shown:** The earlier study found rest, travel and extra-inning hangovers dead as contexts, with a real but tiny mechanism (relievers lose 0.14 mph on back-to-back days, X3). The first pass found a previous outing predicts nothing (T13). Two or three Statcast season-pairs make every ageing idea thin.

**Members (14):**

- **BOD-18** Learned recovery curve (promise 3). Fit how much of each of the last ten days' pitches is still in the arm today. The league curve may beat days of rest.
- **BOD-22** What drifts before an absence (promise 2) = ECO-19 Early warning of collapse (2), BOD-23 The body votes with pitch selection (2). What moves before a long absence. The absence stand-in mixes demotions with injuries, and health wording needs the owner.
- **BOD-24** Rust curves (promise 2). How many outings each sign takes to come back.
- **FIN-25** Short velocity (promise 2) = COG-02 Time-to-decide curve (2). A hitter's slope against fastball speed, as an ageing forecast and as a speed limit.
- **BOD-20** Stamina ages before stuff (promise 2). Stamina ages before stuff.
- **BOD-21** The ageing swing starts early (promise 2). Ageing hitters meet the ball further out front.
- **BOD-09** Travel read through bat speed (promise 2) = BOD-14 Extra-innings bill, per player (2). Travel and extra innings read per player through bat speed.
- **BOD-10** Day game after night game (promise 1). Day game after night game. Its card says start times are not held, but the Retrosheet game-information file is, so it is computable.
- **BOD-25** Season mileage in effort units (promise 1). Season mileage in effort units. A re-dress of the innings-jump rule that already failed.
- **WRD-19** Bat-speed stamina (promise 1). Bat-speed sag late in doubleheaders.

## Theme 6: The hitter's body today: bat speed as a live sign

Bat speed is measured before contact, so luck cannot touch it. These ideas use it as the hitter's version of fastball speed today, and as a fatigue gauge for the one position that squats all night.

**Already shown:** The hitter states tested so far all failed: hot streaks carry 1% (T2) and recent exit velocity carries nothing (T14). But bat speed was one of only two season measures to survive the tournament (T15), and 2026 bat speed has not been used in any test.

**Members (8):**

- **FIN-21** The bat speed tape (promise 3) = COG-09 Is he seeing it today? (3), BOD-11 Hitter freshness (2), NAR-17 Seeing it well today (2). Bat speed, or decision quality, in his first two trips against his own norm predicts his later trips. The hitter's twin of T10. *Shortlisted as C15.*
- **PHY-15** Catcher's legs (promise 3) = BOD-12 The squat tax (3), BOD-15 Time on feet, DH as control (2). A catcher's bat slows with pitches caught tonight and this week. Non-catchers in the same innings are the control. *Shortlisted as C16.*
- **SIG-16** Bat-speed ceiling leak (promise 2). A top bat speed that keeps leaking with no new highs.

## Theme 7: Learning through the order, by dose

The third-time-through penalty is real. These ideas ask what it is made of: replace the trip number with how many of each pitch type this hitter has actually seen tonight, and look for the mechanism in his timing.

**Already shown:** The first pass confirmed the penalty (T7: 13 points second look, 21 third, shrinking to 9 and 13 since 2023) and found no pitcher-specific version (T8). The ledger's pitch-count version (H4) is untested. Nobody has judged a per-pitch-type dose on 2026.

**Members (13):**

- **COG-04** Learning by dose, not by trip (promise 4) = ECO-14 Carrying capacity of a pitch (3), MAC-21 Exposure, not times through (3), WRD-11 Has he shown it yet? (3). Count same-type pitches seen today; a pitch not yet shown should still play as new. Four lenses reached this independently. *Shortlisted as C06.*
- **PHY-23** What the lineup learns (promise 3) = SPA-25 Late tonight (3), BOD-30 Body share of third time through (2). Split the penalty into timing, miss, selection and body fatigue. One version watches whether a hitter who was late catches up. *Shortlisted as C21.*
- **INF-03** Revealed arsenal (promise 2) = GT-10 Establish and withhold (2). Hide a pitch the first time through. Endogenous: a pitch is withheld when it is not working. *Shortlisted as C06.*
- **INF-02** Learn rate (promise 2). A per-hitter learning rate. Likely noise.
- **COG-06** Learning the tell (promise 2) = OSP-20 Exploitability × familiarity (2). Does the penalty grow for pitchers who are easy to read? T8 says probably not.
- **INF-12** Effective arsenal size (promise 1). Effective arsenal size. A transform of the entropy already tested.

## Theme 8: Does the dugout share?

Whether familiarity with a pitcher is personal or passed along the bench, and whether a whole lineup arrives with a plan.

**Already shown:** Not tested before. The first pass's teammate placebo (L2) is the nearest thing. Batter-against-pitcher familiarity carries only 2% (T1), so the prior for big second-hand learning is low, but either answer is new.

**Members (5):**

- **GT-11** Does the dugout share? (promise 3) = INF-23 Dugout information (3), NET-10 Dugout relay (3). Split the penalty into pitches he saw and pitches teammates saw. The pinch hitter (team-seen high, own-seen zero) is the natural experiment. *Shortlisted as C07.*
- **MAC-22** Lineup's plan (promise 3). A lineup that deviates together on first-pitch swings has a plan. Does it pay later?
- **COG-05** Dugout learning (promise 2). Lower-order hitters on their first look at a stranger. *Shortlisted as C07.*

## Theme 9: Outcome bias: what one loud result does to the next choice

Natural experiments on over-reaction. A home run and an equally hard-hit out are the same swing with different luck, so any change in behaviour afterward is a response to the result, not to information.

**Already shown:** The first pass showed single results carry almost nothing (T1, T2), which is what makes over-reaction costly. The earlier study's probes of retaliation and error contagion were nulls (X25), and its respect probe (S25) is the nearest prior work. The matched loud-out design is new.

**Members (14):**

- **FIN-12** Running from a pitch (promise 4) = GT-05 Scared off (4), COG-15 Win-stay, lose-shift (3). Pitchers shelve a pitch after it is homered on, more than after an equally loud out. Then: do hitters profit? *Shortlisted as C04.*
- **COG-18** The fear tax (promise 4) = OSP-17 Heat check (2). After a home run, the hitter is challenged less next time than after an equally loud out. *Shortlisted as C05.*
- **OSP-15** Tilt (promise 3). Tilt after bad luck: a bloop, a missed strike, an error.
- **COG-17** Back to the out pitch (promise 2). Back to the pitch that finished him last time. *Shortlisted as C04.*
- **WRD-14** Plunk hangover (promise 2). After hitting a batter, how long does he avoid the inside edge?
- **COG-11** The oh-fer press (promise 2) = NAR-06 Pressing (2). Pressing after hard-hit outs. Behaviour may move; the outcome is likely null.
- **COG-19** Tilt after a missed call (promise 2). Tilt after a missed call.
- **NAR-14** After the error (promise 2). After an error against after a hit with the same runners.
- **NAR-23** Take after a four-pitch walk (promise 2). The first pitch after a four-pitch walk.
- **WRD-28** Spooked by the wild pitch (promise 1). Spooked by the wild pitch. A tiny cell.

## Theme 10: The league's book: how a player is treated as a signal

Thirty clubs have private models. How they choose to pitch a hitter, and how hitters choose to take against a pitcher, leaks what those models believe. These ideas read that leak and ask whether it leads results.

**Already shown:** The earlier study refuted lineup protection through zone rate (X18). The season-level tournament found hitter traits crowded (T15). Neither tested treatment as a leading indicator within a season, and all of it runs on columns the 2026 file has.

**Members (11):**

- **SPA-04** League fear map (promise 3) = FIN-15 The fear index (3), ECO-05 The found hole (3), OSP-10 Market rating (table image) (3), WRD-07 League fear index (2). Where and how carefully the league pitches him, against what the same pitchers do to everyone else. Five lenses, one idea; the location-map version is richest. *Shortlisted as C08.*
- **GT-15** Reputation lag for pitchers (promise 3) = GT-14 Fear gap (3). Reputation lag: hitters keep taking against a pitcher's old wildness, and pitchers keep fearing a hitter's old power. *Shortlisted as C09.*
- **GT-12** League's book on a new hitter (promise 2). How long the book on a rookie takes to settle.
- **ECO-06** First-pitch arms race (promise 2) = GT-08 First-pitch reaction game (2). The first-pitch arms race.
- **ECO-16** Keystone hitters (promise 2). Hitters who change what the man ahead of them is fed. Protection, revisited.

## Theme 11: Count paths and pitch-to-pitch sequencing

Every public count statistic treats 1-2 as 1-2 however it was reached. These ideas test whether the path matters, and whether the previous pitch's speed and height pull the next swing.

**Already shown:** Pitch-mix entropy and tunnelling were dead or weak in the earlier study (X5, X6). The ledger's sequencing ideas (B2, B3, B4) are untested. The path question itself has not been judged, and 28 seasons of pitch strings give it huge power at league level.

**Members (19):**

- **COG-12** Path twins at the count (promise 3) = MAC-15 Path to the count (3). The same count reached by two whiffs or two fouls leads somewhere different. League effect first; a player trait is unlikely. *Shortlisted as C10.*
- **COG-07** Timing and eye-level anchors (promise 3) = SIG-11 Hitter memory kernel (2). How much the last pitch's speed and height anchor this swing.
- **OSP-26** Pressing (promise 3). After an inside-high pitch, does the contact point move?
- **SIG-22** Eye-level wave (promise 2) = SPA-14 Displacement surface (2). The arrow from the last pitch to this one.
- **WRD-06** Foul tells (promise 2) = GT-06 Swing reader (2), GT-07 Batter counter-move (2). A foul shows early or late. Does the battery follow the tell, and does the hitter correct?
- **PHY-24** Closing in (promise 2). A shrinking swing error within the at-bat.
- **SIG-09** Rhythm in sequencing (promise 2) = WRD-08 Zip score (2), GT-04 Over-switch tell (1). Rhythm, compressibility and over-switching. Surprise has not paid in any earlier test.
- **GT-16** Bluff externality (promise 2). A wrong-count off-speed pitch buys safer fastballs later.
- **GT-23** 0-2 waste audit (promise 2). The 0-2 waste pitch as a best response.
- **WRD-13** Unwritten-rules audit (promise 2). How often unwritten habits are obeyed, and what they cost.
- **OSP-09** Pitch plus-minus (promise 1). On/off value of having shown a pitch.
- **INF-20** Decisive pitch (promise 1). Weight each pitch by the outcome information it resolved. Count run values already do this.

## Theme 12: Reading the swing: timing, guessing and bat path

Bat tracking shows where and when the bat met the ball. These ideas turn that into a readout of what the hitter was timed for, whether he guesses or reacts, and how much a pitcher disrupts him.

**Already shown:** Nothing here was tested before; the columns start mid-2023. Season-level versions meet the tournament's crowded ground (T15, T16). The readout's validity is unproven and takes carry no bat tracking. None of these columns is in the 2026 file, so 2025 is the only judge.

**Members (22):**

- **GT-01** Guess readout (promise 3) = INF-25 Fooled meter (3). Infer the guess from contact depth; score how fooled each swing was.
- **SIG-12** Measured timing error (promise 3) = PHY-07 Timing error in milliseconds (2), OSP-07 Beaten for pace (2). Credit the pitcher for the early or late contact he causes, in milliseconds. *Shortlisted as C21.*
- **MAC-18** Timing adjustability (promise 3) = SPA-24 Timing plane (2). How far a hitter's contact point slides per mph.
- **WRD-04** Flinch file (promise 3). Flinches: very slow, aborted swings forced by a pitcher.
- **NAR-18** Late on the heater (promise 2). Late on the fastball today. *Shortlisted as C21.*
- **COG-08** Guessers and reactors (promise 2) = GT-02 Guess versus react hitters (2), INF-05 Guess hitters and react hitters (2). Guessers and reactors. Rests on surprise mattering, which it has not so far.
- **PHY-06** Signed miss (promise 2). Signed vertical miss on every swing.
- **PHY-09** Plane match (promise 2) = SPA-26 Plane match (2), PHY-17 Geometric hole map (2). Match the bat's plane to the ball's path.
- **PHY-16** How many swings (promise 2) = SPA-22 One swing or two (2). How many swings does he have?
- **PHY-02** Per-hitter decision clock (promise 2). Late break measured after each hitter's own commit point.
- **PHY-21** Where he stands (promise 2). Where he stands, and whether he moves mid-game.
- **PHY-20** Heavy ball (promise 2). Is there a heavy ball? A truth test with a likely null.
- **GT-22** Two-strike trade (promise 1). The two-strike trade of bat speed for contact.

## Theme 13: Deception at release and pitch physics

What a hitter can and cannot see: release-point tells, the gap between where a pitch looked headed and where it went, and movement that does not come from spin.

**Already shown:** This is the crowded stuff job. The first pass's five-part index failed (T10c), the season tournament found nothing for pitchers (T16), and tunnelling predicted whiffs at about 0.06 in the earlier study (X6). Release columns are not in the 2026 file.

**Members (9):**

- **INF-04** Release tell (promise 2) = MAC-16 Tell meter (2), SIG-21 The tell (2), OSP-14 Tipping index (2). How well release alone gives away the pitch type, per pitcher and per game.
- **PHY-12** Straight-line guess (promise 2) = COG-03 Who reads spin (2). Does the swing follow where the pitch looked headed, or where it ended?
- **PHY-05** Seam-made movement (promise 2). Seam-made movement.
- **PHY-25** Speed kept (promise 2). Fastballs that keep their speed.
- **COG-28** Choice, aim and stuff (promise 2). Split run value into stuff, choice, aim and luck.

## Theme 14: Pitch choice as a game: mix, calls and who decides

Game-theory checks on the pitch mix, and attempts to credit whoever chose the pitch.

**Already shown:** Pitch-mix entropy was refuted (X5), a catcher's pull toward the fastball was a trait with no result effect (S18), and pitch-type matchups were inconclusive (T9). Marginal value of a pitch is not identified from chosen usage, which undercuts most of this theme.

**Members (10):**

- **GT-03** Indifference gap (promise 2) = OSP-12 Indifference gap (2), OSP-13 Usage-efficiency curve (1), ECO-15 Equal pay for every pitch (1). At the right mix, the fastball and the best secondary pay the same. A gap may be selection, not slack.
- **COG-16** Does he know what is working? (promise 2). Does he change his mix for the right reason: shape today, not luck?
- **INF-11** Who calls the game (promise 2) = SIG-10 Catcher sequence fingerprint (2). The catcher's share of pitch choice. Electronic calling hides who decides.
- **NET-21** Catcher's book (promise 2) = FIN-20 Game-plan alpha (1), OSP-21 Pitch-call loss (1). Credit calls that aim at a hitter's weakness. Stands on matchup sheets that carry weakly.

## Theme 15: Familiarity with a look: twins, novelty and exposure

Familiarity may attach to a look (slot, speed, shapes), not to a name. These ideas count a hitter's exposure to similar pitchers or similar pitches, and ask how much a pitcher depends on being new.

**Already shown:** Familiarity with one named pitcher carries only 2% (T1), and opponent-by-opponent schedule effects were dead in the earlier study. Unpredictability on the pitcher's side failed (X5). Exposure counted across look-alikes, on the batter's side, has not been tested.

**Members (12):**

- **NET-15** Twin exposure (promise 3). First meeting, but he has seen men like him. The farthest-twins placebo keeps it honest. *Shortlisted as C17.*
- **ECO-01** The rarity dividend (promise 3). A pitch is worth more when its shape is rare in this batter's last 30 days.
- **ECO-17** Naive prey and novelty decay (promise 2) = INF-24 Secrecy dependence (2), NAR-09 Book-on-him clock (2). How much each pitcher depends on being unseen. Collinear with age and survival.
- **ECO-04** Immune memory (promise 2) = WRD-12 Herd immunity (2). A hitter's learning rate against a pitch shape. Exposure is cut off at 2023.
- **ECO-03** Series succession (promise 2) = NET-16 Yesterday's twin and hangover (2). Yesterday's starter looked like today's.
- **GT-13** Series book (promise 2). Solved by game three of the series?
- **ECO-09** Exposure-moving platoon split (promise 2). A platoon weakness that grows when he has seen few lefties lately.
- **ECO-08** Rare prey (promise 2). A pitcher against a style of hitter he rarely faces.

## Theme 16: Matchup models, platoon and the hitter's diet

Models of who beats whom, and attempts to separate a hitter's skill from the pitches he happened to be fed.

**Already shown:** A pitcher's own platoon split is real (T6, carry 12 to 16%). A hitter's is weak (T5). Pitch-type matchup was inconclusive and changed sign (T9). So the room is on the pitcher's side and for players with no history yet.

**Members (12):**

- **PHY-22** Geometric platoon split (promise 4). Forecast a new pitcher's platoon split from his slot and how his pitches approach each side, before the sample exists. *Shortlisted as C14.*
- **NET-01** Neighbour-pooled matchup (promise 2) = OSP-01 Glicko pitch-duel ratings (2). Low-rank or chess-style matchup ratings. Near-copies of T9 for judging purposes.
- **SPA-05** Map-overlap matchup (promise 2) = NAR-11 Ownership counted in pitches (2). Location-map overlap, and ownership counted in whiffs. Third and fourth variants of the same weak family.
- **ECO-13** Diet luck (promise 2) = FIN-01 Pitch factor model and alpha (2). Diet luck: his line re-weighted to a league-average pitch diet.
- **ECO-12** Niche breadth of a hitter (promise 2) = NET-22 Matchup-proof hitters (1). How many kinds of pitcher or pitch he can handle.
- **FIN-07** The lineup as a portfolio (promise 1) = FIN-08 The bullpen's unhedged risk (1). The lineup as a portfolio, the bullpen's unhedged risk.
- **NAR-20** Good pitching versus good hitting (promise 1). Good pitching against good hitting.

## Theme 17: The handoff: contrast between pitchers

A reliever may gain when he looks nothing like the man he replaced, and lose when he overlaps. The clean part is the split between batters who saw the outgoing pitcher and those who did not.

**Already shown:** The ledger holds the team-season version (I2), untested. Public pieces on speed contrast exist. The saw-him-or-not design is new.

**Members (5):**

- **COG-29** The visual diet (promise 3) = ECO-02 Niche overlap at the handoff (3), NET-17 Handoff contrast (3), INF-26 Contrast (2). Change of look at the pitching change, for batters who saw both. Four lenses, one test. *Shortlisted as C18.*
- **WRD-02** Someone else's hole (promise 1). Landing in someone else's hole on the mound. Likely below detection.

## Theme 18: Tonight's zone, and the zone in three dimensions

The strike zone a fan is told about is a season average on a flat plane. These ideas measure the zone this umpire is calling tonight, and the pitches that are strikes at the front of the plate but not the back.

**Already shown:** The earlier study built a season zone fingerprint per umpire (S9) and measured the 2026 challenge system (ABS1 to ABS10). The ledger froze two cousins for later: pitcher-umpire fit (J1) and which pitch shapes lose called strikes under challenges (J2). The 2026 challenge system changes what a call means, so 2025 is the cleaner judge.

**Members (12):**

- **MAC-17** Tonight's zone by the third inning (promise 4) = WRD-23 Umpire's opening bid (3), SIG-19 Umpire's wandering zone (2), SPA-12 Breathing zone (2). Learn tonight's zone from innings 1 to 3 and forecast later calls, beyond the umpire's career tendency. *Shortlisted as C11.*
- **PHY-10** Zone as a box (promise 4) = SPA-09 Three-dimensional strikes (3). The zone is a box. Which pitch shapes clip the front but miss the middle, and are they called? *Shortlisted as C12.*
- **PHY-11** Umpire's seeing depth (promise 2) = SPA-10 Umpire corner radius (2). Each umpire's seeing depth and corner squareness.
- **COG-13** Learning the umpire (promise 2) = SIG-20 Zone relearning gain (2). How fast hitters adjust to a generous call.
- **COG-14** Does the battery take the gift? (promise 2) = ECO-22 Habitat fit: pitcher and umpire (2). Does the battery go back to the spot that got the gift? A near-copy of ledger J1.

## Theme 19: Umpires and catchers: biases, framing shape and fatigue

Per-umpire and per-catcher traits beyond a single accuracy or framing number.

**Already shown:** League-level umpire biases are published, and the earlier study's umpire and framing work covers the season level. Per-umpire traits here are mostly thin cells, and the 2026 challenge system weakens every one as a 2026 test.

**Members (12):**

- **NET-05** Umpire frameability (promise 3) = NET-06 Framing spillover (2). Which umpires can be framed, and does a good framer's zone leak to the other side?
- **SPA-11** Catcher bulges and battery fit (promise 3). Framing as a shape, matched to where each pitcher works the edge.
- **INF-07** Umpire channel capacity (promise 2) = INF-08 Umpire side channel (2). Umpire accuracy and side-channel bias in bits.
- **COG-20** Umpire sequence fingerprint (promise 2) = WRD-24 Makeup call (2). Sequence biases and the makeup call. League effects are already published.
- **BOD-28** The umpire's legs (promise 2) = WRD-22 Getaway-day zone (2), COG-21 Umpire vigilance (1). Umpire fatigue, blowouts and getaway days.
- **BOD-13** Receiving fade (promise 1) = SIG-28 Battery pulse (1). Catcher receiving fade over a game and over consecutive days.

## Theme 20: The air, the ball, the light and the park

Physical conditions measured from the game itself, not from a weather report.

**Already shown:** The earlier study found weather real but immaterial as a hitter context (X26: 0.03 runs per game per degree), and directional park factors dead. Nobody has measured tonight's drag from tonight's pitches at game level.

**Members (7):**

- **WRD-01** Ball of the day (promise 4) = PHY-01 Tonight's air (3). Every pitch is an air-density probe. Estimate tonight's drag from innings 1 to 3 and forecast fly-ball carry for the rest of the game. *Shortlisted as C13.*
- **FIN-02** Beta to the run environment (promise 2). How much each hitter moves with the run environment.
- **WRD-03** Twilight strikeout map (promise 2). A twilight strikeout map by park and clock time.
- **OSP-24** Course fit (promise 2) = SPA-21 Wall-profile fit for movers (1). Fit a hitter's batted balls to a new park. Mostly published already.
- **WRD-20** Wet-ball index (promise 1). Spin and command in wet games.

## Theme 21: Rallies, momentum and folk claims

Is a rally the pitcher failing or the lineup rolling? Plus a handful of broadcast sayings put to a fair test.

**Already shown:** The first pass showed results so far today predict the rest of a pitcher's outing (T11), so much of a rally is the pitcher. Clutch carries nothing (T3). Error contagion was a null in the earlier study (X25). The pitching change as a lever has not been pulled.

**Members (9):**

- **NET-18** Rally after pitching change (promise 3) = NAR-13 Pitcher or lineup? (3). After a run of baserunners, compare the next batter against the same pitcher and against a fresh one. What survives the change is the lineup's share. *Shortlisted as C19.*
- **FIN-09** Tail risk: the blow-up inning (promise 2). Blow-up innings beyond what his own rates produce.
- **NAR-01** Rally anatomy (promise 2). Split an inning's runs into earned contact, sequencing and luck.
- **NAR-05** Two-out letdown (promise 2). The two-out letdown.
- **NET-04** Insider effect (promise 2) = NAR-22 Revenge game (1). The revenge game and the insider effect. Expected nulls with debunk value.
- **OSP-22** Shutdown inning truth test (promise 1). The shutdown inning.
- **NAR-07** Ace against ace (promise 1). Ace against ace.

## Theme 22: Playing to the score and the state

How players change when the scoreboard changes, and whether standard run values miss part of the state.

**Already shown:** Clutch splits carry 0 (T3). The earlier study found coasting: bat speed moves with the score (X22). So behaviour shifts are likely real and personal value claims are likely not.

**Members (9):**

- **FIN-19** Risk-shifting when behind (promise 3) = OSP-08 Asking rate (2), NAR-12 Swinging for the walk-off (2). Hitters swing harder when trailing late or with a walk-off in reach. Who does it, and does it pay?
- **NAR-15** Pitching to the score (promise 2) = GT-28 Blowout honesty (1). Pitching to the score.
- **FIN-10** A hitter's option value by state (promise 2) = WRD-26 Lineup pointer value (2). Run values that know the exact state and where the batting order stops.
- **FIN-06** Starter volatility and team fit (promise 1). Starter volatility and team fit.
- **INF-06** Shock value (promise 1). The rarest nights, in bits. Describe-only by design.

## Theme 23: Runners: threat, throws and spying

The running game after the 2023 rules, the value of a fast runner who never goes, and what a runner on second can see.

**Already shown:** The earlier study found deterrence worth little (A17) and refuted sign relay from second at probe level (X25). Step-offs without a throw are not coded in Retrosheet, so disengagements are undercounted. The 2026 columns carry no pickoff throws, so 2025 is the judge.

**Members (14):**

- **GT-17** Two-throw game (promise 3) = INF-21 Burned looks (2), SIG-24 Steal hazard (2). The two-throw game: steal attempts and success by pickoff throws already used.
- **COG-26** Runners who pick the pitch (promise 3) = SPA-27 Revealed lead (2). Runners who pick the pitch to run on, and leads read from the throws they draw.
- **FIN-26** The threat premium (promise 3) = GT-18 Legs tax on pitch selection (2). The threat premium of a fast runner who stays put.
- **GT-09** Second-base peek premium (promise 3) = COG-27 The spy on second (2), WRD-10 Second-base spy (1). The spy on second, priced by the arrival of electronic pitch calling. Refuted at probe level before; the 2022 and 2023 rule changes confound it.
- **WRD-29** Stall tell (promise 2) = MAC-23 Pitch after the throw-over (2). Since 2023 a throw-over is scarce, so one may signal trouble. Pre-2023 seasons are the placebo.
- **GT-19** Bunt threat (promise 2). The bunt threat opens holes.
- **PHY-19** Advancement margin (promise 1). Advancement margin. Savant does it with real tracking.

## Theme 24: Managers: hooks, leverage and the bullpen

What trips the hook, who gets the big moments, and a win probability that knows which relievers are rested.

**Already shown:** Manager value, closer quality and deployment were dead or tiny in the earlier study (MG2, MG3, X28), and bullpen hangover had no measurable team cost (X3). No manager table is held. The ledger's hook idea (G2) is untested.

**Members (9):**

- **OSP-05** Bullpen resources (promise 3). Win expectancy that knows tonight's fresh arms.
- **COG-24** The manager's hook fingerprint (promise 2) = FIN-24 The hook as an option (2), SIG-23 Manager as detector (2), WRD-25 Win-rule tax (2). The hook as a fingerprint, as an option, and bent by the win rule at five innings.
- **FIN-22** Who gets the leverage (promise 2) = INF-22 Manager's script (1). Who gets the leverage, and how scripted the choice is.
- **NET-20** Panic index (promise 2). Panic after a blow-up. Regression alone lowers the next entry's leverage.
- **GT-21** Platoon moves priced right (promise 2). Platoon moves priced with the real split.

## Theme 25: The lineup card as inside information

A manager sees health, batting practice and private tracking. Where he bats a man, and whether he plays him, is a price that may move before the results do.

**Already shown:** Lineup order and platooning were dead as value in the earlier study. Nobody tested the slot as a signal about the player. It needs only who batted where, which the 2026 columns give.

**Members (3):**

- **FIN-14** The lineup slot as a price (promise 3) = ECO-18 Range contraction (3). A move up the order, or a shrinking role, that his results do not explain. *Shortlisted as C20.*
- **COG-25** The lineup card as a belief (promise 2). How much a manager believes in the hot hand, read from who starts. *Shortlisted as C20.*

## Theme 26: Fielders, positioning and spray

Where balls go, where fielders stand, and credit for plays that take two men.

**Already shown:** The value-discovery study covers fielding and baserunning credit at length: fielders' stable credit is not shared by teammates, batter speed dominates double plays, and the funnel effect is bounded under one run. Hit locations in the held data are coarse. This is the earlier study's ground, so nothing here is shortlisted.

**Members (13):**

- **SPA-15** Steering matrix (promise 3) = SPA-16 Is the shade right? (1). Predict spray from tonight's pitch locations, then grade the shade.
- **GT-20** Shade-proof hitters (promise 2) = INF-13 Spray entropy (2). Shade-proof and predictable hitters.
- **SPA-19** Hold radius (promise 2). The throw distance inside which runners stop trying.
- **SPA-20** Funnel index (promise 2) = NET-19 Pitcher trusts his fielders (2). Do pitchers funnel balls toward, or pitch differently in front of, their best fielders?
- **PHY-18** Infield race (promise 2). Infield exchange-and-throw time from close races.
- **NET-12** Tag man (promise 2). Credit the tag man on caught stealings. Selected on the outcome.
- **NET-11** Keystone learning curve (promise 1). A keystone pair's learning curve.
- **NET-14** Centre fielder's shadow (promise 1). The centre fielder's shadow.
- **SPA-17** Open acreage (promise 1). Open acreage between fielders. Likely circular.
- **WRD-21** Scorer's fingerprint (promise 1). The official scorer's lean. Moves records, not outcomes.

## Theme 27: Pairs, clubhouses and how things spread

Whether skills and habits pass between teammates, and whether a pair is more than its two members.

**Already shown:** The earlier study refuted a club effect on breakouts. Pair designs carry built-in survivorship: bad pairs get split. Two Statcast season transitions across 30 clubs give almost no power.

**Members (5):**

- **NET-03** Battery learning curve (promise 2). A pitcher and catcher improve together with shared batters faced.
- **NET-08** Pitch spread through a staff (promise 2) = ECO-23 Pitch contagion inside a club (1). A new pitch spreads through a staff.
- **NET-02** League-graph resistance (promise 2). League-graph distance as a trust weight.
- **NET-07** Approach contagion (promise 1). A patient newcomer changes his teammates' approach.

## Theme 28: How the league evolves

League-level dynamics: what is rising, what is over-used, and who is ahead of the trend.

**Already shown:** Not player measures, and the 2023 rule changes break most time series. Three Statcast seasons are too few for the cluster ideas.

**Members (5):**

- **ECO-24** The Price equation (promise 2). Split any league trend into players changing, playing time shifting, and players arriving or leaving. An identity, so it always computes.
- **OSP-18** Meta tracker (promise 2). Pick rate against value for every pitch-location-count cell.
- **ECO-10** Arsenal species (promise 1) = ECO-11 Invasion curve and overshoot (1). Arsenal species, and new pitch shapes that overshoot.
- **ECO-07** League predator and prey (promise 1). Predator and prey between league rates.

## Theme 29: Hitter decision traits at season level

Season-long descriptions of how a hitter chooses and where his holes are.

**Already shown:** This is the crowded ground the first pass warned about. The 210-measure hitter tournament kept only bat speed and top-end exit velocity (T15), two-strike contact added nothing (T17), and public decision measures already split selectivity from aggression.

**Members (7):**

- **COG-01** The eye and the trigger (promise 2) = SPA-08 Decision-boundary mismatch (2). Split swing choices into the eye and the trigger; measure where his swing region and pay region disagree.
- **INF-19** Recognition bits (promise 2). Pitch recognition read from behaviour on edge pitches.
- **COG-10** Noise audit for hitters (promise 2). How much his swing criterion wobbles from game to game.
- **SPA-06** Holes counted (promise 2) = SPA-07 Damage-zone migration (2). Count his holes; track his damage zone with two strikes.
- **INF-10** Compressible hitter (promise 1). The rule-bound, compressible hitter.

## Theme 30: Persistence, slumps and change: how long anything lasts

For each trait, at what time scale does a departure from normal last, and when has a player actually changed? This decides which window any callout may quote.

**Already shown:** The first pass found outcome streaks revert (T2), a previous outing predicts nothing (T13), and the third-time penalty has shrunk over the years (T7). The ledger froze a change-detection proposal for 2027 (P05, K2). A full map of persistence by trait and horizon does not exist.

**Members (13):**

- **FIN-04** Term structure of persistence (promise 3) = SIG-01 Half-life table (3). A table of half-lives: for each signal, the window at which it trends and the window at which it snaps back. *Shortlisted as C23.*
- **FIN-03** Fundamentals lead price (promise 3) = FIN-05 Slump types and recovery clocks (2). Physical breaks predict; results-only breaks revert. Slumps sorted by what else moved.
- **SIG-06** Season change points (promise 2) = SPA-30 Transport distance (2). Detect the game he became a different pitcher. A near-copy of the frozen P05.
- **MAC-10** Half-life registry (promise 2). In-game decay and year-over-year shrink of every fact. *Shortlisted as C23.*
- **INF-01** Truth meter (promise 2). Bits of true talent in a stat line. A re-expression of reliability.
- **SIG-17** Lead-lag ladder (promise 2). Which physical signals lead which results, and by how many starts.
- **FIN-11** Each hitter's fair spread to xwOBA (promise 2) = MAC-24 Estimator disagreement as a trait (2). Each hitter's own fair gap to expected numbers.
- **MAC-25** Synthetic twin for change claims (promise 2). A synthetic twin for every claimed change.
- **FIN-23** A personal forgetting rate (promise 1). A personal forgetting rate. Marcel is hard to beat.

## Meta: the discovery machine

Ideas about how the system keeps inventing, tests itself and stays honest. Most are processes, not measures. Three clusters are runnable now and went to the shortlist: the decay fits, the claim compiler with its decision auditor, and the planted-truth gate. One warning applies to every generator here: the first pass's 420-stat tournament produced the chance rate and nothing else, so a generator earns its place only if it can first rediscover the known live facts and reject the known dead ones.

### Decay and trust (2)

- **OSP-03** Volatility atlas (promise 3) = FIN-16 The arbitrage clock (3). Fit each skill's best forgetting rate, and forecast each known effect's size next season from its own decay. Both are runnable now and feed the half-life table. *Shortlisted as C23.*

### Claim and decision engines (7)

- **GT-25** Indifference auditor (promise 3). A standing list of mixed decisions. Each season, test whether both options pay equally. Better than the failed tournament because every node carries a predicted direction. *Shortlisted as C24.*
- **NAR-24** Claim compiler (promise 2) = WRD-30 Cliché mill (2). One grammar for every broadcast saying: after TRIGGER, SUBJECT does OUTCOME over WINDOW. A Describe-or-Expect table is a product either way. *Shortlisted as C24.*
- **COG-32** The path-twin engine (promise 2) = COG-33 Ideal-observer gap miner (2). Search for identical states reached by different histories, and for the contexts where real decisions stray most from the best choice.
- **GT-26** Reaction-function miner (promise 2) = NAR-26 Unsaid-truth miner (2). Mine every action-and-reaction pair, and every state no saying covers.

### Honesty machinery (12)

- **MAC-03** Decoys and planted truths (promise 3) = MAC-04 Placebo twin (2). Every batch carries decoys and planted effects of known size, and every candidate ships with a placebo twin. This is what makes a null mean something. *Shortlisted as C24.*
- **SIG-05** Alarm ledger (promise 2) = FIN-18 The lab as a fund (2), MAC-02 Yearly false-discovery budget (1). A running false-alarm budget for live detectors and for the lab as a whole.
- **MAC-05** Novelty meter (promise 2). A novelty meter: how much of a candidate a library of public stats already explains.
- **MAC-09** Three-era replication (promise 2). Keep only what is found separately in three eras.
- **INF-14** Every callout in millibits (promise 2) = MAC-06 Bits per plate appearance (2), NAR-25 Grade the labels (1). One currency for every measure: bits saved on the next plate appearance. Then grade the trust labels as forecasts.
- **INF-15** Compression tournament (promise 2). Keep a measure only if it shortens the description of the season.
- **MAC-07** Forecast the machine (promise 1). Score the proposers on their own stated odds.

### Generators and grammars (12)

- **MAC-01** Template grammar (promise 2) = BOD-31 Dose-response factory (2), COG-31 The bias grammar (2), OSP-19 Translation grammar (1). Grammars that generate candidates in the one shape that has passed: an actor's signal today against his own norm, over a short horizon.
- **SIG-26** Filter bank (promise 2) = SPA-28 Shape factory (2), WRD-32 Assumption inverter (2), PHY-27 Unit-aware generator (1). Filter banks, shape descriptors, unit-free combinations and flipped assumptions. Season-level versions face the same wall as the failed tournament.
- **BOD-33** Day-one curves (promise 2). When a new tracked column appears, fit its fade, recovery and ageing curves on day one.
- **ECO-25** Selection gradients (promise 2) = ECO-26 Vacant niches and model zoo (1), NET-25 Matchup-map coordinates (1). Traits the league under-rewards, empty trait space, and matchup-map coordinates fed back to the tournament.

### Residual miners (10)

- **MAC-08** Residual factor mining (promise 2) = FIN-17 Statistical matchup factors (1), MAC-19 Residual twins (1). Factor the residual tables for unnamed axes; find twins by how the baseline misses them. Likely to rediscover platoon and times through the order.
- **SIG-25** Whiteness test (promise 2) = MAC-12 Surprise clustering (2), SPA-29 Spatial residual scan (2), WRD-31 Discard audit (2), INF-16 Excess-surprise atlas (1). Scan residuals for structure along every key, cell, region and unused column. Five versions of the first pass's residual atlas.
- **NET-23** Interaction atlas (promise 2) = PHY-26 Conservation chain (2). An atlas of pair effects across 100 role pairs, and a chain of physics joints whose residuals are ranked each year.

### Natural experiments (5)

- **WRD-33** Natural-experiment almanac (promise 2) = BOD-32 Shock finder (2). A standing almanac of rule changes and schedule shocks used as switch tests.
- **NET-24** Arrival-shock miner (promise 1) = GT-27 Adaptation speed after rule changes (1). Arrival shocks and adaptation speed after rule changes. Too few events for power.
- **MAC-11** Swap simulator as referee (promise 1). A swap simulator as referee. Its own detection floor is likely too high.

## Parked

Set aside for data we do not hold, or because the design cannot be tested fairly. 9 ideas.

- **BOD-29** Tempo as fatigue (promise 1) = COG-30 Thinking time on the mound (1). Tempo and thinking time on the mound. They need per-pitch timestamps, which exist only in the locked 2026 feed, so nothing can be developed before judging. Revisit with 2027 as judge.
- **COG-23** The challenge as an eye test (promise 2) = COG-22 Do umpires learn from overturns? (1), GT-24 Challenge reserve effects (1). Challenge-system behaviour: umpires learning from overturns, calls when a side has no challenges left, and the challenge as an eye test. All must be developed on locked 2026 data that the earlier challenge study already read. The fair judge is 2027.
- **PHY-08** Matchup flight time (promise 1). Matchup flight time. Contact depth is measured from the hitter's body, not the plate, so the quantity cannot be recovered. This is its author's own kill condition.
- **NET-13** Relay man (promise 1). The relay man. Who relayed is recorded only when an out was made, so the measure is selected on its outcome, and there are only a few hundred plays a season.
- **SPA-18** Throw-distance frontier (promise 1). Throw-distance frontier. Infield hits often lack the infielder's location, so the failures are missing from the data.
- **WRD-27** Lob lab (promise 1). The lob lab. A handful of swings per hitter against position players, in blowouts where hitters coast.

## Counts

- In themes: 336
- In Meta: 48
- Parked: 9
- Total: 393
