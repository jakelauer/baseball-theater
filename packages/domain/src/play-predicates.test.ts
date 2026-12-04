/**
 * S237 AC 1a: MLB's barrel rule, as `isBarrelByMlbRule` reads it: the glossary's exact bounds at 98, 99, 100 and 116 mph,
 * BT's linear reading between them, 8–50° above 116 mph, and no barrel without a measured angle.
 */
import {
	describe, expect, it,
} from "vitest";
import { isBarrelByMlbRule } from "./play-predicates.js";

describe("isBarrelByMlbRule (S237 AC 1a)", () =>
{
	const CASES: [number, number, boolean][] = [
		[97.9, 28, false],
		[98, 25.9, false], [98, 26, true], [98, 30, true], [98, 30.1, false],
		[98.5, 25.4, false], [98.5, 25.5, true], [98.5, 30.5, true], [98.5, 30.6, false],
		[99, 24.9, false], [99, 25, true], [99, 31, true], [99, 31.1, false],
		[100, 24, true], [100, 33, true],
		[108, 15.9, false], [108, 16, true], [108, 41.5, true], [108, 41.6, false],
		[116, 8, true], [116, 50, true],
		[120, 7.9, false], [120, 8, true], [120, 50, true], [120, 50.1, false],
	];

	it.each(CASES)("S237 AC 1a: %s mph at %s° is a barrel: %s", (speed, angle, barrel) =>
	{
		expect(isBarrelByMlbRule(speed, angle)).toBe(barrel);
	});

	it("S237 AC 1a: a missing launch angle (or speed) is no barrel", () =>
	{
		expect(isBarrelByMlbRule(110, null)).toBe(false);
		expect(isBarrelByMlbRule(110, undefined)).toBe(false);
		expect(isBarrelByMlbRule(110, Number.NaN)).toBe(false);
		expect(isBarrelByMlbRule(null, 25)).toBe(false);
	});
});
