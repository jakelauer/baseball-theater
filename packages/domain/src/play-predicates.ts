/**
 * The one reading of what a play and a batted ball count as (S233 AC 1; ADR-025): every story that counts plays (the
 * live batter line, BT's own player facts, S230's results by pitch type) asks these, so a plate appearance, an at-bat,
 * a strikeout or a hard-hit ball means the same thing everywhere BT counts one. Each reads MLB's `eventType` code for
 * the play (`result.eventType`) or the pitch's own fields, never a model's output.
 */
import type { AtBat, PitchEvent } from "./plays.js";

/** A play that ends on a runner, not the batter (caught stealing, pickoff, a wild pitch that ends the inning…): no plate appearance at all. */
const RUNNER_EVENT = /^(caught_stealing|pickoff|stolen_base|wild_pitch|passed_ball|balk|other_advance|defensive_indiff|runner_)/;

/** Plate appearances that are not at-bats under MLB's scoring rules: walks, hit-by-pitch, catcher's interference and sacrifices. */
const NOT_AT_BAT_EVENTS: ReadonlySet<string> = new Set([
	"walk", "intent_walk", "hit_by_pitch", "catcher_interf",
	"sac_fly", "sac_bunt", "sac_fly_double_play", "sac_bunt_double_play",
]);

/** MLB's strikeout codes: one batter out, or the double and triple plays a strikeout starts. */
const STRIKEOUT_EVENTS: ReadonlySet<string> = new Set(["strikeout", "strikeout_double_play", "strikeout_triple_play"]);

/** MLB's walk codes. Intentional walks count, as MLB's season walk totals count them. */
const WALK_EVENTS: ReadonlySet<string> = new Set(["walk", "intent_walk"]);

/** The bases each kind of hit is worth. */
const HIT_BASES: ReadonlyMap<string, number> = new Map([["single", 1], ["double", 2], ["triple", 3], ["home_run", 4]]);

/**
 * Statcast's published definition of a hard-hit ball: a batted ball leaving the bat at 95 mph or more. BT reads it from
 * the pitch's own `launchSpeed`, not MLB's per-at-bat `hardHit` flag, so every batted ball is judged by the same line.
 */
export const HARD_HIT_MIN_MPH = 95;

/** A play as the predicates read it: whether it is finished, and how it ended. */
type PlayResult = Pick<AtBat, "result">;

/** Whether the play is a batter's plate appearance: a finished at-bat whose last event isn't a runner's (caught stealing ends none). */
export function isPlateAppearance(play: Pick<AtBat, "about" | "result">): boolean
{
	return play.about.isComplete && !RUNNER_EVENT.test(play.result.eventType);
}

/** Whether the plate appearance is an at-bat: not a walk, hit-by-pitch, sacrifice or catcher's interference. */
export function isAtBat(play: Pick<AtBat, "about" | "result">): boolean
{
	return isPlateAppearance(play) && !NOT_AT_BAT_EVENTS.has(play.result.eventType);
}

/** Whether the play ended in a strikeout (a strikeout double or triple play included). */
export function isStrikeout(play: PlayResult): boolean
{
	return STRIKEOUT_EVENTS.has(play.result.eventType);
}

/** Whether the play ended in a walk, intentional walks included. */
export function isWalk(play: PlayResult): boolean
{
	return WALK_EVENTS.has(play.result.eventType);
}

/** Whether the play ended in a hit: a single, double, triple or home run. */
export function isHit(play: PlayResult): boolean
{
	return HIT_BASES.has(play.result.eventType);
}

/** The bases the play's hit was worth, 1 to 4; 0 when it wasn't a hit. */
export function totalBases(play: PlayResult): number
{
	return HIT_BASES.get(play.result.eventType) ?? 0;
}

/** Whether the pitch was put in play with a measured launch speed: a ball in play MLB didn't track is no batted ball here. */
export function isBattedBall(pitch: Pick<PitchEvent, "details" | "hitData">): boolean
{
	return pitch.details.isInPlay && pitch.hitData !== null && Number.isFinite(pitch.hitData.launchSpeed);
}

/** Whether the pitch was a batted ball hit at {@link HARD_HIT_MIN_MPH} or more. */
export function isHardHit(pitch: Pick<PitchEvent, "details" | "hitData">): boolean
{
	return isBattedBall(pitch) && pitch.hitData!.launchSpeed >= HARD_HIT_MIN_MPH;
}

/**
 * The launch-angle range a barrel needs at the exit velocities MLB's glossary names (https://www.mlb.com/glossary/statcast/barrel,
 * read 2026-11-28): `[mph, lowest angle, highest angle]`, 26–30° at 98 mph, 25–31° at 99, 24–33° at 100 and 8–50° at 116.
 */
const BARREL_RANGES: readonly (readonly [number, number, number])[] = [[98, 26, 30], [99, 25, 31], [100, 24, 33], [116, 8, 50]];

/**
 * Whether a batted ball is a barrel by MLB's published rule (S237 AC 1a; owner, 2026-11-28, asked whether BT's percentiles
 * should include barrel rate computed by that rule: "Yes, by MLB's rule (Recommended)"): an exit velocity of at least 98 mph
 * and a launch angle inside the range {@link BARREL_RANGES} gives for it. The glossary states exact bounds only at 98, 99,
 * 100 and 116 mph; between them BT moves both bounds linearly (from 100 to 116 mph the lower from 24° to 8° and the upper
 * from 33° to 50°, about 2.1° of range a mph, inside the glossary's "two to three"), and keeps 8–50° above 116 mph. That
 * interpolation is BT's reading, not MLB's, and SAVANT-DATA says so. A missing or non-finite speed or angle is no barrel.
 * This is not S103's stored `isBarrel`, which is Savant's own flag: the one definition BT's barrel counts use.
 */
export function isBarrelByMlbRule(launchSpeed: number | null | undefined, launchAngle: number | null | undefined): boolean
{
	if (typeof launchSpeed !== "number" || typeof launchAngle !== "number" || !Number.isFinite(launchSpeed) || !Number.isFinite(launchAngle)) return false;
	const first = BARREL_RANGES[0]!;
	if (launchSpeed < first[0]) return false;
	let low = BARREL_RANGES.at(-1)![1];
	let high = BARREL_RANGES.at(-1)![2];
	for (let i = 1; i < BARREL_RANGES.length; i++)
	{
		const [fromMph, fromLow, fromHigh] = BARREL_RANGES[i - 1]!;
		const [toMph, toLow, toHigh] = BARREL_RANGES[i]!;
		if (launchSpeed > toMph) continue;
		const along = (launchSpeed - fromMph) / (toMph - fromMph);
		low = fromLow + along * (toLow - fromLow);
		high = fromHigh + along * (toHigh - fromHigh);
		break;
	}
	return launchAngle >= low && launchAngle <= high;
}
