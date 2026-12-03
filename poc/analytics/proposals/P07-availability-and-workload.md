# P07. Availability: workload, fade and time missed

**Lane:** durability and ageing. **Kind:** predicts. **Status:** proposed, with an owner question attached.

**Hypothesis.** A pitcher's within-game and game-to-game drift (fastball speed fade, release point wander, longer times between pitches) predicts missed time and performance decline beyond age, past injured-list history and pitch counts.

**Data.** Pitch-level feed (speed, release position, spin); the Stats API transactions endpoint for injured-list placements.

**Method.** Features are trailing 30-day drifts against the pitcher's own season norm. Outcome 1: an injured-list placement within 30 days. Outcome 2: change in performance over the next 30 days.

**The test.** Fit through 2024, validate 2025, confirm 2026 and the unplayed 2027. Headline: discrimination (area under the curve) and calibration against the competitor.

**Competitor.** Age, prior injured-list stints, innings and pitch counts, days of rest.

**Kill line.** No gain in calibration on confirm. Expect a small effect: the public literature finds velocity drops informative but weak `[memory]`.

**Effort.** Medium to large (about two weeks). **Cost:** about $30 of agent runs.

**Owner question before any of it.** This is about real people's health. A fan site saying "this pitcher looks like an injury risk" is a different kind of statement from a batting split. Suggested limit: use it only to describe workload and fade as facts ("his fastball has lost 1.5 mph over his last five starts"), never to publish an injury forecast about a named player.
