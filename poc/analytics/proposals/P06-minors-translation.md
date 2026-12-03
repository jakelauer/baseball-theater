# P06. From Triple-A to the majors

**Lane:** development. **Kind:** predicts. **Status:** proposed; blocked on decision D5 (ingest the minors) and on P11's coverage measurement.

**Hypothesis.** Pitch-level and batted-ball measurements from Triple-A say more about a call-up's first major-league season than his Triple-A results do.

**Data.** Stats API feeds for Triple-A in the seasons with tracking; MLB feeds for the debut season.

**Method.** For each player with at least 150 Triple-A plate appearances (or batters faced) and 150 in the majors within two seasons: predict major-league strikeout rate, walk rate and contact quality from (a) Triple-A results only, (b) results plus physical measures (exit velocity distribution, swing decisions by zone, fastball speed and movement, whiff rates by pitch group).

**The test.** Fit on call-ups through 2025, confirm on 2026 and 2027 debuts. Headline: error in first-season wOBA (or wOBA allowed), model (b) against model (a).

**Competitor.** Results-only translation (the classic major-league-equivalent approach) with age and level.

**Kill line.** No improvement on confirm, or the sample of debuts is too small to tell (state the power).

**Effort.** Large: a new ingest (about 2,250 Triple-A games a season), then about two weeks. **Cost:** about 2.5 hours of polite fetching per season per level; storage trivial; about $40 of agent runs.

**Fan value.** High on debut days: BT could say something true about a player most fans have never seen.
