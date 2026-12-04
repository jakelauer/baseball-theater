/**
 * S5's route test: `GET /api/v1/search/highlights` in process, over the fixture MLB client, which
 * answers "walk-off" from MLB's recorded answer (`fixtures/search-walk-off.json`), so no network.
 */
import type { SearchHighlightsResponse } from "@bt/domain/api-routes";
import { ApiRoutes } from "@bt/domain/api-routes";
import type { MlbStatsClient } from "@bt/ports";
import {
	describe, expect, it, vi,
} from "vitest";
import { createDevAccountData, createDevAuth } from "../adapters/fixtures/auth.js";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import { searchHighlightsRequest } from "../adapters/http/mlb.js";
import { ROUTE_DESCRIPTIONS } from "../services/openapi.js";
import {
	InMemoryGameProjectionRepository, InMemoryGameRepository, InMemoryPatreonSnapshotRepository, InMemorySettingsRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { handleApiRequest } from "./api.js";

/** One request to the API, answered in process over `mlb` (the fixtures unless a test gives its own). */
async function get(path: string, mlb: MlbStatsClient = new FixtureMlbStatsClient()): Promise<Response>
{
	const auth = createDevAuth();
	const settings = new InMemorySettingsRepository();
	return handleApiRequest(new Request(`http://bt.test${path}`), {
		ingest: {
			mlb,
			...memoryScheduleStores(),
			games: new InMemoryGameRepository(),
			projections: new InMemoryGameProjectionRepository(),
		},
		auth,
		settings,
		account: createDevAccountData({
			users: auth.users,
			settings,
			patreonSnapshot: new InMemoryPatreonSnapshotRepository(),
		}),
	});
}

async function search(q: string): Promise<SearchHighlightsResponse>
{
	const response = await get(`/api/v1/search/highlights?q=${encodeURIComponent(q)}`);
	expect(response.status).toBe(200);
	return await response.json() as SearchHighlightsResponse;
}

describe("GET /api/v1/search/highlights (S5)", () =>
{
	it("S5 AC 1: answers walk-off with 200 and at least one highlight, from a route in the S26 table", async () =>
	{
		expect(ApiRoutes["GET /api/v1/search/highlights"]).toBe("SearchHighlightsResponse");
		const body = await search("walk-off");
		expect(body.query).toBe("walk-off");
		expect(body.highlights.length).toBeGreaterThanOrEqual(1);
		expect(body.total).toBeGreaterThanOrEqual(body.highlights.length);
	});

	it("S5 AC 2: a returned highlight's title or blurb says walk-off", async () =>
	{
		const body = await search("walk-off");
		expect(body.highlights.some(({ highlight }) => /walk-off/i.test(highlight.title) || /walk-off/i.test(highlight.blurb ?? ""))).toBe(true);
		// The recording of 2026-11-03's search (`fixtures/search-walk-off.json`) stands in for AC 2's `744834`: the same answer
		// AC 8 pins its World Series walk-off from.
		expect(body.highlights.map(({ highlight }) => highlight.title)).toContain("Ben Williamson's walk-off single to win Game 4");
		// Every result plays: a URL BT can hand the player.
		expect(body.highlights.every(({ highlight }) => highlight.playbackUrl)).toBe(true);
	});

	it("S5 AC 3: an empty, missing or blank q answers 400 query_required", async () =>
	{
		for (const path of ["/api/v1/search/highlights", "/api/v1/search/highlights?q=", "/api/v1/search/highlights?q=%20-%20"])
		{
			const response = await get(path);
			expect(response.status, path).toBe(400);
			expect((await response.json() as { error: string }).error, path).toBe("query_required");
			expect(response.headers.get("Cache-Control")).toBe("no-store");
		}
	});

	it("S5 AC 8: each result carries its game's pk, teams and date, or no game when MLB ties it to none", async () =>
	{
		const body = await search("walk-off");
		const withGame = body.highlights.filter((h) => h.game);
		expect(withGame.length).toBeGreaterThan(0);
		for (const { game } of withGame)
		{
			expect(game!.gamePk).toBeGreaterThan(0);
			expect(game!.officialDate).toMatch(/^\d{4}-\d{2}-\d{2}$/);
			expect(game!.awayId).toBeGreaterThan(0);
			expect(game!.homeId).toBeGreaterThan(0);
			expect(game!.away).toMatch(/^[A-Z]{2,3}$/);
			expect(game!.home).toMatch(/^[A-Z]{2,3}$/);
		}
		// The 2026 World Series Game 4 walk-off as recorded: MIL at TB, by MLB's playInfo.
		const ws = body.highlights.find((h) => h.highlight.title === "Ben Williamson's walk-off single to win Game 4");
		expect(ws?.game).toMatchObject({
			gamePk: 849803,
			officialDate: "2026-10-27",
			away: "MIL",
			home: "TB",
		});
		// A montage MLB ties to no game (`gamePk: -1`) shows no matchup and no game link.
		expect(body.highlights.some((h) => h.game === null)).toBe(true);
	});

	it("S153 AC 1: each result carries its play id, half-inning and inning from MLB's recording, or nulls for a clip with no play", async () =>
	{
		const body = await search("walk-off");
		for (const h of body.highlights)
		{
			expect(h).toHaveProperty("highlight.playId");
			expect(h).toHaveProperty("halfInning");
			expect(h).toHaveProperty("inning");
		}
		// The World Series walk-off as recorded (`fixtures/search-walk-off.json`): guid, inning 12, "Bottom".
		const ws = body.highlights.find((h) => h.highlight.title === "Ben Williamson's walk-off single to win Game 4");
		expect(ws).toMatchObject({
			highlight: {
				playId: "2c372a74-a8c3-3c0f-bec5-f1098f389117",
			},
			halfInning: "bottom",
			inning: 12,
		});
		// A clip MLB ties to no play (inning 0, no half, no guid) carries none of the three.
		const none = body.highlights.find((h) => h.highlight.title === "Junior Caminero's walk-off home run (40)");
		expect(none).toMatchObject({
			highlight: {
				playId: null,
			},
			halfInning: null,
			inning: null,
		});
		// A top half, from S72's recording (`fixtures/search--team-147--tag-home-run.json`).
		const response = await get("/api/v1/search/highlights?team=147&tag=home-run");
		const filtered = await response.json() as SearchHighlightsResponse;
		expect(filtered.highlights.find((h) => h.highlight.title.startsWith("Victor Mesa Jr.'s two-run home run"))).toMatchObject({
			highlight: {
				playId: "4f687124-5ec9-337b-a32b-2dedc930bcee",
			},
			halfInning: "top",
			inning: 6,
		});
	});

	it("S5 AC 8: the request asks MLB's free-text search for each clip's guid and playInfo, sending walk-off as walk off", () =>
	{
		const { url } = searchHighlightsRequest("walk-off");
		const params = new URL(url).searchParams;
		expect(new URL(url).host).toBe("fastball-gateway.mlb.com");
		expect(params.get("query")).toMatch(/\bguid\b/);
		expect(params.get("query")).toMatch(/playInfo \{ inning inningHalf gamePk/);
		expect(JSON.parse(params.get("variables") ?? "{}")).toMatchObject({
			queryType: "FREETEXT",
			query: "walk off",
		});
	});

	it("answers 400 query_too_long, never cached, for more than 200 characters, and searches 200", async () =>
	{
		const long = await get(`/api/v1/search/highlights?q=${"a".repeat(201)}`);
		expect(long.status).toBe(400);
		expect((await long.json() as { error: string }).error).toBe("query_too_long");
		expect(long.headers.get("Cache-Control")).toBe("no-store");
		expect((await get(`/api/v1/search/highlights?q=${"a".repeat(200)}`)).status).toBe(200);
	});

	it("answers 502 search_unavailable, never cached, when MLB can't answer, and logs no search words", async () =>
	{
		const failing = Object.assign(Object.create(new FixtureMlbStatsClient()) as MlbStatsClient, {
			searchHighlights: async () =>
			{
				throw new Error("MLB Stats API 503 for https://fastball-gateway.mlb.com/graphql?q=secret");
			},
		});
		const log = vi.spyOn(console, "error").mockImplementation(() => undefined);
		const response = await get("/api/v1/search/highlights?q=secret", failing);
		expect(response.status).toBe(502);
		expect((await response.json() as { error: string }).error).toBe("search_unavailable");
		expect(response.headers.get("Cache-Control")).toBe("no-store");
		expect(JSON.stringify(log.mock.calls)).not.toContain("secret");
		log.mockRestore();
	});

	it("answers words with no recording with no results, and caches an answer five minutes", async () =>
	{
		const response = await get("/api/v1/search/highlights?q=nothing%20recorded");
		expect(response.status).toBe(200);
		expect(response.headers.get("Cache-Control")).toBe("public, max-age=300");
		expect(await response.json()).toEqual({
			query: "nothing recorded",
			total: 0,
			highlights: [],
		});
	});
});

describe("GET /api/v1/search/highlights filters (S72)", () =>
{
	it("S72 AC 1: accepts optional team and tag (no words needed), answered from MLB's recorded filtered search", async () =>
	{
		const response = await get("/api/v1/search/highlights?team=147&tag=home-run");
		expect(response.status).toBe(200);
		const body = await response.json() as SearchHighlightsResponse;
		expect(body.query).toBe("");
		expect(body.highlights.length).toBeGreaterThanOrEqual(1);
		expect(body.total).toBeGreaterThanOrEqual(body.highlights.length);
		// Every clip tied to a game is from a game the Yankees (147) played: MLB's own filter, not a page filter.
		for (const result of body.highlights)
		{
			if (result.game) expect([result.game.awayId, result.game.homeId]).toContain(147);
		}
	});

	it("S72 AC 1: passes date, team and tag to the MLB port with the words, and leaves an unfiltered search as S5 asks it", async () =>
	{
		const inner = new FixtureMlbStatsClient();
		const calls: unknown[][] = [];
		const spy = Object.assign(Object.create(inner) as MlbStatsClient, {
			searchHighlights: async (...args: unknown[]) =>
			{
				calls.push(args);
				return {
					total: 0,
					highlights: [],
				};
			},
		});
		expect((await get("/api/v1/search/highlights?q=Judge&date=2026-09-14&team=147&tag=home-run", spy)).status).toBe(200);
		expect((await get("/api/v1/search/highlights?q=walk-off", spy)).status).toBe(200);
		expect(calls).toEqual([
			["Judge", {
				date: "2026-09-14",
				teamId: 147,
				tag: "home-run",
			}],
			["walk-off"],
		]);
	});

	it("S72 AC 1: answers 400 invalid_filter, never cached, for a malformed date, team or tag, and query_required with neither words nor filter", async () =>
	{
		for (const bad of ["date=2026-13-40", "team=NYY", "team=0", "tag=Home%20Runs", "tag=a%22%5D"])
		{
			const response = await get(`/api/v1/search/highlights?${bad}`);
			expect(response.status, bad).toBe(400);
			expect((await response.json() as { error: string }).error).toBe("invalid_filter");
			expect(response.headers.get("Cache-Control")).toBe("no-store");
		}
		expect((await get("/api/v1/search/highlights?q=")).status).toBe(400);
	});

	it("the spec bounds team as the route does: 999999 is a search, 1000000 a 400 invalid_filter", async () =>
	{
		const team = ROUTE_DESCRIPTIONS["GET /api/v1/search/highlights"].parameters.find((parameter) => parameter.name === "team");
		expect(team?.schema).toMatchObject({
			minimum: 1,
			maximum: 999999,
		});
		expect((await get("/api/v1/search/highlights?team=999999")).status).toBe(200);
		const tooBig = await get("/api/v1/search/highlights?team=1000000");
		expect(tooBig.status).toBe(400);
		expect((await tooBig.json() as { error: string }).error).toBe("invalid_filter");
	});

	it("S72 AC 1: a filtered request asks MLB's filter language, the words as a Description clause", () =>
	{
		const { url } = searchHighlightsRequest("Judge", {
			date: "2026-09-14",
			teamId: 147,
			tag: "home-run",
		});
		expect(JSON.parse(new URL(url).searchParams.get("variables") ?? "{}")).toMatchObject({
			queryType: "STRUCTURED",
			query: "Description ~ [\"Judge\"] AND Date = [\"2026-09-14\"] AND TeamId = [147] AND ContentTags = [\"home-run\"] Order By Timestamp DESC",
		});
	});
});
