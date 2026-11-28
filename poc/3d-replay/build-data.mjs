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

// POC physics: after the first landing, hop and roll to where the ball was fielded.
function bounceAndRoll(landing, landV, sprayDeg, toFt)
{
	const sp = (sprayDeg * Math.PI) / 180;
	const [t0, x0, y0] = landing;
	const d0 = Math.hypot(x0, y0);
	const gap = toFt - d0;
	if (gap < 3) return [];
	let vh = Math.hypot(landV[0], landV[1]) * 0.68;
	let vz = Math.abs(landV[2]) * 0.45;
	// Slow at a steady rate, eased so the ball still reaches the fielder moving.
	const decel = Math.min(14, (vh * vh - 12 * 12) / (2 * gap));
	const pts = [];
	let d = d0;
	let z = 0;
	let t = t0;
	const dt = 0.01;
	while (d < toFt && t - t0 < 8)
	{
		vh = Math.max(8, vh - decel * dt);
		d += vh * dt;
		vz -= G * dt;
		z += vz * dt;
		if (z < 0)
		{
			z = 0;
			vz = Math.abs(vz) * 0.5;
			if (vz < 2.5) vz = 0;
		}
		t += dt;
		pts.push([t, x0 + Math.sin(sp) * (d - d0), y0 + Math.cos(sp) * (d - d0), z]);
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
// Wall heights aren't in MLB's data. These are approximate published figures for the walls that
// differ most from the usual 8 ft; a real version needs a checked table for all 30 parks.
const WALLS = {
	BOS: (a) => (a < -18 ? 37 : a > 25 ? 4 : 10),
	COL: (a) => (a < -35 ? 13 : a < 4 ? 8 : a < 28 ? 16.5 : 14),
	HOU: (a) => (a < -25 ? 19 : 9),
	SF: (a) => (a > 22 ? 24 : 8),
	PIT: (a) => (a > 18 ? 21 : 6),
	MIN: (a) => (a > 20 ? 23 : 8),
	BAL: (a) => (a < -15 ? 8 : a > 20 ? 21 : 7),
	NYM: () => 8,
};
const wallHeight = (team, deg) => (WALLS[team] ? WALLS[team](deg) : 8);

// ---------------------------------------------------------------------------------------
// Parks.
const parkOf = { "776836": 19, "823823": 4169 };
const parks = {};
for (const id of [19, 4169])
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

	let hit = null;
	const last = ab.pitches.at(-1);
	if (last?.hitData && last.hitData.launchSpeed > 0)
	{
		const h = last.hitData;
		const rawSpray = (Math.atan2(h.coordinates.coordX - HC_X0, HC_Y0 - h.coordinates.coordY) * 180) / Math.PI;
		// The feed's hit coordinates are coarse; a ball the play calls fair is kept just inside the lines.
		const spray = /foul territory/.test(ab.result.description) ? rawSpray : Math.max(-44, Math.min(44, rawSpray));
		const fieldedFt = 2.5 * Math.hypot(h.coordinates.coordX - HC_X0, HC_Y0 - h.coordinates.coordY);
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
		let path = air.pts;
		let ending = "landed";
		if (AIR_OUTS.has(event))
		{
			// Caught: stop at glove height on the way down.
			const apexI = path.findIndex((q) => q[3] === Math.max(...path.map((r) => r[3])));
			const cut = path.findIndex((q, i) => i > apexI && q[3] < 5);
			if (cut > 0) path = path.slice(0, cut + 1);
			ending = "caught";
		}
		else if (!isHr)
		{
			const cross = path.findIndex((q) => Math.hypot(q[1], q[2]) >= fenceFt - 1.5);
			if (cross > 0)
			{
				// Reached the wall without being a home run: it hit the wall. Drop and kick back a little.
				path = path.slice(0, cross + 1);
				const [t0, x0, y0] = path.at(-1);
				let z0 = Math.min(path.at(-1)[3], wallFt - 1);
				path[path.length - 1] = [t0, x0, y0, z0];
				const d0 = Math.hypot(x0, y0);
				let vz = 0;
				let back = 22;
				let d = d0;
				let t = t0;
				while (t - t0 < 3 && back > 2)
				{
					vz -= G * 0.02;
					z0 += vz * 0.02;
					if (z0 < 0)
					{
						z0 = 0;
						vz = Math.abs(vz) * 0.4;
					}
					back *= 0.985;
					d -= back * 0.02;
					t += 0.02;
					path.push([t, (x0 / d0) * d, (y0 / d0) * d, z0]);
				}
				ending = "wall";
			}
			else
			{
				// The feed sometimes puts the fielded point short of the first bounce (its hit coordinates are
				// coarse). Then roll on to the usual depth of the infielder nearest that direction.
				const nearest = [[34, 106], [13, 150], [-13, 150], [-34, 108]].reduce((m, f) => (Math.abs(f[0] - spray) < Math.abs(m[0] - spray) ? f : m));
				const rollTo = fieldedFt > air.range + 15 ? fieldedFt : nearest[1];
				path = [...path, ...bounceAndRoll(path.at(-1), air.landV, spray, Math.min(rollTo, fenceFt - 3))];
				ending = "fielded";
			}
		}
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
			hang: round(air.hang, 2),
			apex: round(air.apex, 0),
			fitSpinRpm: Math.round(fit.spinRpm),
			modelFt: Math.round(air.range),
			path: pack(path, 90),
			duration: round(path.at(-1)[0], 2),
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
