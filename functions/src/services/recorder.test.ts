/**
 * Drives both recording paths into a temp dir and reads the result back through
 * the real `FixtureMlbStatsClient`. No network: the raw path gets an injected
 * stub `fetch`, the normalized path a fake `MlbStatsClient` adapter.
 *
 * The asserts are deliberately non-empty rather than non-throwing —
 * `FixtureMlbStatsClient.fetchSchedule` swallows read errors, and `fetchStandings`
 * swallows them for both the recording and the mapped table (S160: it throws only
 * on a recording of the wrong shape), returning empty shells, so "it loaded" would
 * pass against a recorder that wrote nothing.
 */
import {
	mkdir, mkdtemp, readFile, readdir, writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { AtBat } from "@bt/domain/plays";
import type { SearchHighlightsPage } from "@bt/domain/search";
import type {
	GameSnapshot, MediaHighlight, PlayerProfile, ScheduleDay, StandingsSnapshot,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import { datesBetween } from "@bt/domain/calendar-date";
import type { GameDiffPatchResponse } from "@bt/mlb-api";
import { parseStandingsResponse } from "@bt/mlb-api";
import type { MlbStatsClient } from "@bt/ports";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import {
	finalStandingsUrl, graphContentRequest, seasonsUrl, springStandingsUrl, standingsUrl, worldSeriesUrl,
} from "../adapters/http/mlb.js";
import { BT_USER_AGENT } from "../adapters/http/user-agent.js";
import { mapStandings } from "../mappers/standings.js";
import {
	fakeGameFeedUrl, fakeSavant, SILENT_SAVANT,
} from "../test/fake-savant.js";
import {
	rawEndpoints, recordEndpoints, recordNormalized, recordRaw, recordSavant, recordSearch, recordStandingsDay, seasonEndpoints, standingsDayEndpoints,
} from "./recorder.js";

const FIXTURES = path.resolve(
	path.dirname(fileURLToPath(import.meta.url)),
	"../../../fixtures",
);

const DATE = "2024-07-04";
const GAME_PK = 744834;

async function readFixture<T>(name: string): Promise<T>
{
	return JSON.parse(await readFile(path.join(FIXTURES, name), "utf8")) as T;
}

/** Serves committed fixture shapes for any date, so both paths see real data. */
class FakeMlbStatsClient implements MlbStatsClient
{
	async fetchSchedule(date: string): Promise<Unversioned<ScheduleDay>>
	{
		const day = await readFixture<{ games: ScheduleDay["games"] }>(
			"schedule-2024-07-04.json",
		);
		return {
			date,
			games: day.games,
			fetchedAt: "",
			windowMode: "cache",
		};
	}

	async fetchScheduleRange(startDate: string, endDate: string): Promise<Unversioned<ScheduleDay>[]>
	{
		return Promise.all(datesBetween(startDate, endDate).map((date) => this.fetchSchedule(date)));
	}

	async fetchGame(gamePk: number): Promise<{ game: GameSnapshot;
		feedTime: string; }>
	{
		const game = await readFixture<GameSnapshot>("game-744834.json");
		const plays = await readFixture<AtBat[]>("plays-744834.json");
		return {
			game: {
				...game,
				gamePk,
				plays,
				fetchedAt: "",
				windowMode: "cache",
			},
			// S150 AC 2: a feed time beside the game, which the recorder never writes to the fixture.
			feedTime: "2024-07-05T03:00:00.000Z",
		};
	}

	async fetchGameContent(): Promise<MediaHighlight[]>
	{
		return [];
	}

	async fetchPlayMetrics(): Promise<null>
	{
		return null;
	}

	async fetchGameGraphContent(): Promise<null>
	{
		return null;
	}

	async fetchPlayerOfTheGame(): Promise<null>
	{
		return null;
	}

	/** No uniforms here (S101): the field stays absent. */
	async fetchGameUniforms(): Promise<null>
	{
		return null;
	}

	/** No rule settings here (S100): the field stays absent. */
	async fetchGameRuleSettings(): Promise<null>
	{
		return null;
	}

	/** No Savant figures here (S103): the field stays absent. */
	async fetchSavantGameFeed(): Promise<null>
	{
		return null;
	}

	/** No field drawings here (S105). */
	async fetchVenueField(): Promise<null>
	{
		return null;
	}

	async fetchSeasonCalendar(): Promise<null>
	{
		return null;
	}

	async fetchStandings(date: string): Promise<StandingsSnapshot>
	{
		const table = await readFixture<StandingsSnapshot>("standings-2026-09-05.json");
		return {
			...table,
			date,
			fetchedAt: "",
			windowMode: "cache",
		};
	}

	async fetchFinalStandings(season: number): Promise<StandingsSnapshot>
	{
		return this.fetchStandings(`${season}-12-31`);
	}

	async fetchSpringStandings(_season: number, date: string): Promise<StandingsSnapshot>
	{
		return this.fetchStandings(date);
	}

	async fetchPlayers(): Promise<PlayerProfile[]>
	{
		return [];
	}

	async searchHighlights(): Promise<SearchHighlightsPage>
	{
		return {
			total: 0,
			highlights: [],
		};
	}

	async fetchGameTimestamps(): Promise<string[]>
	{
		return [];
	}

	async fetchGameDiffPatch(): Promise<GameDiffPatchResponse>
	{
		return [{
			diff: [],
		}];
	}
}

describe("fixture recorder", () =>
{
	afterEach(() =>
	{
		vi.unstubAllGlobals();
		vi.restoreAllMocks();
	});

	it("raw path writes verbatim upstream bytes through the injected fetch", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-raw-"));
		const body = '{"copyright":"  spaced  ","totalGames":1}';
		const seen: string[] = [];
		const fakeFetch = (async (input: string | URL | Request) =>
		{
			seen.push(String(input));
			return new Response(body, {
				status: 200,
			});
		}) as unknown as typeof fetch;

		const written = await recordRaw(
			{
				date: DATE,
				gamePk: GAME_PK,
				playerIds: [1],
			},
			out,
			{
				baseUrl: "",
				fetchImpl: fakeFetch,
			},
		);

		// The twelve names packages/mlb-api/src/coverage.test.ts consumes (play metrics since S93, GraphQL content since S94,
		// player of the game since S99, uniforms since S101, rule settings since S100, the players' cross-references,
		// people-xref, since S209). Savant's game feed (S103) is recorded apart, through the private package (recordSavant).
		expect(written).toEqual([
			`schedule-${DATE}.json`,
			`live-${GAME_PK}.json`,
			`content-${GAME_PK}.json`,
			`timestamps-${GAME_PK}.json`,
			`playmetrics-${GAME_PK}.json`,
			`potg-${GAME_PK}.json`,
			`uniforms-${GAME_PK}.json`,
			`rulesettings-${GAME_PK}.json`,
			`graphql-content-${GAME_PK}.json`,
			`standings-${DATE}.json`,
			`people-${GAME_PK}.json`,
			`people-xref-${GAME_PK}.json`,
		]);
		expect(seen).toHaveLength(12);
		expect(seen.filter((url) => url.includes("baseballsavant"))).toEqual([]);
		expect(await readdir(path.join(out, "raw"))).toHaveLength(12);

		// Byte-exact: not re-stringified through JSON.parse.
		const onDisk = await readFile(path.join(out, "raw", `live-${GAME_PK}.json`), "utf8");
		expect(onDisk).toBe(body);
	});

	it("graphql: the GraphQL content is recorded with the HTTP client's own request, headers included (S94)", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-gql-"));
		const asked = new Map<string, Headers>();
		const fakeFetch = (async (input: string | URL | Request, init?: RequestInit) =>
		{
			asked.set(String(input), new Headers(init?.headers));
			return new Response("{}", {
				status: 200,
			});
		}) as unknown as typeof fetch;
		await recordRaw({
			date: DATE,
			gamePk: GAME_PK,
		}, out, {
			baseUrl: "",
			fetchImpl: fakeFetch,
		});
		const request = graphContentRequest(GAME_PK);
		const headers = asked.get(request.url);
		expect(headers?.get("x-client-name")).toBe("mlb");
		expect(headers?.get("content-type")).toBe("application/json");
		expect(headers?.get("accept")).toBe("application/json");
	});

	it("names every raw endpoint the coverage gate expects", () =>
	{
		const names = rawEndpoints({
			date: DATE,
			gamePk: GAME_PK,
			playerIds: [1],
		}).map(
			(e) => e.name,
		);
		expect(names).toContain(`schedule-${DATE}`);
		expect(names).toContain(`live-${GAME_PK}`);
		expect(names).toContain(`content-${GAME_PK}`);
		expect(names).toContain(`timestamps-${GAME_PK}`);
		expect(names).toContain(`playmetrics-${GAME_PK}`);
		expect(names).toContain(`graphql-content-${GAME_PK}`);
		expect(names).toContain(`standings-${DATE}`);
		expect(names).toContain(`people-${GAME_PK}`);
	});

	it("records a season's calendar, World Series, final and spring standings with the URLs the client asks (S128)", async () =>
	{
		expect(seasonEndpoints(2026, "2026-03-24")).toEqual([
			{
				name: "seasons-2026",
				url: seasonsUrl(2026),
			},
			{
				name: "worldseries-2026",
				url: worldSeriesUrl(2026),
			},
			{
				name: "standings-2026-final",
				url: finalStandingsUrl(2026),
			},
			{
				name: "standings-2026-spring",
				url: springStandingsUrl(2026, "2026-03-24"),
			},
		]);
		expect(seasonEndpoints(2027).map((e) => e.name)).toEqual(["seasons-2027", "worldseries-2027", "standings-2027-final"]);
		const out = await mkdtemp(path.join(tmpdir(), "bt-season-rec-"));
		const written = await recordEndpoints(seasonEndpoints(2027), out, {
			fetchImpl: async (input) => new Response(`{"url":"${String(input)}"}`),
		});
		expect(written).toEqual(["seasons-2027.json", "worldseries-2027.json", "standings-2027-final.json"]);
		expect(await readFile(path.join(out, "raw", "standings-2027-final.json"), "utf8")).toBe(`{"url":"${finalStandingsUrl(2027)}"}`);
	});

	it("records standings with the same URL the client asks, season included", () =>
	{
		const standings = rawEndpoints({
			date: DATE,
			gamePk: GAME_PK,
			playerIds: [1],
		}).find((e) => e.name === `standings-${DATE}`);
		const url = new URL(standings?.url ?? "");
		expect(url.pathname).toBe("/api/v1/standings");
		expect(url.searchParams.get("season")).toBe(DATE.slice(0, 4));
		expect(url.searchParams.get("date")).toBe(DATE);
	});

	it("normalized path round-trips non-empty through FixtureMlbStatsClient", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-norm-"));
		await recordNormalized(
			new FakeMlbStatsClient(),
			{
				date: DATE,
				gamePk: GAME_PK,
			},
			out,
		);

		const client = new FixtureMlbStatsClient(out);

		const schedule = await client.fetchSchedule(DATE);
		expect(schedule.games.length).toBeGreaterThan(0);

		const standings = await client.fetchStandings(DATE);
		expect(standings.divisions.length).toBeGreaterThan(0);

		const game = (await client.fetchGame(GAME_PK)).game;
		expect(game.gamePk).toBe(GAME_PK);
		// plays-<gamePk>.json must be its own file; fetchGame overwrites inlined plays.
		expect(game.plays.length).toBeGreaterThan(0);
	});

	it("S296 AC 5: re-recording a game whose Savant read answers nothing (the stub) keeps the savant projection its game file holds, and says so in one line", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-norm-keep-savant-"));
		const kept = [{
			playId: "kept-pitch",
			atBatIndex: 0,
			version: 1,
			batSpeed: 71,
		}];
		await writeFile(path.join(out, `game-${GAME_PK}.json`), JSON.stringify({
			gamePk: GAME_PK,
			savant: kept,
		}));
		const info = vi.spyOn(console, "info").mockImplementation(() => undefined);
		await recordNormalized(new FakeMlbStatsClient(), {
			date: DATE,
			gamePk: GAME_PK,
		}, out);
		const written = JSON.parse(await readFile(path.join(out, `game-${GAME_PK}.json`), "utf8")) as { gamePk: number;
			savant?: unknown; };
		expect(written.gamePk).toBe(GAME_PK);
		expect(written.savant).toEqual(kept);
		expect(info.mock.calls).toHaveLength(1);
		expect(String(info.mock.calls[0]?.[0])).toMatch(new RegExp(`^kept the savant projection already in .*game-${GAME_PK}\\.json`));
		expect(String(info.mock.calls[0]?.[0]).split("\n")).toHaveLength(1);
	});

	it("S296 AC 5: a Savant answer replaces the game file's savant projection, and nothing is said", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-norm-new-savant-"));
		await writeFile(path.join(out, `game-${GAME_PK}.json`), JSON.stringify({
			gamePk: GAME_PK,
			savant: [{
				playId: "old-pitch",
				atBatIndex: 0,
				version: 1,
			}],
		}));
		const fresh = [{
			playId: "new-pitch",
			atBatIndex: 1,
			version: 2,
		}];
		const client = new FakeMlbStatsClient();
		client.fetchSavantGameFeed = (async () => fresh) as unknown as FakeMlbStatsClient["fetchSavantGameFeed"];
		const info = vi.spyOn(console, "info").mockImplementation(() => undefined);
		await recordNormalized(client, {
			date: DATE,
			gamePk: GAME_PK,
		}, out);
		expect((JSON.parse(await readFile(path.join(out, `game-${GAME_PK}.json`), "utf8")) as { savant?: unknown }).savant).toEqual(fresh);
		expect(info).not.toHaveBeenCalled();
	});

	it("S296 AC 5: a game file that can't be read as JSON stops the re-recording before anything is written", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-norm-corrupt-"));
		await writeFile(path.join(out, `game-${GAME_PK}.json`), "{ not json");
		await expect(recordNormalized(new FakeMlbStatsClient(), {
			date: DATE,
			gamePk: GAME_PK,
		}, out)).rejects.toThrow();
		expect(await readdir(out)).toEqual([`game-${GAME_PK}.json`]);
		expect(await readFile(path.join(out, `game-${GAME_PK}.json`), "utf8")).toBe("{ not json");
	});

	it("S160: re-recording a recorded day refreshes raw/standings-<date> first, and that recording, not the mapped file, is what fetchStandings serves", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-standings-precedence-"));
		const stale = await readFile(path.join(FIXTURES, "raw", "standings-2026-09-05.json"), "utf8");
		const fresh = await readFile(path.join(FIXTURES, "raw", "standings-2026-09-12.json"), "utf8");
		// The day is already recorded (as 2026-09-05 and 2026-09-12 are in fixtures/raw).
		await mkdir(path.join(out, "raw"), {
			recursive: true,
		});
		await writeFile(path.join(out, "raw", `standings-${DATE}.json`), stale);

		// record-fixtures' run, in its order: the raw path, then the normalized path.
		await recordRaw({
			date: DATE,
			gamePk: GAME_PK,
		}, out, {
			baseUrl: "",
			fetchImpl: (async (input: string | URL | Request) => new Response(String(input).includes("/api/v1/standings") ? fresh : "{}")) as unknown as typeof fetch,
		});
		await recordNormalized(new FakeMlbStatsClient(), {
			date: DATE,
			gamePk: GAME_PK,
		}, out);

		const served = await new FixtureMlbStatsClient(out).fetchStandings(DATE);
		const recorded = await new FixtureMlbStatsClient(FIXTURES).fetchStandings("2026-09-12");
		const stalePrior = await new FixtureMlbStatsClient(FIXTURES).fetchStandings("2026-09-05");
		const mapped = JSON.parse(await readFile(path.join(out, `standings-${DATE}.json`), "utf8")) as StandingsSnapshot;
		expect(served.divisions).toEqual(recorded.divisions);
		expect(served.divisions).not.toEqual(stalePrior.divisions);
		// The mapped file the normalized path just wrote is on disk and differs; it is only the fallback.
		expect(mapped.divisions.length).toBeGreaterThan(0);
		expect(served.divisions).not.toEqual(mapped.divisions);
	});

	it("S155: one day's standings alone, MLB's raw table then the mapped one from it, with no game", async () =>
	{
		expect(standingsDayEndpoints("1950-07-04")).toEqual([{
			name: "standings-1950-07-04",
			url: standingsUrl("1950-07-04", "https://statsapi.mlb.com"),
		}]);
		const out = await mkdtemp(path.join(tmpdir(), "bt-standings-day-"));
		const recording = await readFile(path.join(FIXTURES, "raw", "standings-1950-07-04.json"), "utf8");
		// A second request, on the live network or anywhere else, would answer a different table.
		const other = await readFile(path.join(FIXTURES, "raw", "standings-1950-final.json"), "utf8");
		const globalFetch = vi.fn(async () => new Response(other));
		vi.stubGlobal("fetch", globalFetch);
		let injectedCalls = 0;
		const fetchImpl = (async () =>
		{
			injectedCalls += 1;
			return new Response(injectedCalls === 1 ? recording : other);
		}) as unknown as typeof fetch;
		expect(await recordStandingsDay("1950-07-04", out, {
			fetchImpl,
		})).toEqual(["raw/standings-1950-07-04.json", "standings-1950-07-04.json"]);
		expect(injectedCalls).toBe(1);
		expect(globalFetch).not.toHaveBeenCalled();
		expect(await readFile(path.join(out, "raw", "standings-1950-07-04.json"), "utf8")).toBe(recording);
		// The mapped file is the mapper's output on that one recording, and so the committed one.
		const expected = mapStandings(parseStandingsResponse(JSON.parse(recording)), "1950-07-04");
		const mapped: unknown = JSON.parse(await readFile(path.join(out, "standings-1950-07-04.json"), "utf8"));
		expect(mapped).toEqual({
			date: expected.date,
			divisions: expected.divisions,
		});
		expect(mapped).toEqual(await readFixture("standings-1950-07-04.json"));
	});

	it("S103: a failed recording names the status and the URL asked, not the Stats API, so a failure says which service", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-play-metrics-down-"));
		await expect(recordEndpoints([{
			name: "playmetrics-1",
			url: "https://bdfed.stitch.mlbinfra.com/bdfed/playMetrics/1",
		}], out, {
			fetchImpl: (async () => new Response("down", {
				status: 503,
			})) as unknown as typeof fetch,
		})).rejects.toThrow(/^HTTP 503 for https:\/\/bdfed\.stitch\.mlbinfra\.com\/bdfed\/playMetrics\/1$/);
	});

	it("S296 AC 6: Savant is recorded only through the package, named, into the package's own recordings, never fixtures/; a failure names the URL and asks once", async () =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const dir = await mkdtemp(path.join(tmpdir(), "bt-savant-recordings-"));
		const seen: { url: string;
			agent: string | null; }[] = [];
		const recorded = await recordSavant(823823, {
			savant: fakeSavant({
				recordingsDir: dir,
			}),
			fetchImpl: (async (input: string, init?: RequestInit) =>
			{
				seen.push({
					url: String(input),
					agent: new Headers(init?.headers).get("user-agent"),
				});
				return new Response("{\"verbatim\": true}");
			}) as unknown as typeof fetch,
		});
		expect(recorded.written).toEqual([path.join(dir, "savant-gf-823823.json")]);
		expect(await readFile(path.join(dir, "savant-gf-823823.json"), "utf8")).toBe("{\"verbatim\": true}");
		expect(seen).toEqual([{
			url: fakeGameFeedUrl(823823),
			agent: BT_USER_AGENT,
		}]);
		let asked = 0;
		await expect(recordSavant(1, {
			savant: fakeSavant({
				recordingsDir: dir,
			}),
			fetchImpl: (async () =>
			{
				asked++;
				return new Response("refused", {
					status: 403,
				});
			}) as unknown as typeof fetch,
		})).rejects.toThrow(`HTTP 403 for ${fakeGameFeedUrl(1)}`);
		expect(asked).toBe(1);
	});

	it("S296 AC 6: without the package (the stub) the recorder asks Savant nothing, writes nothing and says so in one line", async () =>
	{
		const globalFetch = vi.fn();
		vi.stubGlobal("fetch", globalFetch);
		const recorded = await recordSavant(823823, {
			savant: SILENT_SAVANT,
		});
		expect(recorded.written).toEqual([]);
		expect(recorded.line).toMatch(/^skipped Savant: no private Savant package/);
		expect(recorded.line.split("\n")).toHaveLength(1);
		expect(globalFetch).not.toHaveBeenCalled();
	});

	it("S155: a day's answer that isn't JSON fails loudly and leaves the mapped file as it was", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-standings-day-bad-"));
		const stale = "{\"date\":\"1950-07-04\",\"divisions\":[]}\n";
		await writeFile(path.join(out, "standings-1950-07-04.json"), stale);
		vi.stubGlobal("fetch", vi.fn(async () => new Response("{\"records\":[]}")));
		await expect(recordStandingsDay("1950-07-04", out, {
			fetchImpl: (async () => new Response("<html>maintenance</html>")) as unknown as typeof fetch,
		})).rejects.toThrow();
		expect(await readFile(path.join(out, "standings-1950-07-04.json"), "utf8")).toBe(stale);
		expect(await readdir(path.join(out, "raw"))).toEqual([]);
	});

	it("writes plays as a separate file, not inlined into the game", async () =>
	{
		const out = await mkdtemp(path.join(tmpdir(), "bt-plays-"));
		await recordNormalized(
			new FakeMlbStatsClient(),
			{
				date: DATE,
				gamePk: GAME_PK,
			},
			out,
		);

		const written = JSON.parse(
			await readFile(path.join(out, `game-${GAME_PK}.json`), "utf8"),
		) as Record<string, unknown>;
		expect(written.plays).toBeUndefined();
		// S150 AC 2: the fetch's feed time is beside the game, and the recorder writes the game alone.
		expect(written).not.toHaveProperty("feedTime");
		expect(written).not.toHaveProperty("game");
		expect(written.gamePk).toBe(GAME_PK);

		const plays = JSON.parse(
			await readFile(path.join(out, `plays-${GAME_PK}.json`), "utf8"),
		) as AtBat[];
		expect(plays.length).toBeGreaterThan(0);
	});
});

