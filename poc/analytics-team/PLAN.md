# The analysis machine: the plan, rewritten from the team run

Written 4 December 2026. This replaces the theory in the first pass's plan (`poc/analytics/PLAN.md`) with what a full team run actually did and learned. The first plan's sections on the research lake, rights records, the fact layer and the registry still stand and are not repeated here. Nothing here is wired into the product, and nothing here is a story.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Where to find things:

- the brief every agent read: `COMMON.md`;
- the 393 ideas, clustered into 30 themes: `IDEAS.md`; the 24 picked for screening: `SHORTLIST.md`;
- the round-1 screens: `screen/` (`RESULTS.md`, and `NOTES.md`, the trap list);
- round 2: `round2/` and `round2/screen/`;
- the builds, their frozen tests and verdicts: `pocs/<ID>/` (`PREREG.md`, `DEV-RESULT.md`, `VERDICT.md`);
- the blind rebuilds and code adversaries: `verify/<ID>/`.

## 1. The machine in one page

```
ideate wide  →  condense  →  merge and shortlist  →  adversarial screen
     ↑                                                      |
     └──── trap list (every kill becomes a rule) ←──────────┤
                                                            ↓
judge once  ←  freeze in git  ←  code adversary + blind rebuild  ←  build on old seasons
     |
     ↓
verdict → trust label → callouts        failures and near misses → next round's ideas
```

Five things make it a machine and not a study:

1. **Ideas are cheap and wide; belief is expensive and narrow.** 433 ideas went in. 9 were built. 4 have been judged so far, and 2 passed.
2. **Every stage is a different agent.** The agent that has an idea never screens it. The agent that builds a test never checks it. The first pass was one agent grading itself; this run was not.
3. **Every kill leaves a rule behind.** The trap list (section 3) is the machine's memory. It is why round 2 survived screening at 5 in 7 where round 1 survived at 4 in 27.
4. **The test is frozen in git before the judge season is opened**, and the judge runs once.
5. **A season nobody built on is the judge.** In this run that was 2026, or 2025 where 2026 lacked a column. In the standing machine it is the season that has not been played yet.

## 2. The stages, who does each, and why that model

"Fable", "Opus" and "Sonnet" are the model tiers this run used. The reasoning matters more than the names: put the most inventive model where breadth and taste matter, and a careful, cheaper one where the job is narrow and well specified.

| # | Stage | This run | Model | Why |
|---|---|---|---|---|
| 1 | **Ideate by lens** | 14 agents, one lens each (physics, body, cognition, ecology, finance, game theory, information, machine, narrative, networks, other sports, signals, space, weird); 393 ideas | Fable | Creativity is the scarce input. Different lenses reach different ideas: the survivors came from finance, game theory, cognition, the weird lens, machine and body |
| 2 | **Condense** | 4 agents, each turning a few lens files into one row per idea with a harsh "promise" score | Opus | Reading and scoring, no invention. Nothing is merged or dropped here |
| 3 | **Merge and shortlist** | 1 agent: 30 themes, every idea placed exactly once (script-checked), 24 candidates with a claim, a metric, a named alternative, a test and a judge season | Fable | The one step that needs judgement across the whole space |
| 4 | **Adversarial screen** | 27 agents (24 plus 3 substitutes), one candidate each, told to kill it fairly: prior art by web search, validity attacks, a cheap probe on old seasons | Opus | Narrow, well specified, independent. Default is "kill" |
| 5 | **Round 2 ideation** | 5 lenses (habits, learning, umpires, data, wildcard), 8 ideas each, with the trap list in hand; each idea arrives with its own prior-art check, probe and honest rating | Fable | Invention again, now constrained by what killed round 1 |
| 6 | **Round 2 screen** | 7 agents on the best of the 40 | Opus | As stage 4 |
| 7 | **Build and pre-register** | One builder per survivor (10 builder runs; 9 frozen tests: C04, C06, C11, C15, R01 to R05), on development seasons only | Tier to be recorded by the lead | Careful code against a fixed brief (`pocs/BUILD.md`) |
| 8 | **Blind rebuild** | A fresh agent re-implements the test from the pre-registration's prose alone, never seeing the builder's code | Sonnet or Opus | If prose alone reproduces the number, the spec is a real contract. A cheaper model is a fair test of the prose |
| 9 | **Code adversary** | A fresh agent reads everything, code included, and tries to show the result is an artefact | Opus | The most valuable check in the run (section 4) |
| 10 | **Freeze** | The lead commits the pre-registration and code, with file fingerprints, before any judge season is opened | The lead | One hand on the lock |
| 11 | **Judge once** | The lead runs each frozen judge command once and writes the verdict | The lead | No agent that built a test ever sees its judge data |
| 12 | **Write up** | Verdicts, trust labels, summary for the owner | Fable | Synthesis |

