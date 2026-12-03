/**
 * S293 AC 8 and 9: the one commit helper (commit.ts, `pnpm backlog:commit`) against a local bare repository standing
 * in for the backlog's origin (no network): a clean push, `--no-push` then a push, a rejected push that rebases and
 * succeeds, a rebase conflict, offline, the tool version guard; every audit.sh writer committing through it in the
 * separate layout; and the fast check (`cli.ts check --backlog-only`) it runs before each push, timed, with its
 * failures pinned.
 */

import { spawnSync } from "node:child_process";
import {
	existsSync, mkdirSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	commitIn, FROZEN_SHA256, gitIn, ledgerDate, offDateZone, runIn, SCRIPTS, separateLayout, storyBody, tmp, writeIn,
} from "./backlog-layout-fixture.ts";
import { withDirLock } from "./claims.ts";
import {
	BacklogCommitError, commitBacklog, main as commitMain, toolVersionProblem,
} from "./commit.ts";
import {
	explicitProductCommit, ledgerBases, readAnchors,
} from "./ledger.ts";
import { main as recordsMain, recordsOnlyProblems } from "./text-records.ts";
import { renderRecord } from "./text-records.ts";

/** Each of these tests runs many git and script processes: about 6 s alone for the writers (2026-12-02), so twice that and more under the full parallel run (checklist item 42). */
const HEAVY = 60_000;

let layouts: Layout[] = [];
/** Other temporary folders a test made (another writer's clone), removed with the layouts. */
let extra: string[] = [];
afterEach(() =>
{
	layouts.forEach((l) => l.cleanup());
	layouts = [];
	extra.forEach((d) => rmSync(d, {
		recursive: true,
		force: true,
	}));
	extra = [];
});
const fresh = (): Layout =>
{
	const l = separateLayout();
	layouts.push(l);
	return l;
};

let n = 0;
/** A new completion fragment in the backlog checkout (a valid entry, so the fast check passes); returns its path there. */
function fragment(l: Layout, id = "S9"): string
{
	n++;
	const stamp = `2026-12-01T00:00:${String(n).padStart(2, "0")}Z`;
	const path = `audit/2026-12-01/${stamp.replace(/[-:]/g, "")}-${id}-completed.md`;
	writeIn(l.backlog!, path, `## 2026-12-01 — ${id} completed\n\n| Captured (UTC) | \`${stamp}\` |\n`);
	return path;
}

const commit = (l: Layout, paths: string[], extra: { noPush?: boolean;
	env?: Record<string, string | undefined> } = {}) => commitBacklog({
	message: "m",
	paths,
	productRoot: l.product,
	env: {
		...l.env,
		...extra.env,
	},
	...(extra.noPush === undefined ? {} : {
		noPush: extra.noPush,
	}),
});
const remoteCount = (l: Layout) => Number(gitIn(l.remote!, "rev-list", "--count", "main"));

/** A second clone of the backlog's origin, as another worktree's writer would push from. */
function otherClone(l: Layout): string
{
	const root = tmp("bt-other-");
	extra.push(root);
	const dir = join(root, "c");
	gitIn(l.product, "clone", "-q", l.remote!, dir);
	return dir;
}

