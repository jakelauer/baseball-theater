import type { AiFactPack } from "@bt/domain";
import { AI_ESCALATION_MODEL, AI_MAX_ATTEMPTS } from "@bt/domain";
import type {
	AiGenerateRequest, MailMessage, Mailer,
} from "@bt/ports";
import {
	describe, expect, it,
} from "vitest";
import { AiCallError } from "../adapters/ai/common.js";
import { StubAiModelClient } from "../adapters/ai/stub.js";
import { InMemoryAiOutputRepository, InMemoryAiSpendRepository } from "../adapters/memory/ai-repos.js";
import type { AiConfig } from "./ai-config.js";
import {
	AI_MAIL_UID, checkBudgetEmails, meteredGenerate,
} from "./ai-meter.js";
import { sendAiFailureReports } from "./ai-reports.js";
import type { AiWriteDeps, AiWriteJob } from "./ai-write.js";
import { AI_CHECKER_SCHEMA, writeVerified } from "./ai-write.js";

const FACTS: AiFactPack = {
	teams: [{
		name: "Yankees",
	}, {
		name: "Orioles",
	}],
	players: [{
		name: "Aaron Judge",
	}],
	scores: ["5-3"],
};
const CLEAN = "The Yankees beat the Orioles 5-3.";
const WRONG = "The Yankees beat the Orioles 6-3.";
const RULE_ERROR = "Says 6-3; the facts give no 6-3 score";
const OWNER = "owner@example.test";

const JOB: AiWriteJob = {
	job: "recap",
	subject: "823823",
	dataVersion: "v1",
	promptVersion: "p1",
	writerInstructions: "Write a recap from the facts.",
	maxOutputTokens: 500,
};

const CONFIG: AiConfig = {
	jobs: {
		recap: {
			writer: "claude-haiku-5-5",
			checker: "gpt-6-luna",
		},
	},
	escalation: AI_ESCALATION_MODEL,
};

/** A mailer that keeps what it sent, and fails while `failing` is set. */
class FakeMailer implements Mailer
{
	sent: MailMessage[] = [];
	failing = false;

	async send(message: MailMessage): Promise<void>
	{
		if (this.failing) throw new Error("mail down");
		this.sent.push(message);
	}

	async exportFor(): Promise<unknown>
	{
		return null;
	}

	async deleteFor(): Promise<void>
	{}
}

const isChecker = (r: AiGenerateRequest) => r.schema === AI_CHECKER_SCHEMA;

/** A stub whose writer answers `drafts` in turn (the last repeating) and whose checker answers `checks` in turn ([] after). */
function stub(drafts: string[], checks: string[][] = [], escalation?: string)
{
	let w = 0;
	let c = 0;
	return new StubAiModelClient((r) =>
	{
		if (isChecker(r)) return {
			errors: checks[c++] ?? [],
		};
		if (r.model === AI_ESCALATION_MODEL && escalation !== undefined) return {
			text: escalation,
		};
		return {
			text: drafts[Math.min(w++, drafts.length - 1)],
		};
	});
}

function setup(client: StubAiModelClient, over: Partial<AiWriteDeps> = {})
{
	let now = new Date("2026-11-20T12:00:00.000Z");
	const mailer = new FakeMailer();
	const warnings: string[] = [];
	const deps: AiWriteDeps = {
		client,
		outputs: new InMemoryAiOutputRepository(),
		spend: new InMemoryAiSpendRepository(),
		config: CONFIG,
		now: () => now,
		mailer,
		alertEmail: OWNER,
		warn: (m) => warnings.push(m),
		...over,
	};
	return {
		deps,
		mailer,
		warnings,
		setNow: (iso: string) =>
		{
			now = new Date(iso);
		},
	};
}

const writerCalls = (c: StubAiModelClient) => c.calls.filter((r) => !isChecker(r));
const checkerCalls = (c: StubAiModelClient) => c.calls.filter(isChecker);

