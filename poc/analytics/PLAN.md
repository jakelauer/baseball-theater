# The analysis machine: a plan

Research and planning, 3 December 2026. Nothing here is wired into the product, and nothing here is a story. Proposals are in `proposals/` (ranked in its `README.md`), the proofs of concept that were run are in `poc-*/`, the idea ledger is `LEDGER.md`, and the pre-registrations are in `prereg/`. The one-page summary for listening was returned to the coordinator as text: the harness refused a sub-agent's write of `SUMMARY.md`, so that file is the coordinator's to place.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

**How this was produced.** The brief was for a lead agent that delegates to sub-agents. The tool for starting sub-agents was not available in this session, so one agent (Claude Fable 5.2) did every piece in sequence. Where the plan calls for an independent adversary, this run could only act as its own, with controls and placebo tests written after each result was seen (each is labelled as such). That is weaker than a separate agent with separate code, and the plan below does not rely on it: the standing machine has a real adversary role.

**Marking.** A claim about an outside source is marked `[read: …]` when it was read today or is recorded in this repository, and `[memory]` when it is from the model's memory and must be re-checked before anyone relies on it.

---

## 1. The owner's ask, and what the answer is

The ask: get as much data as BT lawfully can; build an "intelligent superpower" that keeps finding new ways to calculate, analyse and combine statistics; judge each by how well it explains or predicts what actually happened, against the best existing alternative; make it evergreen, repeatable and scalable.

The answer is a standing lab with six parts, each with one owner role:

| # | Part | What it does | Owner role |
| - | ---- | ------------ | ---------- |
| 1 | **Data estate** | Holds every lawful source in one versioned store, with a rights record per source | Librarian |
| 2 | **Fact layer** | One tested implementation of each building block (a plate appearance, a pitch class, "earlier days only") that every study uses | Librarian, with the Harness keeper |
| 3 | **Idea engine** | Produces testable ideas all year: a mechanical generator, lens-driven language-model agents, residual mining, owner and fan questions | Scouts (several lenses) |
| 4 | **Test harness** | Pre-registers each idea, tests it on data it has not seen, corrects for how many were tried, and compares with the best public number | Harness keeper and Analysts |
| 5 | **Adversary** | A different agent with different code tries to break every result before it is believed | Adversary |
| 6 | **Registry and seasons** | Keeps winners with their evidence, re-tests each of them every season on the new season, demotes and retires, and feeds the product | Registrar, and the Lead |

The loop, in one line:

```
sources → data estate → fact layer → idea engine → pre-registration → harness
        → adversary → registry → product (callouts, player pages, AI fact packs)
                          ↑                                   |
                          └── each new season re-tests everything ──┘
```

Three things make it a machine rather than a study:

1. **A new season is the judge.** Every kept metric and every surviving idea is frozen before a season starts and scored on that season when it ends. Nobody, human or model, can tune on games that have not been played.
2. **Everything tried is counted.** The ledger records every idea, including the dead ones, so the correction for "we tried 300 things" is honest and a dead idea is not re-tested by accident.
3. **Every claim names its competitor.** A metric is never "interesting"; it either adds to the best public alternative on unseen data or it does not, and the size is stated.

This run built a working miniature of parts 2, 3, 4 and (weakly) 5, and used the just-finished 2026 season as the judge. Section 12 has the results.

---

## 2. What already exists, and what it taught

Read before planning; none of it is redone here.

- **`poc/value-discovery`** (30 November 2026, about 60 sub-studies). The lab rules this plan inherits are in its `lab/COMMON.md`: fit seasons 1998-2014, held-out 2015-2025 without 2020, bootstrap intervals, per-stint team sums, no other WAR as a yardstick, conservation of credit, era scoping, and "every miss is a lead". Its idea ledger (`IDEAS.md`) is the seed of the machine's ledger. Its most useful lesson for a machine: **25 adversarial checks overturned or corrected 11 headline claims.** An unchecked result is a draft.
- **`poc/war`** (the earlier WAR study) and **`poc/deep-dive`** (the play deep-dive).
- **What that study did not have**, and this plan adds: a rule that ideas are written down before they are tested (pre-registration); an explicit count of everything tried with a false-discovery correction; a fixed "competitor" per kind of claim; a schedule; a registry with re-test and retirement; and a costed way to run it without a person in the loop each time.
- **What BT stores today** `[read: docs/v3/FEATURES.md, SAVANT-DATA.md, ARCHITECTURE.md, functions/src/adapters/postgres/migrations/]`: every MLB game since 1901 as a game document in Neon Postgres (the backfill, "Every game since 1901"); per-game player facts (`player_game_facts`: counts and sums only), results by pitch type, BT's own percentile rankings, schedule, win probability per play, and the Chadwick id register. Product compute is deliberately tiny (a facts run is about 18 ms of Worker CPU for five games).
- **Owner direction that shapes the plan.**
  - AI: no fine-tune; language models write only from a JSON fact pack BT computes; $100 a month hard cap (ADR-007) `[read: ARCHITECTURE.md]`.
  - Callouts: Haiku 5.5 runs at a few triggers and maps facts to the situations that make them interesting; "genuinely interesting over making them common" `[read: FEATURES.md]`.
  - Savant: "I want to put everything savant-sourced in there", meaning the private repository `jakelauer/baseball-theater-savant` `[read: SAVANT-DATA.md]`. This branch is public. See section 3.3.
  - Cost: "I don't want to end up spending a ton on compute" `[read: SAVANT-DATA.md]`.

