/**
 * `pnpm db:seed` (S51): every committed fixture day (`fixtures/schedule-<date>.json`) ingested
 * into the database the way the cron would — the day, and each finished or in-window game —
 * so local dev opens on stored data, as deployed. Ingest stamps versions and the Postgres
 * adapter writes only what is newer (ADR-022), so seeding again adds no rows and changes
 * nothing that hasn't changed. S112's larger, git-ignored seed loads beside this one.
 *
 * S233 AC 9: with a player-facts store, the seed also extracts every seeded final game's player facts and records a
 * finished sweep pass at the current extractor version, so `pnpm dev`, whose `wrangler dev` runs no cron sweep, has
 * facts and an open batch gate (`factsBatchDue`). S230 AC 7: with a pitch-type store too, it then runs the daily pass
 * over the seeded season (`seedPitchTypeResults`), so local dev has `before-game` rows. S237 AC 7: with a percentile
 * store too, it then ranks the seeded season directly, without the gate (`seedPlayerPercentiles`), so local dev has
 * percentiles.
 */
import { PITCH_TYPE_PASS_MAX_DATES, playerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import {
	factsGameType, PLAYER_FACTS_EXTRACTOR_VERSION, playerGameFacts,
} from "@bt/domain/player-facts";
import { mlbToday } from "@bt/domain/scoreboard-date";
import { isFinalStatus } from "@bt/domain/window";
import type { FixtureFiles } from "../adapters/fixtures/fixture-client.js";
import type { IngestDeps } from "./ingest.js";
import { ingestScheduleDay } from "./ingest.js";

const FIXTURE_DAY = /^schedule-(\d{4}-\d{2}-\d{2})\.json$/;

/**
 * Ingests each committed fixture day through `deps` (whose MLB client serves the fixtures); returns the days, in order.
 * `now` is the instant the facts and the pitch-type pass are seeded at (the clock, unless a test gives one).
 */
export async function seedFromFixtures(deps: IngestDeps, files: FixtureFiles, now = new Date()): Promise<string[]>
{
	const days = (await files.list()).map((name) => FIXTURE_DAY.exec(name)?.[1]).filter((day) => day !== undefined).sort();
	for (const day of days) await ingestScheduleDay(deps, day);
	await seedPlayerFacts(deps, days, now);
	await seedPitchTypeResults(deps, days, now);
	await seedPlayerPercentiles(deps, days, now);
	return days;
}

/**
 * Extracts the player facts of every final game stored on `days` (S233 AC 9), as the cron's step would one at a time:
 * a regular-season game's facts, any other game recorded without them (its type from its stored schedule day,
 * `factsGameType`), and then records a finished sweep pass at `PLAYER_FACTS_EXTRACTOR_VERSION`. A game not yet final
 * is left for the cron, which extracts it once it ends. Nothing when `deps` has no player-facts store. Returns how many
 * games it extracted.
 */
export async function seedPlayerFacts(deps: Pick<IngestDeps, "schedules" | "games" | "playerFacts">, days: readonly string[], now = new Date()): Promise<number>
{
	const store = deps.playerFacts;
	if (!store) return 0;
	const at = now.toISOString();
	let extracted = 0;
	for (const day of days)
	{
		const listed = (await deps.schedules.getByDate(day))?.games ?? null;
		for (const game of await deps.games.listByDate(day))
		{
			if (!isFinalStatus(game.status.codedGameState)) continue;
			const gameType = factsGameType(game.gamePk, listed);
			await store.replaceGameFacts({
				gamePk: game.gamePk,
				season: Number(game.officialDate.slice(0, 4)),
				officialDate: game.officialDate,
				gameType,
				homeTeamId: game.teams.home.id,
				awayTeamId: game.teams.away.id,
				statusCode: game.status.codedGameState,
				version: game.version,
				extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
				at,
				facts: gameType === "R" ? playerGameFacts(game) : [],
				pitchTypeFacts: gameType === "R" ? playerGamePitchTypeFacts(game) : [],
				rest: gameType === null,
			});
			if (gameType === "R") extracted++;
		}
	}
	await store.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, at);
	return extracted;
}

/**
 * Runs the results-by-pitch-type daily pass over the seeded games (S230 AC 7), directly after {@link seedPlayerFacts},
 * so every seeded game's row is written. The seeded days' newest season is taken as the current one (the agent's
 * reading: the fixture games may lie in an earlier year than today's, when `servedSeason` would serve it too), and the
 * season's newest `extractedAt` as the facts watermark, as the cron's check reads it, so a later extraction moves past it
 * and the cron's next run writes. A pass is at most `PITCH_TYPE_PASS_MAX_DATES` dates a run, so it runs until the pass
 * completes, re-reading the state row before each run as the cron does, and stops if a run writes nothing. Seeding
 * again compares and sets the season's state row as the cron does. Nothing without a pitch-type store. Returns the rows
 * it wrote.
 */
export async function seedPitchTypeResults(deps: Pick<IngestDeps, "pitchTypes">, days: readonly string[], now = new Date()): Promise<number>
{
	const store = deps.pitchTypes;
	const newest = [...days].sort().at(-1);
	if (!store || newest === undefined) return 0;
	const season = Number(newest.slice(0, 4));
	const today = mlbToday(now);
	const at = now.toISOString();
	const watermark = (await store.check({
		today,
		year: season,
		leaseAfter: at,
	})).newestExtractedAt[season] ?? null;
	if (watermark === null) return 0;
	let rows = 0;
	// Each run covers at least one new date, so the season's dates bound the runs.
	for (let run = 0; run < Math.ceil(366 / PITCH_TYPE_PASS_MAX_DATES) + 2; run++)
	{
		const written = await store.write({
			kind: "daily",
			season,
			// The seeded season's own year, so the pass's retention (seasons before the year before) never reaches it.
			year: season,
			today,
			at,
			watermark,
			leaseAfter: at,
			read: await store.state(season, "current"),
			earlier: null,
		});
		rows += written.rows;
		if (!written.written || written.complete) break;
	}
	return rows;
}

/**
 * Ranks the seeded season directly (S237 AC 7), after {@link seedPlayerFacts}, without the batch gate, since `pnpm dev`'s
 * `wrangler dev` runs no cron: the seeded days' newest season, as {@link seedPitchTypeResults} takes it, at the season's
 * newest `extractedAt` (the gate's own reading), so a later extraction moves past it and the cron's next due run ranks.
 * Seeding again compares and sets the season's state row as the cron does. Nothing without a percentile store or facts.
 * Returns the rows it wrote.
 */
export async function seedPlayerPercentiles(deps: Pick<IngestDeps, "playerFacts" | "percentiles">, days: readonly string[], now = new Date()): Promise<number>
{
	const store = deps.percentiles;
	const facts = deps.playerFacts;
	const newest = [...days].sort().at(-1);
	if (!store || !facts || newest === undefined) return 0;
	const season = Number(newest.slice(0, 4));
	const at = now.toISOString();
	const watermark = (await facts.gateReading(season, at)).newestExtractedAt;
	if (watermark === null) return 0;
	const ranked = await store.rank({
		season,
		watermark,
		at,
		read: await store.state(season),
	});
	return ranked.rows;
}
