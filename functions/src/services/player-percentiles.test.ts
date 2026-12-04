/**
 * S237: BT's own percentile rankings. The ranking statement on PGlite with the committed migration, on generated facts
 * (AC 2: ties, rounding, pools, an inverted metric, minimums, a traded player, which games count as team games, both
 * qualified lines exactly with each side kept to its own pools, races and a second ranking); the cron step
 * on a fake clock through S233's real gate (AC 3); and the counted cost at a realistic season with the year before
 * stored at the same size (AC 5). The in-memory double never ranks (no TypeScript copy of the formula), so the ranking
 * runs on PGlite only; the repository contract holds both adapters to the rest.
 *
 * PGlite has one connection, so two "racing" rankings run one after the other here: the race below proves the
 * compare-and-set only sequentially; under real concurrency it rests on READ COMMITTED's rule (an `UPDATE` or `ON
 * CONFLICT` meeting a row another transaction changes waits for it, then re-reads its `WHERE` on the committed row).
 */
import type { PlayerGameFacts } from "@bt/domain/player-facts";
import { PERCENTILE_METRICS } from "@bt/domain/percentiles";
import { PLAYER_FACTS_EXTRACTOR_VERSION } from "@bt/domain/player-facts";
import type {
	PlayerFactsRepository, PlayerPercentileRepository, PlayerPercentileRow,
} from "@bt/ports";
import type { SQL } from "drizzle-orm";
import { sql } from "drizzle-orm";
import {
	afterEach, beforeAll, beforeEach, describe, expect, it,
} from "vitest";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import {
	playerFactsGateStatement, playerPercentileCheckStatement, playerPercentileNewestSeasonStatement, playerPercentileRankStatement, PostgresPlayerFactsRepository,
	PostgresPlayerPercentileRepository,
} from "../adapters/postgres/repos.js";
import { factsRow } from "../adapters/repository-contract.js";
import { FACTS_BATCH_GATE_MAX_ROWS_READ, PLAYER_FACTS_CLAIM_LEASE_MS } from "./player-facts.js";
import {
	PERCENTILE_CHECK_MAX_ROWS_READ, PERCENTILE_RANK_MAX_ROWS_READ, PERCENTILE_RANK_STATEMENTS_PER_RUN, runPlayerPercentiles,
} from "./player-percentiles.js";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

let pg: PostgresDb;
const TABLES = "player_game_facts, player_facts_games, player_facts_sweep, player_percentiles, player_percentile_rankings";

beforeAll(async () =>
{
	pg = (await migratedPglite()).db;
});

/** One turn of the event loop between statements, so Vitest's worker RPC never waits behind a long run of PGlite's synchronous work (S230's #851). */
function yieldToEventLoop(): Promise<void>
{
	return new Promise((resolve) => setImmediate(resolve));
}

beforeEach(yieldToEventLoop);
afterEach(yieldToEventLoop);

async function run(statement: SQL): Promise<{ rows: Record<string, unknown>[] }>
{
	const result = await pg.execute(statement) as unknown as { rows: Record<string, unknown>[] };
	await yieldToEventLoop();
	return result;
}

/** 16:00 UTC on `date`: noon in New York, so `mlbToday` is `date`. */
function noon(date: string): number
{
	return Date.parse(`${date}T16:00:00.000Z`);
}

function iso(at: number): string
{
	return new Date(at).toISOString();
}

/** The stores, emptied, each method call counted (one statement each: the check, the gate's reading, the ranking). */
async function stores()
{
	await run(sql.raw(`TRUNCATE ${TABLES}`));
	let statements = 0;
	const counted = <T extends object>(repo: T): T => new Proxy(repo, {
		get(target, key, receiver)
		{
			const value = Reflect.get(target, key, receiver) as unknown;
			if (typeof value !== "function") return value;
			return (...args: unknown[]) =>
			{
				statements++;
				return (value as (...a: unknown[]) => unknown).apply(target, args);
			};
		},
	});
	const playerFacts = new PostgresPlayerFactsRepository(pg);
	const percentiles = new PostgresPlayerPercentileRepository(pg);
	return {
		playerFacts,
		percentiles,
		counted: {
			playerFacts: counted<PlayerFactsRepository>(playerFacts),
			percentiles: counted<PlayerPercentileRepository>(percentiles),
		},
		statements: () => statements,
		reset: () =>
		{
			statements = 0;
		},
	};
}

/** A player's row in a game: `factsRow`'s zeros (one plate appearance, extension 0.5) with `fields`. */
function player(playerId: number, teamId: number, fields: Partial<PlayerGameFacts> = {}, role: PlayerGameFacts["role"] = "batter"): PlayerGameFacts
{
	return {
		...factsRow(playerId, 4, role),
		teamId,
		...fields,
	};
}

