# Coverage probe: how much tracked data is there?

A small version of proposal P11. Code: `probe.py`. Raw counts: `coverage.json`. Run on 3 December 2026 against MLB's Stats API: 13 season schedules and 26 game feeds, one request per 3.5 seconds, BT's User-Agent, nothing raw kept.

**Read this as a pointer, not a census.** Each level-season is two randomly chosen games (fixed seed). A "0%" means neither sampled game had tracking, not that no park at that level did.

| Level | Season | Final regular-season games | Pitches with speed, location and spin | Balls in play with exit velocity | Feed size |
| ----- | ------ | -------------------------- | ------------------------------------- | -------------------------------- | --------- |
| MLB | 2008 | 2,428 | 45% | 0% | about 0.5 MB |
| MLB | 2012 | 2,430 | 100% | 0% | about 0.7 MB |
| MLB | 2016 | 2,428 | 100% | 90% | about 0.7 MB |
| MLB | 2021 | 2,429 | 100% | 99% | about 0.8 MB |
| MLB | 2026 | 2,429 (all fetched) | 99.9% | 99.5% | 0.82 MB |
| Triple-A | 2019 | 3,040 | 0% | 0% | about 0.6 MB |
| Triple-A | 2022 | 2,237 | 100% | 100% | about 0.9 MB |
| Triple-A | 2024 | 2,232 | 100% | 100% | about 0.8 MB |
| Triple-A | 2026 | 2,223 | 100% | 100% | about 0.9 MB |
| Double-A | 2022 | 2,050 | 0% | 0% | about 0.6 MB |
| Double-A | 2026 | 2,048 | 0% | 0% | about 0.6 MB |
| High-A | 2026 | 1,952 | 0% | 0% | about 0.7 MB |
| Single-A | 2022 | 1,956 | 51% (one of two games) | 56% | about 0.8 MB |
| Single-A | 2026 | 1,954 | 54% (one of two games) | 46% | about 0.7 MB |

## What it suggests

- **Triple-A is the prize.** Full pitch and batted-ball tracking in every sampled game from 2022 on: about 2,230 games a season, nearly as many as the majors. Five seasons (2022-2026) would roughly double BT's tracked pitches for recent years and is the data proposal P06 (Triple-A to the majors) needs.
- **Double-A and High-A showed no tracking** in the sampled games; play-by-play only.
- **Single-A is partial** (some parks are tracked).
- **In the majors**, pitch tracking is partial in 2008 and complete in the 2012 sample; exit velocity appears by 2016. The exact first seasons need a fuller probe.

## Cost of taking it

At the polite rate measured on the 2026 season (3.76 seconds a game), one Triple-A season is about 2 hours 20 minutes and about 1.9 GB raw, about 100 MB reduced. Five seasons: about 12 hours of fetching, once.

## Next

The full P11: five games per level-season across every season and level, plus spring, winter and international leagues, before the owner rules on decision D5.
