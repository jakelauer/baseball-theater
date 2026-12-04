/**
 * The Patreon members snapshot job (S298 AC 5–6) on a fake clock and a fake Patreon (hand-written answers, never the
 * network and never a real member's data), over the in-memory store the shared contract holds to Postgres's answers.
 */
import type { PatreonSnapshotMember } from "@bt/domain/patreon-snapshot";
import { PATREON_SNAPSHOT_RETENTION_DAYS } from "@bt/domain/patreon-snapshot";
import type { PatreonMembersAnswer } from "@bt/ports";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { InMemoryPatreonSnapshotRepository } from "../adapters/memory/repos.js";
import { FixturePatreonCampaignMembers } from "../adapters/patreon/fixture-campaign-members.js";
import { handWrittenPatreonMember } from "../adapters/repository-contract.js";
import {
	PATREON_SNAPSHOT_LATEST_WAIT, PATREON_SNAPSHOT_PAGES_PER_TICK, runPatreonSnapshot,
} from "./patreon-snapshot.js";

const T0 = Date.parse("2026-12-03T12:00:00.000Z");
const MINUTE = 60_000;

/** A fake clock: each tick reads the time it is set to. */
function clock()
{
	let now = T0;
	return {
		now: () => new Date(now),
		at: (ms: number) =>
		{
			now = T0 + ms;
		},
	};
}

/** A hand-written page of `members`, with the next cursor and how many members named a null user. */
function page(members: PatreonSnapshotMember[], next: string | null, skipped = 0): PatreonMembersAnswer
{
	return {
		kind: "page",
		members,
		next,
		skipped,
	};
}

/** A hand-written free follower: no support, no tier (never kept, S298 AC 1(b)). */
function follower(id: string): PatreonSnapshotMember
{
	return {
		...handWrittenPatreonMember(id, 0),
		tiers: [],
		patronStatus: null,
	};
}

let lines: string[];

beforeEach(() =>
{
	lines = [];
	const keep = (...args: unknown[]) =>
	{
		lines.push(args.map(String).join(" "));
	};
	vi.spyOn(console, "log").mockImplementation(keep);
	vi.spyOn(console, "warn").mockImplementation(keep);
});

afterEach(() =>
{
	vi.restoreAllMocks();
});

