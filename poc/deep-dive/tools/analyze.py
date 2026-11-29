"""Pull everything together: timing, checks of video-derived values against MLB's measurements, the
modelled batted ball, and the scene file the page draws (data/scene.json).

Every value in the scene is filed under one of three headings and never mixed:
  measured  from MLB's feeds (Stats API, Savant) or MLB's own on-air Statcast graphic
  video     estimated here from MLB's broadcast video, each with an error estimate
  model     BT's physics or a typical value
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from batted import fly, fit_backspin, MPH

pos, t_at_y, y_rel, ev = pitch_model()
sv = load_json("savant-pitch.json"); play = load_json("play-813024-81.json")
ccal = load_json("calib-cf.json"); hcal = load_json("calib-hh.json"); P3 = load_json("poses3d.json"); FL = load_json("fielders.json")
CAM_CF = [ccal["params"][k] for k in ("cx", "cy", "cz", "pan", "tilt", "roll", "f")]
REL_F = ccal["releaseFrame"]; t_rel = float(t_at_y(y_rel))
T = lambda frame: (frame - REL_F) / FPS                    # seconds after release for a Savant-clip frame
checks = []


def check(part, what, measured, video, unit, note):
    checks.append({"part": part, "what": what, "measured": measured, "video": video, "unit": unit, "note": note})


# ---------- timing ----------
CONTACT_F, CONTACT_F_SD = 213.5, 0.5                       # last frame on the pitch's path is 213, first off it is 214
CATCH_F, CATCH_F_SD = 547.5, 1.0                           # ball visible above the glove at 544 and 546, in it at 548
t_contact = T(CONTACT_F); t_catch = T(CATCH_F); hang = t_catch - t_contact
t_plate = float(t_at_y(17 / 12)) - t_rel
check("timing", "release to front of plate", round(t_plate, 3), round(T(ccal["plateFrontFrame"]), 3), "s", "The camera fit lets the release time float; the 28 tracked ball positions then fix it to about a fifth of a frame.")
check("timing", "release frame (ball leaves the hand)", round(REL_F, 1), 185, "frame", "Seen by eye: the ball is clear of the hand in frame 185 and at the measured release point's pixel.")

# ---------- pitch (measured) ----------
ts = np.linspace(0, t_contact, 40)
pitch = [[round(float(t), 4)] + [round(float(v), 3) for v in pos(t_rel + t)] for t in ts]
contact_pt = pos(t_rel + t_contact)
bt = np.array(ccal["ballTrack"])
check("pitch", "ball position on screen, 28 frames", 0.0, round(ccal["ballReprojRmsPx"], 2), "px rms", f"The measured path drawn through the calibrated camera lands on the tracked ball within {ccal['ballReprojRmsPx']:.1f} px ({ccal['ballReprojRmsPx'] / ccal['pxPerFtAtPlate'] * 12:.2f} in at the plate). The camera was fitted to this same track, so it shows the two agree, not an independent accuracy.")

# ---------- pitcher ----------
pose2d = json.load(open(S + "/pose_sv_network.json"))
kp = np.array(pose2d["183"]["pitcher"]["kp"]); rel_px = project(CAM_CF, pos(t_rel))
sh = kp[6, :2]; v = rel_px - sh
arm_video = float(np.degrees(np.arctan2(-v[1], abs(v[0]))))
check("pitcher", "arm angle at release", float(sv["arm_angle"]), round(arm_video, 1), "deg", "Video: throwing shoulder (pose keypoint) to the ball at release, in the centre-field view, which looks almost straight down the arm's plane. Savant uses an estimated shoulder, not a tracked one.")
pr = P3["people"]["pitcher"]["frames"]


def J(who, k, j):
    p = P3["people"][who]["frames"][str(k)]["p"][j]
    return np.array(p, float) if p[0] is not None else np.full(3, np.nan)


wr = J("pitcher", 183, 10)
check("pitcher", "throwing hand near release (2 frames before)", [round(float(x), 2) for x in pos(t_rel)], [round(float(x), 2) for x in wr], "ft (x, y, z)", "Two frames (33 ms) before release the hand is 0.2 ft sideways, 0.8 ft lower and 2.7 ft behind the release point, which is right for a hand moving about 2 ft a frame. In the last two frames the wrist is lost to motion blur in both views, so the release itself is pinned to MLB's measured point.")
sh3 = J("pitcher", 185, 6)
check("pitcher", "release distance in front of the throwing shoulder", None, round(float(sh3[1] - pos(t_rel)[1]), 2), "ft", "Triangulated shoulder against the measured release point: a plausible arm's reach, which is the only check on the shoulder's depth.")

# ---------- batter ----------
def medj(who, j, k0, k1):
    """Median of a joint over frames where both views saw it (triangulated)."""
    fr = P3["people"][who]["frames"]
    v = [fr[str(k)]["p"][j] for k in range(k0, k1) if fr[str(k)]["src"][j] == "tri"]
    return np.median(np.array(v, float), 0) if v else np.full(3, np.nan)


la, ra = medj("batter", 15, 160, 176), medj("batter", 16, 160, 176)
la2, ra2 = medj("batter", 15, 206, 215), medj("batter", 16, 206, 215)
hip_c = (J("batter", 213, 11) + J("batter", 213, 12)) / 2
stance = {"frontFoot": la.round(2).tolist(), "backFoot": ra.round(2).tolist(), "width": round(float(np.linalg.norm(la[:2] - ra[:2])), 2), "hipsAtContact": hip_c.round(2).tolist(), "hipsFromPlateCentreFt": round(float(-hip_c[0]), 2)}
ix, iy = float(sv["intercept_ball_minus_batter_pos_x_inches"]), float(sv["intercept_ball_minus_batter_pos_y_inches"])
check("batter", "contact point, sideways from the batter's body", round(ix, 1), round(float(contact_pt[0] - hip_c[0]) * 12, 1), "in", "Video: measured ball position at the contact frame minus the triangulated hip centre. Savant's reference point on the body is its own estimate of his centre of mass.")
check("batter", "contact point, towards the pitcher from the batter's body", round(iy, 1), round(float(contact_pt[1] - hip_c[1]) * 12, 1), "in", "The same, along the pitch's direction. This axis depends on the contact frame (half a frame is about 10 in of ball travel) and on hip depth.")
lw, rw = J("batter", 213, 9), J("batter", 213, 10); hands = np.nanmean([lw, rw], 0)
hands_to_ball = float(np.linalg.norm(contact_pt - hands))
check("batter", "hands to the contact point", "about 2.0 (a 33.5 in bat's sweet spot from the top hand)", round(hands_to_ball, 2), "ft", "A consistency check on the hands' 3D position: the bat fixes this distance. The excess is the hands' depth error.")
# hand speed through the zone
hs = []
for k in range(207, 214):
    a = np.nanmean([J("batter", k, 9), J("batter", k, 10)], 0); b = np.nanmean([J("batter", k + 1, 9), J("batter", k + 1, 10)], 0)
    d = b - a; hs.append(float(np.hypot(d[0], d[2]) * FPS / MPH))          # sideways + vertical only: depth is too noisy to differentiate
bat = json.load(open(S + "/bat_cf.json"))
seen = sorted(int(k) for k in bat); gap = [k for k in range(205, 222) if str(k) not in bat]

# ---------- batted ball (model) and its checks ----------
hd = ev["hitData"]; cx, cy = hd["coordinates"]["coordX"], hd["coordinates"]["coordY"]
spray = float(np.degrees(np.arctan2(2.5 * (cx - 125), 2.5 * (199 - cy)))); field_r = float(2.5 * np.hypot(cx - 125, 199 - cy))
RHO = 1.20                                                 # roof closed, 68 F, 270 ft
spin = fit_backspin(contact_pt, hd["launchSpeed"], hd["launchAngle"], spray, hd["totalDistance"], RHO)
arc = fly(contact_pt, hd["launchSpeed"], hd["launchAngle"], spray, spin, RHO)
fk = np.array(FL["tracks"]["cf"]["frame"]); fx = np.array(FL["tracks"]["cf"]["x"]); fy = np.array(FL["tracks"]["cf"]["y"])
catch_xy = np.array([np.interp(CATCH_F, fk, fx), np.interp(CATCH_F, fk, fy)]); CATCH_Z, CATCH_Z_SD = 8.0, 1.0
catch_r = float(np.hypot(*catch_xy)); catch_az = float(np.degrees(np.arctan2(catch_xy[0], catch_xy[1])))
rr = np.hypot(arc[:, 1], arc[:, 2]); i_c = int(np.argmin(np.abs(rr - catch_r) + (arc[:, 0] < 2) * 1e6))
model_t_at_catch, model_z_at_catch = float(arc[i_c, 0]), float(arc[i_c, 3])
check("batted ball", "where it was caught: distance from the plate", f"{hd['totalDistance']} projected to the ground; {field_r:.0f} from the feed's fielded point", round(catch_r, 0), "ft", "Video: the fielder's feet at the catch frame, ranges anchored on the published fence distances (+/- 3%). MLB's 366 is where the ball would have come down, a few feet beyond a catch made 8 ft up.")
check("batted ball", "where it was caught: direction", round(spray, 1), round(catch_az, 1), "deg from centre", "Negative is the left-field side. The feed's fielded point is on a coarse drawing (2.5 ft a unit).")
check("batted ball", "height of the catch", None, CATCH_Z, "ft", "Glove height from the player's own size in the frame; +/- 1 ft. Not published anywhere.")
# a second model fitted to the video too: through the catch point at the catch time
best = None
for s in np.arange(500, 5001, 100):
    for cdk in np.arange(0.9, 1.61, 0.05):
        a2 = fly(contact_pt, hd["launchSpeed"], hd["launchAngle"], spray, s, RHO * cdk)
        z = np.interp(hang, a2[:, 0], a2[:, 3]); r = np.interp(hang, a2[:, 0], np.hypot(a2[:, 1], a2[:, 2]))
        e = ((z - CATCH_Z) / CATCH_Z_SD) ** 2 + ((r - catch_r) / 8) ** 2
        if best is None or e < best[0]:
            best = (e, s, cdk, a2, z, r)
arc2 = best[3]
check("batted ball", "time in the air to the catch", "6 (MLB's on-air Statcast graphic, whole seconds)", round(hang, 2), "s", f"Video: contact frame to the frame the ball enters the glove, +/- {np.hypot(CONTACT_F_SD, CATCH_F_SD) / FPS:.2f} s. BT's model, fitted only to the 366 ft distance, comes down after {arc[-1, 0]:.2f} s: even with no backspin at all it carries {np.hypot(arc[-1, 1], arc[-1, 2]):.0f} ft, past MLB's 366, so distance alone cannot pin this ball. Refitted to the video (hang time and catch point) it needs about {best[1]} rpm of backspin and {round((best[2] - 1) * 100)}% more drag than the standard ball.")

# ---------- fielders ----------
fielders = {}
for who, name, pid in (("cf", "Andy Pages", 681624), ("lf", "Enrique Hernández", 571771)):
    t = FL["tracks"][who]; f = np.array(t["frame"], float); x = np.array(t["x"]); y = np.array(t["y"])
    from scipy.signal import savgol_filter
    xs, ys = savgol_filter(x, 11, 2), savgol_filter(y, 11, 2)
    keep = f <= CATCH_F + 3
    seg = np.hypot(np.diff(xs[keep]), np.diff(ys[keep])); dt = np.diff(f[keep]) / FPS
    spd = seg / dt
    # speed over one-second windows, like Statcast's sprint speed
    win = [float(np.hypot(xs[j] - xs[i], ys[j] - ys[i]) / ((f[j] - f[i]) / FPS)) for i in range(len(f)) for j in range(i + 1, len(f)) if keep[j] and abs((f[j] - f[i]) / FPS - 1.0) < 0.03]
    fielders[who] = {"name": name, "id": pid, "t": [round(float(T(v)), 3) for v in f], "x": xs.round(1).tolist(), "y": ys.round(1).tolist(), "errFt": [round(float(0.03 * np.hypot(a, b) + 2), 1) for a, b in zip(xs, ys)], "pathFt": float(seg.sum()), "firstSeenAfterContact": float((f[0] - CONTACT_F) / FPS), "topSpeed1s": max(win) if win else None, "start": [float(xs[0]), float(ys[0])]}
pg = fielders["cf"]
i_c2 = int(np.argmin(np.abs(np.array(pg["t"]) - t_catch))); straight = float(np.hypot(pg["x"][i_c2] - pg["x"][0], pg["y"][i_c2] - pg["y"][0])); pg["straightFt"] = straight
check("fielder", "Pages: ground covered", 121, f"{straight:.0f} in a straight line ({pg['pathFt']:.0f} along the track) + the first {pg['firstSeenAfterContact']:.1f} s unseen", "ft", f"The follow camera first shows him {pg['firstSeenAfterContact']:.2f} s after contact, so his first steps are not on video. MLB's 121 ft is from its on-air Statcast graphic.")
check("fielder", "Pages: top speed over one second", 29.2, round(pg["topSpeed1s"], 1), "ft/s", "MLB's figure is its sprint speed from the same graphic. Video: the fastest one-second stretch of the track.")

# ---------- colours sampled from frames (numbers only) ----------
def med(clip, frame, x, y, r=6):
    f = load(clip, frame, frame + 1)[frame][y - r:y + r, x - r:x + r].reshape(-1, 3)
    b, g, rr = np.median(f, 0); return "#%02x%02x%02x" % (int(rr), int(g), int(b))


colours = {"turf": med("sv_network", 120, 200, 530), "turfDarkStripe": med("hl_statcast", 2262, 620, 250), "turfLightStripe": med("hl_statcast", 2262, 420, 250), "dirt": med("sv_network", 120, 500, 650), "warningTrack": med("sv_network", 590, 250, 690), "outfieldWall": med("sv_network", 590, 140, 120), "wallSignRed": med("sv_network", 560, 250, 300), "backstopWall": med("sv_network", 120, 720, 250), "dodgersRoadGrey": med("sv_network", 120, 392, 420, 4), "dodgersCap": med("sv_network", 120, 404, 293, 3), "blueJaysHomeWhite": med("sv_network", 120, 765, 215, 4)}

# ---------- skeletons for the page ----------
def people(who):
    fr = P3["people"][who]["frames"]; ks = sorted(int(k) for k in fr)
    arr = np.array([[[np.nan if v is None else v for v in p] for p in fr[str(k)]["p"]] for k in ks], float)
    conf = np.array([[0.0 if s == "none" else (0.9 if s == "tri" else (0.6 if s == "mono:tri" else 0.45)) for s in fr[str(k)]["src"]] for k in ks])
    for j in range(17):
        for c in range(3):
            v = arr[:, j, c]; ok = np.isfinite(v)
            if ok.sum() > 2:
                arr[:, j, c] = np.interp(np.arange(len(v)), np.flatnonzero(ok), v[ok])
        conf[~np.isfinite(np.array([[fr[str(k)]["p"][j][0] if fr[str(k)]["p"][j][0] is not None else np.nan for k in ks]], float)[0]), j] = 0.2
    for j in range(1, 5):                                   # eyes and ears are not lifted: the head is drawn at the nose
        arr[:, j] = arr[:, 0]
    arr = np.where(np.isfinite(arr), arr, np.nanmean(arr[:, [11, 12]], 1, keepdims=True))
    return {"t": [round(float(T(k)), 4) for k in ks], "frame": ks, "joints": np.round(arr, 2).tolist(), "conf": np.round(conf, 2).tolist()}


# bat: seen in the stance and after the swing; its out-of-plane lean comes from its known length
bat3d = []
R, Cc, f, _ = cam_matrix(CAM_CF)
for k in seen:
    b = bat[str(k)]
    if b["thin"] > 0.2 or b["conf"] < 0.15 or str(k) not in P3["people"]["batter"]["frames"]:
        continue
    h = np.nanmean([J("batter", k, 9), J("batter", k, 10)], 0)
    if not np.isfinite(h).all():
        continue
    depth = np.linalg.norm(h - Cc); kn, tp = np.array(b["knob"]), np.array(b["tip"])
    d_img = (tp - kn) * depth / f                           # feet: image right (= -x) and image down (= -z)
    vis = float(np.hypot(*d_img)); L = 2.4                  # top hand to the tip of a 33.5 in bat
    dep = np.sqrt(max(0.0, L * L - vis * vis))
    tip = h + np.array([-d_img[0], -dep if k < 209 else dep, -d_img[1]])     # stance: barrel leans back towards the catcher (assumed)
    bat3d.append({"t": round(float(T(k)), 4), "frame": k, "hands": h.round(2).tolist(), "tip": tip.round(2).tolist(), "conf": 0.5 if k < 209 else 0.3})

scene = {
    "meta": {"gamePk": 813024, "game": "2025 World Series, Game 7: Dodgers at Blue Jays, Rogers Centre, 1 November 2025", "play": play["result"]["description"], "inning": "Bottom 9th, two out, bases loaded, 4-4", "pitcher": "Yoshinobu Yamamoto", "batter": "Ernie Clement", "fielder": "Andy Pages", "playId": ev["playId"], "fps": FPS, "videoNote": "Values under 'video' are derived from MLB's broadcast video. No video, frame or still is stored here."},
    "time": {"contact": round(t_contact, 4), "catch": round(t_catch, 4), "hang": round(hang, 3), "hangSd": round(float(np.hypot(CONTACT_F_SD, CATCH_F_SD) / FPS), 3), "releaseFrame": REL_F},
    "measured": {"pitch": pitch, "release": [float(v) for v in pos(t_rel)], "pitchType": ev["details"]["type"]["description"], "startSpeed": ev["pitchData"]["startSpeed"], "spinRate": ev["pitchData"]["breaks"]["spinRate"], "extension": ev["pitchData"]["extension"], "plate": [ev["pitchData"]["coordinates"]["pX"], ev["pitchData"]["coordinates"]["pZ"]], "zone": [ev["pitchData"]["strikeZoneTop"], ev["pitchData"]["strikeZoneBottom"]], "contactPoint": [float(v) for v in contact_pt],
                 "launch": {"speed": hd["launchSpeed"], "angle": hd["launchAngle"], "spray": spray}, "distance": hd["totalDistance"], "fieldedPoint": [field_r * np.sin(np.radians(spray)), field_r * np.cos(np.radians(spray))],
                 "savant": {k: float(sv[k]) for k in ("bat_speed", "swing_length", "attack_angle", "attack_direction", "swing_path_tilt", "arm_angle", "spin_axis", "intercept_ball_minus_batter_pos_x_inches", "intercept_ball_minus_batter_pos_y_inches")},
                 "statcastGraphic": {"hitDistance": 366, "hangTimeWholeSeconds": 6, "sprintSpeedFtPerS": 29.2, "distanceNeededFt": 121, "source": "MLB's on-air Statcast graphic in the highlight 'Andy Pages covers 121 ft. to send Game 7 to extras'"},
                 "fence": FL["fenceUsed"], "defence": {"lf": "Enrique Hernández", "cf": "Andy Pages", "rf": "Teoscar Hernández"}},
    "video": {"cameras": [{"name": "Centre-field camera", "pos": CAM_CF[:3], "sd": ccal["sd"][:3]}, {"name": "High-home camera", "pos": [hcal["params"][k] for k in ("cx", "cy", "cz")], "sd": hcal["sd"][:3]}],
              "pitcher": people("pitcher"), "batter": people("batter"), "bat": bat3d, "batUnseenFrames": gap, "stance": stance, "handSpeedMph": [round(v, 1) for v in hs],
              "fielders": fielders, "catch": {"t": round(t_catch, 4), "pos": [float(catch_xy[0]), float(catch_xy[1]), CATCH_Z], "errFt": [round(0.03 * catch_r + 2, 1), CATCH_Z_SD]}, "armAngle": arm_video, "colours": colours,
              "wallAnchorScale": 1.094},
    "model": {"batted": [[round(float(a), 3) for a in row] for row in list(arc[::25]) + [arc[-1]]], "distanceOnlyLandsFt": round(float(np.hypot(arc[-1, 1], arc[-1, 2])), 0), "backspinRpm": round(float(spin)), "rho": RHO, "battedThroughCatch": [[round(float(a), 3) for a in row] for row in arc2[::25]], "throughCatchSpin": int(best[1]), "throughCatchDragScale": best[2], "throughCatchMiss": [round(float(best[4] - CATCH_Z), 1), round(float(best[5] - catch_r), 1)]},
    "checks": checks,
}
save_json("scene.json", scene)
save_json("checks.json", checks)
for c in checks:
    print(f"- [{c['part']}] {c['what']}: measured {c['measured']} | video {c['video']} {c['unit']}")
print("stance", stance); print("hand speed mph (x,z only) frames 207-213:", [round(v) for v in hs]); print("bat unseen frames", gap)
print("model: backspin", round(float(spin)), "hang to ground", round(float(arc[-1, 0]), 2), "apex", round(float(arc[:, 3].max()), 1), "| at catch range t", round(model_t_at_catch, 2), "z", round(model_z_at_catch, 1))
print("model through catch: spin", best[1], "drag x", best[2], "miss z,r", scene["model"]["throughCatchMiss"]); print("colours", colours)
print("fielders", {k: (round(v["pathFt"]), round(v["firstSeenAfterContact"], 2), round(v["topSpeed1s"], 1), [round(a) for a in v["start"]]) for k, v in fielders.items()})
