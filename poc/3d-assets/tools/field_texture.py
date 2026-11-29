"""From a registered aerial orthophoto (register_aerial.py), make what a park model needs and nothing
with a mark on it: a palette (grass light/dark, dirt, track, seats), the mowing pattern's period and
directions, and a cleaned top-down field texture with paint (chalk, bases, logos, wordmarks) inpainted
away and the stands' shadow flattened. Prototype, not product code.

Usage: python -I field_texture.py <scratch dir> <park key> <venue id> <out assets dir> <out data dir>
"""
import json, math, os, sys
import cv2, numpy as np

scratch, park, vid, assets, data = sys.argv[1:6]
here = os.path.dirname(os.path.abspath(__file__))
osm = json.load(open(os.path.join(here, "..", "..", "3d-replay", "source", "osm-parks.json")))[vid]
OUT, SPAN, Y0 = 1024, 700.0, -130.0  # must match register_aerial.py
k = SPAN / OUT
im = cv2.imread(os.path.join(scratch, "out", park + "_ortho.png")).astype(np.float32)
nir = cv2.imread(os.path.join(scratch, "out", park + "_nir.png"), 0).astype(np.float32)
f2o = lambda pts, s=1.0: np.stack([(np.asarray(pts)[:, 0] * s + SPAN / 2) / k, (Y0 + SPAN - np.asarray(pts)[:, 1] * s) / k], 1).astype(np.int32)


def fill(pts, s=1.0):
	m = np.zeros((OUT, OUT), np.uint8)
	cv2.fillPoly(m, [f2o(pts, s)], 255)
	return m


