"""Shared helpers for the deep-dive tools: scratch paths, frame access, field geometry (feet, Statcast axes)."""
import os, json
import numpy as np
import cv2

S = os.environ.get("DD_SCRATCH", "/tmp/claude-0/-home-user/c9f7cab8-aa85-5e71-88d9-4c73b573c418/scratchpad/deep-dive")
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
FPS = 60000 / 1001


def frames(name, a=0, b=None):
    """Yield (index, BGR frame) for frames a..b-1 of a clip in scratch."""
    cap = cv2.VideoCapture(os.path.join(S, "dl", name + ".mp4"))
    cap.set(cv2.CAP_PROP_POS_FRAMES, a)
    i = a
    while b is None or i < b:
        ok, f = cap.read()
        if not ok:
            break
        yield i, f
        i += 1
    cap.release()


def load(name, a, b):
    return {i: f for i, f in frames(name, a, b)}


def save_json(name, obj):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w") as f:
        json.dump(obj, f, indent=1)


def load_json(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)


def homography_to(ref_gray, gray, mask=None, sift=None):
    """Homography taking pixels of `gray` to `ref_gray` (same PTZ camera, so it is exact for the static scene)."""
    sift = sift or cv2.SIFT_create(4000)
    k1, d1 = sift.detectAndCompute(ref_gray, mask)
    k2, d2 = sift.detectAndCompute(gray, mask)
    if d1 is None or d2 is None:
        return None, 0
    m = cv2.BFMatcher().knnMatch(d2, d1, k=2)
    good = [a for a, b in m if a.distance < 0.75 * b.distance]
    if len(good) < 12:
        return None, len(good)
    src = np.float32([k2[g.queryIdx].pt for g in good])
    dst = np.float32([k1[g.trainIdx].pt for g in good])
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, 2.0)
    return H, int(inl.sum()) if inl is not None else 0


# ---- measured pitch (Stats API constant-acceleration fit, defined at y = 50 ft) ----
def pitch_model():
    p = load_json("play-813024-81.json")
    e = [e for e in p["playEvents"] if e.get("isPitch")][-1]
    c = e["pitchData"]["coordinates"]
    p0 = np.array([c["x0"], c["y0"], c["z0"]]); v0 = np.array([c["vX0"], c["vY0"], c["vZ0"]]); a = np.array([c["aX"], c["aY"], c["aZ"]])
    ext = e["pitchData"]["extension"]

    def pos(t):
        t = np.asarray(t, float)[..., None]
        return p0 + v0 * t + 0.5 * a * t * t

    def t_at_y(y):
        # solve p0y + v t + a t^2/2 = y (the root nearest zero going forward/back in time)
        A, B, C = 0.5 * a[1], v0[1], p0[1] - y
        d = np.sqrt(B * B - 4 * A * C)
        return (-B - d) / (2 * A)
    return pos, t_at_y, 60.5 - ext, e


# ---- pinhole camera: world feet (Statcast axes) -> pixels ----
def cam_matrix(params, w=1280, h=720):
    """params: cx, cy, cz, pan, tilt, roll (rad), f (px). Pan 0 looks along -y (from centre field to home)."""
    cx, cy, cz, pan, tilt, roll, f = params
    # camera forward vector
    fw = np.array([np.sin(pan) * np.cos(tilt), -np.cos(pan) * np.cos(tilt), -np.sin(tilt)])
    up0 = np.array([0, 0, 1.0])
    right = np.cross(fw, up0); right /= np.linalg.norm(right)
    down = np.cross(fw, right)
    cr, sr = np.cos(roll), np.sin(roll)
    r2 = cr * right + sr * down; d2 = -sr * right + cr * down
    R = np.stack([r2, d2, fw])
    return R, np.array([cx, cy, cz]), f, (w / 2, h / 2)


def project(params, P):
    R, C, f, (u0, v0) = cam_matrix(params)
    q = (np.asarray(P, float) - C) @ R.T
    return np.stack([u0 + f * q[..., 0] / q[..., 2], v0 + f * q[..., 1] / q[..., 2]], -1)


def ray_to_plane(params, uv, z=0.0):
    """Back-project pixels to the horizontal plane at height z (feet)."""
    R, C, f, (u0, v0) = cam_matrix(params)
    uv = np.asarray(uv, float)
    d = np.stack([(uv[..., 0] - u0) / f, (uv[..., 1] - v0) / f, np.ones(uv.shape[:-1])], -1) @ R
    s = (z - C[2]) / d[..., 2]
    return C + d * s[..., None]
