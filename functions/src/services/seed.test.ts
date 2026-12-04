/**
 * `pnpm db:seed` on PGlite (S51 AC 2): the committed fixture days land in Postgres, and seeding
 * a second time leaves every table's row count where it was.
 */
import { playerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import { PLAYER_FACTS_EXTRACTOR_VERSION, playerGameFacts } from "@bt/domain/player-facts";
import { isFinalStatus } from "@bt/domain/window";
import { sql } from "drizzle-orm";
import {
	describe, expect, it,
} from "vitest";
import {
	FIXTURES_ROOT, FixtureMlbStatsClient, nodeFixtureFiles,
} from "../adapters/fixtures/mlb.js";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import {
	PostgresGameProjectionRepository, PostgresGameStateRepository, PostgresGameRepository, PostgresPitchTypeResultsRepository, PostgresPlayerFactsRepository,
	PostgresPlayerPercentileRepository, PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import { readGamePitchTypes, runPitchTypeResults } from "./pitch-type-results.js";
import { factsBatchDue } from "./player-facts.js";
import { readPlayerPercentiles } from "./player-percentiles.js";
import { seedFromFixtures } from "./seed.js";

const TABLES = ["schedule_days", "games", "game_projections"] as const;

async function counts(db: PostgresDb): Promise<Record<string, number>>
{
	const entries = await Promise.all(TABLES.map(async (table) =>
	{
		const result = await db.execute(sql.raw(`SELECT count(*)::int AS n FROM ${table}`));
		return [table, (result as unknown as { rows: { n: number }[] }).rows[0]!.n] as const;
	}));
	return Object.fromEntries(entries);
}

describe("seedFromFixtures (S51)", () =>
{
	it("seeds every fixture day, and seeding twice leaves the row counts unchanged", async () =>
	{
		const { db } = await migratedPglite();
		const deps = {
			mlb: new FixtureMlbStatsClient(),
			schedules: new PostgresScheduleRepository(db),
			games: new PostgresGameRepository(db),
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
		};
		const files = nodeFixtureFiles(FIXTURES_ROOT);

		const days = await seedFromFixtures(deps, files);
		expect(days).toContain("2024-07-04");
		expect(days).toContain("2026-09-05");
		const first = await counts(db);
		expect(first.schedule_days).toBe(days.length);
		expect(first.games).toBeGreaterThan(0);

		await seedFromFixtures(deps, files);
		expect(await counts(db)).toEqual(first);
	});

	it("S233 AC 9: extracts every seeded final game's player facts and records a finished pass, so the batch gate opens", async () =>
	{
		const { db } = await migratedPglite();
		const playerFacts = new PostgresPlayerFactsRepository(db);
		const games = new PostgresGameRepository(db);
		const deps = {
			mlb: new FixtureMlbStatsClient(),
			schedules: new PostgresScheduleRepository(db),
			games,
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
			playerFacts,
		};
		const days = await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT));
		const stored = (await Promise.all(days.map((day) => games.listByDate(day)))).flat();
		const finals = stored.filter((game) => isFinalStatus(game.status.codedGameState));
		expect(finals.length).toBeGreaterThan(0);
		for (const game of finals)
		{
			const record = await playerFacts.gameRecord(game.gamePk);
			expect(record, String(game.gamePk)).toMatchObject({
				extractedVersion: game.version,
				extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
			});
			if (record?.gameType === "R") expect(await playerFacts.factsOf(game.gamePk)).toHaveLength(playerGameFacts(game).length);
		}
		expect(finals.some((game) => game.gamePk === 823823)).toBe(true);
		expect((await playerFacts.factsOf(823823)).length).toBeGreaterThan(0);
		expect(await playerFacts.sweep()).toMatchObject({
			passExtractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
			passesFinished: 1,
			restUntil: null,
		});
		const season = (await playerFacts.gameRecord(823823))!.season;
		expect((await factsBatchDue(playerFacts, season, null, new Date())).due).toBe(true);
	});

	it("S230 AC 7: runs the daily pass after the facts, taking the seeded games' season as the current one, so local dev has before-game rows", async () =>
	{
		const { db } = await migratedPglite();
		const games = new PostgresGameRepository(db);
		const pitchTypes = new PostgresPitchTypeResultsRepository(db);
		const playerFacts = new PostgresPlayerFactsRepository(db);
		const deps = {
			mlb: new FixtureMlbStatsClient(),
			schedules: new PostgresScheduleRepository(db),
			games,
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
			playerFacts,
			pitchTypes,
		};
		const days = await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT));
		const season = Number([...days].sort().at(-1)!.slice(0, 4));
		expect(await pitchTypes.state(season, "current")).toMatchObject({
			season,
			kind: "current",
		});
		expect(await playerFacts.pitchTypeFactsOf(823823)).toHaveLength(158);
		const row = await pitchTypes.gameTotals(823823);
		expect(row).toMatchObject({
			season: 2026,
			officialDate: "2026-09-05",
		});
		const answer = await readGamePitchTypes(pitchTypes, 823823, new Date());
		expect(answer?.body.kind).toBe("before-game");
		expect(answer?.body.players).toHaveLength(32);
		// Seeding again compares and sets the state row, as the cron does, and keeps the rows.
		await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT));
		expect(await pitchTypes.gameTotals(823823)).not.toBeNull();
	});

	it("S237 AC 7: ranks the seeded season directly after the facts, without the gate, so local dev has percentiles; seeding again keeps them", async () =>
	{
		const { db } = await migratedPglite();
		const percentiles = new PostgresPlayerPercentileRepository(db);
		const playerFacts = new PostgresPlayerFactsRepository(db);
		const deps = {
			mlb: new FixtureMlbStatsClient(),
			schedules: new PostgresScheduleRepository(db),
			games: new PostgresGameRepository(db),
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
			playerFacts,
			percentiles,
		};
		const now = new Date("2026-10-01T16:00:00.000Z");
		const days = await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT), now);
		const season = Number([...days].sort().at(-1)!.slice(0, 4));
		const state = await percentiles.state(season);
		expect(state).toMatchObject({
			season,
			rankedAt: now.toISOString(),
			watermark: (await playerFacts.gateReading(season, now.toISOString())).newestExtractedAt,
		});
		// 823823's Pete Crow-Armstrong hit a ball 111.5 mph: ranked on max exit velocity among every batter with a batted ball.
		const answer = await readPlayerPercentiles(percentiles, [691718], now);
		expect(answer.season).toBe(season);
		expect(answer.players[0]?.percentiles.find((entry) => entry.metric === "batter_exit_velocity_max")).toMatchObject({
			value: 111.5,
			source: "bt",
		});
		const ranked = async () => Number((await db.execute(sql`SELECT count(*)::int AS n FROM player_percentiles`) as unknown as { rows: { n: number }[] }).rows[0]!.n);
		const before = await ranked();
		expect(before).toBeGreaterThan(0);
		await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT), new Date(now.getTime() + 60_000));
		expect(await ranked()).toBe(before);
		expect((await readPlayerPercentiles(percentiles, [691718], now)).players).toEqual(answer.players);
	});

	/** A migrated PGlite's seed dependencies. */
	async function seeded()
	{
		const { db } = await migratedPglite();
		const playerFacts = new PostgresPlayerFactsRepository(db);
		const pitchTypes = new PostgresPitchTypeResultsRepository(db);
		return {
			mlb: new FixtureMlbStatsClient(),
			schedules: new PostgresScheduleRepository(db),
			games: new PostgresGameRepository(db),
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
			playerFacts,
			pitchTypes,
		};
	}

	it("S230 AC 7: seeding on a January clock, the fixtures' season over, completes its pass at the season's last day", async () =>
	{
		const deps = await seeded();
		const days = await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT), new Date("2027-01-15T16:00:00.000Z"));
		const season = Number([...days].sort().at(-1)!.slice(0, 4));
		expect(season).toBe(2026);
		expect((await deps.pitchTypes.state(season, "current"))?.resumeDate).toBeNull();
		expect(await deps.pitchTypes.gameTotals(823823)).toMatchObject({
			officialDate: "2026-09-05",
		});
	});

	it("S230 AC 7: the seed's watermark is the season's newest extraction, so after a re-seed the cron's next pass rewrites the rows a later extraction changes", async () =>
	{
		const deps = await seeded();
		const t = Date.parse("2026-11-30T16:00:00.000Z");
		await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT), new Date(t));
		await seedFromFixtures(deps, nodeFixtureFiles(FIXTURES_ROOT), new Date(t + 60_000));
		// The state row and the rows hold the season's newest extraction (the first seed's), never the re-seed's clock, so a
		// cron write from a newer extraction is never refused by the rows' watermark guard.
		expect((await deps.pitchTypes.state(2026, "current"))?.watermark).toBe(new Date(t).toISOString());
		expect((await deps.pitchTypes.gameTotals(823823))?.watermark).toBe(new Date(t).toISOString());
		// 823823 re-extracted with one count changed, an hour later.
		const record = await deps.playerFacts.gameRecord(823823);
		const game = (await deps.games.getByPk(823823))!;
		const later = new Date(t + 3_600_000).toISOString();
		const rows = playerGamePitchTypeFacts(game);
		await deps.playerFacts.replaceGameFacts({
			gamePk: 823823,
			season: record!.season,
			officialDate: record!.officialDate,
			gameType: "R",
			homeTeamId: record!.homeTeamId,
			awayTeamId: record!.awayTeamId,
			statusCode: "F",
			version: record!.extractedVersion! + 1,
			extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
			at: later,
			facts: playerGameFacts(game),
			pitchTypeFacts: rows.map((row, i) => (i === 0 ? {
				...row,
				pitches: row.pitches + 1,
			} : row)),
			rest: false,
		});
		const result = await runPitchTypeResults({
			pitchTypes: deps.pitchTypes,
			playerFacts: deps.playerFacts,
			now: () => new Date(t + 2 * 24 * 3_600_000),
		});
		expect(result.ran).toBe("daily");
		expect((await deps.pitchTypes.gameTotals(823823))?.watermark).toBe(later);
	});
});
