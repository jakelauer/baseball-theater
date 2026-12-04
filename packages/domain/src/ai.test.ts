import {
	describe, expect, it,
} from "vitest";
import type { AiUsage } from "./ai.js";
import {
	aiSpendTotals, AI_ALERT_SHARE, AI_ESCALATION_MODEL, AI_JOBS, AI_MAX_ATTEMPTS, AI_MONTHLY_CAP_USD, AI_PRICES, aiBudgetState, aiCallCost, aiInputTokenBound, aiItemKeyString,
	aiItemMayRun, aiMostCost, aiPriceFor, aiSourceVersion, aiUtcDay, aiUtcMonth, isAiJob, toAiOutputResponse,
} from "./ai.js";

const usage = (over: Partial<AiUsage>): AiUsage => ({
	inputTokens: 0,
	cachedInputTokens: 0,
	cacheWriteTokens: 0,
	outputTokens: 0,
	thinkingTokens: 0,
	...over,
});

describe("S176 AC 4 aiCallCost and the price table", () =>
{
	const sonnet = AI_PRICES["claude-sonnet-5-5"]!;

	it("S176 AC 4 bills uncached input and output at their prices, in US dollars", () =>
	{
		expect(aiCallCost(usage({
			inputTokens: 1_000_000,
			outputTokens: 1_000_000,
		}), sonnet)).toBeCloseTo(12);
	});

	it("S176 AC 4 bills a cached read at the cache price and a cache write at its own", () =>
	{
		expect(aiCallCost(usage({
			cachedInputTokens: 1_000_000,
		}), sonnet)).toBeCloseTo(0.10);
		expect(aiCallCost(usage({
			cacheWriteTokens: 1_000_000,
		}), sonnet)).toBeCloseTo(2.5);
	});

	it("S176 AC 4 bills a batch call at the batch prices", () =>
	{
		expect(aiCallCost(usage({
			inputTokens: 1_000_000,
			outputTokens: 1_000_000,
		}), sonnet, "batch")).toBeCloseTo(6);
	});

	it("S176 AC 4 refuses a batch price where the provider has none", () =>
	{
		const gemma = aiPriceFor("@cf/google/gemma-4-26b")!;
		expect(() => aiCallCost(usage({}), gemma, "batch")).toThrow(/no batch price/);
		expect(() => aiMostCost(1, 1, gemma, "batch")).toThrow(/no batch price/);
	});

	it("S176 AC 4 bills thinking tokens as output", () =>
	{
		expect(aiCallCost(usage({
			thinkingTokens: 1_000_000,
		}), sonnet)).toBeCloseTo(10);
	});

	it("S176 AC 4 answers null for a model missing from the table, so the call is refused", () =>
	{
		expect(aiPriceFor("gpt-unknown")).toBeNull();
		expect(aiPriceFor("toString")).toBeNull();
		expect(aiPriceFor("claude-haiku-5-5")?.provider).toBe("anthropic");
	});

	it("S176 AC 4 prices the escalation model, Claude Fable, from Anthropic's published pricing", () =>
	{
		expect(AI_ESCALATION_MODEL).toBe("claude-fable-5-2");
		expect(aiPriceFor(AI_ESCALATION_MODEL)).toEqual({
			provider: "anthropic",
			input: 8,
			cachedInput: 0.2,
			cacheWrite: 10,
			output: 40,
			batchInput: 4,
			batchOutput: 20,
		});
	});
});

describe("S176 AC 5 the cap", () =>
{
	it("S176 AC 5 quotes the owner: $100 a month with an alert at 80%", () =>
	{
		expect(AI_MONTHLY_CAP_USD).toBe(100);
		expect(AI_ALERT_SHARE).toBe(0.8);
	});

	it.each([
		[0, 0, "open"],
		[79.99, 0, "open"],
		[80, 0, "alert"],
		[70, 10, "alert"],
		[99.99, 0, "alert"],
		[100, 0, "stopped"],
		[90, 10, "stopped"],
		[120, 0, "stopped"],
	] as const)("S176 AC 5 aiBudgetState(%s spent, %s reserved) is %s", (spent, reserved, state) =>
	{
		expect(aiBudgetState(spent, reserved, 100)).toBe(state);
	});

	it("S176 AC 5 defaults to the owner's cap", () =>
	{
		expect(aiBudgetState(80, 0)).toBe("alert");
	});

	it("S176 AC 5 puts the last second of November and the first of December in different UTC months", () =>
	{
		expect(aiUtcMonth(new Date("2026-11-30T23:59:59Z"))).toBe("2026-11");
		expect(aiUtcMonth(new Date("2026-12-01T00:00:00Z"))).toBe("2026-12");
		expect(aiUtcDay(new Date("2026-11-30T23:59:59Z"))).toBe("2026-11-30");
	});

	it("S176 AC 5 reserves a call's most cost: input at the dearer of input and cache write, plus the whole output", () =>
	{
		const sonnet = AI_PRICES["claude-sonnet-5-5"]!;
		expect(aiMostCost(1_000_000, 1_000_000, sonnet)).toBeCloseTo(12.5);
		expect(aiMostCost(1_000_000, 1_000_000, sonnet, "batch")).toBeCloseTo(7.5);
		expect(aiInputTokenBound("abcde")).toBe(3);
	});
});

