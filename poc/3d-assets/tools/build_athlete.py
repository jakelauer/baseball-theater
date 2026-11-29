"""Build the committed generic-athlete assets (prototype, not product code):
  assets/generic-athlete.glb   rigged body + cap, UV-mapped, with four single-frame pose clips
  assets/uniform-regions.png   per-texel uniform part (red), pinstripe mask (green), piping/side stripe (blue)
  assets/uniform-backmap.png   per-texel position inside the back panel (red, green) and its mask (blue)
  data/athlete.json            joints, bones, the kits and the poses, for the page
and, in scratch, preview renders. The body is the Anny model (Apache-2.0 code, MakeHuman CC0 data) at
settings chosen here; it is nobody's likeness. Usage: python build_athlete.py <scratch dir> <poc/3d-assets dir>
"""
import json, math, os, pickle, struct, sys
import cv2, numpy as np
import body as B, uniform as U

scratch, root = sys.argv[1], sys.argv[2]
body = B.build_body()
pickle.dump(body, open(os.path.join(scratch, "out", "body.pkl"), "wb"))
regions, backm, texP, valid = U.bake_maps(body)
cv2.imwrite(os.path.join(root, "assets", "uniform-regions.png"), U.dilate_into_gutters(regions, valid, 8)[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])
cv2.imwrite(os.path.join(root, "assets", "uniform-backmap.png"), backm[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])
np.save(os.path.join(scratch, "out", "uv_valid.npy"), valid)

# Kits: every one is a generic archetype named for what it looks like, not for a club.
KITS = {
	"Home whites": dict(jersey="#f4f2ec", pants="#f4f2ec", belt="#1d2a44", sock="#1d2a44", shoe="#15171c", undershirt="#1d2a44", number="#1d2a44", numberOutline="#f4f2ec", pipingColor="#1d2a44", piping=True, sideStripe=False, pinstripes=False, highSocks=False, cap="#1d2a44", bill="#1d2a44"),
	"Road greys": dict(jersey="#9da2a6", pants="#9da2a6", belt="#7a1f2b", sock="#7a1f2b", shoe="#15171c", undershirt="#7a1f2b", number="#7a1f2b", numberOutline="#f4f2ec", pipingColor="#7a1f2b", piping=True, sideStripe=True, pinstripes=False, highSocks=True, cap="#7a1f2b", bill="#7a1f2b"),
	"Pinstripes": dict(jersey="#f5f4ef", pants="#f5f4ef", belt="#141a2e", sock="#141a2e", shoe="#101216", undershirt="#141a2e", number="#141a2e", numberOutline="#141a2e", pin="#27304d", pipingColor="#141a2e", piping=False, sideStripe=False, pinstripes=True, highSocks=False, cap="#141a2e", bill="#141a2e"),
	"Colour top": dict(jersey="#1f6b4a", pants="#f4f2ec", belt="#15171c", sock="#1f6b4a", shoe="#15171c", undershirt="#d7a22a", number="#d7a22a", numberOutline="#f4f2ec", pipingColor="#d7a22a", piping=True, sideStripe=True, pinstripes=False, highSocks=True, cap="#1f6b4a", bill="#d7a22a"),
	"Powder throwback": dict(jersey="#8fc1e3", pants="#8fc1e3", belt="#8a2432", sock="#8a2432", shoe="#f4f2ec", undershirt="#8a2432", number="#8a2432", numberOutline="#f4f2ec", pipingColor="#8a2432", piping=True, sideStripe=True, pinstripes=False, highSocks=True, cap="#8a2432", bill="#8a2432"),
}

