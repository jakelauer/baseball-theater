/**
 * The fixture S295's tests share (test-only; nothing outside tests imports it): a separate-layout backlog
 * (backlog-layout-fixture.ts) whose issue cache admits claims, claims.ts run in it, and the debt scripts' setup. The
 * tests are split over run-state*.test.ts so they run side by side within the grader's 60-second budget.
 */

import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect } from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	commitIn, gitIn, landed, runIn, SCRIPTS, separateLayout, writeIn,
} from "./backlog-layout-fixture.ts";
import { writeCache } from "./github.ts";

/**
 * Each test runs many git, node and shell processes (checklist item 42): measured 2026-12-03 at 2–9 s each alone, the
 * debt scripts' the longest; under load (the full @bt/backlog-vault run beside them, every core busy) the S295 tests,
 * then one file, took about 21 s and the AC 3 checkpoint test about 12 s; split into four files they take 31 s side
 * by side on an idle 4-core machine (2026-12-03), the grader's share of its 60 s. 60 s per test leaves room for a
 * slower machine.
 */
export const HEAVY = 60_000;

/**
 * A separate-layout fixture whose issue cache holds open stories S1–S6, so claims.ts admits them, with the reviewer
 * path list claims.ts asks for each claim (scripts/claude-review/plan-review.py, which the fixture doesn't copy).
 */
export function freshLayout(): Layout
{
	const l = separateLayout();
	writeIn(l.product, "scripts/claude-review/plan-review.py", readFileSync(join(SCRIPTS, "claude-review/plan-review.py"), "utf8"));
	writeCache(l.env.BT_BACKLOG_CACHE!, {
		repo: "o/r",
		trusted: ["o"],
		syncedAt: "x",
		issues: [1, 2, 3, 4, 5, 6].map((k) => ({
			number: k,
			title: `S${k}: story`,
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}, {
				name: "status:todo",
			}],
			user: {
				login: "o",
			},
			body: "### Backlog fields\n\n```yaml\npriority: 1\n```\n",
		})),
	});
	return l;
}

/** claims.ts in the fixture's product checkout, with `--root` it. */
export const claims = (l: Layout, ...args: string[]) => runIn(l, "node", ["scripts/backlog-vault/claims.ts", ...args, "--root", l.product]);
/** The backlog checkout's commit count, and its origin's. */
export const localCount = (l: Layout) => Number(gitIn(l.backlog!, "rev-list", "--count", "HEAD"));
export const remoteCount = (l: Layout) => Number(gitIn(l.remote!, "rev-list", "--count", "main"));
/** Starts a run; returns its ID. */
export function start(l: Layout): string
{
	const r = claims(l, "run", "start", "--n", "4", "--c", "2");
	expect(r.status, r.stderr).toBe(0);
	return /run (R\d{8}T\d{6}Z) started/.exec(r.stdout)![1]!;
}

/** Both reviews logged, then six stories done since: due by count outside a run. */
export function dueByCount(l: Layout): void
{
	for (const kind of ["review", "parity"])
	{
		const r = runIn(l, "bash", ["scripts/audit.sh", kind, "--verdict", "continue", "--trigger", "t", "--findings", "query: next 3 → none"]);
		expect(r.status, r.stderr).toBe(0);
	}
	for (const k of [1, 2, 3, 4, 5, 6])
	{
		writeIn(l.backlog!, `audit/2099-01-01/20990101T00000${k}Z-S${k}-completed.md`, `## 2099-01-01 — S${k} completed\n\n| Captured (UTC) | \`2099-01-01T00:00:0${k}Z\` |\n`);
	}
	commitIn(l.backlog!, "six stories done");
}

/** A debt script's `--json` report, parsed. */
export const debtJson = (l: Layout, script: string) =>
{
	// Both read origin/stage inside a run (S308 AC 2): the fixture's product commits have landed.
	landed(l);
	const r = runIn(l, "bash", [`scripts/${script}`, "--json", "--in-flight", ""]);
	expect(r.status, r.stderr).toBe(0);
	return JSON.parse(r.stdout) as { due: boolean;
		events: { kind: string }[] };
};

