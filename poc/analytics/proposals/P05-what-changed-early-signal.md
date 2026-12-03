# P05. What changed for him: the early-signal watch

**Lane:** development and pitch physics. **Kind:** predicts. **Status:** proposed. Evidence so far: grade C from the earlier study (velocity up or a new pitch by 31 May predicted the rest of the season beyond early results: +5.4 and +3.6 runs per 180 innings, one held-out season).

**Hypothesis.** A weekly scan for physical changes (fastball speed, a new pitch, pitch-mix shift, bat speed, pulled-air rate) flags players whose results are about to move, before the results show it.

**Data.** Pitch-level feed, current and prior season. Bat speed is Savant-only (private repository).

**Method.** Each Monday, compare each player's last 30 days with his prior-season norm on a fixed list of physical measures; flag changes beyond a pre-set size. Freeze the rule in March.

**The test.** On the unplayed season: do flagged players out-perform (or under-perform) their projection for the rest of the season by more than unflagged players with the same early results? Headline: rest-of-season runs per 180 innings (pitchers) or per 600 plate appearances (hitters), flagged minus matched unflagged.

**Competitor.** Early-season results themselves, plus a Marcel-style projection.

**Kill line.** Interval includes zero on the confirm season, or the flag adds nothing once early results are known.

**Effort.** Medium: about a week, mostly the matched comparison. **Cost:** code only; one analyst run and one adversary run (about $15).

**Fan value.** High: "his fastball is up 1.4 mph on last year" is a callout and a player-page note with a known expectation attached.
