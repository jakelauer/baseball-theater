"""Person boxes (YOLO11x) on every Nth frame of a clip range; raw boxes go to scratch for fielders.py.
Usage: detect_people.py <clip> <first> <last> <step> <out-name>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd import *
from ultralytics import YOLO
import torch
torch.set_num_threads(4)
clip, A, B, STEP, name = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
model = YOLO(S + "/models/yolo11x.pt")
out = {}
for i, f in frames(clip, A, B):
    if (i - A) % STEP:
        continue
    r = model.predict(f, imgsz=1280, conf=0.15, classes=[0], verbose=False)[0]
    out[i] = [[round(float(v), 1) for v in b] + [round(float(c), 2)] for b, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())]
    if (i - A) % (STEP * 20) == 0:
        print(i, len(out[i]), flush=True)
json.dump(out, open(S + f"/{name}.json", "w"))
