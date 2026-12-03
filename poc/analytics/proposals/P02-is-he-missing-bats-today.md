# P02. Is he missing bats today? A live read on the pitcher

**Lane:** in-game state. **Kind:** predicts. **Status: run.** Write-up: `../poc-live-stuff/RESULT.md`.

**Hypothesis.** How a pitcher looks and fares today, against his own norm, says how the rest of his outing goes, beyond pitch count, time through the order and his season quality.

**Data.** Retrosheet 1999-2025; pitch data 2023-2025; 2026 from the Stats API.

**What was tested, and what happened.**

| Test | Pre-registered? | Result on unseen data |
| ---- | --------------- | --------------------- |
| A five-part stuff index (speed, whiffs, strikes, balls, contact allowed), weights fitted on 2024 | Yes, for 2026 | **Failed**: 7 points (−7, 24) |
| Results so far today (wOBA against expectation) | Yes, as a Retrosheet replication | **Passed**: 36 points (30, 41) on 690,287 plate appearances; 21 (14, 29) in close games with every control; a model-free rebuild gives 20 (10, 31) |
| Strikeouts so far today against his and the batters' rates | Yes, for 2026 | **Passed**: 24 points (6, 40); placebo −4 |
| Fastball speed today (in P01) | Yes | 31 points on 2026 (12, 47) |
| His previous outing | Post hoc | Nothing: 5 points (−2, 11) |
| Hits and walks allowed so far, strikeouts held fixed | Post hoc | Little: 4 to 6 points, intervals include zero |

**Competitor.** Pitch count or batters faced, look number, role, results so far; placebos for the day's conditions (the other side) and for the lineup (teammates).

**The finding in one line.** It is the strikeouts, not the hits: a pitcher who is short of his usual strikeouts through a dozen batters gives up about 20 points of wOBA more from there on than one who is ahead of them, and how many hits he has allowed adds almost nothing.

**Evidence grade.** B for strikeouts-so-far and results-so-far (pre-registered, passed, rebuilt without a model; the adversary was the same agent). X for the stuff index as fitted.

**To finish.** An independent rebuild; a 2027 freeze of the two simple measures; a stuff index refitted on three seasons as a fresh pre-registration. About $25 of agent runs.

**Fan value.** High, and immediate for callouts: it replaces "he's been hit hard" (weak) with "he isn't missing bats" (real).
