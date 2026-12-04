/**
 * S293 AC 7: scripts/review-debt.sh and scripts/parity-debt.sh read two histories in the separate layout: record
 * drift (text records) in the backlog repository from the commit that added the newest review entry, product drift
 * (ADRs, docs, packages) in the product repository from that review's product commit (its `| Product commit |` row,
 * or its anchor for a review written before the cut). One backlog laid out both ways (today's, then cut the way
 * S294 will cut it, backlog-layout-fixture.ts `cut`) gives the same `--json`, base included.
 */

import { join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	commitIn, cut, gitIn, inlineLayout, landed, runIn, separateLayout, storyBody, writeIn,
} from "./backlog-layout-fixture.ts";
import { renderRecord } from "./text-records.ts";

/**
 * Each of these tests runs many git and script processes (checklist item 42), measured 2026-12-02 with 2 workers:
 * alone (this file on an idle machine) 5.4–5.7 s each; loaded (beside the full `@bt/backlog-vault` run, every core
 * busy, load average about 3.5) 6.4–7.4 s each. 60 s leaves room for a slower machine or a busier run.
 */
const HEAVY = 60_000;

let layouts: Layout[] = [];
afterEach(() =>
{
	layouts.forEach((l) => l.cleanup());
	layouts = [];
});

/** A text record for `id` under the fixture's records folder. */
function record(l: Layout, kind: "create" | "edit", id: string, stamp: string, body: string, from?: string): void
{
	writeIn(l.records, `audit/${stamp.slice(0, 10)}/${stamp.replace(/[-:]/g, "")}-${id}-${kind}.md`, renderRecord({
		kind,
		id,
		date: stamp.slice(0, 10),
		stamp,
		head: "h",
		body,
		...(kind === "create" ? {
			title: "t",
			reason: "r",
		} : {
			reason: "r",
			from,
		}),
	} as Parameters<typeof renderRecord>[0]));
}

/** Both reviews logged through audit.sh. */
function reviews(l: Layout): void
{
	for (const kind of ["review", "parity"])
	{
		const r = runIn(l, "bash", ["scripts/audit.sh", kind, "--verdict", "continue", "--trigger", "t", "--findings", "query: next 3 → none"]);
		expect(r.status, r.stderr).toBe(0);
	}
}

/**
 * Both debt scripts' `--json`, parsed, each run only when a test reads it (each run is a second or more, and the
 * grader's 60-second budget counts them: S293 fix round 3).
 */
function debts(l: Layout): { review: unknown;
	parity: unknown }
{
	const json = (script: string) =>
	{
		// parity-debt.sh reads what has landed on origin/stage (S308 AC 2): the fixture's product commits have.
		landed(l);
		const r = runIn(l, "bash", [`scripts/${script}`, "--json", "--in-flight", ""]);
		expect(r.status, `${l.kind} ${script}: ${r.stderr}`).toBe(0);
		return JSON.parse(r.stdout) as unknown;
	};
	const seen: { review?: unknown;
		parity?: unknown } = {};
	return {
		get review()
		{
			return "review" in seen ? seen.review : (seen.review = json("review-debt.sh"));
		},
		get parity()
		{
			return "parity" in seen ? seen.parity : (seen.parity = json("parity-debt.sh"));
		},
	};
}

describe("S293 AC 7: the debt scripts read two histories", {
	timeout: HEAVY,
}, () =>
{
	it("S293 AC 7: review-debt.sh --json is the same both ways", () =>
	{
		const inline = inlineLayout();
		layouts.push(inline);
		reviews(inline);
		commitIn(inline.product, "the reviews");
		record(inline, "create", "S8", "2026-12-01T00:00:01Z", storyBody("eight"));
		writeIn(inline.product, "docs/v3/ARCHITECTURE.md", "# Architecture\n\n### ADR-031 — a new one\n");
		writeIn(inline.product, "packages/x/package.json", "{}\n");
		commitIn(inline.product, "drift");
		const before = debts(inline);
		// Both scripts run (and exit 0) in today's layout before the cut, and again after it.
		const kinds = (before.review as { events: { kind: string }[] }).events.map((e) => e.kind).sort();
		expect(before.parity).toBeDefined();
		expect(kinds).toEqual(["adr-changed", "inserted", "package-added"]);
		const after = debts(cut(inline));
		expect(after.review).toEqual(before.review);
		expect(after.parity).toEqual(before.parity);
	});

	it("S293 AC 7: parity-debt.sh --json is the same both ways", () =>
	{
		const inline = inlineLayout();
		layouts.push(inline);
		reviews(inline);
		commitIn(inline.product, "the reviews");
		record(inline, "create", "S8", "2026-12-01T00:00:01Z", storyBody("eight"));
		writeIn(inline.product, "docs/v3/INTENT.md", "# Intent\n\nChanged.\n");
		commitIn(inline.product, "drift");
		const before = debts(inline);
		expect((before.parity as { events: { kind: string }[] }).events.map((e) => e.kind).sort()).toEqual(["doc-changed", "inserted"]);
		// Read in today's layout before the cut, as the parity answer is.
		expect(before.review).toBeDefined();
		const after = debts(cut(inline));
		expect(after.parity).toEqual(before.parity);
		expect(after.review).toEqual(before.review);
	});

	it("S293 AC 7: record drift from the backlog repository and product drift from the product repository", () =>
	{
		const l = separateLayout();
		layouts.push(l);
		reviews(l);
		const quiet = debts(l);
		expect((quiet.review as { events: unknown[] }).events).toEqual([]);
		expect((quiet.review as { base: string }).base).toBe(gitIn(l.product, "rev-parse", "--short", "HEAD"));
		// Product drift in the product repository; a record-shaped file there is not a record.
		writeIn(l.product, "docs/v3/ARCHITECTURE.md", "# Architecture\n\n### ADR-031 — a new one\n");
		writeIn(l.product, "docs/v3/audit/2026-12-01/20261201T000001Z-S7-create.md", "not a record here\n");
		commitIn(l.product, "product drift");
		// Record drift in the backlog repository; a product-shaped file there is not product drift.
		record(l, "create", "S8", "2026-12-01T00:00:02Z", storyBody("eight"));
		writeIn(l.backlog!, "docs/v3/ARCHITECTURE.md", "# not the product's\n");
		commitIn(l.backlog!, "record drift");
		gitIn(l.backlog!, "push", "-q", "origin", "main");
		const events = (debts(l).review as { events: { kind: string;
			id?: string;
			path?: string }[] }).events;
		expect(events).toEqual([
			{
				kind: "adr-changed",
				path: "docs/v3/ARCHITECTURE.md",
				adrs: ["ADR-031"],
			},
			{
				kind: "inserted",
				id: "S8",
			},
		]);
		// The seed's `--since <product>+<records>` re-bases both sides: from the drift commits, nothing is new.
		const since = `${gitIn(l.product, "rev-parse", "--short", "HEAD")}+${gitIn(l.backlog!, "rev-parse", "--short", "HEAD")}`;
		const rebased = runIn(l, "bash", ["scripts/review-debt.sh", "--json", "--since", since, "--in-flight", ""]);
		expect(JSON.parse(rebased.stdout).events).toEqual([]);
		expect(join(l.backlog!, "AUDIT.md")).toBe(join(l.records, "AUDIT.md"));
	});
});
