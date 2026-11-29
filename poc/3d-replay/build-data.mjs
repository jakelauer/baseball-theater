// Proof of concept only: bakes real at-bats from BT's recorded fixtures into poc/3d-replay/index.html.
//
//   node --experimental-strip-types poc/3d-replay/build-data.mjs
//
// Pitch flight comes from BT's own domain code (`pitchFlight` in packages/domain, the one
// implementation ADR-025 asks for). Everything a production version would move into
// packages/domain is marked "POC physics" below: the batted-ball drag model, the fence
// interpolation and the park-by-park what-if.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { pitchFlight, pitchPositionAt, releaseTime, timeToPlate, PLATE_FRONT_Y_FT } from "../../packages/domain/src/coordinates.ts";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));
const round = (v, d = 2) => Math.round(v * 10 ** d) / 10 ** d;

const venues = readJson(join(here, "source/venues.json"));
const osm = readJson(join(here, "source/osm-parks.json"));
const weather = readJson(join(here, "source/weather.json"));
const ai = readJson(join(here, "source/ai-samples.json"));
const defense = readJson(join(here, "source/savant-defense.json"));

// ---------------------------------------------------------------------------------------
// Which at-bats the demo carries: [gamePk, atBatIndex, short label].
const PICKS = [
	["776836", 84, "Home run off a 53 mph eephus"],
	["776836", 60, "Ten-pitch strikeout"],
	["776836", 41, "Triple off the wall"],
	["776836", 34, "108 mph ground ball"],
	["823823", 64, "442 ft home run"],
	["823823", 17, "Four-pitch strikeout"],
	["823823", 69, "Strike three by challenge"],
	["823823", 3, "Double-play grounder"],
	["823823", 73, "Double off the wall"],
	["823823", 55, "77° pop-up"],
	["744834", 55, "407 ft home run to right centre"],
	["744834", 14, "384 ft fly out to the track"],
];

// ---------------------------------------------------------------------------------------
// POC physics: air.
const G = 32.174;
const MPH = 1.46667;
/** Air density in kg/m^3 from pressure (hPa), temperature (F) and relative humidity (%). */
function airDensity(pressureHpa, tempF, rhPct)
{
	const T = ((tempF - 32) * 5) / 9 + 273.15;
	const tc = T - 273.15;
	const pv = (rhPct / 100) * 6.1078 * 10 ** ((7.5 * tc) / (tc + 237.3)) * 100;
	const pd = pressureHpa * 100 - pv;
	return pd / (287.058 * T) + pv / (461.495 * T);
}
/** Standard-atmosphere pressure (hPa) at an elevation in feet. */
const standardPressure = (elevFt) => 1013.25 * (1 - 2.25577e-5 * elevFt * 0.3048) ** 5.25588;
/** Drag/lift constant K = rho*A/(2m), per foot, for a baseball (5.125 oz, 9.125 in around). */
const kPerFt = (rho) => ((rho * 0.004262) / (2 * 0.1453)) * 0.3048;
const BALL_R_FT = 0.1208;