Rules for every stage (`COMMON.md`): write only in your own folder; public data only; development seasons only; name the strongest public alternative; mark each outside claim as read or from memory; plain language. Only the lead commits.

## 3. The trap list: a standing checklist

Every line below killed or nearly killed a candidate in this run. Every ideation, screen and build agent reads the live list (`screen/NOTES.md`) before it starts. A new kill adds a line. This list is the machine's learning.

**Before proposing (novelty)**

- [ ] Search for prior art first. Nine of the 23 round-1 kills were already published (path to the count, the zone as a box, platoon from geometry, the league fear map among them).
- [ ] If the question is old but the published answer is a null with no numbers, say "overturns a published null with a measured size", not "new" (R02).
- [ ] If the design is borrowed and only the outcome is new, say so (R04).

**Is the measure even real?**

- [ ] Check split-half reliability inside a game before any outcome test. Several "today" measures were below 0.05 at twelve batters: pure noise.
- [ ] A league habit is not a player trait. Check whether a player's two halves agree before saying "this pitcher does X" (R01: they did not).

**What fakes an in-game effect**

- [ ] **The hook.** Managers pull struggling pitchers, so depth in the game is a selection variable and can flip signs.
- [ ] **Pitcher adaptivity.** Pitchers throw more of what just got whiffs, so "more looks, fewer whiffs" is partly selection. Control for it and run an other-pitch-type placebo.
- [ ] **The night.** Park, tracking calibration, heat and the opposing starter move everyone together. Compare a player with his teammates that night and run a night-average placebo.
- [ ] **Platoon selection.** Substitutes, relievers and pinch hitters are chosen for the platoon edge.
- [ ] **Batter experience and regression to the mean** in any contrast of extremes.
- [ ] **Unequal "equal" groups.** "Equally hard hit" must be matched on speed, angle and, where it exists, direction, and no handful of rows may carry the control arm (C04: 8 of 2,351 loud outs moved the estimate to the pass mark until the cells were trimmed).
- [ ] **Freeze the comparator.** Before-versus-after baselines can flip a sign.

**Placebos and controls**

- [ ] A placebo must be able to fail. Design one that shares the confounding: the other team's pitchers, the trip before, the sit after, two pitches back.
- [ ] Use real events no hypothesis names as negative controls. Random "same player, other game" decoys understate false alarms about twentyfold.
- [ ] A planted effect tests power, never bias.
- [ ] Cross-day familiarity effects are about twenty times smaller than within-game ones. Stop spending candidates there.

**Measurement**

- [ ] Umpires and the 2026 challenge system call at mid-plate. Statcast locations through 2025 are at the front of the plate. Rebuild height at mid-plate from the nine-number pitch path for any called-pitch work.
- [ ] The top of the listed zone drifted up from 2023 to 2025, and the 2026 zone is fixed per batter. Era-check anything about calls, walks or framing.
- [ ] Two sources, two scales: check that Savant seasons and Stats API seasons line up before judging across them. Best practice from R02: rebuild the old seasons into the judge season's format so development and judge run the same code.
- [ ] Use the two-class "own norm" rule: speed and spin fade over two or three starts; everything else uses this season plus last, shrunk to the league, fading slowly. Never "last five" for a rate.

**Power and the judge**

- [ ] One season gives about plus or minus 13 points of wOBA on a rest-of-outing gap. Compute the chance of passing if the development estimate is true, and print it in the pre-registration. Under about one half, say so up front.
- [ ] Bootstrap with enough draws that the seed cannot decide the verdict (R01 went from 300 to 4,000).
- [ ] Confirm the judge season has every column before choosing it. Check fill rates from file metadata, never by reading values.
- [ ] **Don't burn the judge.** A screen that runs the main test on the planned judge season spends it (C11's judge had to move from 2025 to 2026).
- [ ] The judge script must not be able to crash into something that reads as a verdict (C06).

