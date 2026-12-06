/**
 * runs.ts (S158 ACs 2, 3, 5 and 7): summarizeRun against hand-built journals, what counts and what is
 * clean, the next run's concurrency from the run entries, and the turn-cap hits still due.
 */

import { spawnSync } from "node:child_process";
import {
	mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { RunEvent, RunJournal } from "./claims.ts";
import type { LedgerEntry } from "./ledger.ts";
import { parseFragment } from "./ledger.ts";
import type {
	RestWorkflowRun, RunRecord, RunsIo,
} from "./runs.ts";
import {
	ciRunId, concurrencyFromRuns, endReviewProblems, formatReviewState, main, MODEL_ESCALATE_FAILURES, MODEL_TRIAL_INTERVAL, modelHistory,
	modelHistoryFromJournals, prePrFindingsByPr, readStageCi, renderProgress, renderRunEntry, repoFromRemote, REVIEW_CEILING_ITEMS, reviewBase,
	reviewState, runEvidence, runProgress, runRecordOf, STAGE_CI_POLL_MS, STAGE_CI_WAIT_MS, stageCiOf, stageCiRuns, summarizeRun, unlistedTurnCaps,
} from "./runs.ts";
import { FakeGithub } from "./github-fake.ts";

const T0 = Date.parse("2026-11-21T00:00:00.000Z");
const MIN = 60_000;
/** An event `m` minutes into the run. */
const ev = (kind: string, m: number, extra: Partial<RunEvent> = {}): RunEvent => ({
	kind,
	...extra,
	at: new Date(T0 + m * MIN).toISOString(),
});
const item = (kind: string, id: string, m: number, extra: Partial<RunEvent> = {}) => ev(kind, m, {
	id,
	...extra,
});
const journal = (events: RunEvent[], c = 2): RunJournal => ({
	id: "R20261121T000000Z",
	n: 10,
	c,
	startedAt: new Date(T0).toISOString(),
	events,
});
/**
 * Summarize; every pull request the events open counts 0 findings unless `findings` names it (a null there is
 * unknown), so a test about something else isn't judged on unknown findings.
 */
const sum = (events: RunEvent[], opts: { c?: number;
	findings?: Record<number, number | null>;
	abandoned?: boolean } = {}) => summarizeRun(journal(events, opts.c ?? 2), {
	...Object.fromEntries(events.filter((e) => e.kind === "pr-open" && e.pr !== undefined).map((e) => [e.pr!, 0])),
	...opts.findings,
}, {
	abandoned: opts.abandoned ?? false,
});
/** The run judge's verdict (S224 AC 11), logged `m` minutes in. */
const verdict = (v: "clean" | "not-clean", m = 59, reason = "two at a time caused nothing: 0 conflicts, 0 duplicates") => ev("clean-verdict", m, {
	verdict: v,
	reason,
});
/** One item's whole life: start, its pull request, ready, merged. */
const life = (id: string, pr: number, start: number, ready: number, merged: number) => [
	item("item-start", id, start), item("pr-open", id, ready, {
		pr,
	}), item("ready", id, ready), item("merged", id, merged),
];
/** A counted run at C = 2: four items, two at a time, all merged within the hour. */
const countedRun = (extra: RunEvent[] = []) => [...life("S1", 1, 0, 20, 30), ...life("S2", 2, 5, 25, 35), ...life("S3", 3, 31, 40, 50), ...life("S4", 4, 36, 45, 55), ...extra]
	.sort((a, b) => Date.parse(a.at) - Date.parse(b.at));

describe("prePrFindingsByPr (owner, 2026-11-26: \"Count pre-PR findings (Recommended)\")", () =>
{
	it("sums each item's findings events onto its pull request; a pull request whose item logged none is unknown (null), never 0", () =>
	{
		const events = [
			...countedRun(),
			item("findings", "S1", 15, {
				count: 2,
			}),
			item("findings", "S1", 18, {
				count: 1,
			}),
			item("findings", "S3", 38, {
				count: 0,
			}),
		];
		expect(prePrFindingsByPr(journal(events))).toEqual({
			1: 3,
			2: null,
			3: 0,
			4: null,
		});
		// Two of four unknown: the run is unmeasured, never an average of the two known.
		const s = sum(events, {
			findings: prePrFindingsByPr(journal(events)),
		});
		expect(s.findingsPerPr).toBeNull();
		expect(s.unknownFindingsPrs).toBe(2);
		expect(s.clean).toBe(false);
	});

	it("an item's findings go to its first pull request once (a later one of the same item is unknown), a pr-open logged twice is one pull request, and an item with no pull request in the run adds nothing", () =>
	{
		const events = [
			item("pr-open", "S1", 1, {
				pr: 7,
			}),
			item("findings", "S1", 2, {
				count: 4,
			}),
			item("pr-open", "S1", 3, {
				pr: 7,
			}),
			item("pr-open", "S1", 4, {
				pr: 9,
			}),
			item("findings", "S5", 5, {
				count: 6,
			}),
		];
		expect(prePrFindingsByPr(journal(events))).toEqual({
			7: 4,
			9: null,
		});
	});

	it("a pull request opened for an item an earlier run started (joined in step 0) has no findings here, and is left out of the measure: carried over, never unknown", () =>
	{
		const counts = ["S1", "S2", "S3", "S4"].map((id, i) => item("findings", id, 15, {
			count: i === 0 ? 1 : 0,
		}));
		const events = [...countedRun(), ...counts, item("pr-open", "S90", 56, {
			pr: 90,
		}), verdict("clean")];
		expect(prePrFindingsByPr(journal(events))[90]).toBeNull();
		expect(sum(events, {
			findings: prePrFindingsByPr(journal(events)),
		})).toMatchObject({
			prs: [1, 2, 3, 4, 90],
			findingsPerPr: 0.25,
			unknownFindingsPrs: 0,
			carriedOverPrs: 1,
			clean: true,
		});
	});

	it("nine items this run started, all with counts, plus four carried-over pull requests: measured over the nine", () =>
	{
		const nine = Array.from({
			length: 9,
		}, (_, i) => `S${i + 1}`);
		// Two at a time, five minutes apart, each merged ten minutes after it starts.
		const events = [
			...nine.flatMap((id, i) => [...life(id, i + 1, i * 5, i * 5 + 5, i * 5 + 10), item("findings", id, i * 5 + 4, {
				count: i === 0 ? 9 : 0,
			})]),
			...[91, 92, 93, 94].map((pr, i) => item("pr-open", `S${pr}`, 60 + i, {
				pr,
			})),
			verdict("clean", 70),
		].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
		const s = sum(events, {
			findings: prePrFindingsByPr(journal(events)),
		});
		expect(s).toMatchObject({
			itemsStarted: 9,
			findingsPerPr: 1,
			unknownFindingsPrs: 0,
			carriedOverPrs: 4,
			counted: true,
			clean: true,
		});
		expect(s.prs).toHaveLength(13);
		expect(renderRunEntry(s, {
			date: "2026-11-21",
			stamp: "20261121T000000Z",
			head: "x",
		})).toContain("| Carried-over pull requests (not measured) | 4 |");
	});

	it("one pull request known at 0 and twelve unknown: unmeasured, so it reads unknown (and with no verdict is not clean)", () =>
	{
		// Thirteen items this run started, so none is carried over.
		const thirteen = [...countedRun(), ...Array.from({
			length: 9,
		}, (_, i) => life(`S${10 + i}`, 10 + i, 56 + i * 2, 56 + i * 2, 57 + i * 2)).flat()].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
		const findings = prePrFindingsByPr(journal([...thirteen, item("findings", "S1", 15, {
			count: 0,
		})]));
		expect(Object.values(findings).filter((n) => n === null)).toHaveLength(12);
		const s = sum(thirteen, {
			findings,
		});
		expect(s).toMatchObject({
			counted: true,
			findingsPerPr: null,
			unknownFindingsPrs: 12,
			clean: false,
		});
	});

	it("a run whose findings are all unknown has no findings figure; its entry says unknown", () =>
	{
		const s = sum(countedRun(), {
			findings: prePrFindingsByPr(journal(countedRun())),
		});
		expect(s).toMatchObject({
			counted: true,
			findingsPerPr: null,
			unknownFindingsPrs: 4,
			clean: false,
		});
		const text = renderRunEntry(s, {
			date: "2026-11-21",
			stamp: "20261121T000000Z",
			head: "x",
		});
		expect(text).toContain("| Findings per pull request | unknown |");
		expect(text).toContain("| Pull requests with unknown findings | 4 |");
	});
});

describe("summarizeRun", () =>
{
	it("summary: a counted run's figures", () =>
	{
		const s = sum(countedRun([verdict("clean")]), {
			findings: {
				1: 1,
				3: 1,
			},
		});
		expect(s).toMatchObject({
			itemsStarted: 4,
			peak: 2,
			merged: 4,
			prs: [1, 2, 3, 4],
			findingsPerPr: 0.5,
			drain: 35 * MIN,
			counted: true,
			clean: true,
		});
		expect(s.items.find((i) => i.id === "S1")).toMatchObject({
			build: 20 * MIN,
			mergeWait: 10 * MIN,
			ownerWait: 0,
		});
	});

	it("summary: a resumed item is in flight again, and its owner wait runs park → resume", () =>
	{
		const s = sum([item("item-start", "S1", 0), item("park", "S1", 10), item("item-start", "S2", 12), item("resume", "S1", 40), item("ready", "S1", 50), item("merged", "S1", 60)]);
		expect(s.items.find((i) => i.id === "S1")).toMatchObject({
			build: 50 * MIN,
			ownerWait: 30 * MIN,
			stillParked: false,
		});
		expect(s.peak).toBe(2);
	});

	it("summary: a resume with no item-start is never in flight", () =>
	{
		expect(sum([item("resume", "S7", 0)]).peak).toBe(0);
	});

	it("summary: an interrupted-then-resumed run leaves the stopped span out of every duration", () =>
	{
		const s = sum([item("item-start", "S1", 0), ev("gate-open", 5), ev("interrupted", 10), ev("run-resume", 110), ev("gate-close", 115), item("ready", "S1", 120), item("merged", "S1", 130)]);
		expect(s.items[0]).toMatchObject({
			build: 20 * MIN,
			mergeWait: 10 * MIN,
		});
		expect(s.gate).toBe(10 * MIN);
	});

	it("summary: a barrier is started but never in the non-barrier peak", () =>
	{
		const s = sum([item("item-start", "S1", 0, {
			barrier: true,
		}), item("item-start", "S2", 1)]);
		expect(s.itemsStarted).toBe(2);
		expect(s.peak).toBe(1);
		expect(s.items.find((i) => i.id === "S1")?.barrier).toBe(true);
	});

	it("summary: an item parked to the end waits on the owner until the run's end, listed as still parked", () =>
	{
		const s = sum([item("item-start", "S1", 0), item("park", "S1", 10), item("item-start", "S2", 11), item("ready", "S2", 70), item("merged", "S2", 90)]);
		expect(s.items.find((i) => i.id === "S1")).toMatchObject({
			ownerWait: 80 * MIN,
			stillParked: true,
			build: null,
		});
	});

	it("summary: a run with no pull request has no findings figure and no drain", () =>
	{
		const s = sum([item("item-start", "S1", 0), item("held", "S1", 5)]);
		expect(s.findingsPerPr).toBeNull();
		expect(s.drain).toBeNull();
		expect(s.prs).toEqual([]);
	});

	it("summary: turn-cap hits in event order", () =>
	{
		const s = sum([item("item-start", "S1", 0), item("item-start", "S2", 1), item("turn-cap", "S1", 5), item("turn-cap", "S2", 6), item("turn-cap", "S1", 9)]);
		expect(s.turnCaps).toEqual([{
			id: "S1",
			at: new Date(T0 + 5 * MIN).toISOString(),
		}, {
			id: "S2",
			at: new Date(T0 + 6 * MIN).toISOString(),
		}, {
			id: "S1",
			at: new Date(T0 + 9 * MIN).toISOString(),
		}]);
	});
});

describe("in flight", () =>
{
	it("summary: park ends flight", () =>
	{
		expect(sum([item("item-start", "S1", 0), item("park", "S1", 10), item("item-start", "S2", 11)]).peak).toBe(1);
	});

	it("summary: held ends flight", () =>
	{
		expect(sum([item("item-start", "S1", 0), item("held", "S1", 10), item("item-start", "S2", 11)]).peak).toBe(1);
	});

	it("summary: items that finish after the run stops starting keep their real build and merge wait", () =>
	{
		// Stopping starts logs nothing (run-backlog step 6), so the last items' late finishes are active time.
		const s = sum(countedRun().map((e) => (e.id === "S4" && e.kind !== "item-start" ? {
			...e,
			at: new Date(Date.parse(e.at) + 60 * MIN).toISOString(),
		} : e)));
		expect(s.items.find((i) => i.id === "S4")).toMatchObject({
			build: 69 * MIN,
			mergeWait: 10 * MIN,
		});
	});
});

describe("what counts, and what is clean", () =>
{
	it("uncounted: a leftover's ready and merged never count toward this run", () =>
	{
		// Four items start, two at a time, and all park; S99, a previous run's pull request (step 0), merges.
		const s = sum([item("item-start", "S1", 0), item("item-start", "S2", 1), item("park", "S1", 5), item("park", "S2", 6),
			item("item-start", "S3", 7), item("item-start", "S4", 8), item("park", "S3", 9), item("park", "S4", 10),
			item("ready", "S99", 11), item("merged", "S99", 12)]);
		expect(s.peak).toBe(2);
		expect(s.merged).toBe(0);
		expect(s.drain).toBeNull();
		expect(s.counted).toBe(false);
	});

	it("uncounted: at C=2, an item that overlaps only a parked one", () =>
	{
		const s = sum([item("item-start", "S1", 0), item("park", "S1", 5), ...life("S2", 2, 6, 10, 15), ...life("S3", 3, 16, 20, 25), ...life("S4", 4, 26, 30, 35)]);
		expect(s.peak).toBe(1);
		expect(s.counted).toBe(false);
	});

	it("uncounted: 3 items started", () =>
	{
		const three = [...life("S1", 1, 0, 20, 30), ...life("S2", 2, 5, 25, 35), ...life("S3", 3, 31, 40, 50)].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
		expect(sum(three).counted).toBe(false);
	});

	it("uncounted: a non-barrier peak below C", () =>
	{
		const oneAtATime = [...life("S1", 1, 0, 10, 15), ...life("S2", 2, 16, 20, 25), ...life("S3", 3, 26, 30, 35), ...life("S4", 4, 36, 40, 45)];
		expect(sum(oneAtATime).peak).toBe(1);
		expect(sum(oneAtATime).counted).toBe(false);
	});

	it("uncounted: no pull request merged", () =>
	{
		expect(sum(countedRun().filter((e) => e.kind !== "merged")).counted).toBe(false);
	});

	it("uncounted: an abandoned run", () =>
	{
		const s = sum(countedRun(), {
			abandoned: true,
		});
		expect(s.counted).toBe(false);
		expect(s.clean).toBe(false);
	});

	it("S224 AC 11: a judged-clean counted run is clean", () =>
	{
		const s = sum(countedRun([verdict("clean")]));
		expect(s.counted).toBe(true);
		expect(s.clean).toBe(true);
	});

	it("S224 AC 11: judged not-clean is not clean", () =>
	{
		expect(sum(countedRun([verdict("not-clean")])).clean).toBe(false);
		// The newest verdict stands.
		expect(sum(countedRun([verdict("clean", 57), verdict("not-clean", 58)])).clean).toBe(false);
		expect(sum(countedRun([verdict("not-clean", 57), verdict("clean", 58)])).clean).toBe(true);
	});

	it("S224 AC 11: no verdict is not clean", () =>
	{
		const s = sum(countedRun());
		expect(s.counted).toBe(true);
		expect(s.verdict).toBeNull();
		expect(s.clean).toBe(false);
	});

	it("S224 AC 11: an uncounted run is never clean whatever the verdict", () =>
	{
		const three = [...life("S1", 1, 0, 20, 30), ...life("S2", 2, 5, 25, 35), ...life("S3", 3, 31, 40, 50), verdict("clean")].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
		expect(sum(three)).toMatchObject({
			counted: false,
			clean: false,
		});
		expect(sum(countedRun([verdict("clean")]), {
			abandoned: true,
		}).clean).toBe(false);
	});

	it("S224 AC 11: high pre-PR findings with a clean verdict and no tripwire is clean", () =>
	{
		// Twelve findings on one pull request, a conflict, a duplicate and a 3-hour drain: evidence for the judge, no longer conditions.
		const slow = countedRun([verdict("clean", 260), item("conflict", "S2", 34, {
			path: "docs/v3/backlog/frame/01 Current baseline.md",
		}), item("duplicate", "S3", 44)]).map((e) => (e.kind === "merged" && e.id === "S4" ? item("merged", "S4", 20 + 180) : e));
		const s = sum(slow, {
			findings: {
				1: 12,
			},
		});
		expect(s).toMatchObject({
			findingsPerPr: 3,
			conflicts: 1,
			duplicates: 1,
			drain: 180 * MIN,
			clean: true,
		});
	});

	it("S224 AC 10: a red stage, a revert or an escape turns a judged-clean run not clean", () =>
	{
		for (const kind of ["red-stage", "revert", "escape"])
		{
			const s = sum(countedRun([verdict("clean"), ev("tripwire", 58, {
				tripwire: kind as "red-stage",
				ref: "#812",
			})]));
			expect(s.tripwires, kind).toEqual([{
				kind,
				ref: "#812",
			}]);
			expect(s.clean, kind).toBe(false);
		}
		// One naming this run itself is this run's.
		expect(sum(countedRun([verdict("clean"), ev("tripwire", 58, {
			tripwire: "escape",
			ref: "#9",
			run: "R20261121T000000Z",
		})])).clean).toBe(false);
	});

	it("S224 AC 10: an escape logged during a later run turns the earlier run's record not clean", () =>
	{
		// The later run logs it with --run; it doesn't touch the later run's own clean, and its entry records it.
		const later = sum(countedRun([verdict("clean"), ev("tripwire", 58, {
			tripwire: "escape",
			ref: "#700",
			run: "R20261120T000000Z",
		})]));
		expect(later.clean).toBe(true);
		expect(later.lateTripwires).toEqual([{
			kind: "escape",
			ref: "#700",
			run: "R20261120T000000Z",
		}]);
		const text = renderRunEntry(later, {
			date: "2026-11-21",
			stamp: "20261121T000000Z",
			head: "x",
		});
		expect(text).toContain("| Tripwires for earlier runs | escape #700 (for R20261120T000000Z) |");
		// Read back as ledger.ts does: the earlier run's entry said clean, its record now isn't.
		const earlier: LedgerEntry = {
			kind: "run",
			run: "R20261120T000000Z",
			runC: 2,
			counted: true,
			clean: true,
			heading: "x",
		} as LedgerEntry;
		const laterEntry = {
			kind: "run",
			run: "R20261121T000000Z",
			runC: 2,
			counted: true,
			clean: true,
			lateTripwireRuns: ["R20261120T000000Z"],
			heading: "y",
		} as LedgerEntry;
		expect(runRecordOf(earlier, [earlier, laterEntry]).clean).toBe(false);
		expect(runRecordOf(earlier).clean).toBe(true);
		expect(runRecordOf(laterEntry, [earlier, laterEntry]).clean).toBe(true);
		// So two clean runs at 2 no longer raise C to 3.
		expect(concurrencyFromRuns([laterEntry, earlier].map((e) => runRecordOf(e, [earlier, laterEntry])))).toBe(2);
	});

	it("S224 AC 10: rendered entries read back through ledger.ts mark the earlier run's record not clean", () =>
	{
		// renderRunEntry -> parseFragment -> runRecordOf, as `audit.sh run` writes and runs.ts concurrency reads them.
		const entryOf = (events: RunEvent[], id: string, stamp: string) => parseFragment(renderRunEntry({
			...sum(countedRun(events)),
			id,
		}, {
			date: "2026-11-21",
			stamp,
			head: "x",
		}), `2026-11-21/${stamp}-${id}-run.md`);
		const earlier = entryOf([verdict("clean")], "R20261120T000000Z", "20261120T010000Z");
		// A hand-written journal's ref with a pipe and a line break still renders one row the parse reads.
		const later = entryOf([verdict("clean"), ev("tripwire", 58, {
			tripwire: "escape",
			ref: "#700 | see\nthe issue",
			run: "R20261120T000000Z",
		})], "R20261121T000000Z", "20261121T010000Z");
		expect(earlier.clean).toBe(true);
		expect(later.lateTripwireRuns).toEqual(["R20261120T000000Z"]);
		expect(runRecordOf(earlier, [earlier, later]).clean).toBe(false);
		expect(concurrencyFromRuns([later, earlier].map((e) => runRecordOf(e, [earlier, later])))).toBe(2);
	});

	it("S224 AC 11: the run entry records the verdict, its reason and the evidence", () =>
	{
		const s = sum(countedRun([verdict("not-clean", 59, "S2 and S3 | both waited\non one file"), item("claim-refused", "S3", 6), item("park", "S9", 52), item("held", "S9", 53),
			ev("tripwire", 58, {
				tripwire: "red-stage",
				ref: "run 123",
			})]));
		const text = renderRunEntry(s, {
			date: "2026-11-21",
			stamp: "20261121T000000Z",
			head: "x",
		});
		for (const row of ["| Judge's verdict | not-clean |", "| Judge's reason | S2 and S3 \\| both waited on one file |", "| Claims refused | 1 |", "| Parked | S9 |",
			"| Set aside | S9 |", "| Tripwires | red-stage run 123 |", "| Tripwires for earlier runs | none |", "| Record conflicts | 0 |", "| Clean | no |"])
		{
			expect(text, row).toContain(row);
		}
		expect(renderRunEntry(sum(countedRun()), {
			date: "d",
			stamp: "s",
			head: "h",
		})).toContain("| Judge's verdict | none |");
	});

	it("S224 AC 9: runEvidence pins the judge's input for a fixed journal", () =>
	{
		const events = countedRun([item("findings", "S1", 15, {
			count: 2,
		}), item("findings", "S2", 22, {
			count: 0,
		}), item("findings", "S3", 41, {
			count: 1,
		}), item("claim-refused", "S3", 6), item("conflict", "S2", 34, {
			path: "x.md",
		}), item("turn-cap", "S4", 50), item("park", "S4", 51), item("resume", "S4", 52), item("held", "S9", 53), ev("tripwire", 58, {
			tripwire: "revert",
			ref: "#3",
		}), item("pr-open", "S90", 56, {
			pr: 90,
		})]);
		const j = journal(events);
		expect(runEvidence(j, prePrFindingsByPr(j))).toEqual({
			run: "R20261121T000000Z",
			c: 2,
			peak: 2,
			itemsStarted: 4,
			merged: 4,
			conflicts: 1,
			claimsRefused: 1,
			duplicates: 0,
			turnCaps: [{
				id: "S4",
				at: new Date(T0 + 50 * MIN).toISOString(),
			}],
			parks: ["S4"],
			setAside: ["S9"],
			drainMinutes: 35,
			findingsByPr: {
				1: 2,
				2: 0,
				3: 1,
				4: "unknown",
			},
			findingsPerPr: null,
			unknownFindingsPrs: 1,
			carriedOverPrs: 1,
			tripwires: [{
				kind: "revert",
				ref: "#3",
			}],
		});
	});
});

describe("reviewState: the review tracker and its ceiling inside a run (run-backlog step 2)", () =>
{
	const score = (m: number, review: "backlog" | "parity", value: number, threshold: number, id?: string) => ev("review-score", m, {
		review,
		score: value,
		threshold,
		due: value >= threshold,
		reason: `focus at ${m}`,
		...(id ? {
			id,
		} : {}),
	});
	const merges = (n: number, from: number, prefix = "S") => Array.from({
		length: n,
	}, (_, k) => item("merged", `${prefix}${100 + k}`, from + k));

	it("not due with nothing scored, nothing merged and nothing changed", () =>
	{
		const s = reviewState(journal([]), "backlog", []);
		expect(s.due).toBe(false);
		expect(s.latest).toBeUndefined();
		expect(s.ceiling).toEqual([]);
	});

	it("the newest score for that review decides: due once it crosses its threshold, not due once a later score falls back", () =>
	{
		expect(reviewState(journal([score(1, "backlog", 8, 7, "S1")]), "backlog", []).due).toBe(true);
		expect(reviewState(journal([score(1, "backlog", 8, 7), score(2, "backlog", 3, 7)]), "backlog", []).due).toBe(false);
		// The other review's score is not this one's.
		expect(reviewState(journal([score(1, "parity", 9, 5)]), "backlog", []).due).toBe(false);
		expect(reviewState(journal([score(1, "parity", 9, 5)]), "parity", []).latest?.score).toBe(9);
	});

	it("a review-start clears the scores and merges before it, for that review only", () =>
	{
		const events = [score(1, "backlog", 9, 5), score(1, "parity", 9, 5), ...merges(REVIEW_CEILING_ITEMS, 2), ev("review-start", 20, {
			review: "backlog",
		})];
		const backlog = reviewState(journal(events), "backlog", []);
		expect(backlog.due).toBe(false);
		expect(backlog.merged).toEqual([]);
		const parity = reviewState(journal(events), "parity", []);
		expect(parity.due).toBe(true);
		expect(parity.ceiling[0]).toContain(`${REVIEW_CEILING_ITEMS} stories merged`);
	});

	it(`the ceiling forces the review at ${REVIEW_CEILING_ITEMS} merged items whatever the score, one short is not due; bugs never count`, () =>
	{
		expect(reviewState(journal([...merges(REVIEW_CEILING_ITEMS - 1, 1), score(30, "backlog", 0, 9)]), "backlog", []).due).toBe(false);
		expect(reviewState(journal([...merges(REVIEW_CEILING_ITEMS, 1), score(30, "backlog", 0, 9)]), "backlog", []).due).toBe(true);
		expect(reviewState(journal([...merges(REVIEW_CEILING_ITEMS - 1, 1), ...merges(5, 20, "B")]), "backlog", []).due).toBe(false);
		// Only stories count (owner, 2026-11-24: "Keep bugs out (Recommended)"); a fix item is tooling, which the rule ceiling covers.
		expect(reviewState(journal([...merges(REVIEW_CEILING_ITEMS - 1, 1), ...merges(3, 20, "F")]), "backlog", []).due).toBe(false);
		// One item merged twice (a follow-up) is one item.
		expect(reviewState(journal([...merges(REVIEW_CEILING_ITEMS - 1, 1), item("merged", "S100", 30)]), "backlog", []).merged).toHaveLength(REVIEW_CEILING_ITEMS - 1);
	});

	it("any rule, ADR or gate change the caller passes forces it, whatever the score", () =>
	{
		const s = reviewState(journal([score(1, "backlog", 1, 9)]), "backlog", ["CLAUDE.md"]);
		expect(s.due).toBe(true);
		expect(s.ceiling).toEqual(["CLAUDE.md changed"]);
	});

	it("formatReviewState says due or not, the newest score with its reason, and the ceiling's state", () =>
	{
		const text = formatReviewState("R1", reviewState(journal([item("merged", "S5", 1), score(2, "backlog", 4, 7, "S5")]), "backlog", ["docs/v3/LOOP.md"]));
		expect(text).toContain("inside run R1, the backlog review is due");
		expect(text).toContain("newest score is 4/10 against its threshold 7, after S5");
		expect(text).toContain("focus at 2");
		expect(text).toContain(`1 of ${REVIEW_CEILING_ITEMS} stories merged since it last ran in this run (S5)`);
		expect(text).toContain("ceiling reached: docs/v3/LOOP.md changed");
		expect(formatReviewState("R1", reviewState(journal([]), "parity", []))).toContain("doc parity review is not due");
	});
});

describe("reviewBase and endReviewProblems: the ceiling's baseline and the end-of-run reviews", () =>
{
	const entry = (review: "backlog" | "parity", stamp: string, kind: LedgerEntry["kind"] = "review"): LedgerEntry => ({
		file: `audit/2026-11-21/${stamp}-${review}-${kind === "review" ? "review" : "skip"}.md`,
		date: "2026-11-21",
		kind,
		review,
	} as LedgerEntry);
	const start = (m: number, review: "backlog" | "parity", base?: string) => ev("review-start", m, {
		review,
		...(base ? {
			base,
		} : {}),
	});
	// Minute 60 is 01:00Z: stamps 20261121T010000Z.
	const merged = (id: string, m: number) => item("merged", id, m);

	it("reviewBase: nothing before the first start (or a start with no base); else the newest start's base, logged once a verdict is stamped after it", () =>
	{
		expect(reviewBase(journal([]), "backlog", [])).toBeUndefined();
		expect(reviewBase(journal([start(10, "backlog")]), "backlog", [])).toBeUndefined();
		const j = journal([start(10, "backlog", "aaa1111"), start(60, "backlog", "bbb2222"), start(70, "parity", "ccc3333")]);
		expect(reviewBase(j, "backlog", [])).toEqual({
			base: "bbb2222",
			logged: false,
		});
		// A verdict stamped before the start, a skip after it, or the other review's verdict: not logged.
		expect(reviewBase(j, "backlog", [entry("backlog", "20261121T005900Z"), entry("backlog", "20261121T020000Z", "skip"), entry("parity", "20261121T020000Z")])!.logged).toBe(false);
		expect(reviewBase(j, "backlog", [entry("backlog", "20261121T020000Z")])!.logged).toBe(true);
	});

	it("endReviewProblems: nothing to ask when no story merged (bugs only), else both reviews must start after the last story merge and log a verdict", () =>
	{
		expect(endReviewProblems(journal([merged("B5", 10)]), [])).toEqual([]);
		const j = journal([merged("S5", 10), merged("B6", 50), start(20, "backlog", "aaa1111"), start(20, "parity", "aaa1111")]);
		expect(endReviewProblems(j, [entry("backlog", "20261121T003000Z"), entry("parity", "20261121T003000Z")])).toEqual([]);
	});

	it("endReviewProblems: a review started before the last story merged doesn't count", () =>
	{
		const j = journal([start(5, "backlog", "aaa1111"), start(20, "parity", "aaa1111"), merged("S5", 10)]);
		const problems = endReviewProblems(j, [entry("backlog", "20261121T003000Z"), entry("parity", "20261121T003000Z")]);
		expect(problems).toHaveLength(1);
		expect(problems[0]).toContain("end-of-run backlog review has not started since S5 merged");
	});

	it("endReviewProblems: a skip entry, or a verdict stamped before the start, is no verdict", () =>
	{
		const j = journal([merged("S5", 10), start(20, "backlog", "aaa1111"), start(20, "parity", "aaa1111")]);
		const problems = endReviewProblems(j, [entry("backlog", "20261121T003000Z", "skip"), entry("parity", "20261121T001500Z")]);
		expect(problems).toHaveLength(2);
		expect(problems.join("\n")).toContain("backlog review started");
		expect(problems.join("\n")).toContain("doc parity review started");
	});
});

/** A `plan` event `m` minutes into the run, naming `items`. */
const plan = (m: number, ...items: string[]) => ev("plan", m, {
	items,
});
/** runProgress on a journal of `events`, its lists and figures only. */
const progress = (events: RunEvent[]) => runProgress(journal(events));

describe("runProgress (S221 AC 1): how far a run has got through its plan", () =>
{
	it("S221 AC 1: an empty run has nothing planned, finished or next, and is at 0%", () =>
	{
		expect(progress([])).toEqual({
			planned: [],
			finished: [],
			inFlight: [],
			parked: [],
			setAside: [],
			next: [],
			total: 0,
			percent: 0,
			started: [],
			n: 10,
			mode: "count",
			limits: [{
				kind: "started",
				reached: false,
				text: "started 0 of 10",
			}],
		});
	});

	it("S221 AC 1: a run part-way through splits its plan into done, in flight and next, in planned order", () =>
	{
		const p = progress([plan(0, "S1", "S2", "S3", "S4"), item("item-start", "S2", 1), item("item-start", "S1", 2), item("pr-open", "S1", 3, {
			pr: 7,
		}), item("ready", "S1", 4), item("merged", "S1", 5), item("needs-lead", "S2", 6)]);
		expect(p).toMatchObject({
			planned: ["S1", "S2", "S3", "S4"],
			finished: ["S1"],
			inFlight: ["S2"],
			parked: [],
			next: ["S3", "S4"],
			total: 4,
			percent: 25,
		});
	});

	it("S221 AC 1: a park then resume moves the item back to in flight, and a parked item stays in the total", () =>
	{
		const parked = [plan(0, "S1", "S2"), item("item-start", "S1", 1), item("park", "S1", 2), item("item-start", "S2", 3), item("merged", "S2", 4)];
		expect(progress(parked)).toMatchObject({
			finished: ["S2"],
			inFlight: [],
			parked: ["S1"],
			total: 2,
			percent: 50,
		});
		expect(progress([...parked, item("resume", "S1", 5)])).toMatchObject({
			inFlight: ["S1"],
			parked: [],
			total: 2,
			percent: 50,
		});
	});

	// A parked design match is reviewed, its findings logged and its checkpoint's pull request opened after the park
	// (run-backlog step 4), so later item events must not move it back to in flight.
	it.each([
		["findings", [item("findings", "S1", 3, {
			count: 2,
		})]],
		["pr-open then ready", [item("pr-open", "S1", 3, {
			pr: 7,
		}), item("ready", "S1", 4)]],
		["needs-lead", [item("needs-lead", "S1", 3)]],
		["conflict", [item("conflict", "S1", 3, {
			path: "changelog.d/S1.md",
		})]],
		["turn-cap", [item("turn-cap", "S1", 3)]],
	])("S221 AC 1: a parked item stays parked through a later %s", (_, later) =>
	{
		expect(progress([plan(0, "S1", "S2"), item("item-start", "S1", 1), item("park", "S1", 2), ...later])).toMatchObject({
			inFlight: [],
			parked: ["S1"],
			next: ["S2"],
			total: 2,
			percent: 0,
		});
	});

	it("S221 AC 1: the live journal's parked items (S104, S151: park, findings, findings, pr-open) stay parked", () =>
	{
		// Each item's events in the order the live run's journal (.run/run.json, 2026-11-27) logged them, where `runs.ts progress` printed "now: S104, S151, S221".
		const events = [plan(0, "S104", "S151", "S221"), item("item-start", "S104", 1), item("claim", "S104", 2), item("item-start", "S151", 3),
			item("claim", "S151", 4), item("claim", "S151", 5), item("claim", "S151", 6), item("park", "S104", 7), item("park", "S151", 8),
			item("item-start", "S221", 9), item("claim", "S221", 10), item("findings", "S104", 11, {
				count: 3,
			}), item("findings", "S151", 12, {
				count: 2,
			}), item("findings", "S104", 13, {
				count: 0,
			}), item("findings", "S151", 14, {
				count: 0,
			}), item("pr-open", "S104", 15, {
				pr: 650,
			}), item("pr-open", "S151", 16, {
				pr: 651,
			}), item("findings", "S221", 17, {
				count: 2,
			})];
		const p = progress(events);
		expect(p).toMatchObject({
			inFlight: ["S221"],
			parked: ["S104", "S151"],
			total: 3,
			percent: 0,
		});
		const bar = renderProgress("R1", p);
		expect(bar).toContain("🔨 now: S221\n");
		expect(bar).toContain("⏸ parked: S104, S151\n");
	});

	it("S221 AC 1: a park ends on resume, item-start, merged or held, whatever came between", () =>
	{
		const parked = [plan(0, "S1"), item("item-start", "S1", 1), item("park", "S1", 2), item("findings", "S1", 3, {
			count: 1,
		})];
		expect(progress([...parked, item("resume", "S1", 4)])).toMatchObject({
			inFlight: ["S1"],
			parked: [],
		});
		expect(progress([...parked, item("item-start", "S1", 4)])).toMatchObject({
			inFlight: ["S1"],
			parked: [],
		});
		expect(progress([...parked, item("merged", "S1", 4)])).toMatchObject({
			finished: ["S1"],
			parked: [],
			percent: 100,
		});
		expect(progress([...parked, item("held", "S1", 4)])).toMatchObject({
			setAside: ["S1"],
			parked: [],
			total: 0,
		});
	});

	it("S221 AC 1: a held item is set aside and leaves the total, so the run reaches 100% once the rest merge", () =>
	{
		const p = progress([plan(0, "S1", "B9", "S2"), item("item-start", "B9", 1), item("held", "B9", 2), item("item-start", "S1", 3), item("merged", "S1", 4),
			item("item-start", "S2", 5), item("merged", "S2", 6)]);
		expect(p).toMatchObject({
			planned: ["S1", "B9", "S2"],
			finished: ["S1", "S2"],
			setAside: ["B9"],
			inFlight: [],
			total: 2,
			percent: 100,
		});
	});

	it("S221 AC 1: a turn-cap as the newest event is in flight, and a park logged after it parks the item", () =>
	{
		const capped = [plan(0, "S1", "S2"), item("item-start", "S1", 1), item("turn-cap", "S1", 2)];
		expect(progress(capped)).toMatchObject({
			inFlight: ["S1"],
			next: ["S2"],
		});
		expect(progress([...capped, item("park", "S1", 3)])).toMatchObject({
			inFlight: [],
			parked: ["S1"],
		});
	});

	it("S221 AC 1: a merged for an unplanned ID counts once in both planned and finished, so finished never exceeds planned", () =>
	{
		const p = progress([plan(0, "S1"), item("pr-open", "S9", 1, {
			pr: 9,
		}), item("ready", "S9", 2), item("merged", "S9", 3), item("merged", "S9", 4)]);
		expect(p).toMatchObject({
			planned: ["S1", "S9"],
			finished: ["S9"],
			next: ["S1"],
			total: 2,
			percent: 50,
		});
		expect(progress([item("merged", "S9", 1)])).toMatchObject({
			planned: ["S9"],
			finished: ["S9"],
			total: 1,
			percent: 100,
		});
	});

	it("S221 AC 1: an item added mid-run by a second plan event joins the total and the next list after the first plan's items", () =>
	{
		const p = progress([plan(0, "S1", "S2"), item("item-start", "S1", 1), item("merged", "S1", 2), plan(3, "B5", "S2"), item("item-start", "S2", 4)]);
		expect(p).toMatchObject({
			planned: ["S1", "S2", "B5"],
			finished: ["S1"],
			inFlight: ["S2"],
			next: ["B5"],
			total: 3,
			percent: 33,
		});
	});

	it("S221 AC 1: a review-score and a claim after an item's merged leave it finished (only item events set its state)", () =>
	{
		const p = progress([plan(0, "S1", "S2"), item("item-start", "S1", 1), item("resume", "S1", 2), item("claim", "S1", 3), item("merged", "S1", 4),
			item("review-score", "S1", 5, {
				review: "backlog",
				score: 3,
				threshold: 7,
				due: false,
				reason: "x",
			}), item("review-score", "S1", 6, {
				review: "parity",
				score: 1,
				threshold: 7,
				due: false,
				reason: "x",
			}), item("claim", "S1", 7), item("claim-refused", "S1", 8), item("review-start", "S1", 9, {
				review: "backlog",
				base: "abc1234",
			})]);
		expect(p).toMatchObject({
			planned: ["S1", "S2"],
			finished: ["S1"],
			inFlight: [],
			next: ["S2"],
			percent: 50,
		});
		// A claim alone names no planned item and starts nothing.
		expect(progress([plan(0, "S2"), item("claim", "S3", 1)])).toMatchObject({
			planned: ["S2"],
			next: ["S2"],
		});
	});

	it("S221 AC 1: a finished run, every planned item merged, is at 100% with nothing next", () =>
	{
		const p = progress([plan(0, "S1", "S2", "S3"), ...life("S1", 1, 1, 2, 3), ...life("S2", 2, 4, 5, 6), ...life("S3", 3, 7, 8, 9)]);
		expect(p).toMatchObject({
			finished: ["S1", "S2", "S3"],
			inFlight: [],
			next: [],
			total: 3,
			percent: 100,
		});
	});
});

describe("renderProgress and runs.ts progress (S221 AC 2): one bar for the terminal and the app", () =>
{
	const CLI = join(dirname(fileURLToPath(import.meta.url)), "runs.ts");
	const fixed = [plan(0, "S1", "S2", "S3", "S4", "B9", "S5", "S6"), item("item-start", "S1", 1), item("merged", "S1", 2), item("review-score", "S1", 3, {
		review: "backlog",
		score: 2,
		threshold: 7,
		due: false,
		reason: "x",
	}), item("item-start", "S2", 4), item("merged", "S2", 5), item("item-start", "S3", 6), item("item-start", "S4", 7), item("park", "S4", 8),
	item("item-start", "B9", 9), item("held", "B9", 10)];

	it("S221 AC 2: runs.ts progress prints the exact bar for a fixed journal, with no ANSI codes", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s221-progress-"));
		try
		{
			const path = join(dir, "run.json");
			writeFileSync(path, JSON.stringify(journal(fixed)));
			const r = spawnSync(process.execPath, [CLI, "progress", "--journal", path], {
				encoding: "utf8",
			});
			expect(r.status).toBe(0);
			// 7 planned less B9 set aside = 6; S1 and S2 merged: 2 / 6 is 33%, 6 of 20 cells.
			expect(r.stdout).toBe([
				"▶ run R20261121T000000Z (count)",
				"██████░░░░░░░░░░░░░░  2 / 6 merged  33%",
				"started 5 of 10",
				"✅ done: S1, S2",
				"🔨 now: S3",
				"⏸ parked: S4",
				"➖ set aside: B9",
				"⏳ next: S5, S6",
				"─".repeat(40),
				"",
			].join("\n"));
			expect(r.stdout).not.toContain("\x1b");
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S221 AC 2: a line for done, in flight, parked or set aside appears only when it has items; next says none when nothing is left", () =>
	{
		expect(renderProgress("R1", progress([plan(0, "S1", "S2")]))).toBe(["▶ run R1 (count)", `${"░".repeat(20)}  0 / 2 merged  0%`, "started 0 of 10", "⏳ next: S1, S2", "─".repeat(40), ""].join("\n"));
		expect(renderProgress("R1", progress([item("merged", "S1", 1)]))).toBe(["▶ run R1 (count)", `${"█".repeat(20)}  1 / 1 merged  100%`, "started 0 of 10", "✅ done: S1", "⏳ next: none", "─".repeat(40), ""].join("\n"));
		expect(renderProgress("R1", progress([]))).toBe(["▶ run R1 (count)", `${"░".repeat(20)}  0 / 0 merged  0%`, "started 0 of 10", "⏳ next: none", "─".repeat(40), ""].join("\n"));
	});

	it("S221 AC 2: 2 of 3 merged rounds down to 66% and fills 13 of the 20 cells", () =>
	{
		const p = progress([plan(0, "S1", "S2", "S3"), item("merged", "S1", 1), item("merged", "S2", 2)]);
		expect(p.percent).toBe(66);
		expect(renderProgress("R1", p).split("\n")[1]).toBe(`${"█".repeat(13)}${"░".repeat(7)}  2 / 3 merged  66%`);
	});

	it("S308 AC 1: runs.ts progress prints started X of N", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s308-progress-"));
		try
		{
			const path = join(dir, "run.json");
			// S1 started twice (a park, then a fresh item-start) counts once; S9, carried over from an earlier run, has no
			// item-start here and doesn't count.
			writeFileSync(path, JSON.stringify({
				...journal([plan(0, "S1", "S2", "S3"), item("item-start", "S1", 1), item("park", "S1", 2), item("item-start", "S1", 3), item("item-start", "S2", 4),
					item("resume", "S9", 5), item("merged", "S9", 6)]),
				n: 3,
			}));
			const r = spawnSync(process.execPath, [CLI, "progress", "--journal", path], {
				encoding: "utf8",
			});
			expect(r.status, r.stderr).toBe(0);
			expect(r.stdout.split("\n")).toContain("started 2 of 3");
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S313 AC 4: runs.ts progress prints the mode, target and each limit with how much of it is used", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s313-progress-"));
		try
		{
			const path = join(dir, "run.json");
			writeFileSync(path, JSON.stringify({
				id: "R20261204T180000Z",
				mode: "chain",
				target: "S264",
				c: 2,
				startedAt: "2026-12-04T18:00:00.000Z",
				limits: {
					started: 6,
					resolved: 4,
					forMs: 7_200_000,
					forRaw: "2h",
					until: "2026-12-04T21:00:00.000Z",
					usagePct: 90,
				},
				events: [
					{
						kind: "plan",
						items: ["S1", "S2", "S264"],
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
						at: "2026-12-04T18:30:00.000Z",
					},
					{
						kind: "item-start",
						id: "S2",
						at: "2026-12-04T18:31:00.000Z",
					},
				],
			}));
			const r = spawnSync(process.execPath, [CLI, "progress", "--journal", path, "--now", "2026-12-04T18:45:00.000Z", "--usage", "62%"], {
				encoding: "utf8",
			});
			expect(r.status, r.stderr).toBe(0);
			const lines = r.stdout.split("\n");
			expect(lines[0]).toBe("▶ run R20261204T180000Z (chain → S264)");
			expect(lines).toContain("started 2 of 6");
			expect(lines).toContain("resolved 1 of 4");
			expect(lines).toContain("elapsed 45m of 2h");
			expect(lines).toContain("until 2026-12-04T21:00:00.000Z (2h15m left)");
			expect(lines).toContain("usage 62% of 90%");

			// Target run with no limits prints mode, target, and started count.
			const noLim = join(dir, "nolim.json");
			writeFileSync(noLim, JSON.stringify({
				id: "R20261204T180000Z",
				mode: "through",
				target: "B962",
				c: 2,
				startedAt: "2026-12-04T18:00:00.000Z",
				events: [{
					kind: "item-start",
					id: "S1",
					at: "2026-12-04T18:01:00.000Z",
				}],
			}));
			const r2 = spawnSync(process.execPath, [CLI, "progress", "--journal", noLim], {
				encoding: "utf8",
			});
			expect(r2.status, r2.stderr).toBe(0);
			expect(r2.stdout.split("\n")).toContain("▶ run R20261204T180000Z (through → B962)");
			expect(r2.stdout.split("\n")).toContain("started 1");
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("runProgress and limitStatuses agree when a non-shadow item event follows merged", () =>
	{
		const p = runProgress({
			id: "R20261204T180000Z",
			mode: "chain",
			target: "S1",
			c: 2,
			startedAt: "2026-12-04T18:00:00.000Z",
			limits: {
				resolved: 1,
			},
			events: [
				plan(0, "S1"),
				item("item-start", "S1", 1),
				item("merged", "S1", 2),
				{
					kind: "pr-open",
					id: "S1",
					pr: 2,
					at: "2026-12-04T18:03:00.000Z",
				},
			],
		}, {
			now: "2026-12-04T18:04:00.000Z",
		});
		expect(p.finished).toEqual([]);
		expect(p.inFlight).toEqual(["S1"]);
		expect(p.limits.find((l) => l.kind === "resolved")).toMatchObject({
			reached: false,
			text: "resolved 0 of 1",
		});
	});

	it("S221 AC 2: runs.ts progress with no readable journal exits 2", () =>
	{
		const r = spawnSync(process.execPath, [CLI, "progress", "--journal", join(tmpdir(), "s221-no-such-journal.json")], {
			encoding: "utf8",
		});
		expect(r.status).toBe(2);
	});
});

describe("concurrencyFromRuns (newest first)", () =>
{
	const run = (c: number, clean: boolean, counted = true): RunRecord => ({
		c,
		counted,
		clean,
		findingsPerPr: 0,
	});
	it("concurrency: no entries", () => expect(concurrencyFromRuns([])).toBe(2));
	it("concurrency: one clean at 2", () => expect(concurrencyFromRuns([run(2, true)])).toBe(2));
	it("concurrency: two clean at 2", () => expect(concurrencyFromRuns([run(2, true), run(2, true)])).toBe(3));
	it("concurrency: clean then unclean at 2", () => expect(concurrencyFromRuns([run(2, false), run(2, true)])).toBe(2));
	it("concurrency: two clean at 2 with an uncounted run between", () => expect(concurrencyFromRuns([run(2, true), run(3, false, false), run(2, true)])).toBe(3));
	it("concurrency: clean at 3", () => expect(concurrencyFromRuns([run(3, true), run(2, true), run(2, true)])).toBe(3));
	it("concurrency: unclean at 3", () => expect(concurrencyFromRuns([run(3, false), run(2, true), run(2, true)])).toBe(2));
	it("concurrency: unclean at 3 then one clean at 2", () => expect(concurrencyFromRuns([run(2, true), run(3, false), run(2, true)])).toBe(2));
	it("concurrency: unclean at 3 then two clean at 2", () => expect(concurrencyFromRuns([run(2, true), run(2, true), run(3, false)])).toBe(3));
});

describe("unlistedTurnCaps", () =>
{
	const hit = (id: string, at: string) => ({
		id,
		at,
	});
	const review = (hits: { id: string;
		at: string }[], kind: LedgerEntry["kind"] = "review"): LedgerEntry => ({
		line: 1,
		date: "2026-11-21",
		kind,
		review: "backlog",
		turnCaps: hits,
		heading: "",
	});

	it("drops listed hits, merges repeats, groups by item", () =>
	{
		const due = unlistedTurnCaps([hit("S1", "a"), hit("S1", "a"), hit("S2", "b"), hit("S1", "c")], [review([hit("S2", "b")])]);
		expect([...due]).toEqual([["S1", ["a", "c"]]]);
	});

	it("ignores a hit on a bug: a bug's turn cap is never drift", () =>
	{
		expect([...unlistedTurnCaps([hit("B300", "a"), hit("S1", "b")], [])]).toEqual([["S1", ["b"]]]);
	});

	it("never clears a hit through a skip or answers entry", () =>
	{
		expect([...unlistedTurnCaps([hit("S1", "a")], [review([hit("S1", "a")], "skip"), review([hit("S1", "a")], "answers")])]).toEqual([["S1", ["a"]]]);
	});
});

describe("runs.ts concurrency (the CLI)", () =>
{
	const CLI = join(dirname(fileURLToPath(import.meta.url)), "runs.ts");
	/**
	 * A ledger holding one run entry per `[run ID, stamp, C, clean, earlier run]`, written as `audit.sh run` writes them;
	 * an earlier run ID there is an escape the entry records for that run (S224 AC 10).
	 */
	const concurrency = (runs: [string, string, number, boolean, string?][], ended: string[] = []) =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s158-runs-"));
		try
		{
			mkdirSync(join(dir, ".run", "ended"), {
				recursive: true,
			});
			for (const id of ended)
			{
				writeFileSync(join(dir, ".run", "ended", `${id}.json`), JSON.stringify(journal([])));
			}
			writeFileSync(join(dir, "AUDIT.md"), "# Ledger\n\n<!-- entries below; newest last; appended by scripts/audit.sh -->\n");
			for (const [id, stamp, c, clean, lateFor] of runs)
			{
				const date = `${stamp.slice(0, 4)}-${stamp.slice(4, 6)}-${stamp.slice(6, 8)}`;
				mkdirSync(join(dir, "audit", date), {
					recursive: true,
				});
				const s = {
					...sum(countedRun(), {
						c,
					}),
					id,
					counted: true,
					clean,
					lateTripwires: lateFor ? [{
						kind: "escape" as const,
						ref: "#700",
						run: lateFor,
					}] : [],
				};
				writeFileSync(join(dir, "audit", date, `${stamp}-${id}-run.md`), renderRunEntry(s, {
					date,
					stamp,
					head: "x",
				}));
			}
			const r = spawnSync(process.execPath, [CLI, "concurrency", "--audit", join(dir, "AUDIT.md"), "--run-dir", join(dir, ".run")], {
				encoding: "utf8",
			});
			expect(r.status, r.stderr).toBe(0);
			return `${r.stdout.trim()}${r.stderr ? ` | ${r.stderr.trim()}` : ""}`;
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	};

	it("concurrency CLI reads the run entries newest first", () =>
	{
		expect(concurrency([["R20261101T000000Z", "20261101T010000Z", 2, true], ["R20261102T000000Z", "20261102T010000Z", 2, true], ["R20261103T000000Z", "20261103T010000Z", 3, false]])).toBe("2");
		expect(concurrency([["R20261101T000000Z", "20261101T010000Z", 3, false], ["R20261102T000000Z", "20261102T010000Z", 2, true], ["R20261103T000000Z", "20261103T010000Z", 2, true]])).toBe("3");
	});

	it("S224 AC 10: concurrency CLI stays at 2 when a later entry records a tripwire for an earlier clean run", () =>
	{
		expect(concurrency([["R20261101T000000Z", "20261101T010000Z", 2, true], ["R20261102T000000Z", "20261102T010000Z", 2, true]])).toBe("3");
		expect(concurrency([["R20261101T000000Z", "20261101T010000Z", 2, true], ["R20261102T000000Z", "20261102T010000Z", 2, true, "R20261101T000000Z"]])).toBe("2");
	});

	it("concurrency CLI prints 2 while an ended run has no entry in the tree, naming it", () =>
	{
		const twoClean: [string, string, number, boolean][] = [["R20261101T000000Z", "20261101T010000Z", 2, true], ["R20261102T000000Z", "20261102T010000Z", 2, true]];
		expect(concurrency(twoClean, ["R20261101T000000Z", "R20261102T000000Z"])).toBe("3");
		const out = concurrency(twoClean, ["R20261101T000000Z", "R20261102T000000Z", "R20261103T000000Z"]);
		expect(out.startsWith("2 | ")).toBe(true);
		expect(out).toContain("R20261103T000000Z");
	});

	it("concurrency CLI orders runs by when they started, so a run re-recorded later is still the oldest", () =>
	{
		// R…01's entry was re-recorded from its ended journal (audit.sh run --journal) after the two newer runs.
		expect(concurrency([["R20261102T000000Z", "20261102T010000Z", 2, true], ["R20261103T000000Z", "20261103T010000Z", 2, true], ["R20261101T000000Z", "20261104T010000Z", 3, false]])).toBe("3");
	});

	it("concurrency CLI reads a run recorded twice once, its newest entry standing", () =>
	{
		expect(concurrency([["R20261101T000000Z", "20261101T010000Z", 2, true], ["R20261102T000000Z", "20261102T010000Z", 2, false], ["R20261102T000000Z", "20261102T020000Z", 2, true]])).toBe("3");
	});
});

/** A `stage` CI run in GitHub's REST shape (S281): on `stage`, a push, green, created `minute` minutes into the run, unless `extra` says otherwise. */
const ciRun = (id: number, minute: number, extra: Partial<RestWorkflowRun> = {}): RestWorkflowRun => ({
	id,
	html_url: `https://github.com/acme/bt/actions/runs/${id}`,
	head_branch: "stage",
	event: "push",
	head_sha: `sha${id}`,
	status: "completed",
	conclusion: "success",
	run_attempt: 1,
	created_at: new Date(T0 + minute * MIN).toISOString().replace(/\.\d+Z$/, "Z"),
	...extra,
});
/** The commit `origin/stage` points at when the fake check-end starts. */
const HEAD = "a1b2c3d4";
/** A green history: two runs during the run, the second for stage's head. */
const greenHistory = () => [ciRun(1, 30), ciRun(2, 56, {
	head_sha: HEAD,
})];
/** A fake GitHub holding `runs` as ci.yml's workflow runs. */
const fakeWith = (runs: RestWorkflowRun[]) =>
{
	const fake = new FakeGithub();
	fake.workflowRuns = runs as unknown as Record<string, unknown>[];
	return fake;
};
/** A run of four bugs, two at a time, all merged: counted, and no end-of-run review is asked for (bugs never need one). */
const bugRun = (extra: RunEvent[] = []) => [...life("B1", 1, 0, 20, 30), ...life("B2", 2, 5, 25, 35), ...life("B3", 3, 31, 40, 50), ...life("B4", 4, 36, 45, 55), ...extra]
	.sort((a, b) => Date.parse(a.at) - Date.parse(b.at));

/**
 * An injected world (S281): the fake GitHub, a `git` that names `origin` and stage's head (recording each call), and a
 * clock, starting two hours into the run, that each sleep moves on; `onSleep` runs after each sleep (the nth), so a test can
 * settle a run or add one between reads.
 */
function fakeIo(fake: FakeGithub, opts: { git?: RunsIo["git"];
	onSleep?: (n: number) => void } = {})
{
	let t = T0 + 120 * MIN;
	let sleeps = 0;
	const gitCalls: string[][] = [];
	const io: RunsIo = {
		gh: fake.run,
		git: opts.git ?? ((args) =>
		{
			gitCalls.push(args);
			return args[0] === "remote" ? "https://github.com/acme/bt.git" : args[0] === "rev-parse" ? HEAD : "";
		}),
		now: () => t,
		sleep: (ms) =>
		{
			t += ms;
			sleeps++;
			opts.onSleep?.(sleeps);
		},
	};
	return {
		io,
		gitCalls,
		sleeps: () => sleeps,
	};
}

/**
 * Run `runs.ts <cmd>` in process (S281: `main` with an injected world, so no test reaches GitHub or git's remote) on the
 * journal `j`, beside an empty ledger and run dir. Returns the exit code, what it printed and the journal afterwards.
 */
function cliJournal(cmd: string, j: RunJournal, io: RunsIo, args: string[] = [], ended: RunJournal[] = [])
{
	const dir = mkdtempSync(join(tmpdir(), "s281-runs-"));
	const out: string[] = [];
	const err: string[] = [];
	const log = vi.spyOn(console, "log").mockImplementation((...a: unknown[]) =>
	{
		out.push(a.join(" "));
	});
	const error = vi.spyOn(console, "error").mockImplementation((...a: unknown[]) =>
	{
		err.push(a.join(" "));
	});
	try
	{
		mkdirSync(join(dir, ".run", "ended"), {
			recursive: true,
		});
		for (const ej of ended)
		{
			writeFileSync(join(dir, ".run", "ended", `${ej.id}.json`), JSON.stringify(ej));
		}
		writeFileSync(join(dir, "AUDIT.md"), "# Ledger\n\n<!-- entries below; newest last; appended by scripts/audit.sh -->\n");
		writeFileSync(join(dir, "run.json"), JSON.stringify(j));
		const status = main([cmd, "--journal", join(dir, "run.json"), "--audit", join(dir, "AUDIT.md"), "--run-dir", join(dir, ".run"), ...args], io);
		return {
			status,
			stdout: out.join("\n"),
			stderr: err.join("\n"),
			journal: JSON.parse(readFileSync(join(dir, "run.json"), "utf8")) as RunJournal,
		};
	}
	finally
	{
		log.mockRestore();
		error.mockRestore();
		rmSync(dir, {
			recursive: true,
			force: true,
		});
	}
}
const cli = (cmd: string, events: RunEvent[], io: RunsIo, args: string[] = [], ended: RunJournal[] = []) => cliJournal(cmd, journal(events), io, args, ended);
/** The run's summary from a journal, every pull request at 0 findings. */
const summary = (j: RunJournal) => summarizeRun(j, Object.fromEntries(j.events.filter((e) => e.kind === "pr-open").map((e) => [e.pr!, 0])), {
	abandoned: false,
});

afterEach(() =>
{
	vi.restoreAllMocks();
});

describe("runs.ts check-end and evidence (the CLI, S224 ACs 9 and 11)", () =>
{
	/** S224's journals beside a green stage history (S281), so no test here is judged on CI. */
	const runCli = (cmd: string, events: RunEvent[]) => cli(cmd, events, fakeIo(fakeWith(greenHistory())).io);

	it("S224 AC 11: check-end warns when no run judge's verdict is logged, and not once one is", () =>
	{
		expect(runCli("check-end", countedRun()).stderr).toContain("no run judge's verdict is logged, so the run is recorded not clean");
		expect(runCli("check-end", countedRun([verdict("clean")])).stderr).not.toContain("no run judge's verdict is logged");
	});

	it("S224 AC 11: check-end says unknown findings are evidence for the judge, not a reason the run is unclean", () =>
	{
		// countedRun logs no findings events, so all four pull requests read unknown.
		const err = runCli("check-end", countedRun([verdict("clean")])).stderr;
		expect(err).toContain("4 of 4 pull requests for items this run started have no recorded pre-PR findings");
		expect(err).toContain("unknown in the judge's evidence");
		expect(err).not.toContain("not clean");
	});

	it("S224 AC 9: evidence prints runEvidence of the journal, unknown findings named", () =>
	{
		const events = countedRun([item("findings", "S1", 15, {
			count: 2,
		})]);
		const r = runCli("evidence", events);
		expect(r.status, r.stderr).toBe(0);
		const printed = JSON.parse(r.stdout) as ReturnType<typeof runEvidence>;
		expect(printed).toEqual(runEvidence(journal(events), prePrFindingsByPr(journal(events)), {
			read: 2,
			red: [],
			inProgress: [],
		}));
		expect(printed.findingsByPr).toEqual({
			1: 2,
			2: "unknown",
			3: "unknown",
			4: "unknown",
		});
	});
});

describe("stageCiRuns (S281 AC 1; owner, 2026-11-30: \"Yes, check CI (Recommended)\")", () =>
{
	const START = new Date(T0).toISOString();
	const ids = (runs: { id: number }[]) => runs.map((r) => r.id).sort((a, b) => a - b);

	it("S281 AC 1: reads failure, timed_out and startup_failure as red, the latest attempt's as REST reports it, each with its URL", () =>
	{
		const got = stageCiRuns([{
			workflow_runs: [ciRun(1, 5, {
				conclusion: "failure",
				run_attempt: 2,
			}), ciRun(2, 6, {
				conclusion: "timed_out",
			}), ciRun(3, 7, {
				conclusion: "startup_failure",
			}), ciRun(4, 8)],
		}], START);
		expect(ids(got.red)).toEqual([1, 2, 3]);
		expect(got.red.find((r) => r.id === 1)).toMatchObject({
			url: "https://github.com/acme/bt/actions/runs/1",
			attempt: 2,
			conclusion: "failure",
		});
		expect(got.read).toBe(4);
		// A run re-run to green reads green: REST lists the latest attempt's conclusion.
		expect(stageCiRuns([{
			workflow_runs: [ciRun(5, 5, {
				run_attempt: 2,
			})],
		}], START).red).toEqual([]);
	});

	it("S281 AC 1: a cancelled or skipped run is not red", () =>
	{
		const got = stageCiRuns([{
			workflow_runs: [ciRun(1, 5, {
				conclusion: "cancelled",
			}), ciRun(2, 6, {
				conclusion: "skipped",
			})],
		}], START);
		expect(got.red).toEqual([]);
		expect(got.inProgress).toEqual([]);
		expect(got.read).toBe(2);
	});

	it("S281 AC 1: a run created exactly at startedAt is read, and one a second before startedAt is not", () =>
	{
		const at = (id: number, created: string) => ciRun(id, 0, {
			conclusion: "failure",
			created_at: created,
		});
		const got = stageCiRuns([{
			workflow_runs: [at(1, "2026-11-21T00:00:00Z"), at(2, "2026-11-20T23:59:59Z")],
		}], START);
		expect(ids(got.red)).toEqual([1]);
		expect(got.read).toBe(1);
		// The journal's start carries milliseconds; GitHub's created_at has whole seconds: a run in the start's second is read.
		expect(stageCiRuns([{
			workflow_runs: [at(1, "2026-11-21T00:00:00Z")],
		}], "2026-11-21T00:00:00.700Z").read).toBe(1);
	});

	it("S281 AC 1: a run not on stage, or not a push, is not read", () =>
	{
		const got = stageCiRuns([{
			workflow_runs: [ciRun(1, 5, {
				conclusion: "failure",
				head_branch: "main",
			}), ciRun(2, 5, {
				conclusion: "failure",
				event: "pull_request",
			}), ciRun(3, 5, {
				conclusion: "failure",
				head_branch: null,
			})],
		}], START);
		expect(got).toEqual({
			red: [],
			inProgress: [],
			read: 0,
		});
	});

	it("S281 AC 1: a run not yet completed is in progress, never green; the number read counts every run once across every page", () =>
	{
		const got = stageCiRuns([{
			workflow_runs: [ciRun(1, 5, {
				status: "in_progress",
				conclusion: null,
			}), ciRun(2, 6, {
				status: "queued",
				conclusion: null,
			})],
		}, {
			// Run 2 settled between the two page reads and moved down a page: read once, its later copy standing.
			workflow_runs: [ciRun(2, 6, {
				conclusion: "failure",
			}), ciRun(3, 7)],
		}, {}], START);
		expect(ids(got.inProgress)).toEqual([1]);
		expect(ids(got.red)).toEqual([2]);
		expect(got.read).toBe(3);
	});
});

describe("readStageCi and repoFromRemote (S281 AC 2: REST only, through gh api)", () =>
{
	it("S281 AC 2: readStageCi reads every page through gh api (REST) on the repository origin names, through the fake with no network", () =>
	{
		const fake = fakeWith([1, 2, 3, 4, 5].map((id) => ciRun(id, id * 5)));
		fake.pageSize = 2;
		const { io, gitCalls } = fakeIo(fake);
		const got = readStageCi(io, new Date(T0).toISOString(), {
			settle: false,
		});
		expect(got).toMatchObject({
			result: "read",
			read: 5,
		});
		expect(fake.calls.map((c) => c.path)).toEqual([
			"repos/acme/bt/actions/workflows/ci.yml/runs?branch=stage&event=push&created=%3E%3D2026-11-21T00%3A00%3A00Z&per_page=100",
			"repos/acme/bt/actions/workflows/ci.yml/runs?branch=stage&event=push&created=%3E%3D2026-11-21T00%3A00%3A00Z&per_page=100&page=2",
			"repos/acme/bt/actions/workflows/ci.yml/runs?branch=stage&event=push&created=%3E%3D2026-11-21T00%3A00%3A00Z&per_page=100&page=3",
		]);
		expect(fake.calls.every((c) => c.method === "GET")).toBe(true);
		// Only evidence's one read: no fetch, no wait.
		expect(gitCalls).toEqual([["remote", "get-url", "origin"]]);
	});

	it("S281 AC 2: a checkout whose origin is no GitHub repository reads nothing and says so", () =>
	{
		const fake = fakeWith(greenHistory());
		const { io } = fakeIo(fake, {
			git: () => "/srv/git/bt.git",
		});
		expect(readStageCi(io, new Date(T0).toISOString(), {
			settle: true,
		})).toEqual({
			result: "not-read",
			reason: "origin (/srv/git/bt.git) is not a GitHub repository",
			red: [],
		});
		expect(fake.calls).toEqual([]);
	});

	it("S281 AC 2: repoFromRemote reads owner/repo from https and ssh remotes, and nothing from another host", () =>
	{
		expect(repoFromRemote("https://github.com/acme/bt")).toBe("acme/bt");
		expect(repoFromRemote("https://github.com/acme/bt.git\n")).toBe("acme/bt");
		expect(repoFromRemote("https://x-access-token@github.com/acme/bt.git")).toBe("acme/bt");
		expect(repoFromRemote("git@github.com:acme/bt.git")).toBe("acme/bt");
		expect(repoFromRemote("ssh://git@github.com/acme/bt.git")).toBe("acme/bt");
		expect(repoFromRemote("https://gitlab.com/acme/bt.git")).toBeUndefined();
		expect(repoFromRemote("/srv/git/bt.git")).toBeUndefined();
	});
});

describe("runs.ts check-end logs red stage runs (S281 AC 3)", () =>
{
	it("S281 AC 3: a red run logged as a red-stage tripwire, printed, exit 0, and the run then summarized not clean", () =>
	{
		const fake = fakeWith([...greenHistory(), ciRun(7, 40, {
			conclusion: "failure",
		})]);
		const r = cli("check-end", bugRun([verdict("clean")]), fakeIo(fake).io);
		expect(r.status, r.stderr).toBe(0);
		expect(r.stdout).toContain("logged a red-stage tripwire for stage CI run 7 (failure): https://github.com/acme/bt/actions/runs/7");
		const trips = r.journal.events.filter((e) => e.kind === "tripwire");
		expect(trips).toEqual([{
			kind: "tripwire",
			tripwire: "red-stage",
			ref: "https://github.com/acme/bt/actions/runs/7",
			at: new Date(T0 + 120 * MIN).toISOString(),
		}]);
		const s = summary(r.journal);
		expect(s.counted).toBe(true);
		expect(s.stageCi).toEqual({
			result: "read",
			reason: null,
			runsRead: 3,
		});
		expect(s.clean).toBe(false);
		const entry = renderRunEntry(s, {
			date: "2026-11-21",
			stamp: "20261121T020000Z",
			head: "h",
		});
		expect(entry).toContain("| Tripwires | red-stage https://github.com/acme/bt/actions/runs/7 |");
		expect(entry).toContain("| Clean | no |");
		// The entry comes from the journal alone: fragment asks GitHub nothing.
		const calls = fake.calls.length;
		const write = vi.spyOn(process.stdout, "write").mockImplementation(() => true);
		expect(cliJournal("fragment", r.journal, fakeIo(fake).io, ["--date", "2026-11-21", "--stamp", "s", "--head", "h"]).status).toBe(0);
		expect(String(write.mock.calls[0]?.[0])).toContain("| Clean | no |");
		write.mockRestore();
		expect(fake.calls.length).toBe(calls);
	});

	it("S281 AC 3: a run already logged by hand as its bare id, or as its URL with a /job/<n> tail, is not logged twice", () =>
	{
		const fake = fakeWith([...greenHistory(), ciRun(7, 40, {
			conclusion: "failure",
		}), ciRun(8, 41, {
			conclusion: "timed_out",
		}), ciRun(9, 42, {
			conclusion: "failure",
		})]);
		const byHand = (ref: string, m: number) => ev("tripwire", m, {
			tripwire: "red-stage",
			ref,
		});
		const r = cli("check-end", bugRun([byHand("7", 41), byHand("https://github.com/acme/bt/actions/runs/8/job/123", 42), verdict("clean")]), fakeIo(fake).io);
		expect(r.status, r.stderr).toBe(0);
		expect(r.journal.events.filter((e) => e.kind === "tripwire").map((e) => e.ref)).toEqual(["7", "https://github.com/acme/bt/actions/runs/8/job/123", "https://github.com/acme/bt/actions/runs/9"]);
		expect(r.stdout).not.toContain("run 7 ");
		expect(r.stdout).not.toContain("run 8 ");
		// An earlier check-end's own tripwire counts too: run again, it logs nothing new.
		const again = cliJournal("check-end", r.journal, fakeIo(fake).io);
		expect(again.journal.events.filter((e) => e.kind === "tripwire")).toHaveLength(3);
		// One logged here for an earlier run (`--run`) marks that run, not this one: this run's red run 9 is still logged.
		const late = cli("check-end", bugRun([ev("tripwire", 41, {
			tripwire: "red-stage",
			ref: "9",
			run: "R20261120T000000Z",
		}), byHand("7", 41), byHand("8", 42), verdict("clean")]), fakeIo(fake).io);
		expect(late.journal.events.filter((e) => e.kind === "tripwire").map((e) => e.ref)).toEqual(["9", "7", "8", "https://github.com/acme/bt/actions/runs/9"]);
	});

	it("S281 AC 3: ciRunId names the same run for a bare id, its URL and its URL with an /attempts/<n> or /job/<n> tail", () =>
	{
		for (const ref of ["7", " 7 ", "https://github.com/acme/bt/actions/runs/7", "https://github.com/acme/bt/actions/runs/7/", "https://github.com/acme/bt/actions/runs/7/attempts/2",
			"https://github.com/acme/bt/actions/runs/7/job/99", "https://github.com/acme/bt/actions/runs/7/job/99?pr=3"])
		{
			expect(ciRunId(ref), ref).toBe("7");
		}
		expect(ciRunId("#7")).toBeUndefined();
		expect(ciRunId("https://github.com/acme/bt/pull/7")).toBeUndefined();
	});

	it("S281 AC 3: a green history logs nothing and the run stays clean", () =>
	{
		const fake = fakeWith(greenHistory());
		const r = cli("check-end", bugRun([verdict("clean")]), fakeIo(fake).io);
		expect(r.status, r.stderr).toBe(0);
		expect(r.journal.events.filter((e) => e.kind === "tripwire")).toEqual([]);
		expect(r.stdout).toContain("read 2 stage CI runs since the run started; 0 red");
		expect(r.stderr).not.toContain("stage CI not");
		expect(r.journal.events.slice(-2)).toEqual([{
			kind: "stage-ci-start",
			at: new Date(T0 + 120 * MIN).toISOString(),
		}, {
			kind: "stage-ci",
			ci: "read",
			runsRead: 2,
			at: new Date(T0 + 120 * MIN).toISOString(),
		}]);
		const s = summary(r.journal);
		expect(s.clean).toBe(true);
		expect(renderRunEntry(s, {
			date: "d",
			stamp: "s",
			head: "h",
		})).toContain("| Stage CI | read: 2 stage CI runs since the run started |");
	});

	it("S281 AC 3: --rerecord makes no read (the fake sees no call) while its journal's logged tripwires still count", () =>
	{
		// An ended run re-recorded later: a fresh read would take a later run's red stage (run 99) as this one's.
		const fake = fakeWith([...greenHistory(), ciRun(99, 600, {
			conclusion: "failure",
		})]);
		const { io, gitCalls } = fakeIo(fake);
		const events = bugRun([ev("tripwire", 56, {
			tripwire: "red-stage",
			ref: "https://github.com/acme/bt/actions/runs/7",
		}), ev("stage-ci-start", 60), ev("stage-ci", 61, {
			ci: "read",
			runsRead: 4,
		}), verdict("clean")]);
		const r = cli("check-end", events, io, ["--rerecord"]);
		expect(r.status, r.stderr).toBe(0);
		expect(fake.calls).toEqual([]);
		expect(gitCalls).toEqual([]);
		expect(r.journal.events).toEqual(journal(events).events);
		const s = summary(r.journal);
		expect(s.tripwires).toEqual([{
			kind: "red-stage",
			ref: "https://github.com/acme/bt/actions/runs/7",
		}]);
		expect(s.clean).toBe(false);
	});

	it("S281 AC 3: --abandoned makes no read, and neither does a journal marked abandoned", () =>
	{
		const fake = fakeWith(greenHistory());
		const { io, gitCalls } = fakeIo(fake);
		const events = bugRun([verdict("clean")]);
		expect(cli("check-end", events, io, ["--abandoned"]).journal.events).toEqual(journal(events).events);
		expect(cliJournal("check-end", {
			...journal(events),
			abandoned: true,
		}, io).journal.events).toEqual(journal(events).events);
		expect(fake.calls).toEqual([]);
		expect(gitCalls).toEqual([]);
	});

	it("S281 AC 3: a refused check-end reads no CI yet, and says it reads once nothing refuses", () =>
	{
		const fake = fakeWith(greenHistory());
		// countedRun merges stories with no end-of-run reviews: refused.
		const r = cli("check-end", countedRun([verdict("clean")]), fakeIo(fake).io);
		expect(r.status).toBe(1);
		expect(r.stderr).toContain("stage's CI is read once nothing above refuses");
		expect(fake.calls).toEqual([]);
	});
});

describe("runs.ts check-end offline, unsettled, and the newest result (S281 AC 4)", () =>
{
	const START = new Date(T0).toISOString();

	it("S281 AC 4: the wait is about 30 minutes, read about once a minute", () =>
	{
		expect(STAGE_CI_WAIT_MS).toBe(30 * MIN);
		expect(STAGE_CI_POLL_MS).toBe(MIN);
	});

	/** check-end on a clean bug run with `io`; its summary must be not clean with `reason` in the entry and on stderr. */
	const notClean = (io: RunsIo, reason: string) =>
	{
		const r = cli("check-end", bugRun([verdict("clean")]), io);
		expect(r.status, r.stderr).toBe(0);
		const line = r.stderr.split("\n").find((l) => l.includes(reason)) ?? "";
		expect(line, r.stderr).toContain("so the run is recorded not clean");
		const s = summary(r.journal);
		expect(s.clean).toBe(false);
		expect(s.counted).toBe(true);
		expect(renderRunEntry(s, {
			date: "d",
			stamp: "s",
			head: "h",
		})).toContain(`| Stage CI | ${reason}`);
		return r;
	};

	it("S281 AC 4: a failed gh call (gh missing, unauthenticated or offline) gives a not-clean summary with its reason, and check-end still exits 0", () =>
	{
		const { io } = fakeIo(new FakeGithub());
		io.gh = () =>
		{
			throw Object.assign(new Error("Command failed: gh api"), {
				stderr: "To get started with GitHub CLI, please run:  gh auth login\n",
			});
		};
		notClean(io, "stage CI not read: gh failed: To get started with GitHub CLI, please run:  gh auth login");
		io.gh = () =>
		{
			throw new Error("spawnSync gh ENOENT");
		};
		notClean(io, "stage CI not read: gh failed: spawnSync gh ENOENT");
		// git fetch refused by the network.
		const offline = fakeIo(fakeWith(greenHistory()), {
			git: (args) =>
			{
				if (args[0] === "fetch")
				{
					throw Object.assign(new Error("Command failed"), {
						stderr: "fatal: unable to access 'https://github.com/acme/bt/': Could not resolve host: github.com",
					});
				}
				return args[0] === "remote" ? "https://github.com/acme/bt" : HEAD;
			},
		});
		notClean(offline.io, "stage CI not read: git fetch origin stage failed (fatal: unable to access");
	});

	it("S281 AC 4: a 401 gives a not-clean summary with its reason", () =>
	{
		const fake = fakeWith(greenHistory());
		fake.intercept = () => FakeGithub.respond(401, {
			message: "Bad credentials",
		});
		notClean(fakeIo(fake).io, "stage CI not read: reading stage's CI runs: HTTP 401 {\"message\":\"Bad credentials\"}");
	});

	it("S281 AC 4: a 404 gives a not-clean summary with its reason", () =>
	{
		const fake = fakeWith(greenHistory());
		fake.intercept = () => FakeGithub.respond(404, {
			message: "Not Found",
		});
		notClean(fakeIo(fake).io, "stage CI not read: reading stage's CI runs: HTTP 404");
	});

	it("S281 AC 4: a run in progress that settles green logs nothing and leaves the summary unchanged", () =>
	{
		const runs = [...greenHistory(), ciRun(3, 58, {
			status: "in_progress",
			conclusion: null,
		})];
		const fake = fakeWith(runs);
		const w = fakeIo(fake, {
			onSleep: () => Object.assign(runs[2]!, {
				status: "completed",
				conclusion: "success",
			}),
		});
		const r = cli("check-end", bugRun([verdict("clean")]), w.io);
		expect(w.sleeps()).toBe(1);
		expect(r.journal.events.filter((e) => e.kind === "tripwire")).toEqual([]);
		const s = summary(r.journal);
		expect(s.clean).toBe(true);
		const { stageCi: _ci, ...rest } = s;
		const { stageCi: _none, ...before } = summary(journal(bugRun([verdict("clean")])));
		expect(rest).toEqual(before);
	});

	it("S281 AC 4: a run in progress that settles red is logged", () =>
	{
		const runs = [...greenHistory(), ciRun(3, 58, {
			status: "in_progress",
			conclusion: null,
		})];
		const w = fakeIo(fakeWith(runs), {
			onSleep: (n) => n === 2 && Object.assign(runs[2]!, {
				status: "completed",
				conclusion: "failure",
			}),
		});
		const r = cli("check-end", bugRun([verdict("clean")]), w.io);
		expect(w.sleeps()).toBe(2);
		expect(r.stdout).toContain("logged a red-stage tripwire for stage CI run 3 (failure)");
		expect(summary(r.journal).tripwires).toEqual([{
			kind: "red-stage",
			ref: "https://github.com/acme/bt/actions/runs/3",
		}]);
		expect(summary(r.journal).clean).toBe(false);
	});

	it("S281 AC 4: a run still in progress at the limit is not clean, the run named", () =>
	{
		const w = fakeIo(fakeWith([...greenHistory(), ciRun(3, 58, {
			status: "in_progress",
			conclusion: null,
		})]));
		const r = notClean(w.io, "stage CI not settled: run 3 https://github.com/acme/bt/actions/runs/3 still in_progress after 30 minutes");
		expect(w.sleeps()).toBe(30);
		expect(summary(r.journal).stageCi).toEqual({
			result: "not-settled",
			reason: "run 3 https://github.com/acme/bt/actions/runs/3 still in_progress after 30 minutes",
			runsRead: 3,
		});
	});

	it("S281 AC 4: a run created after check-end began is not waited for, unless it is the head commit's", () =>
	{
		const w = fakeIo(fakeWith([...greenHistory(), ciRun(3, 121, {
			status: "queued",
			conclusion: null,
		})]));
		expect(readStageCi(w.io, START, {
			settle: true,
		})).toMatchObject({
			result: "read",
			read: 3,
		});
		expect(w.sleeps()).toBe(0);
	});

	it("S281 AC 4: a head commit whose run first appears on the second read is waited for, then read", () =>
	{
		const runs = [ciRun(1, 30)];
		const fake = fakeWith(runs);
		// GitHub creates the push's run a few seconds after the push: it shows on the second read, after check-end began.
		const w = fakeIo(fake, {
			onSleep: (n) => n === 1 && runs.push(ciRun(2, 120.1, {
				head_sha: HEAD,
				conclusion: "failure",
			})),
		});
		const got = readStageCi(w.io, START, {
			settle: true,
		});
		expect(w.sleeps()).toBe(1);
		expect(got).toMatchObject({
			result: "read",
			read: 2,
		});
		expect(got.red.map((r) => r.id)).toEqual([2]);
		expect(w.gitCalls).toEqual([["remote", "get-url", "origin"], ["fetch", "--quiet", "origin", "stage"], ["rev-parse", "origin/stage"]]);
		expect(fake.calls.filter((c) => c.path.includes(`head_sha=${HEAD}`))).toHaveLength(2);
	});

	it("S281 AC 4: a head commit whose run never appears is not clean, the commit named", () =>
	{
		const w = fakeIo(fakeWith([ciRun(1, 30)]));
		notClean(w.io, `stage CI not settled: no CI run for origin/stage's head ${HEAD} after 30 minutes`);
		expect(w.sleeps()).toBe(30);
	});

	it("S281 AC 4: a head commit's run created before the run started still counts as found", () =>
	{
		const w = fakeIo(fakeWith([ciRun(1, -30, {
			head_sha: HEAD,
		})]));
		expect(readStageCi(w.io, START, {
			settle: true,
		})).toMatchObject({
			result: "read",
			read: 0,
		});
		expect(w.sleeps()).toBe(0);
	});

	it("S281 AC 4: a not settled result followed by a green read is not unclean for CI", () =>
	{
		const runs = [...greenHistory(), ciRun(3, 58, {
			status: "in_progress",
			conclusion: null,
		})];
		const fake = fakeWith(runs);
		const first = cli("check-end", bugRun([verdict("clean")]), fakeIo(fake).io);
		expect(summary(first.journal).stageCi?.result).toBe("not-settled");
		expect(summary(first.journal).clean).toBe(false);
		Object.assign(runs[2]!, {
			status: "completed",
			conclusion: "success",
		});
		const second = cliJournal("check-end", first.journal, fakeIo(fake).io);
		expect(second.stderr).not.toContain("stage CI not");
		expect(summary(second.journal).stageCi).toEqual({
			result: "read",
			reason: null,
			runsRead: 3,
		});
		expect(summary(second.journal).clean).toBe(true);
		// And the other way: only the newest result counts.
		expect(stageCiOf(journal([ev("stage-ci", 1, {
			ci: "read",
			runsRead: 2,
		}), ev("stage-ci", 2, {
			ci: "not-read",
			reason: "HTTP 502",
		})]))).toEqual({
			result: "not-read",
			reason: "HTTP 502",
			runsRead: null,
		});
	});

	it("S281 AC 4: a start record with no result is not clean, check-end did not finish", () =>
	{
		const events = bugRun([verdict("clean"), ev("stage-ci", 60, {
			ci: "read",
			runsRead: 2,
		}), ev("stage-ci-start", 61)]);
		const s = summary(journal(events));
		expect(s.stageCi).toEqual({
			result: "not-read",
			reason: "check-end did not finish",
			runsRead: null,
		});
		expect(s.clean).toBe(false);
		expect(renderRunEntry(s, {
			date: "d",
			stamp: "s",
			head: "h",
		})).toContain("| Stage CI | stage CI not read: check-end did not finish |");
		// A re-recorded run reads no CI and says so from its journal.
		const r = cli("check-end", events, fakeIo(new FakeGithub()).io, ["--rerecord"]);
		expect(r.stderr).toContain("stage CI not read: check-end did not finish, so the run is recorded not clean");
	});

	it("S281 AC 4: a run that merged but reads no stage CI run at all is not read, never a green history", () =>
	{
		// Only the head's run, created before the run started: settled, but nothing in the run's window.
		const fake = fakeWith([ciRun(1, -30, {
			head_sha: HEAD,
		})]);
		const r = notClean(fakeIo(fake).io, "stage CI not read: no stage CI run read since the run started, though the run merged into stage");
		expect(r.stdout).not.toContain("read 0 stage CI runs");
		// With no merge, reading none is an honest empty history.
		const quiet = cli("check-end", [verdict("clean")], fakeIo(fake).io);
		expect(stageCiOf(quiet.journal)).toEqual({
			result: "read",
			reason: null,
			runsRead: 0,
		});
	});

	it("S281 AC 4: a journal with neither record, a run recorded before S281, is summarized as before", () =>
	{
		const s = summary(journal(bugRun([verdict("clean")])));
		expect(s.stageCi).toBeNull();
		expect(s.clean).toBe(true);
		expect(renderRunEntry(s, {
			date: "d",
			stamp: "s",
			head: "h",
		})).toContain("| Stage CI | — |");
	});

	it("S281 AC 4: check-end's waiting never moves the run's end", () =>
	{
		const w = fakeIo(fakeWith([...greenHistory(), ciRun(3, 58, {
			status: "in_progress",
			conclusion: null,
		})]));
		// B5 is parked at 50 and never resumed: its owner wait runs to the run's end, the journal's last event before check-end.
		const events = bugRun([item("item-start", "B5", 40), item("park", "B5", 50), verdict("clean")]);
		const r = cli("check-end", events, w.io);
		expect(summary(r.journal).items.find((i) => i.id === "B5")?.ownerWait).toBe(summary(journal(events)).items.find((i) => i.id === "B5")?.ownerWait);
	});
});

describe("runs.ts evidence reads stage's CI (S281 AC 5)", () =>
{
	it("S281 AC 5: evidence includes stage's CI runs for a fixed journal and REST answer, and why when they can't be read", () =>
	{
		const fake = fakeWith([ciRun(7, 40, {
			conclusion: "failure",
		}), ciRun(8, 50, {
			status: "in_progress",
			conclusion: null,
		}), ciRun(9, 30), ciRun(10, -1, {
			conclusion: "failure",
		})]);
		const w = fakeIo(fake);
		const events = bugRun([verdict("clean")]);
		const r = cli("evidence", events, w.io);
		expect(r.status, r.stderr).toBe(0);
		const printed = JSON.parse(r.stdout) as ReturnType<typeof runEvidence>;
		expect(printed.stageCi).toEqual({
			read: 3,
			red: [{
				id: 7,
				url: "https://github.com/acme/bt/actions/runs/7",
				headSha: "sha7",
				createdAt: "2026-11-21T00:40:00Z",
				status: "completed",
				conclusion: "failure",
				attempt: 1,
			}],
			inProgress: [{
				id: 8,
				url: "https://github.com/acme/bt/actions/runs/8",
				headSha: "sha8",
				createdAt: "2026-11-21T00:50:00Z",
				status: "in_progress",
				conclusion: null,
				attempt: 1,
			}],
		});
		expect(printed).toEqual(runEvidence(journal(events), prePrFindingsByPr(journal(events)), printed.stageCi));
		// Evidence never waits, fetches or writes.
		expect(w.sleeps()).toBe(0);
		expect(w.gitCalls).toEqual([["remote", "get-url", "origin"]]);
		expect(r.journal.events).toEqual(journal(events).events);
		fake.intercept = () => FakeGithub.respond(401, {
			message: "Bad credentials",
		});
		expect((JSON.parse(cli("evidence", events, fakeIo(fake).io).stdout) as ReturnType<typeof runEvidence>).stageCi).toEqual({
			notRead: "reading stage's CI runs: HTTP 401 {\"message\":\"Bad credentials\"}",
		});
	});
});

describe("model-picker history and evidence (S314 ACs 4 and 6)", () =>
{
	it("S314 AC 4: modelHistory builds across open and ended journals deduplicated by id, ignores runs/between and pre-S314 journals, and attributes defects to newest build pick only", () =>
	{
		expect(MODEL_TRIAL_INTERVAL).toBe(10);
		expect(MODEL_ESCALATE_FAILURES).toBe(2);

		const dir = mkdtempSync(join(tmpdir(), "s314-history-"));
		try
		{
			const endedDir = join(dir, "ended");
			const openDir = join(dir, "R20261206T020000Z");
			const betweenDir = join(dir, "between");
			mkdirSync(endedDir, {
				recursive: true,
			});
			mkdirSync(openDir, {
				recursive: true,
			});
			mkdirSync(betweenDir, {
				recursive: true,
			});

			// Pre-S314 ended journal: no model-pick events, adds nothing.
			const preS314: RunJournal = {
				id: "R20261201T000000Z",
				n: 2,
				c: 2,
				startedAt: new Date(T0).toISOString(),
				events: [
					item("item-start", "S1", 1),
					item("findings", "S1", 5, {
						count: 4,
					}),
					item("pr-open", "S1", 6, {
						pr: 100,
					}),
					item("turn-cap", "S1", 7),
				],
			};
			writeFileSync(join(endedDir, "R20261201T000000Z.json"), JSON.stringify(preS314));

			// Ended journal 1: S10 starts on haiku, hits turn-cap on haiku, escalates to sonnet, gets pre-pr-reviewer
			// on haiku (must NOT inherit S10's findings/fixRounds!), has 2 findings events (3 + 0) -> 1 fix round, pr #10.
			const ended1: RunJournal = {
				id: "R20261206T010000Z",
				n: 5,
				c: 2,
				startedAt: new Date(T0).toISOString(),
				events: [
					item("model-pick", "S10", 1, {
						task: "story",
						model: "haiku",
						effort: "medium",
						reason: "try haiku first",
					}),
					item("item-start", "S10", 2),
					item("turn-cap", "S10", 10),
					item("model-pick", "S10", 11, {
						task: "story",
						model: "sonnet",
						effort: "medium",
						reason: "escalate after turn-cap",
						escalated: true,
					}),
					item("model-pick", "S10", 15, {
						task: "pre-pr-reviewer",
						model: "haiku",
						effort: "medium",
						reason: "small non-sensitive diff",
					}),
					item("findings", "S10", 16, {
						count: 3,
					}),
					item("model-pick", "S10", 17, {
						task: "fix-round",
						model: "sonnet",
						effort: "medium",
						reason: "fix round",
					}),
					item("findings", "S10", 20, {
						count: 0,
					}),
					item("pr-open", "S10", 21, {
						pr: 10,
					}),
					ev("model-pick", 25, {
						task: "backlog-reviewer",
						model: "opus",
						effort: "high",
						reason: "end-of-run review clamped",
						clamped: true,
					}),
				],
			};
			writeFileSync(join(endedDir, "R20261206T010000Z.json"), JSON.stringify(ended1));

			// Open journal 2: B20 bug on sonnet (1 findings event = 0 fix rounds, 1 finding on pr #20) + S30 story on sonnet (0 findings, pr #30).
			const open2: RunJournal = {
				id: "R20261206T020000Z",
				n: 5,
				c: 2,
				startedAt: new Date(T0 + 60 * MIN).toISOString(),
				events: [
					item("model-pick", "B20", 61, {
						task: "bug",
						model: "sonnet",
						effort: "medium",
						reason: "bug fix",
					}),
					item("item-start", "B20", 62),
					item("findings", "B20", 65, {
						count: 1,
					}),
					item("pr-open", "B20", 66, {
						pr: 20,
					}),
					item("model-pick", "S30", 70, {
						task: "story",
						model: "sonnet",
						effort: "high",
						reason: "bigger story",
					}),
					item("item-start", "S30", 71),
					item("findings", "S30", 75, {
						count: 0,
					}),
					item("pr-open", "S30", 76, {
						pr: 30,
					}),
					// Design story build pick with findings + PR (S314 AC 4 / design-story coverage).
					item("model-pick", "S40", 80, {
						task: "design-story",
						model: "sonnet",
						effort: "medium",
						reason: "design story first pick",
					}),
					item("item-start", "S40", 81),
					item("findings", "S40", 85, {
						count: 2,
					}),
					item("pr-open", "S40", 86, {
						pr: 40,
					}),
					// Picked story with pr-open and NO findings event: stays unknown (prs: 0, findingsPerPr: null), never 0.
					item("model-pick", "S50", 90, {
						task: "story",
						model: "opus",
						effort: "high",
						reason: "unmeasured PR must stay unknown",
					}),
					item("item-start", "S50", 91),
					item("pr-open", "S50", 95, {
						pr: 50,
					}),
				],
			};
			writeFileSync(join(openDir, "run.json"), JSON.stringify(open2));

			// runs/between/run.json must be skipped by openJournalIn / modelHistory.
			writeFileSync(join(betweenDir, "run.json"), JSON.stringify({
				id: "R20261206T030000Z",
				n: 1,
				c: 2,
				startedAt: new Date(T0 + 120 * MIN).toISOString(),
				events: [
					item("model-pick", "S99", 121, {
						task: "story",
						model: "opus",
						effort: "high",
						reason: "should never be read from between/",
					}),
				],
			}));

			// Pass open2 as an extraJournal too to verify deduplication by journal.id.
			const h = modelHistory(dir, [open2]);
			expect(h.picks).toBe(9);
			expect(h.trials).toEqual({});
			expect(h.picked.story?.haiku).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 1,
			});
			// S10 (3 findings, 1 fix round, pr #10) + S30 (0 findings, 0 fix rounds, pr #30) => 1.5 findings/PR.
			expect(h.picked.story?.sonnet).toEqual({
				tasks: 2,
				escalations: 1,
				clamps: 0,
				prs: 2,
				findings: 3,
				findingsPerPr: 1.5,
				fixRounds: 1,
				turnCaps: 0,
			});
			// Reviewer and fix-round picks on S10 must NOT be charged with S10's findings, fixRounds, or turnCaps.
			expect(h.picked["pre-pr-reviewer"]?.haiku).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 0,
			});
			expect(h.picked["fix-round"]?.sonnet).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 0,
			});
			expect(h.picked["backlog-reviewer"]?.opus).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 1,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 0,
			});
			expect(h.picked.bug?.sonnet).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 1,
				findings: 1,
				findingsPerPr: 1,
				fixRounds: 0,
				turnCaps: 0,
			});
			expect(h.picked["design-story"]?.sonnet).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 1,
				findings: 2,
				findingsPerPr: 2,
				fixRounds: 0,
				turnCaps: 0,
			});
			// S50 had pr-open without any findings event: never credited as 0 findings.
			expect(h.picked.story?.opus).toEqual({
				tasks: 1,
				escalations: 0,
				clamps: 0,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 0,
			});
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S314 AC 4: model-pick does not affect summarizeRun setAside or runProgress, and runs.ts evidence accepts --run-dir and includes modelHistory", () =>
	{
		const events: RunEvent[] = [
			ev("plan", 0, {
				items: ["S1", "S2"],
			}),
			item("model-pick", "S99", 1, {
				task: "story",
				model: "haiku",
				effort: "low",
				reason: "picked before start",
			}),
			item("model-pick", "S1", 2, {
				task: "story",
				model: "sonnet",
				effort: "medium",
				reason: "build S1",
			}),
			item("item-start", "S1", 3),
			item("findings", "S1", 10, {
				count: 2,
			}),
			item("pr-open", "S1", 11, {
				pr: 11,
			}),
			item("ready", "S1", 12),
			item("merged", "S1", 13),
			item("model-pick", "S1", 14, {
				task: "pre-pr-reviewer",
				model: "haiku",
				effort: "low",
				reason: "post-merge note",
			}),
			item("item-start", "S2", 15),
			item("held", "S2", 16),
			item("model-pick", "S2", 17, {
				task: "story",
				model: "opus",
				effort: "high",
				reason: "post-held pick must not clear setAside",
			}),
		];
		const j = journal(events);
		const sum = summarizeRun(j, prePrFindingsByPr(j), {
			abandoned: false,
		});
		expect(sum.setAside).toEqual(["S2"]);
		const prog = runProgress(j);
		expect(prog.planned).toEqual(["S1", "S2"]);
		expect(prog.finished).toEqual(["S1"]);
		expect(prog.setAside).toEqual(["S2"]);
		expect(prog.inFlight).toEqual([]);

		// runs.ts evidence accepts --run-dir and merges ended journals with --journal into modelHistory.
		const earlierEnded: RunJournal = {
			id: "R20261205T000000Z",
			n: 1,
			c: 2,
			startedAt: new Date(T0 - 60 * MIN).toISOString(),
			events: [
				item("model-pick", "B9", 1, {
					task: "bug",
					model: "haiku",
					effort: "low",
					reason: "ended run pick",
				}),
			],
		};
		const r = cli("evidence", events, fakeIo(fakeWith(greenHistory())).io, [], [earlierEnded]);
		expect(r.status, r.stderr).toBe(0);
		const printed = JSON.parse(r.stdout) as ReturnType<typeof runEvidence>;
		expect(printed.modelHistory?.picks).toBe(5);
		expect(printed.modelHistory?.picked.story?.sonnet).toMatchObject({
			tasks: 1,
			prs: 1,
			findings: 2,
			findingsPerPr: 2,
		});
		expect(printed.modelHistory?.picked.bug?.haiku).toMatchObject({
			tasks: 1,
			prs: 0,
			findings: 0,
			findingsPerPr: null,
		});

		const dir = mkdtempSync(join(tmpdir(), "s314-cli-mh-"));
		const out: string[] = [];
		vi.spyOn(console, "log").mockImplementation((...a: unknown[]) => out.push(a.join(" ")));
		try
		{
			writeFileSync(join(dir, "run.json"), JSON.stringify(j));
			expect(main(["model-history", "--run-dir", dir])).toBe(0);
			const mh = JSON.parse(out.join("\n")) as ReturnType<typeof modelHistory>;
			expect(mh.picks).toBe(4);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S314 AC 6: modelHistory reports --trial picks apart from regular picks with their outcomes", () =>
	{
		const j = journal([
			item("model-pick", "S1", 1, {
				task: "story",
				model: "sonnet",
				effort: "medium",
				reason: "regular pick",
			}),
			item("item-start", "S1", 2),
			item("findings", "S1", 5, {
				count: 1,
			}),
			item("pr-open", "S1", 6, {
				pr: 1,
			}),
			item("model-pick", "S2", 10, {
				task: "story",
				model: "haiku",
				effort: "medium",
				reason: "1-in-10 matched trial instead of sonnet",
				trial: true,
			}),
			item("item-start", "S2", 11),
			item("findings", "S2", 15, {
				count: 2,
			}),
			item("findings", "S2", 18, {
				count: 0,
			}),
			item("pr-open", "S2", 19, {
				pr: 2,
			}),
			item("turn-cap", "S2", 20),
		]);
		const h = modelHistoryFromJournals([j]);
		expect(h.picks).toBe(2);
		expect(h.picked.story?.sonnet).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 1,
			findings: 1,
			findingsPerPr: 1,
			fixRounds: 0,
			turnCaps: 0,
		});
		expect(h.picked.story?.haiku).toBeUndefined();
		expect(h.trials.story?.haiku).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 1,
			findings: 2,
			findingsPerPr: 2,
			fixRounds: 1,
			turnCaps: 1,
		});
	});

	it("S314 AC 4: modelHistoryFromJournals ignores pre-pick findings, separates multi-build-pick attributions, and guards empty IDs", () =>
	{
		// Pre-pick findings with no active build pick at or before it must not charge sonnet.
		const prePick = journal([
			item("findings", "S10", 1, {
				count: 2,
			}),
			item("model-pick", "S10", 2, {
				task: "story",
				model: "sonnet",
				effort: "medium",
				reason: "picked after stray findings",
			}),
			item("findings", "S10", 3, {
				count: 0,
			}),
			item("pr-open", "S10", 4, {
				pr: 10,
			}),
		]);
		const hPre = modelHistoryFromJournals([prePick]);
		expect(hPre.picked.story?.sonnet).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 1,
			findings: 0,
			findingsPerPr: 0,
			fixRounds: 0,
			turnCaps: 0,
		});

		// Two build picks on the same item: haiku's PR must not inherit sonnet's findings,
		// and sonnet's fixRounds must not count haiku's earlier findings event.
		const multiPick = journal([
			item("model-pick", "S10", 1, {
				task: "story",
				model: "haiku",
				effort: "low",
				reason: "first attempt",
			}),
			item("findings", "S10", 2, {
				count: 0,
			}),
			item("pr-open", "S10", 3, {
				pr: 10,
			}),
			item("model-pick", "S10", 4, {
				task: "story",
				model: "sonnet",
				effort: "medium",
				reason: "second build pick",
			}),
			item("findings", "S10", 5, {
				count: 4,
			}),
			item("findings", "S10", 6, {
				count: 0,
			}),
		]);
		const hMulti = modelHistoryFromJournals([multiPick]);
		expect(hMulti.picked.story?.haiku).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 1,
			findings: 0,
			findingsPerPr: 0,
			fixRounds: 0,
			turnCaps: 0,
		});
		expect(hMulti.picked.story?.sonnet).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 0,
			findings: 0,
			findingsPerPr: null,
			fixRounds: 1,
			turnCaps: 0,
		});

		// Empty-string e.id must never collide with an ID-less pr-open, findings, or turn-cap.
		const emptyId = journal([
			ev("model-pick", 1, {
				id: "",
				task: "story",
				model: "haiku",
				effort: "low",
				reason: "corrupted empty id",
			}),
			ev("findings", 2, {
				id: "",
				count: 3,
			}),
			ev("findings", 3, {
				id: "",
				count: 1,
			}),
			ev("turn-cap", 4, {
				id: "",
			}),
			ev("pr-open", 5, {
				pr: 99,
			}),
		]);
		const hEmpty = modelHistoryFromJournals([emptyId]);
		expect(hEmpty.picked.story?.haiku).toEqual({
			tasks: 1,
			escalations: 0,
			clamps: 0,
			prs: 0,
			findings: 0,
			findingsPerPr: null,
			fixRounds: 0,
			turnCaps: 0,
		});
	});

	it("S314 AC 4: modelHistoryFromJournals and prePrFindingsByPr skip non-object entries in j.events without throwing", () =>
	{
		// Corrupted stored journal with non-object event entries must not throw TypeError.
		const corrupted: RunJournal = {
			id: "R20261206T090000Z",
			n: 1,
			c: 1,
			startedAt: new Date(T0).toISOString(),
			events: [null as unknown as RunEvent, "bad" as unknown as RunEvent],
		};
		expect(modelHistoryFromJournals([corrupted])).toEqual({
			picks: 0,
			picked: {},
			trials: {},
		});
		expect(prePrFindingsByPr(corrupted)).toEqual({});
	});

	it("S314 AC 4: modelHistory prefers extraJournals over open journal over stale ended copy for the same run id", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s314-precedence-"));
		try
		{
			const runId = "R20261206T050000Z";
			const endedDir = join(dir, "ended");
			const openDir = join(dir, runId);
			mkdirSync(endedDir, {
				recursive: true,
			});
			mkdirSync(openDir, {
				recursive: true,
			});
			const makeCopy = (count: number): RunJournal => ({
				id: runId,
				n: 5,
				c: 2,
				startedAt: new Date(T0).toISOString(),
				events: Array.from({
					length: count,
				}, (_, i) => item("model-pick", `S${i + 1}`, i + 1, {
					task: "story",
					model: "sonnet",
					effort: "medium",
					reason: `pick ${i + 1}`,
				})),
			});
			// Stale ended copy has 1 pick; fresher open copy has 2 picks; caller's extraJournal has 3 picks.
			writeFileSync(join(endedDir, `${runId}.json`), JSON.stringify(makeCopy(1)));
			writeFileSync(join(openDir, "run.json"), JSON.stringify(makeCopy(2)));

			expect(modelHistory(dir).picks).toBe(2);
			expect(modelHistory(dir, [makeCopy(3)]).picks).toBe(3);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});
});

