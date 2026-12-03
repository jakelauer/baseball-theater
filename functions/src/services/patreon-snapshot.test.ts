/**
 * The Patreon members snapshot job (S298 AC 5–6) on a fake clock and a fake Patreon (hand-written answers, never the
 * network and never a real member's data), over the in-memory store the shared contract holds to Postgres's answers.
 */
import type { PatreonSnapshotMember } from "@bt/domain";
import { PATREON_SNAPSHOT_RETENTION_DAYS } from "@bt/domain";
import type { PatreonMembersAnswer } from "@bt/ports";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { InMemoryPatreonSnapshotRepository } from "../adapters/memory/repos.js";
import { FixturePatreonCampaignMembers } from "../adapters/patreon/fixture-campaign-members.js";
import { handWrittenPatreonMember } from "../adapters/repository-contract.js";
import { PATREON_SNAPSHOT_PAGES_PER_TICK, runPatreonSnapshot } from "./patreon-snapshot.js";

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

/** A hand-written page of `members`, with the next cursor. */
function page(members: PatreonSnapshotMember[], next: string | null): PatreonMembersAnswer
{
	return {
		kind: "page",
		members,
		next,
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
		// p-3 has no support but a tier: kept.
		expect(await snapshot.find("p-3")).not.toBeNull();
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
		await expect(runPatreonSnapshot(deps)).rejects.toThrow(/hand-written/);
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
		// A refusal already stored is not logged again, even if one were read.
		expect(await snapshot.refuse(403)).toBe(false);
	});

	it("S298 AC 5: the log lines hold counts and statuses only, never a member's id or figure", async () =>
	{
		const snapshot = new InMemoryPatreonSnapshotRepository();
		const member = {
			...handWrittenPatreonMember("patreon-user-8675309", 123_457),
			pledgeRelationshipStart: "2019-07-04T00:00:00.000Z",
		};
		const members = new FixturePatreonCampaignMembers([
			[null, page([member, follower("follower-5551212")], "c2")],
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
