/**
 * S2: the 823823 fixtures (CHC @ MIA, 2026-09-05, Final 6–5) are derived, not typed.
 * `recordNormalized` — the recorder's own normalized path — runs against an injected
 * `fetch` that answers each upstream URL with its committed recording in
 * `fixtures/raw/`, so the box score and per-inning linescore come through the same
 * mappers as live data, with no network — and the editorial recap with them (S10).
 * Then the API serves them.
 *
 * Savant's figures (S103) are BT's stored projection, kept in the game file, while
 * Savant's raw recording lives with the private Savant package (ADR-031, S296): the
 * regeneration's Savant read is a fake package answering the committed file's own
 * `savant` projection (as `FixtureClient.fetchSavantGameFeed` reads it), so every
 * field, `savant` included, is still regenerated and byte-compared.
 */
import {
	mkdtempSync, readFileSync, rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { SavantPitch } from "@bt/domain/savant";
import { HttpMlbStatsClient } from "../adapters/http/mlb.js";
import { fixtureGet } from "../handlers/fixture-request.js";
import { FAKE_SAVANT_BASE_URL, fakeSavant } from "../test/fake-savant.js";
import { recordedFetch } from "./live-fixture.js";
import { recordNormalized } from "./recorder.js";
import type { RecorderTarget } from "./recorder.js";

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../fixtures");
const TARGET: RecorderTarget = {
	date: "2026-09-05",
	gamePk: 823823,
};

let out: string | undefined;

afterEach(() =>
{
	if (out) rmSync(out, {
		recursive: true,
		force: true,
	});
	out = undefined;
});

describe("823823 fixtures (S2)", () =>
{
	it("regenerates game-823823.json and plays-823823.json offline from fixtures/raw/, equal to the committed files", async () =>
	{
		out = mkdtempSync(path.join(tmpdir(), "fixture-823823-"));
		const recorded = recordedFetch(path.join(FIXTURES, "raw"), TARGET);
		const committed = JSON.parse(readFileSync(path.join(FIXTURES, "game-823823.json"), "utf8")) as { savant: SavantPitch[] };
		const client = new HttpMlbStatsClient({
			// MLB's URLs answered by their recordings; the fake Savant package's one request answered OK.
			fetchImpl: async (input, init) => (String(input).startsWith(FAKE_SAVANT_BASE_URL) ? new Response("{}") : recorded(input, init)),
			savant: fakeSavant({
				pitches: (gamePk) => (gamePk === TARGET.gamePk ? committed.savant.map(({ version: _version, ...pitch }) => pitch) : null),
			}),
			now: () => new Date("2026-09-05T23:00:00.000Z"),
		});
		await recordNormalized(client, TARGET, out);

		for (const file of ["game-823823.json", "plays-823823.json"])
		{
			expect(readFileSync(path.join(out, file), "utf8"), file).toBe(readFileSync(path.join(FIXTURES, file), "utf8"));
		}
	});

	it("S253 AC 1: GET /api/v1/games/823823 serves the Conforto clip's MLB.com page, so the field survives the route", async () =>
	{
		const res = await fixtureGet("/api/v1/games/823823");
		expect(res.status).toBe(200);
		const game = await res.json() as { highlights: { id: string;
			mlbPageUrl?: string | null; }[]; };
		const clip = game.highlights.find((highlight) => highlight.id === "conforto-clubs-cubs-200th-homer-in-close-win");
		expect(clip?.mlbPageUrl).toBe("https://www.mlb.com/video/conforto-clubs-cubs-200th-homer-in-close-win");
	});

	it("GET /api/v1/games/823823 serves the box score and every inning", async () =>
	{
		const res = await fixtureGet("/api/v1/games/823823");
		expect(res.status).toBe(200);
		const game = await res.json() as {
			boxscore: { teams: { away: { batting: unknown[] };
				home: { batting: unknown[] }; };
			info: { label: string;
				value: string; }[]; };
			linescore: { innings: unknown[] };
		};
		expect(game.boxscore.teams.away.batting.length).toBeGreaterThan(0);
		expect(game.boxscore.teams.home.batting.length).toBeGreaterThan(0);
		expect(game.boxscore.info).toContainEqual({
			label: "Venue",
			value: "loanDepot park.",
		});
		expect(game.linescore.innings).toHaveLength(9);
	});

	it("recap: GET /api/v1/games/823823 serves the recap derived from the recording (S10)", async () =>
	{
		const committed = JSON.parse(readFileSync(path.join(FIXTURES, "game-823823.json"), "utf8")) as { recap: unknown };
		const game = await (await fixtureGet("/api/v1/games/823823")).json() as { recap: { headline: string;
			text: string; }; };
		expect(game.recap).toEqual(committed.recap);
		expect(game.recap.headline).toMatch(/^Zeferjahn records 1st Cubs save/);
		expect(game.recap.text.length).toBeGreaterThan(20);
	});
});
