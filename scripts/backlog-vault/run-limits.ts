/**
 * Run modes and limits (S313 ACs 4–5): the one definition of a backlog run's mode (`count`, `through`,
 * `chain`), its optional limits (`--started`, `--resolved`, `--for`, `--until`, `--usage`), how each limit
 * is parsed, how seven-day plan usage is read from Claude Code Remote's `rate_limit_event` stream, and
 * whether any limit has been reached.
 *
 * Both `claims.ts` (`run start`, `runCapRefusal`, `claim`, `run event item-start`) and `runs.ts`
 * (`runProgress`, `renderProgress`) call these helpers, so enforcing a limit and displaying its usage
 * never drift apart (ADR-025). An old journal written before S313 carries no `mode`, `target`, or
 * `limits`, and reads as a `count` run with its `n`.
 *
 * CLI (from the repository root):
 *   node scripts/backlog-vault/run-limits.ts check --journal <run.json> [--now <iso>] [--usage <pct>]
 *       exit 0 when no limit is reached, exit 1 printing the reached limit (2 on usage/read error)
 */

import { readFileSync } from "node:fs";
import { parseArgs } from "node:util";
import { isRunDirectly } from "./run-directly.ts";

/** The three backlog run modes (S313 AC 1, AC 3): fixed item count, run through target in backlog order, or target's dependency/design chain only. */
export const RUN_MODES = ["count", "through", "chain"] as const;
export type RunMode = typeof RUN_MODES[number];

/** The five limit kinds a backlog run accepts (at most one of each, S313 AC 4). */
export const LIMIT_KINDS = ["started", "resolved", "for", "until", "usage"] as const;
export type LimitKind = typeof LIMIT_KINDS[number];

/** Optional limits stored on a run journal (`claims.ts run start`, S313 AC 4). */
export interface RunLimits
{
	/** Maximum number of distinct items started in this run (`--started N`). */
	started?: number;
	/** Maximum number of distinct items resolved (merged) in this run (`--resolved N`). */
	resolved?: number;
	/** Maximum wall-clock run duration in milliseconds (`--for 2h`, `--for 90m`). */
	forMs?: number;
	/** Original duration argument (e.g. `"2h"`, `"90m"`) kept for progress display. */
	forRaw?: string;
	/** End time as a canonical UTC ISO-8601 string (`--until 22:00` resolved in owner's time zone at start, or an ISO time). */
	until?: string;
	/** Maximum seven-day plan usage percentage, 0–100 (e.g. `90` for `--usage 90%`). */
	usagePct?: number;
}

/**
 * The item events `run event` takes, each needing an item ID (run-backlog steps 2–5 say where each is logged). `shadow`
 * (S226) is the one no agent logs by hand: scripts/verify.sh's shadow run logs it after each finishing gate of an item
 * under `/run-backlog` (verify-shadow.ts), with the gate's result as `--result <json>` (shadow-result.ts).
 * Defined here so `run-limits.ts`, `claims.ts` (which re-exports it) and `runs.ts` share one list (ADR-025).
 */
export const RUN_ITEM_KINDS: string[] = [
	"item-start", "needs-lead", "park", "resume", "held", "pr-open", "ready", "merged",
	"conflict", "duplicate", "turn-cap", "findings", "shadow",
];

/** The item events that end a park: the owner answered, a worker started it again, it merged, or it was set aside. */
const UNPARK = ["resume", "item-start", "merged", "held"];

/** Minimal journal shape needed to read mode, target, starts, resolutions, and limits (avoids a runtime cycle with claims.ts). */
export interface LimitJournalLike
{
	id: string;
	n?: number;
	mode?: RunMode;
	target?: string;
	limits?: RunLimits;
	startedAt: string;
	events: { kind: string;
		id?: string;
		items?: string[];
		at: string }[];
}

/** Per-item progress buckets derived from a run journal's `plan` and `RUN_ITEM_KINDS` events (ADR-025). */
export interface RunItemStates
{
	planned: string[];
	finished: string[];
	inFlight: string[];
	parked: string[];
	setAside: string[];
	next: string[];
}

/** Status of one configured limit, for both limit enforcement ({@link reachedLimit}) and progress display (`runs.ts progress`). */
export interface LimitStatus
{
	kind: LimitKind;
	reached: boolean;
	/** Short human-readable status line, e.g. `"started 3 of 10"`, `"elapsed 45m of 2h"`, `"usage 72% of 90%"`. */
	text: string;
	/** Why the limit is reached (present when `reached` is true). */
	reason?: string;
}

