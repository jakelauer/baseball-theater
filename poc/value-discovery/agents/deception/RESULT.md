# Sequencing, tunnelling, predictability, command, and what runners do to pitch selection

Ideas P6 (predictability), P5 (tunnelling), H13 (runner effect on pitch mix), P7 (catcher pitch-calling). P4 (command) and P8 (leave-in transfer) are named in the assignment heading but have no test in its numbered list; **I did not run them.**

## Summary (max 250 words)

Data: the 2025 regular season only (712,528 pitches). 2024 was still downloading (about June) when I finished, so there is no earlier-season fit. Pre-declared holdout: **cross-fit on game-date parity**. Every model is fit on one parity of dates and applied to the other, both ways. About 60 variants were run, so treat single edge-of-zero results with care.

- **Predictability (P6):** how much a pitcher's count and previous pitch help forecast his next pitch is a real, repeatable trait (odd/even-date r = 0.85). But it **does not pay**. Within a pitcher, pitches the forecast found *surprising* did **worse** for him than stuff and location predict (-0.34 runs per 100 pitches per nat, CI -0.42 to -0.26). The trait does not predict a pitcher's results (r = 0.02, CI -0.05 to 0.09). The "unpredictable pitchers beat their stuff" idea is refuted.
- **Tunnelling (P5):** closeness at 23.8 ft does not raise whiffs given the plate gap, and the direction is wrong or mixed. The pitcher-level trait is repeatable (r = 0.61) but does not predict whiffs (r = 0.06, CI -0.04 to 0.17). Inconclusive, leaning refuted.
- **Runner effect (H13):** with a fast runner alone on first, pitchers throw about 2.7 more fastballs per 100 (CI 1.4 to 3.9), 0.2 mph harder. The batter does **not** gain: the mix part is about 0 and the end-of-PA wOBA is lower, not higher. A small real shift, nothing to move from batter to runner.
- **Catcher calling (P7):** a catcher's pull on fastball share is real and repeatable (r 0.35 across pitchers, 0.43 across dates). **No result effect** shows up (r about 0).

## Verdict table

| idea | status | one-line evidence |
|---|---|---|
| P6 predictability trait is repeatable | supported | context gain 0.084 nats/pitch; odd/even r = 0.85 (372 pitchers) |
| P6 unpredictable pitchers beat their stuff | **refuted** | surprising pitches cost -0.34 runs/100/nat (CI -0.42, -0.26); trait vs other-fold results r = 0.02 |
| P5 tunnel closeness raises whiffs/lowers contact quality | inconclusive, leaning refuted | whiff: ratio coef -0.35 per log unit (CI -0.61, -0.09, wrong sign); run value: +0.16 (CI +0.01, +0.35, right sign, tiny) |
| P5 tunnel is a pitcher trait | supported (as geometry) | split-half r = 0.61, but trait vs other-fold whiff residual r = 0.06 (CI -0.04, 0.17) |
| H13 runner changes the mix | supported | +2.7 fastball pts (CI 1.4, 3.9) fast vs slow runner; +3.5 with 2024 steal-rate top vs bottom; placebo (runner on third) null |
| H13 batter gains from it | refuted | mix part +0.002/100 (CI -0.016, 0.022); PA-end wOBA -0.018 (CI -0.045, +0.006) |
| H13 per-pitcher shift is a pitcher trait | refuted | split-half r = -0.02 (156 pitchers) |
| P7 catcher moves the pitch mix | supported | fastball-share catcher SD 2.6 pts vs permutation null 1.4 (97.5th pct 1.7); r 0.35 across pitchers |
| P7 catcher calling changes results | refuted | run-value catcher SD 0.52 vs null 0.49 (97.5th 0.60); r -0.07 across pitchers, 0.04 across dates |
| P4 command, P8 leave-in | not run | outside the numbered tests |

## Details

**Setup.** Savant 2025 regular season, tracked pitches with an outcome (about 712k). Pitcher run value per pitch = Savant's `delta_pitcher_run_exp`. **Own-pitch quality control**: a cross-fitted least-squares model of run value (or whiff, or called strike) from pitch type, speed, movement, spin, extension, plate location (quadratics, per-type), count and handedness. It uses no outcome information. "Residual" = actual minus that model, fit on the other date parity. Intervals are bootstrap over pitchers (300-400 draws). Code: `common.py`, `s1_predict.py` to `s4_catcher.py`. Output: `results/*.json` and `results/*.csv`.