POSES = {
	"Stand": dict(j={"hip.L": (0.11, 1.0, 0.02), "knee.L": (0.14, 0.53, 0.05), "ankle.L": (0.15, 0.08, 0.01), "shoulder.L": (0.18, 1.51, 0.02), "elbow.L": (0.25, 1.23, 0.0), "wrist.L": (0.28, 0.99, 0.08), "head": (0, 1.81, 0.06)}, mirror=True),
	"Fielder ready": dict(j={"hip.L": (0.12, 0.82, -0.10), "knee.L": (0.30, 0.48, 0.12), "ankle.L": (0.38, 0.08, 0.0), "shoulder.L": (0.19, 1.22, 0.22), "elbow.L": (0.27, 0.98, 0.32), "wrist.L": (0.20, 0.78, 0.46), "head": (0, 1.50, 0.38)}, mirror=True, look=(0, 0, 1)),
	"Batter's stance": dict(j={"hip.L": (0.13, 0.90, 0.0), "hip.R": (-0.13, 0.90, 0.0), "knee.L": (0.26, 0.50, 0.10), "knee.R": (-0.26, 0.50, 0.10), "ankle.L": (0.38, 0.08, 0.0), "ankle.R": (-0.38, 0.08, 0.0),
		"shoulder.L": (0.19, 1.38, 0.10), "shoulder.R": (-0.19, 1.38, 0.10), "elbow.L": (0.08, 1.20, 0.36), "elbow.R": (-0.46, 1.32, 0.18), "wrist.L": (-0.20, 1.36, 0.30), "wrist.R": (-0.25, 1.44, 0.27), "head": (0.02, 1.68, 0.14)}, look=(1, 0, 0.15)),
	"Pitcher's leg lift": dict(j={"hip.L": (0.11, 0.98, 0.0), "hip.R": (-0.11, 0.98, 0.0), "knee.R": (-0.12, 0.52, 0.03), "ankle.R": (-0.12, 0.08, 0.0), "knee.L": (0.08, 1.12, 0.36), "ankle.L": (0.04, 0.72, 0.28),
		"shoulder.L": (0.18, 1.48, 0.02), "shoulder.R": (-0.18, 1.48, 0.02), "elbow.L": (0.26, 1.22, 0.14), "elbow.R": (-0.26, 1.22, 0.14), "wrist.L": (0.04, 1.26, 0.32), "wrist.R": (-0.04, 1.26, 0.32), "head": (0, 1.78, 0.05)}, look=(1, 0, 0.2)),
}


def full(p):
	j = {k: np.array(v, float) for k, v in p["j"].items()}
	if p.get("mirror"):
		for k in list(j):
			if k.endswith(".L"):
				j[k[:-1] + "R"] = j[k] * [-1, 1, 1]
	return j


posed = {}
for name, p in POSES.items():
	R, P = B.retarget(body, full(p), look=p.get("look"))
	v = B.skin(body, R, P)
	lift = -v[:, 1].min()  # stand it on the ground
	P = P + [0, lift, 0]
	posed[name] = (R, P, v + [0, lift, 0])

# ---- previews (scratch): each kit and pose
cap_none = None
shots = []
for (kn, kit), (pn, (R, P, v)) in zip(list(KITS.items())[:4], posed.items()):
	tex = U.dilate_into_gutters(U.compose(regions, backm, kit, number=27), valid)
	for eye in ((1.3, 1.3, 4.3), (-1.6, 1.4, -4.2)):
		img, _, _ = B.render(body, v, B.Camera(eye, (0, 0.95, 0), 360, 600), tex[:, :, ::-1])
		shots.append(img)
cv2.imwrite(os.path.join(scratch, "out", "kits.png"), np.vstack([np.hstack(shots[:4]), np.hstack(shots[4:])]))
cv2.imwrite(os.path.join(scratch, "out", "uv_home.png"), U.compose(regions, backm, KITS["Road greys"], number=27)[:, :, ::-1])

# ---- cap: a crown fitted over the top of the head and a bill; rigid on the head bone
hi = B.NAMES.index("head")
headv = body["v"][(body["W"][:, hi] > 0.6)]
top = headv[:, 1].max()
brow = top - 0.105
ring = headv[np.abs(headv[:, 1] - brow) < 0.012]
cx, cz = (ring[:, 0].max() + ring[:, 0].min()) / 2, (ring[:, 2].max() + ring[:, 2].min()) / 2
rx, rz, ry = (ring[:, 0].max() - ring[:, 0].min()) / 2 * 1.16, (ring[:, 2].max() - ring[:, 2].min()) / 2 * 1.14, (top - brow) + 0.045
cv_, cf_ = [], []
NS, NR = 20, 7
for r in range(NR + 1):
	el = math.pi / 2 * r / NR
	for s in range(NS):
		az = 2 * math.pi * s / NS
		cv_.append([cx + rx * math.cos(el) * math.sin(az), brow - 0.012 + ry * math.sin(el), cz + rz * math.cos(el) * math.cos(az)])