/** A reached limit returned by {@link reachedLimit}. */
export interface ReachedLimit
{
	kind: LimitKind;
	reason: string;
	text: string;
}

/** Shape of a Claude Code Remote `rate_limit_event` entry (`list_events`, kinds `rate_limit_event`, S313 AC 5). */
export interface RateLimitEventLike
{
	type?: string;
	rate_limit_info?: {
		rateLimitType?: string;
		rate_limit_type?: string;
		utilization?: number;
		surpassedThreshold?: number;
		resetsAt?: number;
		status?: string;
	};
	/** Some flat shapes carry the window fields directly on the event. */
	rateLimitType?: string;
	rate_limit_type?: string;
	utilization?: number;
}

/** Effective mode of a journal: old journals written before S313 have no `mode` and read as `"count"`. */
export function runModeOf(journal: Pick<LimitJournalLike, "mode">): RunMode
{
	return journal.mode ?? "count";
}

/**
 * Effective started-items cap for a journal, or `undefined` when no started-items cap applies.
 * A `count` run (including old pre-S313 journals) is capped by `n` and, if `--started` is also set,
 * by the smaller of the two. A `through` or `chain` run is capped only when `--started` is set.
 */
export function startedLimitOf(journal: Pick<LimitJournalLike, "mode" | "n" | "limits">): number | undefined
{
	const mode = runModeOf(journal);
	const explicit = journal.limits?.started;
	if (mode === "count")
	{
		if (journal.n !== undefined && explicit !== undefined)
		{
			return Math.min(journal.n, explicit);
		}
		return explicit ?? journal.n;
	}
	return explicit;
}

/**
 * The items this run has started (S308 AC 1): each ID with an `item-start` in its journal, once, in the order of its
 * first. An item an earlier run started and this one carries on (a stacked pull request joining the merge order, a
 * parked item resumed: run-backlog step 0) has its `resume`, `pr-open` or `merged` here but no `item-start`, so it is
 * never one of them, as runs.ts summarizeRun counts its `itemsStarted`. runs.ts runProgress prints the count against
 * the run's started-items limit (`n` or `--started`). Re-exported by `claims.ts` (ADR-025).
 */
export function runStarted(journal: Pick<LimitJournalLike, "events">): string[]
{
	const out: string[] = [];
	for (const e of journal.events)
	{
		if (e.kind === "item-start" && e.id !== undefined && !out.includes(e.id))
		{
			out.push(e.id);
		}
	}
	return out;
}

/**
 * Single source of truth for per-item journal state (S221 AC 1, S313 AC 4, ADR-025), shared by
 * `runs.ts runProgress` and {@link runResolved}. Planned is every ID named by `plan` plus every ID
 * with a non-shadow `RUN_ITEM_KINDS` event; each item's state is its newest non-shadow `RUN_ITEM_KINDS`
 * event, except that only `UNPARK` kinds replace a `park`.
 */
export function runItemStates(journal: Pick<LimitJournalLike, "events">): RunItemStates
{
	const planned: string[] = [];
	const plan = (id: string) =>
	{
		if (!planned.includes(id))
		{
			planned.push(id);
		}
	};
	const state = new Map<string, string>();
	for (const e of journal.events)
	{
		if (e.kind === "plan")
		{
			(e.items ?? []).forEach(plan);
		}
		else if (e.id && RUN_ITEM_KINDS.includes(e.kind) && e.kind !== "shadow")
		{
			plan(e.id);
			if (state.get(e.id) !== "park" || UNPARK.includes(e.kind))
			{
				state.set(e.id, e.kind);
			}
		}
	}
	const inState = (...kinds: (string | undefined)[]) => planned.filter((id) => kinds.includes(state.get(id)));
	const finished = inState("merged");
	const parked = inState("park");
	const setAside = inState("held");
	const next = inState(undefined);
	const inFlight = planned.filter((id) => state.has(id) && !["merged", "park", "held"].includes(state.get(id)!));
	return {
		planned,
		finished,
		inFlight,
		parked,
		setAside,
		next,
	};
}

