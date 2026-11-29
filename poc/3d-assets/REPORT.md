# 3D parks, uniforms and players without logos or likenesses: what is feasible

**Open this:** `poc/3d-assets/index.html` (one file, 1.7 MB; it needs the internet only to load three.js from jsDelivr). Branch `poc/3d-player-stadium-assets`. Nothing here touches the backlog, the app or production. Nothing in the repository comes from a real person's photo, and nothing carries a team, league or sponsor mark.

## In plain language

**The owner asked** whether BT can get textures for stadiums and uniforms without logos, and turn photos of players into UV unwraps to get 3D players.

**Short answers:**

| | Can it be done? | How good | What it costs | Legal picture |
| --- | --- | --- | --- | --- |
| **Park ground** (grass, mowing pattern, dirt) | Yes, today, automatically | Good. A real aerial photo of the real field, lined up to BT's field coordinates (the bases, mound and infield arc land on the picture), with every painted mark removed | Free data, minutes of CPU, a look by a person or agent per park | Clean. US government aerials are public domain |
| **Park walls, seats, facade** | Partly | Plain: a padded wall and a raked band of seats in colours picked by hand. Reads as "a ballpark", not as that ballpark's stands | A day or two of modelling per park to do well | Clean if drawn or generated. Photos of walls are full of sponsors and need cleaning |
| **Uniforms** | Yes, today | A parametric kit: colours, pinstripes, piping, leg stripe, sock height, block numbers. It is painted on a body, so it has no folds or loose cloth | Minutes per colourway; a one-off modelling job for real cloth | Colours alone are safe. Colours plus a distinctive layout plus the city's name starts to lean on the club's trade dress |
| **A generic 3D player** | Yes, today | A rigged, posable athlete (0.8 MB) built from an openly licensed body model, in any pose given as 13 joints | Free; a second of CPU per body | Clean. It is nobody |
| **A photo turned into a UV texture** | The mechanics work | With the pose known, 98% of the texels a camera sees come back the right colour. With the pose estimated on this CPU, 82%. One photo sees only 41% of the body; the rest is a guess | Seconds per photo | See the next line |
| **A real player's photo turned into a 3D player** | Technically yes, with a graphics card | The current models are good. Faces from one distant photo are not | Cents of GPU time per player | **Not without licences.** It needs the players' association, the photographer, and for the uniform the league. This is the blocker, not the software |

**The best result** is the park ground. Public-domain aerial imagery (USGS NAIP) at about one foot per pixel shows each park's real mowing pattern and dirt, and it lines up with the OpenStreetMap outline the 3D replay already uses. At Nationals Park the aerial shows the club's wordmark painted twice on the grass and its logo behind the plate; the tool removes all three, and flattens the stands' shadow, without anyone marking them by hand.

