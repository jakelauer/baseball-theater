/**
 * S293's fix rounds: both layouts' edge cases, each a regression test for a finding of its pre-PR review or the change
 * review after it (the IDs in the titles are those reviews'). They run the real tools copied into temporary product
 * and backlog checkouts (backlog-layout-fixture.ts), with bare repositories for origins and no network. They are not
 * in scripts/verify-S293.sh's list, so the grader keeps its 60-second budget; `@bt/backlog-vault#test` runs them.
 */

import { spawnSync } from "node:child_process";
import {
	chmodSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { dirname, join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	commitIn, FROZEN, FROZEN_SHA256, gitIn, inlineLayout, landed, newestRecord, ledgerDate, offDateZone, passingGrader, ROOT, runIn, separateLayout, shellIn, storyBody,
	tmp, writeIn,
} from "./backlog-layout-fixture.ts";
import { commitBacklog } from "./commit.ts";
import { FakeGithub } from "./github-fake.ts";
import { runLiveCheck } from "./live-check.ts";
import { renderRecord } from "./text-records.ts";

/**
 * Each test runs many git and script processes (checklist item 42), measured 2026-12-02 with 2 workers: alone (this
 * file on an idle machine) 0.2–5.5 s each; loaded (this file while the full `@bt/backlog-vault` run used every core,
 * load average about 5) 0.2–6.7 s each. 60 s leaves room for a slower machine or a busier run.
 */
const HEAVY = 60_000;

let layouts: Layout[] = [];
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
const one = (l: Layout): Layout =>
{
	layouts.push(l);
	return l;
};
/** A clone of the backlog's origin, as another worktree's writer would push from. */
function otherClone(l: Layout): string
{
	const root = tmp("bt-edge-other-");
	extra.push(root);
	const dir = join(root, "c");
	gitIn(l.product, "clone", "-q", l.remote!, dir);
	return dir;
}
const remoteCount = (l: Layout) => Number(gitIn(l.remote!, "rev-list", "--count", "main"));
const FRAME = "frame/01 Current baseline.md";
let n = 0;
/** A new valid completion fragment in the backlog checkout; returns its path there. */
function fragment(l: Layout): string
{
	n++;
	const stamp = `2026-12-02T00:00:${String(n).padStart(2, "0")}Z`;
	const path = `audit/2026-12-02/${stamp.replace(/[-:]/g, "")}-S8-completed.md`;
	writeIn(l.backlog!, path, `## 2026-12-02 — S8 completed\n\n| Captured (UTC) | \`${stamp}\` |\n`);
	return path;
}
const commit = (l: Layout, paths: string[], env: Record<string, string | undefined> = {}, noPush = false) => commitBacklog({
	message: "m",
	paths,
	productRoot: l.product,
	env: {
		...l.env,
		...env,
	},
	noPush,
});
/** A review entry written by hand into `dir`'s audit folder (as audit.sh writes one, without a Product commit row). */
function handReview(dir: string, stamp: string, kind: "backlog" | "parity" = "backlog"): void
{
	const heading = kind === "backlog" ? "backlog review" : "doc parity review";
	writeIn(dir, `audit/${stamp.slice(0, 10)}/${stamp.replace(/[-:]/g, "")}-${kind}-review.md`,
		`## ${stamp.slice(0, 10)} — ${heading} (\`continue\`)\n\n| | |\n|---|---|\n| Captured (UTC) | \`${stamp}\` |\n| Verdict | \`continue\` |\n`);
}
/** A text record for `id` in `dir`'s audit folder (create, or a snapshot recording done); returns its path there. */
function textRecord(dir: string, kind: "create" | "snapshot", id: string, stamp: string, body: string): string
{
	const path = `audit/${stamp.slice(0, 10)}/${stamp.replace(/[-:]/g, "")}-${id}-${kind}.md`;
	writeIn(dir, path, renderRecord({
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
			status: "done",
			record: "x",
		}),
	} as Parameters<typeof renderRecord>[0]));
	return path;
}
/** A grader for `id` in the product checkout (committed by the caller) running `body` before its one check. */
function grader(l: Layout, id: string, body: string): void
{
	writeIn(l.product, `scripts/verify-${id}.sh`, `#!/usr/bin/env bash\ncd "$(dirname "$0")/.."\n${body}\nsource scripts/lib/checks.sh\ncheck 1 "it holds"\nreport "verify-${id}"\nexit $?\n`);
	chmodSync(join(l.product, `scripts/verify-${id}.sh`), 0o755);
}
/** S9 ready to finish in the separate layout: its create record, a grader running `body`, the product committed. */
function readyS9(l: Layout, body = ""): void
{
	gitIn(l.product, "remote", "add", "origin", "https://github.com/o/r.git");
	grader(l, "S9", body);
	commitIn(l.product, "S9's code");
	writeIn(l.product, "../s9.md", `${storyBody("nine")}\n**Baseline:** S9 shipped.\n`);
	expect(runIn(l, "bash", ["scripts/audit.sh", "create", "S9", "--title", "t", "--body-file", join(l.product, "../s9.md"), "--reason", "r"]).status).toBe(0);
}
/** A race hook pushing a new commit from `other` before every push, so each is rejected. */
const alwaysRace = (other: string) => `cd ${JSON.stringify(other)} && git pull -q --rebase origin main && date +%s%N > race-$(date +%s%N).txt && git add -A `
	+ "&& git -c user.name=o -c user.email=o@e commit -qm race && git push -q origin main";

