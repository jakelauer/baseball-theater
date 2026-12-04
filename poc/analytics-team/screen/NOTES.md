# Notes from earlier screens (read before probing)

- `$LAB/unified_*` has no `zone`, `description`/`call` or score columns. `$PITCH` (Statcast 2023–2025) has them, and so does the 2026 statsapi extract (score can be rebuilt from `rbi` plus the events).
- **The 2026 zone changed.** FanGraphs reports:
  - a shorter top of the zone;
  - a change in how Statcast lists the zone;
  - edge calls shifting under the challenge system.

  Any 2026 judge that involves the zone or called pitches needs scrutiny [read: https://blogs.fangraphs.com/where-are-2026s-extra-walks-coming-from/].
- **2023–2025 and 2026 come from different sources.** 2023–2025 locations come from Savant and 2026 from the Stats API, so check that their scales line up before judging on 2026.
- **Watch the memory cap.** A full-season pitch frame with many columns can reach 3 GB. Read only the columns you need, and cast to float32 or category.
- **Typical power.** One season gives about ±13 wOBA points on a tercile gap for rest-of-outing outcomes. Set pass marks per standard deviation, and check them for power.
- `retro_pa_residuals.parquet` has no plate-appearance key and does not line up row-for-row with the Retrosheet plays CSVs; join on gid+batter+pitcher+order carefully or rebuild from `$WARDATA/events`.
- Managers pull struggling pitchers, so pitch count or depth in game is a selection variable: it can flip signs of in-game effects. Control for it or match on it.
- The shared baseline sets 2023 residuals to zero, so "fit on 2023-2024" with residuals is really 2024 only.
- Savant `plate_x`/`plate_z` are at the FRONT of the plate through 2025; 2026 ABS zone uses mid-plate, and 2026 `px`/`pz` may be mid-plate. Check before any 2026 location-based judge.
- `sz_top` drifts up across 2023-2025 (3.358 -> 3.407 -> 3.436 ft) while the top-edge called-strike rate falls; top-edge tests fit on earlier years are biased on later ones.
- Before any outcome test of an in-game "today" measure, check split-half reliability within game; several today-measures have r < 0.05 at 12 batters and are pure noise.
- **Pitcher adaptivity fakes exposure effects.** Pitchers throw more of whatever got whiffs early (one whiff raises that pitch's share of the rest of the outing by about 3 points). Any "looks/exposure -> fewer whiffs" slope is partly selection. Control for that pitch's whiff rate so far tonight, run a different-pitch-type placebo, and prefer instruments set before the game (e.g. handedness of earlier batters). This applies to C06 and C17 too.
- **Don't burn the judge.** A screen that runs the primary test on the planned judge season spoils it (C11 did on 2025, so its judge moved to 2026). Probe on dev seasons only.
- **2026 has NO bat speed or swing length.** The 2026 fetch never read them, so `unified_2026.bat_speed` and `swing_len` are NaN by construction. Anything needing bat tracking is judged on the 2025 fallback (develop on 2023–2024).
- **The night is a confound.** Park, tracking calibration, heat and the opposing starter move everyone's readings and results together. For "tonight" measures, compare a player against his teammates that night, and run a night-average placebo.
- **2026 fill rates** (from parquet metadata null counts, no values read): `hc_x`, `hc_y`, `dre`, `xwoba`, `bat_speed` and `swing_len` are 0% filled; `woba` 25.5% (PA-ending rows); `la`/`ls` 17.4% (batted balls). A 2026 judge must build run value from a frozen 2025 run-expectancy table, and has no spray or xwOBA unless the 2026 feed is re-fetched (Stats API hitData has coordinates; about 2.4 hours at the polite rate).
- **Default "own norm" rule (from C23):** fastball speed and spin use a half-life of 2–3 starts; every other trait uses this season plus last, shrunk to the league, fading with a half-life of about 30 games. Never use "last 5" for a rate. Bat tracking starts July 2023.
- **Negative controls must share the confounding** (from C24). Random "same player, other game" decoys understate false alarms about twentyfold. Use real events no hypothesis names (a leadoff single, a strikeout with nobody on) as negative controls, with calibrated p-values.
- **Freeze the comparator.** Comparing against the state before an event versus after it can flip a label's sign.
- **Planted effects test power, not bias.** Recovering a planted shift proves nothing about confounding.
- **The 2026 extract has pitch events only.** No wild pitches, passed balls, steals, pickoffs, mid-plate-appearance caught stealings or most errors.
- **Umpires call at mid-plate** (from C26). For called-pitch work on 2023–25 Statcast, rebuild height at mid-plate from the 9-parameter path (release_pos_*, vx0/vy0/vz0, ax/ay/az) instead of using front-of-plate `plate_z`. It improves a top-edge call model by about 72e-4 log loss per take and matches the 2026 and challenge-system plane. This applies to C11.
- **Cross-day familiarity is tiny** (from C17 and C25). Familiarity with a look across games is roughly 20 times smaller than within one game (C06, about 6 whiff points). Require a future-diet placebo to be null, not just smaller. Stop spending substitutes on cross-day exposure.
- **Full 2026 feeds are being fetched** (started 2026-12-04) into `$LAB/../data/statsapi_raw_1_2026/<game_pk>.json.gz`, raw and git-ignored, about 2.4 hours to finish. A `DONE` file appears when complete. These carry the nine-number pitch path, hit coordinates, non-pitch events, substitutions, fielders, challenge detail and umpires. Judge code may extract from them. Development code must not open them.
- **Platoon is a hidden selection.** Substitutes, relievers and pinch hitters are chosen for the platoon edge, so key any substitute comparison on pitcher-game and platoon.