describe("S176 AC 6 writeVerified", () =>
{
	it("S176 AC 6 verifies a draft on the first try with one writer call and one checker call", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client);
		const result = await writeVerified(JOB, FACTS, {}, deps);
		expect(result).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
		expect(writerCalls(client)).toHaveLength(1);
		expect(checkerCalls(client)).toHaveLength(1);
		expect(writerCalls(client)[0]).toMatchObject({
			model: "claude-haiku-5-5",
			effort: "low",
			instructions: {
				cacheable: true,
			},
		});
		expect(JSON.parse(writerCalls(client)[0]!.input)).toEqual({
			facts: FACTS,
		});
		const [logged] = await deps.outputs.list({
			fromDay: "2026-11-20",
			toDay: "2026-11-20",
		});
		expect(logged?.rounds).toHaveLength(1);
		expect(logged?.costUsd).toBeGreaterThan(0);
	});

	it("S176 AC 6 fixes a draft on the first revision, given the checks' own words", async () =>
	{
		const agentError = "Says the go-ahead hit was Judge's; the facts name no go-ahead hit";
		const client = stub([WRONG, CLEAN], [[agentError], []]);
		const { deps } = setup(client);
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
		expect(writerCalls(client)).toHaveLength(2);
		expect(JSON.parse(writerCalls(client)[1]!.input)).toEqual({
			facts: FACTS,
			previousDraft: WRONG,
			errors: [RULE_ERROR, agentError],
		});
		const [logged] = await deps.outputs.list({
			fromDay: "2026-11-20",
			toDay: "2026-11-20",
		});
		expect(logged?.rounds.map((r) => [r.kind, r.ruleErrors, r.agentErrors])).toEqual([["draft", [RULE_ERROR], [agentError]], ["revision", [], []]]);
	});

	it("S176 AC 6 escalates after three failed revisions, and publishes a verified escalation", async () =>
	{
		const client = stub([WRONG], [], CLEAN);
		const { deps } = setup(client);
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
		const writes = writerCalls(client);
		expect(writes.filter((r) => r.model === "claude-haiku-5-5")).toHaveLength(4);
		expect(writes.filter((r) => r.model === AI_ESCALATION_MODEL)).toHaveLength(1);
		expect(JSON.parse(writes[4]!.input)).toEqual({
			facts: FACTS,
			lastDraft: WRONG,
			ruleErrors: [RULE_ERROR],
			agentErrors: [],
		});
	});

	it("S176 AC 6 publishes nothing when the escalation fails too, and the owner's report holds every round's errors", async () =>
	{
		const client = stub([WRONG], [], "The Yankees won 7-3.");
		const {
			deps, mailer, setNow,
		} = setup(client);
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "failed",
			published: null,
		});
		expect(mailer.sent).toEqual([]);
		setNow("2026-11-21T00:01:00.000Z");
		expect(await sendAiFailureReports(deps)).toBe(1);
		expect(mailer.sent).toHaveLength(1);
		expect(mailer.sent[0]).toMatchObject({
			uid: AI_MAIL_UID,
			to: OWNER,
		});
		const text = mailer.sent[0]!.text;
		expect(text.match(new RegExp(RULE_ERROR, "g"))).toHaveLength(4);
		expect(text).toContain("Says 7-3; the facts give no 7-3 score");
		expect(text).toContain(`Escalation (${AI_ESCALATION_MODEL}`);
		expect(text).toContain("recap|823823|v1|p1|claude-haiku-5-5|gpt-6-luna");
	});

	it("S176 AC 6 fails after the last revision when no escalation model is configured, and reports it", async () =>
	{
		const client = stub([WRONG]);
		const {
			deps, mailer, setNow,
		} = setup(client, {
			config: {
				...CONFIG,
				escalation: null,
			},
		});
		expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("failed");
		expect(writerCalls(client)).toHaveLength(4);
		setNow("2026-11-21T00:01:00.000Z");
		await sendAiFailureReports(deps);
		expect(mailer.sent).toHaveLength(1);
	});

	it("S176 AC 6 skips the agent check and the escalation, and lowers the revision cap, when a job's options say so", async () =>
	{
		const client = stub([WRONG]);
		const { deps } = setup(client);
		expect((await writeVerified(JOB, FACTS, {
			skipAgentCheck: true,
			skipEscalation: true,
			maxRevisions: 1,
		}, deps))?.verdict).toBe("failed");
		expect(writerCalls(client)).toHaveLength(2);
		expect(checkerCalls(client)).toHaveLength(0);
	});

	it("S176 AC 6 checks a first draft got some other way as round one", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client);
		expect(await writeVerified(JOB, FACTS, {
			firstDraft: CLEAN,
		}, deps)).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
		expect(writerCalls(client)).toHaveLength(0);
		expect(checkerCalls(client)).toHaveLength(1);
	});

	it("S176 AC 6 ends an item failed when a call fails for good (a refusal), publishing nothing", async () =>
	{
		const client = new StubAiModelClient(() =>
		{
			throw new AiCallError("refusal", "declined");
		});
		const { deps } = setup(client);
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "failed",
			published: null,
		});
	});

	it("S176 AC 6 sends two failures of one UTC day as one email after the day ends, and nothing more on a later tick", async () =>
	{
		const {
			deps, mailer, setNow,
		} = setup(stub([WRONG], [], WRONG));
		setNow("2026-11-20T08:00:00.000Z");
		await writeVerified(JOB, FACTS, {}, deps);
		setNow("2026-11-20T23:59:59.000Z");
		await writeVerified({
			...JOB,
			subject: "823824",
		}, FACTS, {}, deps);
		expect(await sendAiFailureReports(deps)).toBe(0);
		setNow("2026-11-21T00:00:30.000Z");
		expect(await sendAiFailureReports(deps)).toBe(1);
		expect(mailer.sent).toHaveLength(1);
		expect(mailer.sent[0]!.subject).toContain("2 items failed verification on 2026-11-20");
		expect(mailer.sent[0]!.text).toContain("recap for 823823");
		expect(mailer.sent[0]!.text).toContain("recap for 823824");
		setNow("2026-11-21T00:01:30.000Z");
		expect(await sendAiFailureReports(deps)).toBe(0);
		expect(mailer.sent).toHaveLength(1);
	});

	it("S176 AC 6 sends nothing for a day with no failures", async () =>
	{
		const {
			deps, mailer, setNow,
		} = setup(stub([CLEAN]));
		await writeVerified(JOB, FACTS, {}, deps);
		setNow("2026-11-21T00:01:00.000Z");
		expect(await sendAiFailureReports(deps)).toBe(0);
		expect(mailer.sent).toEqual([]);
	});

	it("S176 AC 6 leaves a day unflagged when the mailer fails, and a later tick sends it", async () =>
	{
		const {
			deps, mailer, setNow,
		} = setup(stub([WRONG], [], WRONG));
		await writeVerified(JOB, FACTS, {}, deps);
		setNow("2026-11-21T00:01:00.000Z");
		mailer.failing = true;
		expect(await sendAiFailureReports(deps)).toBe(0);
		mailer.failing = false;
		setNow("2026-11-21T00:02:00.000Z");
		expect(await sendAiFailureReports(deps)).toBe(1);
		expect(mailer.sent).toHaveLength(1);
	});

	it("S176 AC 6 logs a warning instead of an email while AI_ALERT_EMAIL is unset, and sends both days once it is set two days late", async () =>
	{
		const {
			deps, mailer, warnings, setNow,
		} = setup(stub([WRONG], [], WRONG), {
			alertEmail: undefined,
		});
		await writeVerified(JOB, FACTS, {}, deps);
		setNow("2026-11-21T09:00:00.000Z");
		await writeVerified({
			...JOB,
			subject: "823824",
		}, FACTS, {}, deps);
		setNow("2026-11-22T00:01:00.000Z");
		expect(await sendAiFailureReports(deps)).toBe(0);
		expect(await sendAiFailureReports(deps)).toBe(0);
		expect(warnings.filter((w) => w.includes("AI_ALERT_EMAIL"))).toHaveLength(1);
		expect(warnings.join(" ")).not.toContain("@");
		expect(mailer.sent).toEqual([]);
		deps.alertEmail = OWNER;
		setNow("2026-11-22T00:02:00.000Z");
		expect(await sendAiFailureReports(deps)).toBe(2);
		expect(mailer.sent.map((m) => m.subject)).toEqual([expect.stringContaining("2026-11-20"), expect.stringContaining("2026-11-21")]);
	});

	it("S176 AC 6 sends no email when the escalation's reservation is refused: the item ends budget stopped", async () =>
	{
		const client = stub([WRONG]);
		// Room for the four drafts and their checks, not for the Fable pass (a reservation of over a cent).
		const {
			deps, mailer, setNow,
		} = setup(client, {
			cap: 0.015,
		});
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "budget_stopped",
			published: null,
		});
		expect(writerCalls(client).filter((r) => r.model === AI_ESCALATION_MODEL)).toHaveLength(0);
		setNow("2026-11-21T00:01:00.000Z");
		await sendAiFailureReports(deps);
		expect(mailer.sent.filter((m) => m.subject.includes("failed verification"))).toEqual([]);
	});
});

