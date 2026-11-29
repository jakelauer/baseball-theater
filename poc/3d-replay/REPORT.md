# 3D pitch and hit replay: proof of concept

**Open this:** `poc/3d-replay/index.html` (one file, 251 KB; double-click it, it needs the internet only to load three.js from jsDelivr). Branch `poc/3d-pitch-replay`. Nothing here touches the backlog, the app or production.

## What is measured and what is not (second pass, 2026-11-29)

The owner asked whether BT has fielder positions or any other timing or positioning. **It does not: nothing BT has, and nothing MLB publishes openly, says where a fielder stood or moved, or where the ball was between the bat and the ground.** This is everything that exists, checked in the fixtures and in one extra Savant file:

| What | Where it is | What it holds | In BT today |
| --- | --- | --- | --- |
| The pitch's whole flight | Live feed, `pitchData.coordinates` (in `fixtures/plays-*.json`) | A measured fit of position, velocity and acceleration, plus release extension, spin rate, plate location and the zone's top and bottom. The path is fully determined | Yes |
| The launch | Live feed, `hitData` | Exit speed, launch angle, trajectory type, hardness | Yes (hardness is in the raw feed only) |
| Where the ball came down | Live feed, `hitData.totalDistance` | One number: how far it went, projected to the ground for a ball that was caught or left the park; the first bounce for a ground ball | Yes |
| Where it was fielded | Live feed, `hitData.coordinates` | One point on a 250-unit drawing of the field, about 2.5 ft a unit. Coarse: Fernández's ground ball is put 41 ft from the plate, short of its own 50 ft first bounce | Yes |
| Who fielded it | Live feed, `hitData.location` (a position number) and each runner's `credits` (fielded ball, assist, putout, with the player) | Which positions handled the ball, in order, by name | In the raw feed (`fixtures/raw/live-823823.json`); BT's stored plays keep only the description sentence, which names them too |
| Who played each position on each pitch | Savant search CSV, `fielder_2` … `fielder_9` | Player ids for catcher through right field | **Not ingested.** I read it once for two games |
| The defence's alignment | Savant search CSV, `if_fielding_alignment`, `of_fielding_alignment` | A label only: "Standard", "Infield shade", "Strategic". No positions | Not ingested |
| Timing | Live feed, each pitch's `startTime` and `endTime`, each play's `startTime` and `endTime`, `plateTime` | When the pitch was thrown and how long it took to reach the plate. A ball in play's `endTime` is when the whole play was over (28 s for a home run, 7 s for a double play), not when the ball landed | Yes |
| Hang time, peak height, the ball's path, its spin | Nowhere | Not published | No |
| Fielder positions, routes, jumps, catch points; runner positions | Nowhere open | Statcast tracks them; MLB publishes only season totals built from them | No |
| MLB's own "home run in how many parks" | Savant game feed, `contextMetrics.homeRunBallparks` | A count out of 30 for each batted ball | In the fixture (`fixtures/raw/savant-gf-823823.json`); not surfaced |
| Bat speed, swing length, attack angle, spin axis, arm angle | Savant game feed (bat speed) and search CSV (the rest) | Per pitch | Bat speed is in the fixture; the rest not ingested |

So the page now follows one rule. **Solid means MLB measured it; dotted and see-through means BT modelled it or put it at a typical spot.** A legend on the page says so.

| Drawn solid (measured) | Drawn dotted or see-through (not measured) |
| --- | --- |
| The pitch: ball, trail, plate crossing, the zone | The batted ball in flight: a see-through ball with a dotted outline, on a dotted trail |
| The launch: a gold arrow off the bat, labelled with exit speed and angle | Anything after the ball came down: a fainter dotted line straight to where it was fielded. No hops, no carom |
| Where it came down: a gold ring with MLB's distance | The same pitch with no spin; the hitter's decision point (a rule of thumb) |
| Where it was fielded and by whom: a green ring with the fielder's position and name | Fielders: a faint post and dotted ring at each position's typical spot, named with the real player where Savant says who played there. They do not move |
| MLB's own 30-park count, where BT has it | BT's 30-park count; the arc in another park's air; the seat a home run lands in |
| | The pitcher, batter, catcher and umpire figures (see-through, for scale) |

The readouts follow the same rule: once the ball is hit, the speed, height and time panel turns dashed and says "modelled", and the Hit tab splits into a "Measured by MLB" box and a dashed "BT's model" box.

