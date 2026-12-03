import {
	describe, expect, it,
} from "vitest";
import {
	isPatreonSnapshotAgedOut, PATREON_SNAPSHOT_RETENTION_DAYS, patreonMemberEverPaid, patreonSnapshotAgeOutLine,
} from "./patreon-snapshot.js";

describe("the Patreon members snapshot's rules (S298)", () =>
{
	it("S298 AC 1(a): an unclaimed row is kept one year, the owner's answer", () =>
	{
		expect(PATREON_SNAPSHOT_RETENTION_DAYS).toBe(365);
	});

	// Hand-written members, named as such: never a real member's data.
	it.each([
		["never paid, no tier: a free follower", 0, 0, false],
		["paid once, no tier now: a former backer", 500, 0, true],
		["a tier now, nothing paid yet", 0, 1, true],
		["a tier and support", 6000, 1, true],
		["one cent", 1, 0, true],
	])("S298 AC 1(b): %s", (_case, cents, tierCount, kept) =>
	{
		expect(patreonMemberEverPaid({
			campaignLifetimeSupportCents: cents,
			tiers: Array.from({
				length: tierCount,
			}, (_, i) => ({
				id: `tier-${i}`,
				title: `Hand-written tier ${i}`,
				amountCents: 500,
			})),
		})).toBe(kept);
	});

	const now = new Date("2027-12-03T12:00:00.000Z");
	const daysBefore = (days: number) => new Date(now.getTime() - days * 24 * 60 * 60 * 1000).toISOString();

	it("S298 AC 6: the age-out line is exactly PATREON_SNAPSHOT_RETENTION_DAYS before now", () =>
	{
		expect(patreonSnapshotAgeOutLine(now)).toBe("2026-12-03T12:00:00.000Z");
		expect(patreonSnapshotAgeOutLine(now)).toBe(daysBefore(PATREON_SNAPSHOT_RETENTION_DAYS));
	});

	it.each([
		["a day inside the line", PATREON_SNAPSHOT_RETENTION_DAYS - 1, false],
		["on the line", PATREON_SNAPSHOT_RETENTION_DAYS, false],
		["a day past the line", PATREON_SNAPSHOT_RETENTION_DAYS + 1, true],
		["read today", 0, false],
	])("S298 AC 6: a row read %s", (_case, days, agedOut) =>
	{
		expect(isPatreonSnapshotAgedOut(daysBefore(days), now)).toBe(agedOut);
	});

	it("S298 AC 6: a millisecond before the line has aged out, the line itself has not", () =>
	{
		const line = Date.parse(patreonSnapshotAgeOutLine(now));
		expect(isPatreonSnapshotAgedOut(new Date(line - 1).toISOString(), now)).toBe(true);
		expect(isPatreonSnapshotAgedOut(new Date(line).toISOString(), now)).toBe(false);
	});
});