for r in range(NR):
	for s in range(NS):
		a, b, c, d = r * NS + s, r * NS + (s + 1) % NS, (r + 1) * NS + s, (r + 1) * NS + (s + 1) % NS
		cf_ += [[a, b, c], [b, d, c]]
crown_v, crown_f = np.array(cv_), np.array(cf_)
bv, bf = [[cx, brow - 0.004, cz + rz * 0.6]], []
NB = 12
for i in range(NB + 1):
	az = math.radians(-62 + 124 * i / NB)
	bv.append([cx + rx * 0.99 * math.sin(az), brow - 0.006, cz + rz * 0.99 * math.cos(az)])
for i in range(NB + 1):
	az = math.radians(-62 + 124 * i / NB)
	ext = 0.078 * (0.55 + 0.45 * math.cos(az * 1.45))
	bv.append([cx + (rx * 0.99 + ext * 0.5) * math.sin(az), brow - 0.016 - 0.012 * math.cos(az), cz + rz * 0.99 * math.cos(az) + ext * math.cos(az) ** 0.5])
for i in range(NB):
	a, b, c, d = 1 + i, 2 + i, NB + 2 + i, NB + 3 + i
	bf += [[a, c, b], [b, c, d], [a, b, c], [b, d, c]]  # both sides
bill_v, bill_f = np.array(bv), np.array(bf)

# ---- GLB
f, fuv = body["f"], body["fuv"]
pairs, inv = np.unique(np.stack([f.reshape(-1), fuv.reshape(-1)], 1), axis=0, return_inverse=True)
pos = body["v"][pairs[:, 0]].astype(np.float32)
nrm = B.vertex_normals(body["v"], f)[pairs[:, 0]].astype(np.float32)
uv = body["uv"][pairs[:, 1]].astype(np.float32)
uv[:, 1] = 1 - uv[:, 1]  # glTF's v runs down
jnt = body["joints"][pairs[:, 0]].astype(np.uint8)
wq = np.round(body["weights"][pairs[:, 0]] * 255).astype(int)
wq[:, 0] += 255 - wq.sum(1)
idx = inv.reshape(-1, 3).astype(np.uint16)
assert len(pos) < 65536

buf, views, accs = bytearray(), [], []


def add(arr, ctype, typ, target=None, norm=False, minmax=False):
	while len(buf) % 4:
		buf.append(0)
	raw = np.ascontiguousarray(arr).tobytes()
	views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(raw), **({"target": target} if target else {})})
	buf.extend(raw)
	a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": typ, **({"normalized": True} if norm else {})}
	if minmax:
		a["min"], a["max"] = np.asarray(arr).min(0).tolist(), np.asarray(arr).max(0).tolist()
	accs.append(a)
	return len(accs) - 1


F32, U16, U8 = 5126, 5123, 5121
prims = [{"attributes": {"POSITION": add(pos, F32, "VEC3", 34962, minmax=True), "NORMAL": add(nrm, F32, "VEC3", 34962), "TEXCOORD_0": add(uv, F32, "VEC2", 34962),
	"JOINTS_0": add(jnt, U8, "VEC4", 34962), "WEIGHTS_0": add(wq.astype(np.uint8), U8, "VEC4", 34962, norm=True)}, "indices": add(idx.reshape(-1), U16, "SCALAR", 34963), "material": 0}]
cap_prims = []
for mi, (cvv, cff) in enumerate(((crown_v, crown_f), (bill_v, bill_f))):
	n = B.vertex_normals(cvv, cff) if mi == 0 else np.tile([0, 1.0, 0], (len(cvv), 1))
	j = np.tile([hi, 0, 0, 0], (len(cvv), 1)).astype(np.uint8)
	w = np.tile([255, 0, 0, 0], (len(cvv), 1)).astype(np.uint8)
	cap_prims.append({"attributes": {"POSITION": add(cvv.astype(np.float32), F32, "VEC3", 34962, minmax=True), "NORMAL": add(n.astype(np.float32), F32, "VEC3", 34962),
		"JOINTS_0": add(j, U8, "VEC4", 34962), "WEIGHTS_0": add(w, U8, "VEC4", 34962, norm=True)}, "indices": add(cff.astype(np.uint16).reshape(-1), U16, "SCALAR", 34963), "material": 1 + mi})
