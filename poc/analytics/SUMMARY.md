# The analysis machine: summary

Written 3 December 2026 to be listened to. The full plan is PLAN.md, the ranked proposals are in the proposals folder, and each proof of concept has its own write-up.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## What you asked for

A way to hold as much data as we lawfully can, and a standing machine that keeps inventing new ways to measure players, and keeps only the ones that explain real outcomes better than what already exists.

## What the machine is

It is a lab with six parts. A data store that holds every lawful source, versioned. A shared layer of building blocks, so every study counts a plate appearance the same way and cannot peek at the future. An idea engine that produces testable ideas all year, some by a mechanical generator and some by language-model agents working from different angles. A test harness that makes each idea write down its test before seeing the data, counts everything that was tried, and compares every idea with the best public number. An adversary, a separate agent whose only job is to break results. And a registry that keeps winners, re-tests every one of them each year, and retires the ones that stop working.

The key design choice is that the season that has not been played yet is the judge. Everything is frozen in March and scored in November. No person and no model can tune on games that have not happened.

One thing to know about how this was made. The brief was for a lead agent directing a team. The tool for starting other agents was not available in this session, so one agent did all of it. That means every result here was checked only by the agent that produced it, and none should be treated as final until someone else rebuilds it.

## What was actually run

I built a small working version and used the 2026 season, which no earlier study had touched, as the judge. I fetched all 2,429 games of it from MLB's own feed, politely.

First finding. Most of the facts fans are shown do not carry forward. On 1.8 million plate appearances the lab had not seen, a hitter's history against a pitcher carried about two percent of its face value. A hot streak carried one percent. Clutch splits carried nothing. Splits with runners in scoring position, and home and away splits, disappeared once the comparison was made fairer. These are true as history and nearly worthless as a reason to expect anything.

Second finding. A few facts do carry. The third time through the order is real, about twenty points of batting value, though it has shrunk to about thirteen since 2023. A pitcher's own platoon split is real. A hitter's own platoon split mostly is not.

Third finding, and the most interesting. How a pitcher is doing today tells you something about the rest of his outing, and it is his strikeouts that tell you, not his hits allowed. A pitcher who is short of his usual strikeouts through a dozen batters goes on to give up about twenty points more than one who is ahead of them. How many hits he has allowed adds almost nothing. His previous outing adds nothing. This was written down as a test before the 2026 data was read, and 2026 confirmed it. His fastball speed today, against his own normal, also held up on 2026.

What failed. My planned headline, a blended score of five signs of a pitcher's stuff, failed its test on 2026, and the write-up says so. A matchup measure based on pitch types was inconclusive. And a tournament of 420 automatically generated season statistics found nothing new: for pitchers, nine looked significant where chance alone gives eight, and none survived. For hitters, only bat speed and top-end exit velocity survived, which Baseball Savant already publishes.

That last result is the machine working. It also shows where the room is. Season-long player numbers are crowded. What happens inside a game, and how much of a popular fact is actually true, is open ground.

One caution worth hearing. The pitcher finding was misread four times in one afternoon before it settled, once by forty percent, once as being about the lineup instead of the pitcher, and once as barely existing. Each wrong reading looked like a finding. That is the case for a separate adversary.

## How this helps callouts

Each kind of fact gets a trust label. Expect, for facts that carry, with their real size. Describe, for facts that are true but predict nothing, so they are worded as history and never as a forecast. This costs nothing to run and serves what you said you want: interesting, and true.

## What it would cost

This session was one agent on Claude Fable, roughly twenty to forty dollars by my estimate. Running the machine for a season is about four hundred to five hundred dollars at a standard setting, about one hundred and fifty at a lean one, and fifteen hundred or more with weekly deep runs and the minor leagues. Computing is close to free. Storage is a few dollars. These are estimates, not measurements.

## Decisions I need from you

One. May research data live in files beside the product database, outside the Workers, exported from what Baseball Theater already stores? That needs an architecture decision record.

Two. Which repository holds the lab, given your direction that Savant work lives in the private one?

Three. May callouts carry trust labels, so that history is never worded as a forecast?

Four. A budget for the lab: lean, standard or heavy, and whether it sits inside the hundred dollar monthly AI cap or beside it.

Five. Do you want Triple-A? A small probe found full pitch tracking there from 2022 on, about 2,200 games a season. It would roughly double our recent tracked pitches and is the only way to say something true about a player on the day he debuts.

Six. Do you want any paid outside source, such as betting lines to compete against? The plan assumes none.

Seven. For each area, what is "better" for: understanding the game in the moment, evaluating players, or assigning credit? The same finding gets tested and worded differently for each.

## What I would do next

Have a separate agent rebuild the two strongest findings from raw data. Freeze them, and the trust labels, before opening day 2027. Then let the 2027 season judge them.
