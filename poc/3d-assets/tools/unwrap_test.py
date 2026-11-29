"""Photo -> UV unwrap, measured (prototype, not product code).

Round trip on a picture with a known answer: render the generic athlete in a known uniform ("the photo"),
then recover its UV texture from that picture alone and compare with the texture it was rendered from.
Three recoveries: (a) with the true pose and camera, which is the ceiling; (b) with the pose estimated
from the picture by MediaPipe Pose (Apache-2.0) and the camera fitted to its 2D joints; (c) the same on a
real photo, if one is given, written to scratch only.

Usage: python unwrap_test.py <scratch dir> <poc/3d-assets dir> [real photo path]
"""
import json, math, os, pickle, sys, time
import cv2, numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
import body as B, uniform as U

scratch, root = sys.argv[1], sys.argv[2]
real = sys.argv[3] if len(sys.argv) > 3 else None
out = lambda n: os.path.join(scratch, "out", n)
body = B.build_body()
SIZE = 1024
regions, backm, texP, valid = U.bake_maps(body, SIZE)
kit = json.load(open(os.path.join(root, "data", "athlete.json")))["kits"]["Colour top"]
truth = U.compose(regions, backm, kit, number=27)
f = body["f"]
uvpx = body["uv"][body["fuv"]] * [SIZE, SIZE]
uvpx[:, :, 1] = SIZE - uvpx[:, :, 1]
uv_tri, uv_bary = B.raster(uvpx, None, SIZE, SIZE)

MP = {"shoulder.L": 11, "shoulder.R": 12, "elbow.L": 13, "elbow.R": 14, "wrist.L": 15, "wrist.R": 16, "hip.L": 23, "hip.R": 24, "knee.L": 25, "knee.R": 26, "ankle.L": 27, "ankle.R": 28}


def unwrap(photo, verts, cam):
	"""Partial UV texture from one picture: each texel takes the pixel its surface point lands on, if that
	point is the nearest surface along the ray and faces the camera. Returns (texture, seen mask, facing)."""
	xy, z = cam.project(verts)
	tri, bary = B.raster(xy[f], z[f], cam.w, cam.h)
	depth = np.where(tri >= 0, B.interp(tri, bary, z[f][:, :, None])[:, :, 0], np.inf)
	P = B.interp(uv_tri, uv_bary, verts[f])
	N = B.interp(uv_tri, uv_bary, B.vertex_normals(verts, f)[f])
	pxy, pz = cam.project(P.reshape(-1, 3))
	px, py = pxy[:, 0].reshape(SIZE, SIZE), pxy[:, 1].reshape(SIZE, SIZE)
	xi, yi = np.clip(px.astype(int), 0, cam.w - 1), np.clip(py.astype(int), 0, cam.h - 1)
	view = B.unit(cam.eye - P.reshape(-1, 3).mean(0))
	facing = (N @ view)
	seen = valid & (px >= 0) & (px < cam.w) & (py >= 0) & (py < cam.h) & (pz.reshape(SIZE, SIZE) < depth[yi, xi] + 0.012) & (facing > 0.25)
	tex = cv2.remap(photo, px.astype(np.float32), py.astype(np.float32), cv2.INTER_LINEAR)
	tex[~seen] = 0
	return tex, seen, facing, tri


def fill(tex, seen):
	"""Fill what the camera never saw: first from the mirror-image point on the body, then from the nearest
	seen point on the surface, then (nothing should be left) by image inpainting. Returns (texture, stage map)."""
	P = texP.reshape(-1, 3)
	s = seen.reshape(-1)
	v = valid.reshape(-1)
	t = tex.reshape(-1, 3).copy()
	stage = np.zeros(len(P), np.uint8)
	stage[s] = 1
	tree = cKDTree(P[s])
	src = np.nonzero(s)[0]
	need = np.nonzero(v & ~s)[0]
	d, i = tree.query(P[need] * [-1, 1, 1], distance_upper_bound=0.012)
	ok = np.isfinite(d)
	t[need[ok]] = t[src[i[ok]]]
	stage[need[ok]] = 2
	need = need[~ok]
	d, i = tree.query(P[need])
	t[need] = t[src[i]]
	stage[need] = 3
	return t.reshape(tex.shape), stage.reshape(seen.shape)