describe("C2: the commit helper never leaves a commit in the shared checkout's way", {
	timeout: HEAVY,
}, () =>
{
	it("C2 (PR1-4): a conflict on a retry's rebase still sets this call's (rebased) commit aside", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		// Another writer's unrelated entry first, so attempt 1's rebase gives our commit a new sha.
		writeIn(other, "audit/2026-12-02/20261202T010000Z-S7-completed.md", "## 2026-12-02 — S7 completed\n\n| Captured (UTC) | `2026-12-02T01:00:00Z` |\n");
		commitIn(other, "unrelated");
		gitIn(other, "push", "-q", "origin", "main");
		const marker = join(other, "../raced");
		// Just before attempt 1's push, the other writer pushes a same-line edit of the note we edit.
		const race = `[ -e ${JSON.stringify(marker)} ] || { touch ${JSON.stringify(marker)}; cd ${JSON.stringify(other)} && printf '## Current baseline\\n\\nTheirs.\\n' > ${JSON.stringify(FRAME)} && git -c user.name=o -c user.email=o@e commit -qam theirs && git push -q origin main; }`;
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nOurs.\n");
		expect(() => commit(l, [FRAME], {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
		})).toThrow(/conflicts in frame\/01 Current baseline\.md: the rebase was aborted, and your commit was set aside as set-aside\//);
		// The checkout's HEAD is the unrelated entry (origin/main before the same-line edit): ours is off the line.
		expect(gitIn(l.backlog!, "log", "-1", "--format=%s")).toBe("unrelated");
		const before = remoteCount(l);
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
		expect(remoteCount(l)).toBe(before + 1);
	});

	it("C2 (PR1-5): an earlier unpushed commit that conflicts is named, with a command that keeps it", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nOurs, waiting.\n");
		commit(l, [FRAME], {}, true);
		const waiting = gitIn(l.backlog!, "rev-parse", "HEAD");
		writeIn(other, FRAME, "## Current baseline\n\nTheirs.\n");
		commitIn(other, "theirs");
		gitIn(other, "push", "-q", "origin", "main");
		let message = "";
		try
		{
			commit(l, [fragment(l)]);
		}
		catch (error)
		{
			message = (error as Error).message;
		}
		expect(message).toContain(`an earlier unpushed commit, ${waiting.slice(0, 7)}`);
		expect(message).toContain("your commit waits behind it");
		// Nothing moved.
		expect(gitIn(l.backlog!, "rev-parse", "HEAD~1")).toBe(waiting);
		// The printed command, run as printed, keeps the earlier commit on a branch and takes it out of the line.
		const command = /keep it and take it out of the line with (.+?), redo its edit/.exec(message)?.[1];
		expect(command).toBeDefined();
		const ran = spawnSync("bash", ["-c", command!], {
			encoding: "utf8",
			env: {
				...process.env,
				...l.env,
			},
		});
		expect(ran.status, ran.stderr).toBe(0);
		expect(gitIn(l.backlog!, "show", `set-aside/${waiting.slice(0, 7)}:${FRAME}`)).toContain("Ours, waiting.");
		expect(commit(l, []).pushed).toBe(true);
	});

	it("C3: an uncommitted edit in the shared checkout doesn't block a writer, and stays", () =>
	{
		const l = one(separateLayout());
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nHalf-written by hand.\n");
		const before = remoteCount(l);
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
		expect(remoteCount(l)).toBe(before + 1);
		expect(readFileSync(join(l.backlog!, FRAME), "utf8")).toContain("Half-written by hand.");
	});

	it("C3: an uncommitted edit that can't be put back after the rebase is named, in the stash", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		writeIn(other, FRAME, "## Current baseline\n\nTheirs.\n");
		commitIn(other, "theirs");
		gitIn(other, "push", "-q", "origin", "main");
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nMine, by hand.\n");
		const warned: string[] = [];
		const r = commitBacklog({
			message: "m",
			paths: [fragment(l)],
			productRoot: l.product,
			env: l.env,
			warn: (m) => warned.push(m),
		});
		expect(r.pushed).toBe(true);
		// Said once, at once, through warn (DOC 7: not again among the outcome's messages).
		expect(warned.join("\n")).toContain("could not be put back after the rebase, so those files hold the committed text (or are gone, where the other side deleted them); "
			+ "the edits are now only in its stash");
		expect(warned.join("\n")).toContain(FRAME);
		expect(r.messages.join("\n")).not.toContain("could not be put back");
		expect(gitIn(l.backlog!, "stash", "list")).not.toBe("");
		// COR1: no unmerged file or conflict marker is left for every reader, and the next writer pushes.
		expect(gitIn(l.backlog!, "diff", "--name-only", "--diff-filter=U")).toBe("");
		expect(readFileSync(join(l.backlog!, FRAME), "utf8")).not.toContain("<<<<<<<");
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
	});

	it("COR1 (R2-PR2): unmerged files left by a conflicting stash pop are named, and the commit waiting is pushed once they are resolved", () =>
	{
		const l = one(separateLayout());
		commit(l, [fragment(l)], {}, true);
		// A hand edit stashed, a different committed edit of the same note, then a pop that conflicts: real unmerged entries.
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nStashed.\n");
		gitIn(l.backlog!, "stash", "push", "-q");
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nCommitted.\n");
		commit(l, [FRAME], {}, true);
		spawnSync("git", ["stash", "pop"], {
			cwd: l.backlog!,
		});
		expect(gitIn(l.backlog!, "diff", "--name-only", "--diff-filter=U")).toBe(FRAME);
		expect(() => commit(l, [])).toThrow(`the backlog checkout has unmerged files, ${FRAME}, so nothing was pushed: resolve them`);
		expect(() => commit(l, [])).toThrow("then run pnpm backlog:commit, which pushes the commit waiting");
		expect(() => commit(l, [])).toThrow("if they came from a stash pop, the edit may be in");
		const before = remoteCount(l);
		gitIn(l.backlog!, "checkout", "HEAD", "--", FRAME);
		expect(commit(l, []).pushed).toBe(true);
		expect(remoteCount(l)).toBe(before + 2);
	});

	it("COR4: a set-aside git refuses says the commit is still HEAD, never that it was set aside", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		writeIn(other, "audit/2026-12-02/20261202T020000Z-S7-completed.md", "## 2026-12-02 — S7 completed\n\n| Captured (UTC) | `2026-12-02T02:00:00Z` |\n");
		commitIn(other, "unrelated");
		gitIn(other, "push", "-q", "origin", "main");
		const marker = join(other, "../raced");
		// Before attempt 1's push: the other writer's same-line edit, and a hand edit of the same note in our checkout.
		const race = `[ -e ${JSON.stringify(marker)} ] || { touch ${JSON.stringify(marker)}; printf 'Edited by hand.\\n' > ${JSON.stringify(join(l.backlog!, FRAME))}; `
			+ `cd ${JSON.stringify(other)} && printf '## Current baseline\\n\\nTheirs.\\n' > ${JSON.stringify(FRAME)} && git -c user.name=o -c user.email=o@e commit -qam theirs && git push -q origin main; }`;
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nOurs.\n");
		expect(() => commit(l, [FRAME], {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
		})).toThrow(new RegExp("^rebasing onto origin/main conflicts in frame/01 Current baseline\\.md, but your commit could not be set aside: "
			+ "git reset --keep refused .* so it is still HEAD"));
		expect(gitIn(l.backlog!, "log", "-1", "--format=%s")).toBe("m");
		// COR-N1: the branch it made is gone again, so a later printed `git branch set-aside/<sha>` works.
		expect(gitIn(l.backlog!, "branch", "--list", "set-aside/*")).toBe("");
	});

	it("COR-M1: a hand edit the other side deleted, and a second hand edit, end up only in the stash; the next writer pushes", () =>
	{
		const l = one(separateLayout());
		const NOTE = "frame/02 Notes.md";
		writeIn(l.backlog!, NOTE, "## Notes\n\nCommitted.\n");
		commit(l, [NOTE]);
		const other = otherClone(l);
		gitIn(other, "rm", "-q", NOTE);
		commitIn(other, "notes removed");
		gitIn(other, "push", "-q", "origin", "main");
		writeIn(l.backlog!, NOTE, "## Notes\n\nEdited by hand.\n");
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nAlso edited by hand.\n");
		const warned: string[] = [];
		const r = commitBacklog({
			message: "m",
			paths: [fragment(l)],
			productRoot: l.product,
			env: l.env,
			warn: (m) => warned.push(m),
		});
		expect(r.pushed).toBe(true);
		expect(gitIn(l.backlog!, "diff", "--name-only", "--diff-filter=U")).toBe("");
		expect(gitIn(l.backlog!, "status", "--porcelain", "--untracked-files=no")).toBe("");
		expect(existsSync(join(l.backlog!, NOTE))).toBe(false);
		expect(gitIn(l.backlog!, "stash", "show", "--name-only", "stash@{0}").split("\n").sort()).toEqual([FRAME, NOTE].sort());
		expect(warned.join("\n")).toContain("the edits are now only in its stash");
		expect(warned.join("\n")).toContain("(or are gone, where the other side deleted them)");
		expect(r.messages.join("\n")).not.toContain("could not be put back");
		expect(commit(l, [fragment(l)]).pushed).toBe(true);
	});

	/**
	 * A `git` on PATH (for commit.ts's own git calls only, through its env) that runs the real git, and around the pull's
	 * `rebase --autostash` (a fetch, then that rebase, since S295) runs `around` with the real git's path in $REAL:
	 * "before" stands in for a git that keeps its autostash with no unmerged file, "after" for another process pushing
	 * to the shared stash while the pull ran.
	 */
	function gitShim(l: Layout, when: "before" | "after", around: string, after = ""): Record<string, string>
	{
		const real = spawnSync("bash", ["-c", "command -v git"], {
			encoding: "utf8",
		}).stdout.trim();
		const bin = join(dirname(l.product), "shim-bin");
		writeIn(bin, "git", `#!/usr/bin/env bash
REAL=${JSON.stringify(real)}
case " $* " in
  *" rebase --autostash "*)
    ${when === "before" ? `{ ${around}; } >/dev/null 2>&1; "$REAL" "$@"; rc=$?` : `"$REAL" "$@"; rc=$?; [ $rc -eq 0 ] && { ${around}; } >/dev/null 2>&1`}
    ${after === "" ? "" : `[ $rc -eq 0 ] && { ${after}; } >/dev/null 2>&1`}
    exit $rc ;;
esac
exec "$REAL" "$@"
`);
		chmodSync(join(bin, "git"), 0o755);
		return {
			PATH: `${bin}:${process.env.PATH}`,
		};
	}
	const OTHER = "frame/03 Other.md";
	const STAGED = "frame/04 New.md";
	/** Our hand edit of the baseline note and a staged new note, with another writer's unrelated entry upstream (so the pull rebases). */
	function handEditsAndUpstream(l: Layout): void
	{
		writeIn(l.backlog!, OTHER, "## Other\n\nCommitted.\n");
		commit(l, [OTHER]);
		const other = otherClone(l);
		writeIn(other, "audit/2026-12-02/20261202T030000Z-S7-completed.md", "## 2026-12-02 — S7 completed\n\n| Captured (UTC) | `2026-12-02T03:00:00Z` |\n");
		commitIn(other, "unrelated");
		gitIn(other, "push", "-q", "origin", "main");
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nEdited by hand.\n");
		writeIn(l.backlog!, STAGED, "## New\n\nStaged by hand.\n");
		gitIn(l.backlog!, "add", STAGED);
	}
	const commitWarned = (l: Layout, env: Record<string, string> = {}) =>
	{
		const warned: string[] = [];
		const r = commitBacklog({
			message: "m",
			paths: [fragment(l)],
			productRoot: l.product,
			env: {
				...l.env,
				...env,
			},
			warn: (m) => warned.push(m),
		});
		return {
			r,
			warned,
		};
	};
	/** Both hand edits survived: the baseline note's text, and the staged note on disk and in the index. */
	function editsSurvive(l: Layout): void
	{
		expect(readFileSync(join(l.backlog!, FRAME), "utf8")).toContain("Edited by hand.");
		expect(readFileSync(join(l.backlog!, STAGED), "utf8")).toContain("Staged by hand.");
		expect(gitIn(l.backlog!, "diff", "--cached", "--name-only")).toContain(STAGED);
	}

	it("review of db981238: a stash entry already there, and hand edits that pop cleanly, are left alone", () =>
	{
		const l = one(separateLayout());
		handEditsAndUpstream(l);
		// Someone's earlier stash entry, made before this call.
		writeIn(l.backlog!, OTHER, "## Other\n\nStashed earlier.\n");
		gitIn(l.backlog!, "stash", "push", "-q", "-m", "earlier", "--", OTHER);
		const { r, warned } = commitWarned(l);
		expect(r.pushed).toBe(true);
		expect(warned).toEqual([]);
		editsSurvive(l);
		expect(gitIn(l.backlog!, "stash", "list", "--format=%s").split("\n")).toHaveLength(1);
	});

	it("review of db981238: another process's stash push during the pull, after a clean pop, is no kept autostash", () =>
	{
		const l = one(separateLayout());
		handEditsAndUpstream(l);
		const shim = gitShim(l, "after", `printf 'foreign\\n' >> ${JSON.stringify(OTHER)} && "$REAL" -c core.hooksPath=/dev/null stash push -q -m foreign -- ${JSON.stringify(OTHER)}`);
		const { r, warned } = commitWarned(l, shim);
		expect(r.pushed).toBe(true);
		expect(warned).toEqual([]);
		editsSurvive(l);
		expect(gitIn(l.backlog!, "stash", "list", "--format=%s")).toContain("foreign");
	});

	it("an autostash kept with no unmerged file is only warned about, naming its entry: nothing is reset", () =>
	{
		const l = one(separateLayout());
		handEditsAndUpstream(l);
		// A git that keeps the autostash back without leaving an unmerged file (stashed at the tip, never popped), with
		// part of it in the working tree afterwards: a staged file a reset would drop.
		const PARTIAL = "frame/05 Partial.md";
		const shim = gitShim(l, "before", "\"$REAL\" -c core.hooksPath=/dev/null stash push -q -m kept-autostash",
			`printf 'partly back\\n' > ${JSON.stringify(PARTIAL)} && "$REAL" -c core.hooksPath=/dev/null add -- ${JSON.stringify(PARTIAL)}`);
		const { r, warned } = commitWarned(l, shim);
		expect(r.pushed).toBe(true);
		expect(warned.join("\n")).toContain("they are safe in its stash, stash@{0}");
		expect(warned.join("\n")).toContain("the working tree may hold part of them; nothing was reset");
		expect(readFileSync(join(l.backlog!, PARTIAL), "utf8")).toContain("partly back");
		expect(gitIn(l.backlog!, "diff", "--cached", "--name-only")).toContain(PARTIAL);
		expect(gitIn(l.backlog!, "stash", "show", "--name-only", "stash@{0}").split("\n").sort()).toEqual([FRAME, STAGED].sort());
	});

	it("a pull that rebases nothing, then another process's stash push after a clean pop: nothing is reset", () =>
	{
		const l = one(separateLayout());
		// No upstream change: the pull rebases nothing, so HEAD stays at the tip the foreign stash is made on.
		writeIn(l.backlog!, OTHER, "## Other\n\nCommitted.\n");
		commit(l, [OTHER]);
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nEdited by hand.\n");
		writeIn(l.backlog!, STAGED, "## New\n\nStaged by hand.\n");
		gitIn(l.backlog!, "add", STAGED);
		const shim = gitShim(l, "after", `printf 'foreign\\n' >> ${JSON.stringify(OTHER)} && "$REAL" -c core.hooksPath=/dev/null stash push -q -m foreign -- ${JSON.stringify(OTHER)}`);
		const { r, warned } = commitWarned(l, shim);
		expect(r.pushed).toBe(true);
		editsSurvive(l);
		expect(warned.join("\n")).not.toContain("are now only in");
		expect(gitIn(l.backlog!, "stash", "list", "--format=%s")).toContain("foreign");
	});

	it("COR-N2: a commit that can't be put back after the check fails without it too stays on its branch", () =>
	{
		const l = one(separateLayout());
		const before = remoteCount(l);
		// The fast check fails twice; on its second run it edits a tracked file this call's commit changes (the baseline
		// note), so putting the commit back with `reset --keep` refuses.
		const count = join(l.product, "../check-calls");
		const good = fragment(l);
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nOurs.\n");
		writeIn(l.product, "scripts/backlog-vault/cli.ts", `import { appendFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
const n = existsSync(${JSON.stringify(count)}) ? Number(readFileSync(${JSON.stringify(count)}, "utf8")) + 1 : 1;
writeFileSync(${JSON.stringify(count)}, String(n));
if (n === 2) appendFileSync(${JSON.stringify(join(l.backlog!, FRAME))}, "edited during the check\\n");
console.error("the records are inconsistent: (a stub)");
process.exit(1);
`);
		let message = "";
		try
		{
			commit(l, [good, FRAME]);
		}
		catch (error)
		{
			message = (error as Error).message;
		}
		expect(message).toContain("the fast check fails without your commit too, so nothing was pushed, and your commit is kept as set-aside/");
		const branch = gitIn(l.backlog!, "branch", "--list", "set-aside/*", "--format=%(refname:short)");
		expect(branch).not.toBe("");
		expect(gitIn(l.backlog!, "show", "--name-only", "--format=", branch).split("\n").sort()).toEqual([FRAME, good].sort());
		expect(remoteCount(l)).toBe(before);
	});

	it("DOC 5: a set-aside refused after a failed fast check still shows the check's output", () =>
	{
		const l = one(separateLayout());
		// The fast check fails, and dirties the baseline note this call commits, so setting the commit aside refuses.
		writeIn(l.product, "scripts/backlog-vault/cli.ts", `import { appendFileSync } from "node:fs";
appendFileSync(${JSON.stringify(join(l.backlog!, FRAME))}, "edited during the check\\n");
console.error("the records are inconsistent: (a stub's finding)");
process.exit(1);
`);
		writeIn(l.backlog!, FRAME, "## Current baseline\n\nOurs.\n");
		expect(() => commit(l, [FRAME])).toThrow(/^the fast check failed with your commit, but your commit could not be set aside: [\s\S]*\(a stub's finding\)/);
	});

	it("T-R1: a fast check that fails without this call's commit too restores it: both commits wait, nothing set aside", () =>
	{
		const l = one(separateLayout());
		const before = remoteCount(l);
		writeIn(l.backlog!, "audit/2026-12-02/bad-name.md", "x\n");
		commit(l, ["audit/2026-12-02/bad-name.md"], {}, true);
		const good = fragment(l);
		expect(() => commit(l, [good])).toThrow("the fast check fails without your commit too");
		expect(gitIn(l.backlog!, "log", "--format=%s", "origin/main..HEAD").split("\n")).toEqual(["m", "m"]);
		expect(gitIn(l.backlog!, "show", "--name-only", "--format=", "HEAD")).toBe(good);
		expect(gitIn(l.backlog!, "branch", "--list", "set-aside/*")).toBe("");
		expect(remoteCount(l)).toBe(before);
	});
});