/** Extracts game `gamePk` of 2026 between `home` and `away` holding `facts`, at `at` (a final regular-season game unless `statusCode` or `gameType` says). */
async function extract(playerFacts: PlayerFactsRepository, gamePk: number, home: number, away: number, facts: PlayerGameFacts[], at: number, options: {
	version?: number;
	statusCode?: string;
	gameType?: string;
	season?: number;
} = {}): Promise<void>
{
	const season = options.season ?? 2026;
	expect(await playerFacts.replaceGameFacts({
		gamePk,
		season,
		officialDate: `${season}-07-0${gamePk % 9 + 1}`,
		gameType: options.gameType ?? "R",
		homeTeamId: home,
		awayTeamId: away,
		statusCode: options.statusCode ?? "F",
		version: options.version ?? 1,
		extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
		at: iso(at),
		facts,
		pitchTypeFacts: [],
		rest: false,
	})).toBe(true);
}

const T0 = noon("2026-07-10");

/** Ranks 2026 from the state row as stored, at the season's newest extraction. */
async function rank(percentiles: PlayerPercentileRepository, at = T0)
{
	const watermark = (await run(sql`SELECT max(extracted_at) AS w FROM player_facts_games WHERE season = 2026`)).rows[0]!.w as string;
	return percentiles.rank({
		season: 2026,
		watermark,
		at: iso(at),
		read: await percentiles.state(2026),
	});
}

/** Each stored row of `metric` as person id → [value, percentile]. */
async function ranked(metric: string): Promise<Record<number, [number, number]>>
{
	const { rows } = await run(sql`SELECT person_id, value, percentile FROM player_percentiles WHERE season = 2026 AND metric = ${metric} ORDER BY person_id`);
	// Values to a millionth: a rate is a double, and the cases compare it with the hand-worked figure.
	return Object.fromEntries(rows.map((row) => [Number(row.person_id), [Math.round(Number(row.value) * 1e6) / 1e6, Number(row.percentile)]]));
}

/** A batter with `count` batted balls, each at `speed` mph (its max `max`). */
function battedBalls(count: number, speed: number, max = speed): Partial<PlayerGameFacts>
{
	return {
		battedBalls: count,
		launchSpeedSum: count * speed,
		launchSpeedMax: count > 0 ? max : null,
	};
}

