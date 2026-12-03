/**
 * S237 AC 1: the one table of ranked metrics: BT's own ids, every batter and pitcher metric the story names, each with a
 * label, side, value from S233's facts, direction, pool and minimum count, and the pools' lines.
 */
import {
	describe, expect, it,
} from "vitest";
import {
	BAT_TRACKING_SWINGS_PER_TEAM_GAME, PERCENTILE_CLOSENESS_TOLERANCE, PERCENTILE_METRICS, percentileMetric, QUALIFIED_BATTERS_FACED_PER_TEAM_GAME,
	QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME, TEAM_GAME_STATUS_CODES,
} from "./percentiles.js";

describe("PERCENTILE_METRICS (S237 AC 1)", () =>
{
	it("S237 AC 1: every batter and pitcher metric, once each, by BT's own ids", () =>
	{
		const ids = PERCENTILE_METRICS.map((metric) => metric.id);
		expect(new Set(ids).size).toBe(ids.length);
		expect(PERCENTILE_METRICS.filter((metric) => metric.side === "batter").map((metric) => metric.id)).toEqual([
			"batter_exit_velocity_avg", "batter_exit_velocity_max", "batter_hard_hit_rate", "batter_barrel_rate", "batter_strikeout_rate", "batter_walk_rate",
			"batter_whiff_rate", "batter_chase_rate", "batter_bat_speed_avg",
		]);
		expect(PERCENTILE_METRICS.filter((metric) => metric.side === "pitcher").map((metric) => metric.id)).toEqual([
			"pitcher_four_seam_speed", "pitcher_four_seam_spin", "pitcher_curveball_spin", "pitcher_extension", "pitcher_strikeout_rate", "pitcher_walk_rate",
			"pitcher_whiff_rate", "pitcher_chase_rate", "pitcher_exit_velocity_allowed", "pitcher_hard_hit_rate_allowed",
		]);
		for (const metric of PERCENTILE_METRICS)
		{
			expect(metric.id.startsWith(`${metric.side}_`), metric.id).toBe(true);
			expect(metric.label.length, metric.id).toBeGreaterThan(0);
			expect(metric.minimum.atLeast, metric.id).toBeGreaterThanOrEqual(1);
		}
		expect(percentileMetric("batter_barrel_rate")?.value).toEqual({
			kind: "ratio",
			sum: "barrels",
			count: "battedBalls",
			scale: 100,
		});
		expect(percentileMetric("nope")).toBeUndefined();
	});

	it("S237 AC 1: a ratio metric's minimum counts its own divisor (at least 1), so the ranking statement never divides by zero", () =>
	{
		for (const metric of PERCENTILE_METRICS)
		{
			if (metric.value.kind !== "ratio") continue;
			expect(metric.minimum.count, metric.id).toBe(metric.value.count);
			expect(metric.minimum.atLeast, metric.id).toBeGreaterThanOrEqual(1);
		}
	});

	it("S237 AC 1: lower is better for a batter's strikeout, whiff and chase rates and for every rate a pitcher allows", () =>
	{
		const lower = PERCENTILE_METRICS.filter((metric) => metric.direction === "lower").map((metric) => metric.id);
		expect(lower).toEqual(["batter_strikeout_rate", "batter_whiff_rate", "batter_chase_rate", "pitcher_walk_rate", "pitcher_exit_velocity_allowed", "pitcher_hard_hit_rate_allowed"]);
	});

	it("S237 AC 1: the pools: qualified at 2.1 PA (batters) and 1.25 batters faced (pitchers) per team game, every batter with a batted ball for max exit velocity, the bat-tracking line for bat speed", () =>
	{
		expect(QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME).toBe(2.1);
		expect(QUALIFIED_BATTERS_FACED_PER_TEAM_GAME).toBe(1.25);
		expect(BAT_TRACKING_SWINGS_PER_TEAM_GAME).toBeCloseTo(603 / 162, 1);
		expect(TEAM_GAME_STATUS_CODES).toEqual(["F", "O"]);
		for (const metric of PERCENTILE_METRICS)
		{
			if (metric.id === "batter_exit_velocity_max")
			{
				expect(metric.pool.line).toBeNull();
				expect(metric.minimum).toEqual({
					count: "battedBalls",
					atLeast: 1,
				});
			}
			else if (metric.id === "batter_bat_speed_avg") expect(metric.pool.line).toEqual({
				count: "trackedSwings",
				perTeamGame: BAT_TRACKING_SWINGS_PER_TEAM_GAME,
			});
			else expect(metric.pool.line, metric.id).toEqual({
				count: "plateAppearances",
				perTeamGame: metric.side === "batter" ? 2.1 : 1.25,
			});
		}
		// Four-seam metrics count four-seamers only, with their own floor, so one four-seamer ranks no one.
		expect(percentileMetric("pitcher_four_seam_speed")?.minimum.count).toBe("fourSeamPitches");
		expect(PERCENTILE_CLOSENESS_TOLERANCE).toBeLessThanOrEqual(5);
	});
});
