import { spawnSync } from "node:child_process";
import {
	mkdtempSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	describe, expect, it,
} from "vitest";
import type { LimitJournalLike } from "./run-limits.ts";
import {
	defaultTimeZone, formatDuration, limitStatuses, main as limitsMain, parseDuration, parseUntil,
	parseUsage, parseUsageReading, reachedLimit, runItemStates, runModeOf, runResolved, sevenDayUsagePct, startedLimitOf,
} from "./run-limits.ts";

const CLI = join(dirname(fileURLToPath(import.meta.url)), "run-limits.ts");

function makeJournal(overrides: Partial<LimitJournalLike> = {}): LimitJournalLike
{
	return {
		id: "R20261204T180000Z",
		mode: "through",
		target: "S264",
		startedAt: "2026-12-04T18:00:00.000Z",
		events: [],
		...overrides,
	};
}

describe("run-limits (S313 ACs 4–5)", () =>
{
	it("S313 AC 4: reachedLimit checks started, resolved, duration (--for), end time (--until in owner time zone and ISO), and usage on both sides of each edge", () =>
	{
		// 1. --started N: below (1 of 2) vs at (2 of 2)
		const jStarted = makeJournal({
			limits: {
				started: 2,
			},
			events: [{
				kind: "item-start",
				id: "S1",
				at: "2026-12-04T18:05:00.000Z",
			}],
		});
		expect(reachedLimit(jStarted, "2026-12-04T18:10:00.000Z")).toBeUndefined();
		const jStartedAtEdge = makeJournal({
			limits: {
				started: 2,
			},
			events: [
				{
					kind: "item-start",
					id: "S1",
					at: "2026-12-04T18:05:00.000Z",
				},
				{
					kind: "item-start",
					id: "S2",
					at: "2026-12-04T18:06:00.000Z",
				},
			],
		});
		expect(reachedLimit(jStartedAtEdge, "2026-12-04T18:10:00.000Z")).toMatchObject({
			kind: "started",
		});

		// 2. --resolved N: below (1 of 2) vs at (2 of 2)
		const jResolved = makeJournal({
			limits: {
				resolved: 2,
			},
			events: [
				{
					kind: "item-start",
					id: "S1",
					at: "2026-12-04T18:01:00.000Z",
				},
				{
					kind: "merged",
					id: "S1",
					at: "2026-12-04T18:10:00.000Z",
				},
				{
					kind: "item-start",
					id: "S2",
					at: "2026-12-04T18:11:00.000Z",
				},
			],
		});
		expect(reachedLimit(jResolved, "2026-12-04T18:15:00.000Z")).toBeUndefined();
		const jResolvedAtEdge = makeJournal({
			limits: {
				resolved: 2,
			},
			events: [
				...jResolved.events,
				{
					kind: "merged",
					id: "S2",
					at: "2026-12-04T18:20:00.000Z",
				},
			],
		});
		expect(reachedLimit(jResolvedAtEdge, "2026-12-04T18:25:00.000Z")).toMatchObject({
			kind: "resolved",
		});

		// 3. --for 2h / 90m: 1 second before vs at exact edge
		expect(parseDuration("2h")).toBe(7_200_000);
		expect(parseDuration("90m")).toBe(5_400_000);
		expect(parseDuration("1h30m")).toBe(5_400_000);
		const jFor = makeJournal({
			startedAt: "2026-12-04T18:00:00.000Z",
			limits: {
				forMs: parseDuration("2h"),
				forRaw: "2h",
			},
		});
		expect(reachedLimit(jFor, "2026-12-04T19:59:59.000Z")).toBeUndefined();
		expect(reachedLimit(jFor, "2026-12-04T20:00:00.000Z")).toMatchObject({
			kind: "for",
		});

		// 4. --until: clock time in owner's time zone (America/Los_Angeles, UTC-8 in Dec) and explicit ISO time
		// 2026-12-04T22:00 PST == 2026-12-05T06:00:00.000Z
		const untilLocal = parseUntil("22:00", "2026-12-04T20:00:00.000Z", "America/Los_Angeles");
		expect(untilLocal).toBe("2026-12-05T06:00:00.000Z");
		const jUntilLocal = makeJournal({
			limits: {
				until: untilLocal,
			},
		});
		expect(reachedLimit(jUntilLocal, "2026-12-05T05:59:59.000Z")).toBeUndefined();
		expect(reachedLimit(jUntilLocal, "2026-12-05T06:00:00.000Z")).toMatchObject({
			kind: "until",
		});

		// Explicit ISO with offset and local ISO without offset
		const untilIso = parseUntil("2026-12-05T01:00:00-05:00", "2026-12-04T20:00:00.000Z", "UTC");
		expect(untilIso).toBe("2026-12-05T06:00:00.000Z");
		const untilNoOffset = parseUntil("2026-12-04T22:00", "2026-12-04T20:00:00.000Z", "America/Los_Angeles");
		expect(untilNoOffset).toBe("2026-12-05T06:00:00.000Z");

		// Clock time earlier than current local time rolls to the next calendar day in the owner's zone
		// At 23:00 PST (2026-12-05T07:00Z), --until 01:00 resolves to 01:00 PST next day (2026-12-05T09:00Z)
		expect(parseUntil("01:00", "2026-12-05T07:00:00.000Z", "America/Los_Angeles")).toBe("2026-12-05T09:00:00.000Z");

		// 5. --usage 90%: below (89.9) vs at (90)
		const jUsage = makeJournal({
			limits: {
				usagePct: parseUsage("90%"),
			},
		});
		expect(reachedLimit(jUsage, "2026-12-04T18:10:00.000Z", 89.9)).toBeUndefined();
		expect(reachedLimit(jUsage, "2026-12-04T18:10:00.000Z", 90)).toMatchObject({
			kind: "usage",
		});
	});

	it("S313 AC 4: old journals without mode, target or limits read as a count run with N", () =>
	{
		const old: LimitJournalLike = {
			id: "R20261201T000000Z",
			n: 3,
			startedAt: "2026-12-01T00:00:00.000Z",
			events: [
				{
					kind: "item-start",
					id: "S1",
					at: "2026-12-01T00:01:00.000Z",
				},
				{
					kind: "item-start",
					id: "S2",
					at: "2026-12-01T00:02:00.000Z",
				},
			],
		};
		expect(runModeOf(old)).toBe("count");
		expect(startedLimitOf(old)).toBe(3);
		expect(reachedLimit(old, "2026-12-01T01:00:00.000Z")).toBeUndefined();

		const atN: LimitJournalLike = {
			...old,
			events: [
				...old.events,
				{
					kind: "item-start",
					id: "S3",
					at: "2026-12-01T00:03:00.000Z",
				},
			],
		};
		expect(reachedLimit(atN, "2026-12-01T01:00:00.000Z")).toMatchObject({
			kind: "started",
		});

		// Count run with both n and a tighter --started uses the tighter cap
		expect(startedLimitOf({
			mode: "count",
			n: 10,
			limits: {
				started: 4,
			},
		})).toBe(4);
	});

	it("S313 AC 5: reachedLimit checks plan usage below, at, and above the limit, refuses when no reading is available, and extracts seven_day utilization from rate_limit_event", () =>
	{
		const j = makeJournal({
			limits: {
				usagePct: 90,
			},
		});
		// Below, at, and above
		expect(reachedLimit(j, "2026-12-04T18:05:00.000Z", 85)).toBeUndefined();
		expect(reachedLimit(j, "2026-12-04T18:05:00.000Z", 90)).toMatchObject({
			kind: "usage",
		});
		expect(reachedLimit(j, "2026-12-04T18:05:00.000Z", 95)).toMatchObject({
			kind: "usage",
		});

		// Missing reading refuses rather than running without the limit
		const missing = reachedLimit(j, "2026-12-04T18:05:00.000Z", undefined);
		expect(missing).toMatchObject({
			kind: "usage",
		});
		expect(missing?.reason).toContain("no seven-day plan usage reading");

		// Extracts newest seven_day utilization from rate_limit_event stream, ignoring other windows/types
		const events = [
			{
				type: "rate_limit_event",
				rate_limit_info: {
					rateLimitType: "seven_day",
					utilization: 0.72,
					surpassedThreshold: 0.75,
				},
			},
			{
				type: "rate_limit_event",
				rate_limit_info: {
					rateLimitType: "five_hour",
					utilization: 0.99,
				},
			},
			{
				type: "assistant",
			},
			{
				type: "rate_limit_event",
				rate_limit_info: {
					rateLimitType: "seven_day",
					utilization: 0.9,
					surpassedThreshold: 0.9,
				},
			},
		];
		expect(sevenDayUsagePct(events)).toBe(90);
		expect(sevenDayUsagePct([])).toBeUndefined();
		expect(sevenDayUsagePct([{
			type: "rate_limit_event",
			rate_limit_info: {
				rateLimitType: "five_hour",
				utilization: 0.5,
			},
		}])).toBeUndefined();
	});

	it("validates malformed durations, until timestamps, usage values, and formats durations cleanly", () =>
	{
		expect(parseDuration("45s")).toBe(45_000);
		expect(() => parseDuration("")).toThrow();
		expect(() => parseDuration("0h")).toThrow();
		expect(() => parseDuration("-5m")).toThrow();
		expect(() => parseDuration("2x")).toThrow();
		expect(formatDuration(0)).toBe("0m");
		expect(formatDuration(45 * 60_000)).toBe("45m");
		expect(formatDuration(120 * 60_000)).toBe("2h");
		expect(formatDuration(90 * 60_000)).toBe("1h30m");

		expect(parseUntil("22:30:15", "2026-12-04T20:00:00.000Z", "UTC")).toBe("2026-12-04T22:30:15.000Z");
		expect(parseUntil("2026-12-04T22:30:15.000Z", "2026-12-04T20:00:00.000Z", "UTC")).toBe("2026-12-04T22:30:15.000Z");
		expect(() => parseUntil("25:00", "2026-12-04T18:00:00.000Z", "UTC")).toThrow();
		expect(() => parseUntil("2026-02-30T10:00:00Z", "2026-12-04T18:00:00.000Z", "UTC")).toThrow();
		expect(() => parseUntil("2026-12-04T10:00:00+25:00", "2026-12-04T18:00:00.000Z", "UTC")).toThrow();
		expect(() => parseUntil("not-a-time", "2026-12-04T18:00:00.000Z", "UTC")).toThrow();
		expect(() => parseUntil("22:00", "not-a-date", "UTC")).toThrow();
		expect(() => parseUntil("22:00", "2026-12-04T18:00:00.000Z", "Mars/Phobos")).toThrow();

		expect(() => parseUsage("0%")).toThrow();
		expect(() => parseUsage("101%")).toThrow();
		expect(() => parseUsage("abc")).toThrow();
		expect(parseUsageReading("0%")).toBe(0);
		expect(parseUsageReading("105%")).toBe(105);
		expect(() => parseUsageReading("abc")).toThrow();
		expect(() => limitStatuses(makeJournal(), "not-a-date")).toThrow();
		expect(sevenDayUsagePct([{
			rate_limit_type: "seven_day",
			utilization: 0.42,
		}])).toBe(42);
		expect(defaultTimeZone({
			BT_OWNER_TZ: "America/New_York",
		})).toBe("America/New_York");
		expect(defaultTimeZone({}).length).toBeGreaterThan(0);

		// limitStatuses reports reached until text cleanly and omits forRaw when absent
		const reached = limitStatuses(makeJournal({
			limits: {
				forMs: 3_600_000,
				until: "2026-12-04T19:00:00.000Z",
			},
		}), "2026-12-04T20:00:00.000Z");
		expect(reached.map((s) => s.text)).toEqual([
			"elapsed 2h of 1h",
			"until 2026-12-04T19:00:00.000Z (reached)",
		]);

		// runResolved excludes items later re-parked and handles events without IDs
		expect(runResolved({
			events: [
				{
					kind: "plan",
					at: "2026-12-04T18:00:00.000Z",
				},
				{
					kind: "merged",
					id: "S1",
					at: "2026-12-04T18:01:00.000Z",
				},
				{
					kind: "park",
					id: "S1",
					at: "2026-12-04T18:02:00.000Z",
				},
				{
					kind: "merged",
					id: "S2",
					at: "2026-12-04T18:03:00.000Z",
				},
			],
		})).toEqual(["S2"]);

		// limitStatuses reports all five limits at once
		const all = limitStatuses(makeJournal({
			limits: {
				started: 5,
				resolved: 3,
				forMs: 7_200_000,
				forRaw: "2h",
				until: "2026-12-04T21:00:00.000Z",
				usagePct: 90,
			},
		}), "2026-12-04T19:00:00.000Z", 50);
		expect(all.map((s) => s.text)).toEqual([
			"started 0 of 5",
			"resolved 0 of 3",
			"elapsed 1h of 2h",
			"until 2026-12-04T21:00:00.000Z (2h left)",
			"usage 50% of 90%",
		]);
	});

	it("keeps runResolved aligned with RUN_ITEM_KINDS when a non-shadow item event follows merged", () =>
	{
		const j = makeJournal({
			limits: {
				resolved: 1,
			},
			events: [
				{
					kind: "plan",
					at: "2026-12-04T18:00:00.000Z",
				},
				{
					kind: "item-start",
					id: "S1",
					at: "2026-12-04T18:01:00.000Z",
				},
				{
					kind: "merged",
					id: "S1",
					at: "2026-12-04T18:02:00.000Z",
				},
				{
					kind: "pr-open",
					id: "S1",
					at: "2026-12-04T18:03:00.000Z",
				},
			],
		});
		expect(runResolved(j)).toEqual([]);
		expect(reachedLimit(j, "2026-12-04T18:04:00.000Z")).toBeUndefined();
	});

	it("validates stored startedAt/until timestamps and treats negative or non-finite usagePct as missing", () =>
	{
		expect(() => limitStatuses(makeJournal({
			startedAt: "not-a-date",
			limits: {
				forMs: 60_000,
			},
		}), "2026-12-04T18:10:00.000Z")).toThrow();

		expect(() => limitStatuses(makeJournal({
			limits: {
				until: "not-a-date",
			},
		}), "2026-12-04T18:10:00.000Z")).toThrow();

		const jUsage = makeJournal({
			limits: {
				usagePct: 90,
			},
		});
		for (const bad of [-5, Number.NEGATIVE_INFINITY, Number.POSITIVE_INFINITY])
		{
			const hit = reachedLimit(jUsage, "2026-12-04T18:10:00.000Z", bad);
			expect(hit, `usagePct=${bad}`).toMatchObject({
				kind: "usage",
			});
			expect(hit?.reason).toContain("no seven-day plan usage reading");
		}
	});

	it("formats sub-minute durations in seconds and preserves offsetless ISO ms and DST spring-forward times", () =>
	{
		expect(formatDuration(45_000)).toBe("45s");
		expect(formatDuration(500)).toBe("1s");
		const subMin = limitStatuses(makeJournal({
			startedAt: "2026-12-04T18:00:00.000Z",
			limits: {
				forMs: parseDuration("45s"),
				forRaw: "45s",
				until: "2026-12-04T18:01:15.000Z",
			},
		}), "2026-12-04T18:00:45.000Z");
		expect(subMin.map((s) => s.text)).toEqual([
			"elapsed 45s of 45s",
			"until 2026-12-04T18:01:15.000Z (30s left)",
		]);

		// Offsetless local ISO preserves fractional seconds (.500, .5, .05)
		expect(parseUntil("2026-12-04T22:00:00.500", "2026-12-04T20:00:00.000Z", "America/Los_Angeles")).toBe("2026-12-05T06:00:00.500Z");
		expect(parseUntil("2026-12-04T22:00:00.5", "2026-12-04T20:00:00.000Z", "America/Los_Angeles")).toBe("2026-12-05T06:00:00.500Z");
		expect(parseUntil("2026-12-04T22:00:00.05", "2026-12-04T20:00:00.000Z", "America/Los_Angeles")).toBe("2026-12-05T06:00:00.050Z");

		// Nonexistent DST spring-forward wall time (02:30 on 2026-03-08 in America/Los_Angeles at 01:45 PST)
		// clamps forward to 03:30 PDT (10:30Z) instead of resolving backwards to 01:30 PST and rolling 24h to next day.
		expect(parseUntil("02:30", "2026-03-08T09:45:00.000Z", "America/Los_Angeles")).toBe("2026-03-08T10:30:00.000Z");
	});

	it("CLI check exits 0 below limit, 1 at limit, and 2 on usage error", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s313-limits-cli-"));
		try
		{
			const file = join(dir, "run.json");
			writeFileSync(file, JSON.stringify(makeJournal({
				limits: {
					forMs: 3_600_000,
					forRaw: "1h",
					usagePct: 80,
				},
			})));
			const ok = spawnSync(process.execPath, [CLI, "check", "--journal", file, "--now", "2026-12-04T18:30:00.000Z", "--usage", "50%"], {
				encoding: "utf8",
			});
			expect(ok.status, ok.stderr).toBe(0);

			const hit = spawnSync(process.execPath, [CLI, "check", "--journal", file, "--now", "2026-12-04T19:00:00.000Z", "--usage", "50%"], {
				encoding: "utf8",
			});
			expect(hit.status).toBe(1);
			expect(hit.stdout).toContain("limit reached (for)");

			expect(limitsMain(["check", "--journal", file, "--now", "2026-12-04T18:30:00.000Z", "--usage", "50%"])).toBe(0);
			expect(limitsMain(["check", "--journal", file, "--now", "2026-12-04T18:30:00.000Z", "--usage", "80%"])).toBe(1);
			expect(limitsMain(["bad"])).toBe(2);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S314 AC 4: model-pick is ignored by runItemStates and runResolved so planned and terminal states stay true", () =>
	{
		const j = makeJournal({
			limits: {
				resolved: 1,
			},
			events: [
				{
					kind: "plan",
					items: ["S1", "S2", "S3"],
					at: "2026-12-04T18:00:00.000Z",
				},
				// Unstarted item picked before start: must NOT enter planned or inFlight.
				{
					kind: "model-pick",
					id: "S99",
					at: "2026-12-04T18:00:30.000Z",
				},
				{
					kind: "item-start",
					id: "S1",
					at: "2026-12-04T18:01:00.000Z",
				},
				{
					kind: "merged",
					id: "S1",
					at: "2026-12-04T18:02:00.000Z",
				},
				// Post-merge model-pick (e.g. a follow-up review naming S1) must NOT move S1 back to inFlight.
				{
					kind: "model-pick",
					id: "S1",
					at: "2026-12-04T18:02:30.000Z",
				},
				{
					kind: "item-start",
					id: "S2",
					at: "2026-12-04T18:03:00.000Z",
				},
				{
					kind: "park",
					id: "S2",
					at: "2026-12-04T18:04:00.000Z",
				},
				{
					kind: "model-pick",
					id: "S2",
					at: "2026-12-04T18:04:30.000Z",
				},
				{
					kind: "item-start",
					id: "S3",
					at: "2026-12-04T18:05:00.000Z",
				},
				{
					kind: "held",
					id: "S3",
					at: "2026-12-04T18:06:00.000Z",
				},
				{
					kind: "model-pick",
					id: "S3",
					at: "2026-12-04T18:06:30.000Z",
				},
			],
		});
		expect(runItemStates(j)).toEqual({
			planned: ["S1", "S2", "S3"],
			finished: ["S1"],
			inFlight: [],
			parked: ["S2"],
			setAside: ["S3"],
			next: [],
		});
		expect(runResolved(j)).toEqual(["S1"]);
		expect(reachedLimit(j, "2026-12-04T18:07:00.000Z")).toMatchObject({
			kind: "resolved",
		});
	});
});