H = body["heads"]
ibm = np.tile(np.eye(4, dtype=np.float32), (len(B.NAMES), 1, 1))
ibm[:, 3, :3] = -H  # column-major: translation in the last column
ibm_acc = add(ibm.reshape(-1, 16), F32, "MAT4")
nodes = []
for i, n in enumerate(B.NAMES):
	t = H[i] if B.PARENT[i] < 0 else H[i] - H[B.PARENT[i]]
	nodes.append({"name": n, "translation": t.tolist(), "children": [k for k in range(len(B.NAMES)) if B.PARENT[k] == i]})
	if not nodes[-1]["children"]:
		del nodes[-1]["children"]
NB_ = len(B.NAMES)
nodes += [{"name": "body", "mesh": 0, "skin": 0}, {"name": "cap", "mesh": 1, "skin": 0}, {"name": "athlete", "children": [0, NB_, NB_ + 1]}]
anims = []
t0 = add(np.array([0.0], np.float32), F32, "SCALAR", minmax=True)
for name, (R, P, _) in posed.items():
	q = B.to_quats(R).astype(np.float32)
	ch, sm = [], []
	for i in range(NB_):
		sm.append({"input": t0, "output": add(q[i:i + 1], F32, "VEC4"), "interpolation": "LINEAR"})
		ch.append({"sampler": len(sm) - 1, "target": {"node": i, "path": "rotation"}})
	sm.append({"input": t0, "output": add(P[0:1].astype(np.float32), F32, "VEC3"), "interpolation": "LINEAR"})
	ch.append({"sampler": len(sm) - 1, "target": {"node": 0, "path": "translation"}})
	anims.append({"name": name, "channels": ch, "samplers": sm})
gltf = {
	"asset": {"version": "2.0", "generator": "BT poc/3d-assets build_athlete.py", "copyright": "Generated. Body: Anny (NAVER, Apache-2.0) over MakeHuman data (CC0). No likeness, no marks."},
	"scene": 0, "scenes": [{"nodes": [NB_ + 2]}], "nodes": nodes,
	"meshes": [{"name": "body", "primitives": prims}, {"name": "cap", "primitives": cap_prims}],
	"materials": [{"name": "uniform", "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1], "metallicFactor": 0, "roughnessFactor": 0.85}},
		{"name": "cap_crown", "pbrMetallicRoughness": {"baseColorFactor": [0.1, 0.15, 0.3, 1], "metallicFactor": 0, "roughnessFactor": 0.8}},
		{"name": "cap_bill", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [0.1, 0.15, 0.3, 1], "metallicFactor": 0, "roughnessFactor": 0.8}}],
	"skins": [{"joints": list(range(NB_)), "inverseBindMatrices": ibm_acc, "skeleton": 0}],
	"animations": anims, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(buf)}],
}
js = json.dumps(gltf, separators=(",", ":")).encode()
js += b" " * (-len(js) % 4)
while len(buf) % 4:
	buf.append(0)
glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(buf), 0x004E4942) + bytes(buf)
open(os.path.join(root, "assets", "generic-athlete.glb"), "wb").write(glb)
json.dump({"generated": True, "body": {"model": "Anny 0.6.2", "phenotype": body["phenotype"], "heightM": round(float(body["v"][:, 1].max()), 3), "vertices": int(len(pos)), "triangles": int(len(idx))},
	"bones": B.NAMES, "regions": U.REGIONS, "regionStep": U.STEP, "backPanel": U.BACK, "digits": U.DIGITS, "kits": KITS, "poses": list(POSES)},
	open(os.path.join(root, "data", "athlete.json"), "w"), indent="\t")
print("glb", len(glb), "verts", len(pos), "tris", len(idx), "cap", len(crown_v) + len(bill_v))
