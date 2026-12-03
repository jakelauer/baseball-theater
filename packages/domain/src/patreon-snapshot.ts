/**
 * The Patreon members snapshot's rules (S298). The owner plans to retire BT's Patreon tiers, and once they are gone
 * Patreon names no tier for anyone: S258's `**Patreon API check:**` found `currently_entitled_tiers` holds only what a
 * member is entitled to now. So, before the tiers are retired, BT reads its campaign's members once with the creator's
 * token and keeps just enough for S259 to recognise a backer who links Patreon later (owner, 2026-12-03, asked whether
 * to snapshot the campaign first: *"Yes, snapshot first (Recommended)"*, its option reading *"rows are deleted once
 * claimed and the rest age out after a set time"*).
 *
 * The rules here are the snapshot's two decisions, each the owner's (S298 AC 1): which members are kept
 * ({@link patreonMemberEverPaid}) and how long an unclaimed row is kept ({@link PATREON_SNAPSHOT_RETENTION_DAYS},
 * decided by {@link patreonSnapshotAgeOutLine}). Pure, so the job, the repository and S259 share one answer (ADR-025).
 * The age-out follows the data downloads' rule (`downloadExpiresAt` and `downloadExpired`, `downloads.ts`): a named
 * number of days, one function giving the ISO line, and a plain ISO comparison against it.
 */

/** A tier a member was entitled to when the snapshot read them: Patreon's tier id, its title and its amount in cents. */
export interface PatreonSnapshotTier
{
	id: string;
	title: string;
	amountCents: number;
}

/**
 * One member of BT's campaign as the snapshot keeps them (S298 AC 3), and nothing else: no email, name, address,
 * note or member id. `patronStatus` is Patreon's `patron_status` (`active_patron`, `declined_patron`,
 * `former_patron`, or null), `pledgeRelationshipStart` its `pledge_relationship_start` (an ISO time, or null), and
 * `tiers` the member's `currently_entitled_tiers` at the read.
 */
export interface PatreonSnapshotMember
{
	/** The Patreon user id, from the member's `user` relationship: what S259 reads once a fan links Patreon. */
	patreonUserId: string;
	tiers: PatreonSnapshotTier[];
	patronStatus: string | null;
	/** `campaign_lifetime_support_cents`: everything the member has ever paid BT's campaign, 0 if never. */
	campaignLifetimeSupportCents: number;
	pledgeRelationshipStart: string | null;
}

/** A kept member and when the snapshot first read them (an ISO time, kept by every later write: S298 AC 5). */
export interface PatreonSnapshotRow extends PatreonSnapshotMember
{
	readAt: string;
}

/**
 * How long an unclaimed snapshot row is kept, in days from its first read (S298 AC 1(a)). Owner, 2026-12-03, asked
 * how long, with one year recommended as a full season and its off-season for a backer to come back and link:
 * *"One year (Recommended)"*.
 */
export const PATREON_SNAPSHOT_RETENTION_DAYS = 365;

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * The read time before which a row has aged out at `now` (S298 AC 6): exactly {@link PATREON_SNAPSHOT_RETENTION_DAYS}
 * days earlier, as an ISO time. A row read at that instant or later is kept; one read before it is deleted. The
 * repository deletes by comparing its stored ISO read times with this line, which every writer formats with
 * `toISOString`, so text order is time order.
 */
export function patreonSnapshotAgeOutLine(now: Date): string
{
	return new Date(now.getTime() - PATREON_SNAPSHOT_RETENTION_DAYS * DAY_MS).toISOString();
}

/** Whether a row read at `readAt` has aged out at `now`: read before {@link patreonSnapshotAgeOutLine}. */
export function isPatreonSnapshotAgedOut(readAt: string, now: Date): boolean
{
	return readAt < patreonSnapshotAgeOutLine(now);
}

/**
 * Whether the snapshot keeps a member (S298 AC 1(b)): only one who ever paid, that is, with lifetime support above 0
 * (`campaign_lifetime_support_cents`, *"`0` if never paid"*) or an entitled tier that costs something (`amount_cents`
 * above 0). Owner, 2026-12-03, asked whether to keep every member or only those who ever paid (`campaign_lifetime_support_cents`
 * above 0 or an entitled tier; a free follower has no backer level to recognise, and keeping them keeps personal data
 * with no use, ADR-028): *"Only those who paid (Recommended)"*. So a member on a paid tier not charged yet (a free
 * trial) is kept, and a free follower, on a free tier or none with nothing paid, is not.
 */
export function patreonMemberEverPaid(member: Pick<PatreonSnapshotMember, "campaignLifetimeSupportCents" | "tiers">): boolean
{
	return member.campaignLifetimeSupportCents > 0 || member.tiers.some((tier) => tier.amountCents > 0);
}
