/**
 * The debt scripts read what has landed (S308 AC 2): scripts/parity-debt.sh and scripts/review-debt.sh's ceiling
 * (inside a /run-backlog run) count committed history at origin/stage, never HEAD. In the coordinator's session branch,
 * its unmerged `/backlog` commits counted as if they had landed and tripped the ceiling. Runs both scripts for real in a
 * temporary repository (review-debt-fixture.ts), its origin/stage a local ref.
 */
import {
	describe, expect, it,
} from "vitest";

import {
	commit, debt, git, reviewed, TIMEOUT, useTempRepo, write,
} from "./review-debt-fixture.ts";

useTempRepo();

/** An open run's journal, scoring nothing, so only the ceiling can make the backlog review due. */
const openRun = () => write(".run/run.json", JSON.stringify({
	id: "R20261204T000000Z",
	n: 10,
	c: 2,
	startedAt: "2026-12-04T00:00:00.000Z",
	events: [],
}));

const parityEvents = () =>
{
	const r = debt("parity-debt.sh", ["--json"], {}, false);
	expect(r.status, r.stdout).toBe(0);
	return (JSON.parse(r.stdout) as { events: { kind: string;
		path?: string }[] }).events;
};

describe("the debt scripts read what has landed on origin/stage (S308 AC 2)", () =>
{
	it("S308 AC 2: a session branch's unlanded commit is no parity event and no ceiling change until it is on origin/stage", () =>
	{
		reviewed({
			".gitignore": "node_modules\n.run/\n",
		});
		openRun();
		git("update-ref", "refs/remotes/origin/stage", "HEAD");
		// The session branch, one commit ahead of origin/stage, changes a product doc and a rule file.
		git("switch", "-q", "-c", "session");
		write("docs/v3/FEATURES.md", "# Features\n\nA new feature.\n");
		write("CLAUDE.md", "# Rules\n\nA new rule.\n");
		commit("the session's own unmerged change");

		expect(parityEvents()).toEqual([]);
		const before = debt("review-debt.sh", [], {}, false);
		expect(before.status, before.stdout).toBe(0);
		expect(before.stdout).toContain("inside run R20261204T000000Z");
		expect(before.stdout).not.toContain("CLAUDE.md");

		// Once it lands, both count it.
		git("update-ref", "refs/remotes/origin/stage", "HEAD");
		expect(parityEvents()).toEqual(expect.arrayContaining([expect.objectContaining({
			kind: "doc-changed",
			path: "docs/v3/FEATURES.md",
		})]));
		const after = debt("review-debt.sh", [], {}, false);
		expect(after.status, after.stdout).toBe(1);
		expect(after.stdout).toContain("ceiling reached: CLAUDE.md");
	}, TIMEOUT);

	it("S308 AC 2: with no origin/stage ref parity-debt.sh and review-debt.sh's ceiling fail naming it, and review-debt.sh outside a run still runs", () =>
	{
		reviewed({
			".gitignore": "node_modules\n.run/\n",
		});
		// Outside a run review-debt.sh reads no origin/stage, so it answers as before.
		const outside = debt("review-debt.sh", [], {}, false);
		expect(outside.status, outside.stdout).toBe(0);
		expect(outside.stdout).toContain("review: not due");

		const parity = debt("parity-debt.sh", [], {}, false);
		expect(parity.status).toBe(2);
		expect(parity.stdout).toContain("there is no origin/stage ref");

		openRun();
		const ceiling = debt("review-debt.sh", ["--json"], {}, false);
		expect(ceiling.status).toBe(2);
		expect(ceiling.stdout).toContain("there is no origin/stage ref");
	}, TIMEOUT);
});