### 1. Predictability (`s1_predict.py`)
- **Forecast.** For each pitcher, P(type | count, batter side, previous pitch type in the PA), shrunk toward his count-and-side mix, which shrinks toward his base mix. Strength k = 10 (pre-declared); k in 5, 20, 40 also run.
- **Predictability = context gain** = mean of log P(thrown | context) - log P(thrown | base mix) on the other date parity. Mean gain 0.084 nats per pitch (k = 10). Split-half r: 0.77, 0.85, 0.89, 0.91 for k = 5, 10, 20, 40.
- **Payoff, within pitcher** (pitcher fixed effects, controls for type, count, handedness; 674,516 pitches, 573 pitchers): run value coefficient on surprisal -0.34 per 100 pitches per nat (CI -0.42, -0.26). Same sign on each parity (-0.33, -0.35). Using only the base-mix surprisal: -0.35. Whiff per swing: +0.06 pts (CI -0.17, 0.32), null.
- **Pitcher-level, out of sample.** Trait measured on one parity, results on the other: r = 0.02 (CI -0.05, 0.09; 372 pitchers). The pitcher's "beats his stuff and location" residual is itself only modestly repeatable (r = 0.20).
- **Reading.** The sign is opposite to the hypothesis. A plausible reading: pitches that are rare in a context are partly mistakes or odd situations, and the control model cannot see intent. I cannot separate that from "surprise hurts."
- **Leaderboard (our stat, context gain, >= 1 season-half each; 2025):** most context-dependent: Holton 0.55, Gray 0.34, McGreevy 0.29, Taillon 0.29, Domínguez 0.27. Least: Canning -0.01, Santillan -0.01, Mears -0.01, Kahnle -0.01, Walker -0.02 (files in `results/`). Holton's 0.55 looks like an outlier worth a check.
- **Conservation.** Descriptive; no credit moves.

### 2. Tunnelling (`s2_tunnel.py`)
- **Definition.** Pair = two consecutive pitches in one PA (526,379 pairs, 872 pitchers). Position at y = 23.8 ft (Statcast axis, plate at 0) from release point, velocity and acceleration; plate gap from the same fit. Median gap: 0.78 ft at the decision point, 1.50 ft at the plate. Tunnel ratio = log(plate gap / decision gap).
- **Primary test.** Outcome residual on [log decision gap, log plate gap, speed change, pair-type and count dummies], pitcher fixed effects. Tunnelling predicts a **negative** coefficient on log decision gap for whiffs.
- **Results, different-type pairs.** Whiff per swing: +0.04 (CI -0.27, 0.35). Run value: -0.23 (CI -0.43, -0.06, where negative means a smaller early gap is bad for the pitcher). Called strike per take: +0.67 (CI +0.28, +1.06). Fastball-to-offspeed whiff: **+0.98** (CI +0.47, +1.47), the wrong sign: larger early gaps whiff more. Ratio-only whiff: -0.35 (CI -0.61, -0.09, wrong sign). Ratio-only run value: +0.16 (CI +0.01, +0.35, right sign, tiny). Release-point gap whiff: +0.30 (CI -0.08, +0.64). Speed change is the one robust effect (+0.2 whiff pts per mph).
- **Trait.** Pitcher mean ratio, demeaned by pair type: split-half r = 0.61 (343 pitchers). Mostly arsenal geometry. It does not predict the other half's whiff residual (r = 0.06, CI -0.04, 0.17; 259 pitchers); same for decision gap (0.05).
- **Reading.** Early closeness is not rewarded beyond the plate gap and speed change. Pairs that diverge a lot at the plate whiff less (log plate gap about -0.4 to -1.0), likely because they leave the zone.
- **Leaderboard (ratio trait, >= 300 pairs):** highest: Williams 0.21, Sterner 0.17, López 0.17; lowest: Milner -0.15, Uribe -0.18, Parker -0.20.

