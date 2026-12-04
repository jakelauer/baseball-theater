# C11 verdict on 2026: FAIL ((a) passes, (b) fails)

Frozen before the run (see the git log for each POC's final freeze commit); run once by the lead on 2026-12-04, after one aborted start that printed no output (pocs/JUDGE-RUN-LOG.md). Full output: JUDGE-2026.out. Every gate passed: the umpire was taken from the feed for all 2,429 games; the challenge reconciliation was 1.0; 5,686 MJ overturns and 1,255 play-level overturns were flipped back to original calls.

**(a) Tonight's zone persists across batteries.** PASS. Cross-half covariance 0.057 [0.036, 0.079], 0.87 of same-half; development was 0.060–0.068.

**(b) The early read improves the forecast of late edge calls beyond the umpire's career.** FAIL.

- The gain was 1.79e-4 per call, with an interval of [−0.26, +3.78]e-4 that crosses zero. Development gains were 3.9–5.0e-4.
- The ratio to the career gain was 0.16, against a floor of 0.15. The leg that failed is the interval.
- On final calls, (b) also fails (0.57e-4).

**Placebos.** All clean:

- next series game: −0.014;
- same venue on other days: +0.006;
- the umpire's next game: −0.004;
- the same night at other venues: +0.002;
- the doubleheader partner: below the primary.

**Plain language.** On 2026 the game-night zone was still real: the calls one team's pitchers got early carried over to the other team's pitchers late. But knowing the early innings no longer measurably improved the forecast of later edge calls beyond the umpire's career habits.

The likely reason is the challenge system. Its first season shrank the game-to-game spread and the gain, and the gain had already been falling from 2023 to 2025.

So: "tonight's zone exists" can be described, but "the third inning tells you the rest of the night" isn't proven. It is not a forecast callout.