describe("C3: audit.sh says what state a failed commit left its entry in", {
	timeout: HEAVY,
}, () =>
{
	const reviewArgs = ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"];

	it("committed but not pushed, when every push is rejected", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		const race = `cd ${JSON.stringify(other)} && git pull -q --rebase origin main && date +%s%N > race-$(date +%s%N).txt && git add -A && git -c user.name=o -c user.email=o@e commit -qm race && git push -q origin main`;
		const r = runIn(l, "bash", reviewArgs, {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
		});
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("is committed in the backlog checkout but not pushed: commit.ts's message above says what blocks the push; once that is fixed, "
			+ "pnpm backlog:commit pushes it (don't run audit.sh again");
	});

	it("set aside, when another writer pushed the same path", () =>
	{
		const l = one(separateLayout());
		const other = otherClone(l);
		const marker = join(other, "../raced");
		const race = `[ -e ${JSON.stringify(marker)} ] || { touch ${JSON.stringify(marker)}; f="$(git -C ${JSON.stringify(l.backlog!)} show --name-only --format= HEAD | head -1)"; `
			+ `cd ${JSON.stringify(other)} && mkdir -p "$(dirname "$f")" && echo different > "$f" && git add -A && git -c user.name=o -c user.email=o@e commit -qm same-path && git push -q origin main; }`;
		const r = runIn(l, "bash", reviewArgs, {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
		});
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("was set aside on a set-aside/ branch: bring it back as the message above says, or fix the cause and run audit.sh again");
		expect(r.stderr).toMatch(/to bring it back: git -C \S+ checkout set-aside\/\w+ -- "audit\//);
	});

	it("not committed, when git can't add it", () =>
	{
		const l = one(separateLayout());
		writeFileSync(join(l.backlog!, ".git/index.lock"), "");
		const r = runIn(l, "bash", reviewArgs);
		expect(r.status).toBe(2);
		expect(r.stderr).toMatch(/audit: wrote .*-backlog-review\.md but could not commit it to the backlog checkout/);
		expect(r.stderr).toContain("(don't run audit.sh again, which would write a second entry)");
	});

	/** S7 created in the backlog, and the fixture's github.ts answering adopt-body itself (re-exporting the real module). */
	function adoptable(l: Layout): void
	{
		textRecord(l.backlog!, "create", "S7", "2026-12-02T00:00:01Z", storyBody("seven"));
		commitIn(l.backlog!, "S7");
		gitIn(l.backlog!, "push", "-q", "origin", "main");
		const vault = join(l.product, "scripts/backlog-vault");
		writeFileSync(join(vault, "github-real.ts"), readFileSync(join(vault, "github.ts"), "utf8"));
		writeIn(l.product, "../edited.md", storyBody("seven, as the owner edited it"));
		writeFileSync(join(vault, "github.ts"), `export * from "./github-real.ts";
import { copyFileSync } from "node:fs";
import { isRunDirectly } from "./run-directly.ts";
if (isRunDirectly(import.meta.url))
{
	const [command, ...rest] = process.argv.slice(2);
	if (command === "adopt-body")
	{
		copyFileSync(${JSON.stringify(join(l.product, "../edited.md"))}, rest[rest.indexOf("--out") + 1]!);
		console.log("7");
	}
}
`);
	}
	const adopt = (l: Layout, extra: Record<string, string> = {}) => runIn(l, "bash", ["scripts/audit.sh", "edit", "S7", "--adopt", "--reason", "owner: keep my wording"], extra);
	const applied = /once it is pushed, post its Applied comment: node scripts\/backlog-vault\/github\.ts applied S7 \S+-S7-edit\.md/;

	it("DOC 8: an adopted edit whose commit fails names the Applied comment's command for after the push", () =>
	{
		const l = one(separateLayout());
		adoptable(l);
		writeFileSync(join(l.backlog!, ".git/index.lock"), "");
		const r = adopt(l);
		expect(r.status).toBe(2);
		expect(r.stderr).toMatch(applied);
		// Not committed, the entry is still there: a rerun would record the edit again, so no rerun is offered.
		expect(r.stderr).not.toContain("(a rerun of audit.sh edit --adopt posts it itself)");
	});

	it("change review 4: an adopted edit that was set aside offers the rerun, which posts the comment itself", () =>
	{
		const l = one(separateLayout());
		adoptable(l);
		const other = otherClone(l);
		const marker = join(other, "../raced");
		const race = `[ -e ${JSON.stringify(marker)} ] || { touch ${JSON.stringify(marker)}; f="$(git -C ${JSON.stringify(l.backlog!)} show --name-only --format= HEAD | head -1)"; `
			+ `cd ${JSON.stringify(other)} && git pull -q --rebase origin main && mkdir -p "$(dirname "$f")" && echo different > "$f" && git add -A `
			+ "&& git -c user.name=o -c user.email=o@e commit -qm same-path && git push -q origin main; }";
		const r = adopt(l, {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: race,
		});
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("was set aside on a set-aside/ branch");
		expect(r.stderr).toMatch(applied);
		expect(r.stderr).toContain("(a rerun of audit.sh edit --adopt posts it itself)");
	});

	it("change review 4: a backfill whose commit fails is not told to rerun (only a completion removes its entry first)", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		writeFileSync(join(l.backlog!, ".git/index.lock"), "");
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--backfill", "--commit", "HEAD", "--no-verify"]);
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("(don't run audit.sh again, which would write a second entry)");
		expect(r.stderr).not.toContain("or run audit.sh story again");
	});

	it("change review 4: a V item's ledger beside AUDIT.md never rebuilds AUDIT.md's index", () =>
	{
		const l = one(inlineLayout());
		expect(runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"]).status).toBe(0);
		expect(runIn(l, "node", ["scripts/backlog-vault/cli.ts", "build", "--quiet"]).status).toBe(0);
		const index = join(l.product, "docs/v3/audit.jsonl");
		const real = readFileSync(index, "utf8");
		expect(real).toContain("backlog review");
		writeIn(l.product, "docs/v3/VAULT-MIGRATION-AUDIT.md", FROZEN);
		const r = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "build", "--quiet"], {
			BT_AUDIT_LEDGER: "docs/v3/VAULT-MIGRATION-AUDIT.md",
		});
		expect(r.status, r.stderr).toBe(0);
		expect(r.stderr).toContain("whose index this run must not rebuild, so no audit.jsonl is built");
		expect(readFileSync(index, "utf8")).toBe(real);
	});
});

