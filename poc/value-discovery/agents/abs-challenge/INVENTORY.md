# Public data on ABS challenges: inventory

All pages read on 2026-11-30. Requests carried `User-Agent: BaseballTheater (+https://baseball.theater/about)`, at most one per 3.5 seconds, through `fetch.py`. Raw downloads are in the git-ignored `scratch/`.

## The rules, as verified

Read from MLB's own explainer, <https://www.mlb.com/news/abs-challenge-system-mlb-2026> (A. Castrovince, dated 2026-04-13) `[read]`:

- The challenge system is used in MLB from the 2026 season, in every game at an MLB park, and in the postseason. Three 2026 games had no system: the Mexico City Series (Apr 25-26), the Field of Dreams game (Aug 13) and the Little League Classic (Aug 23).
- Each team starts with two challenges. A successful challenge is kept; a failed one is lost. A team that starts an extra inning with none gets one for that inning.
- Only the batter, the pitcher or the catcher may challenge, right after the call (about two seconds), by tapping cap or helmet, with no help from the dugout. No challenges when a position player pitches.
- The ABS zone is two-dimensional, at the middle of the plate, 17 inches wide, from 27% to 53.5% of the batter's measured height.
- History: Florida State League 2022; Triple-A 2023-2025 (challenge and full ABS both tested in 2023-24); MLB spring training 2025 (288 games, 4.1 challenges a game, 52.2% overturned, 13.8 seconds each). The Joint Competition Committee approved it in September 2025.
- The 2025 All-Star Game using the system is not stated on that page `[memory]`; the Stats API feed for that game (gamePk 778566) does carry ABS challenge counts `[read: statsapi feed]`, which confirms it was in use.

## Sources

