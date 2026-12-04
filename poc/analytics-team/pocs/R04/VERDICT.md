# R04 verdict on 2025 and 2026 pooled: PASS

Frozen before the run (see the git log for each POC's final freeze commit); run once by the lead on 2026-12-04, after one aborted start that printed no output (pocs/JUDGE-RUN-LOG.md). Full output: JUDGE-2025-2026.out. The 2026 gates passed: all 2,429 game files parsed, distance and coordinates were 0.999+ filled, and the matched events came to 1.05 times Savant's 2025 count.

| Read | Result | Pass mark |
|---|---|---|
| **Pooled next trip, home run minus equally struck fly out, swing rate before two strikes** | **−2.86 [−4.85, −0.82]**, 4,853 events | ≤ −2.0, interval below 0 |
| 2025 | −2.45 [−5.37, +0.67] | negative |
| 2026 | −3.24 [−5.99, −0.49] | negative |
| Previous-trip placebo, pooled | −1.02 [−3.12, +1.11] | covers 0 |

**Describe reads.**

- S4: next trip minus all earlier trips tonight is −1.17 [−4.29, +1.97].
- S5: the previous-game placebo is −0.17. Next trip minus previous game is −2.40 [−4.62, −0.19].

**Honest size.** The judged effect is smaller than in development: −2.9 against −4.0. Some of it may be a level difference, not a change. The previous-trip placebo leaned −1.0, and S4 shrinks to −1.2. The cleanest read, next trip against his previous game, is about −2.4.

**Plain language.** Take two fly balls hit just as hard and in the same direction. One clears the fence and one is caught. The hitter whose ball went out swings about three points less often in his next trip, even though he's thrown slightly better pitches to hit. It passed on two seasons none of it was built on. The size is about two to three points, and part of it may be the kind of hitter, so describe it gently.

**Prior work.** Yashiki (2025) used the same lucky-home-run comparison for managers' decisions. The hitter's own reaction is new here.
