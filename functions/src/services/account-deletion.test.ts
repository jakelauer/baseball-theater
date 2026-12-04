/**
 * The deletion service itself (S77, ADR-028): a store that fails partway leaves
 * the deletion retryable with the same session, and the deletion log
 * re-applies to data a restored backup brings back.
 */
import type { BtSession, UserProfile } from "@bt/domain/types";
import { ACCOUNT_DELETION_PHRASE } from "@bt/domain/api-routes";
import { entitlementsForTier } from "@bt/domain/entitlements";
import type { PersonalDataStore } from "@bt/ports";
import {
	describe, expect, it,
} from "vitest";
import { createDevAccountData } from "../adapters/fixtures/auth.js";
import {
	InMemoryPatreonSnapshotRepository, InMemorySettingsRepository, InMemoryUserRepository,
} from "../adapters/memory/repos.js";
import { handWrittenPatreonMember } from "../adapters/repository-contract.js";
import { deleteAccount, reapplyDeletions } from "./account-deletion.js";
import { downloadFile, requestDownload } from "./data-downloads.js";
import { PATREON_SNAPSHOT_STORE } from "./personal-data.js";

function user(uid: string): UserProfile
{
	return {
		uid,
		email: `${uid}@example.test`,
		displayName: uid,
		patreonUserId: null,
		role: "member",
		entitlements: entitlementsForTier("none"),
		createdAt: "2026-10-24T00:00:00.000Z",
		updatedAt: "2026-10-24T00:00:00.000Z",
	};
}

/** A session issued just now from a sign-in just now, so the recent-sign-in check passes unless `authTime` says otherwise (null: none). */
function sessionOf(uid: string, authTime: number | null = Math.floor(Date.now() / 1000)): BtSession
{
	const issuedAt = Math.floor(Date.now() / 1000);
	return {
		uid,
		role: "member",
		entitlements: entitlementsForTier("none"),
		issuedAt,
		expiresAt: issuedAt + 3600,
		...authTime !== null && {
			authTime,
		},
	};
}

async function seeded()
{
	const users = new InMemoryUserRepository();
	for (const uid of ["fan-1", "fan-2"])
	{
		await users.upsert(user(uid));
		await users.linkIdentity("dev", uid, uid);
	}
	return {
		users,
		deps: createDevAccountData({
			users,
			settings: new InMemorySettingsRepository(),
			patreonSnapshot: new InMemoryPatreonSnapshotRepository(),
		}),
	};
}

describe("deleteAccount", () =>
{
	it("S120 AC 1: the recent sign-in is the provider's authTime, not when BT issued the session", async () =>
	{
		const { users, deps } = await seeded();
		const now = Math.floor(Date.now() / 1000);
		const request = {
			phrase: ACCOUNT_DELETION_PHRASE,
		};
		// Issued just now, but from a sign-in 11 minutes ago (a re-traded ID token): refused.
		expect(await deleteAccount(deps, sessionOf("fan-1", now - 11 * 60), request)).toEqual({
			status: 403,
			error: "reauth_required",
		});
		// No authTime at all (a session from before S120): refused.
		expect(await deleteAccount(deps, sessionOf("fan-1", null), request)).toEqual({
			status: 403,
			error: "reauth_required",
		});
		expect(await users.getByUid("fan-1")).not.toBeNull();
		// A sign-in 9 minutes ago is recent.
		expect(await deleteAccount(deps, sessionOf("fan-1", now - 9 * 60), request)).toBeNull();
		expect(await users.getByUid("fan-1")).toBeNull();
	});

	it("a retry finishes a deletion that failed when a store threw once, with the same session", async () =>
	{
		const { users, deps } = await seeded();
		let failures = 1;
		const flaky: PersonalDataStore = {
			name: "Flaky store",
			exportFor: async () => null,
			deleteFor: async () =>
			{
				if (failures-- > 0) throw new Error("store unavailable");
			},
		};
		deps.stores = [...deps.stores, flaky];
		const session = sessionOf("fan-1");
		const request = {
			phrase: ACCOUNT_DELETION_PHRASE,
		};

		await expect(deleteAccount(deps, session, request)).rejects.toThrow("store unavailable");
		// Nothing that authorizes the retry is gone: the account and its links remain, nothing is logged.
		expect(await users.getByUid("fan-1")).not.toBeNull();
		expect(await deps.deletionLog.list()).toEqual([]);

		expect(await deleteAccount(deps, session, request)).toBeNull();
		expect(await users.exportFor("fan-1")).toBeNull();
		expect(await users.getByUid("fan-2")).not.toBeNull();
		expect((await deps.deletionLog.list()).map((e) => e.uid)).toEqual(["fan-1"]);
	});
});

