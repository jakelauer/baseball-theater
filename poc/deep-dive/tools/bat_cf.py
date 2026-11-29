"""Find the bat in the centre-field shot frame by frame (YOLO11x-seg, COCO class "baseball bat"), and
reduce each mask to a line: knob end (nearest the hands) and barrel end. Raw result goes to scratch.
Usage: bat_cf.py <clip> <first> <last>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from ultralytics import YOLO
import torch
torch.set_num_threads(4)
clip, A, B = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
pose = json.load(open(S + f"/pose_{clip}.json"))
model = YOLO(S + "/models/yolo11x-seg.pt")
X0, Y0, X1, Y1 = 600, 40, 1060, 500
out = {}
for i, f in frames(clip, A, B):
    crop = cv2.resize(f[Y0:Y1, X0:X1], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    r = model.predict(crop, imgsz=928, conf=0.03, classes=[34], verbose=False, retina_masks=True)[0]
    e = pose.get(str(i), {}).get("batter")
    if r.masks is None or e is None:
        continue
    kp = np.array(e["kp"]); hands = kp[[9, 10], :2].mean(0)
    best = None
    for m, c in zip(r.masks.data.cpu().numpy(), r.boxes.conf.cpu().numpy()):
        ys, xs = np.nonzero(m > 0.5)
        if len(xs) < 30:
            continue
        pts = np.stack([xs / 2 + X0, ys / 2 + Y0], 1)
        mu = pts.mean(0); u, s, vt = np.linalg.svd(pts - mu, full_matrices=False)
        ax = vt[0]; t = (pts - mu) @ ax
        a, b = mu + ax * np.percentile(t, 1), mu + ax * np.percentile(t, 99)
        if np.linalg.norm(a - hands) > np.linalg.norm(b - hands):
            a, b = b, a
        d = np.linalg.norm(a - hands)
        if d < 60 and (best is None or c > best[0]):
            best = (float(c), a.round(1).tolist(), b.round(1).tolist(), float(s[1] / s[0]), len(xs))
    if best:
        out[i] = {"conf": best[0], "knob": best[1], "tip": best[2], "thin": best[3], "area": best[4]}
json.dump(out, open(S + "/bat_cf.json", "w"))
print("bat found in", len(out), "of", B - A, "frames:", sorted(out)[:3], "...", sorted(out)[-3:])