/**
 * Distinct items resolved (merged or set `done`) in this run (S313 AC 4).
 * Delegates directly to {@link runItemStates} so `--resolved` enforcement and `runs.ts progress` never diverge (ADR-025).
 */
export function runResolved(journal: Pick<LimitJournalLike, "events">): string[]
{
	return runItemStates(journal).finished;
}

/**
 * Parse a positive duration such as `"2h"`, `"90m"`, `"1h30m"`, or `"45s"` into milliseconds (S313 AC 4).
 * Rejects zero, negative, empty, or unrecognized strings with an Error.
 */
export function parseDuration(raw: string): number
{
	const trimmed = raw.trim();
	const m = /^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/i.exec(trimmed);
	if (!m || (!m[1] && !m[2] && !m[3]))
	{
		throw new Error(`invalid duration '${raw}': use e.g. 2h, 90m, or 1h30m`);
	}
	const hours = m[1] ? Number(m[1]) : 0;
	const mins = m[2] ? Number(m[2]) : 0;
	const secs = m[3] ? Number(m[3]) : 0;
	const ms = ((hours * 60 + mins) * 60 + secs) * 1000;
	if (!Number.isFinite(ms) || ms <= 0)
	{
		throw new Error(`duration must be greater than zero, not '${raw}'`);
	}
	return ms;
}

/** Format a non-negative duration in milliseconds into compact human form (`2h`, `1h30m`, `45m`, `45s`, `0m`). */
export function formatDuration(ms: number): string
{
	if (ms <= 0)
	{
		return "0m";
	}
	if (ms < 60_000)
	{
		return `${Math.max(1, Math.floor(ms / 1000))}s`;
	}
	const clamped = Math.floor(ms / 60_000);
	const hours = Math.floor(clamped / 60);
	const mins = clamped % 60;
	if (hours > 0 && mins > 0)
	{
		return `${hours}h${mins}m`;
	}
	if (hours > 0)
	{
		return `${hours}h`;
	}
	return `${mins}m`;
}

/** Validate a calendar date `(year, month, day)` without JS's silent overflow (`2026-02-30` → March 2). */
function isValidCalendarDate(year: number, month: number, day: number): boolean
{
	if (month < 1 || month > 12 || day < 1 || day > 31)
	{
		return false;
	}
	const d = new Date(Date.UTC(year, month - 1, day));
	return d.getUTCFullYear() === year && d.getUTCMonth() === month - 1 && d.getUTCDate() === day;
}

/** Extract wall-clock date/time parts of a UTC instant in an IANA `timeZone`. */
function zonedParts(utcMs: number, timeZone: string): { year: number;
	month: number;
	day: number;
	hour: number;
	minute: number;
	second: number }
{
	const fmt = new Intl.DateTimeFormat("en-US", {
		timeZone,
		year: "numeric",
		month: "2-digit",
		day: "2-digit",
		hour: "2-digit",
		minute: "2-digit",
		second: "2-digit",
		hourCycle: "h23",
	});
	const map: Record<string, number> = {};
	for (const p of fmt.formatToParts(new Date(utcMs)))
	{
		if (p.type !== "literal")
		{
			map[p.type] = Number(p.value);
		}
	}
	return {
		year: map.year!,
		month: map.month!,
		day: map.day!,
		hour: map.hour === 24 ? 0 : map.hour!,
		minute: map.minute!,
		second: map.second!,
	};
}

/** Convert a wall-clock `(year, month, day, hour, minute, second)` in an IANA `timeZone` to UTC milliseconds. */
function zonedWallToUtcMs(year: number, month: number, day: number, hour: number, minute: number, second: number, timeZone: string): number
{
	const targetWallAsUtc = Date.UTC(year, month - 1, day, hour, minute, second);
	let guess = targetWallAsUtc;
	// Two fixed-point iterations handle DST transitions accurately in pure Intl without external timezone libraries.
	for (let i = 0; i < 2; i++)
	{
		const p = zonedParts(guess, timeZone);
		const actualWallAsUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
		const diff = actualWallAsUtc - targetWallAsUtc;
		if (diff === 0)
		{
			break;
		}
		guess -= diff;
	}
	// If the requested wall time fell into a nonexistent DST spring-forward gap and settled before the transition,
	// shift forward across the gap (matching Temporal compatible / Java ZonedDateTime disambiguation).
	const finalParts = zonedParts(guess, timeZone);
	const finalWallAsUtc = Date.UTC(finalParts.year, finalParts.month - 1, finalParts.day, finalParts.hour, finalParts.minute, finalParts.second);
	if (finalWallAsUtc < targetWallAsUtc)
	{
		guess += targetWallAsUtc - finalWallAsUtc;
	}
	return guess;
}