def err(tex, mask):
	return float(np.abs(tex[mask].astype(float) - truth[mask].astype(float)).mean())


def estimate_pose(photo_bgr, landmarker):
	import mediapipe as mp
	res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(photo_bgr[:, :, ::-1])))
	if not res.pose_world_landmarks:
		return None
	wl, il = res.pose_world_landmarks[0], res.pose_landmarks[0]
	h, w = photo_bgr.shape[:2]
	j3 = {k: np.array([wl[i].x, -wl[i].y, -wl[i].z]) for k, i in MP.items()}  # MediaPipe: y down, z away from the camera
	ear = (np.array([wl[7].x, -wl[7].y, -wl[7].z]) + np.array([wl[8].x, -wl[8].y, -wl[8].z])) / 2
	j3["head"] = ear + np.array([0, 0.05, 0])
	j2 = {k: np.array([il[i].x * w, il[i].y * h]) for k, i in MP.items()}
	nose = np.array([wl[0].x, -wl[0].y, -wl[0].z])
	mask = np.squeeze(res.segmentation_masks[0].numpy_view()) > 0.5 if res.segmentation_masks else None
	return j3, j2, nose - ear, mask


def fit_camera(body, j3, j2, look, w, h, fov=28):
	"""Pose the body from the 3D joints, then find where it stands in front of a camera of an assumed field
	of view (and a small turn and scale) so its joints land on the 2D joints."""
	R0, P0 = B.retarget(body, j3, look=look)
	names = list(MP)
	jidx = [B.NAMES.index({"shoulder": "upperarm", "elbow": "lowerarm", "wrist": "hand", "hip": "upperleg", "knee": "lowerleg", "ankle": "foot"}[n[:-2]] + n[-2:]) for n in names]
	tgt = np.stack([j2[n] for n in names])
	cam = B.Camera((0, 0, 0), (0, 0, -1), w, h, fov)
	c0 = P0[jidx].mean(0)

	def place(p):
		rx, ry, rz = p[4:7]
		Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
		Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
		Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
		return Rz @ Ry @ Rx, np.array([p[0], p[1], -abs(p[2])]), math.exp(p[3])

	def resid(p):
		G, T, s = place(p)
		q = ((P0[jidx] - c0) * s) @ G.T + T
		return (cam.project(q)[0] - tgt).reshape(-1) / h

	best = min((least_squares(resid, [0, 0, d, 0, 0, 0, 0]) for d in (3.0, 5.0, 8.0)), key=lambda r: r.cost)
	G, T, s = place(best.x)
	R = np.einsum("ij,njk->nik", G, R0)
	P = ((P0 - c0) * s) @ G.T + T
	sb = dict(body, v=body["v"] * s, heads=body["heads"] * s)
	return B.skin(sb, R, P), cam, float(np.sqrt((resid(best.x) ** 2).reshape(-1, 2).sum(1)).mean() * h), s


report = {}
# ---- the synthetic "photos": one from the front, one from behind, in a relaxed pose
pose = {"hip.L": (0.11, 1.0, 0.02), "knee.L": (0.17, 0.53, 0.07), "ankle.L": (0.2, 0.08, 0.0), "shoulder.L": (0.18, 1.51, 0.02), "elbow.L": (0.30, 1.25, 0.02), "wrist.L": (0.36, 1.02, 0.12), "head": (0, 1.81, 0.06)}
pose.update({k[:-1] + "R": (-v[0], v[1], v[2]) for k, v in list(pose.items()) if k.endswith(".L")})
pose["elbow.R"], pose["wrist.R"] = (-0.34, 1.30, 0.08), (-0.30, 1.12, 0.30)  # not symmetric, so the test is not flattered
R, P = B.retarget(body, {k: np.array(v, float) for k, v in pose.items()})
verts = B.skin(body, R, P)
Wd, Hd = 720, 1080
cams = {"front": B.Camera((0.25, 1.25, 4.6), (0, 0.95, 0), Wd, Hd), "back": B.Camera((-0.3, 1.3, -4.6), (0, 0.95, 0), Wd, Hd)}
photos = {k: B.render(body, verts, c, truth)[0] for k, c in cams.items()}
cv2.imwrite(out("synth_front.png"), photos["front"][:, :, ::-1])
# The same picture with no shading isolates the geometry: a real photo's light and shadow are baked into
# whatever texture comes out of it, and that is most of the "error" in the shaded numbers below.
flat_front = B.render(body, verts, cams["front"], truth, flat=True)[0]