### 3. Runner effect on pitch mix (`s3_runner.py`)
- **Sample.** 133,191 pitches with a lone runner on first. Fast = sprint speed >= 28.5 ft/s (15,843 pitches) vs slow <= 26.5 (21,952). Second definition: 2024 steal-attempt rate (Retrosheet, runners with >= 60 chances on first), top fifth vs bottom 40 % (a prior season, so not the same pitches).
- **Method.** Within-pitcher and within-batter (two-way demeaning), with count, outs and handedness controls; bootstrap over pitchers.
- **Behaviour.** Fastball (FF/SI/FC) share: +2.7 pts (CI 1.4, 3.9) fast vs slow; four-seam +2.6; first pitch of the PA only +4.2 (CI 2.1, 6.5); steal-rate version +3.5 (CI 2.2, 4.8). Release speed +0.2 mph (CI 0.05, 0.34). Zone rate -1.0 pt (CI -2.3, +0.5). Per +1 ft/s of runner speed: +0.8 fastball pts. **Placebo**: runner on third only (no steal threat): fastball share -7.8 pts, wide interval (CI -29.5, +8.5; 539 vs 348 pitches). The placebo is too small to be informative.
- **Batter gain.** Non-terminal pitches with the runner staying put (steals and pickoffs removed): +0.17 batter runs per 100 pitches (CI 0.03, 0.34), of which the **mix part** (type-by-count values) is +0.002 (CI -0.016, 0.022), i.e. about nothing. On the pitch ending the PA: -2.3 runs per 100 (CI -4.8, +0.3); wOBA at PA end: -0.018 (CI -0.045, +0.006). The steal-rate version is similar (+0.14, CI -0.07, 0.34). Scale: 0.17/100 on 18,421 fast-runner pitches is about 31 runs league-wide, before the terminal-pitch loss. Net: no evidence the batter gains.
- **Pitcher-level shift** (fast minus slow fastball share, 156 pitchers with >= 15 pitches per cell): split-half r = -0.02. The shift is league-wide, not a pitcher trait. The leaderboard (e.g. Anderson +23 pts, Márquez +17, Singer -11) is noise at these sample sizes and not for use.
- **Conservation.** Because the mix gain is about 0, nothing moves from batter to runner here. Any future "runner effect" credit would have to come out of the runner's presence share, not on top.

### 4. Catcher pitch-calling (`s4_catcher.py`)
- **Sample.** 225 pitchers with >= 2 catchers with >= 300 pitches each; 496 pitcher-catcher cells; 79 catchers. Catcher effect = cell mean minus the same pitcher's mean with his other catchers (within pitcher). Fastball share and zone rate are relative to the pitcher's own count-by-side mix.
- **Null.** Permute catcher labels across a pitcher's game-catcher blocks (40 permutations).
- **Mix.** Fastball share: catcher-level SD 2.64 pts vs null 1.41 (97.5th 1.72). Split across odd/even pitchers r = 0.35 (49 catchers); across odd/even dates r = 0.43 (65). Whole-mix Jensen-Shannon divergence 0.0097 vs null 0.0047 (97.5th 0.0051). Zone rate: SD 1.18 vs null 1.02, r = 0.09 across pitchers, 0.42 across dates.
- **Results.** Run value residual: SD 0.52 vs null 0.49 (97.5th 0.60); r = -0.07 across pitchers, 0.04 across dates. Excluding takes (so framing cannot act): r = -0.07 and 0.07. Whiff: r = 0.07, 0.15; not above null.
- **Positive control.** Called-strike residual on takes (framing): r = 0.34 across pitchers, 0.19 across dates, SD 1.24 vs null 1.08 (97.5th 1.32). Framing replicates only modestly in one season, so the test is sensitive enough to see a real catcher trait at that strength.
- **Confounder.** A catcher usually works for one team, so "catcher effect" also contains team and coach philosophy and pitch-calling from the dugout (PitchCom since 2022) [memory]. Catchers who changed teams would separate the two; one season has too few.
- **Conservation.** The mix shift has no measurable run effect, so no credit should move pitcher to catcher on this evidence.

## Threats
- **One season.** No true out-of-season test; the parity holdout shares teams, parks, pitchers and umpires across halves, so "repeatable" means within a season. Results may differ in other seasons.
- **Control model.** Own-pitch quality uses a linear model and misses intent, sequencing and called-strike zone effects. Run-value residuals contain luck from the batted ball. Surprisal result in particular may reflect mistakes or odd contexts.
- **Run value on pitches.** Pitcher run value splits credit to the batter's final event, which depends on defence. Fielding quality is not controlled.
- **Multiple comparisons.** About 60 specifications. Findings near the interval edge (tunnelling run value, batter gain +0.17) are not strong.
- **Runner test.** Fast runners are chosen by managers and by situation. Pitchers know the runner. Batter fixed effects help but do not remove it. Fewer than 40 pitches per pitcher per cell.
- **Coding risk.** Position-at-decision-point uses Savant's constant-acceleration fit, so values near 23.8 ft are model outputs, not tracked.

## Next
- Re-run everything with 2024 and earlier when the lead's download finishes: **fit 2024, test 2025**. That is the only way to turn "repeatable within a season" into a true holdout.
- Catchers who changed teams would separate the catcher from team philosophy.
- P4 (command) and P8 (leave-in) still need to be run.
- For the runner idea: use Retrosheet to find whether the shift raises steal success and double plays, which are where the runner's presence should actually pay.
