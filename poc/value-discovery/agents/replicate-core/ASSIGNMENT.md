# Independent replication of the headline WAR test (clean-room)

**Clean-room rule: you must NOT read any file under `poc/war/` except `poc/war/REPORT.md`, and must NOT read the prior study's derived data** (`$WARDATA/events/`, `credit/`, `*.parquet`, `*.csv` at the data root, logs). Do not read other agents' folders. You may use only the raw inputs: `$WARDATA/retrosheet/*plays.zip` (and `gameinfo.zip`), and the register. The point is an independent implementation from the written specification, so that agreement means something. Do not read `poc/war/results/` until your own numbers are final and written down; then compare.

Task. From REPORT.md sections 2-4 (the spec), re-implement the core claim:
1. Per season 1998-2025, from that season's plays: 24-state run expectancy, event linear weights (season-average dRE per event type).
2. Three WAR designs at player level, as REPORT.md 3.2 and 3.5 describe them, as faithfully as the text allows (where the text is ambiguous, choose the most natural reading, write down the choice, and where cheap test the alternative):
   - "ours, sequencing-neutral" (every event at average value on both sides of the ball; balls in play split pitcher/fielders by phi=0.465 of the pot; baserunning to runners);
   - "FanGraphs' design" replica (batters at linear weights; pitchers FIP-like: K, BB, HBP, HR only; fielders their plays-made rating);
   - "Baseball-Reference's design" replica (batters at linear weights; pitchers all runs allowed, less team fielding).
   A simple location-free plays-made fielding rating is acceptable; describe yours.
3. The other-half test of 4.3: deal games at random into halves A and B within each team-season (seeded; at least 4 splits), WAR rates from A times playing time in B, summed by team, versus the team's BaseRuns + PythagenPat expected wins in half B. Ballast (shrinkage toward replacement) and the intercept/slopes fitted on 1998-2014 only; score RMSE in wins per 162 on 2015-2025 excluding 2020; paired bootstrap over team-seasons for the differences between designs. Do the **raw BaseRuns target** first (this is the must-have). Then, if time allows, a park-neutral target with your own simple park run factors.
4. Conservation: check that in your "ours" version the players' credited runs sum to the team's linear-weight run value on both sides.

Report: your error per design, the paired differences with 95% intervals, and THEN the comparison to the report's numbers (9.20 / 9.19 / 8.99 raw target; differences −0.21 and −0.19): does the ordering replicate? does the size? If not, your best diagnosis of why (list every spec ambiguity you hit). Also report anything in the spec that looks wrong or circular to you. Budget your compute: 5.3M plays is fine in pandas if you load only needed columns season by season and cache compact per-player-game tables in your scratch folder; keep to 1-2 cores.