// POC physics: batted ball. Drag plus backspin lift, with the coefficients of Alan Nathan's public
// trajectory calculator (Cd = 0.3008 + 0.0292 per 1000 rpm; Cl = 1.12 S / (0.583 + 2.333 S); spin
// fading with a ~25 s time constant), integrated in 5 ms steps. `spinRpm` is backspin (negative is
// topspin); sidespin is ignored. `cdScale` scales the drag (1 is Nathan's; 0 with rho 0 is a vacuum).
function flyBall({ start, speedMph, launchDeg, sprayDeg, spinRpm, cdScale = 1, rho, wind = [0, 0] })
{
	const K = kPerFt(rho);
	const la = (launchDeg * Math.PI) / 180;
	const sp = (sprayDeg * Math.PI) / 180;
	const v0 = speedMph * MPH;
	let [x, y, z] = start;
	let vx = v0 * Math.cos(la) * Math.sin(sp);
	let vy = v0 * Math.cos(la) * Math.cos(sp);
	let vz = v0 * Math.sin(la);
	const omega0 = (spinRpm * 2 * Math.PI) / 60;
	const cd0 = (0.3008 + 0.0292 * Math.abs(spinRpm) / 1000) * cdScale;
	const tau = (25 * 146.7) / v0;
	const dt = 0.005;
	const pts = [[0, x, y, z]];
	let t = 0;
	let apex = z;
	while (z > 0 && t < 12)
	{
		const rx = vx - wind[0];
		const ry = vy - wind[1];
		const v = Math.hypot(rx, ry, vz);
		const vh = Math.hypot(rx, ry) || 1e-9;
		const omega = omega0 * Math.exp(-t / tau);
		const cd = cd0;
		const S = (BALL_R_FT * Math.abs(omega)) / v;
		const cl = (Math.sign(omega) * 1.12 * S) / (0.583 + 2.333 * S);
		// Lift is at right angles to the velocity, in the vertical plane of flight.
		const lx = (-vz * rx) / vh;
		const ly = (-vz * ry) / vh;
		const lz = vh;
		const ax = -K * cd * v * rx + K * cl * v * lx;
		const ay = -K * cd * v * ry + K * cl * v * ly;
		const az = -G - K * cd * v * vz + K * cl * v * lz;
		vx += ax * dt;
		vy += ay * dt;
		vz += az * dt;
		x += vx * dt;
		y += vy * dt;
		z += vz * dt;
		t += dt;
		apex = Math.max(apex, z);
		pts.push([t, x, y, z]);
	}
	// Land exactly on the ground between the last two steps.
	const a = pts.at(-2);
	const b = pts.at(-1);
	const f = a[3] / (a[3] - b[3] || 1);
	const land = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, 0];
	pts[pts.length - 1] = land;
	return { pts, range: Math.hypot(land[1], land[2]), hang: land[0], apex, landV: [vx, vy, vz] };
}

/**
 * The backspin that makes the model land where Statcast says the ball would have landed. Spin is
 * the model's one free knob: MLB publishes exit speed, launch angle, direction and distance, but
 * not the batted ball's spin. Scans the plausible range (more backspin carries a fly ball farther
 * but pulls a pop-up back), refines the nearest crossing, and reports what distance it reached.
 */
function calibrate(base, targetFt)
{
	const rangeAt = (spinRpm) => flyBall({ ...base, spinRpm }).range;
	const grid = [];
	for (let s = -3000; s <= 5000; s += 250) grid.push([s, rangeAt(s)]);
	// Prefer the crossing nearest a typical 1,800 rpm of backspin.
	let best = null;
	for (let i = 0; i < grid.length - 1; i++)
	{
		const [s0, r0] = grid[i];
		const [s1, r1] = grid[i + 1];
		if ((r0 - targetFt) * (r1 - targetFt) > 0) continue;
		let lo = s0;
		let hi = s1;
		for (let k = 0; k < 30; k++)
		{
			const m = (lo + hi) / 2;
			if ((rangeAt(m) - targetFt) * (r0 - targetFt) > 0) lo = m;
			else hi = m;
		}
		const s = (lo + hi) / 2;
		if (best === null || Math.abs(s - 1800) < Math.abs(best - 1800)) best = s;
	}
	if (best === null) best = grid.reduce((a, g) => (Math.abs(g[1] - targetFt) < Math.abs(a[1] - targetFt) ? g : a))[0];
	return { spinRpm: best };
}

// After the modelled flight ends, the only thing known is where the ball was fielded. This joins the
// two with a straight run along the ground, slowing down; it is drawn as a guess, not as a path.
function groundTo(from, to, startSpeed)
{
	const [t0, x0, y0, z0] = from;
	const dist = Math.hypot(to[0] - x0, to[1] - y0);
	if (dist < 3) return [];
	const duration = dist / Math.max(18, startSpeed * 0.55);
	const pts = [];
	for (let i = 1; i <= 24; i++)
	{
		const u = i / 24;
		// Ease out: fast at first, slower at the end.
		const e = 1 - (1 - u) * (1 - u);
		pts.push([t0 + duration * u, x0 + (to[0] - x0) * e, y0 + (to[1] - y0) * e, Math.max(0, z0 * (1 - u * 4))]);
	}
	return pts;
}