describe("C5 / PR2-1: a ledger outside the backlog checkout is read as today's layout reads it", {
	timeout: HEAVY,
}, () =>
{
	it("audit.sh writes a temporary ledger's entry beside it and never touches the backlog", () =>
	{
		const l = one(separateLayout());
		const copy = tmp("bt-edge-ledger-");
		extra.push(copy);
		writeIn(copy, "AUDIT.md", FROZEN);
		const before = remoteCount(l);
		const r = runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"], {
			BT_AUDIT_LEDGER: join(copy, "AUDIT.md"),
			BT_BACKLOG_TOOL_DEV: undefined,
		});
		expect(r.status, r.stderr).toBe(0);
		expect(spawnSync("find", [join(copy, "audit"), "-name", "*-backlog-review.md"], {
			encoding: "utf8",
		}).stdout.trim()).not.toBe("");
		expect(remoteCount(l)).toBe(before);
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("");
	});

	it("the debt scripts read a product ledger's record drift from the product, and shipping_commit its adding commit", () =>
	{
		const l = one(separateLayout());
		writeIn(l.product, "docs/v3/AUDIT.md", FROZEN);
		handReview(join(l.product, "docs/v3"), "2026-12-02T00:00:01Z");
		handReview(join(l.product, "docs/v3"), "2026-12-02T00:00:01Z", "parity");
		writeIn(l.product, "docs/v3/audit/2026-12-02/20261202T000002Z-S9-completed.md", "## 2026-12-02 — S9 completed\n\n| Captured (UTC) | `2026-12-02T00:00:02Z` |\n| Shipped in | the commit that adds this entry |\n");
		const added = commitIn(l.product, "a review and S9's entry, in the product's own ledger");
		writeIn(l.product, "docs/v3/audit/2026-12-02/20261202T000003Z-S7-create.md", (() =>
		{
			const r = runIn(l, "node", ["scripts/backlog-vault/text-records.ts", "render", "create", "S7", "--stamp", "2026-12-02T00:00:03Z", "--date", "2026-12-02", "--head", "h",
				"--body-file", (writeIn(l.product, "../s7.md", storyBody("seven")), join(l.product, "../s7.md")), "--title", "t", "--reason", "r"]);
			expect(r.status, r.stderr).toBe(0);
			return r.stdout;
		})());
		commitIn(l.product, "S7 created after the review");
		const own = {
			BT_AUDIT_LEDGER: "docs/v3/AUDIT.md",
		};
		// parity-debt.sh reads what has landed on origin/stage (S308 AC 2): these commits have.
		landed(l);
		const debt = runIn(l, "bash", ["scripts/review-debt.sh", "--json"], own);
		expect(debt.stdout, debt.stderr).toContain("\"inserted\"");
		expect(debt.stdout).toContain("\"S7\"");
		const parity = runIn(l, "bash", ["scripts/parity-debt.sh", "--json"], own);
		expect(parity.status, parity.stderr).not.toBe(2);
		expect(JSON.parse(parity.stdout).events).toEqual(expect.arrayContaining([expect.objectContaining({
			kind: "inserted",
			id: "S7",
		})]));
		const ship = shellIn(l, "source scripts/lib/reverify.sh; shipping_commit docs/v3/AUDIT.md S9", own);
		expect(ship.stderr).toBe("");
		expect(added.startsWith(ship.stdout.trim())).toBe(true);
		expect(ship.stdout.trim().length).toBeGreaterThan(6);
	});
});