## 4. The verification pipeline

**Screen → build → blind rebuild → code adversary → freeze → judge once.**

1. **Screen** (`screen/SCREEN.md`). One adversary per candidate, three fronts: prior art, validity, feasibility with a probe on old seasons. Verdict: build, build with changes, or kill. The required changes are binding on the builder.
2. **Build** (`pocs/BUILD.md`). Development seasons only. One function per calculation, shared building blocks reused. The builder writes the pre-registration: claim, metric, judge data, primary test with a numeric pass mark and "interval excludes zero", power, at most three secondary reads, placebos with the result each must show, every variant tried, what each outcome would mean, and the exact judge command. The judge command is dry-run on a development season.
3. **Blind rebuild** (`verify/VERIFY.md`, part A). Prose only. Verdict: agrees, disagrees, or spec ambiguous. In this run every rebuild on file agreed (C04, C06, C15, R01, R02, R03; C11 on one condition, a smoothing rule the prose had left out). Each also listed sentences to tighten.
4. **Code adversary** (part B). Verdict: clean, fix before judging, or invalid. In this run 7 of 8 said fix before judging and 1 said clean (R04). None said invalid. The fixes were real: a control arm resting on a few rows (C04), a crash path that printed a verdict (C06), a challenge-review field read wrongly (C11), a seed-dependent verdict (R01), a missing lookalike placebo (R03).
5. **Freeze.** Fixes are applied and marked in the pre-registration as verification fixes. The lead commits it with file fingerprints. Nobody has opened the judge season.
6. **Judge once.** The lead runs the frozen command once, saves the full output beside the verdict, and writes the verdict in plain language. A rule that fails by a hair fails.

Gaps to close next run: R04 has no blind rebuild on file and R05 has no verification folder. A test should not reach the judge without both checks.

## 5. The honesty rules

1. **The pass mark is frozen before the judge is opened.** It is a number, with a direction and an interval rule.
2. **Never loosen after looking.** R03 failed its own rule by 0.03 points on one placebo margin, on a placebo the code adversary had added. The effect looks real. It is recorded as a fail and a near miss. That is the rule working.
3. **A placebo flag is reported with the pass.** C04 passed on 2026, but the other-team placebo was not clean, so the verdict says "read as confounded" and gives the smaller defensible size.
4. **Disclose every choice made after seeing development data.** This run's list: C11's forecast floor was lowered from 0.50 to 0.15 after development showed 0.20 to 0.38; R01's first-pitch mark was set to "interval below zero" after development; C04's matching cells were trimmed after verification; C06's swing read was promoted to a co-primary; R03's second placebo was added by the adversary. Each is written into its pre-registration as such.
5. **Count the variants.** Every pre-registration lists how many specifications were tried.
6. **State the power.** A fail at low power is weak evidence against, not a refutation (R05 goes to its judge at about 35 to 40 percent).
7. **Say what kind of claim it is.** "Describe" (true behaviour, no forecast, no run value) and "expect" (carries forward, with a size) are different, and the pre-registration says which before the judge runs.
8. **Related results are not independent.** C04, R01 and R03 are one family ("running from a pitch"); C06 and R05 share an exposure definition. A pass for two is not two discoveries.
9. **A spent season is spent.** A season used in development, or by a screen, never judges that family.
10. **Report failures as prominently as passes.**

## 6. Data strategy

**Keep the raw feed, whole.** The first pass fetched 2026 and kept only the columns it thought it needed. That cost this run a judge season for anything needing bat tracking, spray, run values or exit speed on fouls. The fix was a full re-fetch of every 2026 game feed, all fields, about 340 MB compressed, git-ignored, at the polite rate (`lib/fetch_raw_feeds.py`). The rule from now on:

- store each game's raw feed once, compressed, immutable, one file per game, with a completion marker;
- derive extracts from the raw files, never from a second request;
- development code never opens a judge season's raw files; only judge code does.

