/**
 * The AI log's admin routes (S176 AC 8): `GET /api/v1/admin/ai-outputs` lists items for review and
 * `PUT /api/v1/admin/ai-outputs/:outputId/correction` stores the owner's corrected text and note beside one. Only a
 * signed-in session with role `admin` reaches either (403 for anyone else, signed out included, before anything is
 * read); every answer is `no-store`.
 */
import type {
	AiCorrectionRequest, AiOutputLogItem, ApiErrorResponse,
} from "@bt/domain";
import { isAiJob, isCalendarDate } from "@bt/domain";
import type { AiOutputRepository } from "@bt/ports";
import type { AuthDeps } from "../services/accounts.js";
import { authenticateAccount } from "../services/accounts.js";

/** What the admin routes read: the AI log, and the clock a correction is stamped with. */
export interface AiAdminDeps
{
	outputs: AiOutputRepository;
	now: () => Date;
}

/** A route's answer before `api.ts` sends it (it owns the typed senders): `T` on 200, else an error body. */
export type AiAdminAnswer<T> =
	| { status: 200;
		body: T; }
	| { status: 400 | 403 | 404;
		body: ApiErrorResponse; };

const FORBIDDEN = {
	status: 403,
	body: {
		error: "forbidden",
	},
} as const satisfies AiAdminAnswer<never>;

/** Whether the request carries a signed-in session with role `admin`. */
async function isAdmin(request: Request, auth: AuthDeps): Promise<boolean>
{
	const account = await authenticateAccount(request, auth);
	return account?.session.role === "admin";
}

/** `GET /api/v1/admin/ai-outputs?from=&to=[&job=]`: the items whose verdict fell in those UTC days. */
export async function listAiOutputs(url: URL, request: Request, auth: AuthDeps, ai: AiAdminDeps | undefined): Promise<AiAdminAnswer<AiOutputLogItem[]>>
{
	if (!await isAdmin(request, auth)) return FORBIDDEN;
	const from = url.searchParams.get("from") ?? "";
	const to = url.searchParams.get("to") ?? "";
	const job = url.searchParams.get("job");
	if (!isCalendarDate(from) || !isCalendarDate(to) || from > to || (job !== null && !isAiJob(job)))
	{
		return {
			status: 400,
			body: {
				error: "invalid_query",
				hint: "from=YYYY-MM-DD&to=YYYY-MM-DD[&job=recap|package|digest|inning-notes|explainers]",
			},
		};
	}
	return {
		status: 200,
		body: ai ? await ai.outputs.list({
			fromDay: from,
			toDay: to,
			...job !== null && {
				job,
			},
		}) : [],
	};
}

/** The body of a correction, or null when it isn't `{ text, note }` with two strings. */
function parseCorrection(body: unknown): AiCorrectionRequest | null
{
	if (body === null || typeof body !== "object") return null;
	const { text, note } = body as Record<string, unknown>;
	return typeof text === "string" && typeof note === "string" ? {
		text,
		note,
	} : null;
}

/** `PUT /api/v1/admin/ai-outputs/:outputId/correction`: stores the correction and answers the item. */
export async function correctAiOutput(outputId: string, request: Request, auth: AuthDeps, ai: AiAdminDeps | undefined): Promise<AiAdminAnswer<AiOutputLogItem>>
{
	if (!await isAdmin(request, auth)) return FORBIDDEN;
	let raw: unknown = null;
	try
	{
		raw = await request.json();
	}
	catch
	{
		// Not JSON: answered 400 below.
	}
	const correction = parseCorrection(raw);
	if (!correction) return {
		status: 400,
		body: {
			error: "invalid_body",
			hint: "{ text, note }",
		},
	};
	const item = ai ? await ai.outputs.correct(outputId, {
		...correction,
		at: ai.now().toISOString(),
	}) : null;
	return item ? {
		status: 200,
		body: item,
	} : {
		status: 404,
		body: {
			error: "not_found",
		},
	};
}