describe("the ranking statement on PGlite (S237 AC 2)", () =>
{
	it("S237 AC 2: percent_rank as numeric rounds half away from zero (12.5 → 13, 62.5 → 63), 0 shows as 1, and ties share a percentile", async () =>
	{
		const s = await stores();
		// Nine batters' max exit velocities: percent_rank k/8, so 12.5, 37.5, 62.5 and 87.5 land on a half.
		await extract(s.playerFacts, 1, 1, 2, Array.from({
			length: 9,
		}, (_, k) => player(100 + k, 1, battedBalls(1, 100 + k))), T0);
		expect((await rank(s.percentiles)).written).toBe(true);
		const values = await ranked("batter_exit_velocity_max");
		expect(Object.values(values).map(([, percentile]) => percentile)).toEqual([1, 13, 25, 38, 50, 63, 75, 88, 100]);
		// Ties: 90, 100, 105, 105, 110 → 0 (shown 1), 25, 50, 50, 100.
		const t = await stores();
		await extract(t.playerFacts, 1, 1, 2, [90, 100, 105, 105, 110].map((speed, k) => player(200 + k, 1, battedBalls(1, speed))), T0);
		await rank(t.percentiles);
		expect(await ranked("batter_exit_velocity_max")).toEqual({
			200: [90, 1],
			201: [100, 25],
			202: [105, 50],
			203: [105, 50],
			204: [110, 100],
		});
	});

	it("S237 AC 2: pools of 0, 1 and 2: none ranks no one, one gives that player no percentile, two give 1 and 100", async () =>
	{
		for (const [count, expected] of [[0, {}], [1, {}], [2, {
			300: [100, 1],
			301: [101, 100],
		}]] as const)
		{
			const s = await stores();
			const facts = Array.from({
				length: count,
			}, (_, k) => player(300 + k, 1, battedBalls(1, 100 + k)));
			// A batter without a batted ball is outside the max-exit-velocity pool.
			await extract(s.playerFacts, 1, 1, 2, [...facts, player(399, 1)], T0);
			expect((await rank(s.percentiles)).written).toBe(true);
			expect(await ranked("batter_exit_velocity_max"), `pool of ${count}`).toEqual(expected);
		}
	});

	it("S237 AC 2: an inverted metric (a batter's strikeout rate, lower is better) ranks the lowest rate highest; a player under the metric's minimum isn't ranked on it", async () =>
	{
		const s = await stores();
		// One team game: the qualified line is 2.1 plate appearances. Hard-hit % needs 25 batted balls.
		await extract(s.playerFacts, 1, 1, 2, [
			player(401, 1, {
				plateAppearances: 10,
				strikeouts: 1,
				...battedBalls(25, 90),
				hardHitBalls: 5,
			}),
			player(402, 1, {
				plateAppearances: 10,
				strikeouts: 2,
				...battedBalls(25, 90),
				hardHitBalls: 10,
			}),
			player(403, 1, {
				plateAppearances: 10,
				strikeouts: 3,
				...battedBalls(24, 99),
				hardHitBalls: 24,
			}),
		], T0);
		await rank(s.percentiles);
		expect(await ranked("batter_strikeout_rate")).toEqual({
			401: [10, 100],
			402: [20, 50],
			403: [30, 1],
		});
		expect(await ranked("batter_hard_hit_rate")).toEqual({
			401: [20, 1],
			402: [40, 100],
		});
	});

	it("S237 AC 2: a traded player meets the league's team games (its largest count, games played to the end only), not his own teams'", async () =>
	{
		const s = await stores();
		// Team 1 plays three games to the end and one cancelled (C, not counted): the line is 2.1 × 3 = 6.3 plate appearances.
		// Player 501 played two games for team 2 and team 3 (two games each): 6 plate appearances, under the league's line.
		await extract(s.playerFacts, 11, 1, 2, [player(501, 2, {
			plateAppearances: 3,
		}), player(502, 1, {
			plateAppearances: 3,
		}), player(503, 1, {
			plateAppearances: 4,
			strikeouts: 1,
		})], T0);
		await extract(s.playerFacts, 12, 1, 3, [player(502, 1, {
			plateAppearances: 4,
		}), player(503, 1, {
			plateAppearances: 4,
			strikeouts: 1,
		})], T0);
		await extract(s.playerFacts, 13, 1, 4, [player(503, 1, {
			plateAppearances: 4,
		})], T0);
		await extract(s.playerFacts, 14, 3, 2, [player(501, 3, {
			plateAppearances: 3,
			strikeouts: 3,
		})], T0);
		await extract(s.playerFacts, 15, 1, 2, [], T0, {
			statusCode: "C",
		});
		await rank(s.percentiles);
		// 502 (7 plate appearances) qualifies only because the cancelled game isn't counted (4 games would ask 8.4).
		expect(Object.keys(await ranked("batter_strikeout_rate"))).toEqual(["502", "503"]);
	});

	it("S237 AC 2: a team game is a regular-season game played to the end: one over O counts, a spring game doesn't", async () =>
	{
		const s = await stores();
		// Two team games (F and O, both regular season; the spring game aside): the line is 2.1 × 2 = 4.2 plate appearances.
		// Counting only F would ask 2.1 (1003 in); counting the spring game would ask 6.3 (no one).
		await extract(s.playerFacts, 21, 1, 2, [player(1001, 1, {
			plateAppearances: 5,
			strikeouts: 1,
		}), player(1002, 1, {
			plateAppearances: 5,
			strikeouts: 2,
		}), player(1003, 1, {
			plateAppearances: 3,
		})], T0);
		await extract(s.playerFacts, 22, 1, 2, [], T0, {
			statusCode: "O",
		});
		await extract(s.playerFacts, 23, 1, 2, [], T0, {
			gameType: "S",
		});
		await rank(s.percentiles);
		expect(Object.keys(await ranked("batter_strikeout_rate"))).toEqual(["1001", "1002"]);
	});

	it("S237 AC 2: the qualified lines exactly: a batter at 2.1 and a pitcher at 1.25 per team game rank, one plate appearance under doesn't, and neither side enters the other's pool", async () =>
	{
		const s = await stores();
		// Twenty team games: the lines are 2.1 × 20 = 42 and 1.25 × 20 = 25, both whole. Game 1 holds every player's season
		// (a season is summed over games); games 2–20 hold no facts.
		await extract(s.playerFacts, 1, 1, 2, [
			player(901, 1, {
				plateAppearances: 42,
				strikeouts: 1,
			}),
			player(902, 1, {
				plateAppearances: 50,
				strikeouts: 2,
			}),
			player(903, 1, {
				plateAppearances: 41,
			}),
			player(911, 1, {
				plateAppearances: 25,
				strikeouts: 5,
			}, "pitcher"),
			// Over the batters' line too, so a pitcher let into the batter pool would show there.
			player(912, 1, {
				plateAppearances: 42,
				strikeouts: 12,
			}, "pitcher"),
			player(913, 1, {
				plateAppearances: 24,
			}, "pitcher"),
		], T0);
		for (let gamePk = 2; gamePk <= 20; gamePk++) await extract(s.playerFacts, gamePk, 1, 2, [], T0);
		await rank(s.percentiles);
		expect(await ranked("batter_strikeout_rate")).toEqual({
			901: [2.380952, 100],
			902: [4, 1],
		});
		expect(await ranked("pitcher_strikeout_rate")).toEqual({
			911: [20, 1],
			912: [28.571429, 100],
		});
	});

	it("S237 AC 2: two ranking statements from one gate reading: the second writes nothing, its state row unchanged", async () =>
	{
		const s = await stores();
		await extract(s.playerFacts, 1, 1, 2, [player(601, 1, battedBalls(1, 100)), player(602, 1, battedBalls(1, 101))], T0);
		const write = {
			season: 2026,
			watermark: iso(T0),
			at: iso(T0 + HOUR),
			read: null,
		};
		expect((await s.percentiles.rank(write)).written).toBe(true);
		const state = await s.percentiles.state(2026);
		expect(await s.percentiles.rank({
			...write,
			at: iso(T0 + 2 * HOUR),
		})).toEqual({
			written: false,
			rows: 0,
			removed: 0,
		});
		expect(await s.percentiles.state(2026)).toEqual(state);
		// The same from a stored row: the first compare-and-set wins, the second (same reading) writes nothing.
		const next = {
			season: 2026,
			watermark: iso(T0 + DAY),
			at: iso(T0 + DAY),
			read: state,
		};
		expect((await s.percentiles.rank(next)).written).toBe(true);
		const after = await s.percentiles.state(2026);
		expect((await s.percentiles.rank({
			...next,
			at: iso(T0 + DAY + HOUR),
		})).written).toBe(false);
		expect(await s.percentiles.state(2026)).toEqual(after);
	});

	it("S237 AC 2: a second ranking over stored rows updates changed values, removes a player fallen under a metric's minimum, and violates no key", async () =>
	{
		const s = await stores();
		const facts = (third: number) => [
			player(701, 1, {
				plateAppearances: 10,
				...battedBalls(30, 90),
				hardHitBalls: 3,
			}),
			player(702, 1, {
				plateAppearances: 10,
				...battedBalls(30, 90),
				hardHitBalls: 6,
			}),
			player(703, 1, {
				plateAppearances: 10,
				...battedBalls(third, 90),
				hardHitBalls: 9,
			}),
		];
		await extract(s.playerFacts, 1, 1, 2, facts(30), T0);
		await rank(s.percentiles);
		expect(await ranked("batter_hard_hit_rate")).toEqual({
			701: [10, 1],
			702: [20, 50],
			703: [30, 100],
		});
		// Re-extracted: 703 now has 20 batted balls, under hard-hit %'s 25; 701 and 702 are re-ranked as a pool of two.
		await extract(s.playerFacts, 1, 1, 2, facts(20), T0 + DAY, {
			version: 2,
		});
		const second = await rank(s.percentiles, T0 + DAY);
		expect(second.written).toBe(true);
		expect(second.removed).toBeGreaterThanOrEqual(1);
		expect(await ranked("batter_hard_hit_rate")).toEqual({
			701: [10, 1],
			702: [20, 100],
		});
		const rows: PlayerPercentileRow[] = await s.percentiles.percentilesOf(2026, [703]);
		expect(rows.map((row) => row.metric)).not.toContain("batter_hard_hit_rate");
	});
});

