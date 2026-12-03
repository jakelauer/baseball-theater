/**
 * BT's Patreon campaign members, read with the creator's token (S298 AC 3): the production `PatreonCampaignMembers`.
 * It exists because the owner chose to snapshot the campaign before retiring its tiers (2026-12-03: *"Yes, snapshot
 * first (Recommended)"*), and only the creator's token reads every member (S258's `**Patreon API check:**`).
 *
 * What it asks, from S298's `**Patreon API check (members):**` (read 2026-12-03 at https://docs.patreon.com/):
 * `GET /api/oauth2/v2/campaigns/{campaign_id}/members` (scope `campaigns.members`, up to 1000 members a page),
 * `include=currently_entitled_tiers,user`, `fields[member]=patron_status,campaign_lifetime_support_cents,
 * pledge_relationship_start` and `fields[tier]=title,amount_cents`, and no `fields[user]`: Patreon returns only the
 * fields asked for, and the user's id comes from the member's `user` relationship. Nothing else is asked for (no
 * email, name, address, note or pledge history), so nothing else can be kept. Paging follows
 * `meta.pagination.cursors.next` (null or absent on the last page) through `page[cursor]`.
 *
 * One request a call, never retried (the job decides when to ask again): a 429 answers `later` with the
 * `retry_after_seconds` Patreon's docs name in its body, or a `Retry-After` header if one comes instead; a 5xx answers
 * `later`; a 401 or 403 `refused`; any other status, or a body that isn't the members document, throws. Its global
 * `fetch` goes to `www.patreon.com` only, so law L19's `NOT_MLB` list names this file.
 */
import type { PatreonSnapshotMember, PatreonSnapshotTier } from "@bt/domain";
import type { PatreonCampaignMembers, PatreonMembersAnswer } from "@bt/ports";

/** Patreon's API v2 root. */
export const PATREON_API_BASE = "https://www.patreon.com/api/oauth2/v2";

/** The member fields the snapshot keeps (S298 AC 3), and the only ones asked for. */
export const PATREON_MEMBER_FIELDS = ["patron_status", "campaign_lifetime_support_cents", "pledge_relationship_start"] as const;

/** The tier fields the snapshot keeps, and the only ones asked for. */
export const PATREON_TIER_FIELDS = ["title", "amount_cents"] as const;

/** Members a page: Patreon's most (1000, without pledge history), so a campaign takes as few requests as it can. */
export const PATREON_MEMBERS_PAGE_SIZE = 1000;

type Fetch = (input: string, init?: RequestInit) => Promise<Response>;

/** The URL of the members page at `cursor` (null for the first). */
export function patreonMembersUrl(campaignId: string, cursor: string | null): string
{
	const params = new URLSearchParams({
		"include": "currently_entitled_tiers,user",
		"fields[member]": PATREON_MEMBER_FIELDS.join(","),
		"fields[tier]": PATREON_TIER_FIELDS.join(","),
		"page[count]": String(PATREON_MEMBERS_PAGE_SIZE),
	});
	if (cursor !== null) params.set("page[cursor]", cursor);
	return `${PATREON_API_BASE}/campaigns/${encodeURIComponent(campaignId)}/members?${params.toString()}`;
}

type Ref = { id: string;
	type: string; };

function isObject(value: unknown): value is Record<string, unknown>
{
	return typeof value === "object" && value !== null && !Array.isArray(value);
}

function ref(value: unknown): Ref | null
{
	return isObject(value) && typeof value.id === "string" && typeof value.type === "string" ? {
		id: value.id,
		type: value.type,
	} : null;
}

function unreadable(why: string): never
{
	throw new Error(`Patreon's members answer is unreadable: ${why}`);
}

/**
 * The members of one page of Patreon's JSON:API answer, and the next cursor. Every member must name its user (the
 * snapshot is keyed by the Patreon user id); a tier the member names but the page doesn't include is unreadable.
 */