**Columns that turned out to matter** (each decided whether an idea could be judged at all):

- the nine-number pitch path (release point, velocities, accelerations), for mid-plate location;
- exit speed, launch angle and distance on every contact, fouls included;
- hit coordinates, for spray-matched comparisons;
- bat speed and swing length;
- the call code and the description text, both;
- review and challenge detail, so the umpire's original call can be recovered;
- the plate umpire;
- non-pitch events (steals, pickoffs, wild pitches), substitutions and fielders;
- the score, or enough to rebuild it.

**Sources.** Retrosheet (1998 to 2025 here) remains the long-history base and the best-licensed. Statcast pitch data 2023 to 2025 is the development ground. The Stats API full feed is the judge-season source and should become the format every season is held in.

**Next source: Triple-A.** The first pass's probe found full pitch and batted-ball tracking in every sampled Triple-A game from 2022 on, about 2,230 games a season. It would roughly double recent tracked pitches. For this machine that means two things: more power for in-game effects that one MLB season cannot settle, and a second, independent league to judge on. It is the owner's decision (first-pass D5).

**Rights and hygiene** are unchanged from the first plan: honest User-Agent, one request per 3.5 seconds, no workarounds, no third-party data files in the public repository, the Retrosheet notice on every write-up that uses it.

## 7. The yearly cycle

| When | What |
|---|---|
| **November** | Judge day. Once the season's data has settled, the lead runs every frozen judge once. Verdicts and trust labels are updated. Published facts are re-tested on the new season |
| **December to January** | Ideate. Lenses run with the trap list and the year's verdicts, failures and near misses. Condense, merge, shortlist |
| **January to February** | Screen, then a second ideation round on what the kills taught. Build survivors on past seasons |
| **February to March** | Blind rebuilds and code adversaries. Fixes applied. **Freeze by opening day**: every pre-registration committed, the list of what the coming season will judge published |
| **In season** | Nightly: store the day's raw feeds. No judging. Development on past seasons only |

This run compressed the whole cycle into days by judging on seasons already played. That works once per season per family. The unplayed season is the only judge that can never be spent early.

## 8. How it scales

- **More lenses.** Ideation is parallel and independent; cost grows in a straight line. Add lenses where survivors came from (habits and behaviour, learning, umpires) and lenses nobody has tried.
- **More rounds.** Round 2 cost a fraction of round 1 and yielded more survivors. The natural shape is a wide first round, then short constrained rounds until the survival rate stops rising.
- **More seasons.** Pooling two judge seasons took R04's chance of passing, if true, from 0.71 to 0.92. Small effects need pooled seasons.
- **Triple-A.** More data, and a second league as an independent judge.
- **Families.** A confirmed fact seeds siblings (C04 led to R01 and R03) that reuse its code and norm.
- **Shared harness.** Leads from the kills that should become shared tools: a negative-control and planted-effect module; the mid-plate location rebuild; the two-class norm rule; a tracking-calibration monitor from pitch drag.
- **What does not scale by adding agents:** the lead's freeze and judge steps, and the owner's decisions. Keep both small and serial.

## 9. What it costs to run

This run's cost is the lead's estimate from per-agent token counts, not a measured bill. It is roughly one to two hundred dollars in all:

| Stage | Tokens | Model | Estimated cost |
|---|---|---|---|
| Fable agents (19 ideation lenses, the merger, the writers) | about 3.3 million | Fable | about $40 |
| Opus agents (condensers, 34 screens, builders, adversaries) | about 11.5 million | Opus | about $70 |
| Sonnet rebuilds | about 0.5 million | Sonnet | a few dollars |
| The lead's own coordination | | | tens of dollars more |

Prompt caching lowers these figures; the large share of input tokens makes the upper end unlikely.

| Per | Cost |
|---|---|
| Screened candidate | about $3–5 |
| Frozen test | about $15–20 |
| Judged pass | about $25–40 |

The full 2026 feed re-fetch took about 2.5 hours at the polite rate, kept 340 MB, and cost nothing but time.

Shape of the cost, without numbers: ideation and builds are the large items; screens and adversaries are many but narrow; compute and storage are close to free (every run fit in one core, 2 to 3 GB and under 15 minutes).

## 10. Measured yield

