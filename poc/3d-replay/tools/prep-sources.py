"""One-off prep for the 3D replay proof of concept (not production code).

Turns three small downloads into the trimmed files under ../source/ that build-data.mjs reads:
  - two OpenStreetMap map extracts (api.openstreetmap.org /api/0.6/map.json?bbox=..., ODbL)
  - one MLB Stats API call (teams with venue fieldInfo + location hydrated), facts only
Usage: python3 -I tools/prep-sources.py <dir holding osm-mia.json osm-col.json teams.json>
"""
import json, math, random, sys, os

src = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "source")
FT_PER_DEG = 111320 * 3.28084


def load(name, lat0, lon0):
	d = json.load(open(os.path.join(src, name)))
	nodes = {e["id"]: e for e in d["elements"] if e["type"] == "node"}
	ways = {e["id"]: e for e in d["elements"] if e["type"] == "way"}

	def xy(n):
		n = nodes[n]
		return ((n["lon"] - lon0) * FT_PER_DEG * math.cos(math.radians(lat0)), (n["lat"] - lat0) * FT_PER_DEG)

	return ways, xy


def ray(poly, o, d):
	"""Distance from o along unit d to the nearest edge of poly."""
	best = None
	for a, b in zip(poly, poly[1:]):
		ex, ey = b[0] - a[0], b[1] - a[1]
		den = d[0] * ey - d[1] * ex
		if abs(den) < 1e-9:
			continue
		t = ((a[0] - o[0]) * ey - (a[1] - o[1]) * ex) / den
		u = ((a[0] - o[0]) * d[1] - (a[1] - o[1]) * d[0]) / den
		if t > 0 and 0 <= u <= 1 and (best is None or t < best):
			best = t
	return best


def to_field(plate, az_deg):
	"""East/north feet -> field feet: +y from the plate to centre field, +x to the first-base side (Statcast's axes)."""
	a = math.radians(az_deg)
	f = (math.sin(a), math.cos(a))
	r = (math.cos(a), -math.sin(a))

	def conv(p):
		v = (p[0] - plate[0], p[1] - plate[1])
		return [round(v[0] * r[0] + v[1] * r[1], 1), round(v[0] * f[0] + v[1] * f[1], 1)]

	return conv


# ---- Coors Field: fit the plate and the field's bearing to OSM's mapped wall and the three published distances.
ways, xy = load("osm-col.json", 39.756042, -104.994136)
wall = [xy(n) for n in ways[1024708758]["nodes"]]
infield = [xy(n) for n in ways[301880095]["nodes"]]
cx = sum(p[0] for p in infield[:-1]) / (len(infield) - 1)
cy = sum(p[1] for p in infield[:-1]) / (len(infield) - 1)
target = [(-45, 347), (0, 415), (45, 350)]


def err(p):
	e = 0
	for ang, want in target:
		b = math.radians(p[2] + ang)
		e += ((ray(wall, (p[0], p[1]), (math.sin(b), math.cos(b))) or 999) - want) ** 2
	return e


random.seed(1)
best = [cx - 63.6 * math.sin(math.radians(4)), cy - 63.6 * math.cos(math.radians(4)), 4.0]
be, s = err(best), 8.0
for it in range(40000):
	q = [best[0] + random.gauss(0, s), best[1] + random.gauss(0, s), best[2] + random.gauss(0, s / 8)]
	e = err(q)
	if e < be:
		best, be = q, e
	if it % 4000 == 3999:
		s *= 0.6
conv = to_field((best[0], best[1]), best[2])
poly = lambda wid: [conv(xy(n)) for n in ways[wid]["nodes"]]
sections = []
for w in ways.values():
	t = w.get("tags", {})
	if t.get("amenity") == "stadium_seating":
		sections.append({"level": int(t.get("level", 0)), "ref": t.get("name") or t.get("ref", ""), "pts": [conv(xy(n)) for n in w["nodes"]]})
coors = {
	"fit": {"azimuth": round(best[2], 2), "residualFt": round(math.sqrt(be), 3), "infieldCentroidFromPlateFt": round(math.hypot(cx - best[0], cy - best[1]), 1)},
	"boundary": poly(1024708758),
	"grass": poly(25654510),
	"infieldDirt": poly(303534388),
	"infieldGrass": poly(301880095),
	"shell": poly(25654485),
	"shellInner": poly(318760843),
	"dugouts": [poly(301901740), poly(301901741)],
	"sections": sections,
}

# ---- loanDepot park: OSM maps only the building's outline, so the plate's place inside it is an estimate
# (on the field's axis through the outline's centre, 170 ft in from the back wall).
ways, xy = load("osm-mia.json", 25.77796236, -80.21951795)
shell = [xy(n) for n in ways[136979834]["nodes"]]
mx = sum(p[0] for p in shell[:-1]) / (len(shell) - 1)
my = sum(p[1] for p in shell[:-1]) / (len(shell) - 1)
a = math.radians(128)
f = (math.sin(a), math.cos(a))
back = ray(shell, (mx, my), (-f[0], -f[1]))
plate = (mx - (back - 170) * f[0], my - (back - 170) * f[1])
conv = to_field(plate, 128)
miami = {"fit": {"azimuth": 128, "plate": "estimated"}, "shell": [conv(p) for p in shell], "shellHeightFt": round(78.9 * 3.28084)}

json.dump({"attribution": "© OpenStreetMap contributors, ODbL 1.0", "19": coors, "4169": miami}, open(os.path.join(out, "osm-parks.json"), "w"), separators=(",", ":"))

# ---- Venue facts for all 30 parks.
teams = json.load(open(os.path.join(src, "teams.json")))["teams"]
venues = []
for t in teams:
	v = t["venue"]
	loc = v.get("location", {})
	fi = v.get("fieldInfo", {})
	venues.append({
		"id": v["id"], "name": v["name"], "team": t["abbreviation"],
		"lat": loc.get("defaultCoordinates", {}).get("latitude"), "lon": loc.get("defaultCoordinates", {}).get("longitude"),
		"azimuth": loc.get("azimuthAngle"), "elevationFt": loc.get("elevation"),
		"roof": fi.get("roofType"), "turf": fi.get("turfType"),
		"dims": {k: fi.get(k) for k in ("leftLine", "left", "leftCenter", "center", "rightCenter", "right", "rightLine") if fi.get(k)},
	})
json.dump(sorted(venues, key=lambda v: v["team"]), open(os.path.join(out, "venues.json"), "w"), indent="\t")
print("coors fit", coors["fit"], "sections", len(sections), "miami plate", plate)
