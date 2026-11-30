# Fact-check: what WAR is, how the sites compute it, and the literature

How sources were read. **[read: URL]** means I downloaded and read the page text myself (all six Baseball-Reference WAR pages, Retrosheet's notice, MLB.com Terms of Use, Savant robots.txt). **[search: URL]** means I only saw the URL's title and a search-engine summary of it, not the page. Treat [search] as "probably right, one hop from the source" and [memory] as "from training, not checked this session". I did not touch fangraphs.com directly; all FanGraphs method claims are second-hand (Baseball-Reference's comparison chart, or search summaries of FanGraphs pages). Local copies of the BR pages are in the git-ignored `scratch/`.

## Summary

Most of what `poc/war/REPORT.md` says about Baseball-Reference is **confirmed** from BR's own pages: .294 replacement (48-114), 1,000 WAR a season, 3-year park factors with pitcher-specific custom factors, opposition-adjusted expected runs for pitchers, a team-defence adjustment split by balls in play, DRS from 2003 and Total Zone before. Nothing I checked is flatly **wrong**, but four things need softening:

1. **FanGraphs' fielding moved.** Since the 2024 update, fWAR uses Statcast-based fielding (Outs Above Average converted to runs) instead of UZR range, back to 2016 [search: blogs.fangraphs.com/2024-fangraphs-war-update]. A "FanGraphs replica" built on a plays-made rating is a stand-in, not the current method.
2. **FanGraphs pitchers are FIP plus infield flies, and fWAR also credits catcher framing** (the report's caveat 1 already says this; the replica drops both).
3. **The "recovered fWAR" trick in caveat 4** (`2 × average − rWAR`) is unverifiable from public documents. Since the lab never uses fWAR as a yardstick, drop it.
4. **Clutch, DIPS, lineup protection** are not "settled zero". Clutch skill: mainstream view is "no repeatable skill, small if any". Pitcher BABIP control: small but non-zero. Lineup protection: mixed.

BaseRuns/PythagenPat: no direct head-to-head on wins found; both are within about 4 wins RMSE of real records. The lab should use the team-expected-wins target knowing a ~4-win floor of unexplained noise (see section 3).

## Verdict table (claims from REPORT.md)

| # | Claim in REPORT.md | Verdict | Source |
|---|---|---|---|
| 1 | BR: WAR = wins above a replacement player; removes park, league, opposition for pitchers; league average set to zero | confirmed | [read: https://www.baseball-reference.com/about/war_explained.shtml] ("After the positional adjustment was applied we forced the major league average to be zero across the league") |
| 2 | BR replacement is .294, "48-114" | confirmed | [read: .../war_explained_comparison.shtml] ".294 (48-114)"; [read: .../war_explained_position.shtml] "30*162*(.500-.294) = 1,000 Wins above replacement" |
| 3 | Changed from .320 to .294 in 2013, retroactively | confirmed | [read: .../war_explained.shtml] "drop the replacement level to .294 from .320 ... 2013 ... applied retroactively" (position page says March 2013) |
| 4 | BR park factors are multi-year and customised to a pitcher's parks | confirmed | [read: .../war_explained_pitch.shtml] "All park factors are 3-year average", custom per pitcher from game logs |
| 5 | BR uses league baselines; league-specific replacement levels historically | confirmed | [read: .../war_explained_comparison.shtml] "Ind. Leagues" for league averages; "Varies Replacement Level by Lg's Quality of Competition: Yes" |
| 6 | BR defence for pitchers uses team fielding runs spread by balls in play | confirmed | [read: .../war_explained_pitch.shtml] `xRA_def = BIP_pitcher / BIP_team × TeamDefensiveRunsSaved`; DRS from 2003, Total Zone before |
| 7 | BR pitcher WAR is runs-allowed based (earned and unearned) | confirmed | [read: .../war_explained_pitch.shtml] "only Overall Runs Allowed (both earned and unearned) and Innings Pitched" |
| 8 | BR fielding "DRS" and "its own opponent adjustments" | confirmed | [read: .../war_explained_position.shtml] DRS 2003+, TZR before; framing **not** in BR's DRS (comparison chart: "does not include framing") |
| 9 | FanGraphs: WAR described as context-, league-, park-neutral; "replace with freely available minor leaguer" | unverifiable (not re-read; wording is the author's memory) | [search: https://library.fangraphs.com/misc/war] ; [memory] |
| 10 | FanGraphs pitchers are FIP-based and get no ball-in-play credit | confirmed in outline (FIP plus infield flies counted as strikeouts) | [search: https://library.fangraphs.com/war/calculating-war-pitchers]; BR chart "Starting Point for Pitching WAR: Fielding Independent Pitching" [read] |
| 11 | FanGraphs fielders get their fielding rating (UZR) | **outdated**: since 2024 update, OAA-based Fielding Runs Prevented replaces UZR range, OF arm and DP parts of UZR stay, retroactive to 2016 | [search: https://blogs.fangraphs.com/2024-fangraphs-war-update] |
| 12 | Replica "FanGraphs design" lacks infield-fly credit, Statcast fielding, framing | confirmed as a limitation; all three are real parts of fWAR | [search: calculating-war-pitchers, war-update-catcher-framing]; BR chart lists FRM/RPP for fWAR catchers [read] |
| 13 | rWAR and fWAR both set 1,000 WAR a season | confirmed (BR text); FanGraphs same, secondary | [read: .../war_explained_position.shtml]; [search: library.fangraphs.com/war/differences-fwar-rwar] |
| 14 | BR conservation: BR's own files show 14-20 runs per team gap between pitcher defence adjustment and fielders' runs | unverifiable here (it is the study's own finding from data files). The design reason is real: pitchers get `BIP share × team DRS`, but DRS is summed over fielders with its own park/position scaling, and BR's positional/shift components can be team-level | [read: .../war_explained_pitch.shtml] |
| 15 | openWAR gives each play's value in full to players involved (conservation) | partly confirmed: it assigns each play's run value among batter, pitcher, fielders, runners; it uses a replacement level and simulation-based intervals. I did not read the full text. | [search: https://arxiv.org/abs/1312.7158]; citation JQAS 11(2):69-84, DOI 10.1515/jqas-2014-0098 [search: econpapers.repec.org/RePEc:bpj:jqsprt:v:11:y:2015:i:2:p:69-84] |
| 16 | Tango: WAR is a framework not a formula | confirmed in spirit | BR page: "WAR is really just an idea of how to value players" [read: .../war_explained_comparison.shtml]; Tango's how-to is linked there |
| 17 | fWAR from Paine's JEFFBAGWELL file, hitters recovered as `2 × avg − rWAR` | unverifiable; do not rely | [memory] |
| 18 | Citations: Baumer-Jensen-Matthews 2015 JQAS 11(2); McCracken 2001; Smyth BaseRuns; Patriot PythagenPat | confirmed (BJM, McCracken, Smith's role); Jensen-Shirley-Wyner 2009 *Annals of Applied Statistics* 3(2) is the Bayesball fielding paper [memory] | [search: arxiv 1312.7158]; [read: BR war_explained.shtml says Sean Smith's WAR added 2010] |
| 19 | PythagenPat exponent = (runs per game)^0.285 | confirmed (BR writes x = (R/G)^.285, "4.5 runs each → 1.87") | [read: .../war_explained_runs_to_wins.shtml] |
| 20 | Rule changes: extra-inning runner 2020; seven-inning doubleheaders 2020-21; universal DH 2022; pitch clock, bigger bases, shift limits 2023 | confirmed (see section 4) | [search: mlb.com/news/mlb-rules-changes-refresher-2023-season] |

**Wrong claims found: none outright.** Soft spots: rows 9, 11, 14, 17.

## Details

### 1. Side-by-side: how rWAR and fWAR are built

Sources: BR pages [read]; FanGraphs column of BR's comparison chart [read]; FanGraphs pages [search] as marked. The BR chart is a dated snapshot (FanGraphs column still says UZR; it shows 2013-2018-era state). Where FanGraphs has since changed, the 2024 update governs.

| Piece | rWAR (Baseball-Reference) | fWAR (FanGraphs) |
|---|---|---|
| Batting | wRAA-style linear weights with BR tweaks: pitchers excluded from league average, reached-on-error folded in (back to 1948), strikeouts vs other outs counted separately, infield vs outfield singles from 2003; league averages by league [read: .../war_explained_wraa.shtml, comparison chart] | wOBA-based wRAA; no ROE; league averages by league [read: comparison chart; search: library.fangraphs.com/war/war-position-playe] |
| Baserunning | SB/CS, double plays avoided, non-stolen-base advances, all "in baserunning" [read: comparison chart] | Same families: SB/CS (wSB), UBR, wGDP [read: comparison chart] |
| Fielding metric by year | Total Zone before 2003; Defensive Runs Saved 2003 on (BIS); DRA used for Negro Leagues, divided by 1.75; zero where no data [read: war_explained_position.shtml] | UZR in the older chart [read]; since the 2024 update, Statcast-equivalents (OAA as runs) replace UZR range, back to 2016, UZR arm and DP parts stay; UZR retired after 2025 [search: blogs.fangraphs.com/2024-fangraphs-war-update, a-fangraphs-war-fielding-update]. Pre-2016 still UZR [memory] |
| Catchers | DRS catcher component for throwing and blocking; **no framing** [read: comparison chart] | Framing (FRM) and blocking (RPP) added; throwing via rSB [read: comparison chart; search: blogs.fangraphs.com/war-update-catcher-framing] |
| Positional adjustment | Runs by position, scaled to playing time; league sums forced to zero [read: position page]. Table gives e.g. 2013 row: C +9.0, 1B -9.5, 2B +3, 3B +2, SS +7, LF -7, CF +2.5, RF -7, DH -15 per 1,350-ish innings (column labels are my reading of the table; order not verified) | Per-position runs scaled to 1,350 innings; sums to zero [search: library.fangraphs.com/misc/war/positional-adjustment] |
| Replacement level | .294 team (48-114), applied as runs per playing time; also varies by league quality [read] | Same .294 and 1,000-WAR convention [search: library.fangraphs.com/war/differences-fwar-rwar]; no league-quality variation [read: chart] |
| League adjustment | Forces each league's average to zero after position adjustment [read] | Explicit "league adjustment" term so the two leagues have equal average [search: war-position-playe] |
| Pitching start point | **Runs allowed** (earned plus unearned), IP [read: pitch page] | **FIP** (K, BB, HBP, HR) plus infield flies counted as strikeouts [search]; a separate RA9-WAR exists [memory] |
| Defence adjustment (pitchers) | Subtract team defence runs in proportion to the pitcher's balls in play [read] | None (FIP ignores balls in play) [read: chart "Not applicable since FIP-based"] |
| Opposition | Expected runs from the teams actually faced, interleague handled by 0.2-run DH adjustment [read: pitch page] | None [read: chart "No"] |
| Starter/reliever | League starter vs reliever ERA gap adjusts average [read] | Handled inside replacement level [read: chart] |
| Leverage | Reliever WAA multiplied by leverage index at entry, then recentred so league totals don't move [read: war_explained.shtml, pitch page] | Reliever leverage applied too [read: chart "Yes"] |
| Park factors | 3-year; custom for each pitcher's parks [read] | 5-year regressed; applied to the pitcher as a whole [read: chart] |
| Runs to wins | Per-player PythagenPat; the player's own runs change the runs per win; ~10 runs per win rule of thumb [read: runs_to_wins page] | League run environment only, a single runs-per-win figure [read: chart; search] |

**Where each visibly double counts or drops runs (from published structure, not from my replica):**
- rWAR: pitchers are charged all runs allowed less a *proportion* of team fielding runs; fielders get their own DRS. The two are the same total only if team DRS = sum of players' DRS exactly. The report found 14-20 runs per team-season gap [report finding; unverified by me]. Park factors are applied to both batter and (separately) pitcher: fine, each side once. Offence uses linear weights, so sequencing is dropped (on purpose); defence uses actual runs allowed, so sequencing is kept. Mixed treatment means a team's batters' WAR will not sum to its runs scored.
- fWAR: pitchers get FIP only, fielders get fielding runs. Whatever actually happened on balls in play beyond the fielding rating (team BABIP luck, shifts, unrated defence) goes to **nobody**. That is a dropped-run design by construction (the replica showed ~20 runs a team-season). Framing credits catchers with strikes that FIP credits to pitchers as strikeouts and walks: a candidate double count I could not size. [read: chart; reasoning]
- Both: positional adjustment and replacement are team-neutral adds, not credit for real runs. Runner and catcher shares of steals, and DP turning, are measured with different systems (DRS vs UZR), so are not conserved.

### 2. Other systems

- **Baseball Prospectus WARP.** Batting from **DRC+** (Deserved Runs Created Plus): a mixed-effects model that discounts small samples and controls for park and context, applied at the plate-appearance level; fielding from FRAA; catcher framing via CSAA; pitching from **DRA** (Deserved Run Average), which assigns linear weight for each event then adjusts for context, with pitchers shrunk toward average. Replacement is not set to a team record in the BR chart's description [read: BR comparison chart]; descriptions of DRA/DRC from [search: baseballprospectus.com/tag/dra, /tag/drc]. DRA is described as aiming at *responsibility* (partly predictive in spirit) which conflicts with the owner's "reflective" definition. [reasoning]
- **openWAR (Baumer, Jensen, Matthews 2015).** Open code in R on public MLBAM data; credits each plate appearance's expected-runs change to the batter, pitcher, fielders, baserunners; defines replacement from the players with fewest plays; gives uncertainty intervals by simulation (resampling) [search: arxiv 1312.7158, sabr.org Wenz review, Baseball Prospectus "Declaring openWAR"]. I did not read the paper, so its attribution rule for fielders (location-based) and its handling of conservation are [memory].

### 3. Literature on the lab's topics

Status key: **settled** / **open** / **mixed**. Effect sizes are what the sources I saw report; none verified in full text unless marked [read].

| Topic | Status | What is reported | Source |
|---|---|---|---|
| Catcher framing | Real skill, size debated, measurement model-dependent | Statcast converts extra called strikes at 0.125 runs/strike with park and pitcher adjustments; older FanGraphs figure ~0.135. Top framers about +18 to +25 runs a season, worst about -13. A 2025 SABR Baseball Research Journal article (Steinhardt and Borowiak) argues total catcher defence incl. pitch-calling is worth more than thought, "over 11 wins" best-to-worst (abstract only). Two Statcast figures for the same player-season differ after a model update | [search: mlb.com/glossary/statcast/catcher-framing; mlb.com/news/patrick-bailey-catcher-framing-fielding-run-value; blogs.fangraphs.com/fangraphs-pitch-framing; ebsco listing of the BRJ article] |
| Baserunning pressure / errors forced by runners | **Open; I found no study** | No source found on fielding errors forced by fast runners. Related: pitchers change pitch mix when a good stealer is on first (about 2.5% fewer breaking balls overall, larger for frequent stealers; fastball share up to ~8 points for top stealers in a 2016 Yale student analysis) | [search: sports.sites.yale.edu/node/391]. Absence of evidence only; I did not search thoroughly. |
| Clutch as a skill | Mainstream view: no repeatable skill; test power matters | Cramer 1977: 1969 clutch hitters did not repeat in 1970. Birnbaum: if talent exists its SD is under about 30 points (of batting average-scale) in 1974-75 data; a null is not proof of zero. Palmer/James/BP: not a skill, not strongly ruled out | [search: sabr.org/journal/article/clutch-hitting-and-the-cramer-test; sabr.org/journal/article/clutch-hitting-revisited; en.wikipedia.org/wiki/Clutch_hitter]. *The Book*'s own treatment [memory] says small if any |
| Pitcher control of balls in play (DIPS) | Mostly settled, with revisions | McCracken 1999/2001: year-to-year BABIP correlation near zero (r = 0.153 quoted), versus strikeout rate 0.79, walk rate 0.68. Later work: ~0.11-0.17; consensus "some control, very little"; knuckleballers and some extreme batted-ball profiles are exceptions. Hit quality (Statcast) gives pitchers more credit than DIPS originally did | [search: sabr.org/journal/article/the-many-flavors-of-dips-a-history-and-an-overview; tht.fangraphs.com/another-look-at-dips1] |
| Sequencing / tunnelling | Sequencing (runs-scoring luck): settled as mostly luck; tunnelling: **open**, little peer-reviewed evidence found | Cluster luck (below) for sequencing. Tunnelling/pitch-sequence: nothing quantified in my search | [search: see cluster luck]; tunnelling [memory only] |
| Lineup protection | **Mixed** | *The Book* / Tango: myth, or at most affects walks. Phillips (JQAS, injury natural experiment): protected third-place hitters hit ~26% more extra-base hits, walk more when unprotected. FanGraphs summary: shows up in walks, not contact quality | [search: baseballprospectus.com/?p=14010; degruyterbrill.com/document/doi/10.2202/1559-0410.1296; blogs.fangraphs.com/players-view-does-lineup-protection-exist] |
| Pitcher holding runners | Real skill, measured by Statcast and older work | Statcast's Pitcher Base Advances Prevented; Cueto top over 8 years, "validated an earlier ESPN study"; Savant leaderboard exists. Rule changes (2023: two disengagements) altered it | [search: mlb.com/news/baseball-savant-metric-pitcher-stolen-base-prevention; baseballsavant.mlb.com/leaderboard/pitcher-running-game; en.wikipedia.org/wiki/Stolen_base] |
| RAPM / plus-minus in baseball | **Open, little published** | RAPM comes from basketball (Rosenbaum 2004 APM; ridge version by Ilardi/Barzilai). One FanGraphs community post applied it to hitters on xwOBA (r = .852 with wOBA, 1,564 batter-seasons; informal). No refereed baseball RAPM found | [search: arxiv 2007.10550; community.fangraphs.com/learning-a-lesson-from-basketball-analytics] |
| Shapley-value attribution in baseball | **Open, a few working papers** | UC Irvine's Michael McBride has Shapley-based player value work (SABR Analytics presentations; under journal review in 2021 per the university page); I could not confirm a published paper | [search: socsci.uci.edu/newsevents/news/2021/2021-10-27-experts-on-baseball.php]. Careful: the owner's conservation rule is a Shapley-style *efficiency* axiom, so this is the right literature to read next. |
| Cluster luck | Settled concept, size modest | Peta (*Trading Bases*): bunched hits vs spread; measured as actual runs minus BaseRuns. Weak persistence regular season to postseason. Reported team-level gaps of several runs to tens of runs | [search: fivethirtyeight.com/features/the-giants-clustered-their-luck; blogs.fangraphs.com/the-year-baseruns-failed; arxiv.org/abs/2006.03348] |
| BaseRuns and PythagenPat accuracy | Settled that both are good; head-to-head on wins not found | Win-total RMSE (1921 on or 1961-2019): Pythagenpat ~4.0 wins; fixed 1.83 exponent ~4.02; differences are ~0.03 wins. BaseRuns lowest RMSE among run estimators (Wikipedia). 2015 was a bad BaseRuns year (Davenport; FanGraphs "The Year BaseRuns Failed") | [search: bleacherreport.com/articles/54676; walksaber.blogspot.com/2020/10/akousmatikoi-win-estimators-pt-1.html; en.wikipedia.org/wiki/Base_runs; blogs.fangraphs.com/the-year-baseruns-failed] |
| Third-order wins | Settled definition; modest predictive value | BP: first order from runs, second from component runs (BaseRuns-like), third adds opponent/park/league. Third order about as weak a predictor of postseason success as actual win rate. Reported team over/under-performance up to ~7 third-order wins for one team-season | [search: baseballprospectus.com/glossary; theringer.com/2016/10/03/mlb/the-red-sox-are-secretly-almost-as-good-as-the-cubs-818c07b011bf] |

Implication for the lab: a luck-stripped team target will itself carry **about 4 wins of residual noise** against real wins, and any player-level model that beats BaseRuns-plus-Pythag expected wins by less than that cannot be told apart from noise using real wins alone.

### 4. Baseball facts

- **Replacement level.** BR and FanGraphs: .294 (48-114); 1,000 WAR per 30-team 162-game season; earlier BR level .320 (52-110) [read: BR comparison chart, war_explained_position.shtml].
- **Extra-inning runner.** Placed on second base from 2020; applied again 2021-22 as pandemic measure and made permanent for the regular season from 2023; not in postseason [search: mlb.com/news/automatic-runner-permanent-new-mlb-rules-for-position-players-pitching; mlb.com/news/mlb-rules-changes-refresher-2023-season]. I did not confirm 2021 explicitly; [memory] says yes.
- **Seven-inning doubleheaders.** 2020 and 2021 [search: result summary only; [memory] agrees].
- **Universal DH.** 2022, from the new labor agreement; also created the "Ohtani rule" [search: nbcchicago.com/mlb/.../mlb-rule-changes-2022-shohei-ohtani-rule-becomes-official]. 2020 had a one-year DH-everywhere pandemic rule; 2021 NL had none [memory].
- **2023:** pitch clock (20 s with runners on, 15 s empty, shortened to 18 s with runners in 2024), bigger bases (15 in to 18 in), shift limits (two infielders each side of second, all on the dirt), disengagement limit of two [search: mlb.com/news/mlb-rules-changes-refresher-2023-season, mlb.com/news/mlb-rule-changes-for-2024; [memory] for base size].
- **2020** was 60 games, regional schedule; the REPORT's "regions never met" matches [memory].

### 5. Data terms

- **Retrosheet.** Anyone may use the data freely, including selling it or making a commercial product from it. The one requirement: the statement "The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 'www.retrosheet.org'." must appear prominently. No accuracy guarantee [read: https://www.retrosheet.org/notice.txt]. Their robots.txt disallows `/boxesetc/` and `/gamelogs/` for crawlers [read: robots.txt]; the lab uses downloaded zips, not those paths.
- **MLB.com Terms of Use.** Content is for "personal, non-commercial home use"; you "must not reproduce, prepare derivative works based upon, distribute, perform or display" MLB digital properties without written permission; third-party materials (e.g., AP) may not be republished. The text I read says nothing specific about statistics derived from Statcast or about automated clients. A statistic we compute ourselves is not obviously a "derivative work" of a page, but the terms give no safe harbour for it. [read: https://www.mlb.com/official-information/terms-of-use]. Savant's own `robots.txt` has an empty Disallow (everything allowed for crawlers) [read: https://baseballsavant.mlb.com/robots.txt]; that is about crawling, not reuse licence. Treat Savant-derived metrics as needing permission before a **commercial** launch; this is a legal question I cannot settle. Baseball-Reference states its full historical CSV is "usable by anyone with citation and link" [read: comparison chart]. That is a competitor file used here only as a reference, not a yardstick.

## Threats to this fact-check

- Most literature rows rest on search summaries, not full texts. Numbers such as "r = 0.153" or "26% more extra-base hits" are as the summaries state them and could be misattributed.
- The BR comparison chart is old (its FanGraphs column predates the 2024 change); I used newer search results to correct it.
- The positional-adjustment numbers I quoted came from a BR table whose column labels I did not verify against the headings.
- "Double counts or drops" for fWAR framing vs FIP is my reasoning, not a published finding.

## Next

- Read the FanGraphs 2024 WAR post and the framing-in-WAR post directly (a human can open them; automated fetch is blocked) to pin down exactly which fielding and framing numbers enter fWAR now.
- Read openWAR's paper in full for its fielder-attribution rule; it is the nearest published conservation design.
- Read McBride's Shapley work and the Steinhardt-Borowiak catcher article if the lab pursues attribution or catchers.
- Ask the owner whether the product will be commercial before relying on Savant-derived data; get MLB's written position.
- Look for any study of errors induced by runners (none found); that may be a genuinely new result for the lab.
