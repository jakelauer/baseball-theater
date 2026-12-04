import {
	describe, expect, it,
} from "vitest";
import { InMemoryAiOutputRepository } from "../adapters/memory/ai-repos.js";
import { withAccountServer } from "./account-harness.js";
import type { AccountHarness } from "./account-harness.js";
import { handleApiRequest } from "./api.js";

const BASE = "http://bt.test";

/** An item in the log, failed on 2026-10-27, for the routes to list and correct. */
async function seeded(h: AccountHarness): Promise<{ outputs: InMemoryAiOutputRepository;
	id: string; }>
{
	const outputs = new InMemoryAiOutputRepository();
	const id = await outputs.save({
		key: "k",
		job: "recap",
		subject: "823823",
		sourceVersion: "v1",
		promptVersion: "p1",
		writerModel: "claude-haiku-5-5",
		checkerModel: "gpt-6-luna",
		facts: {
			teams: [],
			players: [],
		},
		factsHash: "h",
		verdict: "failed",
		verdictAt: "2026-10-27T10:00:00.000Z",
		attempts: 0,
		published: null,
		costUsd: 0.02,
	});
	h.ctx.ai = {
		outputs,
		now: () => new Date("2026-10-27T12:00:00.000Z"),
	};
	return {
		outputs,
		id,
	};
}

/** A session token for `uid` with role `admin`. */
async function adminToken(h: AccountHarness, uid: string): Promise<string>
{
	await h.sessionFor(uid);
	const user = (await h.ctx.auth.users.getByUid(uid))!;
	await h.ctx.auth.users.upsert({
		...user,
		role: "admin",
	});
	return h.sessionFor(uid);
}

const put = (h: AccountHarness, path: string, body: unknown, token?: string) => handleApiRequest(new Request(`${BASE}${path}`, {
	method: "PUT",
	headers: {
		"content-type": "application/json",
		...token && {
			authorization: `Bearer ${token}`,
		},
	},
	body: typeof body === "string" ? body : JSON.stringify(body),
}), h.ctx);

describe("S176 AC 8 the AI log's admin routes", () =>
{
	it("S176 AC 8 answers 403 to anyone but a signed-in admin, signed out included", async () =>
	{
		await withAccountServer(async (h) =>
		{
			const { id } = await seeded(h);
			const member = await h.sessionFor("fan-1");
			for (const token of [undefined, member])
			{
				const list = await h.get("/api/v1/admin/ai-outputs?from=2026-10-27&to=2026-10-27", token);
				expect(list.status).toBe(403);
				expect(await list.json()).toEqual({
					error: "forbidden",
				});
				expect((await put(h, `/api/v1/admin/ai-outputs/${id}/correction`, {
					text: "x",
					note: "y",
				}, token)).status).toBe(403);
			}
		});
	});

	it("S176 AC 8 lists items by job and date range for an admin, never cached", async () =>
	{
		await withAccountServer(async (h) =>
		{
			const { id } = await seeded(h);
			const token = await adminToken(h, "owner");
			const list = await h.get("/api/v1/admin/ai-outputs?from=2026-10-27&to=2026-10-27&job=recap", token);
			expect(list.status).toBe(200);
			expect(list.headers.get("cache-control")).toBe("no-store");
			const body = await list.json() as { items: { id: string;
				verdict: string; }[]; };
			expect(body.items.map((i) => [i.id, i.verdict])).toEqual([[id, "failed"]]);
			expect((await (await h.get("/api/v1/admin/ai-outputs?from=2026-10-27&to=2026-10-27&job=digest", token)).json() as { items: unknown[] }).items).toEqual([]);
			for (const query of ["", "?from=2026-10-27", "?from=2026-10-28&to=2026-10-27", "?from=2026-10-27&to=2026-10-27&job=chat", "?from=2026-02-30&to=2026-03-01"])
			{
				expect((await h.get(`/api/v1/admin/ai-outputs${query}`, token)).status, query).toBe(400);
			}
		});
	});

	it("S176 AC 8 stores the owner's correction beside the output, 404 for an unknown id, 400 for a bad body", async () =>
	{
		await withAccountServer(async (h) =>
		{
			const { id, outputs } = await seeded(h);
			const token = await adminToken(h, "owner");
			const ok = await put(h, `/api/v1/admin/ai-outputs/${id}/correction`, {
				text: "The Yankees won 5-3.",
				note: "the score was wrong",
			}, token);
			expect(ok.status).toBe(200);
			expect(ok.headers.get("cache-control")).toBe("no-store");
			expect((await ok.json() as { correction: unknown }).correction).toEqual({
				text: "The Yankees won 5-3.",
				note: "the score was wrong",
				at: "2026-10-27T12:00:00.000Z",
			});
			expect((await outputs.list({
				fromDay: "2026-10-27",
				toDay: "2026-10-27",
			}))[0]?.correction?.note).toBe("the score was wrong");
			expect((await put(h, "/api/v1/admin/ai-outputs/nope/correction", {
				text: "x",
				note: "y",
			}, token)).status).toBe(404);
			for (const body of ["not json", {
				text: "x",
			}, null])
			{
				expect((await put(h, `/api/v1/admin/ai-outputs/${id}/correction`, body, token)).status).toBe(400);
			}
		});
	});

	it("S176 AC 8 answers an empty list and 404s where no AI log is composed", async () =>
	{
		await withAccountServer(async (h) =>
		{
			const token = await adminToken(h, "owner");
			expect(await (await h.get("/api/v1/admin/ai-outputs?from=2026-10-27&to=2026-10-27", token)).json()).toEqual({
				items: [],
			});
			expect((await put(h, "/api/v1/admin/ai-outputs/x/correction", {
				text: "x",
				note: "y",
			}, token)).status).toBe(404);
		});
	});
});
