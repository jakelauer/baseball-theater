# P11. How much data is there? A coverage probe

**Lane:** data estate. **Kind:** measurement. **Status:** proposed; cheap; should precede decision D5.

**Question.** For each level the Stats API serves (majors, Triple-A down to rookie ball, spring, winter and international leagues) and each season: how many games, and what fraction of pitches carry speed, location, movement, spin and batted-ball tracking?

**Method.** One schedule request per level and season; then five randomly chosen game feeds per level-season (a few hundred requests in all, one per 3.5 seconds, about half an hour). Record field coverage and bytes per game.

**Output.** A coverage table and a storage and fetch-time estimate for "everything", so the owner's "maximise how much data we have" has a number on it before anything is ingested.

**What this run already measured.** Majors, 2026: 2,429 final regular-season games, about 0.82 MB a game raw, about 100 MB a season once reduced, 3.75 seconds a game.

**Effort.** Half a day. **Cost:** none.