/** Default owner time zone: `BT_OWNER_TZ` when set, else the system IANA time zone. */
export function defaultTimeZone(env: Record<string, string | undefined> = process.env): string
{
	return env.BT_OWNER_TZ?.trim() || Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

/**
 * Parse an `--until` value into a canonical UTC ISO-8601 timestamp (S313 AC 4):
 * - Full ISO-8601 with offset or `Z` (e.g. `2026-12-05T06:00:00Z`, `2026-12-04T22:00-08:00`)
 * - Local ISO-8601 without offset (e.g. `2026-12-04T22:00`, `2026-12-04T22:00:00`), read in `timeZone`
 * - Clock time `HH:MM` or `HH:MM:SS` (e.g. `22:00`), read in `timeZone` on `now`'s local date — rolling
 *   to the next calendar day in `timeZone` if that clock time has already passed on `now`'s local date.
 * Rejects invalid dates, out-of-range times, or invalid IANA time zones.
 */
export function parseUntil(raw: string, now: string | Date, timeZone = defaultTimeZone()): string
{
	const trimmed = raw.trim();
	const nowMs = typeof now === "string" ? Date.parse(now) : now.getTime();
	if (Number.isNaN(nowMs))
	{
		throw new Error(`invalid reference time '${String(now)}'`);
	}

	// Verify timeZone is a valid IANA zone before parsing local forms.
	try
	{
		new Intl.DateTimeFormat("en-US", {
			timeZone,
		});
	}
	catch
	{
		throw new Error(`invalid time zone '${timeZone}'`);
	}

	// 1. Clock time HH:MM[:SS] (no date): read in the owner's time zone.
	const clock = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(trimmed);
	if (clock)
	{
		const hour = Number(clock[1]);
		const minute = Number(clock[2]);
		const second = clock[3] ? Number(clock[3]) : 0;
		if (hour > 23 || minute > 59 || second > 59)
		{
			throw new Error(`invalid end time '${raw}': hour must be 00–23 and minute/second 00–59`);
		}
		const localNow = zonedParts(nowMs, timeZone);
		let utcMs = zonedWallToUtcMs(localNow.year, localNow.month, localNow.day, hour, minute, second, timeZone);
		if (utcMs <= nowMs)
		{
			// Clock time already passed today in the owner's zone → next calendar day at that wall time.
			const nextDate = new Date(Date.UTC(localNow.year, localNow.month - 1, localNow.day + 1));
			utcMs = zonedWallToUtcMs(nextDate.getUTCFullYear(), nextDate.getUTCMonth() + 1, nextDate.getUTCDate(), hour, minute, second, timeZone);
		}
		return new Date(utcMs).toISOString();
	}

	// 2. ISO date-time with or without explicit timezone offset.
	const iso = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,3}))?)?(Z|[+-]\d{2}:\d{2})?$/i.exec(trimmed);
	if (!iso)
	{
		throw new Error(`invalid --until time '${raw}': use HH:MM (in your time zone) or an ISO-8601 timestamp`);
	}
	const year = Number(iso[1]);
	const month = Number(iso[2]);
	const day = Number(iso[3]);
	const hour = Number(iso[4]);
	const minute = Number(iso[5]);
	const second = iso[6] ? Number(iso[6]) : 0;
	const offset = iso[8];
	if (!isValidCalendarDate(year, month, day) || hour > 23 || minute > 59 || second > 59)
	{
		throw new Error(`invalid --until date or time '${raw}'`);
	}
	if (offset)
	{
		if (offset.toUpperCase() !== "Z")
		{
			const offH = Number(offset.slice(1, 3));
			const offM = Number(offset.slice(4, 6));
			if (offH > 23 || offM > 59)
			{
				throw new Error(`invalid timezone offset in '${raw}'`);
			}
		}
		const parsed = Date.parse(trimmed);
		if (Number.isNaN(parsed))
		{
			throw new Error(`invalid --until timestamp '${raw}'`);
		}
		return new Date(parsed).toISOString();
	}
	// ISO date-time with no offset: read in the owner's time zone, preserving fractional seconds.
	const ms = iso[7] ? Number(iso[7].padEnd(3, "0")) : 0;
	const utcMs = zonedWallToUtcMs(year, month, day, hour, minute, second, timeZone) + ms;
	return new Date(utcMs).toISOString();
}

