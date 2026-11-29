"""Register a public-domain USGS NAIP aerial tile to BT's field coordinates (feet, plate at origin,
+y to centre field) by lining up OpenStreetMap's mapped wall and infield with the tile's vegetation index, then
write a top-down "orthophoto" of the park in field feet. Prototype, not product code.

Usage: python -I register_aerial.py <scratch dir> <park key> <venue id>
Reads  <scratch>/naip/<park>.npy (4-band BGR+NIR, north up, METRES_PER_PX) and ../../3d-replay/source/*.json
Writes <scratch>/out/<park>_ortho.png (+ _nir.png, _overlay.png) and prints the fit.
"""
import json, math, os, sys
import cv2, numpy as np

scratch, park, vid = sys.argv[1], sys.argv[2], sys.argv[3]
here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "..", "..", "3d-replay", "source")
osm = json.load(open(os.path.join(src, "osm-parks.json")))[vid]
venue = next(v for v in json.load(open(os.path.join(src, "venues.json"))) if str(v["id"]) == vid)
im = np.load(os.path.join(scratch, "naip", park + ".npy"))
H, W = im.shape[:2]
MPP = 380.0 / W  # the tile was requested as a 380 m square
FT = 0.3048 / MPP  # pixels per foot
r, nir = im[:, :, 2].astype(np.float32), im[:, :, 3].astype(np.float32)
ndvi = (nir - r) / (nir + r + 1)
veg = ((ndvi > 0.38) & (im[:, :, 1] > im[:, :, 2])).astype(np.uint8)  # near-infrared is bright on everything here, so the bar is high


def to_px(pts, cx, cy, az):
	"""Field feet -> tile pixels for a plate at (cx, cy) and centre field at compass bearing az."""
	a = math.radians(az)
	p = np.asarray(pts, np.float32)
	e = p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a)
	n = -p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)
	return np.stack([cx + e * FT, cy - n * FT], 1)


def fill(key, cx, cy, az, scale=1.0):
	m = np.zeros((H, W), np.uint8)
	if osm.get(key):
		cv2.fillPoly(m, [to_px(np.asarray(osm[key]) * scale, cx, cy, az).astype(np.int32)], 1)
	return m


def score(cx, cy, az):
	"""High when the mapped field is green, the mapped infield dirt is not, and the band just outside the wall is not."""
	field, dirt = fill("boundary", cx, cy, az), fill("infieldDirt", cx, cy, az)
	ring = fill("boundary", cx, cy, az, 1.06) & ~field & 1
	turf = field & ~dirt & 1
	mean = lambda m: float((veg & m).sum()) / (float(m.sum()) + 1)
	return mean(turf) - mean(dirt) - mean(ring)


best = (-9, 0, 0, 0)
az0 = float(osm["fit"]["azimuth"])
for step, span, astep, aspan in ((12, 140, 2.0, 8), (3, 14, 0.5, 2), (1, 4, 0.1, 0.5)):
	c = best[1:] if best[0] > -9 else (W / 2, H / 2 + 60, az0)
	for cx in np.arange(c[0] - span, c[0] + span + 0.1, step):
		for cy in np.arange(c[1] - span, c[1] + span + 0.1, step):
			for az in np.arange(c[2] - aspan, c[2] + aspan + 0.01, astep):
				s = score(cx, cy, az)
				if s > best[0]:
					best = (s, cx, cy, az)
s, cx, cy, az = best
print(json.dumps({"park": park, "iou": round(s, 3), "platePx": [float(cx), float(cy)], "azimuth": round(float(az), 2), "osmAzimuth": az0, "apiAzimuth": venue["azimuth"], "ftPerPx": round(1 / FT, 3)}))

# Orthophoto in field feet: OUT px square covering x in [-SPAN/2, SPAN/2], y in [Y0, Y0+SPAN], centre field up.
OUT, SPAN, Y0 = 1024, 700.0, -130.0
a = math.radians(az)
k = SPAN / OUT
# out pixel (u,v) -> field (x,y) = (-SPAN/2 + u*k, Y0+SPAN - v*k) -> tile pixel
M = np.array([
	[k * math.cos(a) * FT, -k * math.sin(a) * FT, cx + (-SPAN / 2 * math.cos(a) + (Y0 + SPAN) * math.sin(a)) * FT],
	[k * math.sin(a) * FT, k * math.cos(a) * FT, cy - (SPAN / 2 * math.sin(a) + (Y0 + SPAN) * math.cos(a)) * FT],
], np.float32)
ortho = cv2.warpAffine(im, M, (OUT, OUT), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP)
os.makedirs(os.path.join(scratch, "out"), exist_ok=True)
cv2.imwrite(os.path.join(scratch, "out", park + "_ortho.png"), ortho[:, :, :3])
cv2.imwrite(os.path.join(scratch, "out", park + "_nir.png"), ortho[:, :, 3])
ov = ortho[:, :, :3].copy()
f2o = lambda pts: np.stack([(np.asarray(pts)[:, 0] + SPAN / 2) / k, (Y0 + SPAN - np.asarray(pts)[:, 1]) / k], 1).astype(np.int32)
for key, col in (("boundary", (0, 255, 255)), ("grass", (255, 255, 0)), ("infieldDirt", (0, 128, 255)), ("infieldGrass", (255, 0, 255))):
	if osm.get(key):
		cv2.polylines(ov, [f2o(osm[key])], False, col, 1)
for b in ((0, 0), (63.64, 63.64), (0, 127.28), (-63.64, 63.64), (0, 60.5)):
	cv2.circle(ov, tuple(int(q) for q in f2o([b])[0]), 4, (255, 255, 255), 1)
cv2.imwrite(os.path.join(scratch, "out", park + "_overlay.png"), ov)
