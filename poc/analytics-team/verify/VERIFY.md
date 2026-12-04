# Verifying a frozen POC before judging

Two independent checks run on every frozen POC before its judge runs. Both stay on development seasons. Neither opens the judge season. Neither runs git commands that change state.

## A. Blind rebuild (`verify/<ID>/REBUILD.md`)

Read only:

- `poc/analytics-team/COMMON.md`
- `poc/analytics-team/screen/NOTES.md`
- the POC's `PREREG.md`

**Don't read the builder's code** (`pocs/<ID>/*.py`) or `DEV-RESULT.md`.

Implement the pre-registered metric and primary test from the prose alone, in `verify/<ID>/rebuild/`. Run it on the development season(s) PREREG.md names. Then compare with the builder's development numbers, which are quoted in PREREG.md, or which the lead gives you.

Report two things:

- every place the prose was ambiguous, and which reading you chose;
- whether your estimate lands inside the builder's interval.

**Verdict:** AGREES / DISAGREES (with the size of the gap) / SPEC-AMBIGUOUS (with the exact sentences to fix).

## B. Build adversary (`verify/<ID>/ATTACK.md`)

Read everything, including the builder's code. Try to show that the development result is an artefact. Check for:

- leakage (features using information from after the plate appearance);
- an off-by-one in "earlier" or "so far";
- joins that duplicate or drop rows;
- outcome-dependent filters;
- wrong signs, in the effect or in a control;
- a placebo that can't fail;
- a judge script that would read different columns on the judge season;
- a pass mark that the noise alone could pass;
- every trap in NOTES.md.

Run small checks on development data, at 1 core and no more than 2 GB.

**Verdict:** CLEAN / FIX-BEFORE-JUDGING (give the exact fix) / INVALID (and why).