/** Thin a dense path to about `n` points, always keeping the ends. */
function thin(pts, n)
{
	if (pts.length <= n) return pts;
	const out = [];
	for (let i = 0; i < n; i++) out.push(pts[Math.round((i * (pts.length - 1)) / (n - 1))]);
	return out;
}
const pack = (pts, n) => thin(pts, n).map(([t, x, y, z]) => [round(t, 3), round(x, 2), round(y, 2), round(z, 2)]);

// ---------------------------------------------------------------------------------------
// POC physics: fences. The Stats API gives up to seven distances; where each marker sits on the
// wall isn't published, so these angles are the usual convention and the curve between is a guess.
const DIM_ANGLES = { leftLine: -45, left: -33.75, leftCenter: -22.5, center: 0, rightCenter: 22.5, right: 33.75, rightLine: 45 };
function fenceFromDims(dims)
{
	const knots = Object.entries(DIM_ANGLES).filter(([k]) => dims[k]).map(([k, a]) => [a, dims[k]]);
	return (deg) =>
	{
		const a = Math.max(-45, Math.min(45, deg));
		let i = 0;
		while (i < knots.length - 2 && a > knots[i + 1][0]) i++;
		const p0 = knots[Math.max(0, i - 1)];
		const p1 = knots[i];
		const p2 = knots[i + 1];
		const p3 = knots[Math.min(knots.length - 1, i + 2)];
		const u = (a - p1[0]) / (p2[0] - p1[0]);
		// Catmull-Rom through the published distances.
		return 0.5 * (2 * p1[1] + (p2[1] - p0[1]) * u + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * u * u + (3 * p1[1] - p0[1] - 3 * p2[1] + p3[1]) * u * u * u);
	};
}
/** Distance from the plate to a mapped outline along a spray angle (OpenStreetMap's wall, where it is mapped). */
function fenceFromOutline(poly)
{
	return (deg) =>
	{
		const a = (deg * Math.PI) / 180;
		const d = [Math.sin(a), Math.cos(a)];
		let best = null;
		for (let i = 0; i < poly.length - 1; i++)
		{
			const p = poly[i];
			const q = poly[i + 1];
			const ex = q[0] - p[0];
			const ey = q[1] - p[1];
			const den = d[0] * ey - d[1] * ex;
			if (Math.abs(den) < 1e-9) continue;
			const t = (p[0] * ey - p[1] * ex) / den;
			const u = (p[0] * d[1] - p[1] * d[0]) / den;
			if (t > 0 && u >= 0 && u <= 1 && (best === null || t < best)) best = t;
		}
		return best;
	};
}
// Wall heights aren't in MLB's data, and no open source I could reach lists them (Wikipedia
// answered 429, so it was not asked again). These are published figures as recalled, not checked
// against a source in this session; `WALL_NOTES` says so on the page for the parks it draws.
const WALLS = {
	BOS: (a) => (a < -18 ? 37 : a > 25 ? 4 : 10),
	COL: (a) => (a < -35 ? 13 : a < 4 ? 8 : 16.5),
	HOU: (a) => (a < -25 ? 19 : 9),
	SF: (a) => (a > 22 ? 24 : 8),
	PIT: (a) => (a > 18 ? 21 : 6),
	MIN: (a) => (a > 20 ? 23 : 8),
	BAL: (a) => (a < -15 ? 8 : a > 20 ? 21 : 7),
	WSH: (a) => (a > 14 ? 14 : 8),
	MIA: () => 7,
};
const wallHeight = (team, deg) => (WALLS[team] ? WALLS[team](deg) : 8);
const WALL_NOTES = {
	19: { heights: "13 ft by the left-field line, 8 ft from left to centre, 16.5 ft from right centre to the right-field line (the bullpen fence and the scoreboard wall)", heightConfidence: "Medium: published figures from memory, not checked this session" },
	3309: { heights: "8 ft in left and centre, 14 ft in right (the scoreboard wall)", heightConfidence: "Low: from memory, and where the tall section starts is a guess" },
	4169: { heights: "7 ft all the way round", heightConfidence: "Low: from memory; the walls were lowered and moved in more than once" },
};