describe("S176 AC 5 aiSpendTotals", () =>
{
	it("S176 AC 5 counts settled calls and stale immediate reservations as spent, the rest as reserved", () =>
	{
		const now = new Date("2026-11-20T12:15:00.000Z");
		expect(aiSpendTotals([
			{
				amount: 5,
				actual: 1,
				mode: "immediate",
				reservedAt: "2026-11-20T12:14:00.000Z",
			},
			{
				amount: 2,
				actual: null,
				mode: "immediate",
				reservedAt: "2026-11-20T12:00:00.000Z",
			},
			{
				amount: 3,
				actual: null,
				mode: "immediate",
				reservedAt: "2026-11-20T12:00:00.001Z",
			},
			{
				amount: 4,
				actual: null,
				mode: "batch",
				reservedAt: "2026-11-01T00:00:00.000Z",
			},
		], now)).toEqual({
			spent: 3,
			reserved: 7,
		});
	});
});

describe("S176 AC 7 the item key", () =>
{
	it("S176 AC 7 uses the fact pack's hash for a live job and the data version otherwise", () =>
	{
		expect(aiSourceVersion("inning-notes", "v9", "h1")).toBe("h1");
		expect(aiSourceVersion("explainers", "v9", "h1")).toBe("h1");
		expect(aiSourceVersion("recap", "v9", "h1")).toBe("v9");
	});

	it("S176 AC 7 turns every part of the key into one string, a change in any part a new key", () =>
	{
		const key = {
			job: "recap" as const,
			subject: "823823",
			sourceVersion: "v1",
			promptVersion: "p1",
			writerModel: "claude-haiku-5-5",
			checkerModel: "gpt-6-luna",
		};
		expect(aiItemKeyString(key)).toBe("recap|823823|v1|p1|claude-haiku-5-5|gpt-6-luna");
		expect(aiItemKeyString({
			...key,
			sourceVersion: "v2",
		})).not.toBe(aiItemKeyString(key));
		expect(aiItemKeyString({
			...key,
			subject: "a|b",
		})).toContain("a%7Cb");
	});

	it("S176 AC 7 sends a new key, never a verified or failed one, a retryable one under its attempts, a budget-stopped one only when it fits", () =>
	{
		expect(aiItemMayRun(null, false)).toBe(true);
		expect(aiItemMayRun({
			verdict: "verified",
			attempts: 0,
		}, true)).toBe(false);
		expect(aiItemMayRun({
			verdict: "failed",
			attempts: 0,
		}, true)).toBe(false);
		expect(aiItemMayRun({
			verdict: "retryable",
			attempts: AI_MAX_ATTEMPTS - 1,
		}, false)).toBe(true);
		expect(aiItemMayRun({
			verdict: "retryable",
			attempts: AI_MAX_ATTEMPTS,
		}, true)).toBe(false);
		expect(aiItemMayRun({
			verdict: "budget_stopped",
			attempts: 0,
		}, false)).toBe(false);
		expect(aiItemMayRun({
			verdict: "budget_stopped",
			attempts: 0,
		}, true)).toBe(true);
	});

	it("S176 AC 7 knows its jobs", () =>
	{
		expect(AI_JOBS).toEqual(["recap", "package", "digest", "inning-notes", "explainers"]);
		expect(isAiJob("recap")).toBe(true);
		expect(isAiJob("chat")).toBe(false);
		expect(isAiJob(3)).toBe(false);
	});
});

describe("S176 AC 9 toAiOutputResponse", () =>
{
	it("S176 AC 9 answers the published output of a verified item", () =>
	{
		expect(toAiOutputResponse({
			verdict: "verified",
			published: "A recap.",
		})).toEqual({
			output: "A recap.",
		});
	});

	it.each(["failed", "budget_stopped", "retryable"] as const)("S176 AC 9 answers null for a %s item", (verdict) =>
	{
		expect(toAiOutputResponse({
			verdict,
			published: "never shown",
		})).toEqual({
			output: null,
		});
	});

	it("S176 AC 9 answers null when nothing is written yet or no model is configured (no item)", () =>
	{
		expect(toAiOutputResponse(null)).toEqual({
			output: null,
		});
	});
});
