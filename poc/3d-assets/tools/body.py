"""Shared pieces for the 3D-assets prototype (not product code): a generic athlete body built from the
Anny body model (code Apache-2.0, body data from MakeHuman under CC0, so no SMPL licence is involved),
a 22-bone skeleton, pose retargeting from joint positions, linear-blend skinning, and a small software
rasteriser that is used both to render pictures and to bake textures in UV space.

Coordinates after `build_body`: metres, y up, the figure faces +z, its left side is +x, feet on y = 0.
"""
import math
import numpy as np

# Bones kept, and which Anny bones fold into each. Order matters: a parent comes before its children.
KEEP = [
	("root", None, ["root", "pelvis.L", "pelvis.R"]),
	("spine05", "root", ["spine05"]),
	("spine04", "spine05", ["spine04"]),
	("spine03", "spine04", ["spine03"]),
	("spine02", "spine03", ["spine02"]),
	("spine01", "spine02", ["spine01"]),
	("neck", "spine01", ["neck01", "neck02", "neck03"]),
	("head", "neck", ["head", "eye.L", "eye.R"]),
]
for s in ("L", "R"):
	KEEP += [
		("clavicle." + s, "spine01", ["clavicle." + s, "shoulder01." + s]),
		("upperarm." + s, "clavicle." + s, ["upperarm01." + s, "upperarm02." + s]),
		("lowerarm." + s, "upperarm." + s, ["lowerarm01." + s, "lowerarm02." + s]),
		("hand." + s, "lowerarm." + s, ["wrist." + s, "finger*." + s, "metacarpal*." + s]),
		("upperleg." + s, "root", ["upperleg01." + s, "upperleg02." + s]),
		("lowerleg." + s, "upperleg." + s, ["lowerleg01." + s, "lowerleg02." + s]),
		("foot." + s, "lowerleg." + s, ["foot." + s, "toe*." + s]),
	]
NAMES = [k[0] for k in KEEP]
PARENT = [NAMES.index(k[1]) if k[1] else -1 for k in KEEP]
# The head of each kept bone is the head of this Anny bone.
HEAD_OF = {"neck": "neck01", "head": "head", "root": "root"}
for s in ("L", "R"):
	HEAD_OF.update({"clavicle." + s: "clavicle." + s, "upperarm." + s: "upperarm01." + s, "lowerarm." + s: "lowerarm01." + s,
		"hand." + s: "wrist." + s, "upperleg." + s: "upperleg01." + s, "lowerleg." + s: "lowerleg01." + s, "foot." + s: "foot." + s})
GROUPS = {"head": ["neck", "head"], "torso": ["root", "spine05", "spine04", "spine03", "spine02", "spine01", "clavicle.L", "clavicle.R"]}
for s in ("L", "R"):
	GROUPS.update({"armU." + s: ["upperarm." + s], "armL." + s: ["lowerarm." + s], "hand." + s: ["hand." + s],
		"legU." + s: ["upperleg." + s], "legL." + s: ["lowerleg." + s], "foot." + s: ["foot." + s]})


def build_body(phenotype=None):
	"""A generic adult athlete in its rest pose: vertices, triangles, per-corner UVs, joints, 4 skin weights."""
	import anny, torch, warnings
	warnings.filterwarnings("ignore")
	ph = dict(gender=0.0, age=0.67, muscle=0.8, weight=0.5, height=0.6, proportions=0.55)  # Anny's gender 0 is the male end
	ph.update(phenotype or {})
	m = anny.Anny()
	out = m(None, phenotype_kwargs=ph)
	g = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)  # Anny is z-up facing -y
	v = g(out["rest_vertices"][0].double().numpy())
	labels = list(m.bone_labels)
	heads_all = g(out["rest_bone_poses"][0, :, :3, 3].double().numpy())
	floor = v[:, 1].min()
	v[:, 1] -= floor
	heads_all[:, 1] -= floor
	import fnmatch
	fold = np.zeros(len(labels), int)
	for i, (name, _, members) in enumerate(KEEP):
		for j, lab in enumerate(labels):
			if any(fnmatch.fnmatch(lab, pat) for pat in members):
				fold[j] = i
	heads = np.stack([heads_all[labels.index(HEAD_OF.get(n, n))] for n in NAMES])
	bi, bw = m.vertex_bone_indices.numpy(), m.vertex_bone_weights.double().numpy()
	W = np.zeros((len(v), len(NAMES)))
	for c in range(bi.shape[1]):
		np.add.at(W, (np.arange(len(v)), fold[bi[:, c]]), bw[:, c])
	top = np.argsort(-W, 1)[:, :4]
	wt = np.take_along_axis(W, top, 1)
	wt /= wt.sum(1, keepdims=True)
	faces = m.get_triangular_faces().numpy() if m.faces.shape[1] != 3 else m.faces.numpy()
	uv = m.texture_coordinates.double().numpy()
	fuv = m.face_texture_coordinate_indices.numpy()
	toe = {s: heads_all[labels.index("toe3-1." + s)] for s in ("L", "R")}
	tip = {s: heads_all[labels.index("finger3-1." + s)] for s in ("L", "R")}
	v = clothe(v, faces, W, heads)
	return dict(v=v, f=faces, uv=uv, fuv=fuv, heads=heads, joints=top, weights=wt, W=W, toe=toe, tip=tip, phenotype=ph)


