"""Stretch experiment: how the scene looks, from the same calibrated cameras. Everything this writes
is a picture derived from MLB's video, so it goes to scratch only and is never committed.

 1. ground texture: the overhead frame projected onto the field plane (a top-down "orthophoto");
 2. wall/stands mosaic: the follow shot's frames laid into one panorama by their pan/tilt/zoom. A
    camera that only turns sees no parallax, so a mosaic (not a 3D reconstruction) is what its frames support.
Prints coverage numbers only.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *

pz = load_json("ptz-hh.json"); C = pz["camera"]; ROLL = pz["roll"]
cam = lambda h: C + [pz["frames"][str(h)][0], pz["frames"][str(h)][1], ROLL, pz["frames"][str(h)][2]]
os.makedirs(S + "/appearance", exist_ok=True)

# 1) ground orthophoto, 4 px per foot, x -110..110, y -30..200
PPF = 4; xs = np.arange(-110, 110, 1 / PPF); ys = np.arange(200, -30, -1 / PPF)
gx, gy = np.meshgrid(xs, ys)
img = load("hl_statcast", 2262, 2263)[2262]
uv = project(cam(2262), np.stack([gx, gy, np.zeros_like(gx)], -1)).astype(np.float32)
ortho = cv2.remap(img, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
inside = (uv[..., 0] > 0) & (uv[..., 0] < 1279) & (uv[..., 1] > 0) & (uv[..., 1] < 719)
cv2.imwrite(S + "/appearance/ground_ortho.jpg", ortho)
print("ground orthophoto:", ortho.shape[1], "x", ortho.shape[0], "px at", PPF, "px/ft; covered", round(100 * inside.mean()), "% of the 220 x 230 ft window; source px per ft at 2B:", round(float(np.linalg.norm(project(cam(2262), np.array([1, 127, 0])) - project(cam(2262), np.array([0, 127, 0])))), 1))

# 2) panorama in (pan, tilt) angle space from the follow shot
PX_PER_RAD = 6000; pan0, pan1, tl0, tl1 = 3.10, 3.60, -0.03, 0.36
W, H = int((pan1 - pan0) * PX_PER_RAD), int((tl1 - tl0) * PX_PER_RAD)
pano = np.zeros((H, W, 3), np.float32); wsum = np.zeros((H, W), np.float32); best = np.zeros((H, W), np.float32)
pg, tg = np.meshgrid(pan0 + np.arange(W) / PX_PER_RAD, tl0 + np.arange(H) / PX_PER_RAD)
dirs = np.stack([np.sin(pg) * np.cos(tg), -np.cos(pg) * np.cos(tg), -np.sin(tg)], -1)
for h in list(range(2262, 2402, 6)) + list(range(2402, 2700, 4)):
    clip, f = ("hl_statcast", h) if h < 2402 else ("sv_network", h - 2102)
    im = load(clip, f, f + 1)[f]
    p = cam(h); uv = project(p, np.array(C) + 1000 * dirs).astype(np.float32)
    ok = (uv[..., 0] > 4) & (uv[..., 0] < 1275) & (uv[..., 1] > 100) & (uv[..., 1] < 520)      # keep clear of graphics top and bottom
    if clip == "hl_statcast": ok &= (uv[..., 0] > 290) & (uv[..., 0] < 985)
    else: ok &= ~((uv[..., 0] > 950) & (uv[..., 1] > 500))
    if not ok.any():
        continue
    warped = cv2.remap(im, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR)
    res = p[6]                                                   # sharper (more zoomed) frames win
    take = ok & (res > best)
    pano[take] = warped[take]; best[take] = res
cv2.imwrite(S + "/appearance/panorama.jpg", pano.astype(np.uint8))
print("panorama:", W, "x", H, "px,", round(np.degrees(pan1 - pan0)), "x", round(np.degrees(tl1 - tl0)), "deg; filled", round(100 * float((best > 0).mean())), "%; finest source detail", round(float(best.max()) / 500, 0), "px per ft at 500 ft")