describe("the recorder names BT on every request (S254)", () =>
{
	afterEach(() =>
	{
		vi.unstubAllGlobals();
		vi.restoreAllMocks();
	});

	/** A fake fetch answering `body` and keeping each request's URL and headers. */
	function sending(body: string): { fetchImpl: typeof fetch;
		sent: { url: string;
			headers: Headers }[] }
	{
		const sent: { url: string;
			headers: Headers }[] = [];
		return {
			sent,
			fetchImpl: (async (input: string | URL | Request, init?: RequestInit) =>
			{
				sent.push({
					url: String(input),
					headers: new Headers(init?.headers),
				});
				return new Response(body);
			}) as unknown as typeof fetch,
		};
	}

	it("S254 AC 2: recordEndpoints sends BT_USER_AGENT beside each endpoint's own headers, through a given fetchImpl and the runtime's", async () =>
	{
		const endpoints = [
			{
				name: "graphql-content-1",
				...graphContentRequest(1),
			},
			{
				name: "seasons-2027",
				url: seasonsUrl(2027),
			},
		];
		const given = sending("{}");
		await recordEndpoints(endpoints, await mkdtemp(path.join(tmpdir(), "bt-ua-")), {
			fetchImpl: given.fetchImpl,
		});
		const runtime = sending("{}");
		vi.stubGlobal("fetch", runtime.fetchImpl);
		await recordEndpoints(endpoints, await mkdtemp(path.join(tmpdir(), "bt-ua-")));
		for (const { sent } of [given, runtime])
		{
			expect(sent.map((s) => s.url)).toEqual(endpoints.map((e) => e.url));
			for (const request of sent)
			{
				expect(request.headers.get("user-agent")).toBe(BT_USER_AGENT);
				expect(request.headers.get("accept")).toBe("application/json");
			}
			expect(sent[0]!.headers.get("x-client-name")).toBe("mlb");
		}
	});

	it("S254 AC 2: recordSearch sends BT_USER_AGENT, through a given fetchImpl and the runtime's", async () =>
	{
		const body = await readFile(path.join(FIXTURES, "search-walk-off.json"), "utf8");
		const given = sending(body);
		await recordSearch("walk-off", await mkdtemp(path.join(tmpdir(), "bt-ua-search-")), {
			fetchImpl: given.fetchImpl,
		});
		const runtime = sending(body);
		vi.stubGlobal("fetch", runtime.fetchImpl);
		await recordSearch("walk-off", await mkdtemp(path.join(tmpdir(), "bt-ua-search-")));
		for (const { sent } of [given, runtime])
		{
			expect(sent).toHaveLength(1);
			expect(sent[0]!.headers.get("user-agent")).toBe(BT_USER_AGENT);
			expect(sent[0]!.headers.get("accept")).toBe("application/json");
		}
	});

	it("S254 AC 3: a refused recording is thrown after one request, never asked again, and logged once", async () =>
	{
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		let calls = 0;
		const fetchImpl = (async () =>
		{
			calls += 1;
			return new Response("", {
				status: 403,
			});
		}) as unknown as typeof fetch;
		await expect(recordEndpoints([{
			name: "seasons-2027",
			url: seasonsUrl(2027),
		}], await mkdtemp(path.join(tmpdir(), "bt-ua-refused-")), {
			fetchImpl,
		})).rejects.toThrow("HTTP 403");
		expect(calls).toBe(1);
		expect(warn).toHaveBeenCalledTimes(1);
	});
});
