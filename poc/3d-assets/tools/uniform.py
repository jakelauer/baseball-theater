"""Logo-free uniform kit for the generic athlete (prototype, not product code).

`bake_maps` turns the body's UV layout into two small pictures that say, for every texel, which part of
a uniform it is and where stripes, piping and the back number go. `compose` then paints any uniform from
a handful of colours and switches. The page does the same composing in the browser from the same maps.
Nothing here is a team's mark: there is no wordmark, crest or cap emblem anywhere, and the numerals are
plain block shapes defined in this file.
"""
import numpy as np
import body as B

REGIONS = ["none", "skin", "jersey", "sleeve", "undershirt", "pants", "belt", "sock", "shoe", "shin"]  # shin: pants or sock by style
RID = {n: i for i, n in enumerate(REGIONS)}
STEP = 25  # region id is stored as id * STEP in the red channel
BACK = dict(w=0.34, h=0.40, top=-0.035)  # the back panel (name over number), metres, below the shoulder line


def bake_maps(body, size=1024):
	"""(regions RGB, backmap RGB, per-texel rest position, valid mask) for the body's UV layout."""
	uvpx = body["uv"][body["fuv"]] * [size, size]
	uvpx[:, :, 1] = size - uvpx[:, :, 1]
	tri, bary = B.raster(uvpx, None, size, size)
	valid = tri >= 0
	f = body["f"]
	P = B.interp(tri, bary, body["v"][f])
	N = B.interp(tri, bary, B.vertex_normals(body["v"], f)[f])
	gnames = list(B.GROUPS)
	G = np.stack([body["W"][:, [B.NAMES.index(n) for n in B.GROUPS[g]]].sum(1) for g in gnames], 1)
	Gt = B.interp(tri, bary, G[f])
	grp = np.argmax(Gt, 2)
	is_ = lambda *names: np.isin(grp, [gnames.index(n) for n in names])
	rj = B.rest_joints(body)
	x, y = P[:, :, 0], P[:, :, 1]
	hip_y, sh_y = rj["hip.L"][1], rj["shoulder.L"][1]
	belt_y = hip_y + 0.075
	reg = np.zeros((size, size), np.uint8)
	reg[valid] = RID["skin"]
	torso = is_("torso")
	reg[torso & (y >= belt_y)] = RID["jersey"]
	reg[torso & (y < belt_y)] = RID["pants"]
	reg[torso & (np.abs(y - belt_y) < 0.022)] = RID["belt"]
	# Collar: a shallow V at the front, a round neck behind.
	neck = body["heads"][B.NAMES.index("neck")]
	collar = np.hypot(x, (y - (neck[1] - 0.005)) * 1.0) - np.where(N[:, :, 2] > 0, 0.012, -0.02)
	open_neck = torso & (y > sh_y - 0.06) & (np.abs(x) < 0.075 + (y - sh_y) * 0.9) & (collar < 0.095)
	reg[open_neck] = RID["skin"]
	pip = np.zeros((size, size), np.float32)
	stripe = np.zeros((size, size), np.float32)
	side = np.zeros((size, size), np.float32)
	t_arm = np.zeros((size, size))
	for s in ("L", "R"):
		a, b = rj["shoulder." + s], rj["elbow." + s]
		ax = B.unit(b - a)
		t = ((P - a) @ ax) / np.linalg.norm(b - a)
		up = is_("armU." + s)
		reg[up & (t < 0.62)] = RID["sleeve"]
		reg[up & (t >= 0.62)] = RID["undershirt"]
		reg[is_("armL." + s)] = RID["undershirt"]
		pip[up & (t > 0.55) & (t < 0.62)] = 1  # sleeve cuff
		# pinstripes on a sleeve run along the arm: use the distance across it, in the arm's own frame
		across = np.cross(ax, [0, 0, 1.0])
		d = (P - a) @ B.unit(across)
		stripe = np.where(up, d, stripe)
		t_arm = np.where(up, t, t_arm)
		k, an = rj["knee." + s], rj["ankle." + s]
		tl = ((P - k) @ B.unit(an - k)) / np.linalg.norm(an - k)
		lo, hi_ = is_("legL." + s), is_("legU." + s)
		reg[hi_] = RID["pants"]
		reg[lo & (tl < 0.18)] = RID["pants"]
		reg[lo & (tl >= 0.18)] = RID["shin"]
		reg[is_("foot." + s) & (y > 0.13)] = RID["shin"]
		reg[is_("foot." + s) & (y <= 0.13)] = RID["shoe"]
		# side stripe down the outside of the leg: where the surface faces straight out sideways
		out = N[:, :, 0] * (1 if s == "L" else -1)
		side[(lo | hi_ | (torso & (y < belt_y - 0.022) & (x * (1 if s == "L" else -1) > 0.05))) & (out > 0.93)] = 1
	body_x = torso | is_("legU.L", "legU.R", "legL.L", "legL.R")
	stripe = np.where(body_x, x, stripe)
	SP, WD = 0.024, 0.0032  # pinstripe spacing and width, metres
	ph = np.abs(((stripe / SP) + 0.5) % 1.0 - 0.5) * SP
	pin = np.clip((WD / 2 + 0.0012 - ph) / 0.0012, 0, 1) * np.isin(reg, [RID["jersey"], RID["sleeve"], RID["pants"], RID["shin"]])
	# placket piping: two thin lines either side of the buttons, front of the jersey only; plus the collar's edge
	front = (reg == RID["jersey"]) & (N[:, :, 2] > 0.2)
	pip[front & (np.abs(np.abs(x) - 0.021) < 0.0045)] = 1
	pip[(reg == RID["jersey"]) & (y > sh_y - 0.08) & (np.abs(x) < 0.09 + (y - sh_y) * 0.9) & (collar < 0.108)] = 1
	regions = np.zeros((size, size, 3), np.uint8)
	regions[:, :, 0] = reg * STEP
	regions[:, :, 1] = (pin * 255).astype(np.uint8)
	regions[:, :, 2] = (np.maximum(pip * 255, side * 128)).astype(np.uint8)  # 255 piping, 128 leg side stripe
	# back panel coordinates
	backm = np.zeros((size, size, 3), np.uint8)
	s_ = 0.5 - x / BACK["w"]  # seen from behind, the figure's left (+x) is the reader's left, where the text starts
	t_ = (sh_y + BACK["top"] - y) / BACK["h"]
	inb = (reg == RID["jersey"]) & (N[:, :, 2] < -0.15) & (s_ > 0) & (s_ < 1) & (t_ > 0) & (t_ < 1)
	backm[:, :, 0] = np.where(inb, np.clip(s_ * 255, 0, 255), 0)
	backm[:, :, 1] = np.where(inb, np.clip(t_ * 255, 0, 255), 0)
	backm[:, :, 2] = inb * 255
	return regions, backm, P, valid


