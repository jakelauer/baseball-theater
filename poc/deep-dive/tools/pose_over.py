"""2D pose for pitcher and batter in the high-home (overhead) replay of the same pitch: the second view
used to triangulate. Players are only 60-90 px tall here, so each region is upscaled 4x first.
Usage: pose_over.py <clip> <first> <last>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from ultralytics import YOLO
import torch
torch.set_num_threads(4)
clip, A, B = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
model = YOLO(S + "/models/yolo11x-pose.pt")
REGION = {"pitcher": (560, 250, 720, 410), "batter": (500, 500, 660, 660)}
last = {"pitcher": np.array([632, 320.0]), "batter": np.array([580, 585.0])}
out = {}
for i, f in frames(clip, A, B):
    rec = {}
    for who, (X0, Y0, X1, Y1) in REGION.items():
        crop = cv2.resize(f[Y0:Y1, X0:X1], None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        r = model.predict(crop, imgsz=640, conf=0.15, verbose=False)[0]
        if r.boxes is None or not len(r.boxes):
            continue
        boxes = r.boxes.xyxy.cpu().numpy() / 4 + np.array([X0, Y0, X0, Y0]); kp = r.keypoints.data.cpu().numpy()
        kp[:, :, 0] = kp[:, :, 0] / 4 + X0; kp[:, :, 1] = kp[:, :, 1] / 4 + Y0
        ctr = np.stack([(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2], 1)
        d = np.linalg.norm(ctr - last[who], axis=1)
        j = int(d.argmin())
        if d[j] > 40:
            continue
        last[who] = 0.7 * last[who] + 0.3 * ctr[j]
        rec[who] = {"box": [float(v) for v in boxes[j]], "kp": kp[j].round(2).tolist()}
    out[i] = rec
json.dump(out, open(S + f"/pose_over.json", "w"))
print("done", len(out), sum("pitcher" in v for v in out.values()), sum("batter" in v for v in out.values()))