describe("C6: answers and skip --commit name a commit the entry can stand on", {
	timeout: HEAVY,
}, () =>
{
	it("refuses a product commit not in HEAD and one in neither checkout; names a records-only commit from the backlog", () =>
	{
		const l = one(separateLayout());
		// Local and UTC dates disagree whatever the hour (#938); the review's heading date is the UTC one (#948).
		const zone = offDateZone();
		l.env.TZ = zone;
		expect(runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"]).status).toBe(0);
		const today = ledgerDate();
		gitIn(l.product, "checkout", "-q", "-b", "side");
		writeIn(l.product, "side.txt", "side\n");
		const side = commitIn(l.product, "a change on a side branch");
		gitIn(l.product, "checkout", "-q", "stage");
		const records = gitIn(l.backlog!, "rev-parse", "HEAD");
		const recordsSubject = gitIn(l.backlog!, "log", "-1", "--format=%s");
		for (const mode of [["skip", "parity"], ["answers", "backlog", "--review", today]])
		{
			const run = (c: string) => runIn(l, "bash", ["scripts/audit.sh", ...mode, "--answers", "owner: no", "--commit", c]);
			const sideRun = run(side);
			expect(sideRun.status, mode[0]).toBe(2);
			expect(sideRun.stderr).toContain(`${side} is not in this checkout's HEAD`);
			const none = run("deadbeefdeadbeef");
			expect(none.status, mode[0]).toBe(2);
			expect(none.stderr).toContain("is in neither the product checkout nor the backlog checkout (git fetch origin, or pnpm backlog:pull)");
			const ok = run(records);
			expect(ok.status, `${mode[0]}: ${ok.stderr}`).toBe(0);
			const kind = mode[0] === "skip" ? "skip" : "answers";
			const text = readFileSync(join(l.backlog!, newestRecord(l, mode[1]!, kind)!), "utf8");
			expect(text).toContain(`\`${records.slice(0, 7)}`);
			expect(text).toContain(recordsSubject);
			expect(run("HEAD").status, mode[0]).toBe(0);
		}
	});
});

describe("C13 / PR1-1: a re-verification in the separate layout", {
	timeout: HEAVY,
}, () =>
{
	it("names its snapshot as the backlog checkout does, and runs the grader without the resolver's BT_AUDIT_LEDGER", () =>
	{
		const l = one(separateLayout());
		gitIn(l.product, "remote", "add", "origin", "https://github.com/o/r.git");
		writeIn(l.product, "scripts/verify-S9.sh", "#!/usr/bin/env bash\ncd \"$(dirname \"$0\")/..\"\necho \"ledger=${BT_AUDIT_LEDGER-unset} layout=${BT_BACKLOG_LAYOUT-unset}\"\nsource scripts/lib/checks.sh\ncheck 1 \"it holds\"\nreport \"verify-S9\"\nexit $?\n");
		chmodSync(join(l.product, "scripts/verify-S9.sh"), 0o755);
		commitIn(l.product, "S9's code");
		writeIn(l.product, "../s9.md", storyBody("nine"));
		expect(runIn(l, "bash", ["scripts/audit.sh", "create", "S9", "--title", "t", "--body-file", join(l.product, "../s9.md"), "--reason", "r"]).status).toBe(0);
		const done = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"]);
		expect(done.status, done.stderr).toBe(0);
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--reverify", "--no-verify"], {
			BT_REVERIFY_NO_INSTALL: "1",
		});
		expect(r.status, r.stderr + r.stdout).toBe(0);
		const entry = readFileSync(join(l.backlog!, newestRecord(l, "S9", "reverified")!), "utf8");
		expect(entry).toMatch(/\| Snapshot \| `audit\/[0-9-]+\/[0-9TZ]+-S9-snapshot\.md` — SHA-256/);
		expect(entry).toContain("ledger=unset layout=unset");
	});

	it("keeps a caller's own ledger for the grader (today's layout, a copy's ledger)", () =>
	{
		const l = one(inlineLayout());
		passingGrader(l, "S9");
		writeIn(l.product, "scripts/verify-S9.sh", "#!/usr/bin/env bash\ncd \"$(dirname \"$0\")/..\"\necho \"ledger=${BT_AUDIT_LEDGER-unset}\"\nsource scripts/lib/checks.sh\ncheck 1 \"it holds\"\nreport \"verify-S9\"\nexit $?\n");
		chmodSync(join(l.product, "scripts/verify-S9.sh"), 0o755);
		writeIn(l.product, "copy/AUDIT.md", FROZEN);
		commitIn(l.product, "S9's code and a copy ledger");
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"], {
			BT_AUDIT_LEDGER: join(l.product, "copy/AUDIT.md"),
		});
		expect(r.status, r.stderr).toBe(0);
		const frag = spawnSync("find", [join(l.product, "copy/audit"), "-name", "*-S9-completed.md"], {
			encoding: "utf8",
		}).stdout.trim();
		expect(readFileSync(frag, "utf8")).toContain(`ledger=${join(l.product, "copy/AUDIT.md")}`);
	});
});

