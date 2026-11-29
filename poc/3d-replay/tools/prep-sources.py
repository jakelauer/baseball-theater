"""One-off prep for the 3D replay proof of concept (not production code).

Turns small downloads into the trimmed files under ../source/ that build-data.mjs reads:
  - OpenStreetMap map extracts, one per park (api.openstreetmap.org /api/0.6/map.json?bbox=..., ODbL)
  - one MLB Stats API call (teams with venue fieldInfo + location hydrated), facts only
  - Baseball Savant's search CSV for a game (statcast_search/csv?all=true&type=details&game_pk=...),
    read only for who stood at each position and the alignment category
Usage: python3 -I tools/prep-sources.py <dir holding osm-<park>.json, teams.json, savant-search-<gamePk>.csv>
"""
import csv, json, math, os, random, sys

src = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "source")
FT_PER_DEG = 111320 * 3.28084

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
venues.sort(key=lambda v: v["team"])
json.dump(venues, open(os.path.join(out, "venues.json"), "w"), indent="\t")
venue = lambda vid: next(v for v in venues if v["id"] == vid)


def load(name, lat0, lon0):
	d = json.load(open(os.path.join(src, f"osm-{name}.json")))
	nodes = {e["id"]: e for e in d["elements"] if e["type"] == "node"}
	ways = {e["id"]: e for e in d["elements"] if e["type"] == "way"}
	xy = lambda n: ((nodes[n]["lon"] - lon0) * FT_PER_DEG * math.cos(math.radians(lat0)), (nodes[n]["lat"] - lat0) * FT_PER_DEG)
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


def fit_plate(wall, dims, az0):
	"""Where the plate is, and which way the field points, so the mapped wall is MLB's published
	distance away down both lines and to dead centre. A coarse grid, then a shrinking random search."""
	target = [(-45, dims["leftLine"]), (0, dims["center"]), (45, dims["rightLine"])]

	def err(p):
		e = 0
		for ang, want in target:
			b = math.radians(p[2] + ang)
			e += ((ray(wall, (p[0], p[1]), (math.sin(b), math.cos(b))) or 999) - want) ** 2
		return e

	xs = [q[0] for q in wall]
	ys = [q[1] for q in wall]
	best, be = None, None
	for x in range(int(min(xs)), int(max(xs)), 8):
		for y in range(int(min(ys)), int(max(ys)), 8):
			for da in (-6, -3, 0, 3, 6):
				e = err([x, y, az0 + da])
				if be is None or e < be:
					best, be = [x, y, az0 + da], e
	random.seed(2)
	s = 6.0
	for it in range(30000):
		q = [best[0] + random.gauss(0, s), best[1] + random.gauss(0, s), best[2] + random.gauss(0, s / 8)]
		e = err(q)
		if e < be:
			best, be = q, e
		if it % 3000 == 2999:
			s *= 0.6
	return best, math.sqrt(be)


def to_field(plate, az_deg):
	"""East/north feet -> field feet: +y from the plate to centre field, +x to the first-base side (Statcast's axes)."""
	a = math.radians(az_deg)
	f = (math.sin(a), math.cos(a))
	r = (math.cos(a), -math.sin(a))

	def conv(p):
		v = (p[0] - plate[0], p[1] - plate[1])
		return [round(v[0] * r[0] + v[1] * r[1], 1), round(v[0] * f[0] + v[1] * f[1], 1)]

	return conv


parks = {"attribution": "© OpenStreetMap contributors, ODbL 1.0"}

# ---- Parks whose wall OpenStreetMap maps: the wall's way, and the other shapes worth keeping.
MAPPED = {
	19: ("col", 1024708758, {"grass": 25654510, "infieldDirt": 303534388, "infieldGrass": 301880095, "shell": 25654485}),
	3309: ("wsh", 67260403, {"infieldDirt": 165557818, "shell": 67260011}),
}
for vid, (name, wall_id, extras) in MAPPED.items():
	v = venue(vid)
	ways, xy = load(name, v["lat"], v["lon"])
	wall = [xy(n) for n in ways[wall_id]["nodes"]]
	best, res = fit_plate(wall, v["dims"], v["azimuth"])
	conv = to_field((best[0], best[1]), best[2])
	park = {"fit": {"azimuth": round(best[2], 2), "residualFt": round(res, 3)}, "boundary": [conv(p) for p in wall]}
	for key, wid in extras.items():
		park[key] = [conv(xy(n)) for n in ways[wid]["nodes"]]
	sections = []
	for w in ways.values():
		t = w.get("tags", {})
		if t.get("amenity") == "stadium_seating":
			sections.append({"level": int(t.get("level", 0)), "ref": t.get("name") or t.get("ref", ""), "pts": [conv(xy(n)) for n in w["nodes"]]})
	if sections:
		park["sections"] = sections
	parks[str(vid)] = park
	print(name, park["fit"], "sections", len(sections))

# ---- loanDepot park: OpenStreetMap maps only the building's outline, so the plate's place inside it
# is an estimate (on the field's axis through the outline's centre, 170 ft in from the back wall).
v = venue(4169)
ways, xy = load("mia", v["lat"], v["lon"])
shell = [xy(n) for n in ways[136979834]["nodes"]]
mx = sum(p[0] for p in shell[:-1]) / (len(shell) - 1)
my = sum(p[1] for p in shell[:-1]) / (len(shell) - 1)
a = math.radians(v["azimuth"])
f = (math.sin(a), math.cos(a))
back = ray(shell, (mx, my), (-f[0], -f[1]))
conv = to_field((mx - (back - 170) * f[0], my - (back - 170) * f[1]), v["azimuth"])
parks["4169"] = {"fit": {"azimuth": v["azimuth"], "plate": "estimated"}, "shell": [conv(p) for p in shell], "shellHeightFt": round(78.9 * 3.28084)}
json.dump(parks, open(os.path.join(out, "osm-parks.json"), "w"), separators=(",", ":"))

# ---- Who stood where: Savant's search CSV names the player at each position for every pitch, and
# the alignment category. It has no coordinates for them.
defense = {}
for game in ("776836", "823823"):
	path = os.path.join(src, f"savant-search-{game}.csv")
	if not os.path.exists(path):
		continue
	rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
	by_ab = {}
	for r in rows:
		ab = int(r["at_bat_number"]) - 1
		cur = by_ab.get(ab)
		if cur is None or int(r["pitch_number"]) > cur["pitch"]:
			by_ab[ab] = {
				"pitch": int(r["pitch_number"]),
				"fielders": {str(k): int(float(r[f"fielder_{k}"])) for k in range(2, 10) if r.get(f"fielder_{k}")},
				"infield": r.get("if_fielding_alignment") or None,
				"outfield": r.get("of_fielding_alignment") or None,
				"hitLocation": r.get("hit_location") or None,
				"batSpeed": float(r["bat_speed"]) if r.get("bat_speed") else None,
			}
	defense[game] = by_ab
json.dump(defense, open(os.path.join(out, "savant-defense.json"), "w"), separators=(",", ":"))
print("defense rows", {g: len(d) for g, d in defense.items()})
