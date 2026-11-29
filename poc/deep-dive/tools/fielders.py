"""Outfielder tracks from the high-home follow shot.

Each detected person's feet (bottom-centre of the box) are back-projected to the ground through that
frame's pan/tilt/zoom. Far from the infield landmarks the camera model reads short (see REPORT), so
every frame is also anchored on the outfield wall: the wall's base is found in the same frame beside
the player, and ranges are scaled so that base sits at the park's published fence distance for that
direction. Output: data/fielders.json (tracks in feet with an error estimate per point).
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *

OFFSET = 2102
pz = load_json("ptz-hh.json"); C = pz["camera"]; ROLL = pz["roll"]
FENCE = [(-45, 328), (-22.5, 375), (0, 404)]            # Stats API fieldInfo for Rogers Centre (left line, left centre, centre)
fence_at = lambda az: float(np.polyval(np.polyfit([a for a, _ in FENCE], [d for _, d in FENCE], 2), az))


def cam(h):
    q = pz["frames"][str(h)]
    return C + [q[0], q[1], ROLL, q[2]]


def ground(h, uv):
    g = ray_to_plane(cam(h), np.array(uv, float))
    return float(np.degrees(np.arctan2(g[0], g[1]))), float(np.hypot(g[0], g[1]))


def wall_base_row(img, x):
    """Row where the warning track meets the wall in column x: scan up from the bottom through the
    red-brown track until the pixels above stop being track."""
    if x < 6 or x > 1273:
        return None
    col = img[:, x - 3:x + 4].reshape(720, -1, 3).mean(1).astype(float)
    b, g, r = col[:, 0], col[:, 1], col[:, 2]
    track = (r > b + 18) & (r > g + 10) & (r < 215)
    wall = (b > r + 8)
    y = 700
    while y > 40 and not track[y - 6:y].all():           # find the track
        y -= 1
    while y > 40 and track[y - 4:y].mean() > 0.5:        # climb to its top
        y -= 1
    if y <= 40 or wall[max(0, y - 14):y - 2].mean() < 0.6:
        return None
    return y


A = json.load(open(S + "/people_over.json")); B = json.load(open(S + "/people_follow.json"))
dets = {int(k): ("hl_statcast", int(k), v) for k, v in A.items()}
dets.update({int(k) + OFFSET: ("sv_network", int(k), v) for k, v in B.items()})
obs = []; scales = {}
for h in sorted(dets):
    clip, fidx, boxes = dets[h]
    img = None; rows = []
    for x0, y0, x1, y1, c in boxes:
        az, r = ground(h, ((x0 + x1) / 2, y1))
        if not (215 < r < 420 and abs(az) < 50 and c > 0.25) or y1 > 705:
            continue
        if img is None:
            img = load(clip, fidx, fidx + 1)[fidx]
        # wall base beside the player (several columns either side, clear of his body)
        ws = []
        for dx in (-140, -100, -70, 70, 100, 140):
            xx = int((x0 + x1) / 2 + dx)
            if clip == "hl_statcast" and (xx < 290 or xx > 985):
                continue
            wy = wall_base_row(img, xx)
            if wy is not None and wy < y1 + 5:
                waz, wr = ground(h, (xx, wy)); ws.append(fence_at(waz) / wr)
        rows.append((az, r, x1 - x0, y1 - y0, ws))
    allw = [w for row in rows for w in row[4]]
    if allw:
        scales[h] = float(np.median(allw))
    for az, r, w, hh, ws in rows:
        obs.append((h, az, r, hh))
hs = np.array(sorted(scales)); sv = np.array([scales[h] for h in hs])
print("wall anchor scale: n", len(hs), "median", round(float(np.median(sv)), 3), "min/max", round(float(sv.min()), 3), round(float(sv.max()), 3))
from scipy.signal import medfilt
svs = medfilt(sv, 5) if len(sv) > 5 else sv
scale_at = lambda h: float(np.interp(h, hs, svs))

# two tracks, nearest-neighbour in ground space, seeded at the first frame that shows both outfielders
tracks = {"lf": [], "cf": []}
byh = {}
for h, az, r, _ in obs:
    byh.setdefault(h, []).append((az, r * scale_at(h)))
first = min(h for h, v in byh.items() if len(v) >= 2 and max(a for a, _ in v) - min(a for a, _ in v) > 10)
seed = sorted(byh[first])
last = {"lf": seed[0], "cf": seed[-1]}; lasth = {"lf": first, "cf": first}
for h in sorted(h for h in byh if h >= first):
    cand = [(az, r * scale_at(h), raw) for hh, az, raw, _ in obs if hh == h for r in [raw]]
    used = set()
    for who in ("lf", "cf"):
        laz, lr = last[who]; lx, ly = lr * np.sin(np.radians(laz)), lr * np.cos(np.radians(laz))
        best = None
        for i, (az, r, raw) in enumerate(cand):
            if i in used:
                continue
            d = np.hypot(r * np.sin(np.radians(az)) - lx, r * np.cos(np.radians(az)) - ly)
            if d < 12 + 36 * (h - lasth[who]) / FPS and (best is None or d < best[0]):
                best = (d, i)
        if best:
            az, r, raw = cand[best[1]]; used.add(best[1])
            tracks[who].append((h, az, r, raw)); last[who] = (az, r); lasth[who] = h
out = {"note": "Outfielder ground tracks from the high-home broadcast camera; derived from MLB's broadcast video, ranges anchored on the park's published fence distances.", "fenceUsed": FENCE, "offsetToSavantClip": OFFSET, "tracks": {}}
for who, tr in tracks.items():
    tr = np.array(tr); x = tr[:, 2] * np.sin(np.radians(tr[:, 1])); y = tr[:, 2] * np.cos(np.radians(tr[:, 1]))
    out["tracks"][who] = {"frame": (tr[:, 0] - OFFSET).astype(int).tolist(), "x": x.round(1).tolist(), "y": y.round(1).tolist(), "rawRange": tr[:, 3].round(1).tolist(), "scale": [round(scale_at(h), 3) for h in tr[:, 0]]}
    print(who, "n", len(tr), "frames", int(tr[0, 0] - OFFSET), "-", int(tr[-1, 0] - OFFSET), "start az/r", tr[0, 1].round(1), tr[0, 2].round(0), "end", tr[-1, 1].round(1), tr[-1, 2].round(0))
save_json("fielders.json", out)
