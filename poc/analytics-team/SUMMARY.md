# The analytics team: summary

Written 4 December 2026 to be listened to. The full plan is PLAN.md in this folder. Each test has its own folder under pocs, with its frozen rules and its verdict.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## What you asked for

You asked for new, inventive ways of calculating and combining statistics that reveal something about players, tied to real outcomes, and explained better than any alternative. You wanted as much data as possible and, in your words, an intelligent superpower. For this round you asked for super creative ideation, with a big team if that is what it takes.

## What the team was

The first pass was one agent checking its own work. This time it was a real team, in stages.

Fourteen Fable agents each took one lens, such as physics, the body, finance, game theory, or just plain weird. Together they wrote 393 ideas. Four Opus agents condensed them. One Fable agent sorted them into thirty themes and picked the best twenty-four.

Then came the adversaries. Twenty-seven Opus agents each got one idea and one instruction: kill it, fairly. Twenty-three ideas died. Nine of those were already published by someone else. Others turned out to be noise, or were faked by something hidden, like managers pulling pitchers who are struggling.

Every kill became a written rule. We call that the trap list. A second round of five Fable agents read the trap list first and wrote forty more ideas. Seven of those were screened and five survived. So the survival rate went from four in twenty-seven to five in seven. That jump is the machine learning from its own failures.

Builders then turned the survivors into nine tests, using older seasons only. Each test was checked in two ways:

- A fresh agent rebuilt it from the written description alone, without seeing the code.
- Another agent read the code and tried to prove the result was an accident.

Seven of eight code checks found something to fix before judging. Then every test was frozen in git, with its pass mark, before anyone opened the season that would judge it. The lead ran each judge once.

To give the judges more data, all of the 2026 game feeds were fetched again, in full, every field.

## What was found

Four tests have been judged. Two passed and two failed.

**The long sit.** Passed on 2026, on all five of its marks. When a pitcher's own team bats for a long time, his first fastball back is slower. After a half inning of twenty-eight pitches or more, it comes in about six-tenths of a mile an hour slower than after a short one. The longer the wait, the bigger the drop. Most of it is gone within ten pitches. It held even when nobody scored. A 2012 Baseball Prospectus column had reported no link, so this overturns a published result. It describes what happens. No study found that it costs runs.

**Running from a pitch.** Passed, with an asterisk. After a pitch is hit for a home run, the pitcher throws that kind of pitch less over his next fifteen pitches. That is compared with a ball hit just as hard that was caught. On 2025 it passed cleanly, though only just. On 2026 it passed the main test, but one safety check was not clean: the other team's pitchers also threw a little less of that pitch type that night. So part of the drop is something shared in the game, not the home run. The honest size is about three points, not four. That is roughly one pitch in thirty. And it does not help or hurt him. It is behaviour, not an edge.

**The bat speed tape.** Failed on 2025. The idea was that a hitter's swing speed early tonight, compared with his teammates, predicts his later at-bats. The direction matched, but the effect could not be told apart from chance. His swing speed from yesterday told about as much. No forecast, no callout.

**The loud foul.** Failed on 2025, by three hundredths of a point. With two strikes, after a foul ball that is smoked, pitchers repeat that pitch about five points less often than after a weak foul. The harder it was hit, the less they repeat it. The 2025 season showed that again. But one strict check against a lookalike explanation missed its margin by a hair. The rule was frozen in advance, so it is a fail. I would call it a strong lead, not a confirmed fact. We did not loosen the rule after looking, and we should not.

One more honest note. Both passes are facts about how pitchers behave. Neither one predicts runs. The team has not yet confirmed a new forecast that beats the best public number.

## What is still being judged

Five tests are frozen and waiting on the full 2026 data.

**The first look.** A hitter seeing a pitch type for the first time tonight swings at it less, and misses more when he does swing. [PENDING: C06]

**Tonight's strike zone.** What was called in the first three innings forecasts the later calls, beyond the umpire's career habits. It is partly the umpire and partly the day at that park. This is the one test of a true forecast. Its pass mark was lowered after development and before judging, and the write-up says so. [PENDING: C11]

**The next-meeting retreat.** A batter who hit a ball hard sees less of that pitch type the next time he faces that pitcher. The harder he hit it, the less he sees. [PENDING: R01]

**The wall lottery.** Take two fly balls hit the same. One clears the fence, one is caught. The hitter who got the home run swings less in his next trip, even though he is thrown slightly better pitches to hit. [PENDING: R04]

**Swinging teaches.** A hitter who swung at a pitch type earlier tonight misses it less later than one who only watched it. This test has a low chance of passing even if it is true, and we said so in advance. [PENDING: R05]

## What it means for callouts

The trust labels from the first pass still fit, with one addition.

**Expect** is for facts that carry forward. Nothing new has earned that label yet.

**Describe** is for true behaviour with a measured size. The long sit and the retreat both go here. A callout could say: "He sat for thirty-one pitches while his side batted, and pitchers usually come out about half a mile an hour slower after a wait that long." Or: "He has gone away from the slider since that homer, three of his last fifteen pitches, down from his usual five."

The rules for these:

- Quote the player's own counts from tonight.
- Name the league habit as a league habit.
- Never promise an outcome.

The loud foul gets a new label, **lead**. It is not shown to fans until a fresh season confirms it. The bat speed forecast goes on the avoid list.

## The decisions I need from you

Seven are still open from the first pass.

One. May research data live in files beside the product database?

Two. Which repository holds the lab?

Three. May callouts carry trust labels?

Four. A budget for the lab, and whether it sits inside the monthly AI cap.

Five. Do you want Triple-A? It would roughly double our recent tracked pitches and give us a second league to judge on.

Six. Any paid outside source?

Seven. For each area, what is "better" for: the moment, player evaluation, or credit?

Five are new.

Eight. Should we keep every raw game feed, whole, from now on? Trimming the 2026 data too early cost us a judge season for several ideas.

Nine. Is a describe fact worth a callout? Both passes are that kind.

Ten. How strict should we be on near misses? My plan keeps the loud foul as a fail and tests it again on 2027.

Eleven. Should the full team run every off-season, or a leaner version?

Twelve. Should the next round chase forecasts, or more behaviour facts? Behaviour facts survive more easily. Forecasts are closer to what you asked for.

## What it would cost

[COST: lead to fill]

## What comes next

1. Run the five pending judges, once each, and fill in the gaps above.
2. Add this run's traps to the list.
3. Re-register the loud foul for 2027.
4. With your answers, freeze everything that survives before opening day 2027, and let that season be the judge. No one can tune on games that have not been played.
