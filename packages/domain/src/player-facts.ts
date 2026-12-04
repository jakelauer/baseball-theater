/**
 * BT's own per-player facts from one stored game (S233 AC 2): counts and sums only, never a model's output, so S237 can
 * rank qualified players from them and label the values as BT's (owner, 2026-11-28, asked whether BT should compute its
 * own percentile rankings or fetch Savant's: "Compute our own (Recommended)"). The cron's player-facts step extracts
 * each final game once into a small table, so a season's figures are a sum over that table, never a read of every game
 * document.
 */
import { isSwing, isSwingingStrike } from "./pitch-outcome.js";
import {
	isBarrelByMlbRule, isBattedBall, isHardHit, isPlateAppearance, isStrikeout, isWalk,
} from "./play-predicates.js";
import type { PitchEvent } from "./plays.js";
import { readSavantField } from "./savant.js";
import { dayRegularSeason, storedGameType } from "./schedule-month.js";
import type { GameSnapshot } from "./types.js";

/**
 * The version of the extraction (S233 AC 4): raised whenever it gains a fact or a table. 2 since S230 (AC 2), which added
 * the results by pitch type (`playerGamePitchTypeFacts`, `player_game_pitch_type_facts`) to the same write; 3 since S237
 * (AC 1a), which added each row's barrel count (`barrels`, {@link isBarrelByMlbRule}); 4 since S292, which counts each
 * pitch at the count in force, automatic balls and strikes included (`twoStrikePitches`), so every kept game's two-strike
 * pitches and put-aways are counted again (a game stored before S292 counts from its pitches alone until the backfill's
 * `--remap` fetches it again, and that rewrite is re-extracted by its newer snapshot version). A stored
 * game extracted at a lower version is due again, and the sweep starts a new pass at once, so every game is
 * re-extracted before a daily batch runs on the new facts.
 */
export const PLAYER_FACTS_EXTRACTOR_VERSION = 4;

/**
 * The pitch codes BT counts as curveballs for curveball spin (BT's rule): MLB's curveball (`CU`), knuckle curve (`KC`)
 * and slow curve (`CS`). A slurve (`SV`) and a sweeper (`ST`) are not curveballs here.
 */
export const CURVEBALL_CODES: ReadonlySet<string> = new Set(["CU", "KC", "CS"]);

/** MLB's zones outside the strike zone, around it (11–14); 1–9 are the zone's own cells. */
const OUT_OF_ZONE_MIN = 11;
const OUT_OF_ZONE_MAX = 14;

/** MLB's code for a four-seam fastball. */
const FOUR_SEAM = "FF";

/** A player's side in a row: the pitches they saw as a batter, or threw as a pitcher. */
export type PlayerFactsRole = "batter" | "pitcher";

/**
 * One player's facts from one game in one role. Every field is a count or a sum, so a season's figure is the sum of its
 * games' rows (a rate is a sum over a count, divided at ranking time); only `launchSpeedMax` is a maximum, null when the
 * player had no batted ball. Each pitch counts on both sides: the batter's row holds the pitches they saw, the pitcher's
 * the pitches they threw, with the same predicates.
 */
export type PlayerGameFacts = {
	playerId: number;
	role: PlayerFactsRole;
	/** The team the player played for in this game. */
	teamId: number;
	plateAppearances: number;
	strikeouts: number;
	walks: number;
	battedBalls: number;
	launchSpeedSum: number;
	launchSpeedMax: number | null;
	hardHitBalls: number;
	/** Batted balls that are barrels by MLB's published rule ({@link isBarrelByMlbRule}, S237 AC 1a), not Savant's own `isBarrel` flag. */
	barrels: number;
	pitches: number;
	swings: number;
	whiffs: number;
	/** Pitches MLB gave a zone (1–14). */
	zonePitches: number;
	/** Pitches in MLB's zones 11–14, outside the strike zone. */
	outOfZonePitches: number;
	/** Swings at pitches outside the strike zone. */
	chases: number;
	/** Swings Savant tracked a bat speed for. */
	trackedSwings: number;
	batSpeedSum: number;
	fourSeamPitches: number;
	fourSeamSpeedSum: number;
	fourSeamSpinPitches: number;
	fourSeamSpinSum: number;
	curveballSpinPitches: number;
	curveballSpinSum: number;
	extensionPitches: number;
	extensionSum: number;
};