describe("runPatreonSnapshot (S298)", () =>
{
	it("S298 AC 5: three pages over two ticks with a cap of two, complete after the third; only members who paid are kept (AC 1(b))", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([
			[null, page([handWrittenPatreonMember("p-1"), follower("f-1")], "c2")],
			["c2", page([handWrittenPatreonMember("p-2", 500)], "c3")],
			["c3", page([handWrittenPatreonMember("p-3", 0)], null)],
		]);
		const time = clock();
		const deps = {
			snapshot,
			members,
			now: time.now,
			pagesPerTick: 2,
		};
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, "c2"]);
		expect(await snapshot.progress()).toMatchObject({
			cursor: "c3",
			completedAt: null,
		});
		time.at(MINUTE);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, "c2", "c3"]);
		expect(await snapshot.progress()).toMatchObject({
			completedAt: new Date(T0 + MINUTE).toISOString(),
			memberCount: 3,
		});
		expect(await snapshot.find("f-1")).toBeNull();
		// p-3 has no support yet but is entitled to a paid tier: kept.
		expect(await snapshot.find("p-3")).not.toBeNull();
		expect(await snapshot.find("p-2")).not.toBeNull();
		expect((await snapshot.find("p-1"))?.readAt).toBe(new Date(T0).toISOString());
		expect(PATREON_SNAPSHOT_PAGES_PER_TICK).toBe(2);
	});

	it("S298 AC 5: a page repeated on a later tick changes nothing, its rows' read time included", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		// The cursor's write fails once after the page's rows were written, so the next tick reads the same page again.
		let failOnce = true;
		const advance = snapshot.advance.bind(snapshot);
		snapshot.advance = async (cursor) =>
		{
			if (failOnce)
			{
				failOnce = false;
				throw new Error("hand-written database failure");
			}
			return advance(cursor);
		};
		const members = new FixturePatreonCampaignMembers([
			[null, page([handWrittenPatreonMember("p-1"), handWrittenPatreonMember("p-2")], "c2")],
			["c2", page([], null)],
		]);
		const time = clock();
		const deps = {
			snapshot,
			members,
			now: time.now,
			pagesPerTick: 1,
		};
		await expect(runPatreonSnapshot(deps)).rejects.toThrow(/storing the cursor failed/);
		const before = [await snapshot.find("p-1"), await snapshot.find("p-2")];
		time.at(5 * MINUTE);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, null]);
		expect([await snapshot.find("p-1"), await snapshot.find("p-2")]).toEqual(before);
		expect(before[0]?.readAt).toBe(new Date(T0).toISOString());
	});

	it("S298 AC 5: once complete, a tick asks Patreon nothing, even with the token still set", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([[null, page([handWrittenPatreonMember("p-1")], null)]]);
		const time = clock();
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		expect(members.asked).toHaveLength(1);
		time.at(MINUTE);
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		expect(members.asked).toHaveLength(1);
	});

	it("S298 AC 5: with no token (no members read), a tick asks nothing and writes no progress", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([[null, page([], null)]]);
		await runPatreonSnapshot({
			snapshot,
			now: clock().now,
		});
		expect(members.asked).toEqual([]);
		expect((await snapshot.progress()).cursor).toBeNull();
		expect((await snapshot.progress()).completedAt).toBeNull();
	});

	it("S298 AC 5: a 429 ends the tick, and no read comes before its retry time", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([
			[null, [{
				kind: "later",
				status: 429,
				retryAfterSeconds: 150,
			}, page([handWrittenPatreonMember("p-1")], null)]],
		]);
		const time = clock();
		const deps = {
			snapshot,
			members,
			now: time.now,
		};
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null]);
		time.at(MINUTE);
		await runPatreonSnapshot(deps);
		time.at(2 * MINUTE);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null]);
		time.at(150_000);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, null]);
		expect((await snapshot.progress()).completedAt).not.toBeNull();
	});

	it("S298 AC 5: a 5xx ends the tick with nothing retried inside it, and a later tick asks again", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([
			[null, page([handWrittenPatreonMember("p-1")], "c2")],
			["c2", [{
				kind: "later",
				status: 503,
				retryAfterSeconds: null,
			}, page([], null)]],
		]);
		const time = clock();
		const deps = {
			snapshot,
			members,
			now: time.now,
		};
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, "c2"]);
		time.at(MINUTE);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null, "c2", "c2"]);
		expect((await snapshot.progress()).completedAt).not.toBeNull();
	});

	it("S298 AC 5: a 401 stops the job, logged once, and no later tick asks", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([[null, {
			kind: "refused",
			status: 401,
		}]]);
		const time = clock();
		const deps = {
			snapshot,
			members,
			now: time.now,
		};
		await runPatreonSnapshot(deps);
		time.at(60 * MINUTE);
		await runPatreonSnapshot(deps);
		expect(members.asked).toEqual([null]);
		expect((await snapshot.progress()).refusedStatus).toBe(401);
		expect(lines.filter((line) => line.includes("401"))).toHaveLength(1);
		// A refusal already stored for these credentials is not logged again, even if one were read.
		expect(await snapshot.refuse(403, await members.credentialsFingerprint())).toBe(false);
	});

	it("S298 AC 5: a refusal stops the job only for the credentials it refused; a changed token reads again", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const refusedToken = new FixturePatreonCampaignMembers([[null, {
			kind: "refused",
			status: 403,
		}]], "fingerprint-hand-written-a");
		const time = clock();
		await runPatreonSnapshot({
			snapshot,
			members: refusedToken,
			now: time.now,
		});
		time.at(MINUTE);
		await runPatreonSnapshot({
			snapshot,
			members: refusedToken,
			now: time.now,
		});
		expect(refusedToken.asked).toEqual([null]);
		expect(lines.filter((line) => line.includes("403"))).toHaveLength(1);
		// The owner sets a corrected token: the read starts, and completes.
		const correctedToken = new FixturePatreonCampaignMembers([[null, page([handWrittenPatreonMember("p-1")], null)]], "fingerprint-hand-written-b");
		time.at(2 * MINUTE);
		await runPatreonSnapshot({
			snapshot,
			members: correctedToken,
			now: time.now,
		});
		expect(correctedToken.asked).toEqual([null]);
		expect(await snapshot.progress()).toMatchObject({
			memberCount: 1,
			refusedStatus: null,
			refusedFingerprint: null,
		});
	});

	it("S298 AC 5: a database failure rejects with counts only, never the members it was writing", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		snapshot.upsertMembers = async () =>
		{
			throw new Error("Failed query: insert into patreon_members params: patreon-hand-written-1,6000");
		};
		const members = new FixturePatreonCampaignMembers([[null, page([handWrittenPatreonMember("patreon-hand-written-1")], null)]]);
		const error = await runPatreonSnapshot({
			snapshot,
			members,
			now: clock().now,
		}).catch((e: unknown) => e);
		expect(error).toBeInstanceOf(Error);
		expect((error as Error).message).toMatch(/patreon snapshot: writing a page of 1 members failed/);
		expect((error as Error).message).not.toContain("patreon-hand-written-1");
		expect((error as Error).message).not.toContain("6000");
		expect((error as Error).cause).toBeUndefined();
	});

	it("S298 AC 5: a read that throws rejects with counts only, never the body it quoted", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([]);
		members.readPage = async () =>
		{
			throw new Error('Unexpected token \'<\', ..."patreon-hand-written-1","cents":<6020 is not valid JSON');
		};
		const error = await runPatreonSnapshot({
			snapshot,
			members,
			now: clock().now,
		}).catch((e: unknown) => e);
		expect((error as Error).message).toMatch(/patreon snapshot: reading a page failed/);
		expect((error as Error).message).not.toContain("patreon-hand-written-1");
		expect((error as Error).cause).toBeUndefined();
	});

	it("S298 AC 5: a read Patreon answered with a status BT can't use rejects naming that status, and nothing else", async () =>
	{
		const members = new FixturePatreonCampaignMembers([]);
		members.readPage = async () =>
		{
			throw Object.assign(new Error("Patreon answered the members read 400: patreon-hand-written-1"), {
				status: 400,
			});
		};
		const error = await runPatreonSnapshot({
			snapshot: new InMemoryPatreonSnapshotRepository(),
			members,
			now: clock().now,
		}).catch((e: unknown) => e);
		expect((error as Error).message).toBe("patreon snapshot: reading a page failed (Patreon answered 400)");
	});

	it("S298 AC 5: a 429's wait is honoured however long, and one too large to store parks the job at the latest storable time", async () =>
	{
		const tooLong = (seconds: number) => new FixturePatreonCampaignMembers([[null, [{
			kind: "later",
			status: 429,
			retryAfterSeconds: seconds,
		}, page([], null)]]]);
		// About 32 years: honoured to the second, and a tick an hour later asks nothing.
		const decades = new InMemoryPatreonSnapshotRepository();
		const slow = tooLong(1e9);
		const time = clock();
		await runPatreonSnapshot({
			snapshot: decades,
			members: slow,
			now: time.now,
		});
		expect((await decades.progress()).notBefore).toBe(new Date(T0 + 1e12).toISOString());
		time.at(60 * MINUTE);
		await runPatreonSnapshot({
			snapshot: decades,
			members: slow,
			now: time.now,
		});
		expect(slow.asked).toEqual([null]);
		// Past what a Date can hold: no RangeError, parked at the latest time the job's text comparison still orders.
		const never = new InMemoryPatreonSnapshotRepository();
		const slower = tooLong(1e15);
		await runPatreonSnapshot({
			snapshot: never,
			members: slower,
			now: time.now,
		});
		expect((await never.progress()).notBefore).toBe(PATREON_SNAPSHOT_LATEST_WAIT);
		time.at(120 * MINUTE);
		await runPatreonSnapshot({
			snapshot: never,
			members: slower,
			now: time.now,
		});
		expect(slower.asked).toEqual([null]);
		// A wait over a day is logged, as a number of seconds only.
		expect(lines.filter((line) => /asked BT to wait \d+ s/.test(line))).toHaveLength(2);
	});

	it("S298 AC 5: the log lines hold counts and statuses only, never a member's id or figure", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const member = {
			...handWrittenPatreonMember("patreon-user-8675309", 123_457),
			pledgeRelationshipStart: "2019-07-04T00:00:00.000Z",
		};
		const members = new FixturePatreonCampaignMembers([
			[null, page([member, follower("follower-5551212")], "c2", 1)],
			["c2", [{
				kind: "later",
				status: 429,
				retryAfterSeconds: 1,
			}, page([], null)]],
		]);
		const time = clock();
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		time.at(MINUTE);
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		time.at((PATREON_SNAPSHOT_RETENTION_DAYS + 1) * 24 * 60 * MINUTE);
		await runPatreonSnapshot({
			snapshot,
			now: time.now,
		});
		expect(lines.length).toBeGreaterThanOrEqual(4);
		// A member whose user is null is counted, never named.
		expect(lines.filter((line) => line.includes("1 named no user"))).toHaveLength(1);
		for (const line of lines)
		{
			for (const secret of ["8675309", "5551212", "123457", "1234.57", "2019-07-04", "Hand-written tier", "tier-hand-written", "former_patron"])
			{
				expect(line).not.toContain(secret);
			}
		}
	});

	it("S298 AC 6: each tick deletes the rows read more than PATREON_SNAPSHOT_RETENTION_DAYS ago; the completion record stays", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const members = new FixturePatreonCampaignMembers([[null, page([handWrittenPatreonMember("p-1"), handWrittenPatreonMember("p-2")], null)]]);
		const time = clock();
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		await snapshot.upsertMembers([handWrittenPatreonMember("later")], new Date(T0 + 2 * 24 * 60 * MINUTE).toISOString());
		const day = 24 * 60 * MINUTE;
		// On the line: kept.
		time.at(PATREON_SNAPSHOT_RETENTION_DAYS * day);
		await runPatreonSnapshot({
			snapshot,
			now: time.now,
		});
		expect(await snapshot.find("p-1")).not.toBeNull();
		// A day past it: the snapshot's rows go, the row read later stays, and the record (when, how many) remains.
		time.at((PATREON_SNAPSHOT_RETENTION_DAYS + 1) * day);
		await runPatreonSnapshot({
			snapshot,
			now: time.now,
		});
		expect(await snapshot.find("p-1")).toBeNull();
		expect(await snapshot.find("p-2")).toBeNull();
		expect(await snapshot.find("later")).not.toBeNull();
		time.at((PATREON_SNAPSHOT_RETENTION_DAYS + 3) * day);
		await runPatreonSnapshot({
			snapshot,
			members,
			now: time.now,
		});
		expect(await snapshot.find("later")).toBeNull();
		expect(await snapshot.progress()).toMatchObject({
			completedAt: new Date(T0).toISOString(),
			memberCount: 2,
		});
		expect(members.asked).toHaveLength(1);
	});
});