export function parsePatreonMembersPage(body: unknown): { members: PatreonSnapshotMember[];
	next: string | null; }
{
	if (!isObject(body) || !Array.isArray(body.data)) unreadable("no data array");
	const tiers = new Map<string, PatreonSnapshotTier>();
	for (const item of Array.isArray(body.included) ? body.included : [])
	{
		const at = ref(item);
		if (at?.type !== "tier" || !isObject(item)) continue;
		const attributes = isObject(item.attributes) ? item.attributes : {};
		tiers.set(at.id, {
			id: at.id,
			title: typeof attributes.title === "string" ? attributes.title : "",
			amountCents: typeof attributes.amount_cents === "number" ? attributes.amount_cents : 0,
		});
	}
	const members = body.data.map((item): PatreonSnapshotMember =>
	{
		if (!isObject(item)) unreadable("a member is not an object");
		const attributes = isObject(item.attributes) ? item.attributes : {};
		const relationships = isObject(item.relationships) ? item.relationships : {};
		const user = isObject(relationships.user) ? ref(relationships.user.data) : null;
		if (!user) unreadable("a member names no user");
		const entitled = isObject(relationships.currently_entitled_tiers) && Array.isArray(relationships.currently_entitled_tiers.data)
			? relationships.currently_entitled_tiers.data
			: [];
		return {
			patreonUserId: user.id,
			tiers: entitled.map((tier) =>
			{
				const id = ref(tier)?.id;
				const found = id === undefined ? undefined : tiers.get(id);
				if (!found) unreadable("a member names a tier the page doesn't include");
				return found;
			}),
			patronStatus: typeof attributes.patron_status === "string" ? attributes.patron_status : null,
			campaignLifetimeSupportCents: typeof attributes.campaign_lifetime_support_cents === "number" ? attributes.campaign_lifetime_support_cents : 0,
			pledgeRelationshipStart: typeof attributes.pledge_relationship_start === "string" ? attributes.pledge_relationship_start : null,
		};
	});
	const meta = isObject(body.meta) ? body.meta : {};
	const pagination = isObject(meta.pagination) ? meta.pagination : {};
	const cursors = isObject(pagination.cursors) ? pagination.cursors : {};
	return {
		members,
		next: typeof cursors.next === "string" && cursors.next !== "" ? cursors.next : null,
	};
}

/** Seconds to wait after a 429: the body's `retry_after_seconds`, else a `Retry-After` header in seconds, else null. */
async function retryAfterSeconds(response: Response): Promise<number | null>
{
	const body: unknown = await response.json().catch(() => null);
	const fromBody = isObject(body) ? body.retry_after_seconds : undefined;
	if (typeof fromBody === "number" && Number.isFinite(fromBody) && fromBody >= 0) return fromBody;
	const header = Number(response.headers.get("Retry-After") ?? Number.NaN);
	return Number.isFinite(header) && header >= 0 ? header : null;
}

/** {@link PatreonCampaignMembers} over Patreon's API v2 with the creator's token (a Worker secret the owner sets). */
export class HttpPatreonCampaignMembers implements PatreonCampaignMembers
{
	constructor(private readonly token: string, private readonly campaignId: string, private readonly fetcher: Fetch = (input, init) => fetch(input, init)) {}

	async readPage(cursor: string | null): Promise<PatreonMembersAnswer>
	{
		const response = await this.fetcher(patreonMembersUrl(this.campaignId, cursor), {
			headers: {
				Authorization: `Bearer ${this.token}`,
			},
		});
		if (response.status === 401 || response.status === 403) return {
			kind: "refused",
			status: response.status,
		};
		if (response.status === 429) return {
			kind: "later",
			status: 429,
			retryAfterSeconds: await retryAfterSeconds(response),
		};
		if (response.status >= 500) return {
			kind: "later",
			status: response.status,
			retryAfterSeconds: null,
		};
		if (!response.ok) throw new Error(`Patreon answered the members read ${response.status}`);
		return {
			kind: "page",
			...parsePatreonMembersPage(await response.json()),
		};
	}
}