def clothe(v, f, W, heads):
	"""Make the bare body read as a clothed one: where a uniform will be painted (torso, upper arms, legs)
	the surface is smoothed, which takes the anatomy out, and pushed out about a centimetre. It is a cheap
	stand-in for real cloth: there are still no folds, no untucked hem and no loose sleeve."""
	g = lambda names: W[:, [NAMES.index(n) for n in names]].sum(1)
	cw = g(GROUPS["torso"]) + sum(g(GROUPS[k + s]) for k in ("armU.", "legU.", "legL.") for s in ("L", "R"))
	sh_y = heads[NAMES.index("upperarm.L")][1]
	cw = np.clip(cw, 0, 1) * np.clip((sh_y + 0.035 - v[:, 1]) / 0.03, 0, 1)
	e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
	e = np.concatenate([e, e[:, ::-1]])
	deg = np.bincount(e[:, 0], minlength=len(v))[:, None]
	out = v.copy()
	for _ in range(6):
		acc = np.zeros_like(out)
		np.add.at(acc, e[:, 0], out[e[:, 1]])
		out = out + 0.55 * cw[:, None] * (acc / np.maximum(deg, 1) - out)
	return out + vertex_normals(out, f) * (0.011 * cw[:, None])


def unit(a):
	return a / (np.linalg.norm(a) + 1e-12)


def align(a, b):
	"""Smallest rotation taking direction a to direction b."""
	a, b = unit(a), unit(b)
	c = float(a @ b)
	if c > 1 - 1e-9:
		return np.eye(3)
	if c < -1 + 1e-9:
		p = unit(np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0]))
		return 2 * np.outer(p, p) - np.eye(3)
	x = np.cross(a, b)
	K = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]])
	return np.eye(3) + K + K @ K / (1 + c)


def frame(side, up):
	"""Right-handed frame from a left-pointing vector and a rough up vector."""
	x = unit(side)
	y = unit(up - x * (up @ x))
	return np.stack([x, y, np.cross(x, y)], 1)


def slerp_r(R, t):
	"""Rotation R scaled to a fraction t of its angle."""
	ang = math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))
	if ang < 1e-9:
		return np.eye(3)
	ax = unit(np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]))
	K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
	a = ang * t
	return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


# The joints a pose is given as (the 13 that any pose estimator returns), and the bone each one starts.
POSE_JOINTS = ["hip.L", "hip.R", "knee.L", "knee.R", "ankle.L", "ankle.R", "shoulder.L", "shoulder.R", "elbow.L", "elbow.R", "wrist.L", "wrist.R", "head"]


def rest_joints(body):
	h = {n: body["heads"][i] for i, n in enumerate(NAMES)}
	j = {"head": h["head"] + np.array([0, 0.09, 0.02])}
	for s in ("L", "R"):
		j.update({"hip." + s: h["upperleg." + s], "knee." + s: h["lowerleg." + s], "ankle." + s: h["foot." + s],
			"shoulder." + s: h["upperarm." + s], "elbow." + s: h["lowerarm." + s], "wrist." + s: h["hand." + s]})
	return j


