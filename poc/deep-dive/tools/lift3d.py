"""Lift the pitcher's and batter's 2D poses to 3D field coordinates (feet, Statcast axes).

Two methods, and each joint in each frame says which one produced it:
  tri   two views: the centre-field camera and the high-home replay of the same pitch, both calibrated
        and time-aligned; the joint is the midpoint of the two rays' closest approach, and the gap
        between the rays is its error estimate.
  mono  one view: the centre-field ray fixes the joint sideways and vertically (about 48 px per foot);
        its distance along the ray (towards home) comes from MediaPipe's monocular body model, hung on
        an anchor: the pitcher's pivot foot on the rubber, the batter's feet on the ground.
The centre-field camera looks down only ~4 degrees, almost parallel to the mound's slope, so on its own
it cannot say how far the pitcher has strode: that is why the second view matters.
Output: data/poses3d.json
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from scipy.signal import savgol_filter, medfilt

OFFSET = 2102                      # hl_statcast frame = sv_network frame + OFFSET (+ sub-frame, fitted below)
cf = json.load(open(S + "/pose_sv_network.json")); ov = json.load(open(S + "/pose_over.json"))
ccal = load_json("calib-cf.json"); CAM_CF = [ccal["params"][k] for k in ("cx", "cy", "cz", "pan", "tilt", "roll", "f")]
pz = load_json("ptz-hh.json")
MP2COCO = {0: 0, 5: 11, 6: 12, 7: 13, 8: 14, 9: 15, 10: 16, 11: 23, 12: 24, 13: 25, 14: 26, 15: 27, 16: 28}
SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]
HEIGHT = {"pitcher": 70 / 12, "batter": 72 / 12}


def cam_hh(frame):
    q = pz["frames"][str(int(frame))]
    return pz["camera"] + [q[0], q[1], pz["roll"], q[2]]


def ray(cam, uv):
    R, C, f, (u0, v0) = cam_matrix(cam)
    d = np.array([(uv[0] - u0) / f, (uv[1] - v0) / f, 1.0]) @ R
    return C, d / np.linalg.norm(d)


def closest(c1, d1, c2, d2):
    w = c1 - c2; a, b, c = d1 @ d1, d1 @ d2, d2 @ d2; d, e = d1 @ w, d2 @ w
    den = a * c - b * b
    s = (b * e - c * d) / den; t = (a * e - b * d) / den
    p1, p2 = c1 + s * d1, c2 + t * d2
    return (p1 + p2) / 2, float(np.linalg.norm(p1 - p2))


def ov_kp(who, svf, dt):
    """Overhead keypoints at sv_network time svf (linear interpolation), or None."""
    h = svf + OFFSET + dt; a = int(np.floor(h)); w = h - a
    A, B = ov.get(str(a), {}).get(who), ov.get(str(a + 1), {}).get(who)
    if A is None or B is None:
        return None, None
    return (1 - w) * np.array(A["kp"]) + w * np.array(B["kp"]), a


BONES = {"legs": [(11, 13, 0.245), (12, 14, 0.245), (13, 15, 0.246), (14, 16, 0.246), (11, 12, 0.16)], "arms": [(5, 7, 0.186), (6, 8, 0.186), (7, 9, 0.146), (8, 10, 0.146), (5, 6, 0.21)]}
GROUP = {"legs": range(11, 17), "arms": range(5, 11), "head": range(0, 5)}


def tri_frame(who, k, dt):
    """Triangulate one frame. The two cameras sit almost on one line through the field, so the gap
    between rays cannot tell a left limb from a right one; limb lengths can. Each limb group (arms,
    legs) is triangulated with the overhead labels as given and swapped, and the labelling whose bone
    lengths are closer to this player's proportions wins."""
    e = cf.get(str(k), {}).get(who)
    o, a = ov_kp(who, k, dt)
    if e is None or o is None:
        return None
    kc = np.array(e["kp"]); camo = cam_hh(a); H = HEIGHT[who]
    P = np.full((17, 3), np.nan); gap = np.full(17, np.nan)
    for name, idx in GROUP.items():
        best = None
        for swap in ((False, True) if name != "head" else (False,)):
            oo = o[SWAP] if swap else o
            Pg = np.full((17, 3), np.nan); gg = np.full(17, np.nan)
            for j in idx:
                if kc[j, 2] > 0.35 and oo[j, 2] > 0.3:
                    Pg[j], gg[j] = closest(*ray(CAM_CF, kc[j, :2]), *ray(camo, oo[j, :2]))
            if name == "head":
                sc = 0.0
            else:
                d = [abs(np.linalg.norm(Pg[i] - Pg[j]) - r * H) for i, j, r in BONES[name] if np.isfinite(Pg[i]).all() and np.isfinite(Pg[j]).all()]
                sc = np.mean(d) if d else 9.0
            if best is None or sc < best[0]:
                best = (sc, Pg, gg)
        for j in idx:
            P[j], gap[j] = best[1][j], best[2][j]
            if name != "head" and best[0] > 0.6:      # bones do not fit either way: do not trust this limb
                P[j] = np.nan; gap[j] = np.nan
    m = np.nanmedian(gap) if np.isfinite(gap).sum() >= 4 else 1e9
    return P, gap, m, False


# 1) sub-frame time alignment of the two views: the offset that makes the rays meet best
# the clips were aligned to the frame by image matching; only the sub-frame part is free; score = []
cands = np.arange(-0.5, 0.51, 0.25); score = []
for dt in cands:
    g = [tri_frame(w, k, dt)[2] for w in ("pitcher", "batter") for k in range(170, 235, 2) if tri_frame(w, k, dt)]
    score.append(np.median([x for x in g if x < 1e8]))