describe("the ranking step on a fake clock through the real gate (S237 AC 3)", () =>
{
	/** The stores with a finished sweep pass at the current extractor version, so the gate can open. */
	async function ready()
	{
		const s = await stores();
		await s.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(T0 - DAY));
		return s;
	}

	async function step(s: Awaited<ReturnType<typeof stores>>, at: number)
	{
		s.reset();
		const result = await runPlayerPercentiles({
			percentiles: s.counted.percentiles,
			playerFacts: s.counted.playerFacts,
			now: () => new Date(at),
		});
		expect(s.statements(), `statements at ${iso(at)}`).toBe(result.statements);
		return result;
	}

	const pair = (base: number, speed = 100) => [player(base, 1, battedBalls(1, speed)), player(base + 1, 1, battedBalls(1, speed + 1))];

	it("S237 AC 3: idle is two statements; facts changed and a day passed, one ranking; within the day, none; nothing changed, none", async () =>
	{
		const s = await ready();
		expect(await step(s, T0)).toMatchObject({
			season: 2025,
			ranked: false,
			statements: 2,
		});
		await extract(s.playerFacts, 1, 1, 2, pair(800), T0);
		// A season's first ranking needs no day: it ranks at once.
		expect(await step(s, T0 + MINUTE)).toMatchObject({
			season: 2026,
			ranked: true,
			statements: PERCENTILE_RANK_STATEMENTS_PER_RUN,
		});
		expect(await step(s, T0 + 2 * MINUTE)).toMatchObject({
			ranked: false,
			statements: 2,
		});
		// Facts change within the day: none until a day after the last ranking.
		await extract(s.playerFacts, 2, 1, 2, pair(810), T0 + HOUR);
		expect((await step(s, T0 + 2 * HOUR)).ranked).toBe(false);
		expect((await step(s, T0 + MINUTE + DAY)).ranked).toBe(true);
		// Nothing changed since: none, a day later or two.
		expect((await step(s, T0 + MINUTE + 2 * DAY + HOUR)).ranked).toBe(false);
		expect(Object.keys(await ranked("batter_exit_velocity_max"))).toHaveLength(4);
	});

	it("S237 AC 3: a failed game resting never holds the ranking back; a game claimed inside its lease delays it until the lease ends", async () =>
	{
		const s = await ready();
		await extract(s.playerFacts, 1, 1, 2, pair(820), T0);
		expect((await step(s, T0)).ranked).toBe(true);
		// A failed game, resting, and a changed game a day later: ranked all the same.
		await extract(s.playerFacts, 2, 1, 2, pair(830), T0 + HOUR);
		await s.playerFacts.failGame(2, iso(T0 + 2 * HOUR), "R");
		expect((await step(s, T0 + DAY + MINUTE)).ranked).toBe(true);
		// A game of the season claimed now: the gate holds the ranking back until its lease ends.
		const later = T0 + 2 * DAY + MINUTE;
		await extract(s.playerFacts, 3, 1, 2, pair(840), later - HOUR);
		await run(sql`UPDATE player_facts_games SET claimed_at = ${iso(later)} WHERE game_pk = 1`);
		expect((await step(s, later + MINUTE)).ranked).toBe(false);
		expect((await step(s, later + PLAYER_FACTS_CLAIM_LEASE_MS + MINUTE)).ranked).toBe(true);
	});

	it("S237 AC 3: an equal re-extraction (a re-check or a Savant re-store storing the same facts) leaves extractedAt, so no ranking", async () =>
	{
		const s = await ready();
		await extract(s.playerFacts, 1, 1, 2, pair(850), T0);
		expect((await step(s, T0)).ranked).toBe(true);
		await extract(s.playerFacts, 1, 1, 2, pair(850), T0 + HOUR, {
			version: 2,
		});
		expect((await s.playerFacts.gameRecord(1))?.extractedAt).toBe(iso(T0));
		expect((await step(s, T0 + 2 * DAY)).ranked).toBe(false);
	});

	it("S237 AC 3: the season turning: the first final game of 2027 extracted ranks 2027 at once, and 2026's rows are kept", async () =>
	{
		const s = await ready();
		await extract(s.playerFacts, 1, 1, 2, pair(860), T0);
		expect((await step(s, T0)).ranked).toBe(true);
		const spring = noon("2027-04-01");
		expect(await step(s, spring)).toMatchObject({
			season: 2026,
			ranked: false,
		});
		await extract(s.playerFacts, 2, 1, 2, pair(870), spring, {
			season: 2027,
		});
		expect(await step(s, spring + MINUTE)).toMatchObject({
			season: 2027,
			ranked: true,
		});
		expect(await s.percentiles.percentilesOf(2026, [860, 861])).toHaveLength(2);
		expect(await s.percentiles.percentilesOf(2027, [870, 871])).toHaveLength(2);
		expect(await s.percentiles.newestSeason()).toBe(2027);
	});
});

