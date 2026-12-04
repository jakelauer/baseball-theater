/**
 * S296 (ADR-031): Savant reaches `functions` through one adapter composing the private package or its stub. AC 5: the
 * stub answers nothing and sends nothing, the composed package is the one the install linked, the live client logs once
 * which it composed and answers Savant's reads with the package it is given. AC 6: every request a package sends goes
 * through the client's own fetch, so it names BT, and a refusal is answered after one request (law L19). The package
 * here is a fake with hand-written answers (`../../test/fake-savant.ts`), never the private package's recordings.
 */
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { SavantPackage } from "@bt/ports";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import {
	FAKE_FIELD_SVG, FAKE_SAVANT_PITCH, fakeFieldUrl, fakeGameFeedUrl, fakeSavant,
} from "../../test/fake-savant.js";
import type { SentRequest } from "../../test/mlb-request-table.js";
import { sentBy } from "../../test/mlb-request-table.js";
import { HttpMlbStatsClient } from "../http/mlb.js";
import { BT_USER_AGENT, REFUSAL_STATUSES } from "../http/user-agent.js";
import { composedSavant } from "./savant.js";
import * as stubModule from "./stub/index.js";

/** The stub, typed as the port the adapter composes it as. */
const stub: SavantPackage = stubModule;

afterEach(() =>
{
	vi.restoreAllMocks();
	vi.unstubAllGlobals();
});

describe("the stub and the composed package (S296 AC 5)", () =>
{
	it("S296 AC 5: the stub answers null to both reads, records nothing, checks nothing, has no recordings folder, and never calls the fetch it is handed", async () =>
	{
		const fetchImpl = vi.fn();
		const reads = stub.createSavantReads(fetchImpl);
		expect(stub.SAVANT_PACKAGE).toBe("stub");
		expect(await reads.fetchSavantGameFeed(823823, 1)).toBeNull();
		expect(await reads.fetchVenueField(4169)).toBeNull();
		expect(await stub.recordSavantGame(fetchImpl, 823823)).toEqual([]);
		expect(await stub.checkSavantIdentity(fetchImpl, 823823)).toEqual([]);
		expect(stub.savantRecordingsDir()).toBeNull();
		expect(fetchImpl).not.toHaveBeenCalled();
	});

	it("S296 AC 5: the composed package is the one the install linked: functions/.savant-ref says stub, or a commit of the private package", () =>
	{
		const refFile = fileURLToPath(new URL("../../../.savant-ref", import.meta.url));
		expect(existsSync(refFile), "pnpm install writes functions/.savant-ref").toBe(true);
		const ref = readFileSync(refFile, "utf8").trim();
		expect(composedSavant.SAVANT_PACKAGE).toBe(ref === "stub" ? "stub" : "package");
		if (ref !== "stub") expect(ref).toMatch(/^([0-9a-f]{40}(-dirty-[0-9a-f]{12})?|unversioned-\d+)$/);
	});

	it("S296 AC 5: the live client logs once which package it composed, and a client given its own package logs nothing", async () =>
	{
		vi.resetModules();
		const info = vi.spyOn(console, "info").mockImplementation(() => undefined);
		const { HttpMlbStatsClient: Fresh } = await import("../http/mlb.js");
		const { composedSavant: composed } = await import("./savant.js");
		new Fresh({
			savant: fakeSavant(),
		});
		expect(info).not.toHaveBeenCalled();
		new Fresh();
		new Fresh();
		expect(info.mock.calls).toEqual([[{
			event: "savant-composed",
			package: composed.SAVANT_PACKAGE,
		}]]);
	});

	it("S296 AC 5: the client answers Savant's reads with the package it is given, handing it its own fetch, its Savant base URL and the pull's time", async () =>
	{
		const { fetchImpl, sent } = sentBy(200);
		const now = new Date("2026-09-05T23:00:00.000Z");
		const client = new HttpMlbStatsClient({
			fetchImpl,
			savantBaseUrl: "https://savant.example",
			savant: fakeSavant(),
			now: () => now,
		});
		expect(await client.fetchSavantGameFeed(823823)).toEqual([{
			...FAKE_SAVANT_PITCH,
			version: now.getTime(),
		}]);
		expect(await client.fetchVenueField(4169)).toBe(FAKE_FIELD_SVG);
		expect(sent.map((request) => request.url)).toEqual([fakeGameFeedUrl(823823, "https://savant.example"), fakeFieldUrl(4169, "https://savant.example")]);
	});

	it("S296 AC 5: composed with the stub, the client asks Savant nothing and answers null, as Savant answering nothing does", async () =>
	{
		const { fetchImpl, sent } = sentBy(200);
		const client = new HttpMlbStatsClient({
			fetchImpl,
			savant: stub,
		});
		expect(await client.fetchSavantGameFeed(823823)).toBeNull();
		expect(await client.fetchVenueField(4169)).toBeNull();
		expect(sent).toEqual([]);
	});
});

describe("law L19 through the package (S296 AC 6)", () =>
{
	/** Both Savant reads of a client over `fetchImpl` and the fake package, each run once (a rejection tolerated). */
	async function readBoth(fetchImpl: typeof fetch): Promise<void>
	{
		const client = new HttpMlbStatsClient({
			fetchImpl,
			savant: fakeSavant(),
		});
		await client.fetchSavantGameFeed(823823).catch(() => undefined);
		await client.fetchVenueField(4169).catch(() => undefined);
	}

	it("S296 AC 6: every request the package sends through the client's fetch says BT_USER_AGENT, its own accept header kept beside it", async () =>
	{
		const { fetchImpl, sent } = sentBy(200);
		await readBoth(fetchImpl);
		expect(sent).toHaveLength(2);
		for (const request of sent) expect(request.headers.get("user-agent")).toBe(BT_USER_AGENT);
		expect(sent.map((request) => request.headers.get("accept"))).toEqual(["application/json", "image/svg+xml"]);
	});

	it("S296 AC 6: through the runtime's fetch (stubbed) too, every Savant request says BT_USER_AGENT", async () =>
	{
		const { fetchImpl, sent } = sentBy(200);
		vi.stubGlobal("fetch", fetchImpl);
		const client = new HttpMlbStatsClient({
			savant: fakeSavant(),
		});
		await client.fetchSavantGameFeed(823823);
		await client.fetchVenueField(4169);
		expect(sent).toHaveLength(2);
		for (const request of sent) expect(request.headers.get("user-agent")).toBe(BT_USER_AGENT);
	});

	it.each([...REFUSAL_STATUSES])("S296 AC 6: each Savant read, answered a %i, sends one request and no second, and answers null", async (status) =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const refused = sentBy(status);
		const client = new HttpMlbStatsClient({
			fetchImpl: refused.fetchImpl,
			savant: fakeSavant(),
		});
		expect(await client.fetchSavantGameFeed(823823)).toBeNull();
		expect(await client.fetchVenueField(4169)).toBeNull();
		expect(refused.sent.map((request: SentRequest) => request.url)).toEqual([fakeGameFeedUrl(823823), fakeFieldUrl(4169)]);
	});
});