| Step | Round 1 | Round 2 |
|---|---|---|
| Ideas | 393 from 14 lenses | 40 from 5 lenses |
| Screened | 27 | 7 |
| Survived screening | 4 (15%) | 5 (71%) |
| Killed | 23: 9 already published; others noise, a hidden mechanism, or too little power | 2: one already published, one claim that did not hold |

The jump from 15% to 71% is the trap list. Round 2's agents had to check prior art, probe, and dodge every recorded trap before proposing.

From screen to verdict:

- **9 frozen tests, all judged.**
- **Pass, 5:**
  - **R02, the long sit:** 2026, 5 of 5 marks.
  - **C04, the retreat:** 2025 clean, at the margin; 2026 with a placebo flag; honest size about 3 points.
  - **C06, the first look:** 2026, both co-primaries: box swing −8.6, whiff per swing +6.1.
  - **R01, the next-meeting retreat:** 2026, tests 1 and 2, placebos clean.
  - **R04, the wall lottery:** 2025 and 2026 pooled, −2.9.
- **Fail, 4:**
  - **C15, the bat speed tape:** 2025.
  - **R03, the loud foul:** 2025, a near miss by 0.03 on one placebo margin.
  - **C11, tonight's zone:** 2026. Persistence (a) passed, but the forecast gain (b) crossed zero. That gain shrank in the first challenge-system season and had been falling since 2023.
  - **R05, swinging teaches:** 2026, low power as pre-registered, and the neighbour placebo failed.
- Code adversaries changed 7 of 8 tests before judging. No rebuild disagreed.

All five passes are "describe" facts about behaviour: what pitchers and hitters do after an event. None is a run-value edge, and the write-ups say so. The two tests of a true forecast (C11 and C15) both failed. Whether this machine can find a new forecast that beats the best public alternative is still open. The honest finding of this run is that in-game behaviour is where new, true, publishable facts are; season-long and next-at-bat forecasts are crowded or too noisy.

## 11. From verdict to callout

Each judged fact gets a trust label that the callout fact pack carries, as the first plan proposed. This run adds a fourth case and two rules.

| Label | Meaning | From this run |
|---|---|---|
| `expect` | Carries forward, with a stated size | Nothing new yet. First-pass entries stand (third time through the order, strikeouts so far today, fastball speed against his norm, the pitcher's platoon split) |
| `describe` | True league behaviour with a measured size; no forecast, no run value | R02: first fastball after a long sit, about half a mile an hour slower. C04: about three points less of the homered pitch group over the next fifteen pitches |
| `lead` | Looks real, not proven to the frozen standard. Not shown to fans | R03, the loud foul |
| `avoid` | Tested and failed, or shown to mislead as a reason | C15, bat speed tonight as a forecast. First-pass entries stand (batter versus pitcher, streaks, clutch) |

Rules for wording:

1. **Quote what happened tonight in the player's own counts**, and the league tendency as a league tendency. Never a per-player rate for a league habit. ("He's gone away from the slider since that homer: three of his last fifteen, down from his usual five.")
2. **A describe fact never implies an outcome.** No "so expect".
3. **Wording rules are part of the pre-registration** (R01: "the staff shows him less", never the reaction of one pitcher).
4. **A label changes only on judge day**, and a published fact that fails its yearly re-test is demoted.

## 12. Decisions for the owner

Carried over from the first pass, still open: the research lake beside Postgres (D1); which repository holds the lab (D2); trust labels on callouts (D3); the lab budget (D4); Triple-A (D5); any paid outside source (D6); what "better" is for, per lane (D7).

New from this run:

- **D8. Keep raw feeds for every season from now on?** The whole feed, compressed, one file per game.
- **D9. Is a "describe" fact with a measured size worth a callout?** Both passes so far are of this kind.
- **D10. How strict is the rule on near misses?** The plan above keeps R03 as a fail and re-registers it for the next unplayed season. The alternative, a second judge season already played, is weaker.
- **D11. Does the standing machine run the full team each off-season, or a lean version** (fewer lenses, one round)?
- **D12. Should the machine aim next at forecasts or at behaviour facts?** Behaviour facts survive more easily; forecasts are what "explains outcomes better than any alternative" asks for.