describe("readers and the clone (C11, K5, K7, K8)", {
	timeout: HEAVY,
}, () =>
{
	/** A backlog origin holding only a README (before S294's cut), cloned into the product's .backlog. */
	function earlyBacklog(l: Layout): string
	{
		const root = tmp("bt-edge-early-");
		extra.push(root);
		const remote = join(root, "early.git");
		gitIn(root, "init", "-q", "--bare", "-b", "main", remote);
		const seed = join(root, "seed");
		gitIn(root, "clone", "-q", remote, seed);
		gitIn(seed, "checkout", "-q", "-b", "main");
		writeIn(seed, "README.md", "the backlog, before the cut\n");
		commitIn(seed, "readme");
		gitIn(seed, "push", "-q", "-u", "origin", "main");
		gitIn(l.product, "clone", "-q", remote, join(l.product, ".backlog"));
		return seed;
	}

	it("C11: build and search say once that an early .backlog is passed over", () =>
	{
		const l = one(inlineLayout());
		earlyBacklog(l);
		const count = (s: string) => s.split("holds no AUDIT.md").length - 1;
		const build = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "build"]);
		expect(build.status, build.stderr).toBe(0);
		expect(count(build.stderr)).toBe(1);
		const search = runIn(l, "node", ["scripts/backlog-vault/search.ts", "next", "1"]);
		expect(count(search.stderr), search.stderr).toBe(1);
	});

	it("K5: pull updates an early .backlog, which the tools find once its main holds AUDIT.md", () =>
	{
		const l = one(inlineLayout());
		const seed = earlyBacklog(l);
		const first = runIn(l, "node", ["scripts/backlog-vault/backlog-dir.ts", "pull"]);
		expect(first.status, first.stderr).toBe(0);
		expect(first.stdout).toContain("its main still holds no AUDIT.md (before S294's cut), so it is still passed over");
		writeIn(seed, "AUDIT.md", FROZEN);
		writeIn(seed, FRAME, "## Current baseline\n\nThe baseline.\n");
		commitIn(seed, "the cut");
		gitIn(seed, "push", "-q", "origin", "main");
		const second = runIn(l, "node", ["scripts/backlog-vault/backlog-dir.ts", "pull"]);
		expect(second.status, second.stderr).toBe(0);
		expect(second.stdout).toContain("and rebuilt the index");
		expect(runIn(l, "node", ["scripts/backlog-vault/backlog-dir.ts", "print"]).stdout).toContain("BT_BACKLOG_LAYOUT=separate");
	});

	it("K7: the real fast check pins the frozen ledger's hash; no environment variable repins it", () =>
	{
		const l = one(separateLayout());
		const r = runIn(l, "node", [join(ROOT, "scripts/backlog-vault/cli.ts"), "check", "--backlog-only", "--audit", join(l.backlog!, "AUDIT.md")], {
			BT_FROZEN_AUDIT_SHA256: FROZEN_SHA256,
		});
		expect(r.status).toBe(1);
		expect(r.stderr).toContain("is frozen (S156, law L13)");
		// The fixture's own copy pins its frozen ledger, so the fixture's fast check passes.
		expect(runIn(l, "node", ["scripts/backlog-vault/cli.ts", "check", "--backlog-only", "--audit", join(l.backlog!, "AUDIT.md")]).status).toBe(0);
	});

	it("K8: a BT_AUDIT_LEDGER copy's index is built beside it, never over the real one", () =>
	{
		const l = one(inlineLayout());
		const copy = join(l.product, "../copy");
		mkdirSync(copy);
		writeIn(copy, "AUDIT.md", FROZEN);
		const r = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "build", "--quiet"], {
			BT_AUDIT_LEDGER: join(copy, "AUDIT.md"),
		});
		expect(r.status, r.stderr).toBe(0);
		expect(existsSync(join(copy, "audit.jsonl"))).toBe(true);
		expect(existsSync(join(l.product, "docs/v3/audit.jsonl"))).toBe(false);
		// An explicit --audit without --index keeps the resolver's index, BT_AUDIT_LEDGER or not (as its comment says).
		const other = join(l.product, "../other");
		mkdirSync(other);
		writeIn(other, "AUDIT.md", FROZEN);
		const explicit = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "build", "--quiet", "--audit", join(other, "AUDIT.md")], {
			BT_AUDIT_LEDGER: join(copy, "AUDIT.md"),
		});
		expect(explicit.status, explicit.stderr).toBe(0);
		expect(existsSync(join(l.product, "docs/v3/audit.jsonl"))).toBe(true);
		expect(existsSync(join(other, "audit.jsonl"))).toBe(false);
	});
});

