# P08. Do a pitcher's pitches help each other?

**Lane:** pitch physics and sequencing. **Kind:** predicts / explains. **Status:** proposed; low prior.

**Hypothesis.** A pitch's results depend on the rest of the arsenal (speed gap to the fastball, movement separation, shared release point) and on what was just thrown, beyond that pitch's own speed, movement and location.

**What is already known.** The earlier study found tunnelling and "unpredictability" traits repeat but predict results at 0.02 and 0.06. This proposal asks the narrower, better-posed question of pairwise interaction.

**Data.** Pitch-level feed, 2020 on.

**Method.** For each pitch, a baseline expected run value from its own characteristics and the count. Then add: gap and separation from the pitcher's primary fastball; the previous pitch's type and location; release-point distance from the previous pitch.

**The test.** Fit 2020-2024, validate 2025, confirm 2026. Headline: error in run value per 100 pitches at pitcher-season level, with and without the interaction terms; and reliability of each pitcher's "interaction bonus".

**Competitor.** The pitch's own characteristics (a public-style stuff model built in the lab; the published ones are not licensed for reuse).

**Kill line.** Interaction bonus reliability under 0.3 or no error gain on confirm.

**Effort.** Large (about two to three weeks; the baseline model is the work). **Cost:** about $50 of agent runs. Ranked low because the baseline is expensive and the earlier evidence is discouraging.
