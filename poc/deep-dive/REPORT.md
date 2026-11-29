# Play deep dive: how much of one play can be rebuilt in 3D

**Open this:** `poc/deep-dive/index.html` (one file, about 270 KB; it needs the internet only to load three.js from jsDelivr). Branch `poc/play-deep-dive`. Nothing here touches the backlog, the app or production. No video, frame or still is in the repository.

## In plain language

**The play.** Andy Pages' catch on Ernie Clement's fly ball for the last out of the bottom of the 9th, 2025 World Series Game 7 (Dodgers at Blue Jays, bases loaded, 4-4, Yoshinobu Yamamoto pitching). I chose it because it is a World Series moment and a great catch at once, it is one pitch long, it has bat tracking, and it has a lot of footage:

- two per-pitch Savant clips;
- the cut highlight, with two replay angles;
- MLB's own "Statcast" highlight. That one shows a second camera's view of the pitch, and it prints numbers on screen (hang time, Pages' speed and distance) that I could check my work against.

**How much can be rebuilt.** More than I expected, and unevenly.

| | What you get | How good |
| --- | --- | --- |
| The pitch | Its whole flight, already measured by MLB | Exact. The video agrees with MLB's numbers to under one pixel |
| Timing | Video time locked to measured time | A fifth of a frame (3 ms) at release; half a frame at contact |
| The pitcher's body | A full 3D pose for 4.4 seconds, wind-up to follow-through | Good sideways and in height (an inch or two). Weak towards home plate (about a foot), and the throwing hand vanishes into blur for the last two frames before release |
| The batter's body | The same, stance to follow-through | The same split. His position relative to the ball at contact matched Savant's to **0.1 inch sideways and 3 inches front-to-back** |
| The bat | Seen in the stance and after the swing | **Not seen during the swing at all** (10 frames). The swing has to be modelled from Savant's bat numbers |
| The ball off the bat | Hang time and the catch point, from video | Hang time to 0.02 s. This **corrected BT's model by a full second** and about 23 ft of height |
| The outfielders | Pages' and Hernández's routes from 1 second after contact to the catch | Within about 3% of distance. Pages: 118 ft seen against MLB's 121 ft; top speed 31.1 against 29.2 ft/s |
| The catch | Where and how high | 376 ft out (±13), about 8 ft up (±1). MLB publishes neither |
| The look of the place | Field, wall and stands as flat pictures laid on the 3D shapes | Works on a laptop CPU. True 3D "splats" do not, and the footage cannot support them anyway |

**What cannot be known from what exists:**

- the bat's path through the swing;
- the ball's spin and exact path in the air;
- each outfielder's first second;
- the other seven fielders and the runners, who are never on camera long enough;
- anything finer than the footage's 60 frames a second at 720 lines.

**What it would cost.** This first run, tools and all, took about 1 hour 20 minutes of an agent's time on a 4-core machine with no graphics card. With the tools now written, a repeat is about 45 minutes of compute and 20 to 40 agent steps: a few dollars of agent time and well under a dollar of compute per play. See "The product question".

**The catch for a paid product is legal, not technical.** Analysing MLB's video to get numbers is one question. Showing anything made from its pictures is a harder one. And the open pose model I used cannot be used commercially as is. See "Risks".

## The page

`index.html` is a deep-dive scene built on the 3D replay prototype's conventions (same axes, same look). It plays 9 seconds: wind-up, pitch, swing, fly ball, catch.

The owner's rule holds, with a third treatment added:

| Treatment | Means | Drawn as |
| --- | --- | --- |
| Solid white and gold | Measured by MLB | The pitch and its trail, the release point, the zone, the launch arrow, the 366 ft ring, the feed's fielded point |
| **Amber stripes with a halo** | **Estimated from video** | Both skeletons (each bone fades with its confidence; a halo stretched along the weak axis shows the depth error), the bat where it was seen, both outfielders and their tracks (halo = error radius), the catch point with its error bar, the refitted ball path, and the two broadcast cameras where the calibration put them |
| Dotted and see-through blue | Modelled by BT | The ball's path from distance alone, the bat through the swing, each outfielder before the camera found him, the fielders nobody filmed |

The panel has four tabs:

- **The play:** three boxes, one per treatment.
- **Checks:** each video estimate beside MLB's number for the same thing.
- **What's what:** per part, where it comes from.
- **View:** switch each kind of information off.

The readout at top right changes its border when its headline number stops being measured. The cameras include "where the centre-field camera was" and "where the high-home camera was": from the solved camera position, the 3D scene lines up with what the broadcast showed. A link can open on a moment, for example `index.html#t=0.4&cam=batter&tab=checks`.

I tested the page in headless Chrome (software rendering), with a local copy of three.js, at 1400 px and 390 px wide, with no console errors. Not tested: the CDN load, or a real phone.

## Per component: measured, from video, modelled, unknowable

| Part | Measured (MLB) | Derived from video here, with error and how it was checked | Modelled | Cannot be known |
| --- | --- | --- | --- | --- |
| **Camera calibration** | Field geometry (rules); the pitch's 3D path | **Centre-field camera:** 417 ft from the plate, 29 ft up, 29 ft to the third-base side, a 3.6° wide view. Fitted to the measured pitch itself: 28 tracked ball positions reproject at 0.8 px rms (0.2 in). Position sd 0.2 to 1.5 ft. **High-home camera:** 163 ft behind the plate, 68 ft up; landmarks within 3 px, foul lines within 0.07 ft. Its pan, tilt and zoom solved for all 629 frames of the follow shot (zoom changes 20×) | | Lens distortion (not solved; it is the likely cause of the 9% short reading below) |
| **Timing** | Release to plate 0.482 s | Release at video frame 185.2 ± 0.2; contact 213.5 ± 0.5; catch 547.5 ± 1. The two clips are aligned to the frame by image matching | | Sub-frame contact time |
| **Pitch** | Everything | Only a check: the path agrees with the picture | | |
| **Pitcher** | Release point, extension 6.5 ft, arm angle 48.8° | 2D pose on all 262 frames. 3D: sideways and height from the centre-field ray (48 px per foot, so about ±1 to 2 in). Distance towards home is ±1 ft where a second view exists (from 0.42 s before release onwards), and only "standing on the rubber" before that. Arm angle from the pose: 46.5° against 48.8°. Hand two frames before release: 0.2 ft sideways and 0.8 ft below the measured release, 2.7 ft behind it (right for that instant) | Hand position in the 2 frames it is blurred out (pinned to MLB's release point) | Fingers, grip, wrist action; anything faster than 60 Hz; stride length to better than a foot |
| **Batter** | Bat speed 74.2 mph, attack angle 11°, tilt 46°, swing length 7.8 ft, intercept point | 3D pose, same quality split. Hips 2.9 ft off the plate's centre; stance 3.1 ft wide. Contact point relative to his body: 29.1 in sideways (Savant 29.2), 40.5 in towards the pitcher (Savant 37.5). Hands in depth: about 1 ft off (the bat's length says so) | | Stride length (left and right feet could not be told apart reliably at contact) |
| **Bat** | Its speed and angles at contact | Found in 73 of 90 frames around the swing: the stance, the load and the follow-through. Its lean out of the picture comes from its known length, with the direction assumed | The whole swing, frames 209 to 218: hidden behind the batter and blurred. Swept from last-seen to MLB's contact point to next-seen | The real bat path. From video, bat speed cannot be checked at all |
| **Batted ball** | Exit speed 100.7 mph, launch 35°, distance 366 ft (projected), direction (coarse) | Hang time 5.57 ± 0.02 s (MLB's on-air graphic says "6"). Ball visible in 3 frames before the catch. Catch 376 ± 13 ft out at −20.6° (feed: −21.5°), 8 ± 1 ft up | The path. From distance alone the model says 4.5 s and 84 ft high, and carries 386 ft even with no backspin, so it cannot be made to land at 366. Refitted to the video's hang time and catch: about 1,400 rpm of backspin, 20% more drag, 107 ft high | The spin, and the path between the bat and the glove (the camera follows the fielders, not the ball) |
| **Outfielders** | Who played where; on-air: Pages 121 ft at 29.2 ft/s | Pages and Hernández tracked from 0.96 s after contact to the catch, 105 and 108 positions. Ranges anchored on the park's published fence distances; ±3% (about ±11 ft at 370 ft), direction ±0.5°. Pages: 118 ft in a straight line, 126 ft along the track, fastest second 31.1 ft/s (MLB 29.2, so I read about 6% fast) | Their first 0.96 s (drawn as a ghost at the first seen spot) | Where they stood at the pitch; the jump |
| **Other fielders, runners** | Who they were | Infielders and runners appear for under 2 seconds in one wide view. Not tracked | Ghosts at typical spots | Their routes |
| **Multiple angles** | | Two views of the pitch (centre field and high home) triangulate with a 4 in median gap between rays. The two cameras sit almost on one line through the field, which gives depth but cannot tell a left limb from a right one; limb lengths settle that. The two replay angles of the catch were **not** calibrated: tight shots of a wall with no known geometry in frame | | A third viewpoint |
| **Appearance** | | Colours sampled (turf, dirt, track, wall, uniforms). In scratch only: a top-down picture of the infield made by projecting one frame onto the ground (9 px per foot), and a seamless 29° × 22° panorama of the left-centre wall and stands stitched from 100 frames | | See "Colours, shapes and splats" |

### Three things worth knowing

1. **The measured pitch calibrates the camera.** A centre-field camera is a long way off and nearly level, and by the 9th inning the chalk is scuffed. But MLB publishes the ball's 3D position at every instant, so 28 frames of the ball are 28 known 3D points in the air. Fitting the camera to them worked far better than field landmarks, and it showed that my first hand-picked plate location was 34 px wrong.
2. **The centre-field camera cannot see how far the pitcher strides.** It looks down about 4.8°, and the front of the mound slopes away at about the same angle, so "further forward" and "lower" look the same. This is a limit of the angle, not of the software. The high-home replay fixes it, but only for the half second it covers.
3. **Fixed cameras read distances short far from their landmarks.** The high-home camera, calibrated on the infield (out to 155 ft), put the outfield wall 9% too close, steadily across 87 frames (8.4% to 11.3%). I anchor every frame on the wall's base, set to MLB's published fence distances (328, 375 and 404 ft), so the fielder tracks lean on those three published numbers being right for today's Rogers Centre.

## Colours, shapes and splats (the stretch goal)

| | Result |
| --- | --- |
| **Achievable on this CPU** | Sampled colours: in the page, the turf, its mowing stripes, dirt, warning track and wall are the video's own colours. A ground "orthophoto" from one frame in under a second: the diamond comes out square and the mowing stripes parallel, which is also a check on the calibration. A wall-and-stands panorama from 100 frames in about 20 seconds, seamless, sharp enough to read the signs. A monocular depth model (Depth Anything V2 Small, 1 second a frame) that cuts the two fielders cleanly away from the wall |
| **How it looked** | The two flat pictures look like the real park, because they are its pixels. They are correct from near the camera's viewpoint and increasingly wrong as you move away (people smear along the ground; the stands are a flat backdrop). I looked at them in scratch and did not put them in the page, because they are MLB's pictures re-arranged |
| **Gaussian splats** | **Not from this footage, on any hardware.** A splat needs the same thing seen from many places. Both main cameras stand still and only turn and zoom, so each gives one viewpoint however many frames it has. The play has perhaps four viewpoints in all, hundreds of feet apart, at different zooms, mostly at different moments. That is far short of what splat training needs, and the players are moving |
| **What I would do instead, with a GPU** | (1) The park: drape mosaics like these on the calibrated ground, wall and a stands shape, once per park, from many plays. (2) The players: fit a parametric body model per player from the video (the "human mesh recovery" family) and texture it from the frames, or use cut-out sprites with depth relief. Minutes per play on one mid-range GPU; no model over about 3 GB. (3) A true splat of a park would need footage that moves through it (a drone, a walking camera), which broadcast clips do not contain |
| **To show any of it in a product** | Every one of these is made of MLB's pictures, and shows sponsors' signs and players' faces and numbers. It needs MLB's licence, and the players' association's for likenesses. The sampled colours and the geometry do not |

## The product question

### What this run used

| | Amount |
| --- | --- |
| Wall-clock | About 1 h 20 min, start to finish, one agent, no pauses for approval |
| Agent tokens | The agent had no meter and estimated about 140 tool calls; roughly 20 million tokens read in total, almost all of it the same context re-read from cache each step; about 600,000 tokens of new input (tool output, about 20 images); about 110,000 tokens written. Most of that went on writing the tools, not on the play. The coordinator's record for the run: about 435,000 tokens and 127 tool calls over 82 minutes |
| Sub-agents | None. This session's tools offered only separate cloud sessions, which could not share the scratch video, so splitting the work would have meant downloading it again in each. The owner's offer fits a pipeline: see below |
| Compute | 4 CPU cores, 15 GB memory, no GPU. Pose on 262 frames × 2 players: 22 min. People detection on 147 frames: 6 min. Second-view pose: 4 min. Camera tracking: 3 min. Bat search: 3 min. Everything else: seconds |
| Downloads | 202 MB from MLB and Savant in 10 requests. About 2.7 GB of open-source software and model weights (PyTorch, OpenCV, MediaPipe, YOLO11, Depth Anything). Just under the 3 GB check-in line in total |

### What a repeat would cost

| | Per deep dive |
| --- | --- |
| Compute, CPU only | About 45 min on 4 cores: 10 to 30 cents at cloud prices |
| Compute, with a GPU | 2 to 4 minutes: a few cents |
| Agent | 20 to 40 steps for the judgment calls below plus the write-up, perhaps 1 to 3 million tokens, mostly cached. At a top-tier model's price that is a few dollars; a cheaper model could run the mechanical steps. **Check current prices before quoting anyone** |
| Wall-clock | 30 to 60 minutes unattended |
| A person's check | 10 to 15 minutes looking at the overlays, until the pipeline has earned trust |

So the marginal cost is single-digit dollars. The real costs are building the pipeline properly (this prototype handles one camera layout in one park) and the licences.

### What a pipeline can automate, and what needs judgment

| Step | Automatable? |
| --- | --- |
| Fetch the feeds, find the play, build the clip addresses, download | Yes |
| Cut detection, aligning clips to each other | Yes |
| Tracking the pitched ball, fitting the centre-field camera to it | Yes; it is the most reliable step |
| Pose, people detection, bat search | Yes |
| Camera pan/tilt/zoom through a follow shot | Yes, with a failure flag (match counts) |
| **Deciding which shots are usable and what each one is** (live, replay, slow motion, which camera) | Judgment. A vision model did this here by looking at contact sheets |
| **Landmarks for a camera with no ball in flight** (the high-home view) | Judgment today: I picked second base, the mound and rough foul-line guesses by eye. Automatable later with a field-line detector per park |
| **Telling the fielders apart, and which track is whose** | Mostly automatic; needs a look when players cross or collide, as they did here |
| **Contact and catch frames** | Half automatic (the ball leaves the pitch's path; the ball meets the glove). I confirmed both by eye |
| **Catch height** | Judgment here (read off the player's own size). Automatable with pose |
| **Spotting a wrong answer** | Judgment. The stride, the first plate pick and the first wall detector were all confidently wrong until a check against something known caught them |
| Writing the story of the play | Agent |

**On agent freedom.** The useful shape is the one the owner described: let the agent run, with hard lines it must stop at. In this run the lines were never reached (10 requests against a limit of 150; no paid service; no GPU). Sub-agents would fit a pipeline well: cheap models for pose and tracking runs, a stronger one to judge shots and check results, each given the same rules.

## Risks for a paid product

| Risk | Why it matters | What would settle it |
| --- | --- | --- |
| **Using MLB's broadcast video as an input** | The clips are downloaded and analysed to produce numbers; nothing of the video is shown. MLB's terms allow personal, non-commercial use of its video, and a paid service built on analysing it is outside that, whatever a fair-use argument might say. This is a legal grey area, and I did not go past a prototype for that reason | A lawyer's view, or a licence. This is the main one |
| **Building the Savant clip address** | The earlier research already flagged it: it undoes MLB's scrambling. A paid product that depends on it is more exposed than a player that links to it. New here: World Series games have no `home` clip; the feeds are `away` and `network` | The same conversation |
| **Showing anything made from the pictures** | Textures, panoramas, cut-outs, avatars and splats are MLB's pictures re-arranged, with sponsors' marks and players' faces and numbers in them | MLB's licence; the players' association for likenesses |
| **Names and numbers** | Player names with statistics are facts and are widely used commercially. Posed figures labelled with names are closer to likeness than a box score is | A legal view; plain figures, as here, are the cautious choice |
| **Model licences** | **YOLO11 (Ultralytics) is AGPL-3.0**: commercial use needs their paid licence or publishing the service's source. MediaPipe, OpenCV and Depth Anything V2 **Small** are Apache-2.0 (the larger Depth Anything models are non-commercial). The SMPL body model that most player-mesh methods rest on needs a commercial licence. The original Gaussian-splatting code is research-only. These are stated from memory; check each before relying on it | Swap YOLO for an Apache-licensed detector and pose model (the RTMDet and RTMPose family) before anything ships |
| **Published numbers that are wrong** | The fielder tracks rest on the Stats API's fence distances, and wall heights are in no feed | A checked park table (the 3D replay report asks for the same) |
| **A confident wrong answer** | Pose models do not say "I can't see it". Every video number needs its error shown, as the page does | Keep the third treatment; keep the checks tab |

## Technical notes

### Files (`poc/deep-dive/`)

| File | Role |
| --- | --- |
| `index.html` | The built page |
| `page.src.html`, `build.mjs` | Its source and the build (`node poc/deep-dive/build.mjs`) |
| `data/scene.json` | Everything the page draws, filed under `measured`, `video` and `model` |
| `data/checks.json` | The checks table |
| `data/calib-cf.json`, `calib-hh.json`, `ptz-hh.json` | Camera calibrations and the per-frame pan/tilt/zoom |
| `data/poses3d.json`, `fielders.json` | 3D joints per frame with the method and error per joint; the outfielder tracks |
| `data/play-813024-81.json`, `savant-pitch.json` | The play from the live feed and its Savant row |
| `tools/fetch.py` | Identified fetch with a request log |
| Clip-address builder (not in this repository) | Builds a Savant clip's address, with the key read at run time from a git-ignored report. The owner's decision for that scheme is "B0, in a private repo", so it is kept out of this public repository |
| `tools/dd.py` | Frame access, the measured-pitch model, the camera model |
| `tools/calib_cf.py`, `calib_hh.py`, `track_ptz.py` | The two calibrations and the pan/tilt/zoom tracker |
| `tools/pose_cf.py`, `pose_over.py`, `bat_cf.py`, `detect_people.py` | Model runs (raw output stays in scratch) |
| `tools/lift3d.py`, `fielders.py`, `batted.py`, `analyze.py` | 3D lift, fielder tracks, the ball model, and the checks and scene |
| `tools/appearance.py` | The texture and panorama experiment (writes to scratch only) |

Everything under `data/` is numbers derived from MLB's feeds or from its broadcast video, and says which. The tools read the scratch folder; with the video deleted they would need the four clips fetched again.

### Footage used (all in scratch, now deleted)

| Clip | What is in it |
| --- | --- |
| Savant per-pitch clip, `network` feed (17 s, 720p, 59.94 fps) | Centre-field shot of the wind-up, pitch and swing; then the live high-home follow shot to the catch; a replay |
| Savant per-pitch clip, `away` feed (13 s) | The same pictures with a different graphic. Not a second angle |
| Highlight "Andy Pages' unbelievable catch" (29 s) | The same again, plus a second replay angle from the left-field corner |
| Highlight "Andy Pages covers 121 ft" (58 s) | The high-home camera's own view of the pitch and the whole follow shot in real time, with MLB's Statcast panels |

The home and away feeds of a national broadcast are one production, so "combine the home and away feeds" gives nothing here. What did give a second angle was the Statcast highlight's high-home replay.

### Methods

- **Ball tracking:** a pixel is "ball" if it is brighter than the same pixel 2 and 3 frames either side. Blobs are chained by smooth motion from the release. Centroids are good to about a pixel.
- **Centre-field camera:** a pinhole with seven numbers (position, pan, tilt, roll, focal length) plus a time offset, fitted by least squares to the 28 ball positions, the rubber, the plate and both foul lines. The camera does not move during the pitch (checked by matching frames: under half a pixel).
- **High-home camera:** fitted on one wide frame to second base, the mound, the rubber, the back of the infield dirt, and chalk pixels found automatically along both foul lines.
- **Pan, tilt and zoom:** the camera only turns and zooms, so a static point keeps one direction all shot. Each frame is matched (SIFT) to a keyframe with known pan, tilt and focal length, and its own three numbers are fitted so the matched directions land on the matched pixels. A new keyframe is taken when matches thin or the zoom has changed by a third. Chaining frame-to-frame homographies instead drifted badly (over 100 px at full zoom). The keyframe method tracked to a median fit of about 1 px over most of the shot; the panorama is the visual proof.
- **Pose:** YOLO11x-pose on a fixed region per player (several times faster on CPU than the whole frame, and twice the pixels per player), then MediaPipe's pose model on an upscaled crop for its relative depth.
- **3D lift:** where both views see a joint, the midpoint of the two rays (`tri`). Otherwise the centre-field ray, with the distance along it taken from MediaPipe's body model hung on the triangulated torso, the rubber or the ground (`mono`). Left and right are settled per limb group by which labelling gives limb lengths nearer the player's height. Tracks are median-filtered, then smoothed.
- **Fielders:** YOLO11x person boxes every third frame; feet to the ground through that frame's camera; scaled so the wall's base (found by colour beside the player) sits at the published fence distance; nearest-neighbour tracks in field coordinates.
- **Ball model:** the 3D replay's `flyBall` ported to Python (Nathan's drag and lift), air density 1.20 kg/m³ (roof closed, 68°F). Then a second fit with backspin and a drag scale free, through the video's catch point at the video's hang time.

### What went wrong on the way, and what caught it

| Wrong first answer | Caught by |
| --- | --- |
| Plate picked 34 px off in the centre-field frame | The ball-fitted camera disagreed; a later frame with the catcher out of the way showed the plate |
| Frame-to-frame camera chain drifting to nonsense zooms | Projecting it onto a real pan/tilt/zoom, and the wall failing to stay put |
| Wall detector locking onto the tops of the red letters | Fielders at the wall reading 50 ft nearer than "the wall" |
| Outfield ranges 9% short | The same comparison; fixed by the wall anchor |
| Pitcher's legs triangulating to impossible places | Limb lengths |
| Batter's stance 0.45 ft wide from the single view | A stance cannot be that; the two-view frames give 3.1 ft |
| Pose model's wrist at release, confidently placed on the hip | The measured release point's pixel |

### Not done

- The two replay angles of the catch are not calibrated, so the catch is not triangulated and the collision is not reconstructed.
- No fielder poses (only positions), and no runner or infielder tracks.
- The ball is not tracked in flight after contact: it leaves the centre-field frame within a few frames, and the follow camera frames the fielders.
- Lens distortion is not modelled.
- One play, one park, one camera layout. A regular-season game has different cameras, and a day game different contrast.
- Whether Savant's clips exist the same evening or only two days later is still untested (off-season).

## Requests made to outside services

All requests to MLB hosts carried `User-Agent: BaseballTheater (+https://baseball.theater/about)`. Nothing was refused except one clip that does not exist; nothing was retried or worked around. `fastball-clips.mlb.com` was not contacted.

| Host | Requests | What | Result |
| --- | --- | --- | --- |
| `statsapi.mlb.com` | 3 | Schedule for 31 Oct to 2 Nov 2025; live feed for game 813024; its content feed | 200, 200, 200 (2.1 MB) |
| `baseballsavant.mlb.com` | 2 | Game feed; search CSV for the game | 200, 200 (3.5 MB) |
| `sporty-clips.mlb.com` | 3 | The play's clip for feeds `home`, `away`, `network` | 400 (no such clip), 200, 200 (20.5 MB) |
| `mlb-cuts-diamond.mlb.com` | 2 | Two highlight clips, once each | 200, 200 (175.6 MB) |
| **MLB and Savant total** | **10** | | **202 MB** |
| `pypi.org` and `download.pytorch.org` | package installs | NumPy, OpenCV, SciPy, MediaPipe, PyTorch (CPU), Ultralytics, Transformers | about 2.2 GB |
| `github.com` (Ultralytics release assets) | 3 | YOLO11x, YOLO11x-pose, YOLO11x-seg weights | 358 MB |
| `storage.googleapis.com` | 1 | MediaPipe pose model | 31 MB |
| `huggingface.co` | a few (one model) | Depth Anything V2 Small | about 100 MB |
| Ubuntu package mirror | 1 install | `libegl1`, `libgles2` (MediaPipe needs them) | under 1 MB |

No host was blocked by the network policy. No paid service, account or credential was used.