describe("round 2: a story run in the separate layout (COR2, R2-PR1, T-N5)", {
	timeout: HEAVY,
}, () =>
{
	it("COR2: a run interrupted during its grader leaves no done snapshot or entry in the shared checkout", () =>
	{
		const l = one(separateLayout());
		// The grader stops audit.sh, its parent (env execs the grader), as a Ctrl-C would.
		readyS9(l, "kill -TERM $PPID");
		const before = remoteCount(l);
		// TMPDIR inside the fixture: the run's grader and verify logs must go with it too (T-M1).
		const scratch = join(dirname(l.product), "scratch");
		mkdirSync(scratch);
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"], {
			TMPDIR: scratch,
		});
		expect(r.status).not.toBe(0);
		expect(readdirSync(scratch).filter((f) => f.startsWith("audit-S9-"))).toEqual([]);
		expect(newestRecord(l, "S9", "snapshot")).toBeUndefined();
		expect(newestRecord(l, "S9", "completed")).toBeUndefined();
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("");
		expect(remoteCount(l)).toBe(before);
	});

	it("R2-PR1: entries committed but not pushed stay, on disk and in HEAD", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"], {
			BT_BACKLOG_COMMIT_BEFORE_PUSH: alwaysRace(otherClone(l)),
		});
		expect(r.status).toBe(2);
		for (const kind of ["snapshot", "completed"])
		{
			const path = newestRecord(l, "S9", kind);
			expect(path, kind).toBeDefined();
			expect(existsSync(join(l.backlog!, path!)), kind).toBe(true);
			expect(spawnSync("git", ["cat-file", "-e", `HEAD:${path}`], {
				cwd: l.backlog!,
			}).status, kind).toBe(0);
		}
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("");
		expect(r.stderr).toContain("is committed in the backlog checkout but not pushed");
	});

	it("COR-N3: an earlier run's uncommitted entry (a run killed outright) is removed before the story is recorded again", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		const left = "audit/2026-12-01/20261201T000000Z-S9-snapshot.md";
		writeIn(l.backlog!, left, "left by a killed run\n");
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"]);
		expect(r.status, r.stderr).toBe(0);
		expect(r.stdout).toContain(`audit S9: removed ${join(l.backlog!, left)}, an earlier run's uncommitted entry`);
		expect(existsSync(join(l.backlog!, left))).toBe(false);
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("");
		expect(gitIn(l.backlog!, "ls-files", "audit").split("\n").filter((f) => f.endsWith("-S9-snapshot.md"))).toHaveLength(1);
	});

	it("change review 3: a story run whose commit fails says a rerun removes its entry first", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		writeFileSync(join(l.backlog!, ".git/index.lock"), "");
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"]);
		expect(r.status).toBe(2);
		expect(r.stderr).toContain("or run audit.sh story again, which removes it first");
		expect(r.stderr).not.toContain("don't run audit.sh again");
	});

	it("change review 3: the Product repo row reads an SSH origin with a port as its owner/repo", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		gitIn(l.product, "remote", "set-url", "origin", "ssh://git@GitHub.com:22/o/r.git");
		expect(runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"]).status).toBe(0);
		expect(readFileSync(join(l.backlog!, newestRecord(l, "S9", "completed")!), "utf8")).toContain("| Product repo | o/r |");
	});

	it("T-N5: a failed re-verification is a real record: committed and pushed", () =>
	{
		const l = one(separateLayout());
		readyS9(l);
		expect(runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--no-verify"]).status).toBe(0);
		grader(l, "S9", "echo failing now");
		writeIn(l.product, "scripts/verify-S9.sh", readFileSync(join(l.product, "scripts/verify-S9.sh"), "utf8").replace("check 1 \"it holds\"", "check 1 \"it holds\"\nbad 1 \"it does not\""));
		const before = remoteCount(l);
		const r = runIn(l, "bash", ["scripts/audit.sh", "story", "S9", "--reverify", "--no-verify"], {
			BT_REVERIFY_NO_INSTALL: "1",
		});
		expect(r.status).toBe(1);
		const path = newestRecord(l, "S9", "reverified");
		expect(path).toBeDefined();
		expect(spawnSync("git", ["cat-file", "-e", `HEAD:${path}`], {
			cwd: l.backlog!,
		}).status).toBe(0);
		expect(remoteCount(l)).toBe(before + 1);
	});
});

describe("round 2: the changelog check, where the story's commit is (COR3)", {
	timeout: HEAVY,
}, () =>
{
	it("COR3: a done story's changelog is checked only on a product tree holding its shipped commit", () =>
	{
		const l = one(separateLayout());
		const done = `${storyBody("nine")}\n**Baseline:** S9 shipped.\n`;
		gitIn(l.product, "checkout", "-q", "-b", "side");
		writeIn(l.product, "s9.txt", "S9\n");
		const shipped = commitIn(l.product, "S9's code");
		gitIn(l.product, "checkout", "-q", "stage");
		textRecord(l.backlog!, "create", "S9", "2026-12-02T00:00:01Z", done);
		textRecord(l.backlog!, "snapshot", "S9", "2026-12-02T00:00:02Z", done);
		writeIn(l.backlog!, "audit/2026-12-02/20261202T000003Z-S9-completed.md", `## 2026-12-02 — S9 completed\n\n| | |\n|---|---|\n| Captured (UTC) | \`2026-12-02T00:00:03Z\` |\n| Shipped in | \`${shipped}\` |\n`);
		const check = () => runIn(l, "node", ["scripts/backlog-vault/cli.ts", "check"]).stderr;
		const missing = "S9 is `done` but has no changelog fragment";
		// stage lacks S9's commit: its changelog is not this tree's to hold.
		expect(check()).not.toContain(missing);
		// side has it, without the fragment: the check fails, naming it; with the fragment it passes.
		gitIn(l.product, "checkout", "-q", "side");
		expect(check()).toContain(missing);
		writeIn(l.product, "changelog.d/S9.md", "---\neffort: none\n---\n\n- Fans see S9. **Details:** S9.\n");
		expect(check()).not.toContain(missing);
	});

	/** S9 done in the backlog (create and snapshot) and S9's code on product branch `side`; returns that commit. */
	function doneOnSide(l: Layout): string
	{
		const done = `${storyBody("nine")}\n**Baseline:** S9 shipped.\n`;
		gitIn(l.product, "checkout", "-q", "-b", "side");
		writeIn(l.product, "s9.txt", "S9\n");
		const shipped = commitIn(l.product, "S9's code");
		gitIn(l.product, "checkout", "-q", "stage");
		textRecord(l.backlog!, "create", "S9", "2026-12-02T00:00:01Z", done);
		textRecord(l.backlog!, "snapshot", "S9", "2026-12-02T00:00:02Z", done);
		return shipped;
	}
	const completedS9 = (l: Layout, stamp: string, shipped: string) => writeIn(l.backlog!, `audit/2026-12-02/${stamp.replace(/[-:]/g, "")}-S9-completed.md`,
		`## 2026-12-02 — S9 completed\n\n| | |\n|---|---|\n| Captured (UTC) | \`${stamp}\` |\n| Shipped in | ${shipped} |\n`);
	const missing = "S9 is `done` but has no changelog fragment";
	const checkOf = (l: Layout) => runIn(l, "node", ["scripts/backlog-vault/cli.ts", "check"]).stderr;

	it("COR-N6: a pre-cut completion with no Shipped in row is read through its anchor, as shipping_commit reads it", () =>
	{
		const l = one(separateLayout());
		const shipped = doneOnSide(l);
		completedS9(l, "2026-12-02T00:00:03Z", "the commit that adds this entry");
		writeIn(l.backlog!, "migration/anchors.tsv", `audit/2026-12-02/20261202T000003Z-S9-completed.md\t${shipped}\n`);
		expect(checkOf(l)).not.toContain(missing);
		gitIn(l.product, "checkout", "-q", "side");
		expect(checkOf(l)).toContain(missing);
	});

	it("T-N3: the newest completion's commit decides (a fix round's)", () =>
	{
		const l = one(separateLayout());
		const shipped = doneOnSide(l);
		// The first completion named a commit stage holds; the fix round's newer one names the commit only side holds.
		completedS9(l, "2026-12-02T00:00:03Z", `\`${gitIn(l.product, "rev-parse", "stage")}\``);
		completedS9(l, "2026-12-02T00:00:04Z", `\`${shipped}\``);
		expect(checkOf(l)).not.toContain(missing);
	});

	it("T-O1: a well-formed Shipped in sha that isn't in this checkout counts as not here; no row and no anchor stays strict", () =>
	{
		const l = one(separateLayout());
		doneOnSide(l);
		completedS9(l, "2026-12-02T00:00:03Z", `\`${"de".repeat(20)}\``);
		expect(checkOf(l)).not.toContain(missing);
		completedS9(l, "2026-12-02T00:00:04Z", "the commit that adds this entry");
		expect(checkOf(l)).toContain(missing);
	});
});