DT = float(cands[int(np.argmin(score))])
print("ray-gap (ft) by sub-frame offset:", dict(zip(cands.round(2).tolist(), np.round(score, 3).tolist())), "-> best", DT)

out = {"note": "3D joints (COCO 17 order) for pitcher and batter in feet, Statcast axes; derived from MLB's broadcast video.", "joints": ["nose", "l_eye", "r_eye", "l_ear", "r_ear", "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist", "r_wrist", "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle"], "fps": FPS, "releaseFrame": ccal["releaseFrame"], "subFrameOffset": DT, "people": {}}
for who in ("pitcher", "batter"):
    ks = sorted(int(k) for k in cf if who in cf[k])
    # scale of MediaPipe's body (metres) to this player, from image-plane limb lengths
    R, C, f, _ = cam_matrix(CAM_CF)
    ratios = []
    for k in ks[::3]:
        e = cf[str(k)][who]
        if "mp3d" not in e:
            continue
        kc = np.array(e["kp"]); mp3 = np.array(e["mp3d"])
        depth = np.linalg.norm(np.array([0, 60.5 if who == "pitcher" else 0, 3]) - C)
        for a, b in ((5, 11), (6, 12), (11, 13), (12, 14), (13, 15), (14, 16), (5, 6)):
            if kc[a, 2] > 0.5 and kc[b, 2] > 0.5:
                img_ft = np.linalg.norm(kc[a, :2] - kc[b, :2]) * depth / f
                mp_m = np.linalg.norm(mp3[MP2COCO[a], :2] - mp3[MP2COCO[b], :2])
                if mp_m > 0.15:
                    ratios.append(img_ft / mp_m)
    scale = float(np.median(ratios))
    frames_out = {}; tri_roots = {}
    raw = {}
    for k in ks:
        e = cf[str(k)][who]; kc = np.array(e["kp"])
        t = tri_frame(who, k, DT)
        P = np.full((17, 3), np.nan); src = ["none"] * 17; err = np.full(17, np.nan)
        if t and t[2] < 1.5:
            for j in range(17):
                if np.isfinite(t[1][j]) and t[1][j] < 2.0:
                    P[j] = t[0][j]; src[j] = "tri"; err[j] = max(0.15, t[1][j])
        raw[k] = (P, src, err, kc, e)
    # Root (hip-centre) distance along the centre-field ray for the mono lift. Where the torso was
    # triangulated, the root hangs on it; between such frames it is interpolated; outside the second
    # view's coverage it hangs on the anchor (rubber or ground).
    troot = {}
    for k in ks:
        P, src, err, kc, e = raw[k]
        if "mp3d" not in e:
            continue
        mp3 = np.array(e["mp3d"]) * scale
        c0, d0 = ray(CAM_CF, kc[[11, 12], :2].mean(0))
        ds = [float((P[j] - c0) @ d0) - mp3[MP2COCO[j], 2] for j in (5, 6, 11, 12) if np.isfinite(P[j]).all()]
        if len(ds) >= 2:
            troot[k] = float(np.median(ds))
    tk = np.array(sorted(troot)); tv = medfilt(np.array([troot[k] for k in tk]), 7) if len(tk) > 7 else np.array([troot[k] for k in tk])
    for k in ks:
        P, src, err, kc, e = raw[k]
        if "mp3d" not in e:
            continue
        mp3 = np.array(e["mp3d"]) * scale   # scale is feet per MediaPipe metre
        if len(tk) and tk[0] <= k <= tk[-1]:
            Droot = float(np.interp(k, tk, tv)); anchor = "tri"
        elif who == "pitcher":
            # pivot (right) ankle over the rubber: y = 60.3 ft
            ca, da = ray(CAM_CF, kc[16, :2]); s = (60.3 - ca[1]) / da[1]
            Droot = float(s - mp3[28, 2]); anchor = "rubber"
        else:
            ds = []
            for j, mj in ((15, 27), (16, 28)):
                ca, da = ray(CAM_CF, kc[j, :2]); s = (0.35 - ca[2]) / da[2]; ds.append(s - mp3[mj, 2])
            Droot = float(np.mean(ds)); anchor = "ground"
        for j in range(17):
            if src[j] == "none" and kc[j, 2] > 0.3 and j in MP2COCO:
                cj, dj = ray(CAM_CF, kc[j, :2])
                P[j] = cj + dj * (Droot + mp3[MP2COCO[j], 2]); src[j] = "mono:" + anchor
                err[j] = 1.0 if anchor != "tri" else 0.7
    # smooth each joint's track (5-frame quadratic) and write
    arr = np.stack([raw[k][0] for k in ks])
    for j in range(17):
        for c in range(3):
            v = arr[:, j, c]; ok = np.isfinite(v)
            if ok.sum() > 9:
                v2 = np.interp(np.arange(len(v)), np.flatnonzero(ok), v[ok])
                v2 = medfilt(v2, 5)
                arr[:, j, c] = np.where(ok, savgol_filter(v2, 9 if c == 1 else 5, 2), np.nan)
    for i, k in enumerate(ks):
        P, src, err, kc, e = raw[k]
        frames_out[k] = {"p": [[None if not np.isfinite(x) else round(float(x), 2) for x in row] for row in arr[i]], "src": src, "err": [None if not np.isfinite(x) else round(float(x), 2) for x in err]}
    out["people"][who] = {"mpScaleFtPerM": scale, "frames": frames_out}
    ntri = sum(s == "tri" for k in ks for s in raw[k][1]); nmono = sum(s.startswith("mono") for k in ks for s in raw[k][1])
    print(who, "frames", len(ks), "scale ft/m", round(scale, 2), "joints tri", ntri, "mono", nmono)
save_json("poses3d.json", out)
