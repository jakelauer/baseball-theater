# C11 build adversary: tonight's zone by the third inning

**Verdict: FIX-BEFORE-JUDGING.** The development result is not an artefact of the battery, the count model, catcher framing, a league-wide date shock, the venue across days, the bootstrap unit or a noise-passable interval. But the 2026 judge path has one real defect, and three smaller ones should be fixed while 2026 is still closed:

1. The feed parser misses ABS challenges stored on the **play** rather than the pitch. These are challenges of the pitch that ends a plate appearance. Overturns that create a strikeout or a walk would keep their final call as the "original".
2. The flip rule flips every overturned review on a take, ABS or not.
3. Test (b)'s ratio leg cannot fail when the career gain is zero or negative.
4. A same-day placebo (doubleheaders) cannot rule out that much of "tonight's zone" is shared by the day at that park rather than the umpire.

On a 2026-like fixed per-batter zone, power is about 0.57, not about 0.75. The exact fixes are at the end.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

**Scope.** I read everything: PREREG, DEV-RESULT, `zone.py`, `judge.py`, `dev.py`, `dev_extra.py`, `dryrun_adapter.py`, `test_feed_info.py`, the extract fetcher `poc/analytics/lib/fetch_statsapi_season.py`, and the ABS table builder's code (not its 2026 parquet). The data were Statcast 2023–2025 and the three 2024 sample feeds in `round2/scratch/data/feeds/`. **No 2026 file was opened.** Everything ran on 1 core, with a peak of 1.2 GB.

Scripts are in this folder and run from the worktree root. Outputs are in `scratch/`.

| Script | What it checks |
|---|---|
| `feed_probe.py` | where review details live in the feeds; whether the feed's umpire IDs match the priors' IDs |
| `fix_feed_info.py` | the proposed parser and flip rule, with injected cases |
| `attack.py` | reproduction; same-night placebo; edge regions; adaptivity; permutation null for (b); 2026-like zone (`abs`); richer league model (`rich`) |
| `attack2.py` | side-only and top/bottom-only primary; priors from the judged season only |
| `attack3.py` | zone size against zone shift, with venue and umpire placebos and doubleheaders |
| `attack4.py` | catcher framing |
| `attack5.py` | power under the 2026-like zone |
| `attack6.py` | intervals clustered by umpire; duplicate keys |

## 0. Reproduction

`attack.py base` reproduces the builder's numbers exactly:

- (a) cross-half: 0.068, 0.060 and 0.066;
- (b) gain: 4.3, 3.9 and 5.0 ×10⁻⁴;
- ratio to the career gain: 0.20, 0.24 and 0.38.

## 1. The 2026 judge path

### 1a. Play-level ABS challenges are missed (real defect)

In Triple-A game 752239 (2024), the feed's own summary `gameData.absChallenges` counts **3** challenges: home 1 successful and 1 failed, away 1 successful. `zone.feed_info` finds only **2**. The third is the challenge of a called strike three (atBatIndex 10, "Mud Hens challenged (pitch result), call on the field was upheld"). It is stored at `allPlays[].reviewDetails`, the play, not on the pitch event (`feed_probe.py`).