/**
 * Parse a plan usage limit percentage such as `"90%"` or `"85.5%"` (or bare `"90"`) into a number in `(0, 100]` (S313 AC 4–5).
 * Rejects 0, negative numbers, values above 100, and non-numeric strings.
 */
export function parseUsage(raw: string): number
{
	const trimmed = raw.trim();
	const m = /^(\d+(?:\.\d+)?)%?$/.exec(trimmed);
	if (!m)
	{
		throw new Error(`invalid --usage '${raw}': use a percentage from 1% to 100% (e.g. 90%)`);
	}
	const pct = Number(m[1]);
	if (!Number.isFinite(pct) || pct <= 0 || pct > 100)
	{
		throw new Error(`--usage must be greater than 0% and at most 100%, not '${raw}'`);
	}
	return pct;
}

/**
 * Parse a current seven-day usage reading such as `"0%"`, `"72.5%"`, or `"105%"` into a non-negative percentage.
 * Unlike {@link parseUsage} (which validates a configured limit in `(0, 100]`), a live reading may be `0%` at the
 * start of a window or exceed `100%` when the window is surpassed.
 */
export function parseUsageReading(raw: string): number
{
	const trimmed = raw.trim();
	const m = /^(\d+(?:\.\d+)?)%?$/.exec(trimmed);
	if (!m)
	{
		throw new Error(`invalid --usage reading '${raw}': use a non-negative percentage (e.g. 0%, 72%, 90%)`);
	}
	const pct = Number(m[1]);
	if (!Number.isFinite(pct) || pct < 0)
	{
		throw new Error(`--usage reading must be a non-negative percentage, not '${raw}'`);
	}
	return pct;
}

/**
 * Extract the seven-day window's plan utilization percentage (0–100) from a session's `rate_limit_event` list
 * (newest event wins, S313 AC 5). Claude Code Remote's `list_events` (`kinds: ["rate_limit_event"]`) reports
 * `utilization` as a fraction (`0..1`, e.g. `0.85` for 85%) under `rate_limit_info` for `seven_day`.
 * Returns `undefined` when no seven-day `rate_limit_event` with a finite `utilization` is present.
 */
export function sevenDayUsagePct(events: readonly RateLimitEventLike[]): number | undefined
{
	for (let i = events.length - 1; i >= 0; i--)
	{
		const e = events[i];
		if (!e)
		{
			continue;
		}
		if (e.type !== undefined && e.type !== "rate_limit_event")
		{
			continue;
		}
		const info = e.rate_limit_info ?? e;
		const windowType = info.rateLimitType ?? info.rate_limit_type;
		const util = info.utilization;
		if (windowType === "seven_day" && typeof util === "number" && Number.isFinite(util) && util >= 0)
		{
			// Convert 0..1 fraction to 0..100 percentage, rounding to 1 decimal place to prevent float drift (0.29 * 100).
			return Math.round(util * 1000) / 10;
		}
	}
	return undefined;
}

/**
 * Compute the status of every configured limit on `journal` at `now` with optional seven-day `usagePct` (0–100).
 * This is the one calculation backing both {@link reachedLimit} and `runs.ts progress` (ADR-025).
 *
 * When `usagePct` is `undefined` (no reading available) and the run has a `--usage` limit, the limit is
 * marked reached so the run refuses to start new items without a reading (S313 AC 5).
 */
