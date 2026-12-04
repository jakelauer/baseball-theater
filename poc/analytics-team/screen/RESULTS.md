# Pre-screen results

There are 27 candidates: the 24 on the shortlist plus 3 substitutes. Each went to its own adversary, an agent told to kill it fairly. Verdicts are in the `C<nn>.md` files in this folder, and the lessons learned are in `NOTES.md`.

**Survived (4), all with changes:**

| ID | Candidate | What survived |
|---|---|---|
| C04 | Running from a pitch | After a home run, the pitcher uses that pitch type about 4–5.5 points less over his next 15 pitches than after an equally hard-hit out. A fact to describe, not an edge. |
| C06 | Has he shown it yet? | The first look at a pitch type tonight gets about 6 more whiffs per 100 swings. The other-type placebo is null. |
| C11 | Tonight's zone by the third inning | Early innings forecast later calls beyond the umpire's career. It is mostly the umpire (cross-half design), about a fifth the park, and needs shrinking. Judge: 2026, using the original call. |
| C15 | The bat speed tape | Bat speed tonight against his teammates adds a little to his results so far. Judge: 2025, because 2026 has no bat tracking. |

**Killed (23):** C01, C02, C03, C05, C07, C08, C09, C10, C12, C13, C14, C16, C17, C18, C19, C20, C21, C22, C23, C24, and substitutes C25, C26, C27. The most common causes:

- **Already published (9).** Examples: path to the count, from Carleton 2017; zone as a box, from Lang 2013; platoon from geometry, from Cross 2015; the league fear map, from Arthur 2014–15.
- **The measure was noise** (split-half reliability under 0.1 at in-game sample sizes).
- **A hidden mechanism faked the effect.** The traps found:
  - pitchers adapting to early whiffs;
  - managers pulling struggling pitchers;
  - the night itself (park, calibration, the opposing starter);
  - batter experience;
  - Statcast's front-of-plate height plane;
  - unequal "equally hard-hit" comparison groups.
- **Too little power.** One season's interval was wider than the claimed effect.

**Leads found while killing, not yet candidates:**

- **Measure called-pitch height at mid-plate** (from C26). This is a methods upgrade worth about 72e-4 log loss per take at the top edge. It is the plane umpires and the 2026 system use.
- **A tracking-calibration monitor from pitch drag** (from C13). Domes show large, repeatable game-to-game drag swings with no weather, which points to calibration drift.
- **The starter's own first-pitch zone rate tonight** (from C27). It co-moves within a game, and needs testing against first-pitch strike rate and T12.
- **The two-class "own norm" rule** (from C23). Speed and spin use a half-life of 2–3 starts; everything else uses a slow fade.
- **A shared negative-control and planted-effect module for the harness** (from C24), built with real negative-control events.
- **A top-edge release-height effect of about 3–6 points on mid-plate coordinates**, as a seed for J2 (from C26).
