# Proposals for proofs of concept

Thirteen proposals, ranked by value to fans and strength of evidence over effort. The first three were run in this session, plus a small version of P11. Each file gives the hypothesis, the data, the method, the test that would prove or kill it, the competitor it must beat, the effort and the cost. Costs are estimates of agent runs at list prices; compute is negligible throughout.

| Rank | Proposal | Fan value | Evidence now | Effort | Cost | Status |
| ---- | -------- | --------- | ------------ | ------ | ---- | ------ |
| 1 | [P01 The callout truth test](P01-callout-truth-test.md) | Very high | C (survivors); dead kinds are firmly dead | Done; 1 day to harden | about $10 | **Run** |
| 2 | [P02 Is he missing bats today?](P02-is-he-missing-bats-today.md) | High | B (two pre-registered passes); one pre-registered failure | Done; 3 days to harden | about $25 | **Run** |
| 3 | [P04 Trust labels for callout facts](P04-trust-labels-for-callouts.md) | Very high | Follows from P01 | 2 days | none | Proposed; needs decision D3 |
| 4 | [P13 How much of a platoon split to believe](P13-true-platoon-card.md) | High | C (from P01) | 3 days | about $10 | Proposed |
| 5 | [P05 What changed for him: the early-signal watch](P05-what-changed-early-signal.md) | High | C (earlier study) | 1 week | about $15 | Proposed |
| 6 | [P03 The metric tournament](P03-metric-tournament.md) | Indirect (the engine) | C; nothing new at season level | Done; 1 week to widen | about $30 | **Run** |
| 7 | [P10 The decision ledger](P10-decision-ledger.md) | High | C in parts (earlier study) | 1 week | about $25 | Proposed; best after the 2027 season |
| 8 | [P11 Coverage probe](P11-coverage-probe.md) | Indirect (data) | Measured in small | Half a day | none | **Small version run** (`../poc-coverage-probe/`) |
| 9 | [P06 From Triple-A to the majors](P06-minors-translation.md) | High on debut days | None yet; the data exists (probe) | 2 to 3 weeks | about $40 | Proposed; needs decision D5 |
| 10 | [P12 The residual atlas](P12-residual-atlas.md) | Indirect (ideas) | None yet | 3 to 4 days | about $15 | Proposed |
| 11 | [P09 Fielder credit after the shift limits](P09-fielding-after-the-shift-limits.md) | Moderate; high for WAR | Gap named by the earlier study | 1 week | about $25 | Proposed; Savant data, private repository |
| 12 | [P07 Availability: workload and fade](P07-availability-and-workload.md) | Moderate | Weak prior | 2 weeks | about $30 | Proposed; owner question on health wording |
| 13 | [P08 Do a pitcher's pitches help each other?](P08-arsenal-interaction.md) | Moderate | Discouraging prior | 2 to 3 weeks | about $50 | Proposed; lowest priority |

## How the ranking was made

- **Fan value**: would a fan watching a game or reading a player page learn something true they could not get from the raw numbers?
- **Evidence now**: the grade from `PLAN.md` section 6.6. A is pre-registered, confirmed on a frozen season and survived an independent adversary; nothing here is A yet, because this run had no independent adversary.
- **Effort and cost**: to reach a product-ready answer, including an independent rebuild.

P04 ranks third although it is not a study: it is the cheapest way to turn P01 and P02 into something fans see.

## What the three runs say about where to look next

1. **In-game state is open ground.** Three of the four things that passed on unseen data are about today (speed today, whiffs today, strikeouts today). Public sites publish season numbers; almost nobody publishes what today's signs are worth.
2. **Season-level player measurement is crowded.** The tournament found only what Savant already publishes. New value there needs new data (Triple-A, P06) or a different question (ageing, change detection, P05).
3. **The truth value of popular facts is itself a product.** The dead kinds in P01 are as useful to a callout engine as the live ones.
