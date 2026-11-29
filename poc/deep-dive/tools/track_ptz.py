"""Pan/tilt/zoom of the high-home camera for every frame of the follow shot.

The camera only rotates and zooms, so a static scene point keeps one world ray for the whole shot.
Each frame is matched (SIFT) against a keyframe whose pan/tilt/zoom is already known; the matched
keyframe pixels give world rays, and this frame's pan, tilt and focal length are fitted so those rays
land on the matched pixels. A new keyframe is taken when the view has zoomed or panned far enough that
matching thins out, so a frame late in the shot is a dozen or so hops from the calibrated wide frame,
not hundreds of frame-to-frame steps.
Output: data/ptz-hh.json. Usage: track_ptz.py <clip> <ref> <last>
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from scipy.optimize import least_squares

clip, REF, LAST = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cal = load_json("calib-hh.json"); P0 = [cal["params"][k] for k in ("cx", "cy", "cz", "pan", "tilt", "roll", "f")]
C = np.array(P0[:3]); ROLL = P0[5]
mask = np.full((720, 1280), 255, np.uint8)
mask[25:95, 1065:1235] = 0; mask[300:690, 20:285] = 0; mask[300:690, 990:1260] = 0   # logo and Statcast panels
sift = cv2.SIFT_create(4000); bf = cv2.BFMatcher()


def full(q):
    return list(C) + [q[0], q[1], ROLL, q[2]]


def rays(q, px):
    R, _, f, (u0, v0) = cam_matrix(full(q))
    d = np.c_[(px[:, 0] - u0) / f, (px[:, 1] - v0) / f, np.ones(len(px))] @ R
    return d / np.linalg.norm(d, axis=1)[:, None]


def fit(key, kd, q0):
    kq, kk, kdesc = key
    m = bf.knnMatch(kd[1], kdesc, k=2)
    good = [a for a, b in m if a.distance < 0.75 * b.distance]
    if len(good) < 10:
        return None
    src = np.float32([kd[0][x.queryIdx].pt for x in good]); dst = np.float32([kk[x.trainIdx].pt for x in good])
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, 2.0)
    if H is None or inl.sum() < 10:
        return None
    inl = inl.ravel() > 0
    d = rays(kq, dst[inl].astype(np.float64)); px = src[inl].astype(np.float64)
    s = least_squares(lambda q: (project(full(q), C + 1000 * d) - px).ravel(), q0, loss="soft_l1", f_scale=1.5, x_scale=[0.01, 0.01, 500])
    r = np.sqrt((s.fun.reshape(-1, 2) ** 2).sum(1))
    return s.x, int(inl.sum()), float(np.median(r))


out = {}; q = np.array([P0[3], P0[4], P0[6]]); key = None; hops = 0; prevframe = None
for i, f in frames(clip, REF, LAST + 1):
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    k, d = sift.detectAndCompute(g, mask)
    if key is None:
        key = (q.copy(), k, d); out[i] = [*map(float, q), 0, 0.0, 0]; prevframe = (q.copy(), k, d); continue
    r = fit(key, (k, d), q)
    # re-key when matches to the keyframe thin out or the zoom has changed by a third
    if r is None or r[1] < 120 or abs(np.log(r[0][2] / key[0][2])) > 0.3:
        key = prevframe; hops += 1
        r2 = fit(key, (k, d), q)
        r = r2 or r
    if r is None:
        print("lost at", i); break
    q = r[0]
    out[i] = [*map(float, q), r[1], r[2], hops]
    prevframe = (q.copy(), k, d)
    if i % 60 == 0:
        print(i, np.round(q, 4), "inl", r[1], "med px", round(r[2], 2), "hops", hops, flush=True)
save_json("ptz-hh.json", {"note": "Per-frame [pan, tilt (rad), focal (px), inlier matches, median fit px, keyframe hops] of the high-home camera; derived from MLB's broadcast video.", "clip": clip, "camera": P0[:3], "roll": ROLL, "frames": out})
