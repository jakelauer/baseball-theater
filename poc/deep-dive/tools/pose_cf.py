"""2D pose for pitcher and batter in the centre-field shot (YOLO11x-pose), plus MediaPipe's monocular
3D ("world") landmarks on an upscaled crop of each. Writes scratch/pose_cf.json (raw) for lift3d.py.
Usage: pose_cf.py <clip> <first> <last>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from ultralytics import YOLO
import mediapipe as mp

clip, A, B = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
import torch
torch.set_num_threads(4)
model = YOLO(S + "/models/yolo11x-pose.pt")
# Fixed regions of the centre-field frame: running the detector on each region (not the whole frame)
# is several times faster on a CPU and sees each player at twice the pixel size.
REGION = {"pitcher": (180, 150, 660, 720), "batter": (600, 80, 1040, 500)}
opts = mp.tasks.vision.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=S + "/models/pose_heavy.task"), running_mode=mp.tasks.vision.RunningMode.IMAGE, num_poses=1, min_pose_detection_confidence=0.3)
mpp = mp.tasks.vision.PoseLandmarker.create_from_options(opts)
last = {"pitcher": np.array([390, 440.0]), "batter": np.array([760, 280.0])}
out = {}
for i, f in frames(clip, A, B):
    rec = {}
    for who, (RX0, RY0, RX1, RY1) in REGION.items():
        r = model.predict(f[RY0:RY1, RX0:RX1], imgsz=640, conf=0.2, verbose=False)[0]
        if r.boxes is None or not len(r.boxes):
            continue
        boxes = r.boxes.xyxy.cpu().numpy() + np.array([RX0, RY0, RX0, RY0]); kp = r.keypoints.data.cpu().numpy()
        kp[:, :, 0] += RX0; kp[:, :, 1] += RY0
        ctr = np.stack([(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2], 1)
        hgt = boxes[:, 3] - boxes[:, 1]
        d = np.linalg.norm(ctr - last[who], axis=1) + np.where(hgt < 150, 400, 0)
        j = int(d.argmin())
        if d[j] > 110:
            continue
        last[who] = 0.7 * last[who] + 0.3 * ctr[j]
        x0, y0, x1, y1 = boxes[j]; m = 0.25 * max(x1 - x0, y1 - y0)
        X0, Y0, X1, Y1 = [int(v) for v in (max(0, x0 - m), max(0, y0 - m), min(1280, x1 + m), min(720, y1 + m))]
        crop = cv2.resize(f[Y0:Y1, X0:X1], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        res = mpp.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop[:, :, ::-1])))
        e = {"box": [float(v) for v in boxes[j]], "kp": kp[j].round(2).tolist()}
        if res.pose_landmarks:
            h, w = crop.shape[:2]
            e["mp2d"] = [[round(X0 + l.x * w / 3, 2), round(Y0 + l.y * h / 3, 2), round(l.visibility, 2)] for l in res.pose_landmarks[0]]
            e["mp3d"] = [[round(l.x, 4), round(l.y, 4), round(l.z, 4)] for l in res.pose_world_landmarks[0]]
        rec[who] = e
    out[i] = rec
    if i % 30 == 0:
        print(i, {k: ("mp3d" in v) for k, v in rec.items()}, flush=True)
json.dump(out, open(S + f"/pose_{clip}.json", "w"))