describe("S176 AC 5 the cap through writeVerified", () =>
{
	it("S176 AC 5 makes no call and publishes nothing in a stopped month", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client);
		await deps.spend.reserve({
			id: "all",
			month: "2026-11",
			amount: 100,
			mode: "immediate",
			at: "2026-11-20T11:59:00.000Z",
		}, 100);
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "budget_stopped",
			published: null,
		});
		expect(client.calls).toHaveLength(0);
	});

	it("S176 AC 5 refuses a model missing from the price table without calling it", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client);
		expect(await meteredGenerate(deps, client, {
			model: "gpt-unknown",
			instructions: {
				text: "x",
				cacheable: true,
			},
			input: "y",
			schema: {},
			maxOutputTokens: 10,
			effort: "low",
		})).toEqual({
			kind: "refused",
			reason: "unpriced",
		});
		expect(client.calls).toHaveLength(0);
	});

	it("S176 AC 5 emails the owner once on crossing 80%, not again that month, and once more at the cap", async () =>
	{
		const { deps, mailer } = setup(stub([CLEAN]));
		const reserve = (id: string, amount: number) => deps.spend.reserve({
			id,
			month: "2026-11",
			amount,
			mode: "immediate",
			at: "2026-11-20T11:59:00.000Z",
		}, 100);
		await reserve("a", 79);
		await checkBudgetEmails(deps);
		expect(mailer.sent).toEqual([]);
		await reserve("b", 2);
		await checkBudgetEmails(deps);
		await deps.spend.release("b");
		await reserve("c", 2);
		await checkBudgetEmails(deps);
		expect(mailer.sent.map((m) => m.subject)).toEqual([expect.stringContaining("passed 80%")]);
		await reserve("d", 19);
		await checkBudgetEmails(deps);
		await checkBudgetEmails(deps);
		expect(mailer.sent.map((m) => m.subject)).toEqual([expect.stringContaining("passed 80%"), expect.stringContaining("AI is stopped")]);
		expect(mailer.sent.every((m) => m.to === OWNER)).toBe(true);
	});

	it("S176 AC 5 warns at most once a day while AI_ALERT_EMAIL is unset, sets no flag, and emails once it is set", async () =>
	{
		const {
			deps, mailer, warnings, setNow,
		} = setup(stub([CLEAN]), {
			alertEmail: undefined,
		});
		await deps.spend.reserve({
			id: "a",
			month: "2026-11",
			amount: 85,
			mode: "immediate",
			at: "2026-11-20T11:59:00.000Z",
		}, 100);
		await checkBudgetEmails(deps);
		await checkBudgetEmails(deps);
		expect(warnings).toHaveLength(1);
		expect(await deps.spend.alertSent("2026-11", "alert")).toBe(false);
		setNow("2026-11-21T12:00:00.000Z");
		await checkBudgetEmails(deps);
		expect(warnings).toHaveLength(2);
		deps.alertEmail = OWNER;
		await checkBudgetEmails(deps);
		expect(mailer.sent).toHaveLength(1);
	});

	it("S176 AC 5 leaves the flag unset when the budget email fails to send", async () =>
	{
		const { deps, mailer } = setup(stub([CLEAN]));
		await deps.spend.reserve({
			id: "a",
			month: "2026-11",
			amount: 85,
			mode: "immediate",
			at: "2026-11-20T11:59:00.000Z",
		}, 100);
		mailer.failing = true;
		await checkBudgetEmails(deps);
		expect(await deps.spend.alertSent("2026-11", "alert")).toBe(false);
	});
});