# Plain block numerals on a 5 x 7 grid of cells, drawn as filled rectangles with clipped corners.
DIGITS = {
	"0": ["11111", "10001", "10001", "10001", "10001", "10001", "11111"], "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
	"2": ["11111", "00001", "00001", "11111", "10000", "10000", "11111"], "3": ["11111", "00001", "00001", "01111", "00001", "00001", "11111"],
	"4": ["10001", "10001", "10001", "11111", "00001", "00001", "00001"], "5": ["11111", "10000", "10000", "11111", "00001", "00001", "11111"],
	"6": ["11111", "10000", "10000", "11111", "10001", "10001", "11111"], "7": ["11111", "00001", "00001", "00010", "00100", "00100", "00100"],
	"8": ["11111", "10001", "10001", "11111", "10001", "10001", "11111"], "9": ["11111", "10001", "10001", "11111", "00001", "00001", "11111"],
}


def number_panel(number, w=340, h=400):
	"""Alpha picture of the back panel: 0 nothing, 1 numeral fill, 2 numeral outline."""
	import cv2
	a = np.zeros((h, w), np.uint8)
	digs = str(number)
	cell = int(min(w * 0.8 / (len(digs) * 5 + (len(digs) - 1) * 1.2), h * 0.56 / 7))
	x0 = int((w - cell * (len(digs) * 5 + (len(digs) - 1) * 1.2)) / 2)
	y0 = int(h * 0.36)
	fill = np.zeros((h, w), np.uint8)
	for i, d in enumerate(digs):
		for r, row in enumerate(DIGITS[d]):
			for c, on in enumerate(row):
				if on == "1":
					xx = x0 + int((i * 6.2 + c) * cell)
					cv2.rectangle(fill, (xx, y0 + r * cell), (xx + cell, y0 + (r + 1) * cell), 1, -1)
	a[cv2.dilate(fill, np.ones((2 * (cell // 5) + 1,) * 2, np.uint8)) > 0] = 2
	a[fill > 0] = 1
	return a


def hexrgb(h):
	return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def compose(regions, backm, kit, number=None, skin="#c69a7c"):
	"""An RGB uniform texture from the maps and a kit: colours for jersey, sleeve, undershirt, pants, belt,
	sock, shoe, pin, piping, number, numberOutline; switches pinstripes, piping, sideStripe, highSocks."""
	reg = regions[:, :, 0] // STEP
	col = {"skin": skin, "jersey": kit["jersey"], "sleeve": kit.get("sleeve", kit["jersey"]), "undershirt": kit.get("undershirt", skin),
		"pants": kit["pants"], "belt": kit["belt"], "sock": kit["sock"], "shoe": kit["shoe"],
		"shin": kit["sock"] if kit.get("highSocks", True) else kit["pants"], "none": kit["jersey"]}
	out = np.zeros(regions.shape, float)
	for n, i in RID.items():
		out[reg == i] = hexrgb(col[n])
	cloth = np.isin(reg, [RID["jersey"], RID["sleeve"], RID["pants"]]) | ((reg == RID["shin"]) & (not kit.get("highSocks", True)))
	if kit.get("pinstripes"):
		a = (regions[:, :, 1] / 255.0 * cloth)[:, :, None]
		out = out * (1 - a) + hexrgb(kit["pin"]) * a
	if kit.get("piping"):
		out[(regions[:, :, 2] == 255) & (reg != RID["skin"])] = hexrgb(kit["pipingColor"])
	if kit.get("sideStripe"):
		out[(regions[:, :, 2] == 128) & cloth] = hexrgb(kit["pipingColor"])
	if number is not None:
		pan = number_panel(number)
		s = np.clip((backm[:, :, 0] / 255.0 * pan.shape[1]).astype(int), 0, pan.shape[1] - 1)
		t = np.clip((backm[:, :, 1] / 255.0 * pan.shape[0]).astype(int), 0, pan.shape[0] - 1)
		m = np.where(backm[:, :, 2] > 0, pan[t, s], 0)
		out[m == 2] = hexrgb(kit.get("numberOutline", kit["number"]))
		out[m == 1] = hexrgb(kit["number"])
	return out.astype(np.uint8)


def dilate_into_gutters(tex, valid, rounds=6):
	"""Spread colours a few texels past each UV island so mip-mapping does not pull in black."""
	import cv2
	out, m = tex.copy(), valid.astype(np.uint8)
	for _ in range(rounds):
		big = cv2.dilate(out, np.ones((3, 3), np.uint8))
		grow = cv2.dilate(m, np.ones((3, 3), np.uint8))
		out[(grow > 0) & (m == 0)] = big[(grow > 0) & (m == 0)]
		m = grow
	return out
