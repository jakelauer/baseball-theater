/**
 * S45: the Worker's bundled fixtures are the committed files, all of them that the
 * fixture client reads by name — so a new committed schedule or game can't silently
 * 404 in `pnpm dev` while Node tests pass.
 */
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
	describe, expect, it,
} from "vitest";
import {
	BUNDLED_FIXTURES, bundledFixtureFiles, createBundledFixtureClient,
} from "./bundled.js";

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");

/**
 * What `FixtureClient` reads by name: `schedule-<date>`, `game-<pk>`, `plays-<pk>`, `standings-<date>`
 * (the mapped table, `fetchStandings`' fallback for a day with no recording), `players-*`, and from `raw/`
 * the play-metrics recordings (S93), the player of the game (S99), the GraphQL game content (S94), the season calendars and World
 * Series (S111), each day's recorded table, `raw/standings-<date>` (S160, which `fetchStandings` maps
 * first), and each season's final and spring standings (S128) — a season's table with no date, which
 * before its first game lists the new season's teams (S139 reads 2027's for the regular season's blank
 * list), included, and each recorded highlight search, `search-<words>` (S5) or a filtered one,
 * `search[-<words>]--<filter>-<value>…` (S72). A recording with a suffix after its date (`-wildcard`,
 * `-spring-regular`) is never served.
 */
const SERVED = new RegExp(`^(${[
	String.raw`schedule-\d{4}-\d{2}-\d{2}`, String.raw`game-\d+`, String.raw`plays-\d+`, String.raw`standings-\d{4}-\d{2}-\d{2}`, "players-.+",
	String.raw`raw/playmetrics-\d+`, String.raw`raw/potg-\d+`, String.raw`raw/uniforms-\d+`, String.raw`raw/rulesettings-\d+`, String.raw`raw/graphql-content-\d+`, String.raw`raw/seasons-\d{4}`, String.raw`raw/worldseries-\d{4}`,
	String.raw`raw/standings-\d{4}-(?:final|spring)`, String.raw`raw/standings-\d{4}-\d{2}-\d{2}`, "search-[a-z0-9-]+",
].join("|")})\\.json$`);

describe("bundled fixtures (S45)", () =>
{
	it("bundles exactly the committed fixtures the client serves, unchanged", () =>
	{
		const committed = [...readdirSync(FIXTURES), ...readdirSync(path.join(FIXTURES, "raw")).map((name) => `raw/${name}`)]
			.filter((name) => SERVED.test(name)).sort();
		expect(Object.keys(BUNDLED_FIXTURES).sort()).toEqual(committed);
		for (const name of committed)
		{
			expect(BUNDLED_FIXTURES[name], name).toEqual(JSON.parse(readFileSync(path.join(FIXTURES, name), "utf8")));
		}
	});

	it("the guard covers S139's recordings: without them in bundled.ts it fails", () =>
	{
		// The new season's team list and the clinched-day table (mapped, and MLB's recording S160 maps) are read by name, so the guard must match them.
		for (const name of ["raw/standings-2027-final.json", "standings-2026-09-12.json", "raw/standings-2026-09-12.json"])
		{
			expect(SERVED.test(name), name).toBe(true);
			const { [name]: _left, ...without } = BUNDLED_FIXTURES;
			const committed = [...readdirSync(FIXTURES), ...readdirSync(path.join(FIXTURES, "raw")).map((file) => `raw/${file}`)]
				.filter((file) => SERVED.test(file)).sort();
			expect(Object.keys(without).sort()).not.toEqual(committed);
		}
		// The combined-types and playoff recordings are evidence for the ledger, never served, so never bundled.
		expect(SERVED.test("raw/standings-2026-final-wildcard.json")).toBe(false);
	});

	it("S296 AC 5: the fixtures hold none of Savant's recordings, so the bundled client answers no field drawing and reads the projected figures", async () =>
	{
		// Savant's raw recordings (its game feed and field drawings) live with the private Savant package (ADR-031).
		const raw = readdirSync(path.join(FIXTURES, "raw")).filter((name) => /^savant-/.test(name));
		expect(raw).toEqual([]);
		expect(readdirSync(FIXTURES).filter((name) => /^savant-/.test(name))).toEqual([]);
		for (const venueId of [4169, 3313, 1]) expect(await createBundledFixtureClient().fetchVenueField(venueId)).toBeNull();
		// The figures projected into the game file (BT's stored shape) stay, so the bundled client still answers them.
		expect(await createBundledFixtureClient().fetchSavantGameFeed(823823)).toHaveLength(340);
	});

	it("an unknown fixture rejects like a missing file", async () =>
	{
		await expect(bundledFixtureFiles.read("game-1.json")).rejects.toThrow(/no bundled fixture/);
		expect(await bundledFixtureFiles.list()).toContain("schedule-2024-07-04.json");
	});
});
