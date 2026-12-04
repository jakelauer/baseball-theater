/**
 * BT's own percentile rankings (S237; owner, 2026-11-28, asked whether BT should rank players itself or copy Savant's
 * percentiles: "Compute our own (Recommended)"): the one table of what is ranked, from S233's per-game facts
 * (`PlayerGameFacts`), so the ranking statement (`playerPercentileRankStatement`, generated from it), the route's labels
 * and SAVANT-DATA read the same rules (ADR-025). The formula itself lives only in that statement: a percentile is
 * Postgres's `percent_rank()` over a metric's pool, never computed in TypeScript.
 *
 * What follows Savant (`docs/v3/SAVANT-CATALOGUE.md` § Percentile rankings, as S104 measured it): the qualified lines
 * (2.1 plate appearances per team game for batters, 1.25 batters faced for pitchers), the max-exit-velocity pool (every
 * batter with a batted ball), and the bat-speed pool's size. What is BT's own rule: the ids, the directions, the minimum
 * counts, the team-game count, the four-seam-only fastball metrics and the bat-speed rate.
 */
import type { PlayerFactsRole, PlayerGameFacts } from "./player-facts.js";

/** A batter's line: at least this many plate appearances per team game (§ Percentile rankings). */
export const QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME = 2.1;

/** A pitcher's line: at least this many batters faced (his plate appearances) per team game (§ Percentile rankings). */
export const QUALIFIED_BATTERS_FACED_PER_TEAM_GAME = 1.25;

/**
 * The bat-speed pool's line: at least this many tracked swings per team game (BT's rule). S104 recorded 209 bat-tracking
 * qualifiers at 603 or more swings over a 162-game season, 3.7 a team game, so this rate puts BT's pool near Savant's.
 * BT counts only swings Savant tracked in live-ingested games (S233 AC 3), so its pool may stay smaller.
 */
export const BAT_TRACKING_SWINGS_PER_TEAM_GAME = 3.7;

/**
 * The final status codes of a game played to the end (BT's rule for counting team games): MLB's `F` (final) and `O`
 * (game over), never a cancellation or forfeit (`C`, `Q`, `R`).
 */
export const TEAM_GAME_STATUS_CODES: readonly string[] = ["F", "O"];

/**
 * How close BT's percentiles must come to Savant's own, in points, for the cross-check the Savant-move story builds in
 * the private Savant repository (S237 AC 4; owner, 2026-12-03: "Move it to the Savant repo (Recommended)"). This
 * repository fetches and parses nothing of Savant's; the bound is S237's chosen one, held here beside the table it checks.
 */
export const PERCENTILE_CLOSENESS_TOLERANCE = 5;

/** A `PlayerGameFacts` field holding a count or a sum (every numeric field but the ids). */
export type PercentileFactField = Exclude<keyof PlayerGameFacts, "playerId" | "role" | "teamId">;

/**
 * How a metric's value is formed from a player's season sums: a sum over a count (times `scale`: 100 for a percentage,
 * 1 for an average), or the maximum of a per-game maximum.
 */
export type PercentileValue =
	| { kind: "ratio";
		sum: PercentileFactField;
		count: PercentileFactField;
		scale: number; }
	| { kind: "max";
		of: PercentileFactField; };

/**
 * Who a metric ranks: the players of its side whose season count `count` is at least `perTeamGame` times the league's
 * team games (`qualified`, `bat-tracking`), or every player of its side (`all`); `rule` says so in words, for the route.
 */
export type PercentilePool = {
	kind: "qualified" | "bat-tracking" | "all";
	rule: string;
	line: { count: PercentileFactField;
		perTeamGame: number; } | null;
};

/** One ranked metric (S237 AC 1). */
export type PercentileMetric = {
	/** BT's own id (never a Savant column name). */
	id: string;
	label: string;
	side: PlayerFactsRole;
	value: PercentileValue;
	/** `higher`: a larger value ranks higher; `lower`: a smaller one does (a batter's strikeouts, a pitcher's walks allowed). */
	direction: "higher" | "lower";
	pool: PercentilePool;
	/**
	 * The metric's own floor: a player ranks on it only with at least `atLeast` of `count` (BT's rule). For a ratio,
	 * `count` is the value's own divisor and `atLeast` at least 1, so the ranking statement never divides by zero
	 * (`percentiles.test.ts` holds every entry to it).
	 */
	minimum: { count: PercentileFactField;
		atLeast: number; };
};

const QUALIFIED_BATTERS: PercentilePool = {
	kind: "qualified",
	rule: `qualified batters: at least ${QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME} plate appearances per team game`,
	line: {
		count: "plateAppearances",
		perTeamGame: QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME,
	},
};

const QUALIFIED_PITCHERS: PercentilePool = {
	kind: "qualified",
	rule: `qualified pitchers: at least ${QUALIFIED_BATTERS_FACED_PER_TEAM_GAME} batters faced per team game`,
	line: {
		count: "plateAppearances",
		perTeamGame: QUALIFIED_BATTERS_FACED_PER_TEAM_GAME,
	},
};

const BATTED_BALL_BATTERS: PercentilePool = {
	kind: "all",
	rule: "every batter with a batted ball",
	line: null,
};

const BAT_TRACKED_BATTERS: PercentilePool = {
	kind: "bat-tracking",
	rule: `batters with at least ${BAT_TRACKING_SWINGS_PER_TEAM_GAME} tracked swings per team game`,
	line: {
		count: "trackedSwings",
		perTeamGame: BAT_TRACKING_SWINGS_PER_TEAM_GAME,
	},
};