// ---------------------------------------------------------------------------------------
// Parks.
const parkOf = { "776836": 19, "823823": 4169, "744834": 3309 };
const parks = {};
for (const id of [19, 3309, 4169])
{
	const v = venues.find((x) => x.id === id);
	const w = weather[id];
	const o = osm[id];
	const fence = o.boundary ? fenceFromOutline(o.boundary) : fenceFromDims(v.dims);
	const fenceLine = [];
	for (let a = -45; a <= 45; a += 1.5) fenceLine.push([a, round(fence(a), 1), wallHeight(v.team, a)]);
	parks[id] = {
		...v,
		azimuth: o.fit.azimuth,
		fenceSource: o.boundary ? "OpenStreetMap's mapped wall, fitted to MLB's three published distances" : "a curve through MLB's five published distances",
		walls: {
			line: o.boundary ? `The wall as OpenStreetMap maps it, placed so it is MLB's published distance from the plate down both lines and to centre (fit within ${o.fit.residualFt} ft)` : "A smooth curve through the five distances MLB publishes; OpenStreetMap does not map this park's field",
			lineConfidence: o.boundary ? "High for the shape; as good as the mapper's tracing (a few feet)" : "Low: right at five points, a guess between them",
			...WALL_NOTES[id],
		},
		fenceLine,
		weather: w,
		rho: round(airDensity(w.pressureHpa, w.tempF, w.humidityPct), 4),
		osm: o,
		fence,
	};
}
// For the "same swing, every park" table: still air at 70 F, each park's own altitude.
const allParks = venues.map((v) => ({
	team: v.team,
	name: v.name,
	elevationFt: v.elevationFt,
	rho: airDensity(standardPressure(v.elevationFt), 70, 50),
	fence: v.id === 19 ? parks[19].fence : fenceFromDims(v.dims),
}));

// MLB's own "home run in how many parks" figure, where BT has Savant's game feed for the game.
const savantHr = {};
for (const g of ["823823"])
{
	const feed = readJson(join(root, `fixtures/raw/savant-gf-${g}.json`));
	for (const r of feed.exit_velocity ?? []) if (r.contextMetrics?.homeRunBallparks !== undefined) savantHr[r.play_id] = r.contextMetrics.homeRunBallparks;
}

// ---------------------------------------------------------------------------------------
// At-bats.
const HC_X0 = 125.42;
const HC_Y0 = 198.27;
const AIR_OUTS = new Set(["Flyout", "Lineout", "Pop Out", "Sac Fly"]);

/** What a pitch would have done with no spin: gravity and drag only, from the same release. */
function noSpinPath(c, tRel, tEnd)
{
	const tm = (tRel + tEnd) / 2;
	const v = [c.vx0 + c.ax * tm, c.vy0 + c.ay * tm, c.vz0 + c.az * tm];
	const vn = Math.hypot(...v);
	const u = v.map((q) => q / vn);
	const nonG = [c.ax, c.ay, c.az + G];
	const along = nonG[0] * u[0] + nonG[1] * u[1] + nonG[2] * u[2];
	const a = [along * u[0], along * u[1], along * u[2] - G];
	const p0 = pitchPositionAt(tRel, c);
	const v0 = [c.vx0 + c.ax * tRel, c.vy0 + c.ay * tRel, c.vz0 + c.az * tRel];
	const tp = timeToPlate({ y0: p0.y, vy0: v0[1], ay: a[1] }, PLATE_FRONT_Y_FT);
	const pts = [];
	for (let i = 0; i <= 16; i++)
	{
		const t = (tp * i) / 16;
		pts.push([round(t, 3), round(p0.x + v0[0] * t + 0.5 * a[0] * t * t, 2), round(p0.y + v0[1] * t + 0.5 * a[1] * t * t, 2), round(p0.z + v0[2] * t + 0.5 * a[2] * t * t, 2)]);
	}
	return pts;
}

