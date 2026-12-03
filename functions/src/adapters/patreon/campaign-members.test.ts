/**
 * The Patreon campaign members adapter (S298 AC 3) against hand-written answers, named as such: a stand-in `fetch`,
 * never the network, never a real member's data.
 */
import {
	describe, expect, it,
} from "vitest";
import {
	HttpPatreonCampaignMembers, parsePatreonMembersPage, PATREON_MEMBERS_PAGE_SIZE, patreonMembersUrl,
} from "./campaign-members.js";

/** A hand-written members page in Patreon's JSON:API shape: two members, one tier, and a user each. */
const handWrittenPage = {
	data: [
		{
			id: "member-uuid-hand-written-1",
			type: "member",
			attributes: {
				patron_status: "active_patron",
				campaign_lifetime_support_cents: 6000,
				pledge_relationship_start: "2020-04-01T00:00:00.000+00:00",
			},
			relationships: {
				currently_entitled_tiers: {
					data: [{
						id: "tier-1",
						type: "tier",
					}],
				},
				user: {
					data: {
						id: "user-1",
						type: "user",
					},
				},
			},
		},
		{
			id: "member-uuid-hand-written-2",
			type: "member",
			attributes: {
				patron_status: null,
				campaign_lifetime_support_cents: 0,
				pledge_relationship_start: null,
			},
			relationships: {
				currently_entitled_tiers: {
					data: [],
				},
				user: {
					data: {
						id: "user-2",
						type: "user",
					},
				},
			},
		},
	],
	included: [
		{
			id: "tier-1",
			type: "tier",
			attributes: {
				title: "Hand-written tier",
				amount_cents: 500,
			},
		},
		{
			id: "user-1",
			type: "user",
			attributes: {},
		},
	],
	meta: {
		pagination: {
			cursors: {
				next: "cursor-2",
			},
			total: 3,
		},
	},
};

/** A stand-in `fetch` answering `response` and recording each request. */
function standIn(response: () => Response)
{
	const requests: { url: string;
		init?: RequestInit; }[] = [];
	return {
		requests,
		fetch: async (url: string, init?: RequestInit) =>
		{
			requests.push({
				url,
				init,
			});
			return response();
		},
	};
}

describe("HttpPatreonCampaignMembers (S298 AC 3)", () =>
{
	it("S298 AC 3: the request asks for the campaign's members with only the kept fields, and no user field", () =>
	{
		const url = new URL(patreonMembersUrl("campaign-hand-written", null));
		expect(url.origin + url.pathname).toBe("https://www.patreon.com/api/oauth2/v2/campaigns/campaign-hand-written/members");
		expect(url.searchParams.get("include")).toBe("currently_entitled_tiers,user");
		expect(url.searchParams.get("fields[member]")).toBe("patron_status,campaign_lifetime_support_cents,pledge_relationship_start");
		expect(url.searchParams.get("fields[tier]")).toBe("title,amount_cents");
		expect(url.searchParams.has("fields[user]")).toBe(false);
		expect(url.searchParams.get("page[count]")).toBe(String(PATREON_MEMBERS_PAGE_SIZE));
		expect(url.searchParams.has("page[cursor]")).toBe(false);
		// Nothing else: no other parameter, no other fields[...] (email, address, note, pledge history).
		expect([...url.searchParams.keys()].sort()).toEqual(["fields[member]", "fields[tier]", "include", "page[count]"]);
		expect(new URL(patreonMembersUrl("c", "cursor-2")).searchParams.get("page[cursor]")).toBe("cursor-2");
	});

	it("S298 AC 3: a page reads each member as only the snapshot's fields, with the creator's token, and the next cursor", async () =>
	{
		const stand = standIn(() => Response.json(handWrittenPage));
		const answer = await new HttpPatreonCampaignMembers("token-hand-written", "campaign-hand-written", stand.fetch).readPage(null);
		expect(stand.requests).toHaveLength(1);
		expect(new Headers(stand.requests[0]!.init?.headers).get("Authorization")).toBe("Bearer token-hand-written");
		expect(answer).toEqual({
			kind: "page",
			next: "cursor-2",
			members: [
				{
					patreonUserId: "user-1",
					tiers: [{
						id: "tier-1",
						title: "Hand-written tier",
						amountCents: 500,
					}],
					patronStatus: "active_patron",
					campaignLifetimeSupportCents: 6000,
					pledgeRelationshipStart: "2020-04-01T00:00:00.000+00:00",
				},
				{
					patreonUserId: "user-2",
					tiers: [],
					patronStatus: null,
					campaignLifetimeSupportCents: 0,
					pledgeRelationshipStart: null,
				},
			],
		});
	});

	it("S298 AC 3: the last page has no next cursor, whether null or absent", () =>
	{
		expect(parsePatreonMembersPage({
			data: [],
			meta: {
				pagination: {
					cursors: {
						next: null,
					},
				},
			},
		})).toEqual({
			members: [],
			next: null,
		});
		expect(parsePatreonMembersPage({
			data: [],
		}).next).toBeNull();
	});

	it("S298 AC 3: an answer that isn't the members document throws", () =>
	{
		expect(() => parsePatreonMembersPage({
			errors: [],
		})).toThrow(/unreadable/);
		expect(() => parsePatreonMembersPage({
			data: [{
				id: "m",
				type: "member",
				relationships: {},
			}],
		})).toThrow(/names no user/);
		expect(() => parsePatreonMembersPage({
			data: [{
				id: "m",
				type: "member",
				relationships: {
					user: {
						data: {
							id: "u",
							type: "user",
						},
					},
					currently_entitled_tiers: {
						data: [{
							id: "missing",
							type: "tier",
						}],
					},
				},
			}],
		})).toThrow(/doesn't include/);
		expect(() => parsePatreonMembersPage({
			data: ["not a member"],
		})).toThrow(/not an object/);
	});

	it.each([
		[401, {
			kind: "refused",
			status: 401,
		}],
		[403, {
			kind: "refused",
			status: 403,
		}],
		[502, {
			kind: "later",
			status: 502,
			retryAfterSeconds: null,
		}],
	])("S298 AC 5: a %i answers %o, in one request", async (status, expected) =>
	{
		const stand = standIn(() => new Response("hand-written", {
			status,
		}));
		expect(await new HttpPatreonCampaignMembers("t", "c", stand.fetch).readPage(null)).toEqual(expected);
		expect(stand.requests).toHaveLength(1);
	});

	it("S298 AC 5: a 429 answers later with the body's retry_after_seconds, else a Retry-After header, else none", async () =>
	{
		const read = (response: Response) => new HttpPatreonCampaignMembers("t", "c", standIn(() => response).fetch).readPage(null);
		expect(await read(Response.json({
			retry_after_seconds: 42,
		}, {
			status: 429,
		}))).toEqual({
			kind: "later",
			status: 429,
			retryAfterSeconds: 42,
		});
		expect(await read(new Response("", {
			status: 429,
			headers: {
				"Retry-After": "7",
			},
		}))).toEqual({
			kind: "later",
			status: 429,
			retryAfterSeconds: 7,
		});
		expect(await read(new Response("", {
			status: 429,
		}))).toEqual({
			kind: "later",
			status: 429,
			retryAfterSeconds: null,
		});
	});

	it("S298 AC 3: another failing status throws, so the job's tick ends without a write", async () =>
	{
		await expect(new HttpPatreonCampaignMembers("t", "c", standIn(() => new Response("", {
			status: 404,
		})).fetch).readPage(null)).rejects.toThrow(/404/);
	});
});