/** A sum over a count as a percentage. */
const rate = (sum: PercentileFactField, count: PercentileFactField): PercentileValue => ({
	kind: "ratio",
	sum,
	count,
	scale: 100,
});

/** A sum over a count as an average. */
const average = (sum: PercentileFactField, count: PercentileFactField): PercentileValue => ({
	kind: "ratio",
	sum,
	count,
	scale: 1,
});

/** At least `atLeast` of `count`. */
const atLeast = (count: PercentileFactField, least: number) => ({
	count,
	atLeast: least,
});

/**
 * Every metric BT ranks (S237 AC 1): nine for batters, ten for pitchers. The minimums are BT's: 25 batted balls for a
 * batted-ball metric, 50 swings for whiff %, 50 pitches out of the zone for chase %, 25 tracked swings for bat speed, 25
 * four-seamers (or curveballs, or measured pitches) for a pitch metric, one plate appearance for strikeout and walk
 * rates (the pool's line already asks many more). Four-seam metrics count four-seamers only: whether Savant's fastball
 * metrics include sinkers is unverified, so a sinker-only pitcher has no four-seam rank.
 */
export const PERCENTILE_METRICS: readonly PercentileMetric[] = [
	{
		id: "batter_exit_velocity_avg",
		label: "Average exit velocity",
		side: "batter",
		value: average("launchSpeedSum", "battedBalls"),
		direction: "higher",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("battedBalls", 25),
	},
	{
		id: "batter_exit_velocity_max",
		label: "Max exit velocity",
		side: "batter",
		value: {
			kind: "max",
			of: "launchSpeedMax",
		},
		direction: "higher",
		pool: BATTED_BALL_BATTERS,
		minimum: atLeast("battedBalls", 1),
	},
	{
		id: "batter_hard_hit_rate",
		label: "Hard-hit %",
		side: "batter",
		value: rate("hardHitBalls", "battedBalls"),
		direction: "higher",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("battedBalls", 25),
	},
	{
		id: "batter_barrel_rate",
		label: "Barrel %",
		side: "batter",
		value: rate("barrels", "battedBalls"),
		direction: "higher",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("battedBalls", 25),
	},
	{
		id: "batter_strikeout_rate",
		label: "Strikeout %",
		side: "batter",
		value: rate("strikeouts", "plateAppearances"),
		direction: "lower",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("plateAppearances", 1),
	},
	{
		id: "batter_walk_rate",
		label: "Walk %",
		side: "batter",
		value: rate("walks", "plateAppearances"),
		direction: "higher",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("plateAppearances", 1),
	},
	{
		id: "batter_whiff_rate",
		label: "Whiff %",
		side: "batter",
		value: rate("whiffs", "swings"),
		direction: "lower",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("swings", 50),
	},
	{
		id: "batter_chase_rate",
		label: "Chase %",
		side: "batter",
		value: rate("chases", "outOfZonePitches"),
		direction: "lower",
		pool: QUALIFIED_BATTERS,
		minimum: atLeast("outOfZonePitches", 50),
	},
	{
		id: "batter_bat_speed_avg",
		label: "Average bat speed",
		side: "batter",
		value: average("batSpeedSum", "trackedSwings"),
		direction: "higher",
		pool: BAT_TRACKED_BATTERS,
		minimum: atLeast("trackedSwings", 25),
	},
	{
		id: "pitcher_four_seam_speed",
		label: "Four-seam speed",
		side: "pitcher",
		value: average("fourSeamSpeedSum", "fourSeamPitches"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("fourSeamPitches", 25),
	},
	{
		id: "pitcher_four_seam_spin",
		label: "Four-seam spin",
		side: "pitcher",
		value: average("fourSeamSpinSum", "fourSeamSpinPitches"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("fourSeamSpinPitches", 25),
	},
	{
		id: "pitcher_curveball_spin",
		label: "Curveball spin",
		side: "pitcher",
		value: average("curveballSpinSum", "curveballSpinPitches"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("curveballSpinPitches", 25),
	},
	{
		id: "pitcher_extension",
		label: "Extension",
		side: "pitcher",
		value: average("extensionSum", "extensionPitches"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("extensionPitches", 25),
	},
	{
		id: "pitcher_strikeout_rate",
		label: "Strikeout %",
		side: "pitcher",
		value: rate("strikeouts", "plateAppearances"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("plateAppearances", 1),
	},
	{
		id: "pitcher_walk_rate",
		label: "Walk %",
		side: "pitcher",
		value: rate("walks", "plateAppearances"),
		direction: "lower",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("plateAppearances", 1),
	},
	{
		id: "pitcher_whiff_rate",
		label: "Whiff %",
		side: "pitcher",
		value: rate("whiffs", "swings"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("swings", 50),
	},
	{
		id: "pitcher_chase_rate",
		label: "Chase %",
		side: "pitcher",
		value: rate("chases", "outOfZonePitches"),
		direction: "higher",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("outOfZonePitches", 50),
	},
	{
		id: "pitcher_exit_velocity_allowed",
		label: "Average exit velocity allowed",
		side: "pitcher",
		value: average("launchSpeedSum", "battedBalls"),
		direction: "lower",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("battedBalls", 25),
	},
	{
		id: "pitcher_hard_hit_rate_allowed",
		label: "Hard-hit % allowed",
		side: "pitcher",
		value: rate("hardHitBalls", "battedBalls"),
		direction: "lower",
		pool: QUALIFIED_PITCHERS,
		minimum: atLeast("battedBalls", 25),
	},
];

/** A metric of {@link PERCENTILE_METRICS} by id, or undefined. */
export function percentileMetric(id: string): PercentileMetric | undefined
{
	return PERCENTILE_METRICS.find((metric) => metric.id === id);
}