# ---- (a) true pose and camera
parts = {k: unwrap(photos[k], verts, cams[k]) for k in cams}
n_valid = int(valid.sum())
tex_f, seen_f = parts["front"][0], parts["front"][1]
tex_flat = unwrap(flat_front, verts, cams["front"])[0]
report["oracleUnshaded"] = {"frontErr": round(err(tex_flat, seen_f), 1), "texelsWithin20Pct": round(100 * float((np.abs(tex_flat[seen_f].astype(float) - truth[seen_f]).mean(1) < 20).mean()), 1)}
report["oracle"] = {"frontCoveragePct": round(100 * seen_f.sum() / n_valid, 1), "frontErr": round(err(tex_f, seen_f), 1)}
both_seen = parts["front"][1] | parts["back"][1]
use_back = parts["back"][1] & (~parts["front"][1] | (parts["back"][2] > parts["front"][2]))
tex_fb = np.where(use_back[:, :, None], parts["back"][0], tex_f)
report["oracle"].update({"frontBackCoveragePct": round(100 * both_seen.sum() / n_valid, 1), "frontBackErr": round(err(tex_fb, both_seen), 1)})
filled1, stage1 = fill(tex_f, seen_f)
filled2, stage2 = fill(tex_fb, both_seen)
for name, (ft, st) in (("frontOnlyFilled", (filled1, stage1)), ("frontBackFilled", (filled2, stage2))):
	report["oracle"][name] = {"mirrorPct": round(100 * (st == 2).sum() / n_valid, 1), "nearestPct": round(100 * (st == 3).sum() / n_valid, 1),
		"errSeen": round(err(ft, st == 1), 1), "errMirrored": round(err(ft, st == 2), 1) if (st == 2).any() else None, "errNearest": round(err(ft, st == 3), 1) if (st == 3).any() else None, "errAll": round(err(ft, valid), 1)}
cv2.imwrite(os.path.join(root, "assets", "unwrap-demo.png"), np.hstack([cv2.resize(x, (512, 512), interpolation=cv2.INTER_AREA) for x in (truth, tex_f, filled1, filled2)])[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])
rr = lambda t: B.render(body, verts, B.Camera((-1.7, 1.35, -4.0), (0, 0.95, 0), 360, 600), U.dilate_into_gutters(t, valid))[0]
cv2.imwrite(out("unwrap_backviews.png"), np.hstack([rr(truth), rr(filled1), rr(filled2)])[:, :, ::-1])

# ---- (b) pose estimated from the picture
import mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions
lm = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=os.path.join(scratch, "models", "pose_landmarker_heavy.task")), output_segmentation_masks=True))
t0 = time.time()
est = estimate_pose(photos["front"][:, :, ::-1], lm)
report["estimated"] = {"poseSeconds": round(time.time() - t0, 2)}
if est is None:
	report["estimated"]["detected"] = False