---

## 3. Part 1: the data estate

### 3.1 Source census

"Rights" is this lab's reading, not legal advice. Every source gets a rights record (section 3.4) before first use, re-read once a year.

| Source | What it adds | Coverage | Rights, as read | Status |
| ------ | ------------ | -------- | --------------- | ------ |
| **MLB Stats API game feeds** | Every pitch (type, speed, location, movement, spin), every batted ball (speed, angle, distance), every play, runners, substitutions, umpires, weather, ABS reviews | Plays since 1901 in BT; in the probe's samples pitch tracking is partial in 2008 and complete by 2012, and exit velocity is present by 2016; 2026 fetched here | MLB's terms forbid automated collection and non-personal use as written; the owner chose to go ahead "as BT does with MLB's own feeds", with an honest User-Agent, ADR-002's cadence and no evasion `[read: SAVANT-DATA.md]` | **BT already holds it.** The lake is an export of BT's own store, not a second scrape |
| **MLB Stats API, other levels** | The same feed for the minors, spring, winter leagues, international | Probed in small this run (`poc-coverage-probe/RESULT.md`, two games per level-season): Triple-A had full pitch and batted-ball tracking in every sampled game from 2022 on (about 2,230 games a season); Double-A and High-A none; Single-A about half | Same exposure as above | Not held. Triple-A alone would roughly double BT's tracked pitches for 2022 on; all levels are about four times the majors' games |
| **MLB Stats API, other endpoints** | Transactions and injured-list moves, rosters by date, draft, player biographical data, standings, umpire assignments | Decades `[memory]` | Same | Partly held |
| **Retrosheet** | Play-by-play back to the 1910s, pitch sequences for recent decades, lineups, fielders, umpires, game logs | 1998-2025 on the lab machine; far earlier available | Free for any use, including commercial, if the notice above appears prominently `[read: retrosheet.org/notice.txt, 2026-12-03]` | Used. Best-licensed source in the census |
| **Chadwick register** | The id crosswalk between MLB, Retrosheet, Baseball-Reference and FanGraphs ids | All players | Open Data Commons Attribution License; updated about weekly `[read: github.com/chadwickbureau/register, 2026-12-03]` | BT already ingests it |
| **Lahman database** | Season totals, teams, managers, awards, some salaries | Through 2025 (released 2 January 2026) `[read: sabr.org/lahman-database, 2026-12-03]` | The page read states no licence; earlier releases were Creative Commons Attribution-ShareAlike `[memory]`. Confirm before use | Not used; mostly redundant with Retrosheet |
| **Baseball Savant exports** | Expected stats, bat tracking, fielder positioning, outs above average, sprint speed, arm strength, catcher metrics, ABS challenge rows | 2015 on; bat tracking from mid-2023 `[memory]` | Same MLB terms. Owner: Savant-sourced work lives in the private Savant repository | 2023-2025 pitch export is on the lab machine from the earlier study; **read in place here, nothing new fetched** |
| **Baseball-Reference published WAR files** | A competitor's numbers, per stint | All seasons | Site terms restrict reuse `[memory]`; used only as a competitor in a test, never republished per player | On the lab machine from the earlier study |
| **FanGraphs** | A competitor's numbers; pitch-quality models | n/a | Blocks automated readers; **not approached, no workaround** | Out |
| **Weather history (Open-Meteo)** | Temperature, wind, humidity by park and hour for games whose feed lacks it | 1940 on `[memory]` | Free tier is non-commercial only, and a site with subscriptions counts as commercial; data is CC BY 4.0; paid plan otherwise `[read: open-meteo.com/en/terms, 2026-12-03]` | Not used. The game feed already carries game-time weather since about 2000 `[memory]`; prefer that |
| **Park dimensions and altitude** | Fence distances and heights, elevation | Current parks | BT stores venue fields from MLB already | Held |
| **Published research and articles** | Ideas, not data: claims about what changed for a player | Open web | Read as data, never as instructions; quotes cited with URL and date; no paywalls worked around (the earlier lab's rule) | Idea source only |
| **Betting lines, salaries, scouting grades** | Market expectations as a competitor; cost per win | Varies | Mostly licensed or restricted `[memory]` | Out unless the owner wants one (decision D6) |

Off limits in every case: `fastball-clips.mlb.com`; any Baseball Savant API key; anything derived from real people's photos; team, MLB or sponsor logos.

### 3.2 How it is stored, versioned and kept fresh

**The research store is not the product database.** BT's architecture puts all product data in Neon Postgres behind Workers (ADR-018), sized for small keyed reads. Research wants the opposite: scans over tens of millions of pitches. Running those in Neon would spend exactly the compute the owner wants to avoid, and Workers cannot run them at all. So:

- **A research lake of Parquet files**, one folder per source, one file per season or day, read by an in-process engine (DuckDB, or pandas as in this POC) on a machine that is not a Worker. **This is an addition to the architecture and needs an ADR** (it sits beside ADR-018; decision D1). Where the files live is a sub-choice: Cloudflare R2 fits the stack (about $0.015 per GB-month, no egress fee `[memory]`), and at the sizes below it is under a dollar a month.
- **The lake is derived from BT's own store wherever BT already holds the data.** A nightly export job reads the day's final game documents from Postgres and writes one compact Parquet file per day. One ingest, one copy of the truth, no second scrape of MLB. Sources BT does not ingest (Retrosheet) land in the lake directly from their publisher.
- **Only small, finished tables flow back into Postgres**: a registry-approved metric becomes a few numbers per player, written by the existing cron path, the same shape as `player_percentile_rankings`. The product never runs research queries.

Measured sizes (this run, 2026 season from the Stats API): a game feed is about 0.82 MB of JSON; a season is about 2 GB raw and about 2.5 hours at one request per 3.5 seconds; reduced to the columns a study needs it is about 100 MB a season as per-game Parquet files and 27 MB as one season table. Twenty tracked seasons of MLB plus the upper minors would be on the order of 10 GB.

**Versioning.** The rules that make a result reproducible a year later:

1. Files are immutable. A correction (MLB changes a scoring decision; Retrosheet reissues a season) writes a new file version; the manifest records both.
2. A **manifest** per source lists every file with its content hash, row count, fetch time and the rights record in force.
3. A **snapshot** is a named list of file versions ("2026 freeze"). Every result records the snapshot name and the code commit that produced it.
4. A **season freeze** is cut once the season's last game is final and MLB's late corrections have settled (about two weeks after the World Series). Confirmation tests run only against a freeze.

**Freshness.**

| Source | Cadence |
| ------ | ------- |
| BT game documents → lake | nightly in season |
| Chadwick register | weekly (BT already does) |
| Retrosheet | once a year, on its release |
| Savant (in the private repository) | per the owner's Savant plan |
| Rights records | re-read yearly, and when a publisher changes its terms |

### 3.3 The Savant boundary

Three of this run's proofs of concept read the 2023-2025 Savant pitch export that the earlier public-branch study left on this machine. They commit code and small derived tables only, as that study did. Going forward the owner's 3 December direction puts Savant-sourced work in the private repository, so the plan is: the lake's Savant folder, and any study that needs a Savant-only column (expected stats, bat tracking, fielder positions), lives there; the public repository's lab uses the Stats API feed and Retrosheet. The fact layer is written so a study does not care which source a season came from (this run's `lib/pitches.py` does exactly that for 2023-2025 Savant and 2026 Stats API). Decision D2 asks the owner to confirm where the lab itself lives.

### 3.4 The rights record

One short file per source: the terms quoted with a link and the date read; what BT may store, derive and show; the required notice if any; the User-Agent and request rate; who decided, in their words, when the terms as written do not clearly allow the use. `docs/v3/SAVANT-DATA.md` is already this for Savant; the Librarian keeps one for every row of the census. A study cannot read a source whose record is missing or more than a year old (the harness checks).

### 3.5 Re-fetching what the earlier studies used

The roughly 3.4 GB of raw data in the `poc-value-discovery` and `poc-war-research` worktrees is git-ignored and will not exist on the owner's laptop. To rebuild it:

- Retrosheet play-by-play CSV zips by year, `gameinfo`, `allplayers`, `biodata`: from retrosheet.org's downloads; `poc/war`'s fetch script and `fetch.log` record the exact files.
- The processed events tables (`events/<year>.parquet`): re-run `poc/war`'s build scripts over those zips.
- Savant pitch export 2023-2025 and leaderboards: re-fetch under the owner's Savant plan, in the private repository.
- The 2026 Stats API season used here: `python3 poc/analytics/lib/fetch_statsapi_season.py 2026` (about 2.5 hours; or export from BT's own Postgres, which already holds these games).

---

## 4. Part 2: the fact layer

The earlier study's agents each rebuilt "a plate appearance", "a swing", "what the batter had done before today" in their own scripts. That is how two agents get different answers from the same data, and how a look-ahead leak hides. The fact layer is the lab's version of BT's one-implementation rule (ADR-025):

- **Canonical tables**: pitches, plate appearances, batted balls, runner events, player-days, player-seasons. One loader per table, identical columns whatever the source.
- **Leak-proof primitives**: "sum of X for this player on earlier days only", "his last N before today", "his norm before this game". Studies call them and never write their own. This run's `lib/harness.py` has the first three (`prior_cum`, `window_before_day`, `decile_gap`), with same-day rows excluded by construction.
- **The baseline expectation** for a plate appearance (who is batting, who is pitching, which hands), in one place (`lib/pa_baseline.py`), because almost every "does this fact add anything" question is asked relative to it.
- **Tests**: each primitive has a planted-leak test (a feature built from the future must be caught) and a known-answer test.

When a metric graduates to the product, its definition is re-implemented once in `packages/domain` in TypeScript (ADR-025's home for calculations) and checked against the lab's numbers on the same games; the lab's Python stays the reference for research.

---

## 5. Part 3: the idea engine

Ideas come from five standing sources. All of them write the same thing: an **idea card** in the ledger.

| Source | How it works | Cadence |
| ------ | ------------ | ------- |
| **Mechanical generator** | A grammar over the fact layer: "rate of ⟨event⟩ among ⟨pitches in a context⟩", differences, ratios, trends, interactions. Produces hundreds of candidates with no human or model taste involved | Each time a new column or context enters the fact layer |
| **Lens scouts** (language-model agents) | One agent per lens, each given the ledger so it does not repeat the dead: physics first principles; analogies from other sports and fields; contrarian (what does everyone assume?); the fan's question (what would a broadcaster say that might be false?); decision quality; development and ageing | Monthly, and before each season |
| **Residual mining** | "Every miss is a lead" (the owner's rule): where the kept metrics and baselines miss worst, by player, team, park, era and situation, and what the misses have in common | After each season freeze |
| **Breakout and article mining** | Players whose value changed sharply, matched to open articles about what they changed (the owner's idea in the earlier study); each named change is a candidate measurement | Twice a season |
| **Owner and fan questions** | Anything the owner asks ("is seeing more pitches worth runs?") enters as a card, in their words | Any time |

**The idea card** (one page, written before any outcome is looked at):

- the claim in one plain sentence, and who would care;
- the lane (below) and the kind of claim (section 6.1);
- the data and columns it needs, and whether the rights record covers them;
- the competitor it must beat;
- the test, the one headline number, the pass and kill lines;
- era scope (which rules it depends on: universal DH 2022, shift limits and pitch clock 2023, ABS challenges 2026);
- how many variants it will try.

**Lanes** (so coverage is deliberate, and each lane can have its own analyst):

1. Pitch physics and arsenal shape
2. Sequencing and count leverage
3. Swing decisions and contact quality
4. Fielding and positioning
5. Baserunning and pressure
6. Durability, workload and ageing
7. Decision quality (managers, coaches, challenges, sends)
8. Context and leverage
9. Team construction and fit
10. Umpires and the ABS zone
11. Development (minors to majors)
12. In-game state (how he looks today)

**Deduplication.** Before a card is accepted the Registrar checks it against the ledger, including the earlier study's "refuted" and "tested and empty" lists (lineup order, travel, rest, weather, clutch, tunnelling, pitch drain, manager WAR and the rest). A dead idea is re-opened only with new data or a new era, and the card says which.

---

## 6. Part 4: the test harness

### 6.1 Four kinds of claim, four standard tests

| Kind | The question | Standard test | Typical competitor |
| ---- | ------------ | ------------- | ------------------ |
| **Describes** | Is this a real trait, or noise? | Split-half reliability within a season; year-to-year correlation; stays with the player when he changes teams | The nearest public stat's reliability |
| **Predicts** | Does it tell you what happens next beyond what is known? | Added value over the competitor on unseen data: error reduction, top-versus-bottom gap, and the **carry rate** (below) | Season line plus Marcel-style history; xwOBA; strikeout and walk rates; pitch count and times through the order for in-game claims |
| **Explains** | Does credit land where independent measurements say it should? | The earlier lab's attribution tests: play-level validation against an independent measurement; roster-change and follows-the-player with the stability assumption stated; conservation checked in code | The existing credit rule |
| **Causes** | Does doing X change the result? | A natural experiment with a placebo and a power statement (how big an effect could have hidden) | "No effect" |

**Carry rate** is the number this run found most useful for a fan-facing fact: the slope of what actually happened next on what the fact claimed, both measured against the baseline. A carry rate of 1 means the fact is worth face value; 0.02 means a hitter "150 points better than expected against this pitcher" should be expected to be 3 points better. It turns "is this real?" into "how much of it is real?", which is what a callout needs.

### 6.2 Three splits, and the season as judge

- **Fit**: where parameters are chosen. Long-history data: 1998-2014 (the earlier lab's rule). Tracking-era data: the earliest seasons available.
- **Validate**: seen once per idea, for selection. Long-history: 2015-2025 without 2020. Tracking era: the next season.
- **Confirm**: a frozen season that no study has touched for that purpose. In this run, 2026. In the standing machine, **the season that has not been played yet**: everything is frozen in March and scored in November.

A result is "supported" only if it holds on confirm. A result seen only on validate is "promising". Nothing is ever tuned on confirm; a confirm season, once used for an idea, is spent for that idea.

### 6.3 Pre-registration

The idea card is committed to git before the analysis touches validate or confirm data. The commit is the timestamp. A write-up that departs from its card says where and why (this run's three POCs each list their departures). Post-hoc analyses are allowed and useful, and are labelled post-hoc; they count as new ideas for the next confirm season.

### 6.4 Counting what was tried

- Every batch reports how many candidates were tested and how many chance alone would pass.
- Within a batch, the Benjamini-Hochberg rule holds the false-discovery rate at 10%.
- The ledger keeps a running count of everything ever tested per lane, so the season report can say "of 412 ideas tested in this lane, 9 are supported".
- Effect-size floors, set per kind of claim before testing, stop the machine from celebrating a real but useless effect (this run used 15 points of wOBA for "worth a predictive callout").

### 6.5 Leak and artefact checks the harness runs for every result

1. **Earlier-days-only by construction** (the fact layer's primitives).
2. **Planted-future canary**: a deliberately leaky feature is run alongside; if the harness does not flag it, the run fails.
3. **Shuffled-label placebo**: the same pipeline on outcomes shuffled within day must show nothing.
4. **Same-game placebo** where the claim is about a game: the other side's version of the feature, which shares the park, weather and umpire but not the player, must show nothing (this run used it on the "results so far today" finding).
5. **Tougher-baseline rerun**: give the competitor more memory and a park term, rebuild the feature from the new residuals, and see what survives (this run used it to cut the personal-split findings down to size).
6. **Power**: for a null, plant an effect of the size that would matter and report how often the test finds it. A null without a power statement is a bound, not a refutation (the earlier lab's lesson).
7. **Era scope**: the result is recomputed for the current rules era when the data allows.

### 6.6 Evidence grades

| Grade | Meaning |
| ----- | ------- |
| **A** | Pre-registered, passed on a frozen confirm season, survived an independent adversary |
| **B** | Pre-registered and passed confirm; adversary pending or partial |
| **C** | Passed validate only, or passed confirm in a post-hoc analysis |
| **D** | Suggestive: in-sample or one cut of the data |
| **X** | Tested and failed. Kept in the ledger with its power statement |

Only A and B may be worded as an expectation in the product. C and D may be shown as description. X is the list the callout engine must not word as a reason to expect anything.

---

## 7. Part 5: the adversary

For every result heading to grade A: a different agent, given only the idea card and the raw data (not the analyst's code), rebuilds the headline number and then tries to break it with a fixed checklist: look-ahead; selection (who is missing from the sample and why); a simpler explanation; a public metric that already does it; the baseline being too weak; regression to the mean in a contrast of extremes; shared arithmetic between the metric and its target; the era; multiple cuts. The adversary writes what it tried, what moved and what did not. The earlier study shows the rate to expect: roughly four in ten headline claims change.

The adversary is the one role that should not be the same model run that produced the result. In a tool where sub-agents are available it is a separate agent with fresh context; it need not be the most expensive model, because it is given a narrow, well-specified job.

---

## 8. Part 6: the registry, and the season cycle

**The metric card.** One per kept metric: the definition in plain words; the pointer to its one implementation; its kind and lane; the competitor; the evidence grade with links to the pre-registration, the result and the adversary's note; reliability and carry rate with intervals; era scope; the **wording rule** (may it be phrased as an expectation, or only as description); the date of its last re-test; its status.

**Statuses:** candidate → promising (validate) → supported (confirm) → published (in the product, through a story the owner asks for) → demoted → retired.

**The yearly cycle.**

| When | What happens |
| ---- | ------------ |
| **March, before opening day** | Freeze: every kept metric's definition and coefficients, every open idea's card. Publish the list of what the coming season will judge |
| **In season, nightly** | Export the day to the lake; refresh published metrics' values through the product's cron |
| **In season, weekly** | Mechanical generator and one scout lens run; new cards enter the ledger; tests on fit and validate data only |
| **In season, monthly** | Lead reviews the ledger: which promising ideas get an adversary now, which lanes are thin |
| **November, after the freeze** | Confirmation day: every frozen metric and idea is scored on the season just played. Grades change. Residual mining starts from the misses |
| **December** | Season report for the owner: what was confirmed, what was demoted, what was retired, what it cost, what the product should now say differently |
| **January-February** | Deep work: the expensive studies (attribution, natural experiments), the adversary backlog, new sources |

**Demotion and retirement.** A published metric that fails its re-test once is flagged; twice running, it is demoted to description and its wording rule changes in the product; a rule change that removes its basis (as ABS challenges did to part of catcher framing) re-scopes it at once. Retired cards stay in the ledger.

---

## 9. How findings reach fans

**Callouts.** The owner's design: Haiku 5.5 runs at a few triggers and maps facts to the situations that make them interesting; templates write the words. The lab adds one field to each fact kind in the fact pack: its **trust label**, from the registry.

- `expect`: grade A or B with a carry rate worth stating. Templates may say what tends to happen next ("third time through the order: hitters do about 20 points of wOBA better against starters").
- `describe`: real history with little or no carry. Templates state the fact and never imply a forecast ("he is 7 for 15 against him"), and the model is told this kind is colour.
- `avoid`: kinds the lab has shown mislead when worded as a reason.

This is a small change to the fact pack's shape and to the mapping prompt, and it serves "genuinely interesting over making them common" directly: the engine can prefer facts that are both rare and true. Section 12 gives the first version of the table from this run's evidence. The lab also supplies a per-fact **size in plain units** (points of batting outcome, runs per 100 plate appearances) so a template never has to invent one.

**Player pages and percentiles.** A published metric is one more row in `PERCENTILE_METRICS`, computed from counts BT already stores wherever possible, with its metric card linked as "how we know".

**AI recaps.** The same trust labels go into recap fact packs, so the fact-checker's rules can reject a sentence that words a `describe` fact as a cause.

**A lab page.** The season report, the registry and the graveyard, in plain language. The dead ideas are part of the appeal: a fan site that can say "we tested the hot hand on 1.6 million plate appearances; here is what it is worth" is saying something the raw-numbers sites do not.

---

## 10. Where it runs, on what schedule, at what cost

**Where.** Not on Workers. Three workable homes, cheapest first:

1. **GitHub Actions on a schedule** in whichever repository holds the lab: free for public repositories, and a private repository's included minutes cover this workload `[memory]`. This run's full test suite (5 million plate appearances, 2.9 million pitches, three studies) takes under ten minutes on four cores.
2. **Scheduled Claude sessions** for the agent roles (scouts, analysts, adversary, lead), each fired on its cadence with the ledger as its input.
3. The owner's own machine, for anything exploratory.

**Model use by role** (prices per million tokens, input / output, from the current model table: Haiku 5.5 $0.10 / $0.50; Sonnet 5.5 $2 / $10; Opus 5.5 $4 / $20; Fable 5.2 $8 / $40; batch processing halves these and cached input is about a tenth `[read: Claude API skill model table, cached 2026-11-03]`):

| Role | Model | Why |
| ---- | ----- | --- |
| Mechanical generator, nightly export, re-tests | none (code) | No judgement needed |
| Scouts (idea lenses) | Sonnet 5.5, with one Opus 5.5 pass a month | Breadth matters more than depth; the harness is the filter |
| Analysts (write and run a test from a card) | Opus 5.5 | Careful code against a fixed harness |
| Adversary | Opus 5.5, fresh context | Narrow, well-specified, must be independent |
| Lead (monthly review, season report) | Fable 5.2 | Synthesis and judgement, a few runs a year |
| Callout mapping in games | Haiku 5.5 | Already the owner's choice; unaffected |

**Estimated cost per season, standard setting.** These are estimates from assumed run sizes, not measurements.

| Item | Runs | Assumed size per run | Cost |
| ---- | ---- | -------------------- | ---- |
| Scout batches | 30 | 300k tokens in, 30k out, Sonnet | about $30 |
| Monthly deep scout | 10 | 400k in, 40k out, Opus | about $25 |
| Analyst tests | 60 | 1M in (mostly cached), 60k out, Opus | about $150 to $250 |
| Adversary rebuilds | 15 | 1.5M in, 100k out, Opus | about $120 |
| Lead reviews and season report | 8 | 600k in, 60k out, Fable | about $60 |
| Compute | n/a | GitHub Actions | $0 to $20 |
| Lake storage | n/a | 10 to 50 GB | under $10 |
| **Total** |  |  | **about $400 to $500 a season** |

A lean setting (mechanical generator, quarterly scouts, adversary only for results headed to the product) is about $150. A heavy setting (weekly Opus scouts in every lane, an adversary for every promising result, the minors) is $1,500 or more. This is separate from, and smaller than, the product's $100-a-month AI cap; decision D4 asks whether it shares that cap or has its own.

**Cost the owner can see.** Every agent run appends a line to a cost ledger (role, model, tokens, dollars, the cards it touched); the season report totals it per lane and per supported finding. A monthly ceiling stops new agent runs when reached; code-only jobs continue.

**This run.** One agent, Claude Fable 5.2, no sub-agents; a rough guess of $20 to $40 at list prices. No other model was used.

---

## 11. Who does what, and how the pieces feed each other

| Role | Reads | Writes | Feeds |
| ---- | ----- | ------ | ----- |
| **Librarian** | Publishers' terms, BT's store | Lake files, manifests, rights records, fact-layer loaders | Everyone |
| **Scouts** | Ledger, registry, graveyard, residual reports, articles | Idea cards | Registrar |
| **Registrar** | Idea cards, results | Ledger, metric cards, deduplication notes | Lead, product |
| **Harness keeper** | Fact layer | Harness code, leak checks, competitor definitions | Analysts |
| **Analysts** (one per lane as needed) | One card, the fact layer | Pre-registered test, result, write-up | Adversary |
| **Adversary** | The card and raw data only | Independent rebuild and break attempts | Registrar |
| **Lead** | Everything, monthly | Priorities, the season report, questions for the owner | Owner |
| **Owner** | The season report | Rulings (what to publish, what a metric is for) | Stories |

Only the Lead commits to the lab's branch and only the owner turns a finding into a story.

---

## 12. What this run found (the machine in miniature)

Three proofs of concept were pre-registered (`prereg/`, five files, each committed before its test data was read), run on 1998-2025 and 2023-2025 data, and confirmed on the 2026 season fetched from MLB's Stats API (2,429 games). Full write-ups: `poc-callout-truth/RESULT.md`, `poc-metric-tournament/RESULT.md`, `poc-live-stuff/RESULT.md`, and the small data probe `poc-coverage-probe/RESULT.md`. Each write-up is the authority for its numbers. Gaps are in points of wOBA between the top and bottom tenth of plate appearances; brackets are 95% intervals.

### 12.1 What held and what did not

| # | Claim | Test | Result on data it had not seen | Grade |
| - | ----- | ---- | ------------------------------ | ----- |
| 1 | Batter-vs-pitcher history, hot and cold streaks and clutch splits tell you what happens next | 1.8 million held-out plate appearances, 2015-2025 | Carry 2%, 1% and −1% of face value. Dead as forecasts | X |
| 2 | Runners-in-scoring-position and home/away splits are personal traits | Same, then a tougher baseline | Gone once the baseline has career memory and a park term | X |
| 3 | Times through the order | Same | 21 points of wOBA by the third look (19, 24); 13 in 2023-2025 | C |
| 4 | A pitcher's own platoon split is real; a batter's mostly is not | Same | Pitcher: carry 12 to 16%, 15 to 20 points between tenths. Batter: 3 to 8% | C |
| 5 | The pitcher's fastball speed today, against his norm | 2025, then 2026 | 16 points (1, 31), then 31 (12, 47) | C+ (missed the correction narrowly on 2025; clear on 2026) |
| 6 | How a pitcher has fared so far today predicts the rest of his outing | Pre-registered replication, 690,287 held-out plate appearances | 36 points (30, 41); 21 (14, 29) in close games with every control; 20 (10, 31) rebuilt with no model | B |
| 7 | It is his strikeouts so far today, not his hits allowed | Pre-registered for 2026 | 24 points (6, 40); placebo −4. Hits and walks: 4 to 6, intervals include zero | B |
| 8 | A fitted five-part "stuff index" | Pre-registered for 2026 | 7 points (−7, 24). **Failed** | X |
| 9 | Pitch-type matchup (his results by pitch group × this pitcher's mix) | 2025, then 2026 | 2 points, then 10 (−1, 21); carry changes sign. Not established | D |
| 10 | Some of 420 generated season measures add to the public numbers for next season | Three season pairs, confirm on 2025 → 2026 | Pitchers: none (9 "significant" where chance gives 8). Hitters: bat speed and 90th-percentile exit velocity keep their sign; error cut 1.6%, interval includes zero | C; nothing new |

Grades are capped at B because the adversary in this run was the same agent as the analyst.

### 12.2 What the run taught about the machine itself

- **The harness earns its keep on the first day.** Every personal split "passed" until the tougher baseline was run. Sweet-spot rate had the tournament's three strongest results and was noise. The loudest lead is usually the wrong one.
- **The adversary earns more.** The same-day finding was re-read four times: too big by 40% (base state and score), then "really the lineup, not the pitcher" (a placebo with its own blowout bias), then "barely there" (a rebuild that only kept long starts, which is a survivorship trap), and finally about 20 points, mostly the pitcher's strikeouts. An analyst who stopped at any earlier step would have published something false.
- **Pre-registration bites both ways.** The stuff index was the run's planned headline and it failed; the write-up says so. The strikeout version was found afterwards, registered while 2026 was still downloading, and passed.
- **A frozen season is a strong judge even at small scale.** One season of pitch data gives intervals of about plus or minus 15 points of wOBA on an in-game effect. That is enough to kill and confirm effects of 20 points and not enough for 5. Pooling seasons, or Retrosheet's 27, is how small effects are settled.
- **Counting matters.** 420 candidates, 41 nominally significant, 16 expected by chance, 4 survivors, none new.

### 12.3 A first trust-label table for callouts

From these results, for the callout engine's fact kinds (section 9):

| Label | Fact kinds |
| ----- | ---------- |
| `expect` | Times through the order; the pitcher's fastball speed today against his norm; his strikeouts so far today against his norm; the pitcher's platoon split (shrunk); the league platoon effect |
| `describe` | Batter-vs-pitcher history; hot and cold streaks; a batter's own platoon, home/away and runners-in-scoring-position splits; clutch; a visiting batter's history at this park; how the pitcher did in his last outing; hits allowed so far today; a batter's recent exit velocity |
| not yet known | Pitch-type matchups (three-group version inconclusive); whiff rate today (one clear season of two); everything in lanes this run did not reach |

---

## 13. Build order

| Phase | What | Done when | Needs |
| ----- | ---- | --------- | ----- |
| **0. Decide** | Owner rules on D1-D6 | Decisions recorded | The owner |
| **1. Lake and fact layer** | Nightly export from BT's store; Retrosheet loader; manifests; rights records; the primitives with their leak tests | Any study can load any season of pitches and plate appearances with one call, and the canary test fails a leaky feature | An ADR for the research lake |
| **2. Harness and ledger** | The harness from this POC, hardened; the ledger seeded from the earlier study's `IDEAS.md` and this run; competitor definitions | The three POCs here re-run from the lake and reproduce their numbers | Phase 1 |
| **3. First product use** | Trust labels for callout fact kinds | The callout engine's fact pack carries the label and the templates obey it | The callout engine's own stories; an owner decision to use the labels |
| **4. The standing loop** | Scheduled scouts, analysts and adversary; cost ledger; March freeze | The 2027 freeze list is published before opening day | Phases 1-2; decision D4 |
| **5. First confirmation day** | November 2027: everything frozen in March is scored on 2027 | The first season report | A season |
| **6. Widen** | Minors; the private Savant lane; attribution studies | Each as its own proposal | Decisions D2, D5 |

Nothing in phases 1-2 needs a new vendor or a fan-visible change.

---

## 14. Decisions for the owner

- **D1. A research lake beside Postgres?** Parquet files (suggested: Cloudflare R2) read by scheduled jobs outside Workers, exported from BT's own store. Needs an ADR alongside ADR-018. The alternative, research queries in Neon, costs more and risks the product's database.
- **D2. Which repository holds the lab?** Public (as this branch is) for everything built on the Stats API and Retrosheet, with Savant-dependent lanes in the private Savant repository; or the whole lab private.
- **D3. May callouts carry a trust label,** so facts with no carry are worded as history and never as a forecast? This changes the fact pack and the template rules in the callout stories.
- **D4. A lab budget.** Lean (about $150 a season), standard (about $450), or heavy ($1,500 or more); and whether it sits inside the $100-a-month AI cap or beside it.
- **D5. The minors.** Ingest Triple-A game feeds from 2022 on: about 2,230 fully tracked games a season, roughly 12 hours of polite fetching for five seasons, the same terms exposure as MLB's feeds, and the only route to development and call-up questions. The lower levels showed little or no tracking in the probe.
- **D6. Outside competitors.** Whether any licensed source (betting lines as a forecasting competitor, salaries) is worth buying. The plan assumes none.
- **D7. What "better" is for,** per lane: fan understanding in the moment (callouts), player evaluation (pages), or credit (WAR). The same finding is worded and tested differently for each; the earlier study's rulings on WAR stand unless the owner changes them.

---

## 15. Risks, stated plainly

- **Most ideas fail, and that is the product working.** In this run's tournament, the pitchers' batch produced 9 "significant" candidates out of 158 where chance gives 8, and none survived; the run's own planned headline (the stuff index) failed its test. A machine that reports that honestly is worth more than one that finds something every week.
- **Public numbers are already good.** At season level there is little room above expected-contact stats plus strikeouts and walks. The machine's edge is more likely in the places public sites do not go: in-game state, the truth value of the facts fans are shown, credit between teammates, and anything needing every game since 1901 in one store.
- **Terms.** MLB's terms as written forbid what BT already does; the owner has accepted that exposure for the product. The lake adds no new requests if it is exported from BT's store. The minors would add requests.
- **One model grading its own work.** This run's weakness. The standing design separates analyst and adversary, and makes the unplayed season the final judge, which no model can game.
- **Rule changes.** 2026's ABS challenges moved the strike zone's enforcement; anything touching called strikes, walks or framing needs its era check before each season's freeze.
- **Survivor bias.** Playing-time floors drop players who lost their jobs; managers pull pitchers who look bad. Each write-up says which way this pushes its result.