const atBats = [];
for (const [gamePk, index, label] of PICKS)
{
	const game = readJson(join(root, `fixtures/game-${gamePk}.json`));
	const plays = readJson(join(root, `fixtures/plays-${gamePk}.json`));
	const ab = plays[index];
	const park = parks[parkOf[gamePk]];
	// This pitcher's own averages by pitch type in this game: where he usually put it, how hard.
	const norms = {};
	for (const other of plays)
	{
		if (other.matchup.pitcher.id !== ab.matchup.pitcher.id) continue;
		for (const p of other.pitches)
		{
			if (!p.pitchData || !p.details.type) continue;
			const n = (norms[p.details.type] ??= { n: 0, px: 0, pz: 0, mph: 0 });
			n.n++;
			n.px += p.pitchData.coordinates.pX;
			n.pz += p.pitchData.coordinates.pZ;
			n.mph += p.pitchData.startSpeed;
		}
	}
	const pitches = ab.pitches.filter((p) => p.pitchData).map((p) =>
	{
		const d = p.pitchData;
		const c = d.coordinates;
		const flight = pitchFlight(d, 32);
		const tRel = releaseTime(c, d.extension) ?? 0;
		const tEnd = flight.at(-1).t;
		const norm = norms[p.details.type];
		return {
			n: p.pitchNumber,
			type: p.details.type,
			name: p.details.typeDescription,
			call: p.details.callDescription,
			after: `${p.count.balls}-${p.count.strikes}`,
			inPlay: p.details.isInPlay,
			startTime: p.startTime,
			mph: d.startSpeed,
			endMph: d.endSpeed,
			spin: d.breaks?.spinRate ?? null,
			breakH: d.breaks?.breakHorizontal ?? null,
			breakV: d.breaks?.breakVertical ?? null,
			ivb: round(c.pfxZ, 1),
			pX: round(c.pX, 3),
			pZ: round(c.pZ, 3),
			zone: d.zone,
			szTop: round(d.strikeZoneTop, 2),
			szBot: round(d.strikeZoneBottom, 2),
			extension: d.extension === null ? null : round(d.extension, 1),
			// Times start at release.
			flight: flight.map((q) => [round(q.t - tRel, 3), round(q.x, 2), round(q.y, 2), round(q.z, 2)]),
			noSpin: noSpinPath(c, tRel, tEnd),
			norm: norm.n >= 3 ? { n: norm.n, pX: round(norm.px / norm.n, 2), pZ: round(norm.pz / norm.n, 2), mph: round(norm.mph / norm.n, 1) } : null,
		};
	});

	// Who stood at each position (Savant's search CSV, where the demo has it) and the alignment label.
	const def = defense[gamePk]?.[index] ?? null;
	const names = {};
	for (const side of ["home", "away"]) for (const list of ["batting", "pitching"]) for (const pl of game.boxscore?.teams?.[side]?.[list] ?? []) names[pl.id] = pl.lastName ?? pl.fullName;
	const POSN = { 2: "C", 3: "1B", 4: "2B", 5: "3B", 6: "SS", 7: "LF", 8: "CF", 9: "RF" };
	const fielders = def ? Object.fromEntries(Object.entries(def.fielders).map(([k, id]) => [POSN[k], names[id] ?? null])) : null;
	let hit = null;
	const last = ab.pitches.at(-1);
	if (last?.hitData && last.hitData.launchSpeed > 0)
	{
		const h = last.hitData;
		const rawSpray = (Math.atan2(h.coordinates.coordX - HC_X0, HC_Y0 - h.coordinates.coordY) * 180) / Math.PI;
		// The feed's hit coordinates are coarse; a ball the play calls fair is kept just inside the lines.
		const spray = /foul territory/.test(ab.result.description) ? rawSpray : Math.max(-44, Math.min(44, rawSpray));
		const fieldedFt = 2.5 * Math.hypot(h.coordinates.coordX - HC_X0, HC_Y0 - h.coordinates.coordY);
		const sprayRad = (spray * Math.PI) / 180;
		const dirX = Math.sin(sprayRad);
		const dirY = Math.cos(sprayRad);
		const pc = last.pitchData.coordinates;
		const w = park.weather;
		// Wind as a vector in field axes (it blows *from* windFromDeg, a compass bearing).
		const blowTo = ((w.windFromDeg + 180 - park.azimuth) * Math.PI) / 180;
		const wind = [Math.sin(blowTo) * w.windMph * MPH, Math.cos(blowTo) * w.windMph * MPH];
		const base = { start: [pc.pX, PLATE_FRONT_Y_FT, pc.pZ], speedMph: h.launchSpeed, launchDeg: h.launchAngle, sprayDeg: spray, rho: park.rho, wind };
		const fit = calibrate(base, h.totalDistance);
		const air = flyBall({ ...base, ...fit });
		const event = ab.result.event;
		const isHr = event === "Home Run";
		const fenceFt = park.fence(spray);
		const wallFt = wallHeight(park.team, spray);
		// Measured: where the feed says the ball was fielded (never beyond the wall it did not clear).
		// A ground ball's fielded point that is nearer than its measured first bounce contradicts the
		// better measurement, so it is not drawn (the feed's hit coordinates are coarse).
		const fieldedConflict = !isHr && !AIR_OUTS.has(event) && fieldedFt < h.totalDistance - 3 && h.launchAngle < 8;
		const fieldedAt = isHr || fieldedConflict ? null : [dirX * Math.min(fieldedFt, fenceFt - 2), dirY * Math.min(fieldedFt, fenceFt - 2)];
		let path = air.pts;
		let after = [];
		let ending = "landed";
		if (AIR_OUTS.has(event))
		{
			// Caught: the modelled arc stops where it reaches the measured catch spot on the way down,
			// or at glove height if it never gets that far.
			const apexI = path.findIndex((q) => q[3] === Math.max(...path.map((r) => r[3])));
			const atSpot = path.findIndex((q, i) => i > apexI && Math.hypot(q[1], q[2]) >= fieldedFt && q[3] < 9);
			const atGlove = path.findIndex((q, i) => i > apexI && q[3] < 5);
			const cutAt = atSpot > 0 && (atGlove < 0 || atSpot <= atGlove) ? atSpot : atGlove;
			if (cutAt > 0) path = path.slice(0, cutAt + 1);
			ending = "caught";
		}
		else if (!isHr)
		{
			const cross = path.findIndex((q) => Math.hypot(q[1], q[2]) >= fenceFt - 1.5);
			if (cross > 0)
			{
				// Reached the wall without being a home run, so it hit the wall. What it did next is not
				// measured: only where it was picked up is.
				path = path.slice(0, cross + 1);
				const end = path.at(-1);
				path[path.length - 1] = [end[0], end[1], end[2], Math.min(end[3], wallFt - 1)];
				if (fieldedAt) after = groundTo(path.at(-1), fieldedAt, 45);
				ending = "wall";
			}
			else
			{
				if (fieldedAt) after = groundTo(path.at(-1), fieldedAt, Math.hypot(air.landV[0], air.landV[1]));
				ending = "fielded";
			}
		}
		// Who the play says handled it, from the feed's own description.
		const POS = { pitcher: "P", catcher: "C", "first baseman": "1B", "second baseman": "2B", "third baseman": "3B", shortstop: "SS", "left fielder": "LF", "center fielder": "CF", "right fielder": "RF" };
		const named = [...ab.result.description.matchAll(/(pitcher|catcher|first baseman|second baseman|third baseman|shortstop|left fielder|center fielder|right fielder) ((?:[A-ZÀ-Þ][\p{L}'.-]*)(?: (?:[A-ZÀ-Þ][\p{L}'.-]*|de|De|la|La))*)/gu)].map((m) => ({ pos: POS[m[1]], name: m[2].split(". ")[0].replace(/\.$/, "") }));
		// The same swing in every park: still 70 F air at each park's altitude, its own fence.
		const perPark = allParks.map((p) =>
		{
			const sim = flyBall({ ...base, ...fit, rho: p.rho, wind: [0, 0] });
			const f = p.fence(spray);
			const atFence = sim.pts.find((q) => Math.hypot(q[1], q[2]) >= f);
			const wallH = wallHeight(p.team, spray);
			return { team: p.team, name: p.name, elev: p.elevationFt, carry: Math.round(sim.range), fence: Math.round(f), wall: wallH, clears: atFence ? round(atFence[3] - wallH, 0) : null, out: !!atFence && atFence[3] > wallH };
		});
		// And drawn in full in the other demo park's air, for the ghost arc.
		const otherId = park.id === 19 ? 4169 : 19;
		const other = flyBall({ ...base, ...fit, rho: parks[otherId].rho, wind: [0, 0] });
		const vacuum = flyBall({ ...base, spinRpm: 0, cdScale: 0, rho: 0, wind: [0, 0] });
		hit = {
			ev: h.launchSpeed,
			la: h.launchAngle,
			distance: h.totalDistance,
			trajectory: h.trajectory,
			spray: round(spray, 1),
			fieldedFt: Math.round(fieldedFt),
			fenceFt: Math.round(fenceFt),
			wallFt,
			isHr,
			ending,
			landingAt: [round(dirX * h.totalDistance, 1), round(dirY * h.totalDistance, 1)],
			fieldedAt: fieldedAt && fieldedAt.map((q) => round(q, 1)),
			fieldedRawFt: Math.round(fieldedFt),
			fieldedConflict,
			fieldedBy: named[0] ?? null,
			handledBy: named,
			mlbHrParks: savantHr[last.playId] ?? null,
			batSpeed: def?.batSpeed ?? null,
			hang: round(air.hang, 2),
			apex: round(air.apex, 0),
			fitSpinRpm: Math.round(fit.spinRpm),
			modelFt: Math.round(air.range),
			path: pack(path, 90),
			after: pack(after, 25),
			otherPark: { id: otherId, carry: Math.round(other.range), path: pack(other.pts, 40) },
			vacuumFt: Math.round(vacuum.range),
			perPark,
			outIn: perPark.filter((p) => p.out).length,
		};
	}

	atBats.push({
		id: `${gamePk}-${index}`,
		label,
		park: parkOf[gamePk],
		date: game.officialDate,
		away: game.teams.away.abbreviation,
		home: game.teams.home.abbreviation,
		inning: ab.about.inning,
		half: ab.about.halfInning,
		batter: ab.matchup.batter.fullName,
		pitcher: ab.matchup.pitcher.fullName,
		batSide: ab.matchup.batSide,
		pitchHand: ab.matchup.pitchHand,
		event: ab.result.event,
		description: ab.result.description,
		score: `${game.teams.away.abbreviation} ${ab.result.awayScore}, ${game.teams.home.abbreviation} ${ab.result.homeScore}`,
		challenge: ab.challenge ?? null,
		fielders,
		alignment: def ? { infield: def.infield, outfield: def.outfield } : null,
		pitches,
		hit,
		ai: ai[`${gamePk}-${index}`] ?? null,
	});
}

for (const p of Object.values(parks)) delete p.fence;
const data = { builtFrom: "fixtures/plays-*.json, fixtures/game-*.json, source/*.json", parks, atBats };
const json = JSON.stringify(data);
const page = readFileSync(join(here, "page.src.html"), "utf8");
if (!page.includes("/*__BT_DATA__*/")) throw new Error("page.src.html lost its data marker");
writeFileSync(join(here, "index.html"), page.replace("/*__BT_DATA__*/", () => json.replace(/</g, "\\u003c")));
console.log(`index.html: ${(Buffer.byteLength(page) + json.length) / 1000 | 0} KB (data ${(json.length / 1000) | 0} KB)`);
for (const a of atBats)
{
	const h = a.hit;
	console.log(a.id.padEnd(11), a.event.padEnd(18), `${a.pitches.length}p`, h ? `${h.ev}mph ${h.la}deg ${h.distance}ft spray ${h.spray} | fit spin ${h.fitSpinRpm} model ${h.modelFt}ft hang ${h.hang}s apex ${h.apex} ${h.ending} fence ${h.fenceFt} | other park ${h.otherPark.carry} | out in ${h.outIn}/30 | vacuum ${h.vacuumFt}` : "");
}
