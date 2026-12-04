# R02 verdict on 2026: PASS (5 of 5 marks)

The judge was frozen at commit a69a8e7f, which includes the build adversary's text-only fixes. r02.py and judge.py are unchanged from their listed fingerprints. The lead ran the judge once, on 2026-12-04, with `python3 poc/analytics-team/pocs/R02/judge.py 2026`, on the 2026 Stats API extract (2,425 games kept). The full output is in `JUDGE-2026.out`.

| Mark | 2026 | Development (2023 / 2024) |
|---|---|---|
| 1. Pitch 1, long minus short sit | −0.63 mph [−0.75, −0.53] | −0.67 / −0.57 |
| 2. Dose slope, per 10 pitches of sitting | −0.247 [−0.273, −0.220] | −0.26 / −0.25 |
| 3. Future-sit placebo | −0.02 [−0.09, +0.08] | −0.02 / −0.00 |
| 4. Past-sit (selection) read | +0.12 [+0.00, +0.24] | +0.15 / +0.13 |
| 5. Pitches 11–20 | −0.09 [−0.16, −0.03] | −0.10 / −0.14 |

**Sit length.** The pitch-1 drop grows with every sit-length bin, from −0.93 mph (9 pitches or fewer) to −1.65 mph (35 or more).

**Secondary reads.**

- First five pitches: −0.50 mph.
- Scoreless sits: −0.51 mph (138 long sits).

**Selection.** Managers send back 3.7 points fewer pitchers after long sits, but the pitchers who do return were not slower in their previous inning (−0.002 mph).

**Plain language.** On a season none of this was built on, a pitcher's first fastball after his own team's long half-inning came in about six-tenths of a mile an hour slower than after a short one. The longer the wait, the bigger the drop, and most of it is gone within ten pitches. It held when nobody scored. It overturns a 2012 Baseball Prospectus column that reported no link. This is a fact to describe, not a run value: the drop is real, but no study found that it costs runs.

**Callout wording.** "He sat for 31 pitches while his side batted. Pitchers usually come out about half a mile an hour slower on the first fastball after a wait that long."