The extract's `review` flag is `bool(pitch's reviewDetails)`, so it is False on that pitch too.

This one was upheld, so it does no harm. But the same storage applies, by every sign in the feed, to any challenge of the pitch that ends a plate appearance. That includes the two overturns that matter most:

- a ball overturned to strike three, which turns the play into a strikeout;
- a strike overturned to ball four, which turns the play into a walk.

The ABS table has columns for exactly these (`is_strikeout_overturn`, `is_walk_overturn`). For those takes:

- the feed parser has no review;
- the extract says not reviewed, so `known` stays True;
- `y` = the final, ABS-corrected call.

The primary is defined on the original call, so these takes are mislabelled silently. They sit at the edges, in the counts where challenges cluster. The likely effect is attenuation, not a false pass. But the primary is then not what PREREG says it is, and S3 (final against original) is blurred.

The diagnostics cannot see it either. `feed_vs_table_overturn_agreement` and the fallback join both look only at takes the extract flagged `review`.

The mock dry run cannot catch it, for two reasons. It puts every mock review on the pitch with the extract's `review` = True. And it never overturns a non-ABS review. So its "100% original-call accuracy" is a test that cannot fail for either class.

### 1b. Non-ABS overturns are flipped to the opposite call (defect)

`flip_from_feeds` flips any take whose `reviewDetails.isOverturned` is true, whatever the `reviewType`.

Take a replay review that overturns a hit-by-pitch to a ball. The final call is `B`, and it is reviewed and overturned, so it becomes a **called strike** (`y` = 1). That pitch is usually far inside, with a league p near 0. It adds about +1 to one cell's Σr with almost no Σp(1−p), which moves that half's three-inning surplus by a large amount.

`fix_feed_info.py` injects such a review into each sample feed. The fixed rule marks it unknown; the frozen rule would flip it. In the sample feeds the only non-ABS reviews were `NO` on a foul and `MA`/`MP` at the play level on hits. None hit a take, so the frequency on 2026 is unknown. The judge does print review types, but only on extract-flagged takes.

### 1c. What holds up

- **Umpire IDs carry into 2026.** On both MLB sample games, the feed's home-plate official ID (639723, 658292) is among that date's Retrosheet `umphome` IDs mapped through Chadwick. So the 2023–25 priors attach to 2026 umpires.
  - This matters for the ratio leg. If the IDs did not carry over, priors would come from 2026 alone. On 2025 that drops the career gain from 13.1 to 11.2 ×10⁻⁴ and lifts the ratio from 0.38 to 0.50 (`attack2.py`).
- **Pitch keys.** The extract and the feed both use atBatIndex and the 1-based isPitch index (fetcher lines 45–52). They match.
  - However, `feed_info` stores the feed's call code and `flip_from_feeds` never compares it with the extract's `call` at the same key. That free alignment check is unused.
- **Plane.** The league model is refit inside 2026 on whatever plane `px`/`pz` use. Priors are surplus against each season's own model, so a plane change between 2025 and 2026 cannot pass as a game effect. The plane check against the ABS drawer is informative if the drawer is mid-plate, as the cited Savant changelog says. The mock's plane check is circular by construction, since the table = `px` + noise. That does not matter, because the test is valid on either plane. The builder's front-plane development run also passes (0.065, 0.049, 0.062).
- **Week × height-band offsets and league-wide drift.** A same-night placebo is the NOTES "night-average placebo": this game's early read against the late deviations of all **other** games that date. It is null every season: −0.003, 0.000 and −0.001, all intervals including 0. Removing that date mean leaves the primary at 0.077, 0.063 and 0.072. So nothing league-wide on a date fakes the covariance in development.
  - The offsets do not absorb a **width** drift (they are per height band only). 2026's challenge-era edge shifts could be larger. Printing this placebo on 2026 is cheap (fix 6).
- **Margin rebuild.** `load_statsapi` filters `pitch_n > 0` **before** `rebuild_margin`. A pitchless plate appearance (an automatic intentional walk) therefore drops out of the base-state chain. The play after it under-counts a run when one scores. The effect is minor: margin is a weak covariate in both arms. The mock cannot show it, because Statcast has no pitchless rows.

## 2. Can something other than the umpire fake the cross-half covariance?

The cross-half pairs early calls of one battery with late calls of the other, so they share no pitcher, catcher or hitter. What remains shared is the umpire, the day, the venue (including its tracking calibration) and the series.

### 2a. Series and venue across days: no

The table below is pooled over 2023–25 (`attack3.py`). The size statistic S is the frozen overall surplus.

| Neighbour (another plate umpire unless stated) | Cross-half covariance [95%] |
|---|---|
| within the game (the primary) | 0.064 [0.051, 0.079] |
| next game of the series (= P1a) | 0.011 [−0.006, 0.026] |
| same venue within 4 days, other series (= P1b) | 0.003 [−0.018, 0.020] |
| the umpire's next game, same umpire (= P2) | −0.000 [−0.013, 0.013] |

### 2b. The same day at the same venue: cannot be ruled out

Doubleheaders share the day, the venue, the calibration and both teams, but not the plate umpire. There are 90 doubleheaders over 2023–25.

- Game 1's early read against game 2's late read gives **0.122 [0.001, 0.255]**.
- The primary measured inside those same 90 games is 0.112 [0.006, 0.213].
- By season: 0.099, 0.211 and 0.039, with 27–34 games each and every interval including 0.

This is underpowered: the standard error is about 0.065. It does not prove the effect is the day rather than the umpire. But it is the only placebo that shares the night, and its point estimate is as large as the effect itself.

So the development data cannot attribute "tonight's zone" to the umpire. Several things don't follow:

- DEV-RESULT's fan fact, "an umpire's zone moves more from night to night than umpires differ";
- the callout's framing;
- PREREG's "(a) fails: … or it was always the battery".

The PASS/FAIL tests themselves are still valid. (a) asks whether the zone persists beyond the battery. (b) asks whether it improves a forecast. Neither needs the source to be the umpire.

On 2026 there will be roughly 30–45 doubleheaders, so this cannot be settled by the judge alone.

### 2c. Zone shift, not just zone size; tracking calibration is real for the horizontal part

Split by edge region, the cross-half covariances look like this (2023, `attack.py edges`):

- top with top: 0.55;
- bottom with bottom: 0.27;
- top with bottom: **−0.13** (negative in all three seasons).

That is a vertical shift of tonight's zone, shared by both batteries, on top of a size effect.

Contrasts defined in every game (`attack3.py`, pooled):

| | within game | next series game | same venue, other series | doubleheader | umpire's next game |
|---|---|---|---|---|---|
| vertical shift V (upper minus lower) | 0.160 [0.131, 0.195] | 0.036 [0.006, 0.065] | 0.015 [−0.022, 0.050] | 0.140 [−0.02, 0.30] | −0.040 |
| horizontal shift H (catcher-view right minus left) | 0.091 [0.035, 0.150] | 0.060 [−0.007, 0.115] | **0.069 [0.010, 0.132]** | 0.06 [−0.27, 0.37] | −0.033 |

Reading the table:

- **Horizontal shift is mostly the venue.** 75% of it reappears days later, under other umpires and another series. An umpire's slot moves with batter side, so a fixed catcher-view offset is tracking calibration.
- **The vertical shift carries partly to the next day of the series.** The next-game value is 0.036, about 22% of the within-game value.
- **The size statistic does not carry across days** (§2a). The calibration offsets roughly cancel in the overall surplus.

The negative "umpire's next game" values are the expected small bias from leave-out season means that include the neighbour game.

### 2d. Catcher framing: no

Across games, the home catcher's season framing level and the visiting catcher's are uncorrelated (r = −0.03, −0.01 and −0.03). Subtracting each half's catcher level from that half's deviations leaves the cross-half covariance at 0.057, 0.049 and 0.063, every interval above 0 (`attack4.py`).

### 2e. A crude count model: no

The richer league model uses 12 counts × pitcher hand × pitch class (FB / breaking / other) instead of 4 count groups (`attack.py rich`). It gives:

- (a): 0.070, 0.059 and 0.065;
- (b) gain: 4.9, 3.5 and 5.0 ×10⁻⁴, ratios 0.20, 0.21 and 0.34;
- every part passes.

## 3. The ratio floor, and tests that cannot fail

### The ratio leg is vacuous when the career gain is zero or negative

The rule is `pass = ci[0] > 0 and gain >= RATIO_FLOOR * car` (zone.py line 667). If the career gain `car` ≤ 0, the right side is ≤ 0. Any gain whose interval excludes zero then passes the ratio leg automatically.

`ratio` is printed as `nan`, and judge.py line 81 prints "gain/career nan >= 0.15 **no**" beside "-> **pass**". The same holds for (a): `c >= 0.5 * s` passes trivially if the same-half covariance is ≤ 0.

This is not far-fetched in 2026. The career gain fell from 22.1 to 16.4 to 13.1 ×10⁻⁴ over 2023–25, which DEV-RESULT reads as umpires converging. ABS gives umpires every reason to converge further. The denominator is what makes the 0.15 floor easy:

- priors from the judged season alone lift 2025's ratio from 0.38 to 0.50;
- a shrinking career gain lifts it further;
- at zero or below, it cannot fail.

### The floor itself

0.15 was set after development showed 0.20, 0.24 and 0.38. PREREG says so plainly. Under the 2026-like zone, the development ratios are 0.17, 0.21 and 0.19 (§4), so the floor sits just under what the method produces.

### Noise cannot pass (b)'s interval leg

With the cross-half early read permuted across games (2025, 20 permutations), the mean gain is −0.07 ×10⁻⁴. **0 of 20** intervals exclude zero. The cross-fitting makes a noise regressor cost log loss.

### The intervals hold up under umpire clustering

Clustering by umpire instead of game leaves the intervals almost unchanged:

- (a) lower bounds: 0.044, 0.039 and 0.047;
- (b) lower bounds: 1.19, 0.60 and 2.47 ×10⁻⁴.

### Placebo marks that barely bind

- **P1a and P2 flag only if a placebo reaches the full primary.** 2023's P1a, 0.028 (41% of the primary), would print "ok".
- **N1 (pitch speed) does not share the confound that matters.** That confound is location tracking (§2c). NOTES warns that negative controls must share the confounding.
- **The mock's checks cannot fail** for play-level overturns, non-ABS overturns or the plane (§1a, §1c).

## 4. Challenge-era effects and the 2026 zone

### Pitcher and batter adaptivity is small in development

How the other half's late take mix responds to the early read:

- correlation with the share of edge takes: −0.015, −0.022 and −0.020;
- correlation with the mean league p of late takes: −0.045, −0.007 and −0.055.

Pitchers do throw slightly more off the plate after a generous early zone. The league model conditions on location, and the richer model (§2e) changes nothing, so this does not fake the effect.

Under challenges, pitchers and batters may change where they throw and what they take. That moves the location mix, which the in-season model absorbs. Umpires learning from an in-game overturn would shrink late persistence, which works against a PASS, not for it. I found no mechanism by which challenges create cross-half persistence in **original** calls, provided the original calls are rebuilt correctly (§1a, §1b).

### The 2026 zone removes part of the development signal

In 2026, `sz_top`/`sz_bot` are fixed per batter (ABS: 53.5% and 27% of height). Through 2025 they were Hawk-Eye's per-pitch estimate, measured that night by that park's system. `attack.py abs` gives every batter a fixed zone: bottom = his season median, top = bottom × 0.535/0.27.

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| (a) cross-half (builder) | 0.051 (0.068) | 0.066 (0.060) | 0.057 (0.066) |
| (b) gain ×10⁻⁴ (builder) | 3.3 [0.95, 5.9] (4.3) | 4.3 [1.0, 7.7] (3.9) | **2.5 [−0.02, 5.1]** (5.0) |
| (b) ratio (builder) | 0.17 (0.20) | 0.21 (0.24) | 0.19 (0.38) |
| (b) pass | yes | yes | **no** |

Power, using the builder's own `dev.power_*`:

| | 2024 | 2025 |
|---|---|---|
| (a) | 0.99 | 0.91 |
| (b) | 0.72 | **0.43** |
| PASS | **0.66** | **0.49** |

That compares with PREREG's 0.63 and 0.87. So:

- **Power is about 0.57, not about 0.75.** A 2026 FAIL on (b) would be unsurprising, and PREREG's "expected outcome PASS" framing should be restated before judging.
- A fixed zone also makes the league model coarser: log loss is 0.170 against 0.161. So the drop is part noise and part the loss of a shared per-night zone measurement. These cannot be separated on development data.

## 5. The VERIFY.md checklist

| Check | Finding |
|---|---|
| Leakage | None. Priors, last-3, venue and series use strictly earlier dates (`dates < dates[j]`, so doubleheaders never see each other). The league model is 2-fold out of game. Week offsets use other games of the same week, which applies equally to the alternative and the full model. |
| Off-by-one | None. Innings 1–3 against 4–9. Same-date games excluded from priors. |
| Joins | No duplicate (game, pitch) keys in any development take table. The umpire join matches 100%. Two cautions: the 2026 feed merge would duplicate rows if the review list ever held two rows per key (fix 1 dedupes); and the margin rebuild drops pitchless plate appearances (§1c). |
| Outcome-dependent filters | The edge band uses league p, not y. `known` drops only unresolved reviews, but play-level overturns are wrongly kept as known (§1a). |
| Signs | All fitted. Placebo signs are as expected. |
| Placebos that can't fail | P1a and P2 marks are lax; N1 does not share the tracking confound; the mock checks are blind to §1a, §1b and the plane (§3). |
| Judge reading different columns | `park` is the venue ID in 2026 and team+season in 2023–25. This is harmless: neither carries across seasons. `catcher` is NaN in 2026 and unused by the primary. Review placement differs (§1a). |
| Pass mark noise could pass | No (permutation 0/20; the intervals hold under umpire clustering). But the ratio leg is vacuous at career gain ≤ 0 (§3). |
| NOTES traps | Plane: mid-plate rebuild used. `sz_top` drift: model refit per season. Night confound: same-night placebo null; the same-day doubleheader placebo is not (§2b). Negative controls must share the confound: N1 does not. Adaptivity: small. Judge not burned: no 2026 opened. |

## Exact fixes before judging (2026 still closed)

### 1. Read play-level challenges

In `zone.feed_info`, after the pitch loop for each play, add the play-level `reviewDetails`. Also read `additionalReviews` at both levels. Attribute a play-level ABS challenge to the play's last isPitch event, and return `gameData.absChallenges`. The working code is `feed_info_fixed` in `verify/C11/fix_feed_info.py`:

```python
prd = play.get("reviewDetails")
if prd and ps:   # ps = the play's isPitch events
    for r in [prd] + list(prd.get("additionalReviews", [])):
        if r.get("reviewType") == "MJ":
            rev.append({"at_bat": ab, "pitch_n": len(ps), "ot": int(bool(r.get("isOverturned"))), "rtype": "MJ",
                        "team": r.get("challengeTeamId"), "call": ps[-1]["details"].get("call", {}).get("code")})
