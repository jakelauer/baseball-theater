/**
 * The Patreon campaign members adapter (S298 AC 3) against hand-written answers, named as such: a stand-in `fetch`,
 * never the network, never a real member's data.
 */
import {
	describe, expect, it,
} from "vitest";
import { BT_USER_AGENT } from "../http/user-agent.js";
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
		expect(new Headers(stand.requests[0]!.init?.headers).get("User-Agent")).toBe(BT_USER_AGENT);
		expect(answer).toEqual({
			kind: "page",
			next: "cursor-2",
			skipped: 0,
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
			skipped: 0,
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
		// A user that is neither a reference nor null: the answer isn't what BT asked for.
		expect(() => parsePatreonMembersPage({
			data: [{
				id: "m",
				type: "member",
				relationships: {
					user: {
						data: "user-hand-written",
					},
				},
			}],
		})).toThrow(/names no user/);
	});

	it("S298 AC 3: a member whose user is null is skipped and counted; one with no user relationship still throws", () =>
	{
		const gone = (id: string) => ({
			id,
			type: "member",
			attributes: {
				campaign_lifetime_support_cents: 500,
			},
			relationships: {
				user: {
					data: null,
				},
			},
		});
		const parsed = parsePatreonMembersPage({
			data: [gone("member-gone-hand-written-1"), handWrittenPage.data[0], gone("member-gone-hand-written-2")],
			included: handWrittenPage.included,
		});
		expect(parsed.members.map((member) => member.patreonUserId)).toEqual(["user-1"]);
		expect(parsed.skipped).toBe(2);
		// No user relationship at all means include=user wasn't honoured: skipping every member would complete the
		// snapshot with nothing kept, so it stays unreadable.
		expect(() => parsePatreonMembersPage({
			data: [{
				...gone("m"),
				relationships: {},
			}],
		})).toThrow(/names no user/);
	});

	it("S298 AC 3: a 200 whose body isn't JSON throws 'not JSON', quoting none of it", async () =>
	{
		const body = '<html>"patreon-hand-written-1","cents":<6020},{"i"';
		const error = await new HttpPatreonCampaignMembers("t", "c", standIn(() => new Response(body, {
			status: 200,
		})).fetch).readPage(null).catch((e: unknown) => e);
		expect(error).toBeInstanceOf(Error);
		expect((error as Error).message).toBe("Patreon's members answer is unreadable: not JSON");
		expect((error as Error).cause).toBeUndefined();
	});

	it("S298 AC 5: the credentials fingerprint changes with the token or the campaign id and holds neither", async () =>
	{
		const print = (token: string, campaign: string) => new HttpPatreonCampaignMembers(token, campaign).credentialsFingerprint();
		const base = await print("token-hand-written", "campaign-hand-written");
		expect(base).toMatch(/^[0-9a-f]{16}$/);
		expect(await print("token-hand-written", "campaign-hand-written")).toBe(base);
		expect(await print("token-hand-written-2", "campaign-hand-written")).not.toBe(base);
		expect(await print("token-hand-written", "campaign-hand-written-2")).not.toBe(base);
		expect(base).not.toContain("token");
		expect(base).not.toContain("campaign");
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
		// A wrong campaign id: refused, so the job stops until the values change.
		[404, {
			kind: "refused",
			status: 404,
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
		const wait = async (body: unknown) => ((await read(Response.json(body, {
			status: 429,
		}))) as { retryAfterSeconds: number | null }).retryAfterSeconds;
		// Inside the first error, where Patreon's errors carry it.
		expect(await wait({
			errors: [{
				retry_after_seconds: 45,
			}],
		})).toBe(45);
		// A numeric string is the same wait; a negative or a word is none.
		expect(await wait({
			retry_after_seconds: "30",
		})).toBe(30);
		expect(await wait({
			retry_after_seconds: -5,
		})).toBeNull();
		expect(await wait({
			retry_after_seconds: "soon",
		})).toBeNull();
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

	it.each([400, 408, 422])("S298 AC 5: a %i (a request BT got wrong, or a timeout) throws, so a corrected request reads again on a later tick", async (status) =>
	{
		const stand = standIn(() => new Response("hand-written body", {
			status,
		}));
		const error = await new HttpPatreonCampaignMembers("t", "c", stand.fetch).readPage(null).catch((e: unknown) => e);
		expect((error as Error).message).toBe(`Patreon answered the members read ${status}`);
		// The status rides on the error, so the job can name it without the message (S298 change review).
		expect((error as { status?: unknown }).status).toBe(status);
		expect(stand.requests).toHaveLength(1);
	});

	it("S298 AC 3: another status that isn't a page (a redirect not followed) throws, so the job's tick ends without a write", async () =>
	{
		await expect(new HttpPatreonCampaignMembers("t", "c", standIn(() => new Response(null, {
			status: 304,
		})).fetch).readPage(null)).rejects.toThrow(/304/);
	});
});