| Source | What it holds | Coverage found | How to get it | Notes |
| --- | --- | --- | --- | --- |
| **Baseball Savant ABS dashboard** <https://baseballsavant.mlb.com/abs> (`?gameType=regular\|spring\|playoff&year=&level=mlb\|aaa`) | Season totals (challenges, overturns, by role), per-day series, breakdowns by inning / count / challenges remaining, per-team runs for and against, and the last week's challenges pitch by pitch. All as JSON embedded in the page. | MLB regular 2026 (10,557 challenges, 5,686 overturned), MLB postseason 2026 (191), MLB spring 2025 (1,194) and 2026 (1,906), Triple-A 2025 (9,302) and 2026 (10,111). MLB regular 2025: empty. Triple-A 2024 and earlier: not offered (the page falls back to 2026). | One GET per view; parse the `const … = […]` blocks (`parse_pages.py`). | robots.txt: nothing disallowed. |
| **Baseball Savant ABS leaderboard** <https://baseballsavant.mlb.com/leaderboard/abs-challenges> | Per batter, catcher, pitcher, batting team, catching team, league: challenges, overturns, expected challenges, possible overturns, overturns not taken, runs gained, runs cost, runs above average, strikeouts and walks flipped, the same "against". Filters: date range, count, pitch type, leverage, challenges remaining, edge zone. | Same seasons and levels as the dashboard. | **Has a CSV export**: add `&csv=true` (55 columns, one row per player). | Savant's "runs" use the RE288 table (24 base-out states x 12 counts). |
| **Savant drawer service** `/leaderboard/services/abs/<id>?challengeType=…&level=…&gameType=…&year=…&groupBy=` | **One row per pitch**: every challenge by that player or team, every challenge against, and every wrong call left unchallenged while a challenge was available. Fields: game, date, inning, outs, count, score, batter, pitcher, catcher, challenging player id, umpire's original call, overturned or not, pitch location, the batter's ABS zone top and bottom, distance to the zone edge in inches, Savant's challenge probability, run value of the overturn, play id (video). | As above. Thirty requests (one per team, `catching-team` view) returned all 10,557 MLB 2026 regular-season challenges plus 16,559 unchallenged wrong calls, with no duplicates. | Undocumented JSON the leaderboard page itself calls; 1.5-1.8 MB per team. | **No** base runners and **no** challenges-remaining field here (the dashboard's last-week sample has both); we rebuilt both. |
| **Savant pitch-level search export** `statcast_search/csv` | Every pitch with location, count, runners, zone top/bottom, run and win expectancy change. | 2026 regular season present. | One request per day (the lab's `fetch_savant_pitches.py` method); a `hfPR` filter cuts it to called pitches. | **No challenge columns at all.** `description` is the *final* call after any challenge. In 2026 `sz_top`/`sz_bot` are the fixed ABS zone per batter (constant across his pitches); through 2025 they were per-pitch stance estimates. |
| **MLB Stats API game feed** `statsapi.mlb.com/api/v1.1/game/<gamePk>/feed/live` | `gameData.absChallenges` (per team: `usedSuccessful`, `usedFailed`, `remaining`). On the challenged pitch: `details.hasReview = true` and `reviewDetails` = `{isOverturned, inProgress, reviewType: "MJ", challengeTeamId, player: {id, fullName}}`; the pitch's `details.call` is the final call; `pitchData.strikeZoneTop/Bottom` and `coordinates.pX/pZ`. (`reviewType "NO"`/`"NH"` entries are ordinary replay reviews.) | Checked one game each: 2026 regular (7 of 7 challenges carry `reviewDetails`), 2026 postseason (3 of 3), 2025 All-Star Game (team counts say 5, only 2 pitches flagged), 2025 spring (4 vs 2), 2025 Triple-A, `sportId=11` (4 vs 1). So per-pitch flags look complete in 2026 and patchy in 2025. | One request per game (about 0.8 MB; a `fields=` filter cuts it to 0.2 MB). A season is 2,430 requests. | No robots.txt (404). Each feed carries MLBAM's copyright line pointing to `http://gdx.mlb.com/components/copyright.txt` (terms: individual, non-commercial, non-bulk use) `[memory for the terms text; the pointer line was read]`. This is the same feed the product already ingests. |
| Savant ABS definitions <https://baseballsavant.mlb.com/abs-metrics-documentation> | Definitions: challenge opportunity (about 50% of pitches), reasonable pitch (about 5%), confidence level (break-even = 0.2 / (0.2 + run value)), and how Savant books framing against challenges. | n/a | Read once. | Quoted in RESULT.md. |
| tangotiger.com "The math behind a challenge" | The source of the 0.2-run break-even cost, per Savant's page. | n/a | **Blocked: HTTP 429 on the first request.** Not retried. | Its content is `[not read]`. |

## What is missing from public data

- **A challenge column in the bulk pitch export.** The one-row-per-pitch data exists only in the drawer service and the game feed.
- **Challenges remaining and base runners** on the challenge rows. Rebuilt here by joining each challenge to the pitch export (same game, batter, pitcher, count and location; all 10,557 matched) and replaying each game.
- **Wrong calls when a team had no challenge left.** Savant lists unchallenged wrong calls only when a challenge was available. Rebuilt from pitch location and the ABS zone (our geometry reproduces Savant's edge distance at r = 0.999 and the challenge outcome on 99.8% of challenged pitches).
- **A "before" for Triple-A** (pitch tracking for seasons without challenges is not on Savant) and **spring-training games without the system** (on the one 2025 spring day sampled, 12 games had pitch rows but only 7 had pitch locations, and those are the ABS parks). So "with against without" comparisons outside MLB 2025-to-2026 cannot be made from public data.
- **Denied challenges, challenge timing, and who signalled** when pitcher and catcher both moved: not in any source.

## What a fan site could do

- For live games the product's own game feed already carries everything needed per challenge: who, which pitch, the final call, overturned or not, and the team counts.
- For season stats, either accumulate from the feed (complete for 2026) or read Savant's leaderboard CSV (`&csv=true`), one request per view.
- Budget used by this study: see RESULT.md.
