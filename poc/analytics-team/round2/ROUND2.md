# Round 2 ideation: ideas built to survive

Round 1 produced 393 ideas from 14 lenses. Of 27 that were adversarially screened, 23 died. Read these before anything else:

- `poc/analytics-team/COMMON.md`
- `poc/analytics-team/screen/RESULTS.md`: what survived, what died and why, and the leads.
- `poc/analytics-team/screen/NOTES.md`: every trap that killed something. Your ideas must already dodge these.

The survivors share a shape:

- they live **inside a game**;
- each is about **how a person behaves or perceives**: a pitcher retreating from a homered pitch, a hitter's first look at a pitch, an umpire's zone tonight, a hitter's bat tonight against his teammates;
- each has a **built-in placebo**;
- their effects are big enough to see in one season.

The dead mostly failed for one of four reasons:

- already published;
- noise at in-game sample sizes;
- faked by selection (pulls, pitcher adaptivity, the night, experience);
- underpowered.

## Your job (lens in your prompt)

Propose **8 ideas** from your lens. Each should be as creative as round 1, but designed to survive the adversary. For each idea:

1. **Check prior art yourself first** (web search if you have it), and say what you found.
2. **Run a cheap probe** on development data only. That means Statcast 2023 or 2024, or Retrosheet up to 2019. Limits: 1 core, at most 1 GB, under 3 minutes. Never use 2025 or 2026. Check four things:
   - reliability, with a split-half number;
   - the raw signal, with an interval;
   - the one trap from NOTES.md most likely to fake it;
   - whether the judge season has the columns. 2026 limits are in NOTES.md.
3. **Rate it honestly.** Make one call: PROMISING, MAYBE or DEAD. Most should come out DEAD or MAYBE. That's fine, and it's the point.

Write `poc/analytics-team/round2/<lens-slug>.md` with one section per idea:

- claim
- metric
- best alternative
- prior art
- probe (numbers)
- trap check
- judge plan
- rating

End with your top 2, and say why they would survive an adversary. Put probe scripts in `poc/analytics-team/round2/scratch/<lens-slug>/` (git-ignored). Run no git commands that change state.

Final reply: the file path and your top 2, one line each.