describe("cost, counted (S237 AC 5)", () =>
{
	/** Rows each plan node read from `tables` (its rows out plus those its filters removed, times its loops), summed: S233 AC 6's count. */
	function rowsRead(plan: Record<string, unknown>, tables: readonly string[]): number
	{
		const relation = plan["Relation Name"] as string | undefined;
		const own = relation !== undefined && tables.includes(relation)
			? ((plan["Actual Rows"] as number) + ((plan["Rows Removed by Filter"] as number | undefined) ?? 0) + ((plan["Rows Removed by Index Recheck"] as number | undefined) ?? 0))
				* ((plan["Actual Loops"] as number | undefined) ?? 1)
			: 0;
		return own + ((plan.Plans as Record<string, unknown>[] | undefined) ?? []).reduce((sum, child) => sum + rowsRead(child, tables), 0);
	}

	/** Every plan node that runs more than once with a CTE scan at or below it (InitPlans, which run once, aside). */
	function repeatedCteWork(plan: Record<string, unknown>): string[]
	{
		const found: string[] = [];
		const walk = (node: Record<string, unknown>): boolean =>
		{
			let below = node["Node Type"] === "CTE Scan";
			for (const child of (node.Plans as Record<string, unknown>[] | undefined) ?? [])
			{
				const reached = walk(child);
				if (child["Parent Relationship"] !== "InitPlan") below = reached || below;
			}
			if (below && ((node["Actual Loops"] as number | undefined) ?? 1) > 1) found.push(`${node["Node Type"] as string} ${(node["CTE Name"] as string | undefined) ?? ""} × ${node["Actual Loops"] as number}`);
			return below;
		};
		walk(plan);
		return found;
	}

	async function explain(statement: SQL): Promise<Record<string, unknown>>
	{
		const { rows } = await run(sql`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${statement}`);
		const cell = Object.values(rows[0]!)[0];
		return ((typeof cell === "string" ? JSON.parse(cell) : cell) as { Plan: Record<string, unknown> }[])[0]!.Plan;
	}

	async function count(query: string): Promise<number>
	{
		return Number((await run(sql.raw(query))).rows[0]!.n);
	}

	const READ_TABLES = ["player_game_facts", "player_facts_games", "player_facts_sweep", "player_percentiles", "player_percentile_rankings"];
	const NOW = new Date(noon("2026-09-30"));
	const TODAY = "2026-09-30";

	/**
	 * The timeout of each test here that builds a generated database (B874's pattern: one database a test). Measured on an
	 * 18-core development machine once the realistic season's batters qualified (S237's review, about twice the rows
	 * stored): that test took 1.3 s alone, 1.6 to 2.1 s with every core held busy and 1.5 s in the `functions` unit's
	 * full parallel coverage run; each idle size's 0.15 to 0.25 s. Before that change it took 3.4 s with a four-core
	 * runner's cores held busy (as the Deploy job's full run holds them). 30 s stays over four times the slowest of these
	 * even if that runner takes twice as long now, and above `functions`' 20 s default, which none reached. Nothing here
	 * asserts on time.
	 */
	const GENERATED_TEST_TIMEOUT_MS = 30_000;

	/**
	 * A generated database: `dates` dates up to today in 2026 and the same dates a year earlier in 2025 (13 and 14 games a
	 * date alternately, S233 AC 6's shape: 2,430 games a season over 180 dates), every game final, regular season and
	 * extracted, each between two of 30 teams (about 162 games a team). With `rowsPerGame` 30, each team's game holds 10 of its 35 batters and 5
	 * of its 15 pitchers (1,500 players), their counts varied by player and game; with 2, one batter a side. A batter is
	 * in about 46 of his team's 162 games, so his 7 to 9 plate appearances and 12 to 14 tracked swings a game put about
	 * two thirds of the batters over the qualified line (340.2) and about a third over the bat-tracking line (599.4), and
	 * every metric's pool fills at the full size, with players on both sides of each line. The sweep has finished a pass,
	 * then `ANALYZE`.
	 */
	async function generated(dates: number, rowsPerGame: 30 | 2): Promise<{ games: number;
		factRows: number; }>
	{
		await run(sql.raw(`TRUNCATE ${TABLES}`));
		await run(sql.raw("CREATE TEMP TABLE IF NOT EXISTS gen_games (game_pk integer, season integer, day text, home integer, away integer)"));
		await run(sql.raw("TRUNCATE gen_games"));
		for (const season of [2025, 2026])
		{
			await run(sql.raw(`INSERT INTO gen_games
				SELECT ${season - 2000} * 1000000 + i * 100 + j, ${season}, to_char('${TODAY}'::date - i - ${season === 2025 ? 365 : 0}, 'YYYY-MM-DD'), (2 * j + i) % 30 + 1, (2 * j + 1 + i) % 30 + 1
				FROM generate_series(0, ${dates - 1}) i, generate_series(1, 13 + (i % 2)) j`));
		}
		await run(sql.raw(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, home_team_id, away_team_id, status_code, extracted_version, extractor_version, extracted_at)
			SELECT game_pk, season, day, 'R', home, away, 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, day || 'T20:00:00.000Z' FROM gen_games`));
		const batters = rowsPerGame === 30 ? 10 : 1;
		const pitchers = rowsPerGame === 30 ? 5 : 0;
		// Every count a function of the player and the game, so sums and rates vary across players.
		await run(sql.raw(`INSERT INTO player_game_facts (season, game_pk, player_id, role, team_id, plate_appearances, strikeouts, walks, batted_balls, launch_speed_sum,
				launch_speed_max, hard_hit_balls, barrels, pitches, swings, whiffs, zone_pitches, out_of_zone_pitches, chases, tracked_swings, bat_speed_sum,
				four_seam_pitches, four_seam_speed_sum, four_seam_spin_pitches, four_seam_spin_sum, curveball_spin_pitches, curveball_spin_sum, extension_pitches, extension_sum)
			SELECT g.season, g.game_pk, p.id, p.role, t.team, CASE WHEN p.role = 'batter' THEN 7 + p.id % 3 ELSE 4 + p.id % 2 END, (g.game_pk + p.id) % 3, (g.game_pk + p.id) % 2,
				2 + p.id % 2, (2 + p.id % 2) * (80 + p.id % 17),
				90 + p.id % 23, p.id % 3, p.id % 2, 16 + p.id % 5, 14 + p.id % 3, (g.game_pk + p.id) % 4, 16, 7, (g.game_pk + p.id) % 3, 12 + p.id % 3, (12 + p.id % 3) * (65 + p.id % 13),
				4 + p.id % 3, (4 + p.id % 3) * (90 + p.id % 9), 4, 4 * (2200 + p.id % 300), 2, 2 * (2500 + p.id % 200), 16, 16 * (6 + (p.id % 10) / 10.0)
			FROM gen_games g, LATERAL (VALUES (g.home), (g.away)) t(team),
				LATERAL (SELECT t.team * 100 + (g.game_pk * 3 + b) % 35 AS id, 'batter' AS role FROM generate_series(0, ${batters - 1}) b
					UNION ALL SELECT t.team * 100 + 35 + (g.game_pk * 2 + q) % 15, 'pitcher' FROM generate_series(0, ${pitchers - 1}) q) p`));
		await run(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
			VALUES (1, NULL, ${PLAYER_FACTS_EXTRACTOR_VERSION}, 1, ${NOW.toISOString()}, NULL)`);
		await run(sql`ANALYZE`);
		const games = await count("SELECT count(*)::integer AS n FROM gen_games WHERE season = 2026");
		expect(games).toBe(Math.floor(dates / 2) * 27);
		return {
			games,
			factRows: await count("SELECT count(*)::integer AS n FROM player_game_facts WHERE season = 2026"),
		};
	}

	it("S237 AC 5: a ranking at a realistic season (2,430 games of 30 rows over 1,500 players, the year before at the same size) reads one pass over each input within PERCENTILE_RANK_MAX_ROWS_READ, no CTE read twice, in 3 statements; S237 AC 3: the check's max(season) reads at most 2 rows; S237 AC 6: so does the route's", async () =>
	{
		const { games, factRows } = await generated(180, 30);
		const players = await count("SELECT count(DISTINCT player_id)::integer AS n FROM player_game_facts WHERE season = 2026");
		expect(games).toBe(2430);
		expect(factRows).toBe(2430 * 30);
		expect(players).toBe(1500);
		expect(await count("SELECT count(*)::integer AS n FROM player_game_facts")).toBe(2 * factRows);
		// S237 AC 3 and AC 6: the newest season's reads, one index probe each at this size.
		const check = await explain(playerPercentileCheckStatement(2026));
		expect(rowsRead(check, ["player_game_facts"]), "the check's max(season)").toBeLessThanOrEqual(2);
		expect(rowsRead(check, READ_TABLES)).toBeLessThanOrEqual(PERCENTILE_CHECK_MAX_ROWS_READ);
		// A first ranking (through the step, so its statements are counted), then a second over the stored rows, measured.
		const percentiles = new PostgresPlayerPercentileRepository(pg);
		let statements = 0;
		const first = await runPlayerPercentiles({
			percentiles: {
				check: (year) => (statements++, percentiles.check(year)),
				rank: (write) => (statements++, percentiles.rank(write)),
				newestSeason: () => percentiles.newestSeason(),
				percentilesOf: (season, ids) => percentiles.percentilesOf(season, ids),
				state: (season) => percentiles.state(season),
			},
			playerFacts: {
				gateReading: (season, leaseAfter) => (statements++, new PostgresPlayerFactsRepository(pg).gateReading(season, leaseAfter)),
			},
			now: () => NOW,
		});
		expect(first.ranked).toBe(true);
		expect(statements).toBe(PERCENTILE_RANK_STATEMENTS_PER_RUN);
		// The year before ranked too, so the route's max(season) meets two seasons of rows.
		const before = (await run(sql`SELECT max(extracted_at) AS w FROM player_facts_games WHERE season = 2025`)).rows[0]!.w as string;
		expect((await percentiles.rank({
			season: 2025,
			watermark: before,
			at: NOW.toISOString(),
			read: null,
		})).written).toBe(true);
		const stored = await count("SELECT count(*)::integer AS n FROM player_percentiles WHERE season = 2026");
		// Every metric's pool filled (qualified batters and bat speed among them), so the measured cost covers them all.
		expect(await count("SELECT count(DISTINCT metric)::integer AS n FROM player_percentiles WHERE season = 2026")).toBe(PERCENTILE_METRICS.length);
		expect(await count("SELECT count(*)::integer AS n FROM player_percentiles WHERE season = 2025")).toBeGreaterThan(0);
		expect(stored).toBeGreaterThan(0);
		await run(sql`UPDATE player_facts_games SET extracted_at = ${iso(NOW.getTime() + HOUR)} WHERE game_pk = 26000101`);
		await run(sql`ANALYZE`);
		const state = await percentiles.state(2026);
		const started = performance.now();
		const plan = await explain(playerPercentileRankStatement({
			season: 2026,
			watermark: iso(NOW.getTime() + HOUR),
			at: iso(NOW.getTime() + DAY),
			read: state,
		}));
		const ms = performance.now() - started;
		const read = rowsRead(plan, READ_TABLES);
		const allowed = PERCENTILE_RANK_MAX_ROWS_READ({
			factRows,
			stateRecords: games,
			storedPercentiles: stored,
		});
		const route = await explain(playerPercentileNewestSeasonStatement());
		console.info(`S237 AC 5: ranking ${games} games (${factRows} fact rows, ${players} players, the year before the same): ${read} rows read of ${allowed} allowed, `
			+ `${stored} percentile rows stored, ${ms.toFixed(0)} ms; the check ${rowsRead(check, READ_TABLES)} rows, the route's max(season) ${rowsRead(route, ["player_percentiles"])}`);
		expect(repeatedCteWork(plan)).toEqual([]);
		expect(read).toBeLessThanOrEqual(allowed);
		expect(rowsRead(route, ["player_percentiles"]), "the route's max(season)").toBeLessThanOrEqual(2);
		expect(await percentiles.state(2026)).not.toEqual(state);
	}, GENERATED_TEST_TIMEOUT_MS);

	/** Each size's idle reads (check + gate), so the second size's test compares with the first's: the same at both. */
	const idleReads = new Map<number, number>();

	// One test per size (2,430 and 4,860 games a season), so each builds one generated database (B874).
	for (const [dates, label] of [[180, "2,430"], [360, "4,860"]] as const)
	{
		it(`S237 AC 5: at ${label} games, an idle run is the check and the gate, 2 statements, within PERCENTILE_CHECK_MAX_ROWS_READ and FACTS_BATCH_GATE_MAX_ROWS_READ`, async () =>
		{
			await generated(dates, 2);
			// The season's state row at its newest extraction, ranked an hour ago: idle.
			const newest = (await run(sql`SELECT max(extracted_at) AS w FROM player_facts_games WHERE season = 2026`)).rows[0]!.w as string;
			await run(sql`INSERT INTO player_percentile_rankings (season, watermark, ranked_at) VALUES (2026, ${newest}, ${iso(NOW.getTime() - HOUR)})`);
			let statements = 0;
			const percentiles = new PostgresPlayerPercentileRepository(pg);
			const playerFacts = new PostgresPlayerFactsRepository(pg);
			const result = await runPlayerPercentiles({
				percentiles: {
					check: (year) => (statements++, percentiles.check(year)),
					rank: (write) => (statements++, percentiles.rank(write)),
					newestSeason: () => percentiles.newestSeason(),
					percentilesOf: (season, ids) => percentiles.percentilesOf(season, ids),
					state: (season) => percentiles.state(season),
				},
				playerFacts: {
					gateReading: (season, leaseAfter) => (statements++, playerFacts.gateReading(season, leaseAfter)),
				},
				now: () => NOW,
			});
			expect(result.ranked).toBe(false);
			expect(statements).toBe(2);
			const check = rowsRead(await explain(playerPercentileCheckStatement(2026)), READ_TABLES);
			const gate = rowsRead(await explain(playerFactsGateStatement(2026, iso(NOW.getTime() - PLAYER_FACTS_CLAIM_LEASE_MS))), READ_TABLES);
			console.info(`S237 AC 5: an idle run at ${label} games a season: the check ${check} rows, the gate ${gate} rows`);
			expect(check).toBeLessThanOrEqual(PERCENTILE_CHECK_MAX_ROWS_READ);
			expect(gate).toBeLessThanOrEqual(FACTS_BATCH_GATE_MAX_ROWS_READ);
			expect(check + gate).toBeLessThanOrEqual(PERCENTILE_CHECK_MAX_ROWS_READ + FACTS_BATCH_GATE_MAX_ROWS_READ);
			idleReads.set(dates, check + gate);
			// The 2,430 test runs first in this file; a 4,860 run without its reading fails rather than skipping the comparison
			// (so this test run alone by name fails).
			if (dates === 360)
			{
				expect(idleReads.get(180), "the 2,430-game test ran first and recorded its reads").toBeDefined();
				expect(check + gate, "the same rows at 4,860 games as at 2,430").toBe(idleReads.get(180));
			}
		}, GENERATED_TEST_TIMEOUT_MS);
	}
});