describe("reapplyDeletions", () =>
{
	it("reapplyDeletions deletes a uid a restored backup brought back, and the log keeps only uid and time", async () =>
	{
		const { users, deps } = await seeded();
		expect(await deleteAccount(deps, sessionOf("fan-1"), {
			phrase: ACCOUNT_DELETION_PHRASE,
		})).toBeNull();

		const log = await deps.deletionLog.list();
		expect(log).toHaveLength(1);
		expect(Object.keys(log[0]!).sort()).toEqual(["deletedAt", "uid"]);

		// A backup from before the deletion is restored.
		await users.upsert(user("fan-1"));
		await users.linkIdentity("dev", "fan-1", "fan-1");
		expect(await reapplyDeletions(deps)).toBe(1);
		expect(await users.exportFor("fan-1")).toBeNull();
		expect(await users.getByUid("fan-2")).not.toBeNull();
	});
});

describe("the Patreon members snapshot in the download and the deletion (S298)", () =>
{
	it("S298 AC 7: a BT user whose account holds a Patreon user id gets that member's row in their download (S80), and account deletion removes it (S77), leaving other members' rows", async () =>
	{
		const users = new InMemoryUserRepository();
		await users.upsert({
			...user("fan-1"),
			patreonUserId: "patreon-hand-written-1",
		});
		await users.linkIdentity("dev", "fan-1", "fan-1");
		const patreonSnapshot = new InMemoryPatreonSnapshotRepository();
		await patreonSnapshot.upsertMembers([handWrittenPatreonMember("patreon-hand-written-1"), handWrittenPatreonMember("not-a-bt-user")], "2026-12-03T00:00:00.000Z");
		const deps = createDevAccountData({
			users,
			settings: new InMemorySettingsRepository(),
			patreonSnapshot,
		});

		const requested = await requestDownload(deps, (await users.getByUid("fan-1"))!);
		const id = "download" in requested ? requested.download.id : "";
		expect((await downloadFile(deps, "fan-1", id))?.stores[PATREON_SNAPSHOT_STORE]).toEqual({
			...handWrittenPatreonMember("patreon-hand-written-1"),
			readAt: "2026-12-03T00:00:00.000Z",
		});

		expect(await deleteAccount(deps, sessionOf("fan-1"), {
			phrase: ACCOUNT_DELETION_PHRASE,
		})).toBeNull();
		expect(await patreonSnapshot.find("patreon-hand-written-1")).toBeNull();
		expect(await patreonSnapshot.find("not-a-bt-user")).not.toBeNull();
		expect(await users.getByUid("fan-1")).toBeNull();
	});

	it("S298 AC 7: reapplyDeletions after a restore deletes the restored member's snapshot row, while the users store still holds the id", async () =>
	{
		const users = new InMemoryUserRepository();
		const fan = {
			...user("fan-1"),
			patreonUserId: "patreon-hand-written-1",
		};
		await users.upsert(fan);
		await users.linkIdentity("dev", "fan-1", "fan-1");
		const patreonSnapshot = new InMemoryPatreonSnapshotRepository();
		const rows = [handWrittenPatreonMember("patreon-hand-written-1"), handWrittenPatreonMember("not-a-bt-user")];
		await patreonSnapshot.upsertMembers(rows, "2026-12-03T00:00:00.000Z");
		const deps = createDevAccountData({
			users,
			settings: new InMemorySettingsRepository(),
			patreonSnapshot,
		});
		expect(await deleteAccount(deps, sessionOf("fan-1"), {
			phrase: ACCOUNT_DELETION_PHRASE,
		})).toBeNull();

		// A backup from before the deletion is restored: the account, its Patreon user id and its snapshot row.
		await users.upsert(fan);
		await users.linkIdentity("dev", "fan-1", "fan-1");
		await patreonSnapshot.upsertMembers([rows[0]!], "2026-12-03T00:00:00.000Z");
		expect(await reapplyDeletions(deps)).toBe(1);
		expect(await patreonSnapshot.find("patreon-hand-written-1")).toBeNull();
		expect(await patreonSnapshot.find("not-a-bt-user")).not.toBeNull();
		expect(await users.getByUid("fan-1")).toBeNull();
	});
});