**The honest limit** is the players. Everything that makes a 3D figure read as a particular player (his face, his build, his number in his team's uniform) is exactly what the law protects. The useful product is the layer underneath: a generic athlete, the right height and handedness, in a plain kit of the right colours, moving the way the data says. That can ship without asking anyone.

**I am not a lawyer.** The legal sections are my reading, meant to frame the questions for one.

## What the page shows

`index.html` is one scene: a park, ten generic players (a batter and nine fielders) and a panel.

- **Park tab:** Coors Field or Nationals Park. The ground is either *procedural* (drawn from the park's outline, its sampled colours and its measured mowing pattern) or the *aerial photo* (cleaned). The palette sampled from the aerial is listed. Wall and seat colours are pickers, because neither can be seen from above.
- **Uniform tab:** five generic kits ("Home whites", "Road greys", "Pinstripes", "Colour top", "Powder throwback"), eleven colour pickers, four switches and a number.
- **Player tab:** four poses (stand, fielder ready, batter's stance, pitcher's leg lift), skin tone, cap on or off, the fielders on or off, the live UV unwrap of the uniform on the model, and the result of the photo-to-UV test.
- **Sources tab:** where each thing comes from.

A link can open on a state, for example `index.html#park=nats&ground=aerial&cam=park&kit=Pinstripes&tab=uniform`.

Tested in headless Chrome (software rendering) with a local copy of the same three.js version, at 1400 px and 390 px wide: the page loads and draws, with no script errors (one 404, which I took to be the favicon). Not tested: the CDN load itself, a real phone, or frame rate on a phone. Ten copies of a 27,000-triangle body is heavy for a phone; see "Technical notes".

## 1. Stadium textures without logos

### What I tried, per source

| Source | Licence | Tried? | Result |
| --- | --- | --- | --- |
| **USGS NAIP aerial imagery** | Public domain (US government work) | **Yes, two parks end to end** | The best source by far for the ground. Sharp at Nationals Park (about 0.3 m pixels), softer at Coors (the service describes itself as mostly 0.6 m). Covers the US parks, so not Toronto; and a closed roof hides the field at the parks that have one |
| **OpenStreetMap** | ODbL 1.0: credit, and share improved map data | Yes (reused the replay prototype's extracts) | The outline that the aerial is registered to, and the mask for wall, track and infield. No colours or textures |
| **Procedural, from sampled colours** | Ours | **Yes** | The ground drawn from five colours, the outline, and the mowing period and directions measured off the aerial. Clean and tiny, and it carries this park's own pattern. The wall and seats in the page are procedural too |
| **Inpainting marks away** | Ours (OpenCV, Apache-2.0) | **Yes, on the aerials** | Works well for paint on grass and dirt. Detail below |
| **Wikimedia Commons photos** | Per photo, mostly CC BY-SA or CC BY | **Blocked.** Two requests to Commons' API both answered 429 (rate limit on this network); not retried further | Untested here. Would give wall, seat and facade colours and reference for modelling. Almost every such photo shows sponsors' signs and the club's marks, so it is a reference to sample colours from, not a texture to use. CC BY-SA would also attach to a texture made from it |
| **Mapillary** | CC BY-SA 4.0 | No. Its API needs an account token (a stop line) | Street-level photos of the outside of parks: facade brick and steel. Same caveats as Commons |
| **Generative texture models** | Varies by model | **Not run.** The download budget went to the body and pose models | A seamless "stadium seats" or "padded wall" tile from a text prompt is within what open models do, and a small one should run on a CPU. But nothing a generator makes is specific to a park, so it competes with the short drawing code in the page, not with the aerial. Check the model's licence: several popular ones are free only under a revenue cap or for non-commercial use |
| **MLB's broadcast video** | MLB's | No, by the rules | The deep dive covered it |

### The aerial pipeline, and what came out

Two tools. After the download (one image request of 6.5 MB per park), registration took about 25 seconds for Coors and over two minutes for Nationals Park; cleaning takes seconds.

1. **`tools/register_aerial.py`** finds where home plate is in the aerial and which way the field points, by sliding the OpenStreetMap outline over the picture until the mapped field is green, the mapped infield dirt is not, and the band just outside the wall is not. It uses the aerial's near-infrared band to tell grass from everything else. I checked both fits by eye: the bases, the mound and the infield arc land on the picture.
2. **`tools/field_texture.py`** then makes three things:
   - **A palette:** light and dark grass, dirt, warning track, seats.
   - **The mowing pattern:** both parks mow about 12 ft bands in two directions (Coors at 86° and −50°, Nationals Park at about ±45°). That is enough to redraw the pattern procedurally.
   - **A cleaned field texture** (1024 px, about 27 KB as WebP): the playing surface only, with paint removed and shadow flattened.

| | Coors Field | Nationals Park |
| --- | --- | --- |
| Marks in the raw aerial | None I could read. Chalk and bases only | The club's wordmark painted twice on the grass, its logo behind the plate, and marks on roofs and the scoreboard outside the field |
| Surface classed as paint and filled in | 2.0% | 9.8% |
| Turf in the stands' shadow | 0.1% | 24% (flattened where the grass was still readable; the deepest part is left transparent, and the procedural ground shows through) |
| After cleaning | Clean | Clean. I compared the plate area before and after at 2.6×; the two wordmarks were gone, and the plate logo, which first left a ghost, is now replaced outright (below). I looked at the final texture at normal size, not enlarged again |

**How the marks are removed.** Anything on the surface that differs strongly from its own neighbourhood is treated as paint and filled from around it; that takes out chalk, bases, logos and wordmarks alike, with nobody pointing at them. The 15 ft around home plate, where a club paints its mark, is not cleaned but replaced with flat dirt of the park's own colour. Chalk, bases and the plate are then drawn by the 3D scene, as regulation geometry. Only pixels classed as turf or dirt are kept at all, so a bullpen roof or a scoreboard inside OpenStreetMap's outline cannot ride along.

**What the aerial cannot give:**

- **Anything vertical.** The outfield wall, its padding, the seats' real colour (they are in shadow and empty: Coors' seats read as near-black), the facade. These need a reference photo or a published fact, and a person to choose.
- **Detail up close.** A foot per pixel is fine from the press box and soft at field level. The page's procedural ground is no sharper as built (it is drawn at about 3 pixels per foot); a product would add procedural detail near the camera and use the aerial far away.
- **Closed roofs, and Toronto.** The roofed parks may show a roof instead of a field. Toronto needs Canadian open imagery (not checked).
- **One moment.** The mowing pattern changes during a season; the aerial is one day in one summer. The service did not return the acquisition date.

**An open discrepancy.** My fit puts Coors Field's centre-field direction at 0.0° east of north in the aerial; the replay prototype's own fit of the same outline said 4.9°, and MLB's feed says 4°. The overlay agrees with my number, so I think the two tools differ in convention, not in the park, but I did not prove that. It should be settled before either is reused.

## 2. Uniforms without logos

### What I built

`tools/uniform.py` bakes two small pictures from the body's UV layout: one says which part of a uniform each texel is (jersey, sleeve, undershirt, pants, belt, sock, shoe, skin) with masks for pinstripes, piping and a leg stripe; the other says where each texel sits inside a panel on the back. Any uniform is then painted from about a dozen colours and four switches, in Python or in the browser (the page does it live). The numerals are plain blocks on a 5 × 7 grid, defined in the file. There is no wordmark, no crest and nothing on the cap.

| Element | In the kit? | Note |
| --- | --- | --- |
| Jersey, pants, sleeves, socks, belt, shoes, cap and bill colours | Yes | |
| Pinstripes | Yes | Run in the body's own space, so they are continuous across UV seams. They bend where the limbs bend |
| Placket and collar piping, sleeve cuff, leg stripe | Yes | |
| High socks or long pants | Yes | |
| Back number | Yes | Block numerals with an outline colour |
| Name on the back, front number, sleeve patch area | Not built | The back panel has room for a name |
| Chest wordmark or script, cap emblem | **No, deliberately** | These are the marks |
| Loose cloth, folds, an untucked hem, real cleats | No | The uniform is paint on a smoothed body. It reads as a uniform from replay distance and as body paint up close |

### How close can it get to "that team" without infringing?

Closer than is comfortable, which is the point to be careful about.

- **Safe ground:** a home-white and a road-grey kit with a trim colour, generic block numbers, and the team named in text beside the figure, as BT already names teams everywhere. Colours by themselves are not owned by anyone, and saying which team a figure plays for is ordinary reference to a fact.
- **Where it starts to lean on trade dress:** when the *combination* is distinctive enough that the figure reads as that club with the text removed. Navy pinstripes on white with no name on the back; a particular powder blue with a particular red; green and gold with white shoes. US courts have treated a team's colour scheme, combined with other things that point at the team, as protectable (a 2008 appeals decision about university colours on T-shirts is the usual citation; from memory, check it). Those cases were about merchandise, and a replay that reports what happened is a different use, but a paid product is where a club's lawyers look.
- **Number fonts and scripts:** several clubs' numerals and scripts are distinctive designs. Typeface designs get little copyright protection in the US, but a custom numeral set works as part of the uniform's look. Plain block numerals for everyone avoids the question.
- **My recommendation:** ship a *palette per team* (two or three colours, taken as facts) applied to a small set of *generic layouts* that are the same for every club, and no club-specific layout. That reads as "the team in navy and white", not as a copy of its uniform. The kits in the page are named for what they look like, not for clubs, for the same reason. Whether to go further (a pinstripe layout only for the clubs that wear pinstripes) is a question for a lawyer, not for an agent.

## 3. Player photos to UV unwraps to 3D players

### The state of the art (from memory; check each before relying on it)

| Family | Examples | What it gives | Runs on this CPU? | Licence, as I understand it |
| --- | --- | --- | --- | --- |
| **Parametric body models** | SMPL, SMPL-X | A posable, shapeable body mesh with a fixed UV layout. The base almost every method below stands on | Yes (the model is tiny) | **Non-commercial** unless licensed (through Meshcapade). Needs an account to download, so I did not |
| | **Anny** (NAVER, 2025), over MakeHuman | The same kind of model | **Yes: used here** | **Apache-2.0 code, CC0 body data** (both licence files read in the installed package). This is the one that removes the SMPL problem |
| | MHR (Meta, 2025) | The same, used by SAM 3D Body | Probably | Apache-2.0 |
| **Mesh recovery from a photo or video** | HMR2.0 / 4DHumans, TokenHMR, Multi-HMR | Pose and body shape per frame | Slowly; practical only on a GPU | Code is open, but they output SMPL, and several checkpoints are trained on non-commercial data |
| | SAM 3D Body (Meta, late 2025) | The same, more robust, on MHR | Not tried: I understand the download is gated (an account) and the backbone is large | A Meta licence that I understand allows commercial use |
| | MediaPipe Pose | 33 landmarks in 3D, plus a person mask | **Yes: 0.1 s a picture. Used here** | Apache-2.0 |
| **Clothed reconstruction** | PIFu, PIFuHD, ICON, ECON | The actual surface with clothes, from one photo | No (GPU) | Mostly non-commercial |
| **Animatable avatars from one image or a video** | LHM, IDOL, ExAvatar, Gaussian-avatar methods | A full avatar that can be re-posed | No (large GPU) | Mixed; most depend on SMPL-X |
| **Texture into a UV map** | Projection (what I built), then learned completion (diffusion inpainting in UV space) | The UV unwrap the owner asked about | **Projection: yes.** Learned completion: GPU | Projection is ours |
| **Image-to-3D generators** | TripoSR, TRELLIS, Hunyuan3D 2.x, InstantMesh, Stable Fast 3D | A static textured mesh of whatever is in the picture, not rigged | TripoSR is said to run on a CPU. **I tried it and it failed to load** against this machine's library versions; I spent one attempt and stopped. The rest need a GPU | TripoSR and TRELLIS: MIT (TRELLIS leans on a non-commercial NVIDIA renderer). Hunyuan3D: Tencent's own licence, which excludes the EU, UK and South Korea. Stable Fast 3D: free under a revenue cap |
| **Auto-rigging a generated mesh** | UniRig, commercial services (Tripo, Meshy, Rodin) | Bones for the mesh above | GPU, or a paid service | Mixed |
| **Generic rigged avatar with a face texture** | Ready Player Me (I believe it has been wound down), Avaturn, MetaHuman; FLAME for the head; MediaPipe Face Mesh for a face UV on CPU | A stock body with a photo-derived face | MediaPipe's face mesh: yes (downloaded, not run) | MediaPipe Apache-2.0; FLAME 2023 is CC BY; the services have their own terms |

**What this means for BT.** The pieces that are clean, free and run on a CPU are enough to build the generic layer: an open body model, an open pose estimator, and texture projection. Everything that makes a *specific* person (a learned body-and-clothes reconstruction, a face) needs a GPU, mostly sits under non-commercial licences, and is the part the law restricts anyway.

### What I built and measured

**A generic athlete** (`tools/body.py`, `tools/build_athlete.py`): the Anny model at settings I chose (adult male build, 1.88 m, athletic), reduced from 104 bones to 22, smoothed and pushed out a centimetre where a uniform goes so that it reads as clothed, with a cap. Exported as a standard rigged GLB (`assets/generic-athlete.glb`, 798 KB, 14,898 vertices, 27,420 triangles) with four pose clips. It is nobody's likeness: the face is the model's neutral default with no texture.

**Pose from joints** (`retarget` in `body.py`): takes 13 joint positions (hips, knees, ankles, shoulders, elbows, wrists, head) and turns the skeleton so each limb points the same way. It uses only directions, so the body keeps its own proportions. The same function serves a hand-written pose, a pose estimator's output, and (not connected here) the deep dive's video skeletons. A rest pose passed through it comes back exact.

**Photo to UV, on a picture with a known answer** (`tools/unwrap_test.py`). I rendered the athlete in a known uniform, called that render "the photo", and recovered the UV texture from it alone. Nothing here involves a real person, so the result is in the page and in `assets/unwrap-demo.png`.

| | Result |
| --- | --- |
| Share of the body's texture one front photo reaches | **41%** |
| Front and back photos together | **75%** |
| Right colour, of the texels seen, with the true pose and camera | **98%** (unshaded picture). This is the ceiling |
| The same with the pose estimated from the picture (MediaPipe, 0.1 s) and the camera fitted to its joints | **82%**. The fitted body overlaps the true outline by 71%; joints fit to about 16 px in a 1080 px picture |
| With normal lighting in the picture | The numbers fall to 47% and 39% within the same tolerance, because **the photo's light and shadow are baked into the texture.** A real pipeline has to remove lighting, and that is its own model |
| Filling what was never seen | Mirroring left to right covers another 10 to 14%. The rest is copied from the nearest seen point. From the front photo alone, the back comes out as a smear of the front: **the back number does not exist in a front photo, and nothing can invent it.** With both photos it is there |

"Right colour" means within 20 of 255 per channel on average.

**On a real photo** (scratch only, now deleted, described here as the rules ask). One free-licence stock photo of a non-player (Pixabay's licence; the picture MediaPipe's own examples use): a woman sitting on a cobbled street in black sportswear. MediaPipe found her in 0.09 s. The fitted body overlapped her outline by 67%, joints within about 18 px, and 94% of the texels it sampled landed on her and not on the street. The avatar came out in her clothes' colours (black top, black tights, bare arms). The face was a smear, the hair was painted onto the skull, and everything the camera did not see was guessed badly. That is the honest state of a CPU-only, openly licensed pipeline on one casual photo: **it transfers colours and rough clothing, not a likeness.**

**What a GPU pipeline would add** (not run, so this is expectation, not measurement): a learned fit in place of my joint-direction fit, which should close most of the gap between 71% outline overlap and the ceiling; lighting removal; learned completion of the unseen texture; and a face model. None of it changes the 41% fact: one photo sees less than half a body.

## 4. Real players' likenesses (analysis only; nothing was built)

Turning a real player's photo into a 3D model stacks several separate rights. Clearing one does not clear the others.

| Right | Who holds it | What it covers | What a product needs |
| --- | --- | --- | --- |
| **Right of publicity** | The player (state law; it differs by state) | Commercial use of his name, image and likeness. Courts read "likeness" broadly: not only the face | A licence, in practice through the players' association |
| **Group licensing** | The MLBPA (through its commercial arm) for uses of several players together | Any product using a number of players' names and likenesses | The MLBPA's licence. Terms are not public; expect a guarantee and a royalty, sized for game publishers |
| **Photo copyright** | The photographer or agency (MLB Photos, Getty, AP, team photographers) | A mesh or texture made from a photo is a work derived from it | A licence from the photo's owner, or photos under a free licence, or BT's own photos |
| **The league's marks** | MLB and its clubs | Logos, wordmarks, uniform designs | MLB's licence, if the uniform is to be the real one |
| **Biometric privacy** | The person (Illinois and a few other states) | Extracting face geometry from a photo of an identifiable person can count as collecting a biometric identifier | Consent, or do not build face geometry from photos at all |

**The two lines of cases that frame it** (from memory; a lawyer should check them):

- **Names and statistics are facts.** A fantasy-sports company won the right to use players' names and statistics without a licence (an appeals court, 2007), and later decisions have followed it. BT's use of names with data rests here.
- **Avatars are not.** A video-game publisher lost twice (two appeals courts, 2013) over college-football games that used *unnamed* avatars with each real player's height, weight, build, skin tone, hair, jersey number, position and home state. The courts held that recreating the player in the setting he is known for is using his likeness, even with no name and no photo. A later case about retired professionals went the same way.

The second line is the one that matters here, because **"a generic body with the player's name, number and team colours" is close to what lost.** What tipped those cases was the accumulation of personal attributes on a figure doing what the player does. BT has one real difference: it replays plays that actually happened, as reporting does, where the games let users make the avatars do new things. That helps, and nobody should rely on it without advice.

**A ladder, from safe to licensed:**

| Step | What the figure carries | My reading |
| --- | --- | --- |
| 1 | One generic body for everyone, a neutral kit, no number. The play's caption names the players in text | Safe. This is the 3D replay today with a better figure |
| 2 | The same, in a generic kit of the team's colours, with the team named in text | Safe as to players. See trade dress above for the kit |
| 3 | Add the player's name as a floating label, and his real height and throwing or batting side (published facts) | Probably fine: it is the box score drawn in 3D |
| 4 | Add his number on the back | **The grey line.** Number plus team plus position plus height on a figure re-enacting his play is the list from the cases above. Get advice before this step |
| 5 | Add skin tone, hair, beard, build | Over the line without a licence. Each one is a personal attribute chosen to make the figure look like him |
| 6 | His face or a texture from his photo | Needs the MLBPA, the photo's owner, and care with biometric law. With the real uniform, MLB too |

**What I would do:** build to step 3, hold step 4 for a lawyer's answer, and treat steps 5 and 6 as a licensing conversation that only makes sense once the product has an audience. A user-side option sidesteps much of this: let a premium member pick the kit colours and figure style for their own view, so BT ships neutral figures and the member dresses them.

**What is safe as an input, licence or not:** nothing from MLB, Getty or AP photos. Fan photos under free licences clear the copyright only (with attribution, and share-alike would attach to the texture), not the player's own rights. So there is no free source of player textures, and the generic body is not a stopgap but the product.

## 5. Cost and product fit

### Per asset (my estimates; get quotes before relying on the money figures)

| Asset | Automatic part | Hand work | One-off or per item | Rough cost |
| --- | --- | --- | --- | --- |
| **Park ground** (aerial + palette + mowing) | Fetch, register, clean: a few minutes of CPU at most | A look at the overlay and the cleaned picture, by a person or a vision model: 5 minutes | Per park, the open-air US parks | A few dollars of agent time per park; about a day for all of them |
| **Park wall and stands, plain** (as in the page) | All of it, from the outline | Two colours and a wall height per park from published facts | Per park | An hour or two for all 30 |
| **Park stands, recognisable** (decks, roofs, landmarks, a scoreboard shape with nothing on it) | The outline and, at well-mapped parks, the seating sections | Modelling from reference photos | Per park, a real job | Half a day to two days of a 3D modeller per park. For 30 parks, three to eight weeks |
| **Uniform kit, painted** | The maps are baked once | About a dozen colours and four switches per colourway | Per colourway, trivial | Five minutes each; a day for every club's home, road and alternates |
| **Uniform as real cloth** (jersey and pants as their own meshes, folds, cleats, glove, helmet) | None | A character artist | **One-off**, shared by every team | One to two weeks |
| **Generic player body** | All of it. Height and build per player are parameters | None | One-off, then a second or two of CPU per body | Nothing |
| **Lower-detail bodies for phones** | Mostly (mesh reduction) | Checking the seams | One-off | A day |
| **Player from a photo** | Fit, project, complete, on a GPU | Checking every one; fixing faces | Per player, over a thousand a season | Cents of GPU each. The cost is the licence, then the checking |

### What premium members could get, in order of what I would build

1. **Figures in the 3D replay and the deep dive** in place of capsules and stick skeletons: the pitcher's leg lift, the batter's stance, fielders in a ready position, each the right height, in a neutral or team-coloured kit. No new data and no licence.
2. **The real ground under the replay:** each park's actual mowing pattern and dirt.
3. **"Dress the figures":** a member's own choice of kit style and colours, saved to their settings.
4. **The deep dive's reconstructed motion on a body:** the video skeleton driving the figure, with the uncertainty still shown.
5. **Later, with licences:** names and numbers on backs, then likenesses.

### How it plugs into the two earlier prototypes

- **3D replay:** its scene uses the same field coordinates, so the cleaned aerial drops onto its ground plane as a texture, and the palette can replace its hand-picked colours. Its fielder markers become figures at the same spots. The body should load lazily with the 3D view, and it needs lower-detail copies before ten of them go on a phone.
- **Deep dive:** its `poses3d.json` holds joint positions per frame; `retarget` takes that kind of input and returns bone rotations. I did not connect them, because that data comes from MLB's video, which the rules kept out of this run. Two things to expect when it is connected: the weak axis the deep dive reported (depth towards home plate) will show as a figure that leans or slides, and a solid body makes a wrong pose look more certain than a striped skeleton does, so the "estimated" treatment has to carry over to the figure.
- **Into BT proper:** the same route the other two reports set out: a design story first, a FEATURES entry in the owner's words, an ADR for the renderer, and a park-assets fixture set built by a script. New for this work: a note that the body model is Anny and not SMPL, and a credits line for USGS, OpenStreetMap, Anny and MakeHuman.

### What this run used

| | Amount |
| --- | --- |
| Wall-clock | Roughly two and a half hours, one agent (my estimate; I had no clock) |
| Tool calls | About 60 |
| Tokens | No meter was available to me. The coordinator's record is the figure to use |
| Sub-agents | None. This session can only start separate cloud sessions, which cannot see the scratch folder, so splitting would have meant downloading everything again in each |
| Compute | 4 CPU cores, no GPU. Registration 25 s to over 2 min per park; athlete build 20 s; unwrap test 75 s |
| Downloads | About 4.4 GB in total: 2.6 GB of Python packages (PyTorch CPU, OpenCV, MediaPipe, Anny and their dependencies), 1.7 GB for the TripoSR model that then would not load, and about 50 MB of imagery and small models. Under the 5 GB line. All of it is deleted |
| Stop lines | None crossed. Three I stopped at without asking, because the answer was plainly no: SMPL and SAM 3D Body downloads (accounts), and Mapillary (a token) |

## Technical notes

### Files (`poc/3d-assets/`)

| File | Role |
| --- | --- |
| `index.html` | The built page |
| `page.src.html`, `build.mjs` | Its source and the build (`node poc/3d-assets/build.mjs`) |
| `assets/coors-field-aerial.webp`, `assets/nats-field-aerial.webp` | Cleaned top-down field textures, 1024 px over 700 ft, transparent outside the playing surface. From USGS NAIP (public domain) |
| `assets/generic-athlete.glb` | The rigged body and cap, with four pose clips. Generated |
| `assets/uniform-regions.png`, `assets/uniform-backmap.png` | The uniform maps. Generated |
| `assets/unwrap-demo.png` | The photo-to-UV test's four textures, from a rendered picture of the generic body |
| `data/coors-field.json`, `data/nats-field.json` | Palette, mowing pattern and cleaning statistics per park |
| `data/athlete.json` | Bones, regions, numerals, kits and pose names for the page |
| `data/unwrap-test.json` | The test's numbers (synthetic picture only) |
| `tools/register_aerial.py`, `tools/field_texture.py` | The aerial pipeline |
| `tools/body.py` | Body build, skeleton, retargeting, skinning, and the software rasteriser |
| `tools/uniform.py` | Uniform maps, numerals and the composer |
| `tools/build_athlete.py` | Builds the GLB, the maps and the kit previews |
| `tools/unwrap_test.py` | The photo-to-UV test |

The tools need a Python environment with the packages listed below and, for the aerial ones, the two tiles fetched again; the scratch copies are deleted.

### Methods

- **Aerial request:** the image service's `exportImage`, 380 m square around the venue's coordinates, 1267 px, four bands, in Web Mercator so that pixels are square on the ground.
- **Registration score:** share of mapped turf that is vegetation, minus the same for mapped infield dirt and for a band just outside the wall; searched coarse to fine over plate position and bearing.
- **Vegetation test:** the near-infrared band is bright on almost everything in these tiles, so the index threshold is high (0.38), and turf must also be green-dominant. Shadowed seats pass the index and fail the colour test.
- **Paint:** difference from a 31 px median above a threshold, grown by two pixels, filled with OpenCV's Telea inpainting. A learned inpainter (LaMa, Apache-2.0 as I recall) should do better on large marks and on photos of walls; not run.
- **Shadow:** brightness over the turf is divided by its own heavily blurred copy, which keeps the 12 ft mowing bands and removes the stands' shadow.
- **Mowing pattern:** the two strongest peaks in the spectrum of the turf's fine brightness.
- **Body:** Anny 0.6.2's default rig and mesh; phenotype `gender 0, age 0.67, muscle 0.8, weight 0.5, height 0.6, proportions 0.55`. Bones folded 104 to 22 by summing skin weights into the kept ancestor, top four kept. Rest joints are world-aligned, so a pose is one rotation per bone.
- **Cloth stand-in:** six rounds of smoothing and an 11 mm push along the normal, weighted by how much each vertex belongs to the torso, upper arms and legs.
- **Uniform maps:** each UV texel gets its rest-pose 3D position and its bone group by rasterising the mesh in UV space; regions are then rules in body space. Pinstripes are a function of the body's sideways coordinate, not of UV, which is why they cross seams cleanly.
- **Unwrap:** each texel's posed surface point is projected into the picture; it takes that pixel if it is the nearest surface along the ray (12 mm tolerance) and faces the camera. Unseen texels take the mirrored point's colour if that was seen, otherwise the nearest seen point's.
- **Camera fit:** the body is posed from the estimator's 3D joints, then moved, turned slightly and scaled so its joints land on the estimator's 2D joints under an assumed 28° field of view.

### What went wrong on the way, and what caught it

| Wrong first answer | Caught by |
| --- | --- |
| Aerial stretched about 30% north to south (a latitude and longitude request) | The outline overlay: the mapped field was a third longer than the pictured one. Refetched in a square-pixel projection |
| Vegetation threshold that called the whole city green | Negative registration scores; sampling the bands on grass, dirt, seats and road |
| Shadowed stands and a scoreboard inside the "field" at Nationals Park | Looking at the texture over a magenta background |
| A ghost of the plate logo left by inpainting | Looking at the plate area enlarged. Fixed by replacing the plate circle, not cleaning it |
| The body came out female at `gender 1` | The first render |
| Back numbers mirrored | The kit preview |
| The scalp poking through the cap | The first screenshot of the page. The cap was enlarged; I did not look at a close-up again afterwards |
| Rest pose not returning exactly through the retargeter (3 cm) | A round-trip check; the neck used two different reference directions |
| Real-photo statistics written into a committed JSON file | Re-reading the rules before the final commit; removed and the unpushed commit amended |

### Not done

- No wall, seat or facade colours from photographs: Commons was rate-limited and Mapillary needs an account.
- No generative textures and no learned inpainting were run.
- No image-to-3D result: TripoSR's one attempt failed on a library mismatch.
- No GPU methods at all, and no SMPL-based method (account and licence).
- No face work of any kind.
- The body has one build. Height and weight per player are a parameter change, not shown.
- No lower-detail body, no compression of the GLB, no phone profiling.
- Only two parks, both open-air and both well mapped.
- The figures are not connected to the deep dive's motion data.
- The batter's stance is rough: the front arm crosses high in front of the neck.

## Requests made to outside services

No request went to any MLB host. No paid service, account or credential was used. Requests I wrote by hand carried `User-Agent: BaseballTheater-poc/0.1 (+https://baseball.theater/about)`.

| Host | Requests | What | Result |
| --- | --- | --- | --- |
| `imagery.nationalmap.gov` (USGS) | 8 | Service description (2); aerial tiles for Coors Field and Nationals Park, twice each because the first projection was wrong (4); catalogue query for acquisition dates (2) | All 200. 26 MB. The date query returned overview rows with no dates |
| `commons.wikimedia.org` | 2 | A reachability check, and one later retry | Both 429 (rate limit). Not retried again, not worked around |
| `graph.mapillary.com` | 1 | Reachability | 500 without a token. Not pursued |
| `planetarycomputer.microsoft.com` | 1 | Reachability of its NAIP catalogue | 200. Not used |
| `cdn.pixabay.com` | 1 | One stock photo of a non-player (Pixabay licence), for the scratch-only test | 200, 234 KB. Deleted |
| `storage.googleapis.com` | 2 | MediaPipe's pose model (31 MB) and face model (4 MB, unused) | 200 |
| `huggingface.co` | 3 | Model metadata; TripoSR's config and weights (1.7 GB) | 200. Deleted unused |
| `github.com`, `raw.githubusercontent.com` | 2 | TripoSR's source; a reachability check | 200 |
| `pypi.org`, `download.pytorch.org` | package installs | PyTorch (CPU), NumPy, OpenCV, SciPy, MediaPipe, Anny, trimesh, scikit-image, Transformers, rembg, ONNX Runtime and dependencies | About 2.6 GB installed |
| `cdn.jsdelivr.net` | 5 | three.js 0.160.0 files for local testing | 200 |

### Licences of what was used

| Thing | Licence | In the repository? |
| --- | --- | --- |
| USGS NAIP imagery | Public domain | Yes, as two cleaned field textures and palettes |
| OpenStreetMap outlines | ODbL 1.0, credited in the page | Yes (already in the replay prototype) |
| Anny body model | Apache-2.0 (code), CC0 (MakeHuman body data) | Yes, as the generated GLB and maps |
| MediaPipe Pose | Apache-2.0 | No (used to produce numbers) |
| OpenCV, NumPy, SciPy, PyTorch | Apache-2.0 / BSD | No |
| three.js | MIT | Loaded from the CDN |
| Pixabay photo | Pixabay Content Licence | No. Scratch only, deleted |
| TripoSR | MIT | No. Never ran |
| **Flagged non-commercial, and not used:** SMPL and SMPL-X, most HMR checkpoints, PIFuHD/ICON/ECON, the larger Depth Anything models | | |
