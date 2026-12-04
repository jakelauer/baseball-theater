# C15 verdict on 2025: FAIL

The judge was frozen at commit 2f49a0bb. The file hashes are in that commit's log. It was run once, unchanged, by the lead on 2026-12-04, with the command `BT_C15_JUDGE=1 python3 poc/analytics-team/pocs/C15/judge.py --season 2025`. The full output is in `JUDGE-2025.out`.

**Primary result.** +3.55 wOBA points per SD of the teammate-relative bat-speed reading, with a 95% interval of −0.95 to +8.03 (p = 0.12). The estimate clears the +3.0 mark, but the interval doesn't exclude zero. It is also not significant after the Benjamini–Hochberg correction.

**Checks.** The previous-game placebo (+2.13) is more than half the primary, which fails one of the six checks. Today's swing reading carries no more information than yesterday's.

**The swing-count pattern did not repeat.** In 2024 the effect sat in readings with 3 or fewer swings. In 2025 it is about equal: +3.45 for 3 or fewer, +4.01 for 4 or more. So the 2024 split was noise. The callout gate isn't met.

**Plain language.** On a season it had never seen, a hitter's bat speed early tonight, measured against his teammates, didn't reliably predict how his later at-bats went. The direction matched the development seasons, but the effect was too small to tell apart from chance, and a hitter's bat speed from his previous game told about as much. This is a Describe result at most: there is no forecast and no callout.