def retarget(body, target, feet_flat=True, look=None):
	"""World rotation and position of every bone so that the limbs point the way `target`'s joints do.
	Only directions are taken from the target (the body keeps its own bone lengths), so this works the
	same for a hand-written pose, a pose estimator's 3D landmarks, or the deep dive's video skeleton.
	`target` maps POSE_JOINTS to xyz. Returns (R[22,3,3], P[22,3]) with the pelvis at the target's hip centre."""
	rj = rest_joints(body)
	t = {k: np.asarray(v, float) for k, v in target.items()}
	mid = lambda j, a, b: (j[a] + j[b]) / 2
	R = [None] * len(NAMES)
	idx = NAMES.index
	pel_r = frame(rj["hip.L"] - rj["hip.R"], mid(rj, "shoulder.L", "shoulder.R") - mid(rj, "hip.L", "hip.R"))
	pel_t = frame(t["hip.L"] - t["hip.R"], mid(t, "shoulder.L", "shoulder.R") - mid(t, "hip.L", "hip.R"))
	che_r = frame(rj["shoulder.L"] - rj["shoulder.R"], mid(rj, "shoulder.L", "shoulder.R") - mid(rj, "hip.L", "hip.R"))
	che_t = frame(t["shoulder.L"] - t["shoulder.R"], mid(t, "shoulder.L", "shoulder.R") - mid(t, "hip.L", "hip.R"))
	Rp, Rc = pel_t @ pel_r.T, che_t @ che_r.T
	twist = Rc @ Rp.T
	R[idx("root")] = Rp
	for n, f in (("spine05", 0.1), ("spine04", 0.3), ("spine03", 0.5), ("spine02", 0.8), ("spine01", 1.0)):
		R[idx(n)] = slerp_r(twist, f) @ Rp
	neck_r = rj["head"] - mid(rj, "shoulder.L", "shoulder.R")
	neck_t = t["head"] - mid(t, "shoulder.L", "shoulder.R")
	R[idx("neck")] = slerp_r(align(Rc @ neck_r, neck_t), 0.5) @ Rc
	R[idx("head")] = align(Rc @ neck_r, neck_t) @ Rc
	if look is not None:  # turn the face towards a direction, about the vertical
		fwd = R[idx("head")] @ np.array([0, 0, 1.0])
		a = math.atan2(look[0], look[2]) - math.atan2(fwd[0], fwd[2])
		a = (a + math.pi) % (2 * math.pi) - math.pi
		a = max(-1.35, min(1.35, a))
		Ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
		R[idx("head")] = Ry @ R[idx("head")]
		R[idx("neck")] = slerp_r(Ry, 0.5) @ R[idx("neck")]
	for s in ("L", "R"):
		R[idx("clavicle." + s)] = Rc
		for bone, a, b, par in (("upperarm." + s, "shoulder." + s, "elbow." + s, Rc), ("lowerarm." + s, "elbow." + s, "wrist." + s, None),
				("upperleg." + s, "hip." + s, "knee." + s, Rp), ("lowerleg." + s, "knee." + s, "ankle." + s, None)):
			par = R[PARENT[idx(bone)]] if par is None else par
			R[idx(bone)] = align(par @ (rj[b] - rj[a]), t[b] - t[a]) @ par
		R[idx("hand." + s)] = R[idx("lowerarm." + s)]
		Rf = R[idx("lowerleg." + s)]
		if feet_flat:  # keep the sole level: only the shin's turn about the vertical carries into the foot
			f = Rf @ np.array([0, 0, 1.0])
			a = math.atan2(f[0], f[2]) if abs(f[1]) < 0.95 else 0.0
			Rf = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
		R[idx("foot." + s)] = Rf
	R = np.stack(R)
	P = np.zeros((len(NAMES), 3))
	P[0] = mid(t, "hip.L", "hip.R") + Rp @ (body["heads"][0] - mid(rj, "hip.L", "hip.R"))
	for i in range(1, len(NAMES)):
		p = PARENT[i]
		P[i] = P[p] + R[p] @ (body["heads"][i] - body["heads"][p])
	return R, P


def skin(body, R, P):
	"""Linear-blend skinning of the rest vertices by per-bone world rotations and positions."""
	v, out = body["v"], np.zeros_like(body["v"])
	for c in range(4):
		j = body["joints"][:, c]
		out += body["weights"][:, c:c + 1] * (np.einsum("nij,nj->ni", R[j], v - body["heads"][j]) + P[j])
	return out


def to_quats(R):
	"""Local quaternions (x, y, z, w) per bone for glTF, from world rotations."""
	q = []
	for i in range(len(NAMES)):
		L = R[i] if PARENT[i] < 0 else R[PARENT[i]].T @ R[i]
		w = math.sqrt(max(0, 1 + L[0, 0] + L[1, 1] + L[2, 2])) / 2
		if w > 1e-6:
			q.append([(L[2, 1] - L[1, 2]) / (4 * w), (L[0, 2] - L[2, 0]) / (4 * w), (L[1, 0] - L[0, 1]) / (4 * w), w])
		else:
			x = math.sqrt(max(0, (L[0, 0] + 1) / 2)); y = math.sqrt(max(0, (L[1, 1] + 1) / 2)); z = math.sqrt(max(0, (L[2, 2] + 1) / 2))
			q.append([x, math.copysign(y, L[0, 1]), math.copysign(z, L[0, 2]), 0.0])
	return np.array(q)