/** A row with nothing counted yet. */
function emptyFacts(playerId: number, role: PlayerFactsRole, teamId: number): PlayerGameFacts
{
	return {
		playerId,
		role,
		teamId,
		plateAppearances: 0,
		strikeouts: 0,
		walks: 0,
		battedBalls: 0,
		launchSpeedSum: 0,
		launchSpeedMax: null,
		hardHitBalls: 0,
		barrels: 0,
		pitches: 0,
		swings: 0,
		whiffs: 0,
		zonePitches: 0,
		outOfZonePitches: 0,
		chases: 0,
		trackedSwings: 0,
		batSpeedSum: 0,
		fourSeamPitches: 0,
		fourSeamSpeedSum: 0,
		fourSeamSpinPitches: 0,
		fourSeamSpinSum: 0,
		curveballSpinPitches: 0,
		curveballSpinSum: 0,
		extensionPitches: 0,
		extensionSum: 0,
	};
}

/** A finite number, or null: MLB sends some measurements as null, and a hand-edited document could hold anything. */
function measured(value: number | null | undefined): number | null
{
	return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** Adds one pitch to a row (the batter's or the pitcher's), counting through the shared predicates. */
function addPitch(row: PlayerGameFacts, pitch: PitchEvent, batSpeed: number | null): void
{
	row.pitches++;
	const swing = isSwing(pitch);
	if (swing) row.swings++;
	if (isSwingingStrike(pitch)) row.whiffs++;
	const zone = measured(pitch.pitchData?.zone);
	if (zone !== null)
	{
		row.zonePitches++;
		if (zone >= OUT_OF_ZONE_MIN && zone <= OUT_OF_ZONE_MAX)
		{
			row.outOfZonePitches++;
			if (swing) row.chases++;
		}
	}
	if (swing && batSpeed !== null)
	{
		row.trackedSwings++;
		row.batSpeedSum += batSpeed;
	}
	if (isBattedBall(pitch))
	{
		const speed = pitch.hitData!.launchSpeed;
		row.battedBalls++;
		row.launchSpeedSum += speed;
		row.launchSpeedMax = Math.max(row.launchSpeedMax ?? speed, speed);
		if (isHardHit(pitch)) row.hardHitBalls++;
		if (isBarrelByMlbRule(speed, pitch.hitData!.launchAngle)) row.barrels++;
	}
	const type = pitch.details.type ?? "";
	const speed = measured(pitch.pitchData?.startSpeed);
	const spin = measured(pitch.pitchData?.breaks?.spinRate);
	if (type === FOUR_SEAM && speed !== null)
	{
		row.fourSeamPitches++;
		row.fourSeamSpeedSum += speed;
	}
	if (type === FOUR_SEAM && spin !== null)
	{
		row.fourSeamSpinPitches++;
		row.fourSeamSpinSum += spin;
	}
	if (CURVEBALL_CODES.has(type) && spin !== null)
	{
		row.curveballSpinPitches++;
		row.curveballSpinSum += spin;
	}
	const extension = measured(pitch.pitchData?.extension);
	if (extension !== null)
	{
		row.extensionPitches++;
		row.extensionSum += extension;
	}
}

/**
 * Every player's facts from one game (S233 AC 2), a row per player and role, batters first, each in order of first
 * appearance. A play's batter played for the away team in the top half and the home team in the bottom; its pitcher for
 * the other. Every pitch of every play counts (the pitches of a play that ended on a runner were still seen and thrown);
 * plate appearances, strikeouts and walks count finished plate appearances only ({@link isPlateAppearance}).
 *
 * Bat speed is Savant's (S103's `batSpeed`, read with {@link readSavantField}), and Savant's figures reach a game only
 * through the live ingest's pulls (`savantPullDue`); S122's backfill never pulls Savant. So bat speed covers only
 * live-ingested games: a game without Savant's figures adds no tracked swings, never a swing at zero.
 */
export function playerGameFacts(snapshot: Pick<GameSnapshot, "plays" | "teams" | "savant">): PlayerGameFacts[]
{
	const rows = new Map<string, PlayerGameFacts>();
	const row = (playerId: number, role: PlayerFactsRole, teamId: number) =>
	{
		const key = `${role}:${playerId}`;
		let found = rows.get(key);
		if (found === undefined)
		{
			found = emptyFacts(playerId, role, teamId);
			rows.set(key, found);
		}
		return found;
	};
	for (const play of snapshot.plays)
	{
		const top = play.about.halfInning === "top";
		const batter = row(play.matchup.batter.id, "batter", top ? snapshot.teams.away.id : snapshot.teams.home.id);
		const pitcher = row(play.matchup.pitcher.id, "pitcher", top ? snapshot.teams.home.id : snapshot.teams.away.id);
		for (const pitch of play.pitches)
		{
			const tracked = readSavantField(snapshot.savant, pitch.playId, "batSpeed");
			const batSpeed = tracked.arrived ? measured(tracked.value) : null;
			addPitch(batter, pitch, batSpeed);
			addPitch(pitcher, pitch, batSpeed);
		}
		if (!isPlateAppearance(play)) continue;
		for (const side of [batter, pitcher])
		{
			side.plateAppearances++;
			if (isStrikeout(play)) side.strikeouts++;
			if (isWalk(play)) side.walks++;
		}
	}
	return [...rows.values()].sort((a, b) => (a.role === b.role ? 0 : a.role === "batter" ? -1 : 1));
}

/**
 * A game's type as the player-facts step records it (S233 AC 5), read from its stored schedule day: the game's own
 * `gameType` ({@link storedGameType}); when it has none, `R` if the day holds a regular-season game
 * ({@link dayRegularSeason} true); else null, unknown, as on a day stored before S167 or a game its day doesn't list
 * (`dayGames` null when no day is stored). Only an `R` game is extracted; an unknown one is tried again later.
 *
 * An untyped game beside a typed `R` game is `R` here, though `dayRegularSeasonTeamIds` counts such a day as unproven
 * for its teams' seasons: AC 5 defines unknown as the game's own type and the day's both null, so the day's answer
 * stands for a game that carries none.
 */
export function factsGameType(gamePk: number, dayGames: readonly { gamePk: unknown;
	gameType?: unknown; }[] | null): string | null
{
	const own = dayGames?.find((game) => game.gamePk === gamePk);
	if (dayGames === null || own === undefined) return null;
	return storedGameType(own.gameType) ?? (dayRegularSeason(dayGames.map((game) => game.gameType)) ? "R" : null);
}

/**
 * A game's team ids as the player-facts step records them without reading its document (S233 AC 5: a game that isn't
 * extracted is recorded from its schedule day alone): the home and away `id` of the game's own listing in its stored
 * schedule day. Each is the number when it is an integer (`distinctTeamIds`' test of a team id; the values come out of
 * a stored document), else null; both are null when no day is stored or the day doesn't list the game. An extracted
 * game takes its teams from its snapshot instead.
 */
export function factsGameTeams(gamePk: number, dayGames: readonly { gamePk: unknown;
	homeTeamId?: unknown;
	awayTeamId?: unknown; }[] | null): { homeTeamId: number | null;
	awayTeamId: number | null; }
{
	const own = dayGames?.find((game) => game.gamePk === gamePk);
	const id = (value: unknown) => (Number.isInteger(value) ? value as number : null);
	return {
		homeTeamId: id(own?.homeTeamId),
		awayTeamId: id(own?.awayTeamId),
	};
}