ndvi = (nir - im[:, :, 2]) / (nir + im[:, :, 2] + 1)
lum = im.mean(2)
# The playing surface: inside the mapped wall, and not the black of the wall's own shadow line.
field = fill(osm["boundary"])
field = cv2.erode(field, np.ones((5, 5), np.uint8))
turf = (field > 0) & (ndvi > 0.38) & (im[:, :, 1] > im[:, :, 2]) & (im[:, :, 1] > im[:, :, 0] * 1.02)  # green-dominant: shadowed seats are blue-dominant
turf = cv2.morphologyEx(turf.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
dirt_poly = fill(osm["infieldDirt"]) > 0
dirt = (field > 0) & ~turf & (im[:, :, 2] > im[:, :, 0] * 1.25) & (lum > 45)

# ---- 1. Paint: anything on the surface far brighter or off-colour against its own neighbourhood.
med = cv2.medianBlur(im.astype(np.uint8), 31).astype(np.float32)
diff = np.abs(im - med).max(2)
paint = ((diff > 26) & (field > 0)).astype(np.uint8)
paint = cv2.dilate(paint, np.ones((5, 5), np.uint8))
clean = cv2.inpaint(im.astype(np.uint8), paint, 4, cv2.INPAINT_TELEA).astype(np.float32)
# The plate circle is regulation geometry (13 ft radius) and is where a club paints its mark, so it is
# not cleaned but replaced: flat dirt of the park's own colour, to be redrawn by the 3D scene.
plate_disc = np.zeros((OUT, OUT), np.uint8)
cv2.circle(plate_disc, tuple(int(v) for v in f2o([(0, 0)])[0]), int(15 / k), 255, -1)
if (dirt & dirt_poly).sum() > 500:
	dcol = np.median(clean[dirt & dirt_poly & (plate_disc == 0)], 0)
	rng = np.random.default_rng(7)
	speck = cv2.GaussianBlur(rng.normal(0, 6, (OUT, OUT)).astype(np.float32), (0, 0), 1.2)[:, :, None]
	a = cv2.GaussianBlur(plate_disc.astype(np.float32) / 255, (0, 0), 2)[:, :, None]
	clean = clean * (1 - a) + (dcol + speck) * a
	dirt = dirt | (plate_disc > 0)
	turf = turf & (plate_disc == 0)

# ---- 2. Shadow: flatten slow changes in brightness over the turf, keep the mowing pattern.
def masked_blur(v, m, sig):
	return cv2.GaussianBlur(v * m, (0, 0), sig) / (cv2.GaussianBlur(m.astype(np.float32), (0, 0), sig) + 1e-3)


out = clean.copy()
stats = {}
for name, m in (("turf", turf), ("dirt", dirt)):
	mf = m.astype(np.float32)
	if mf.sum() < 500:
		continue
	l = clean.mean(2)
	low = masked_blur(l, mf, 22)
	target = float(np.percentile(l[m], 75))  # the sunlit level
	gain = np.clip(target / (low + 1e-3), 0.6, 3.0)
	gain = cv2.GaussianBlur(gain, (0, 0), 2)
	for c in range(3):
		out[:, :, c] = np.where(m, np.clip(clean[:, :, c] * gain, 0, 255), out[:, :, c])
	stats[name + "ShadowedPct"] = round(100 * float((low[m] < 0.72 * target).mean()), 1)

# ---- 3. Palette, from the flattened picture.
hexc = lambda bgr: "#%02x%02x%02x" % tuple(int(round(float(v))) for v in bgr[::-1])
g = out[turf]
gl = out.mean(2)
hp = gl - cv2.GaussianBlur(gl, (0, 0), 6)
pal = {
	"grassLight": hexc(np.median(out[turf & (hp > 1.5)], 0)),
	"grassDark": hexc(np.median(out[turf & (hp < -1.5)], 0)),
	"grass": hexc(np.median(g, 0)),
}
if dirt.sum() > 500:
	pal["dirt"] = hexc(np.median(out[dirt & dirt_poly], 0))
	track = dirt & ~dirt_poly & ~(cv2.dilate(dirt_poly.astype(np.uint8), np.ones((41, 41), np.uint8)) > 0)
	if track.sum() > 300:
		pal["track"] = hexc(np.median(out[track], 0))
ring = (fill(osm["boundary"], 1.22) > 0) & ~(fill(osm["boundary"], 1.05) > 0)
lit = ring & (lum > np.percentile(lum[ring], 40)) & (lum < np.percentile(lum[ring], 85))
pal["seats"] = hexc(np.median(im[lit], 0))

# ---- 4. Mowing pattern: strongest two directions and their period, from the turf's spectrum.
x0, x1, y0, y1 = 256, 768, 180, 692
patch = np.where(turf, hp, 0)[y0:y1, x0:x1]
F = np.abs(np.fft.fftshift(np.fft.fft2(patch * np.outer(np.hanning(512), np.hanning(512)))))
yy, xx = np.mgrid[-256:256, -256:256]
rad = np.hypot(xx, yy)
F[(rad < 8) | (rad > 120) | (yy < 0)] = 0
mow = []
for _ in range(2):
	i = np.unravel_index(np.argmax(F), F.shape)
	fy, fx = yy[i], xx[i]
	period_ft = 512 / math.hypot(fx, fy) * k
	ang = math.degrees(math.atan2(fx, fy))  # stripe-normal direction; 0 = stripes run along x
	mow.append({"periodFt": round(period_ft, 1), "angleDeg": round(ang, 1), "strength": round(float(F[i]), 0)})
	F[(np.hypot(xx - fx, yy - fy) < 10)] = 0
contrast = float(np.percentile(hp[turf], 90) - np.percentile(hp[turf], 10)) / float(np.median(gl[turf]))

# ---- 5. The committed texture: the surface only, everything outside the wall transparent-black.
# Only what was classed as turf or dirt is kept; everything else is transparent, so the scene's own
# procedural ground shows through (deep shadow, a tarp, a bullpen roof inside OpenStreetMap's outline).
surf = cv2.morphologyEx((turf | dirt).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
surf = cv2.morphologyEx(surf, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
n, lab, st, _ = cv2.connectedComponentsWithStats(surf)
surf = (lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
holes, hl, hs, _ = cv2.connectedComponentsWithStats(1 - surf)
for i in range(1, holes):  # the mound, a base, a cart: small holes are filled, big ones (deep shadow) stay open
	if hs[i, cv2.CC_STAT_AREA] < 1500:
		surf[hl == i] = 1
surf = cv2.erode(surf, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
odd = ((surf > 0) & ~turf & ~dirt).astype(np.uint8)
out = cv2.inpaint(out.astype(np.uint8), cv2.dilate(odd, np.ones((3, 3), np.uint8)), 5, cv2.INPAINT_TELEA).astype(np.float32)
keep = cv2.GaussianBlur(surf.astype(np.float32), (0, 0), 2.5)[:, :, None]
tex = np.dstack([out, keep[:, :, 0] * 255]).astype(np.uint8)
cv2.imwrite(os.path.join(scratch, "out", park + "_field_raw.png"), (im * (field[:, :, None] > 0)).astype(np.uint8))
cv2.imwrite(os.path.join(scratch, "out", park + "_paintmask.png"), paint * 255)
cv2.imwrite(os.path.join(assets, park + "-field-aerial.webp"), tex, [cv2.IMWRITE_WEBP_QUALITY, 80])
rec = {"park": park, "venueId": int(vid), "source": "USGS NAIP orthoimagery (public domain), via The National Map image service",
	"ftPerTexel": round(k, 3), "spanFt": SPAN, "y0Ft": Y0, "palette": pal, "mowing": mow, "mowContrast": round(contrast, 3),
	"surfaceAcres": round(float(surf.sum()) * k * k / 43560, 2), "paintPctOfField": round(100 * float(paint[field > 0].mean()), 2), **stats}
json.dump(rec, open(os.path.join(data, park + "-field.json"), "w"), indent="\t")
print(json.dumps(rec))
