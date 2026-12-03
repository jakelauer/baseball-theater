# P04. Trust labels for callout facts

**Lane:** in-game state / product. **Kind:** predicts. **Status:** proposed; builds directly on P01's results.

**Hypothesis.** A callout engine that knows which fact kinds carry forward (and by how much) shows fewer misleading callouts and more true ones, at no extra model cost.

**Data.** BT's stored games; the recorded games the callout rules were drafted against; P01's carry-rate table.

**Method.** Add a `trust` field (`expect`, `describe`, `avoid`) and a plain-unit size to each fact kind in the fact pack. Replay recorded games through the draft callout rules with and without the labels. Count: callouts whose wording changes; callouts dropped; callouts that word a zero-carry fact as an expectation (should be none with labels).

**The test that proves or kills it.** On a frozen sample of 2027 games: for callouts worded as expectations, does the next plate appearance go the way the callout implied more often than the baseline says? With labels the hit rate should beat the unlabelled engine's; if labelled and unlabelled engines do equally well, the labels are not earning their keep.

**Competitor.** The same engine without labels (every fact worded however the template likes).

**Effort.** Small: a table, a field, a prompt line, a replay script. About two days once the callout engine's stories exist. **Cost:** none beyond the engine's own Haiku calls.

**Risk.** Honest wording can be duller. Mitigation: `describe` facts are still shown; they are just not sold as forecasts.
