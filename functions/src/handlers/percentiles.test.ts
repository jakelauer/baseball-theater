/**
 * `GET /api/v1/players/percentiles?personIds=…` (S237 AC 6): BT's own percentile rankings for the served season, each
 * with its metric's label, side, pool rule, BT's value and `source: "bt"`; a player with none (an unknown id, one past
 * `PERSON_ID_MAX`) left out; the same `personIds` rules as the profiles route; a day's caching. Rows are synthetic,
 * staged in the in-memory double (which never ranks); the Postgres reads are the shared contract's.
 */
import { PERCENTILE_METRICS } from "@bt/domain/percentiles";
import { PLAYER_PROFILES_MAX_IDS } from "@bt/domain/player-links";
import type { PlayerPercentileRow } from "@bt/ports";
import {
	describe, expect, it,
} from "vitest";
import { createDevAccountData, createDevAuth } from "../adapters/fixtures/auth.js";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import {
	InMemoryGameProjectionRepository, InMemoryGameRepository, InMemoryPatreonSnapshotRepository, InMemoryPlayerPercentileRepository, InMemorySettingsRepository,
	memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { handleApiRequest } from "./api.js";
import type { ApiContext } from "./api.js";
import { PLAYER_DAILY_FIGURES_CACHE_CONTROL } from "./cache-control.js";

/** A qualified batter (every batter metric), an unqualified one (only max exit velocity, the pool of every batter with a batted ball) and a pitcher. */
const QUALIFIED = 660271;
const UNQUALIFIED = 700002;
const PITCHER = 665871;

function rowsOf(personId: number, metrics: readonly string[], percentile: number): Omit<PlayerPercentileRow, "season">[]
{
	return metrics.map((metric, i) => ({
		personId,
		metric,
		value: 90 + i,
		percentile,
	}));
}

const BATTER_METRICS = PERCENTILE_METRICS.filter((metric) => metric.side === "batter").map((metric) => metric.id);
const PITCHER_METRICS = PERCENTILE_METRICS.filter((metric) => metric.side === "pitcher").map((metric) => metric.id);

/** The app on memory stores at `now`, with `percentiles` when given. */
function appContext(now: string, percentiles?: InMemoryPlayerPercentileRepository): ApiContext
{
	const auth = createDevAuth();
	const settings = new InMemorySettingsRepository();
	return {
		ingest: {
			mlb: new FixtureMlbStatsClient(),
			...memoryScheduleStores(),
			games: new InMemoryGameRepository(),
			projections: new InMemoryGameProjectionRepository(),
			...percentiles && {
				percentiles,
			},
			now: () => new Date(now),
		},
		auth,
		settings,
		account: createDevAccountData({
			users: auth.users,
			settings,
			patreonSnapshot: new InMemoryPatreonSnapshotRepository(),
		}),
	};
}

/** The app with a percentile store holding `seasons`' staged rankings, at `now`. */
async function context(now: string, seasons: Record<number, Omit<PlayerPercentileRow, "season">[]>): Promise<{ ctx: ApiContext;
	percentiles: InMemoryPlayerPercentileRepository; }>
{
	const percentiles = new InMemoryPlayerPercentileRepository();
	for (const [season, rows] of Object.entries(seasons))
	{
		percentiles.stageRanking(Number(season), rows);
		await percentiles.rank({
			season: Number(season),
			watermark: "2026-09-30T20:00:00.000Z",
			at: "2026-09-30T20:00:00.000Z",
			read: null,
		});
	}
	return {
		percentiles,
		ctx: appContext(now, percentiles),
	};
}

const SEASON_2026 = {
	2026: [...rowsOf(QUALIFIED, BATTER_METRICS, 80), ...rowsOf(UNQUALIFIED, ["batter_exit_velocity_max"], 12), ...rowsOf(PITCHER, PITCHER_METRICS, 55)],
};

async function get(query: string, now = "2026-10-01T16:00:00.000Z", seasons: Record<number, Omit<PlayerPercentileRow, "season">[]> = SEASON_2026): Promise<Response>
{
	return handleApiRequest(new Request(`http://localhost:8787/api/v1/players/percentiles${query}`), (await context(now, seasons)).ctx);
}

type Body = {
	source: string;
	season: number;
	players: { personId: number;
		percentiles: { metric: string;
			label: string;
			side: string;
			pool: string;
			value: number;
			percentile: number;
			source: string; }[]; }[];
};

describe("GET /api/v1/players/percentiles (S237 AC 6)", () =>
{
	it("S237 AC 6: a qualified batter, an unqualified batter (only the metrics his pools allow) and a pitcher, each percentile labelled as BT's; an unknown id and one past PERSON_ID_MAX (2147483648) left out; cached a day", async () =>
	{
		const response = await get(`?personIds=${PITCHER},${UNQUALIFIED},${QUALIFIED},123,2147483648`);
		expect(response.status).toBe(200);
		expect(response.headers.get("Cache-Control")).toBe(PLAYER_DAILY_FIGURES_CACHE_CONTROL);
		const body = await response.json() as Body;
		expect(body.source).toBe("bt");
		expect(body.season).toBe(2026);
		expect(body.players.map((player) => player.personId)).toEqual([QUALIFIED, PITCHER, UNQUALIFIED].sort((a, b) => a - b));
		const of = (id: number) => body.players.find((player) => player.personId === id)!.percentiles;
		expect(of(QUALIFIED).map((entry) => entry.metric).sort()).toEqual([...BATTER_METRICS].sort());
		expect(of(UNQUALIFIED)).toEqual([{
			metric: "batter_exit_velocity_max",
			label: "Max exit velocity",
			side: "batter",
			pool: "every batter with a batted ball",
			value: 90,
			percentile: 12,
			source: "bt",
		}]);
		expect(of(PITCHER).map((entry) => entry.metric).sort()).toEqual([...PITCHER_METRICS].sort());
		expect(of(PITCHER).find((entry) => entry.metric === "pitcher_walk_rate")).toMatchObject({
			label: "Walk %",
			side: "pitcher",
			pool: "qualified pitchers: at least 1.25 batters faced per team game",
			source: "bt",
		});
		expect(of(QUALIFIED).find((entry) => entry.metric === "batter_bat_speed_avg")?.pool).toBe("batters with at least 3.7 tracked swings per team game");
	});

	it("S237 AC 6: a repeated id is answered once; PLAYER_PROFILES_MAX_IDS ids answer 200, one more is a 400", async () =>
	{
		const once = await (await get(`?personIds=${QUALIFIED},${QUALIFIED}`)).json() as Body;
		expect(once.players).toHaveLength(1);
		const ids = Array.from({
			length: PLAYER_PROFILES_MAX_IDS,
		}, (_, i) => 600000 + i);
		expect((await get(`?personIds=${ids.join(",")}`)).status).toBe(200);
		expect((await get(`?personIds=${[...ids, 700000].join(",")}`)).status).toBe(400);
	});

	it.each([["an empty personIds", "?personIds="], ["no personIds", ""], ["a trailing comma", `?personIds=${QUALIFIED},`], ["a malformed list", "?personIds=12,abc"], ["a sign", "?personIds=-1"]])(
		"S237 AC 6: %s is a 400",
		async (_name, query) =>
		{
			const response = await get(query);
			expect(response.status).toBe(400);
			expect(await response.json()).toMatchObject({
				error: "person_ids_invalid",
			});
		},
	);

	it("S237 AC 6: on 2027-04-01 with rows for 2026 only it answers 2026's, and 2027's once a 2027 row exists", async () =>
	{
		const spring = "2027-04-01T16:00:00.000Z";
		const old = await (await get(`?personIds=${QUALIFIED}`, spring)).json() as Body;
		expect(old.season).toBe(2026);
		expect(old.players[0]?.percentiles).toHaveLength(BATTER_METRICS.length);
		const both = await (await get(`?personIds=${QUALIFIED}`, spring, {
			...SEASON_2026,
			2027: rowsOf(QUALIFIED, ["batter_exit_velocity_max"], 99),
		})).json() as Body;
		expect(both.season).toBe(2027);
		expect(both.players[0]?.percentiles.map((entry) => [entry.metric, entry.percentile])).toEqual([["batter_exit_velocity_max", 99]]);
	});

	it("S237 AC 6: without a percentile store the route answers no player for the served season, never ranking", async () =>
	{
		const response = await handleApiRequest(new Request(`http://localhost:8787/api/v1/players/percentiles?personIds=${QUALIFIED}`), appContext("2026-10-01T16:00:00.000Z"));
		expect(await response.json()).toEqual({
			source: "bt",
			season: 2025,
			players: [],
		});
	});
});