describe("round 3: the live check's fetch (CON-N2)", {
	timeout: HEAVY,
}, () =>
{
	it("a BT_AUDIT_LEDGER copy is read as today's layout, so the missing origin/stage is fetched (and the failure said)", () =>
	{
		const l = one(separateLayout());
		const copy = tmp("bt-edge-ledger-");
		extra.push(copy);
		writeIn(copy, "AUDIT.md", FROZEN);
		const report = runLiveCheck(l.product, {
			...l.env,
			BT_AUDIT_LEDGER: join(copy, "AUDIT.md"),
		}, new FakeGithub("o", "o", "o/r").run);
		expect(report.warnings.join("\n")).toContain("could not fetch origin/stage");
	});
});

describe("round 2: the other writers and gates (COR6, COR7, CON-N4, T-N4)", {
	timeout: HEAVY,
}, () =>
{
	it("COR6: review-gate.sh with a temporary ledger reads it, and since S294 scans no pull request in any layout", () =>
	{
		const l = one(separateLayout());
		const copy = tmp("bt-edge-ledger-");
		extra.push(copy);
		writeIn(copy, "AUDIT.md", FROZEN);
		writeIn(l.product, "../bin/gh", `#!/bin/sh\ntouch ${JSON.stringify(join(l.product, "../gh-called"))}\nexit 1\n`);
		chmodSync(join(l.product, "../bin/gh"), 0o755);
		const r = runIn(l, "bash", ["scripts/review-gate.sh", "prompt"], {
			PATH: `${join(l.product, "../bin")}:${process.env.PATH}`,
			BT_AUDIT_LEDGER: join(copy, "AUDIT.md"),
		});
		expect(r.stdout).toContain("Review debt is due");
		expect(existsSync(join(l.product, "../gh-called"))).toBe(false);
	});

	it("COR7: a --commit with no value is a usage error, in skip and answers alike", () =>
	{
		const l = one(separateLayout());
		const today = new Date().toISOString().slice(0, 10);
		for (const args of [["skip", "parity", "--answers", "x", "--commit"], ["answers", "backlog", "--review", today, "--answers", "x", "--commit"]])
		{
			const r = runIn(l, "bash", ["scripts/audit.sh", ...args]);
			expect(r.status, args[0]).toBe(2);
			expect(r.stderr, args[0]).toContain("Write an entry to the verification ledger");
		}
	});

	it("DOC 1: the usage text ends with its last sentence whole", () =>
	{
		const l = one(inlineLayout());
		const r = runIn(l, "bash", ["scripts/audit.sh"]);
		expect(r.status).toBe(2);
		expect(r.stderr.trimEnd().split("\n").at(-1)).toBe("just avoid incrementing it\"), so a count already at the backstop stays due.");
	});

	it("CON-N4: a symlinked .backlog named by its link path still commits", () =>
	{
		const l = one(separateLayout());
		const link = join(l.product, ".backlog");
		spawnSync("ln", ["-s", l.backlog!, link]);
		const before = remoteCount(l);
		const r = runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"], {
			BT_BACKLOG_DIR: undefined,
			BT_AUDIT_LEDGER: join(link, "AUDIT.md"),
		});
		expect(r.status, r.stderr).toBe(0);
		expect(remoteCount(l)).toBe(before + 1);
		// R3-PR2: the symlink is ignored like the directory it stands for (`.backlog/` matches only a directory).
		expect(spawnSync("git", ["check-ignore", "-q", ".backlog"], {
			cwd: l.product,
		}).status).toBe(0);
		// CON-M1: the review base is found through the link too.
		const debt = runIn(l, "bash", ["scripts/review-debt.sh", "--json"], {
			BT_BACKLOG_DIR: undefined,
			BT_AUDIT_LEDGER: join(link, "AUDIT.md"),
		});
		expect(debt.stdout, debt.stderr).not.toContain("no backlog review logged");
		expect(JSON.parse(debt.stdout).base).toMatch(/^[0-9a-f]{7,}$/);
		const bases = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "ledger-bases", "backlog"], {
			BT_BACKLOG_DIR: undefined,
			BT_AUDIT_LEDGER: join(link, "AUDIT.md"),
		});
		expect(bases.stdout.trim().split("\t")).toHaveLength(2);
		expect(bases.stdout.trim()).toMatch(/^[0-9a-f]{7,}\t[0-9a-f]{7,}$/);
	});

	it("change review 3: an AUDIT.md that is itself a link stays in its folder, so the review base is found", () =>
	{
		const l = one(separateLayout());
		expect(runIn(l, "bash", ["scripts/audit.sh", "review", "--verdict", "continue", "--trigger", "t", "--findings", "query: x"]).status).toBe(0);
		// The frozen ledger kept elsewhere, the checkout holding a link to it (git sees a type change, which reads the same).
		const kept = join(dirname(l.backlog!), "frozen-AUDIT.md");
		writeFileSync(kept, readFileSync(join(l.backlog!, "AUDIT.md"), "utf8"));
		rmSync(join(l.backlog!, "AUDIT.md"));
		spawnSync("ln", ["-s", kept, join(l.backlog!, "AUDIT.md")]);
		const bases = runIn(l, "node", ["scripts/backlog-vault/cli.ts", "ledger-bases", "backlog"]);
		expect(bases.stdout.trim(), bases.stderr).toMatch(/^[0-9a-f]{7,}\t[0-9a-f]{7,}$/);
	});

	it("T-N4: a V item's ledger beside AUDIT.md keeps the separate layout (its anchor gives the tip)", () =>
	{
		const l = one(separateLayout());
		const head = gitIn(l.product, "rev-parse", "HEAD");
		writeIn(l.backlog!, "VAULT-MIGRATION-AUDIT.md", FROZEN);
		const frag = "vault-migration-audit/2026-12-02/20261202T000000Z-V1-completed.md";
		writeIn(l.backlog!, frag, "## 2026-12-02 — V1 completed\n\n| Captured (UTC) | `2026-12-02T00:00:00Z` |\n| Shipped in | the commit that adds this entry |\n");
		writeIn(l.backlog!, "migration/anchors.tsv", `${frag}\t${head}\n`);
		commitIn(l.backlog!, "V1");
		expect(shellIn(l, "story_tip V1").stdout.trim()).toBe(gitIn(l.product, "rev-parse", "--short", head));
	});
});