else:
	j3, j2, look, mask = est
	v_est, cam_e, px_err, s = fit_camera(body, j3, j2, look, Wd, Hd)
	tex_e, seen_e, _, tri_e = unwrap(photos["front"], v_est, cam_e)
	sil_true = B.render(body, verts, cams["front"])[1] >= 0
	sil_est = tri_e >= 0
	# a texel that lands on background has, by construction, the wrong colour: count those
	report["estimated"].update({"detected": True, "jointFitPx": round(px_err, 1), "scale": round(s, 3), "silhouetteIoU": round(float((sil_true & sil_est).sum() / (sil_true | sil_est).sum()), 3),
		"coveragePct": round(100 * seen_e.sum() / n_valid, 1), "err": round(err(tex_e, seen_e), 1),
		"texelsWithin20Pct": round(100 * float((np.abs(tex_e[seen_e].astype(float) - truth[seen_e]).mean(1) < 20).mean()), 1)})
	report["oracle"]["texelsWithin20Pct"] = round(100 * float((np.abs(tex_f[seen_f].astype(float) - truth[seen_f]).mean(1) < 20).mean()), 1)
	ov = photos["front"].copy()
	ov[sil_est & ~sil_true] = (255, 0, 255)
	ov[~sil_est & sil_true] = (0, 255, 255)
	cv2.imwrite(out("est_overlay.png"), ov[:, :, ::-1])
	tex_ef = unwrap(flat_front, v_est, cam_e)[0]
	report["estimatedUnshaded"] = {"err": round(err(tex_ef, seen_e), 1), "texelsWithin20Pct": round(100 * float((np.abs(tex_ef[seen_e].astype(float) - truth[seen_e]).mean(1) < 20).mean()), 1)}
	fe, _ = fill(tex_e, seen_e)
	cv2.imwrite(out("est_unwrap.png"), np.hstack([tex_e, fe])[:, :, ::-1])
	cv2.imwrite(out("est_views.png"), np.hstack([rr(truth), rr(fe), B.render(body, verts, B.Camera((1.2, 1.3, 4.2), (0, 0.95, 0), 360, 600), U.dilate_into_gutters(fe, valid))[0]])[:, :, ::-1])

# ---- (c) a real photo (scratch only)
if real:
	img = cv2.imread(real)
	h, w = img.shape[:2]
	t0 = time.time()
	est = estimate_pose(img, lm)
	rep = {"poseSeconds": round(time.time() - t0, 2), "detected": est is not None}
	if est:
		j3, j2, look, mask = est
		fb = B.build_body({"gender": 1.0, "muscle": 0.6, "height": 0.5})
		v_est, cam_r, px_err, s = fit_camera(fb, j3, j2, look, w, h)
		xy, z = cam_r.project(v_est)
		tri, bary = B.raster(xy[f], z[f], w, h)
		sil = tri >= 0
		rep.update({"jointFitPx": round(px_err, 1), "silhouetteIoU": round(float((sil & mask).sum() / (sil | mask).sum()), 3) if mask is not None else None})
		body_, texP_ = body, texP
		body = fb
		tex_r, seen_r, _, _ = unwrap(img[:, :, ::-1], v_est, cam_r)
		on_person = mask[np.clip(cam_r.project(B.interp(uv_tri, uv_bary, v_est[f]).reshape(-1, 3))[0][:, 1].astype(int), 0, h - 1), np.clip(cam_r.project(B.interp(uv_tri, uv_bary, v_est[f]).reshape(-1, 3))[0][:, 0].astype(int), 0, w - 1)].reshape(SIZE, SIZE)
		rep.update({"coveragePct": round(100 * seen_r.sum() / n_valid, 1), "seenTexelsOnPersonPct": round(100 * float(on_person[seen_r].mean()), 1)})
		fr, _ = fill(np.where((seen_r & on_person)[:, :, None], tex_r, 0), seen_r & on_person)
		ov = img.copy()
		ov[sil] = (0.5 * ov[sil] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
		cv2.imwrite(out("real_overlay.png"), ov)
		cv2.imwrite(out("real_unwrap.png"), np.hstack([tex_r, fr])[:, :, ::-1])
		R0, P0 = B.retarget(fb, B.rest_joints(fb))
		cv2.imwrite(out("real_avatar.png"), np.hstack([B.render(fb, fb["v"], B.Camera(e, (0, 0.95, 0), 360, 600), U.dilate_into_gutters(fr, valid))[0] for e in ((1.0, 1.3, 4.2), (-1.5, 1.3, -4.0))])[:, :, ::-1])
	# Numbers from a real person's photo stay in scratch with the pictures; only the write-up describes them.
	json.dump(rep, open(out("real_photo_numbers.json"), "w"))
json.dump(report, open(os.path.join(root, "data", "unwrap-test.json"), "w"), indent="\t")
print(json.dumps(report, indent=1))
