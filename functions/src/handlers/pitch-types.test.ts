/**
 * `GET /api/v1/games/:gamePk/pitch-types` (S230 AC 6) on both adapters (the in-memory double and PGlite with the
 * committed migration, so `gameReading`'s schedule-day and record paths run on Postgres too) with synthetic rows: each
 * kind of answer (`before-game`, `full-season`, `unavailable`), its players and rates, `source: "bt"`, its caching
 * (settled, graduated or pending, by whether the row can still change), and an unknown or malformed game id answered as
 * `GET /api/v1/games/:gamePk` answers it. The route only reads what the cron stored (`readGamePitchTypes`), so the rows
 * are written here through the repository's own daily pass.
 */
import type { GamePitchTypesResponse } from "@bt/domain/api-routes";
import type { PitchTypeCounts } from "@bt/domain/pitch-type-facts";
import { CACHE_LIFETIME_FLOOR_MS, PITCH_TYPES_CACHE_LIFETIME_LADDER } from "@bt/domain/cache-lifetime";
import { emptyPitchTypeCounts, pitchTypeRates } from "@bt/domain/pitch-type-facts";
import { PLAYER_FACTS_EXTRACTOR_VERSION } from "@bt/domain/player-facts";
import type {
	GameRepository, GameStateRepository, PitchTypeResultsRepository, PlayerFactsRepository, ScheduleRepository,
} from "@bt/ports";
import { sql } from "drizzle-orm";
import {
	beforeAll, describe, expect, it,
} from "vitest";
import { createDevAccountData, createDevAuth } from "../adapters/fixtures/auth.js";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import type { InMemoryGameStateRepository, InMemoryScheduleRepository } from "../adapters/memory/repos.js";
import {
	InMemoryGameProjectionRepository, InMemoryGameRepository, InMemoryPatreonSnapshotRepository, InMemoryPitchTypeResultsRepository, InMemoryPlayerFactsRepository,
	InMemorySettingsRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import {
	PostgresGameRepository, PostgresGameStateRepository, PostgresPitchTypeResultsRepository, PostgresPlayerFactsRepository, PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import { factsRow } from "../adapters/repository-contract.js";
import { handleApiRequest } from "./api.js";
import type { ApiContext } from "./api.js";
import {
	edgeCacheControl, PITCH_TYPES_PENDING_CACHE_CONTROL, PLAYER_DAILY_FIGURES_CACHE_CONTROL,
} from "./cache-control.js";

/** The stores the route reads, on one adapter. */
type Stores = {
	schedules: ScheduleRepository;
	gameStates: GameStateRepository;
	games: GameRepository;
	playerFacts: PlayerFactsRepository;
	pitchTypes: PitchTypeResultsRepository;
};

let pg: PostgresDb;

beforeAll(async () =>
{
	pg = (await migratedPglite()).db;
});

const ADAPTERS: [string, () => Promise<Stores>][] = [
	["InMemoryPitchTypeResultsRepository", async () =>
	{
		const { schedules, gameStates } = memoryScheduleStores();
		const games = new InMemoryGameRepository(gameStates);
		const playerFacts = new InMemoryPlayerFactsRepository(games, gameStates, schedules);
		return {
			schedules,
			gameStates,
			games,
			playerFacts,
			pitchTypes: new InMemoryPitchTypeResultsRepository(playerFacts, gameStates as InMemoryGameStateRepository, schedules as InMemoryScheduleRepository),
		};
	}],
	["PostgresPitchTypeResultsRepository", async () =>
	{
		await pg.execute(sql.raw("TRUNCATE games, game_states, schedule_days, player_game_facts, player_facts_games, player_facts_sweep, player_game_pitch_type_facts, "
			+ "game_pitch_type_totals, player_pitch_type_results, player_pitch_type_aggregations"));
		return {
			schedules: new PostgresScheduleRepository(pg),
			gameStates: new PostgresGameStateRepository(pg),
			games: new PostgresGameRepository(pg),
			playerFacts: new PostgresPlayerFactsRepository(pg),
			pitchTypes: new PostgresPitchTypeResultsRepository(pg),
		};
	}],
];

/** 16:00 UTC on `date`: noon in New York. */
function noon(date: string): string
{
	return `${date}T16:00:00.000Z`;
}

/** A synthetic world on `open`'s stores: helpers to list and state a game, extract its rows and run the daily pass. */
async function stores(today: string, open: () => Promise<Stores>)
{
	const {
		schedules, gameStates, games, playerFacts, pitchTypes,
	} = await open();
	let version = 0;
	return {
		schedules,
		gameStates,
		games,
		playerFacts,
		pitchTypes,
		/** Lists game `gamePk` alone on `date` with `gameType`, and writes its state row there. */
		async game(gamePk: number, date: string, gameType = "R", code = "F"): Promise<void>
		{
			const listed = (await schedules.getByDate(date))?.games ?? [];
			await schedules.upsert({
				date,
				fetchedAt: noon(date),
				windowMode: "cache",
				version: ++version,
				lastChangedAt: noon(date),
				games: [...listed.filter((game) => game.gamePk !== gamePk), {
					gamePk,
					gameDate: `${date}T23:05:00Z`,
					officialDate: date,
					gameType,
					teams: {
						home: {
							id: 147,
							abbreviation: "NYY",
							name: "Yankees",
							teamName: "Yankees",
						},
						away: {
							id: 111,
							abbreviation: "BOS",
							name: "Red Sox",
							teamName: "Red Sox",
						},
					},
					venue: null,
				}],
			} as never);
			await gameStates.write([{
				gamePk,
				source: "schedule",
				feedTime: null,
				officialDate: date,
				startTime: `${date}T23:05:00.000Z`,
				state: {
					status: {
						abstractGameState: code === "F" ? "Final" : "Preview",
						codedGameState: code,
						detailedState: code === "F" ? "Final" : "Scheduled",
					},
					linescore: null,
					live: null,
					version: ++version,
					lastChangedAt: noon(date),
				},
			}]);
		},
		/** Extracts game `gamePk` on `date` at `at` (noon that day unless given): each `[player, role, type, counts]` a pitch-type row. */
		async extract(gamePk: number, date: string, rows: [number, "batter" | "pitcher", string, Partial<PitchTypeCounts>][], at = noon(date)): Promise<void>
		{
			await playerFacts.replaceGameFacts({
				gamePk,
				season: Number(date.slice(0, 4)),
				officialDate: date,
				gameType: "R",
				homeTeamId: 147,
				awayTeamId: 111,
				statusCode: "F",
				version: ++version,
				extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
				at,
				facts: [...new Set(rows.map(([player, role]) => `${player}:${role}`))].map((key) =>
				{
					const [player, role] = key.split(":");
					return {
						...factsRow(Number(player), 1, role as "batter" | "pitcher"),
						teamId: 147,
					};
				}),
				pitchTypeFacts: rows.map(([playerId, role, pitchType, counts]) => ({
					playerId,
					role,
					pitchType,
					...emptyPitchTypeCounts(),
					...counts,
				})),
				rest: false,
			});
		},
		/**
		 * The daily pass of `season` at `at` (noon on `today` unless given), its facts watermark `at`, with an earlier season's
		 * totals when given, run to its end (each run at most `PITCH_TYPE_PASS_MAX_DATES` dates).
		 */
		async pass(season: number, earlier?: number, at = noon(today)): Promise<void>
		{
			for (let run = 0, complete = false; !complete; run++)
			{
				expect(run).toBeLessThan(20);
				const result = await pitchTypes.write({
					kind: "daily",
					season,
					year: Number(today.slice(0, 4)),
					today,
					at,
					watermark: at,
					leaseAfter: at,
					read: await pitchTypes.state(season, "current"),
					earlier: earlier === undefined || run > 0 ? null : {
						season: earlier,
						watermark: at,
						read: await pitchTypes.state(earlier, "earlier"),
					},
				});
				complete = result.complete;
			}
		},
		context(): ApiContext
		{
			const auth = createDevAuth();
			const settings = new InMemorySettingsRepository();
			return {
				ingest: {
					mlb: new FixtureMlbStatsClient(),
					schedules,
					gameStates,
					games,
					projections: new InMemoryGameProjectionRepository(),
					playerFacts,
					pitchTypes,
					now: () => new Date(noon(today)),
				},
				auth,
				settings,
				account: createDevAccountData({
					users: auth.users,
					settings,
					patreonSnapshot: new InMemoryPatreonSnapshotRepository(),
				}),
			};
		},
	};
}

/** Asks for `path` against the world's context: its status, `Cache-Control` and body. */
async function ask(world: Awaited<ReturnType<typeof stores>>, path: string): Promise<{ status: number;
	cache: string | null;
	body: GamePitchTypesResponse; }>
{
	const response = await handleApiRequest(new Request(`http://localhost:8787${path}`), world.context());
	return {
		status: response.status,
		cache: response.headers.get("Cache-Control"),
		body: await response.json() as GamePitchTypesResponse,
	};
}

/**
 * Today 2027-04-10, the 2027 season served: 2026's games 100 and 101 extracted (100: batter 7's four-seamers and
 * sliders, pitcher 8's sliders; 101: batter 9) and 102 stated, never extracted; 2027's game 200 (04-09) extracted with
 * batter 7, 203 (04-09) final but not extracted yet (a late game), 201 today and 202 tomorrow stated; 2025's game 300
 * stated; a spring game 400. Then 2027's daily pass, with 2026's full totals.
 */
async function season2027(open: () => Promise<Stores>, earlierTotals = true)
{
	const world = await stores("2027-04-10", open);
	await world.game(100, "2026-09-01");
	await world.extract(100, "2026-09-01", [[7, "batter", "FF", {
		pitches: 12,
		swings: 6,
		whiffs: 2,
		plateAppearances: 3,
		atBats: 3,
		hits: 1,
		totalBases: 2,
	}], [7, "batter", "SL", {
		pitches: 8,
		swings: 4,
		whiffs: 3,
		twoStrikePitches: 4,
		putAways: 1,
		plateAppearances: 1,
		atBats: 1,
		strikeouts: 1,
	}], [8, "pitcher", "SL", {
		pitches: 20,
	}]]);
	await world.game(101, "2026-09-02");
	await world.extract(101, "2026-09-02", [[9, "batter", "CU", {
		pitches: 2,
	}]]);
	await world.game(102, "2026-09-03");
	await world.game(200, "2027-04-09");
	await world.extract(200, "2027-04-09", [[7, "batter", "FF", {
		pitches: 5,
	}]]);
	await world.game(203, "2027-04-09");
	await world.game(201, "2027-04-10", "R", "S");
	await world.game(202, "2027-04-11", "R", "S");
	await world.game(300, "2025-08-01");
	await world.game(400, "2027-03-01", "S");
	await world.pass(2027, earlierTotals ? 2026 : undefined);
	return world;
}

describe.each(ADAPTERS)("GET /api/v1/games/:gamePk/pitch-types on %s (S230 AC 6)", (_label, open) =>
{
	it("S230 AC 6: a current-season game with a row dated yesterday, inside S212's re-check window: before-game, its players' totals before its date with their rates, kept for the graduated lifetime from when its numbers last changed", async () =>
	{
		const world = await season2027(open);
		const {
			status, cache, body,
		} = await ask(world, "/api/v1/games/200/pitch-types");
		expect(status).toBe(200);
		const row = await world.pitchTypes.gameTotals(200);
		expect(cache).toBe(edgeCacheControl({
			windowMode: "cache",
			lastChangedAt: row!.computedAt,
		}, new Date(noon("2027-04-10")), PITCH_TYPES_CACHE_LIFETIME_LADDER));
		expect(cache).toBe(`public, s-maxage=${CACHE_LIFETIME_FLOOR_MS / 1000}, stale-while-revalidate=${CACHE_LIFETIME_FLOOR_MS / 1000}`);
		// Batter 7's 2027 games before 04-09: none (2026's are another season).
		expect(body).toEqual({
			gamePk: 200,
			source: "bt",
			kind: "before-game",
			season: 2027,
			before: "2027-04-09",
			players: [{
				playerId: 7,
				entries: [],
			}],
		});
	});

	it("S230 AC 6: a game dated today: before-game, its numbers counted from the games before it, cached no longer than the edge floor", async () =>
	{
		const world = await season2027(open);
		const {
			status, cache, body,
		} = await ask(world, "/api/v1/games/201/pitch-types");
		expect(status).toBe(200);
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
		expect(PITCH_TYPES_PENDING_CACHE_CONTROL).toBe(`public, max-age=${CACHE_LIFETIME_FLOOR_MS / 1000}, s-maxage=${CACHE_LIFETIME_FLOOR_MS / 1000}`);
		expect(body.kind).toBe("before-game");
		expect(body.before).toBe("2027-04-10");
		expect(body.players).toEqual([{
			playerId: 7,
			entries: [{
				role: "batter",
				pitchType: "FF",
				...emptyPitchTypeCounts(),
				pitches: 5,
				rates: pitchTypeRates([{
					...emptyPitchTypeCounts(),
					pitchType: "FF",
					pitches: 5,
				}])[0],
			}],
		}]);
		expect(body.players[0]!.entries[0]!.rates.usage).toBe(1);
	});

	it("S230 AC 6: a current-season game with no row yet: unavailable, no players, cached no longer than the floor", async () =>
	{
		const world = await season2027(open);
		const {
			status, cache, body,
		} = await ask(world, "/api/v1/games/202/pitch-types");
		expect(status).toBe(200);
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
		expect(body).toEqual({
			gamePk: 202,
			source: "bt",
			kind: "unavailable",
			season: 2027,
			before: null,
			players: [],
		});
	});

	it("S230 AC 6: an earlier-season game: full-season, that season's totals for its players only, with every count beside its rates, kept a day", async () =>
	{
		const world = await season2027(open);
		const {
			status, cache, body,
		} = await ask(world, "/api/v1/games/100/pitch-types");
		expect(status).toBe(200);
		expect(cache).toBe(PLAYER_DAILY_FIGURES_CACHE_CONTROL);
		expect(body.kind).toBe("full-season");
		expect(body.season).toBe(2026);
		expect(body.players.map((player) => player.playerId)).toEqual([7, 8]);
		const seven = body.players[0]!.entries;
		expect(seven.map((entry) => [entry.role, entry.pitchType, entry.pitches])).toEqual([["batter", "FF", 12], ["batter", "SL", 8]]);
		expect(seven[1]).toMatchObject({
			swings: 4,
			whiffs: 3,
			twoStrikePitches: 4,
			putAways: 1,
			plateAppearances: 1,
			atBats: 1,
			strikeouts: 1,
			rates: {
				usage: 0.4,
				battingAverage: 0,
				slugging: 0,
				whiffRate: 0.75,
				strikeoutRate: 1,
				putAwayRate: 0.25,
				hardHitRate: null,
			},
		});
		expect(seven[0]!.rates).toMatchObject({
			usage: 0.6,
			battingAverage: 1 / 3,
			slugging: 2 / 3,
		});
	});

	it("S230 AC 6: a game of the year before never extracted: unavailable, which may still change", async () =>
	{
		const world = await season2027(open);
		const { cache, body } = await ask(world, "/api/v1/games/102/pitch-types");
		expect(body.kind).toBe("unavailable");
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
	});

	it("S230 AC 6: a game older than S233's seasons, and a spring-training game: unavailable for good, kept a day", async () =>
	{
		const world = await season2027(open);
		for (const gamePk of [300, 400])
		{
			const {
				status, cache, body,
			} = await ask(world, `/api/v1/games/${gamePk}/pitch-types`);
			expect(status, String(gamePk)).toBe(200);
			expect(body.kind).toBe("unavailable");
			expect(body.players).toEqual([]);
			expect(cache, String(gamePk)).toBe(PLAYER_DAILY_FIGURES_CACHE_CONTROL);
		}
	});

	it("S230 AC 6: Opening Day: a game of the season after the served one is unavailable, told apart from the served season's games, which still answer before-game", async () =>
	{
		const world = await stores("2027-03-26", open);
		await world.game(100, "2026-09-01");
		await world.extract(100, "2026-09-01", [[7, "batter", "FF", {
			pitches: 12,
		}]]);
		await world.game(101, "2026-09-02");
		await world.pass(2026);
		await world.game(500, "2027-03-26", "R", "S");
		const next = await ask(world, "/api/v1/games/500/pitch-types");
		expect(next.body).toMatchObject({
			kind: "unavailable",
			season: 2027,
			players: [],
		});
		expect(next.cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
		expect((await ask(world, "/api/v1/games/101/pitch-types")).body).toMatchObject({
			kind: "before-game",
			season: 2026,
			players: [{
				playerId: 7,
			}],
		});
	});

	it("S230 AC 6: a row dated yesterday whose game isn't extracted yet (a late game) will change once it is: cached no longer than the floor", async () =>
	{
		const world = await season2027(open);
		const { cache, body } = await ask(world, "/api/v1/games/203/pitch-types");
		expect(body).toMatchObject({
			kind: "before-game",
			before: "2027-04-09",
		});
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
	});

	it("S230 AC 6: a row whose game has moved to another date (today) answers its old row, cached no longer than the floor", async () =>
	{
		const world = await season2027(open);
		await world.game(200, "2027-04-10");
		const { cache, body } = await ask(world, "/api/v1/games/200/pitch-types");
		expect(body).toMatchObject({
			kind: "before-game",
			before: "2027-04-09",
		});
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
	});

	it("S230 AC 6: an older row is settled; once its game's facts are newer than its watermark it is pending; a pass that leaves its numbers equal settles it again", async () =>
	{
		const world = await stores("2027-04-20", open);
		await world.game(211, "2027-04-09");
		await world.extract(211, "2027-04-09", [[7, "batter", "FF", {
			pitches: 2,
		}]]);
		await world.game(210, "2027-04-10");
		await world.extract(210, "2027-04-10", [[7, "batter", "FF", {
			pitches: 3,
		}]]);
		await world.pass(2027);
		// 04-10 is more than RECENT_GAME_RECHECK_DAYS before 04-20, still dated 04-10, and computed after its facts.
		expect((await ask(world, "/api/v1/games/210/pitch-types")).cache).toBe(PLAYER_DAILY_FIGURES_CACHE_CONTROL);
		const before = await world.pitchTypes.gameTotals(210);
		// Its own game re-extracted with a change (a re-store): its row may now change, so it is pending until a pass runs.
		await world.extract(210, "2027-04-10", [[7, "batter", "FF", {
			pitches: 4,
		}]], "2027-04-20T17:00:00.000Z");
		expect((await ask(world, "/api/v1/games/210/pitch-types")).cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
		// The pass leaves its numbers as they were (its own facts never count for it): its watermark moves, its computedAt stays.
		await world.pass(2027, undefined, "2027-04-20T17:30:00.000Z");
		expect(await world.pitchTypes.gameTotals(210)).toEqual({
			...before,
			watermark: "2027-04-20T17:30:00.000Z",
		});
		expect((await ask(world, "/api/v1/games/210/pitch-types")).cache).toBe(PLAYER_DAILY_FIGURES_CACHE_CONTROL);
	});

	it("S230 AC 6: a year-before game extracted before its season's totals are written: unavailable, which may still change", async () =>
	{
		const world = await season2027(open, false);
		expect(await world.pitchTypes.state(2026, "earlier")).toBeNull();
		const { cache, body } = await ask(world, "/api/v1/games/100/pitch-types");
		expect(body).toMatchObject({
			kind: "unavailable",
			season: 2026,
			players: [],
		});
		expect(cache).toBe(PITCH_TYPES_PENDING_CACHE_CONTROL);
	});

	it("S230 AC 6: an unknown and a malformed gamePk answer as GET /api/v1/games/:gamePk does", async () =>
	{
		const world = await season2027(open);
		for (const id of ["999999", "abc", "12x"])
		{
			const game = await handleApiRequest(new Request(`http://localhost:8787/api/v1/games/${id}`), world.context());
			const pitchTypes = await handleApiRequest(new Request(`http://localhost:8787/api/v1/games/${id}/pitch-types`), world.context());
			expect(pitchTypes.status, id).toBe(game.status);
			expect(pitchTypes.status, id).toBe(404);
			expect(await pitchTypes.json(), id).toEqual(await game.json());
		}
		// An id past Postgres's integer range is an unknown game too, answered before any read (the game route answers it
		// the same way since #849; api.test.ts holds that test).
		const unknown = await handleApiRequest(new Request("http://localhost:8787/api/v1/games/999999/pitch-types"), world.context());
		const past = await handleApiRequest(new Request("http://localhost:8787/api/v1/games/99999999999/pitch-types"), world.context());
		expect(past.status).toBe(404);
		expect(await past.json()).toEqual(await unknown.json());
	});
});