describe("S176 AC 7 cached once per version", () =>
{
	it("S176 AC 7 never sends a verified key to a model again, and new source data is a new key", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client);
		await writeVerified(JOB, FACTS, {}, deps);
		const before = client.calls.length;
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
		expect(client.calls.length - before).toBe(0);
		await writeVerified({
			...JOB,
			dataVersion: "v2",
		}, FACTS, {}, deps);
		expect(client.calls.length - before).toBe(2);
	});

	it("S176 AC 7 never sends a key failed after the revision cap again", async () =>
	{
		const client = stub([WRONG], [], WRONG);
		const { deps } = setup(client);
		await writeVerified(JOB, FACTS, {}, deps);
		const before = client.calls.length;
		expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("failed");
		expect(client.calls.length - before).toBe(0);
	});

	it("S176 AC 7 keys a live job by its fact pack's hash, not the game's moving version", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client, {
			config: {
				...CONFIG,
				jobs: {
					"inning-notes": CONFIG.jobs.recap!,
				},
			},
		});
		const live = {
			...JOB,
			job: "inning-notes" as const,
		};
		await writeVerified(live, FACTS, {}, deps);
		const before = client.calls.length;
		await writeVerified({
			...live,
			dataVersion: "v99",
		}, FACTS, {}, deps);
		expect(client.calls.length - before).toBe(0);
	});

	it("S176 AC 7 tries a retryable item again on a later tick, at most AI_MAX_ATTEMPTS times, then fails it", async () =>
	{
		let down = true;
		const client = new StubAiModelClient((r) =>
		{
			if (down) throw new AiCallError("transport", "HTTP 529");
			return isChecker(r) ? {
				errors: [],
			} : {
				text: CLEAN,
			};
		});
		const { deps } = setup(client);
		for (let n = 1; n < AI_MAX_ATTEMPTS; n++) expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("retryable");
		expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("failed");
		down = false;
		const before = client.calls.length;
		expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("failed");
		expect(client.calls.length).toBe(before);
	});

	it("S176 AC 7 verifies a retryable item on a later tick once the provider answers", async () =>
	{
		let down = true;
		const client = new StubAiModelClient((r) =>
		{
			if (down) throw new AiCallError("transport", "timeout");
			return isChecker(r) ? {
				errors: [],
			} : {
				text: CLEAN,
			};
		});
		const { deps } = setup(client);
		expect((await writeVerified(JOB, FACTS, {}, deps))?.verdict).toBe("retryable");
		down = false;
		expect(await writeVerified(JOB, FACTS, {}, deps)).toMatchObject({
			verdict: "verified",
			published: CLEAN,
		});
	});

	it("S176 AC 7 keeps a $1 reservation refused at $99.40 spent budget stopped across many ticks, never failed, then runs once the month changes", async () =>
	{
		const client = stub([CLEAN]);
		const { deps, setNow } = setup(client, {
			config: {
				...CONFIG,
				jobs: {
					recap: {
						writer: "gpt-6.2-astra",
						checker: "claude-haiku-5-5",
					},
				},
			},
		});
		const job = {
			...JOB,
			maxOutputTokens: 25_000,
		};
		await deps.spend.reserve({
			id: "base",
			month: "2026-11",
			amount: 99.4,
			mode: "immediate",
			at: "2026-11-20T11:00:00.000Z",
		}, 100);
		await deps.spend.settle("base", 99.4, "2026-11-20T11:00:01.000Z");
		for (let tick = 0; tick < 10; tick++) expect((await writeVerified(job, FACTS, {}, deps))?.verdict).toBe("budget_stopped");
		expect(client.calls).toHaveLength(0);
		setNow("2026-12-01T00:00:00.000Z");
		expect((await writeVerified(job, FACTS, {}, deps))?.verdict).toBe("verified");
	});

	it("S176 AC 7 makes no call and answers nothing for a job with no model configured", async () =>
	{
		const client = stub([CLEAN]);
		const { deps } = setup(client, {
			config: {
				jobs: {},
				escalation: null,
			},
		});
		expect(await writeVerified(JOB, FACTS, {}, deps)).toBeNull();
		expect(client.calls).toHaveLength(0);
	});
});