def raster(xy, depth, w, h):
	"""Rasterise triangles given in pixel coordinates. xy[N,3,2], depth[N,3] (smaller wins) or None.
	Returns (tri index per pixel or -1, barycentric weights per pixel)."""
	tri = np.full((h, w), -1, np.int32)
	bary = np.zeros((h, w, 3), np.float32)
	zb = np.full((h, w), np.inf, np.float32)
	lo = np.floor(xy.min(1)).astype(int)
	hi = np.ceil(xy.max(1)).astype(int)
	a, b, c = xy[:, 0], xy[:, 1], xy[:, 2]
	area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
	for i in np.nonzero(np.abs(area) > 1e-12)[0]:
		x0, y0, x1, y1 = max(lo[i, 0], 0), max(lo[i, 1], 0), min(hi[i, 0], w - 1), min(hi[i, 1], h - 1)
		if x1 < x0 or y1 < y0:
			continue
		px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
		w0 = ((b[i, 0] - px) * (c[i, 1] - py) - (b[i, 1] - py) * (c[i, 0] - px)) / area[i]
		w1 = ((c[i, 0] - px) * (a[i, 1] - py) - (c[i, 1] - py) * (a[i, 0] - px)) / area[i]
		w2 = 1 - w0 - w1
		ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
		if depth is not None:
			z = w0 * depth[i, 0] + w1 * depth[i, 1] + w2 * depth[i, 2]
			ins &= z < zb[y0:y1 + 1, x0:x1 + 1]
			zb[y0:y1 + 1, x0:x1 + 1][ins] = z[ins]
		tri[y0:y1 + 1, x0:x1 + 1][ins] = i
		bary[y0:y1 + 1, x0:x1 + 1][ins] = np.stack([w0, w1, w2], -1)[ins]
	return tri, bary


def interp(tri, bary, per_corner):
	"""Per-pixel value of a per-triangle-corner attribute [N,3,k]."""
	t = np.maximum(tri, 0)
	return np.einsum("hwc,hwck->hwk", bary, per_corner[t])


def vertex_normals(v, f):
	n = np.zeros_like(v)
	fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
	for c in range(3):
		np.add.at(n, f[:, c], fn)
	return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


class Camera:
	"""Pinhole camera looking at `at` from `eye`; projects to pixels of a w x h picture."""

	def __init__(self, eye, at, w, h, fov_deg=28):
		self.w, self.h = w, h
		z = unit(np.asarray(at, float) - np.asarray(eye, float))
		x = unit(np.cross(z, [0, 1, 0]))
		self.Rm = np.stack([x, np.cross(x, z), z])
		self.eye = np.asarray(eye, float)
		self.f = h / 2 / math.tan(math.radians(fov_deg) / 2)

	def project(self, p):
		c = (p - self.eye) @ self.Rm.T
		return np.stack([self.w / 2 + self.f * c[:, 0] / c[:, 2], self.h / 2 - self.f * c[:, 1] / c[:, 2]], 1), c[:, 2]


def render(body, verts, cam, texture=None, bg=(34, 38, 46), light=(0.3, 0.6, 0.75), flat=False):
	"""A shaded picture of the body. Returns (image uint8 BGR-or-RGB as the texture is, tri map, bary map)."""
	f = body["f"]
	xy, z = cam.project(verts)
	tri, bary = raster(xy[f], z[f], cam.w, cam.h)
	n = interp(tri, bary, vertex_normals(verts, f)[f])
	L = unit(cam.Rm.T @ np.array([light[0], light[1], -light[2]]))  # the light rides with the camera
	shade = np.ones(n.shape[:2]) if flat else 0.45 + 0.55 * np.clip(n @ L, 0, 1)
	if texture is None:
		col = np.full((cam.h, cam.w, 3), 200.0)
	else:
		uv = interp(tri, bary, body["uv"][body["fuv"]])
		th, tw = texture.shape[:2]
		col = texture[np.clip(((1 - uv[:, :, 1]) * th).astype(int), 0, th - 1), np.clip((uv[:, :, 0] * tw).astype(int), 0, tw - 1)].astype(float)
	img = np.where((tri >= 0)[:, :, None], col * shade[:, :, None], np.array(bg, float))
	return img.clip(0, 255).astype(np.uint8), tri, bary