describe("S293 AC 8: pnpm backlog:commit", {
	timeout: HEAVY,
}, () =>
{
	it("S293 AC 8: a clean push", () =>
	{
		const l = fresh();
		const before = remoteCount(l);
		const path = fragment(l);
		writeIn(l.backlog!, "unnamed.txt", "not named, so not committed\n");
		const r = commit(l, [path]);
		expect(r.pushed).toBe(true);
		expect(r.unpushed).toBe(0);
		expect(remoteCount(l)).toBe(before + 1);
		expect(gitIn(l.remote!, "show", "--name-only", "--format=", "main")).toBe(path);
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("?? unnamed.txt");
	});

	it("S293 AC 8: --no-push then a push", () =>
	{
		const l = fresh();
		const before = remoteCount(l);
		const first = commit(l, [fragment(l)], {
			noPush: true,
		});
		const second = commit(l, [fragment(l)], {
			noPush: true,
		});
		expect(first.messages.at(-1)).toBe("1 backlog commits unpushed");
		expect(second.unpushed).toBe(2);
		expect(remoteCount(l)).toBe(before);
		const push = commit(l, []);
		expect(push.committed).toBeUndefined();
		expect(push.pushed).toBe(true);
		expect(remoteCount(l)).toBe(before + 2);
	});

	it("S293 AC 8: a rejected push rebases and succeeds", () =>
	{
		const l = fresh();
		const other = otherClone(l);
		const marker = join(other, "../raced");
		writeIn(other, "audit/2026-12-01/20261201T010000Z-S8-completed.md", "## 2026-12-01 — S8 completed\n\n| Captured (UTC) | `2026-12-01T01:00:00Z` |\n");
		commitIn(other, "another writer's entry");
		// Just before our first push, the other writer pushes first, so ours is rejected once.
		const race = `[ -e ${JSON.stringify(marker)} ] || { touch ${JSON.stringify(marker)}; git -C ${JSON.stringify(other)} push -q origin main; }`;
		const r = commit(l, [fragment(l)], {
			env: {
				BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
			},
		});
		expect(r.pushed).toBe(true);
		expect(r.messages.some((m) => m.includes("push 1 of 5 was rejected"))).toBe(true);
		expect(gitIn(l.remote!, "log", "--format=%s", "main").split("\n").slice(0, 2)).toEqual(["m", "another writer's entry"]);
	});

	it("S293 AC 8: a rebase conflict aborts the rebase and names the file; the writer's commit is set aside, leaving the checkout pushable", () =>
	{
		const l = fresh();
		const other = otherClone(l);
		const before = gitIn(l.backlog!, "rev-parse", "HEAD");
		writeIn(other, "frame/01 Current baseline.md", "## Current baseline\n\nTheirs.\n");
		commitIn(other, "theirs");
		gitIn(other, "push", "-q", "origin", "main");
		writeIn(l.backlog!, "frame/01 Current baseline.md", "## Current baseline\n\nOurs.\n");
		expect(() => commit(l, ["frame/01 Current baseline.md"])).toThrow(/conflicts in frame\/01 Current baseline\.md: the rebase was aborted, and your commit was set aside as set-aside\//);
		expect(existsSync(join(l.backlog!, ".git/rebase-merge")) || existsSync(join(l.backlog!, ".git/rebase-apply"))).toBe(false);
		// The checkout is as it was before the call; the edit is kept on its branch.
		expect(gitIn(l.backlog!, "rev-parse", "HEAD")).toBe(before);
		expect(readFileSync(join(l.backlog!, "frame/01 Current baseline.md"), "utf8")).toContain("The baseline.");
		const aside = gitIn(l.backlog!, "branch", "--list", "set-aside/*", "--format=%(refname:short)");
		expect(gitIn(l.backlog!, "show", `${aside}:frame/01 Current baseline.md`)).toContain("Ours.");
		// The next writer pushes cleanly.
		const count = remoteCount(l);
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
		expect(remoteCount(l)).toBe(count + 1);
	});

	it("S293 AC 8: a failed fast check pushes nothing and sets the writer's commit aside", () =>
	{
		const l = fresh();
		const before = remoteCount(l);
		writeIn(l.backlog!, "audit/2026-12-01/bad-name.md", "x\n");
		expect(() => commit(l, ["audit/2026-12-01/bad-name.md"])).toThrow(/the fast check failed with your commit, so nothing was pushed and it was set aside as set-aside\//);
		expect(remoteCount(l)).toBe(before);
		expect(existsSync(join(l.backlog!, "audit/2026-12-01/bad-name.md"))).toBe(false);
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
		expect(remoteCount(l)).toBe(before + 1);
	});

	it("S293 AC 8: offline, the commit stays local and the count is printed", () =>
	{
		const l = fresh();
		gitIn(l.backlog!, "remote", "set-url", "origin", join(l.backlog!, "../no-such-remote.git"));
		const r = commit(l, [fragment(l)]);
		expect(r.pushed).toBe(false);
		expect(r.committed).toBeDefined();
		expect(r.messages.at(-1)).toContain("1 backlog commits unpushed");
	});

	it("S293 AC 8: the tool version guard refuses another version of the records' tools", () =>
	{
		const l = fresh();
		const warnings: string[] = [];
		const env = {
			...l.env,
			BT_BACKLOG_TOOL_DEV: undefined,
		};
		// No origin to fetch: it warns, and with no last fetch to compare with, it refuses.
		expect(toolVersionProblem(l.product, env, (m) => warnings.push(m))).toContain("there is no origin/stage");
		expect(warnings[0]).toContain("compared with the last fetch, which may be stale");
		gitIn(l.product, "update-ref", "refs/remotes/origin/stage", "HEAD");
		expect(toolVersionProblem(l.product, env, () => undefined)).toBeUndefined();
		writeFileSync(join(l.product, "scripts/backlog-vault/ledger.ts"), "// another version\n", {
			flag: "a",
		});
		const problem = toolVersionProblem(l.product, env, () => undefined);
		expect(problem).toContain("scripts/backlog-vault/ledger.ts differs from origin/stage's");
		expect(problem).toContain("merge origin/stage into this branch");
		expect(problem).toContain("set BT_BACKLOG_TOOL_DEV=1 if this branch changes the backlog tools itself");
		expect(toolVersionProblem(l.product, {
			...env,
			BT_BACKLOG_TOOL_DEV: "1",
		})).toBeUndefined();
		// An audit.sh writer refuses with it, writing nothing.
		const r = runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"], {
			BT_BACKLOG_TOOL_DEV: undefined,
		});
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("differs from origin/stage's");
		expect(existsSync(join(l.backlog!, "audit"))).toBe(false);
	});

	it("S293 AC 8: every audit.sh writer commits in the separate layout", () =>
	{
		const l = fresh();
		// Local and UTC dates disagree whatever the hour (#938), so the review's heading date is the local one.
		const zone = offDateZone();
		l.env.TZ = zone;
		const today = ledgerDate(zone);
		writeIn(l.product, "../body.md", storyBody("seven"));
		writeIn(l.product, "../body2.md", storyBody("seven, edited"));
		const body = join(l.product, "../body.md");
		const writers: [string, string[]][] = [
			["create", ["create", "S7", "--title", "t", "--body-file", body, "--reason", "r"]],
			["edit", ["edit", "S7", "--body-file", join(l.product, "../body2.md"), "--reason", "r"]],
			["migration", ["migration", "S6", "--issue", "6", "--base", "HEAD", "--body-file", body]],
			["review", ["review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"]],
			["parity", ["parity", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"]],
			["answers", ["answers", "backlog", "--review", today, "--answers", "yes"]],
			["skip", ["skip", "parity", "--answers", "no"]],
		];
		for (const [name, args] of writers)
		{
			const before = remoteCount(l);
			const r = runIn(l, "bash", ["scripts/audit.sh", ...args]);
			expect(r.status, `${name}: ${r.stderr}`).toBe(0);
			expect(remoteCount(l), name).toBe(before + 1);
			expect(gitIn(l.backlog!, "status", "--porcelain"), name).toBe("");
		}
		expect(gitIn(l.product, "status", "--porcelain")).toBe("");
		// The writers this test doesn't run (story and landed have their own tests; design needs captures, run a
		// journal) end the same way: one backlog_commit after each mode's fragment.
		const audit = readFileSync(join(SCRIPTS, "audit.sh"), "utf8").split("\n").map((line) => line.trim());
		for (const call of ["backlog_commit \"${ID}: design match\" \"$FRAG\" || exit 2", "backlog_commit \"${ID}: ${LABEL} entry\" ${SNAPSHOT:+\"$SNAPSHOT\"} \"$FRAG\"",
			"backlog_commit \"run ${RUN_ID}\" \"$FRAG\" || exit 2", "backlog_commit \"${ID}: landed (#${PR})\" \"$FRAG\" || exit 2"])
		{
			expect(audit, call).toContain(call);
		}
	});
});

describe("S293 AC 9: the fast check", () =>
{
	// The fixture's own cli.ts: its copy of ledger.ts pins the fixture's frozen ledger (backlog-layout-fixture.ts copyTools).
	const check = (l: Layout) => runIn(l, "node", ["scripts/backlog-vault/cli.ts", "check", "--backlog-only", "--audit", join(l.backlog!, "AUDIT.md")]);

	it("S293 AC 9: check --backlog-only passes in seconds, and pins a broken chain and a changed AUDIT.md", () =>
	{
		const l = fresh();
		const stamp = "2026-12-01T00:00:01Z";
		const body = storyBody("seven");
		writeIn(l.backlog!, "audit/2026-12-01/20261201T000001Z-S7-create.md", renderRecord({
			kind: "create",
			id: "S7",
			date: "2026-12-01",
			stamp,
			head: "h",
			body,
			title: "t",
			reason: "r",
		} as Parameters<typeof renderRecord>[0]));
		const start = Date.now();
		const ok = check(l);
		expect(Date.now() - start).toBeLessThan(5000);
		expect(ok.status, ok.stderr).toBe(0);
		// An edit chained from no recorded body: the chain breaks.
		writeIn(l.backlog!, "audit/2026-12-01/20261201T000002Z-S7-edit.md", renderRecord({
			kind: "edit",
			id: "S7",
			date: "2026-12-01",
			stamp: "2026-12-01T00:00:02Z",
			head: "h",
			body: storyBody("seven again"),
			reason: "r",
			from: "0".repeat(64),
		} as Parameters<typeof renderRecord>[0]));
		const broken = check(l);
		expect(broken.status).toBe(1);
		expect(broken.stderr).toContain("S7");
		spawnSync("rm", [join(l.backlog!, "audit/2026-12-01/20261201T000002Z-S7-edit.md")]);
		expect(check(l).status).toBe(0);
		writeIn(l.backlog!, "AUDIT.md", `${readFileSync(join(l.backlog!, "AUDIT.md"), "utf8")}\nappended\n`);
		const frozen = check(l);
		expect(frozen.status).toBe(1);
		expect(frozen.stderr).toContain("is frozen (S156, law L13), but its SHA-256 is");
		// A fragment that doesn't parse fails it too.
		writeIn(l.backlog!, "AUDIT.md", readFileSync(join(l.backlog!, "AUDIT.md"), "utf8").replace("\nappended\n", ""));
		writeIn(l.backlog!, "audit/2026-12-01/bad-name.md", "x\n");
		expect(check(l).stderr).toContain("a ledger fragment is named");
	});
});

describe("S293: the commit lock", () =>
{
	it("a lock left by a writer that no longer runs is refused at once, naming the command; an unknown holder's names it too", () =>
	{
		const l = fresh();
		const lock = join(l.backlog!, ".git/bt-backlog-commit.lock");
		mkdirSync(lock);
		const dead = spawnSync("node", ["-e", ""]).pid!;
		writeFileSync(join(lock, "pid"), `${dead}\n`);
		const start = Date.now();
		expect(() => commit(l, [fragment(l)])).toThrow(`held by pid ${dead}, which is no longer running; remove it (rm -r ${lock}) and run pnpm backlog:commit again`);
		expect(Date.now() - start).toBeLessThan(5000);
		rmSync(join(lock, "pid"));
		expect(() => withDirLock(lock, () => 0, {
			waitMs: 200,
			tool: "pnpm backlog:commit",
		})).toThrow("if no pnpm backlog:commit is running, remove it");
	}, 10_000);
});

describe("S293: the helpers in process", {
	timeout: HEAVY,
}, () =>
{
	it("commit.ts's CLI: a commit of the named paths, a refusal in today's layout, and the guard", () =>
	{
		const l = fresh();
		const before = remoteCount(l);
		expect(commitMain(["--message", "via main", "--", fragment(l)], l.product, l.env).at(-1)).toBe("backlog: pushed to origin/main");
		expect(remoteCount(l)).toBe(before + 1);
		expect(commitMain(["--no-push", "-m", "local", fragment(l)], l.product, l.env).at(-1)).toBe("1 backlog commits unpushed");
		expect(commitMain(["guard"], l.product, l.env)).toEqual([]);
		expect(() => commitMain(["guard"], l.product, {
			...l.env,
			BT_BACKLOG_TOOL_DEV: undefined,
			BT_STAGE_REF: "refs/heads/no-such",
		})).toThrow(BacklogCommitError);
		// With no backlog checkout found (no records in this tree either) it refuses, naming the clone step (S294).
		expect(() => commitMain([], l.product, {
			...l.env,
			BT_BACKLOG_DIR: undefined,
		})).toThrow(/no backlog checkout to commit to: .*pnpm backlog:clone/);
	});

	it("ledgerBases maps the records' commit to the product commit by its row, else its anchor, else refuses", () =>
	{
		const l = fresh();
		const head = gitIn(l.product, "rev-parse", "HEAD");
		const review = (stamp: string, row: string) => writeIn(l.backlog!, `audit/2026-12-01/${stamp}-backlog-review.md`,
			`## 2026-12-01 — backlog review (\`continue\`)\n\n| Captured (UTC) | \`x\` |\n${row}| Verdict | \`continue\` |\n`);
		expect(ledgerBases(l.product, l.backlog!, "AUDIT.md", "backlog", true)).toEqual({
			records: undefined,
			product: undefined,
		});
		review("20261201T000001Z", `| Product commit | \`${head}\` |\n`);
		commitIn(l.backlog!, "a review");
		const bases = ledgerBases(l.product, l.backlog!, "AUDIT.md", "backlog", true);
		expect(bases.product).toBe(gitIn(l.product, "rev-parse", "--short", head));
		expect(bases.records).toBe(gitIn(l.backlog!, "rev-parse", "--short", "HEAD"));
		review("20261201T000002Z", "");
		commitIn(l.backlog!, "a pre-cut review");
		expect(() => ledgerBases(l.product, l.backlog!, "AUDIT.md", "backlog", true)).toThrow(/names no Product commit and has no anchor/);
		writeIn(l.backlog!, "migration/anchors.tsv", `audit/2026-12-01/20261201T000002Z-backlog-review.md\t${head}\n`);
		expect(readAnchors(l.backlog!).get("audit/2026-12-01/20261201T000002Z-backlog-review.md")).toBe(head);
		expect(ledgerBases(l.product, l.backlog!, "AUDIT.md", "backlog", true).product).toBe(gitIn(l.product, "rev-parse", "--short", head));
		// A product commit this checkout lacks is named in full, for git to report.
		writeIn(l.backlog!, "migration/anchors.tsv", `audit/2026-12-01/20261201T000002Z-backlog-review.md\t${"e".repeat(40)}\n`);
		expect(ledgerBases(l.product, l.backlog!, "AUDIT.md", "backlog", true).product).toBe("e".repeat(40));
		expect(readAnchors(join(l.backlog!, "nowhere")).size).toBe(0);
		expect(explicitProductCommit("| Shipped in | `abcdef1` — x |", "Shipped in")).toBe("abcdef1");
		expect(explicitProductCommit("| Shipped in | the commit that adds this entry |", "Shipped in")).toBeUndefined();
		// Today's layout: one commit for both.
		expect(ledgerBases(l.product, l.product, "docs/v3/AUDIT.md", "backlog", false)).toEqual({
			records: undefined,
			product: undefined,
		});
	});

	it("text-records changes names records as the backlog checkout does, and the fast check reports a missing ledger", () =>
	{
		const l = fresh();
		const body = storyBody("seven");
		const path = "audit/2026-12-01/20261201T000001Z-S7-create.md";
		writeIn(l.backlog!, path, renderRecord({
			kind: "create",
			id: "S7",
			date: "2026-12-01",
			stamp: "2026-12-01T00:00:01Z",
			head: "h",
			body,
			title: "t",
			reason: "r",
		} as Parameters<typeof renderRecord>[0]));
		const old = process.env.BT_AUDIT_LEDGER;
		process.env.BT_AUDIT_LEDGER = join(l.backlog!, "AUDIT.md");
		try
		{
			expect(recordsMain(["changes", path]).trim()).toBe(`A\tS7\t${path}`);
		}
		finally
		{
			if (old === undefined)
			{
				delete process.env.BT_AUDIT_LEDGER;
			}
			else
			{
				process.env.BT_AUDIT_LEDGER = old;
			}
		}
		expect(recordsOnlyProblems(join(l.backlog!, "nowhere/AUDIT.md"))[0]).toContain("is missing");
		expect(recordsOnlyProblems(join(l.backlog!, "AUDIT.md"), FROZEN_SHA256)).toEqual([]);
		expect(recordsOnlyProblems(join(l.backlog!, "AUDIT.md"))[0]).toContain("is frozen (S156, law L13)");
	});
});

describe("S293 AC 8: the helper's other paths", {
	timeout: HEAVY,
}, () =>
{
	it("a default message, an absolute path, an unchanged path, a path git can't add, and a push rejected every time", () =>
	{
		const l = fresh();
		const abs = join(l.backlog!, fragment(l));
		const r = commitBacklog({
			paths: [abs],
			productRoot: l.product,
			env: l.env,
		});
		expect(gitIn(l.backlog!, "log", "-1", "--format=%s")).toBe(`records: ${abs.slice(l.backlog!.length + 1)}`);
		expect(r.pushed).toBe(true);
		expect(commit(l, [abs]).committed).toBeUndefined();
		expect(() => commit(l, ["no/such/file.md"])).toThrow(/no file, index entry or commit in .* holds no\/such\/file\.md/);
		// Every push loses the race: five rejections, then it stops with the count.
		const other = otherClone(l);
		let k = 0;
		const race = `cd ${JSON.stringify(other)} && git pull -q --rebase origin main && echo $(date +%s%N) > race-$RANDOM.txt && git add -A && git -c user.name=o -c user.email=o@e commit -qm race && git push -q origin main`;
		k++;
		expect(() => commit(l, [fragment(l)], {
			env: {
				BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
			},
		})).toThrow(/rejected the push 5 times; the commits stay local \(1 backlog commits unpushed\)/);
		expect(k).toBe(1);
	});
});