Three things changed that the owner had asked about directly:

- **Wall caroms are gone.** A ball that reaches the wall stops there; a faint dotted line joins it to the measured fielded point. Ground-ball hops are gone the same way.
- **Fielders no longer run.** That was invented.
- **Where the two measurements disagree, the page says so** and does not draw the worse one (Fernández's fielded point).

A check on the model came free with the inventory: for Ruiz's double MLB's own count is 23 of 30 parks and BT's model says 16; for Stowers's home run both say 30. The page shows both, MLB's as the one to trust. The gap is BT's fences (curves through five distances) and approximate wall heights.

### Park walls

The owner wants the walls accurate. I checked how OpenStreetMap maps the field at seven parks:

| Park | What is mapped | Usable for the wall line? |
| --- | --- | --- |
| Coors Field | The wall, grass edge, infield and 161 seating sections | Yes. Fits MLB's three distances within 0.001 ft |
| Nationals Park | The wall and infield | Yes. Fits within 0.006 ft. **Added to the demo** |
| T-Mobile Park | The grass only | No: the outline is 40 ft inside the wall |
| Target Field | The grass only | No |
| Fenway Park | The grass and infield only | No |
| loanDepot park | The building's outline only | No. Its fence is still a curve through five distances |

Two of seven is the honest rate, so OpenStreetMap alone will not give all 30 parks. The realistic routes to accurate walls everywhere are: trace each wall once from OpenStreetMap's aerial-imagery-derived data where it exists and add the missing ones to OpenStreetMap ourselves (allowed, and it stays ODbL); or survey each park's published dimension diagram as facts. Either is a one-off job of perhaps an hour a park, and it is the same work as redrawing S105's fields.

**Wall heights are the weak part.** They are in no feed and OpenStreetMap does not carry them. Wikipedia refused my requests (HTTP 429), so I did not ask again, and the heights on the page are published figures as I remember them, not checked against a source in this session. The page's View tab shows, for each park, where its wall line and heights come from and how far to trust each (Coors: line high, heights medium; Nationals Park: line high, heights low; loanDepot park: both low). A real version needs a checked table.

### Broadcast cameras (third pass: matched to real broadcasts)

The owner said the broadcast view was close but not right: the first view should stay up until a little after the ball is hit, and the other views were iffy. So I watched how MLB's own broadcasts cut.

**What I watched.** 27 highlight clips of balls in play from four of the fixture games (Coors Field, Target Field, T-Mobile Park, loanDepot park), all from the `playbackUrl` addresses already in `fixtures/game-*.json` on `mlb-cuts-diamond.mlb.com`, each requested once as BaseballTheater. They went to a scratch folder outside the repo; no video, frame or still is committed or published. With ffmpeg I made a 3-frames-a-second sheet of every clip and read 12 of them closely, and for 6 I pulled 30-frames-a-second strips around the first cut to time it against the swing. The other 15 I did not study beyond their sheets being made.

| Clip (game-highlight) | Ball | Contact → first cut | Cut to | What that camera does | Later cuts |
| --- | --- | --- | --- | --- | --- |
| 776836-0 | Home run, right centre | about 1.1 s (cut at 3.05 s) | High home, wide: whole infield and shallow outfield | Pans to right centre and pushes in; the wall fills the frame by 6 s | 7.7 s, to the batter |
| 776836-1 | Triple off the left-field wall | 0.95 s (cut at 5.05 s) | High home, wide on the diamond | Pans to left centre, pushes in; tight on the fielder at the wall from about 9 s | 12.5 s, low first-base-side camera on the runner |
| 776836-19 | Ground ball to the pitcher | 1.0 s (cut at 4.4 s) | High home, wide on the diamond | Pushes in on the first-base line; tight on the play at first by about 6 s | 10.9 s |
| 823823-12 | Ground ball to second | 0.7 s (cut at 3.4 s) | High home, wide | Tight on the fielder by about 4.7 s, then follows the throw to first | 13.4 s |
| 777861-12 | Double-play ground ball | 0.55 s (cut at 2.3 s) | High home, wide | Tight on the infielder by about 4 s | 6.7 s, a low camera for the turn |
| 823823-1 | Line-drive single to right | 0.9 s (cut at 4.3 s) | High home, aimed at right field | Tight on the right fielder by about 6 s | 6.9 s, the runner |
| 823823-2 | Home run, centre | not timed (cut at 2.7 s) | High home on the outfield | Follows the ball up and into the seats | 7.8 s, the batter |
| 776897-0 | Home run, left centre | not timed (cut at 2.6 s) | High home | Tilts up with the ball against the sky, down into the seats | 10.0 s |
| 776836-14 | Sacrifice fly | not timed (cut at 5.1 s) | High home, wide on the diamond | Pans out, tight on the outfielder for the catch at about 9 s | about 10.7 s, the plate for the runner |
| 823823-16 | Diving catch in left | not timed (cut at 1.7 s) | High home, wide | Pans left, tight on the fielder | 5.8 s, replays |
| 777861-18 | Triple to the right-centre gap | not timed (cut at 2.7 s) | High home, wide | Tight on the fielders at the wall by about 5 s | about 7 s, the runner, then back |
| 776897-7 | Fly out to right | not timed (cut at 2.5 s) | High home | Tilts up, then down to the fielder, tight for the catch | 7.5 s |

The conventions, which held in every clip I read:

| Ball | Centre-field shot holds after contact | Then | Framing | Later cuts |
| --- | --- | --- | --- | --- |
| Ground ball | 0.55 to 1.0 s | High home | Wide on the whole diamond for about a second, then in tight on the fielder (he is a quarter to a third of the frame's height), then across to first base with the throw | A low base-line camera for the play at a base |
| Line drive or fly to the outfield | 0.9 to 1.1 s | High home | Wide on the diamond and the side the ball went, then in on the fielder; on a deep ball the wall and warning track fill the frame | After the catch or the pickup, to the runner or batter |
| Home run | about 1.1 s | High home | Wide, then up with the ball and into the seats | After it lands, to the batter |

Three things I had wrong in the second pass. The cut is **not at contact**: the centre-field shot stays up for most of a second (0.55 to 1.1 s in the six I timed). The play camera is **always high behind home**: in twelve clips no ball was followed from a base-line camera or an outfield camera; the low base-line cameras come in only afterwards, for runners. And that one camera **pans and pushes in the whole time**: wide at the cut, tight on the fielder by the time the ball arrives.

**What the page does now.** The owner's rule is that cameras don't move, so the operator's pan and push-in become two fixed pictures from the same high-home camera:

1. Centre field through the pitch and for 0.95 s after contact (0.7 s on a ground ball).
2. **High home, wide**: the diamond plus the side of the field the ball is headed for.
3. **High home, tight**: cut a little past half way through the ball's flight (0.85 s later on a ground ball) to the spot where it comes down or is fielded, wide enough for the fielder and, on a deep ball, the track and wall. The ball drops into the picture.
4. The last picture holds for about 1.2 s after the ball stops.

The outfield-corner cameras are gone from the broadcast and the high base-line cameras are used only for a foul pop-up, which I did not see in any clip, so that choice is a guess. What a real broadcast does and this cannot: follow a high fly against the sky, and cut to runners or to the throw across the diamond, since neither runners nor throws are measured. A tag in the corner names the live shot. The other cameras, including the moving "director", are still in the menu.

## What I built

A page that replays real pitches and batted balls in 3D inside the ballpark they happened in. It holds twelve at-bats from three recorded games, all from BT's own fixtures:

| Park | At-bat | Why it is in the demo |
| --- | --- | --- |
| Coors Field (TOR at COL, 2025-08-06) | Schneider's 454 ft home run off a 53 mph eephus | The slowest pitch and the longest hit; thin air |
| | Schneider's ten-pitch strikeout | Fastball and curveball paths laid over each other |
| | Lukes's triple off the wall, 417 ft | A wall ball that the thin air made |
| | Fernández's 108 mph ground ball | Hops and roll to the fielder |
| loanDepot park (CHC at MIA, 2026-09-05) | Stowers's 442 ft home run | Indoors; "open the roof" at 6:48 PM |
| | Crow-Armstrong's four-pitch strikeout | Four pitch types in four pitches |
| | Crow-Armstrong called out on a challenge | The zone seen side-on, where the ball caught its bottom edge |
| | Bregman's double-play grounder | A one-pitch at-bat |
| | Ruiz's double off the wall, 391 ft | A home run in 16 of 30 parks |
| | Caissie's 77° pop-up | 164 ft high, over six seconds in the air (both modelled) |
| Nationals Park (NYM at WSH, 2024-07-04) | Winker's 407 ft home run to right centre | A second park with its real wall |
| | Vargas's 384 ft fly out | Caught on the track in front of a 402 ft wall |

What you can do in it:

- **Replay** with play/pause, a scrub bar and speeds. "Auto speed" runs the pitch at 30% so you can see it and the hit in real time.
- **Eleven cameras:** the fixed-camera broadcast (the default, described above), catcher, the batter's eyes, pitcher, the TV centre-field shot, side-on, press box, chase the ball, blimp, free drag, and an "auto" director that starts behind the plate and cuts to the press box on contact.
- **Pitch tab:** speed against the pitcher's own average for that pitch that day, time to the plate, spin, movement, how far inside or outside the zone, and how far apart this pitch and the one before it were where the hitter had to decide and at the plate. Toggles add the previous pitch's path, every pitch of the at-bat, the same pitch with no spin, where he usually put that pitch that day, and the hitter's decision point.
- **Hit tab:** exit speed, launch angle, distance, hang time, highest point, the wall in that direction, and how far the same ball would go with no air.
- **Parks tab:** the same swing in all 30 parks, each lit green if it leaves. Tap a park for its carry, wall distance and height.
- **AI tab:** a sample broadcast call you can play aloud with the replay, and a plain-language "what the pitcher was doing".
- **View tab:** the real sun for that pitch's own minute, a time-of-day slider (golden hour, night with lights and stars), and at Miami a button to open the roof.

## What works well

- **The pitch is exact.** Its path is BT's own `pitchFlight` from `packages/domain`, run on MLB's measured motion. Nothing about it is guessed.
- **Coors Field is recognisably Coors Field.** OpenStreetMap maps its wall, its infield and 161 seating sections by level. I lined that outline up with MLB's three published distances (foul lines and centre) and the fit is within 0.01 ft, so the fence shape is the real one, drawn without any MLB artwork. A home run reports the section it lands in.
- **The sun is real.** The Stats API gives each park's compass bearing, so the sun sits where it did for that pitch. Opening Miami's roof at 6:48 PM gives a low sun and a purple sky; sliding Coors to 9 PM turns the lights on with the Front Range behind left field.
- **The park comparison is the most fun.** Schneider's 454 ft at altitude is 421 ft in Miami's indoor air. Ruiz's double leaves 16 of 30 parks. Lukes's triple stays in 28.
- **Phone width works.** At 390 px the panel becomes a bottom sheet; the 3D view stays usable above it.

## What was hard, and where it is weak

1. **The batted ball's path is a model, not a measurement.** MLB publishes exit speed, launch angle, direction and distance, but not the path or the spin. I fly the ball with gravity, air drag and backspin lift, and fit the one unknown (backspin) so it lands where MLB says. The fitted spins come out plausible for the home runs (about 2,700 to 2,900 rpm) and less so for the two wall balls (about 200 and 540 rpm), which says the model is roughly right but not exact. The page labels hang time and height "modelled".
2. **Ground balls are two measured points and nothing between.** MLB gives where the ball first touched down and roughly where it was fielded. The second pass draws a faint dotted line between them and no hops; when the fielded point contradicts the first bounce (Fernández's) it is not drawn.
3. **Fielders are not tracked.** MLB's open feeds do not carry fielder positions. The second pass shows a faint marker at each position's typical spot, named with the real player, and nothing moves. This is the largest gap between this and a broadcast replay.
4. **Parks vary a lot in how well OpenStreetMap maps them.** Coors has everything. loanDepot park has only the building's outline, so its stands are a generic bowl and where home plate sits inside the outline is my estimate. I checked two parks; the other 28 need a survey.
5. **Five distances do not make a fence.** Away from Coors the fence is a smooth curve through the five to seven distances MLB publishes. Where each distance sits on the wall is not published (Coors's "left centre 420" is really about 15° off centre, not 22.5°), and wall heights are not in MLB's data at all. So the 30-park count can be wrong for any ball within a few feet of a wall. The page says this too.
6. **Hit direction is coarse.** The feed's hit coordinates put Fernández's fair ground ball 5° foul; I keep balls the play calls fair inside the lines.
7. **I could not test the CDN load or the spoken call here.** I tested with a local copy of the same three.js version in headless Chrome (software rendering) across every at-bat, tab and camera, with no errors. The page as shipped loads three.js 0.160.0 from jsDelivr, which I confirmed serves that file. The voice uses the browser's built-in speech, which a headless browser cannot play.

## Best ideas, ranked by impact against cost

| # | Idea | Impact | Cost to build | Running cost |
| --- | --- | --- | --- | --- |
| 1 | **3D pitch view in the at-bat viewer** (catcher and side cameras, zone as a volume, previous pitch's path, no-spin ghost, decision point) | High: it is what the 2D view cannot show, and all the data is already in BT | Medium: one lazy-loaded component and a design story | None: it runs in the fan's browser from data BT already serves |
| 2 | **"Same swing, 30 parks"** on every deep fly ball | High: it is a shareable fact ("gone in 16 of 30") | Medium: needs a checked wall table and the physics in `packages/domain` | None: a few milliseconds of arithmetic, done once per ball at ingest |
| 3 | **Hit replay in the real park** with real sun, weather and landing section | High for home runs | High: needs a park model per stadium (see the survey below) | None in compute; a one-off modelling effort |
| 4 | **Challenge view**: any challenged pitch, side-on, with the ball against the zone's edge | Medium, and timely with challenges in the game | Low once (1) exists | None |
| 5 | **Tunnel report** for an at-bat: which two pitches looked most alike at the decision point | Medium for the serious fan | Low once (1) exists | None |
| 6 | **Weather at game time** for outdoor parks | Medium: it feeds (2) and (3) | Low | Free tier or about $30 a month (below) |
| 7 | **Share a replay as a link** that opens on that pitch and camera | Medium | Low | None |

Ideas I thought about but did not build: a seam-accurate spinning ball (needs the spin axis, which the fixture does not carry); a strike-zone heat cloud for a pitcher's whole outing in 3D; a "stand where I sat" camera picked by section number (the OpenStreetMap sections make this possible at Coors); a side-by-side of two different pitchers' fastballs; exporting a replay as a short video BT renders itself (it would be BT's own drawing, not MLB's video, but worth a legal look before building).

## AI ideas for premium members

Each of these is written once per play and stored, so the cost depends on how many plays there are, not how many members watch. Prices are Anthropic's list prices for the current models (Claude Haiku 5.5 at $0.10 in and $0.50 out per million tokens; Claude Sonnet 5.5 at $2 and $10; batch jobs cost half). An at-bat is about 2,000 tokens in and 350 out.

| Idea | What the member gets | Cost |
| --- | --- | --- |
| **What the pitcher was doing** | Two or three sentences per at-bat from the pitch list, locations, his averages and the result. The demo's AI tab shows ten samples. | About $0.0004 an at-bat on Haiku 5.5: 3 cents a game, about $75 for a full season of every game. On Sonnet 5.5 about 60 cents a game. |
| **The call** | A broadcaster-style call of the play, read aloud by the browser's own voice in time with the replay. No audio is generated or stored by BT. | The same again; a better voice from a speech service would cost more and needs pricing. |
| **Ask about this play** | "How far at sea level?", "Why did he throw that?" answered from the play's data and the park model. | Per question, so it scales with use: cap it per member per day. |
| **Game story in replays** | The five at-bats that decided the game, each with its replay and a paragraph, built from win probability BT already has. | A few cents a game. |
| **What-if** | "Roof open", "in Denver", "with a 10 mph wind out": the model already answers these with arithmetic, so the AI only writes the sentence. | Negligible. |

Three cautions. The samples in the demo were written ahead of time by Claude from each at-bat's numbers, and I had to correct several against the data (who fielded it, how many outs, which side "inside" is for a left-handed batter), so a production version needs the facts handed to the model as data and a check that the text names nothing the data does not hold. "What the pitcher was trying to do" is an inference: nobody publishes the catcher's target, so the text should describe what happened and what usually follows, not claim intent. And a call in a named broadcaster's voice or style is something to avoid.

## Data sources: what each would take, and its licence

| Source | What it gives | Licence and terms | Cost | What I did |
| --- | --- | --- | --- | --- |
| **BT's own feed** (MLB Stats API, already ingested) | Every pitch's measured motion, spin, plate location, zone; exit speed, launch angle, distance, hit coordinates; the venue's five to seven distances, compass bearing, altitude, coordinates, roof and turf; game weather | The same exposure BT already carries for MLB's feeds (SAVANT-DATA.md) | None | Used the fixtures, plus one request for all 30 venues' facts, identified as BT |
| **Baseball Savant game feed** (S103) | Bat speed, induced break, estimated averages | As above | None | Not needed for the demo; bat speed would add a swing readout |
| **OpenStreetMap** | Stadium outline everywhere; at well-mapped parks the wall, infield, dugouts and every seating section by level | ODbL 1.0: credit "© OpenStreetMap contributors" on the page, and share any improved map data under the same licence. Drawing our own shapes from it is allowed; the legal note's risk 4 points at exactly this. | Free. A one-off extract per park, kept in the repo, not fetched live | Two small map extracts (0.8 MB and 2.7 MB), trimmed to 29 KB |
| **Open-Meteo** | Hourly temperature, wind, pressure, humidity and cloud for any place and past date | Data is CC BY 4.0 (credit required). The free service is for non-commercial use; a paid plan covers commercial use | Free to try; roughly $30 a month for the commercial tier (check the current price) | One request for the Coors game |
| **US National Weather Service** | Current and recent observations for US stations | US government work, public domain | Free | Not used; the alternative to Open-Meteo for 29 parks (not Toronto) |
| **Sun position** | Where the sun was | Arithmetic, no source | None | Computed in the page |
| **Wall heights** | How high each fence is | Published facts (team sites, Wikipedia: text is CC BY-SA, facts are free to restate) | A few hours to compile and check a table | Approximate values for eight parks, 8 ft elsewhere |
| **Elevation models** (USGS 3DEP, public domain) | Terrain for a skyline or mountains | Public domain | Free | Not used; the Rockies are a random silhouette |
| **Savant search CSV** (`statcast_search/csv?…&game_pk=`) | Who played each position on every pitch, the alignment label, spin axis, swing length, attack angle, arm angle | The same exposure as Savant's game feed; S104's catalogue lists it as a query, not a feed | None | Two requests (one a game), identified as BT, for the names and labels only |
| **Fielder positions** | Where each fielder stood and ran | Not in any open feed; Statcast tracking is MLB's and not published per play | Not available | Typical spots, drawn as approximate |
| **MLB's field drawings and video** | | MLB artwork and video | | Not used, by BT's rules |

Every request I made to MLB identified itself as `BaseballTheater (+https://baseball.theater/about)`; there was one, and it was not refused. The requests to OpenStreetMap and Open-Meteo used a similar name. Overpass (OpenStreetMap's query service) is not reachable from this environment's network, so I used OpenStreetMap's main map API for two small areas instead; a production survey should use a downloaded regional extract, not that API.

---

# Technical notes

## Files (all under `poc/3d-replay/` on the branch)

| File | Role |
| --- | --- |
| `index.html` | The built page (212 KB: 69 KB of page, 143 KB of baked data). Loads `three@0.160.0` and its `OrbitControls` from `cdn.jsdelivr.net/npm/` by import map |
| `page.src.html` | The authoring source; has a `/*__BT_DATA__*/` marker |
| `build-data.mjs` | Reads `fixtures/plays-*.json`, `fixtures/game-*.json` and `source/*.json`, runs the physics, writes `index.html`. Run with `node --experimental-strip-types poc/3d-replay/build-data.mjs` |
| `source/osm-parks.json` | The three parks' OpenStreetMap shapes in field feet (29 KB) |
| `source/savant-defense.json` | Who played each position and the alignment label, per at-bat, for two games (35 KB) |
| `source/venues.json` | Facts for all 30 venues from the Stats API (10 KB) |
| `source/weather.json` | Weather for the two games |
| `source/ai-samples.json` | The ten sample calls and explanations |
| `tools/prep-sources.py` | One-off script that trimmed the downloads into `source/` |

## Axes and units

Feet throughout, in Statcast's axes: origin at the back point of the plate, +x to the first-base side (the catcher's right), +y to centre field, +z up. The page maps that to three.js as `(x, z, -y)`.

## Pitch physics

- `pitchFlight(pitchData, 32)` from `packages/domain/src/coordinates.ts` gives the path from the release point (MLB's extension) to the plate's front edge. The build imports the TypeScript source directly. Times are shifted to start at release.
- **No-spin ghost:** take the measured acceleration, remove gravity, keep only the part along the velocity (drag), add gravity back, and fly from the same release position and velocity. The gap between ghost and pitch at the plate is the spin's whole effect.
- **Decision point:** the ball's position 175 ms before it reaches the plate.
- **Tunnel numbers:** the distance between this pitch and the previous one in the plane 24 ft from the plate and at the plate's front edge.
- **"His usual":** the mean plate location and speed of that pitcher's pitches of that type in that game (shown when there are three or more).

## Batted-ball physics (`flyBall` in `build-data.mjs`)

- Forces: gravity, drag `K·Cd·v²` against the motion, lift `K·Cl·v²` at right angles to it in the vertical plane. `K = ρA/2m` for a 5.125 oz, 9.125 in ball. Coefficients are those of Alan Nathan's public trajectory calculator: `Cd = 0.3008 + 0.0292 per 1,000 rpm`, `Cl = 1.12S/(0.583 + 2.333S)` with `S = rω/v`, spin fading with a time constant of about 25 s. Integrated in 5 ms steps from the pitch's plate-crossing point.
- Air density from pressure, temperature and humidity: Coors that day 0.960 kg/m³ (78% of sea level), Miami indoors 1.189.
- Wind is applied for the actual game (2.9 mph at Coors) and left out of every what-if.
- **Calibration:** scan backspin from −3,000 to 5,000 rpm, refine the crossing nearest 1,800 rpm so the range equals MLB's distance. The model reproduces all eight distances exactly; the spin it needs is the check on its honesty.

  | Ball | MLB distance | Fitted backspin | Hang | Apex |
  | --- | --- | --- | --- | --- |
  | Schneider HR (COL) | 454 ft | 2,866 rpm | 6.3 s | 126 ft |
  | Stowers HR (MIA) | 442 ft | 2,663 rpm | 6.2 s | 122 ft |
  | Lukes triple (COL) | 417 ft | 543 rpm | 4.8 s | 86 ft |
  | Ruiz double (MIA) | 391 ft | 183 rpm | 4.6 s | 81 ft |
  | Caissie pop-up (MIA) | 76 ft | 1,353 rpm | 6.4 s | 164 ft |

  The low spins on the two wall balls are the model saying "this ball carried less than a typical one hit this way", which sidespin, a mis-hit or MLB's own projection method would each explain. Sidespin (hook and slice) is not modelled.
- **Endings:** an air out stops where the arc reaches the measured catch spot on the way down (or at 5 ft); a non-home-run that reaches the fence stops at the wall; a home run flies until it meets the seating surface (found in the page, so it matches what is drawn). After any of these, a straight dotted segment (`groundTo`) joins the end to the measured fielded point. Nothing bounces.
- **30 parks:** the same launch and fitted spin through still 70°F air at each park's altitude, against a Catmull-Rom curve through that park's published distances (Coors uses its OpenStreetMap wall) and an approximate wall height.

## Stadium modelling

- **Alignment (Coors, Nationals Park):** project OpenStreetMap's nodes to feet around the venue's coordinates; grid-search then refine the plate position and bearing so the mapped wall is MLB's published distance away at −45°, 0° and +45° (`fit_plate` in `tools/prep-sources.py`). Coors: residual 0.001 ft, bearing 4.9° against the API's 4°. Nationals Park: residual 0.006 ft, bearing 25.3° against 28°; its mapped wall is 372 ft at −22.5° and 360 ft at +22.5° against published 377 and 370, so those two markers are not at 22.5°.
- **Broadcast shots (`planBroadcast`, `fitShot`):** each camera has one fixed position per park (centre field 48 ft up just left of dead centre; high home 165 ft behind the plate and 100 ft up). A shot is that position, an aim point and the widest angle any of its points makes with the aim, turned into a field of view that fits the part of the screen the panels leave free. The plan is a list of shots with start times after contact: the hold, the wide shot, the tight shot.
- **Field:** the mapped wall outline, outfield grass, infield dirt and infield grass as flat shapes; regulation chalk, bases, mound and plate drawn on top. Where nothing is mapped (Miami) the fence comes from the distances and the foul ground and infield are generic.
- **Stands (Coors):** each of the 161 mapped sections is triangulated and raked up from the wall by its `level` tag (0, 1, 2), with a speckled crowd texture. Heights and rake are my guesses; OpenStreetMap carries no heights for them.
- **Stands (Miami):** a generic two-tier bowl between the field's edge and the mapped building outline, with a batter's eye in centre.
- **Shell and roof:** the building outline is drawn back-face only, so it shows from inside and vanishes when the camera orbits outside, like a cutaway model. Miami's roof is the same trick at the building's tagged height.
- **Sky and light:** a gradient dome and one directional light follow the sun position computed from the venue's latitude, longitude and the pitch's timestamp; light towers and stars fade in below about 10° of sun.
- **Not done:** real shadows (only a blob under the ball), scoreboards, bullpens, dugout depth, advertising (deliberately none), player models beyond capsules.

## Sizes

- Page 251 KB. three.js core is about 1.27 MB uncompressed from the CDN (roughly 330 KB gzipped) plus 30 KB for the controls.
- In BT this must not land in the main bundle: lazy-load the 3D view as its own chunk on first open, and check it against the `size` task's budgets.
- Scene: about 15,000 triangles at Coors. Smooth on a laptop; not profiled on a low-end phone.

## What it would take to bring into BT properly

1. **A design story first (rule 18).** This is a new surface with real choices that are the owner's: where 3D lives (inside the at-bat viewer or its own view), the camera set and default, what is on by default, how "modelled" is told apart from "measured", the phone layout, colours for pitch types (this demo's are mine, not BT's ratified ones), and how the park is drawn. Nothing here is a ratified design, and this prototype should not be read as one.
2. **A FEATURES entry in the owner's words (rule 19)** for 3D replay, and separately for the park comparison and the AI text, since each is a different promise.
3. **An ADR for the renderer.** Adding three.js (or react-three-fiber) is a frontend architecture decision: bundle budget, lazy loading, WebGL fallback to the existing 2D view, accessibility (the 2D chart and the numbers stay the accessible path), reduced motion, and how it is tested (jsdom has no WebGL, so logic stays in `packages/domain` and the canvas gets a Playwright smoke test).
4. **Domain work (ADR-025, one implementation per calculation):** `battedBallFlight` with air density (replacing the no-drag `sampleBattedBallTrajectory`), `noSpinPitchPath`, `pitchSeparationAt`, `fenceDistanceAt`, `sunPosition`, `parkCarry`. Each small, pure and unit-tested against the numbers in this report.
5. **A park-shapes package or fixture set:** one checked-in shape file per venue, built by a script from an OpenStreetMap extract plus the Stats API distances, with the ODbL credit shown wherever a park is drawn. This is also most of what redrawing S105's fields needs, so the two should be planned together. Start with a survey of what OpenStreetMap maps for all 30 parks.
6. **Ports and ingest:** venue facts (bearing, altitude, distances) into the game snapshot; a `WeatherClient` port if weather is wanted, with the provider chosen for licence and cost; the park comparison computed once per batted ball at ingest and stored.
7. **AI, if wanted:** a port for the text generator, entitlement checks (premium), generation at ingest or on first request with the result stored, a spending cap, and a factual check of the text against the play's data. It needs the owner's decision on provider, budget and what premium includes.
8. **Legal look** before shipping anything that renders a replay to a video file, and a line in the about page for OpenStreetMap and the weather source.

## Requests made to outside services

| Host | Requests | Purpose |
| --- | --- | --- |
| `statsapi.mlb.com` | 1 | Teams with venue `fieldInfo` and `location`, as BaseballTheater |
| `baseballsavant.mlb.com` | 2 (second pass) | The search CSV for games 776836 and 823823, as BaseballTheater. Both answered 200 |
| `en.wikipedia.org` | 5 (second pass) | Wall heights. Four answered 429; not retried |
| `api.openstreetmap.org` | 6 map extracts (4 in the second pass), 1 capabilities check | Stadium shapes |
| `archive-api.open-meteo.com` | 3 | Weather for the Coors and Nationals Park games |
| `nominatim.openstreetmap.org` | 1 status check | Reachability only |
| `overpass-api.de`, `overpass.kumi.systems` | 3 attempts, all blocked by this environment's network | Not used |
| `cdn.jsdelivr.net` | 3 | three.js for testing |
| `mlb-cuts-diamond.mlb.com` | 28 (third pass) | 27 highlight clips, once each, plus one test, as BaseballTheater; kept in scratch only |
