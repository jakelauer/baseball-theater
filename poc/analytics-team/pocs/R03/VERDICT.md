# R03 verdict on 2025: FAIL, by 0.03 points on one placebo margin

The judge was frozen at commit 745d72a4. The lead ran it once, on 2026-12-04, with `python3 poc/analytics-team/pocs/R03/judge.py 2025`. The full output is in `JUDGE-2025.out`.

| Condition | 2025 | Needed | Met? |
|---|---|---|---|
| Fill rate of exit speed on fouls | 0.874 | ≥ 0.80 | yes |
| Fouls with no exit speed vs soft fouls | −0.97 | within ±2 | yes |
| **Primary: loud minus soft** | **−5.30 [−7.10, −3.51]** | ≤ −4.0, upper end < 0 | **yes** |
| Placebo B (two pitches back) | +1.06; gap to primary −6.36 | within ±2; gap ≤ −4 | yes |
| **Placebo B2 (two back matches one back)** | −1.34; **gap −3.97** | within ±2; gap ≤ −4.0 | **no, by 0.03** |
| Loud minus medium | −2.82 [−4.54, −1.09] | upper end < 0 | yes |
| Medium minus soft | −2.62 | ≤ 0 | yes |
| Night negative control (reported) | +0.41 | within ±2 | clean |

**What the evidence says.** The reaction is there on 2025, about the size development found:

- The primary is −5.3.
- The pitch-class splits are all negative.
- The seven-bin dose climbs from −2.7 to −9.4 at 105 mph and up.
- The night control is clean.

The rule fails only because B2 came out at −1.34. B2 is the guard the build adversary added for a "battery mixing more" confound. Its gap to the primary was 3.97 points, against a required 4.0.

So a confound worth up to about 1.3 points can't be ruled out at the margin the rule demands. The frozen rule is binding, so this is a FAIL. It is recorded as a near miss: the effect looks real, but this test did not prove it to the standard set in advance.

**Two describe-only reads:**

- After a soft foul, repeating the pitch yields more strikeouts and whiffs on the next pitch.
- After a loud foul, repeating it shows no gain or loss.

**Plain language.** After a two-strike foul ball that's smoked, pitchers are less likely to throw that pitch again: about five points less than after a weak foul, and more the harder it was hit. The 2025 season showed it again. But the strict pre-registered check against a lookalike explanation missed its margin by three-hundredths of a point, so by our own rules it doesn't count as proven. It is a strong lead, not a confirmed fact.