```

In `flip_from_feeds`, drop duplicate keys first (keep the overturned row). Then set `known` from the feed's own review list, not the extract's `review` flag: a take with a feed review is resolved even if the extract says not reviewed. Tested OK on the three 2024 sample feeds, including an injected play-level overturn that the frozen parser misses.

### 2. Flip only ABS challenges

In `flip_from_feeds`, flip only when `ot == 1 and rtype == "MJ"`. An overturned take review of any other type is `known` = False and dropped from the original-call read.

The judge must print overturned take reviews by type. It must **stop before outcomes** if:

- no `MJ` appears (2026 MLB used a different code), or
- another type has more than 20 overturned takes.

### 3. Add a reconciliation that can fail, printed before outcomes

Two checks, each stopping the judge if under 99%:

- the share of feed games whose parsed `MJ` count and overturn count equal `absChallenges` used and successful;
- the share of reviewed keys where the feed's call code equals the extract's `call`.

Also compute feed-against-table overturn agreement over every take the table matches, not only extract-flagged ones.

### 4. Make the ratio leg real

In `test_b`, write `pass = ci[0] > 0 and car > 0 and gain >= RATIO_FLOOR * car`. In `test_a`, write `pass = ci[0] > 0 and s > 0 and c >= 0.5 * s`.

Print the legs from the same expressions as the verdict. Also print the career gain's own game-bootstrap interval. If it includes zero, the verdict line says "ratio leg uninformative".

### 5. Restate the attribution and the power before judging

- Change the fan fact and the callout from "the umpire's zone tonight" to "tonight's zone". Add a sentence: "development data cannot separate the umpire's night from what the day shares at that park (doubleheader placebo 0.12 [0.00, 0.25] against 0.11 within the same games)."
- Change the "(a) fails" reading accordingly.
- Replace "power about 0.75" with "about 0.55–0.75. On a fixed per-batter zone, as 2026 has, development power is 0.66 (2024) and 0.49 (2025)."

### 6. Add two printed placebos (they do not change PASS or FAIL)

- **P3, same night, other venues** (`attack.py night_placebo`). Expected to include 0.
- **P4, doubleheader partner, other plate umpire** (`attack3.py`, `neighbour(…, "dh")`). Print it for 2026 and pooled 2023–26. Expected: below the primary measured on the same games. It is reported as description because it is underpowered.

### 7. Smaller fixes

- Run `rebuild_margin` before the `pitch_n > 0` filter.
- Extend `dryrun_adapter` so its checks can fail:
  - store some plate-appearance-ending mock overturns at the play level with the extract's `review` = False;
  - add some overturned non-`MJ` reviews on takes;
  - re-run `judge.py 2025 --mock` and require 100% accuracy again.

None of these fixes looks at 2026. Fixes 1–4 change the judge path, so PREREG's amendment note should list them before the lead commits.