export function limitStatuses(journal: LimitJournalLike, now: string | Date, usagePct?: number): LimitStatus[]
{
	const statuses: LimitStatus[] = [];
	const nowMs = typeof now === "string" ? Date.parse(now) : now.getTime();
	if (Number.isNaN(nowMs))
	{
		throw new Error(`invalid current time '${String(now)}'`);
	}
	const startedLimit = startedLimitOf(journal);
	if (startedLimit !== undefined)
	{
		const used = runStarted(journal).length;
		const reached = used >= startedLimit;
		statuses.push({
			kind: "started",
			reached,
			text: `started ${used} of ${startedLimit}`,
			...(reached ? {
				reason: `started limit reached (${used} of ${startedLimit} items started)`,
			} : {}),
		});
	}

	const limits = journal.limits;
	if (limits?.resolved !== undefined)
	{
		const used = runResolved(journal).length;
		const reached = used >= limits.resolved;
		statuses.push({
			kind: "resolved",
			reached,
			text: `resolved ${used} of ${limits.resolved}`,
			...(reached ? {
				reason: `resolved limit reached (${used} of ${limits.resolved} items resolved)`,
			} : {}),
		});
	}

	if (limits?.forMs !== undefined)
	{
		const startedMs = Date.parse(journal.startedAt);
		if (Number.isNaN(startedMs))
		{
			throw new Error(`invalid journal startedAt '${String(journal.startedAt)}'`);
		}
		const elapsedMs = Math.max(0, nowMs - startedMs);
		const reached = elapsedMs >= limits.forMs;
		const label = limits.forRaw ?? formatDuration(limits.forMs);
		statuses.push({
			kind: "for",
			reached,
			text: `elapsed ${formatDuration(elapsedMs)} of ${label}`,
			...(reached ? {
				reason: `duration limit reached (${formatDuration(elapsedMs)} of ${label})`,
			} : {}),
		});
	}

	if (limits?.until !== undefined)
	{
		const untilMs = Date.parse(limits.until);
		if (Number.isNaN(untilMs))
		{
			throw new Error(`invalid journal limits.until '${String(limits.until)}'`);
		}
		const reached = nowMs >= untilMs;
		const remaining = formatDuration(Math.max(0, untilMs - nowMs));
		statuses.push({
			kind: "until",
			reached,
			text: reached ? `until ${limits.until} (reached)` : `until ${limits.until} (${remaining} left)`,
			...(reached ? {
				reason: `end time reached (${limits.until})`,
			} : {}),
		});
	}

	if (limits?.usagePct !== undefined)
	{
		if (usagePct === undefined || !Number.isFinite(usagePct) || usagePct < 0)
		{
			statuses.push({
				kind: "usage",
				reached: true,
				text: `usage — of ${limits.usagePct}%`,
				reason: `no seven-day plan usage reading is available (cannot check --usage ${limits.usagePct}%)`,
			});
		}
		else
		{
			const reached = usagePct >= limits.usagePct;
			statuses.push({
				kind: "usage",
				reached,
				text: `usage ${usagePct}% of ${limits.usagePct}%`,
				...(reached ? {
					reason: `plan usage limit reached (${usagePct}% of ${limits.usagePct}%)`,
				} : {}),
			});
		}
	}

	return statuses;
}

/**
 * Given a run journal, the current time, and the current seven-day plan usage reading (0–100 percentage,
 * or `undefined` when unavailable), return the first reached limit or `undefined` when none is reached
 * (S313 AC 4–5).
 */
export function reachedLimit(journal: LimitJournalLike, now: string | Date, usagePct?: number): ReachedLimit | undefined
{
	const hit = limitStatuses(journal, now, usagePct).find((s) => s.reached);
	if (!hit)
	{
		return undefined;
	}
	return {
		kind: hit.kind,
		reason: hit.reason ?? hit.text,
		text: hit.text,
	};
}

/** CLI entry point: `run-limits.ts check --journal <run.json> [--now <iso>] [--usage <pct>]`. */
export function main(argv: string[]): number
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			journal: {
				type: "string",
			},
			now: {
				type: "string",
			},
			usage: {
				type: "string",
			},
		},
	});
	if (positionals[0] !== "check" || !values.journal)
	{
		console.error("usage: run-limits.ts check --journal <run.json> [--now <iso>] [--usage <pct>]");
		return 2;
	}
	const journal = JSON.parse(readFileSync(values.journal, "utf8")) as LimitJournalLike;
	const now = values.now ?? new Date().toISOString();
	const usagePct = values.usage === undefined ? undefined : parseUsageReading(values.usage);
	const hit = reachedLimit(journal, now, usagePct);
	if (hit)
	{
		console.log(`limit reached (${hit.kind}): ${hit.reason}`);
		return 1;
	}
	console.log("ok: no limit reached");
	return 0;
}

if (isRunDirectly(import.meta.url))
{
	try
	{
		process.exitCode = main(process.argv.slice(2));
	}
	catch (error)
	{
		console.error(`run-limits.ts: ${(error as Error).message}`);
		process.exitCode = 2;
	}
}
