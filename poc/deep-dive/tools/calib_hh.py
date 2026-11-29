"""Calibrate the high-home camera on one wide frame that shows the whole infield.

Known geometry used: both foul lines (chalk pixels found automatically along a rough guess), second base
(127.28 ft), the mound centre (59 ft), the rubber (60.5 ft) and the back of the infield dirt (95 ft from
the rubber). Output: data/calib-hh.json with the camera's position, which never changes during the shot.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from scipy.optimize import least_squares

CLIP, FRAME = "hl_statcast", 2262
img = load(CLIP, FRAME, FRAME + 1)[FRAME]
g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(float)


def chalk(p, q, n=14, half=7):
    """Brightest pixel across the line p->q at n stations: sub-pixel centre of the chalk."""
    out = []
    for s in np.linspace(0, 1, n):
        x = p[0] + s * (q[0] - p[0]); y = p[1] + s * (q[1] - p[1])
        col = g[int(y) - half:int(y) + half + 1, int(round(x))]
        if col.max() - np.median(col) < 25:
            continue
        w = np.clip(col - (col.max() - 15), 0, None)
        out.append((x, int(y) - half + float((w * np.arange(len(col))).sum() / w.sum())))
    return np.array(out)


l1 = chalk((720, 582), (1000, 475))   # first-base line (right of frame), before the runner's lane starts
l3 = chalk((520, 582), (60, 396))     # third-base line
pts = [((638, 158), (0, 127.28, 0), 3), ((632, 339), (0, 59, 0.4), 5), ((632, 333), (0, 60.5, 0.83), 5), ((640, 107), (0, 155.5, 0), 6)]


def resid(p):
    r = [(project(p, np.array(P)) - np.array(uv)) / s for uv, P, s in pts]
    for line, sgn in ((l1, 1), (l3, -1)):
        gp = ray_to_plane(p, line)
        r.append((gp[:, 0] - sgn * gp[:, 1]) / np.sqrt(2) / 0.25)
        r.append(np.minimum(0, gp[:, 1]) * 10)   # stay in front of the plate
    return np.concatenate([np.ravel(x) for x in r])


best = None
for cz in (60, 90, 130):
    for cy in (-120, -200, -300):
        x0 = [0, cy, cz, np.pi, np.arctan2(cz, -cy + 60), 0, 1500]
        try:
            s = least_squares(resid, x0, x_scale=[5, 20, 10, 0.02, 0.02, 0.01, 300])
        except Exception:
            continue
        if best is None or s.cost < best.cost:
            best = s
p = best.x
print("camera", np.round(p, 3), "cost", round(best.cost, 3), "n line pts", len(l1), len(l3))
for uv, P, s in pts:
    print(" landmark", P, "err px", np.round(project(p, np.array(P)) - np.array(uv), 1))
for line, sgn, nm in ((l1, 1, "1B"), (l3, -1, "3B")):
    gp = ray_to_plane(p, line)
    print(" ", nm, "line: rms ft off", round(float(np.sqrt((((gp[:, 0] - sgn * gp[:, 1]) / np.sqrt(2)) ** 2).mean())), 2), "range ft", round(float(np.hypot(*gp[0, :2])), 0), round(float(np.hypot(*gp[-1, :2])), 0))
J = best.jac; cov = np.linalg.pinv(J.T @ J) * (2 * best.cost / max(1, len(best.fun) - 7)); sd = np.sqrt(np.diag(cov))
print("sd", np.round(sd, 3))
save_json("calib-hh.json", {"note": "High-home camera on one wide frame; derived from MLB's broadcast video and field geometry.", "clip": CLIP, "frame": FRAME, "params": dict(zip(["cx", "cy", "cz", "pan", "tilt", "roll", "f"], map(float, p))), "sd": sd.tolist()})
