"""Calibrate the centre-field broadcast camera from the measured pitch itself plus a few field landmarks.

The pitch's 3D path is measured (Stats API), so every tracked ball pixel is a known 3D point seen in
the image: 28 of them, off the ground plane, which is what a telephoto camera needs. Ground landmarks
(rubber, plate, foul lines) pin the ground. Output: data/calib-cf.json.
"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from scipy.optimize import least_squares

ball = np.array(json.load(open(S + "/ball_cf.json")))
ball = ball[(ball[:, 0] >= 185) & (ball[:, 0] <= 212)]
pos, t_at_y, y_rel, _ = pitch_model()
t_plate_front = t_at_y(17 / 12)

# hand-picked landmarks in the reference frame (pixel, world feet), with a pixel sigma each
pts = [((400, 607), (0, 60.5, 10 / 12), 6), ((638, 416), (0, 0.7, 0), 5)]
line1b = [(20, 455), (140, 447), (300, 436), (360, 432)]       # first-base line: x = y
line3b = [(760, 427), (820, 433), (880, 440)]                  # third-base line: x = -y


def resid(p):
    cam, t0 = p[:7], p[7]
    t = t0 + (ball[:, 0] - 185) / FPS
    r = [(project(cam, pos(t)) - ball[:, 1:3]).ravel() / 1.5]
    for uv, P, s in pts:
        r.append((project(cam, np.array(P)) - np.array(uv)) / s)
    for line, sgn in ((line1b, 1), (line3b, -1)):
        g = ray_to_plane(cam, np.array(line, float))
        r.append((g[:, 0] - sgn * g[:, 1]) / 1.0)             # feet off the foul line
    r.append([(np.hypot(cam[0], cam[1]) - 430) / 60])          # weak prior: camera is beyond the 400 ft wall
    return np.concatenate([np.ravel(x) for x in r])


best = None
for cz in (25, 40, 60):
    for cx in (-40, -15, 0):
        x0 = [cx, 430, cz, np.arctan2(-cx, 430), np.arctan2(cz, 430), 0, 9000, 0.03]
        s = least_squares(resid, x0, x_scale=[10, 30, 5, 0.01, 0.01, 0.01, 1000, 0.01])
        if best is None or s.cost < best.cost:
            best = s
p = best.x
cam, t0 = p[:7], p[7]
t = t0 + (ball[:, 0] - 185) / FPS
e = project(cam, pos(t)) - ball[:, 1:3]
rms = float(np.sqrt((e ** 2).sum(1).mean()))
pxft = float(np.linalg.norm(project(cam, np.array([1, 0.7, 2])) - project(cam, np.array([0, 0.7, 2]))))
print("camera", np.round(cam, 3), "t0", round(t0, 4))
print("ball reprojection rms px", round(rms, 2), "max", round(float(np.abs(e).max()), 2), "px per ft at plate", round(pxft, 1))
t_rel = t_at_y(y_rel)
f_release = 185 + (t_rel - t0) * FPS
f_plate = 185 + (t_plate_front - t0) * FPS
print("release frame", round(f_release, 2), "plate-front frame", round(f_plate, 2), "flight s", round(t_plate_front - t_rel, 4))
for uv, P, s in pts:
    print("landmark", P, "err px", np.round(project(cam, np.array(P)) - np.array(uv), 1))
# sensitivity: how well is each parameter determined (Gauss-Newton covariance)
J = best.jac; cov = np.linalg.pinv(J.T @ J) * (2 * best.cost / max(1, len(best.fun) - len(p)))
sd = np.sqrt(np.diag(cov))
print("sd", np.round(sd, 3))
save_json("calib-cf.json", {"note": "Centre-field camera, derived from MLB's broadcast video and the measured pitch.", "clip": "savant network feed", "params": {"cx": cam[0], "cy": cam[1], "cz": cam[2], "pan": cam[3], "tilt": cam[4], "roll": cam[5], "f": cam[6]}, "sd": sd[:7].tolist(), "ballReprojRmsPx": rms, "pxPerFtAtPlate": pxft, "t0": t0, "releaseFrame": f_release, "plateFrontFrame": f_plate, "ballTrack": ball.tolist()})
