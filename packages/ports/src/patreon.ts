/**
 * The Patreon members snapshot's two ports (S298): one read of BT's campaign members with the creator's token, and
 * the store S259 reads a linking fan's old tier from. Why it exists: the owner plans to retire BT's Patreon tiers,
 * after which Patreon names no tier for anyone (S258's `**Patreon API check:**`: `currently_entitled_tiers` holds only
 * what a member is entitled to now), and only the creator's token reads every member of the campaign. The owner chose
 * to read them first (2026-12-03: *"Yes, snapshot first (Recommended)"*, *"rows are deleted once claimed and the rest
 * age out after a set time"*). Nothing here is a webhook, a user token or a recurring read (S259's Notes: the full
 * connector is *"Not yet"*).
 */
import type { PatreonSnapshotMember, PatreonSnapshotRow } from "@bt/domain/patreon-snapshot";

/** One page of the campaign's members, and the cursor of the next (null on the last page). */
export interface PatreonMembersPage
{
	kind: "page";
	/** Every member on the page, as the snapshot would keep them; the job drops those who never paid (S298 AC 1(b)). */
	members: PatreonSnapshotMember[];
	next: string | null;
	/**
	 * Members on the page whose `user` is null (a Patreon account gone), which the snapshot can't key and so leaves out;
	 * the job logs the count. A member with no `user` relationship at all is unreadable instead (the request asks for it).
	 */
	skipped: number;
}

/**
 * Patreon asked BT to come back later: a 429 (with `retryAfterSeconds` from its answer when it gave one) or a 5xx
 * (none). The job ends its tick and asks again on a later one.
 */
export interface PatreonMembersLater
{
	kind: "later";
	status: number;
	retryAfterSeconds: number | null;
}

/**
 * Patreon refused the read: a 401 or 403 (the token) or a 404 (a wrong campaign id). The job stops
 * and asks nothing more until the token or the campaign id changes ({@link PatreonCampaignMembers.credentialsFingerprint}).
 */
export interface PatreonMembersRefused
{
	kind: "refused";
	status: number;
}

export type PatreonMembersAnswer = PatreonMembersPage | PatreonMembersLater | PatreonMembersRefused;

/**
 * Reads BT's Patreon campaign members a page at a time with the creator's token (S298 AC 3): an HTTP adapter in
 * production (`functions/src/adapters/patreon/`), a double with hand-written answers in tests. An implementation asks
 * Patreon for no field beyond what {@link PatreonSnapshotMember} keeps, and sends one request a call, never retrying.
 * An answer it can't read (a network failure, a body that isn't the members document) throws.
 */
export interface PatreonCampaignMembers
{
	/** The page at `cursor` (null for the first). */
	readPage(cursor: string | null): Promise<PatreonMembersAnswer>;
	/**
	 * An opaque digest of the credentials it reads with (the token and the campaign id), never either value, so a
	 * refusal recorded under one pair stops the job only until the owner sets another.
	 */
	credentialsFingerprint(): Promise<string>;
}

/**
 * Where the snapshot's read stands (S298 AC 5): the paging cursor to ask next (null before the first page), when
 * the read completed and how many members were kept then (both null until then), the time before which a 429 asked
 * BT not to ask again (null when none), and the status that refused the read (401, 403 or 404; null when none) with the
 * fingerprint of the credentials it refused (`PatreonCampaignMembers.credentialsFingerprint`; null when none).
 */
export interface PatreonSnapshotProgress
{
	cursor: string | null;
	completedAt: string | null;
	memberCount: number | null;
	notBefore: string | null;
	refusedStatus: number | null;
	refusedFingerprint: string | null;
}

/**
 * The snapshot's store (S298 AC 4): its members, keyed by Patreon user id, and the read's progress (one record, which
 * outlives every member's row and holds no personal data). Postgres in the Worker, a double in tests; one contract
 * runs against both (`describePatreonSnapshotContract`). Only the snapshot job, S259's claim and the personal-data
 * store read it; no route serves it.
 */
export interface PatreonSnapshotRepository
{
	/**
	 * Writes `members`, read at `readAt`, in one statement: a member not yet kept is inserted with that read time; one
	 * already kept has its fields set and keeps its first read time, so a page read twice changes nothing (ADR-022) and
	 * the age-out counts from the first read.
	 */
	upsertMembers(members: readonly PatreonSnapshotMember[], readAt: string): Promise<void>;
	/** The member's row, or null. */
	find(patreonUserId: string): Promise<PatreonSnapshotRow | null>;
	/**
	 * Reads the member's row and deletes it, in one statement, so S259 can take it inside its claim's transaction and a
	 * row is deleted once claimed (owner: *"rows are deleted once claimed"*). Null, deleting nothing, when there is none.
	 */
	take(patreonUserId: string): Promise<PatreonSnapshotRow | null>;
	/** Deletes every row first read before `line` (an ISO time, `patreonSnapshotAgeOutLine`) in one statement; how many. */
	deleteReadBefore(line: string): Promise<number>;
	progress(): Promise<PatreonSnapshotProgress>;
	/** Stores the cursor to ask next, clearing any 429 wait and any refusal (the credentials now read). */
	advance(cursor: string): Promise<void>;
	/** Marks the read complete at `at`, counting the members kept then and clearing any wait or refusal; returns that count. */
	complete(at: string): Promise<number>;
	/** Asks the job not to read before `notBefore` (a 429's wait). */
	waitUntil(notBefore: string): Promise<void>;
	/**
	 * Records the status that refused the read under the credentials' `fingerprint`; true only when it is stored, that
	 * is, when no refusal is stored for that fingerprint already, so it is logged once for each pair of credentials.
	 */
	refuse(status: number, fingerprint: string): Promise<boolean>;
}
