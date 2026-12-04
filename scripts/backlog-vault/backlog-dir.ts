/**
 * Where the backlog's records are (S293): the one reading (ADR-025) every tool asks, in this TypeScript form and in
 * its shell form, scripts/lib/backlog-dir.sh, which gives the same answer for the shell tools.
 *
 * The records are the story text records and ledger fragments (`audit/`), the frozen `AUDIT.md` and
 * `VAULT-MIGRATION-AUDIT.md`, frame notes 01–06 and frame note 00's review log. Today they sit in the product tree,
 * under docs/v3/ ("today's layout"). S294 moves them to the private repository `jakelauer/baseball-theater-backlog`,
 * checked out beside the product ("the separate layout"; owner, 2026-12-02: "I think we should do the 2 repos thing.
 * The backlog repo could be just direct commits."; asked about issues, "Issues stay, records move (Recommended)").
 * Every tool stays in the product repository and finds the records through {@link resolveBacklog}, in this order:
 *
 * 1. `BT_BACKLOG_DIR`, when set and holding `AUDIT.md`;
 * 2. else `<main checkout>/.backlog`, when it holds `AUDIT.md`: the main checkout is found through
 *    `git rev-parse --git-common-dir`, as `.backlog-cache/` is, so every worktree under
 *    `.claude/worktrees/` shares one backlog checkout;
 * 3. else the product tree's own `docs/v3/`, when `docs/v3/AUDIT.md` is there (today's layout);
 * 4. else none: readers warn and writers refuse (`pnpm backlog:clone` makes the checkout).
 *
 * A `BT_BACKLOG_DIR` or `.backlog` without `AUDIT.md` is passed over with one warning naming it: the backlog
 * repository before S294's cut holds only a README, so a checkout cloned early never redirects readers or writers.
 * So is one that is the product's own repository (inside it, or another clone of it: `BT_BACKLOG_DIR=docs/v3`, a plain
 * folder named `.backlog`, or a second clone's docs/v3): it is no separate checkout, and the commit helper would push to
 * the product's own main ({@link sameRepository}).
 *
 * A run's state and the owner's questions (S295) are found the same way: in the backlog checkout's `runs/<run id>/`,
 * `runs/ended/` and `pending/needs-input.md` when separate, else the main checkout's own `.run` and `.pending`
 * ({@link RunState}, {@link runState}).
 *
 * In today's layout the paths are the product-relative ones the tools always used (`docs/v3/AUDIT.md`,
 * `docs/v3/audit`, …, the records' repository being the product's own, `.`, read at `origin/stage`), so every
 * answer is unchanged; in the separate layout they are absolute, and the records' repository is the backlog
 * checkout, read at `origin/main` (records have no pull requests).
 *
 *   node scripts/backlog-vault/backlog-dir.ts print   the resolved paths, one `NAME=value` line each (the shell
 *                                                    form's `backlog_print` prints the same lines)
 *   node scripts/backlog-vault/backlog-dir.ts anchor <key>   the product commit the backlog checkout's
 *                                                    migration/anchors.tsv names for <key> (ledger.ts readAnchors), or nothing
 *   node scripts/backlog-vault/backlog-dir.ts run-state [--runs <dir> --pending <dir> --committed 0|1]
 *                                                    where a run's state is ({@link runState}), one `BT_RUN_*=value`
 *                                                    line each; the flags give the folders the shell form resolved
 *                                                    (backlog-dir.sh `backlog_run_state`), else the resolver's are used;
 *                                                    the old-place warnings ({@link oldStateWarnings}) go to stderr
 *   pnpm backlog:clone                               clone the backlog repository into <main checkout>/.backlog;
 *                                                    refuses while its `main` holds no AUDIT.md (before S294's cut)
 *   pnpm backlog:pull                                `git -C <backlog> pull --rebase`, then `pnpm backlog:build`;
 *                                                    an early .backlog (cloned before the cut, so passed over) is
 *                                                    pulled too, and built once its main holds AUDIT.md
 */

import { execFileSync, spawnSync } from "node:child_process";
import {
	existsSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync,
} from "node:fs";
import {
	basename, dirname, join, relative, resolve,
} from "node:path";
import { parseArgs } from "node:util";
import { withoutHookGit } from "./git-env.ts";
import { readAnchors } from "./ledger.ts";
import { isRunDirectly } from "./run-directly.ts";

/** Which layout the records are in: a separate backlog checkout, today's product tree, or nowhere. */
export type BacklogLayout = "separate" | "inline" | "none";

/** The resolved places. Paths are product-relative in today's layout, absolute in the separate one; undefined with none. */
export interface BacklogPaths
{
	layout: BacklogLayout;
	/** The folder holding AUDIT.md: `docs/v3` today, the backlog checkout when separate. */
	dir: string | undefined;
	/** The frozen ledger (`BT_AUDIT_LEDGER` in the separate layout). */
	ledger: string | undefined;
	/** The records folder: text records and ledger fragments. */
	records: string | undefined;
	/** The frame notes folder. */
	frame: string | undefined;
	/** The notes folder cli.ts reads (`--dir`): it holds `frame/`. */
	notes: string | undefined;
	/** The records' repository's top level, for `git -C`: `.` (the product's own) today. */
	git: string | undefined;
	/** That repository's git directory, absolute (the commit helper's lock lives there). */
	gitDir: string | undefined;
	/** Where the records' published state is read: `origin/stage` today, `origin/main` when separate. */
	mainRef: string;
	/** The built ledger index, audit.jsonl: in docs/v3 today, inside the backlog checkout when separate. */
	index: string | undefined;
	/**
	 * The folder holding every run's state (S295; read through {@link runState}): `<backlog>/runs` when separate, else
	 * the main checkout's git-ignored `.run`, the container's own, as before S295 (no backlog checkout to commit it to).
	 */
	runs: string;
	/** The folder holding the owner's questions, `needs-input.md` (S295): `<backlog>/pending` when separate, else the main checkout's `.pending`. */
	pending: string;
	/**
	 * What was passed over, one line each: a folder without AUDIT.md, or one that is the product's own repository (inside
	 * it, or another clone of it: {@link sameRepository}).
	 */
	warnings: string[];
}

/**
 * Runs git in `cwd`, returning its trimmed stdout, or undefined when it fails. The repository is always the one `cwd`
 * is in: git exports GIT_DIR to its hooks in a linked worktree (every one under .claude/worktrees/), and
 * GIT_INDEX_FILE to a commit's, and with them inherited every folder, the backlog checkout included, would read as
 * the product's repository (B916, #916), so git's hook variables are dropped (git-env.ts, the one list, S308).
 */
function gitOut(cwd: string, args: string[]): string | undefined
{
	try
	{
		return execFileSync("git", args, {
			cwd,
			env: withoutHookGit(process.env) as NodeJS.ProcessEnv,
			encoding: "utf8",
			stdio: ["ignore", "pipe", "ignore"],
		}).trim();
	}
	catch
	{
		return undefined;
	}
}

/** The main checkout of the repository `root` is in (the parent of its common git dir), or `root` outside git. */
export function mainCheckout(root: string): string
{
	const common = gitOut(root, ["rev-parse", "--path-format=absolute", "--git-common-dir"]);
	return common === undefined ? resolve(root) : dirname(common);
}

/**
 * A remote URL as `host/owner/repo`, lower case: the scheme and the user dropped, and a `:<port>` only after a scheme
 * (in the scp-style form, `git@host:12345/repo`, what follows the colon is the path, so its colon becomes a slash),
 * then a trailing `/` and `.git`; so `git@github.com:o/r.git`, `ssh://git@GitHub.com:22/o/r` and
 * `https://github.com/o/r` are one repository. The shell form's `_bt_origin` applies the same rule.
 */
export function normalizeRemote(url: string): string
{
	const u = url.trim().toLowerCase();
	const scheme = /^[a-z+]+:\/\//.exec(u);
	const rest = scheme
		? u.slice(scheme[0].length).replace(/^[^@/]+@/, "").replace(/^([^/:]+):\d+\//, "$1/")
		: u.replace(/^[^@/]+@/, "").replace(/^([^/:]+):/, "$1/");
	return rest.replace(/\/+$/, "").replace(/\.git$/, "");
}

/**
 * Whether folders `a` and `b` are the same repository: both are in git and their common git dirs are equal (two
 * worktrees of one repository), or both have an origin naming one repository ({@link normalizeRemote}: another clone
 * of the product). A folder outside git is never the same as another.
 */
export function sameRepository(a: string, b: string): boolean
{
	const common = (d: string) => (existsSync(d) ? gitOut(d, ["rev-parse", "--path-format=absolute", "--git-common-dir"]) : undefined);
	const x = common(a);
	if (x !== undefined && x !== "" && x === common(b))
	{
		return true;
	}
	const origin = (d: string) =>
	{
		const u = existsSync(d) ? gitOut(d, ["remote", "get-url", "origin"]) : undefined;
		return u ? normalizeRemote(u) : undefined;
	};
	const o = origin(a);
	return o !== undefined && o === origin(b);
}

/** The top level of the worktree `root` is in, or `root` outside git. */
function productTop(root: string): string
{
	return gitOut(root, ["rev-parse", "--show-toplevel"]) ?? resolve(root);
}

/**
 * Where the records are for the product checkout at `root` (any folder inside it), by the order in this module's
 * header. Reads only the environment's `BT_BACKLOG_DIR` and the file system; prints nothing (the warnings are
 * returned for the caller to print once).
 */
export function resolveBacklog(root: string, env: Record<string, string | undefined> = process.env): BacklogPaths
{
	const warnings: string[] = [];
	const candidates: { dir: string;
		what: string }[] = [];
	if (env.BT_BACKLOG_DIR)
	{
		// Symlinks resolved, as the shell form's `cd … && pwd -P` resolves them, so both name one path.
		const given = resolve(root, env.BT_BACKLOG_DIR);
		candidates.push({
			dir: existsSync(given) ? realpathSync(given) : given,
			what: "BT_BACKLOG_DIR",
		});
	}
	const main = mainCheckout(root);
	const dotBacklog = join(main, ".backlog");
	if (existsSync(dotBacklog))
	{
		candidates.push({
			// A symlinked .backlog is named by its real path, as git names its top level (the shell form's `pwd -P`).
			dir: realpathSync(dotBacklog),
			what: "the main checkout's .backlog",
		});
	}
	for (const c of candidates)
	{
		const hasLedger = existsSync(join(c.dir, "AUDIT.md"));
		if (hasLedger && sameRepository(c.dir, root))
		{
			warnings.push(`backlog: ${c.what} (${c.dir}) is the product's own repository (inside it, or another clone of it), so it is passed over (the records' repository is its own checkout)`);
			continue;
		}
		if (hasLedger)
		{
			const git = gitOut(c.dir, ["rev-parse", "--show-toplevel"]) ?? c.dir;
			return {
				layout: "separate",
				dir: c.dir,
				ledger: join(c.dir, "AUDIT.md"),
				records: join(c.dir, "audit"),
				frame: join(c.dir, "frame"),
				notes: c.dir,
				git,
				gitDir: gitOut(git, ["rev-parse", "--path-format=absolute", "--git-common-dir"]),
				mainRef: "origin/main",
				index: join(c.dir, "audit.jsonl"),
				runs: join(c.dir, "runs"),
				pending: join(c.dir, "pending"),
				warnings,
			};
		}
		warnings.push(`backlog: ${c.what} (${c.dir}) holds no AUDIT.md, so it is passed over (the backlog repository before S294's cut holds only a README)`);
	}
	return inlinePaths(root, warnings);
}

/** Today's places for the product checkout at `root`: docs/v3 when docs/v3/AUDIT.md is there, else none. */
function inlinePaths(root: string, warnings: string[]): BacklogPaths
{
	const main = mainCheckout(root);
	const top = productTop(root);
	if (existsSync(join(top, "docs/v3/AUDIT.md")))
	{
		return {
			layout: "inline",
			dir: "docs/v3",
			ledger: "docs/v3/AUDIT.md",
			records: "docs/v3/audit",
			frame: "docs/v3/backlog/frame",
			notes: "docs/v3/backlog",
			git: ".",
			gitDir: gitOut(top, ["rev-parse", "--path-format=absolute", "--git-common-dir"]),
			mainRef: "origin/stage",
			index: "docs/v3/audit.jsonl",
			runs: join(main, ".run"),
			pending: join(main, ".pending"),
			warnings,
		};
	}
	return {
		layout: "none",
		dir: undefined,
		ledger: undefined,
		records: undefined,
		frame: undefined,
		notes: undefined,
		git: undefined,
		gitDir: undefined,
		mainRef: "origin/stage",
		index: undefined,
		// Run state isn't a record: with no backlog checkout it stays the container's own, as before S295.
		runs: join(main, ".run"),
		pending: join(main, ".pending"),
		warnings,
	};
}

/**
 * A ledger path with its folder by its real path (`<real folder>/AUDIT.md`), as audit.sh takes `LEDGER` (`pwd -P` of
 * its folder): a symlinked .backlog named through its link would otherwise sit outside the records' repository as git
 * names it, and `relative(git, …)` would leave it (`../../…`). The file itself is never followed, so an AUDIT.md that
 * is a symlink stays in its folder. A path whose folder doesn't exist is returned as given.
 */
export function realLedgerPath(path: string): string
{
	return existsSync(dirname(path)) ? join(realpathSync(dirname(path)), basename(path)) : path;
}

/**
 * The ledger a reader uses: `BT_AUDIT_LEDGER` when set (tests and copies point it at their own), else the resolved
 * one, else today's `docs/v3/AUDIT.md` (a reader then finds it missing and says so). Relative to the product root.
 */
export function ledgerPathFor(root: string, env: Record<string, string | undefined> = process.env): string
{
	return env.BT_AUDIT_LEDGER ?? resolveBacklog(root, env).ledger ?? "docs/v3/AUDIT.md";
}

/**
 * {@link resolveBacklog} for a tool reading `BT_AUDIT_LEDGER` (the shell form's `backlog_for_ledger`): in the separate
 * layout, a `BT_AUDIT_LEDGER` that is not in the backlog checkout's top folder (beside AUDIT.md; a test's or a copy's
 * ledger elsewhere) is read as today's layout reads it, so no git question about it reaches the real backlog. The
 * tools that read records use it; the commit helper and `backlog:pull`, which act on the checkout itself, don't.
 */
export function resolveForLedger(root: string, env: Record<string, string | undefined> = process.env): BacklogPaths
{
	const p = resolveBacklog(root, env);
	if (p.layout !== "separate" || env.BT_AUDIT_LEDGER === undefined)
	{
		return p;
	}
	const folder = dirname(resolve(productTop(root), env.BT_AUDIT_LEDGER));
	const real = (d: string) => (existsSync(d) ? realpathSync(d) : d);
	return real(folder) === real(p.dir!) ? p : inlinePaths(root, p.warnings);
}

/** Where git reads the records: the records' repository's top level, the ref its published state is at, and the records folder in it. */
export interface RecordsInGit
{
	/** The repository to run git in (absolute): the product checkout today, the backlog checkout when separate. */
	git: string;
	/**
	 * The records' published ref: in today's layout the product's stage, `BT_STAGE_REF` when set (tests) else
	 * `origin/stage`; in the separate layout the backlog's main, `BT_BACKLOG_REF` when set (tests) else `origin/main`.
	 * `BT_STAGE_REF` always names the product's stage (commit.ts's guard and `audit.sh landed` read it too), so it never
	 * moves the backlog's ref.
	 */
	ref: string;
	/** The records folder relative to `git` (`docs/v3/audit` today, `audit` when separate). */
	dir: string;
}

/**
 * Where git questions about the records go (S293 AC 2): `git -C <git>`, reading `<ref>:<dir>`. With no records found
 * it answers today's places in the product checkout, where git then finds nothing, as it did before.
 */
export function recordsInGit(root: string, env: Record<string, string | undefined> = process.env): RecordsInGit
{
	const p = resolveForLedger(root, env);
	const top = productTop(root);
	const git = p.layout === "separate" ? p.git! : top;
	return {
		git,
		ref: (p.layout === "separate" ? env.BT_BACKLOG_REF : env.BT_STAGE_REF) ?? p.mainRef,
		dir: p.layout === "separate" ? relative(git, p.records!) : "docs/v3/audit",
	};
}

/**
 * The records' repository for the ledger at `ledgerPath` (S293 AC 2): the git checkout it sits in, so `git -C` asks it,
 * and whether that is a separate backlog checkout. A ledger in the product's own repository `productRoot` (today's
 * layout, from any of its worktrees, or another clone of it: {@link sameRepository}) or outside any repository (a
 * test's copy) is asked of the product checkout, as before.
 */
export function recordsRepoOf(ledgerPath: string, productRoot: string): { git: string;
	separate: boolean }
{
	const records = existsSync(dirname(ledgerPath)) ? gitOut(dirname(ledgerPath), ["rev-parse", "--show-toplevel"]) : undefined;
	return records === undefined || sameRepository(dirname(ledgerPath), productRoot) ? {
		git: productRoot,
		separate: false,
	} : {
		git: records,
		separate: true,
	};
}

/** No records were found (layout `none`): readers warn with this, writers refuse with it. */
export const NO_BACKLOG_MESSAGE = "no backlog records found (no BT_BACKLOG_DIR or .backlog holding AUDIT.md, and no docs/v3/AUDIT.md): run pnpm backlog:clone";

/** The `NAME=value` lines both forms print (`print` here, `backlog_print` in the shell form), in one order. */
export function printPaths(p: BacklogPaths): string
{
	const v = (x: string | undefined) => x ?? "";
	return [
		`BT_BACKLOG_LAYOUT=${p.layout}`,
		`BT_BACKLOG_ROOT=${v(p.dir)}`,
		`BT_BACKLOG_LEDGER=${v(p.ledger)}`,
		`BT_BACKLOG_RECORDS=${v(p.records)}`,
		`BT_BACKLOG_FRAME=${v(p.frame)}`,
		`BT_BACKLOG_NOTES=${v(p.notes)}`,
		`BT_BACKLOG_GIT=${v(p.git)}`,
		`BT_BACKLOG_GIT_DIR=${v(p.gitDir)}`,
		`BT_BACKLOG_MAIN_REF=${p.mainRef}`,
		`BT_BACKLOG_INDEX=${v(p.index)}`,
		`BT_BACKLOG_RUNS=${v(p.runs)}`,
		`BT_BACKLOG_PENDING=${v(p.pending)}`,
	].join("\n");
}

/** The folder under the runs folder holding the state kept between runs (claims made outside any run, their reports). */
export const BETWEEN_RUNS = "between";

/**
 * Where a `/run-backlog` run's state and the owner's questions are (S295), as every tool reads them. In the separate
 * layout they live in the backlog repository, committed (owner, 2026-12-02: "I think we should do the 2 repos thing.
 * The backlog repo could be just direct commits."):
 *
 *   runs/<run id>/run.json            the open run's journal (claims.ts `run start|event`)
 *   runs/<run id>/claims/<ID>.json    its in-flight claims
 *   runs/<run id>/findings.md, rules-pending.md, reports/   what its workers and reviewers write
 *   runs/between/                     the same folders for work outside any run (claims.ts moves its claims into a
 *                                     run at `run start`, and a run's claims still held back out at `run end`)
 *   runs/ended/<run id>.json          an ended run's journal; the run's folder stays, its reports/ pruned at its end
 *                                     (owner, 2026-12-02: "Commit, prune at end (Recommended)"), history keeping them
 *   runs/claims.lock                  the claims lock, git-ignored
 *   pending/needs-input.md            the owner's questions
 *
 * With no backlog checkout (today's layout, or none) the state is the main checkout's own, as before S295: one flat,
 * git-ignored `.run` (its run.json, claims/, findings.md, reports/, ended/) and `.pending/needs-input.md`, committed
 * nowhere. {@link openJournalIn} reads both shapes, so a reader given only the runs folder needs no layout.
 */
export interface RunState
{
	/** Whether the state is committed to the backlog repository (the separate layout), one folder per run. */
	committed: boolean;
	/** The folder holding every run (`<backlog>/runs`, or the main checkout's `.run`). */
	runs: string;
	/** Where ended runs' journals go: `<runs>/ended`. */
	ended: string;
	/** The open run's journal, or undefined when no run is open. */
	journal: string | undefined;
	/** The open run's ID (its folder's name when committed), or undefined. */
	runId: string | undefined;
	/** The folder holding the current state: the open run's, else the between-runs one (committed), or `runs` itself. */
	folder: string;
	/** `<folder>/claims`: one `<ID>.json` per in-flight item. */
	claims: string;
	/** `<folder>/findings.md`. */
	findings: string;
	/** `<folder>/rules-pending.md`. */
	rulesPending: string;
	/** `<folder>/reports`. */
	reports: string;
	/** The claims lock, `<runs>/claims.lock`: one for every run, so a run starting never splits it. */
	lock: string;
	/** The folder holding the owner's questions. */
	pending: string;
	/** `<pending>/needs-input.md`. */
	needsInput: string;
}

/**
 * The open run's journal under the runs folder `runs`: the flat `<runs>/run.json` (no backlog checkout), else the newest
 * `<runs>/R<stamp>/run.json` (only one is ever open; IDs sort by start time; more than one is warned about on stderr,
 * once a process, naming them). Undefined when none is open.
 */
export function openJournalIn(runs: string): string | undefined
{
	if (existsSync(join(runs, "run.json")))
	{
		return join(runs, "run.json");
	}
	let names: string[];
	try
	{
		names = readdirSync(runs);
	}
	catch
	{
		return undefined;
	}
	const all = names.filter((n) => /^R\d{8}T\d{6}Z$/.test(n) && existsSync(join(runs, n, "run.json"))).sort();
	const open = all.at(-1);
	// Only one run is ever open; two journals mean an end that never finished, which a reader must not pass over silently.
	if (all.length > 1 && !warnedOpen.has(runs))
	{
		warnedOpen.add(runs);
		console.error(`run state: more than one run is open in ${runs} (${all.join(", ")}): reading the newest, ${open}; `
			+ "record or end the others (scripts/audit.sh run --abandoned, or claims.ts run end) once it is closed");
	}
	return open === undefined ? undefined : join(runs, open, "run.json");
}

/** The runs folders {@link openJournalIn} has warned about, so a process says it once. */
const warnedOpen = new Set<string>();

/** The run state for a runs folder and a pending folder ({@link RunState}); `committed` says which shape `runs` has. */
export function runStateIn(runs: string, pending: string, committed: boolean): RunState
{
	const journal = openJournalIn(runs);
	const perRun = committed && journal !== undefined && dirname(journal) !== runs;
	const folder = perRun ? dirname(journal!) : committed ? join(runs, BETWEEN_RUNS) : runs;
	let runId: string | undefined;
	if (journal !== undefined)
	{
		try
		{
			runId = (JSON.parse(readFileSync(journal, "utf8")) as { id?: string }).id;
		}
		catch
		{
			// A journal that doesn't parse names no ID here; claims.ts reports it when it reads the journal.
			runId = perRun ? basename(dirname(journal)) : undefined;
		}
	}
	return {
		committed,
		runs,
		ended: join(runs, "ended"),
		journal,
		runId,
		folder,
		claims: join(folder, "claims"),
		findings: join(folder, "findings.md"),
		rulesPending: join(folder, "rules-pending.md"),
		reports: join(folder, "reports"),
		lock: join(runs, "claims.lock"),
		pending,
		needsInput: join(pending, "needs-input.md"),
	};
}

/**
 * The run state for the product checkout at `root` (any of its worktrees): the resolver's runs and pending folders
 * ({@link resolveForLedger}, so a test's ledger outside the backlog keeps its state outside it too).
 */
export function runState(root: string, env: Record<string, string | undefined> = process.env): RunState
{
	const p = resolveForLedger(root, env);
	return runStateIn(p.runs, p.pending, p.layout === "separate");
}

/** Where a run starting now with `id` writes its journal: its own folder when committed, the flat `run.json` otherwise. */
export function newJournalPath(state: RunState, id: string): string
{
	return state.committed ? join(state.runs, id, "run.json") : join(state.runs, "run.json");
}

/**
 * S295 AC 5: once run state is committed, the main checkout's old `.run/` and `.pending/` (the container's state
 * before S295) are no longer read; one line each when they are still there, naming the new place. A caller prints
 * them once (claims.ts, and backlog-dir.sh `backlog_run_state` for the shell tools, which sets
 * `BT_RUN_STATE_WARNED` so the tools it runs don't repeat them).
 */
export function oldStateWarnings(root: string, state: RunState, env: Record<string, string | undefined> = process.env): string[]
{
	if (!state.committed || env.BT_RUN_STATE_WARNED === "1")
	{
		return [];
	}
	const main = mainCheckout(root);
	const out: string[] = [];
	if (existsSync(join(main, ".run")))
	{
		out.push(`run state: ${join(main, ".run")} is no longer read; a run's state is in ${state.runs}/<run id>/ and ${state.ended}/ (S295): carry what is still needed there, then remove it`);
	}
	if (existsSync(join(main, ".pending")))
	{
		out.push(`run state: ${join(main, ".pending")} is no longer read; the owner's questions are in ${state.needsInput} (S295): carry them there, then remove it`);
	}
	return out;
}

/** The `NAME=value` lines `run-state` prints for the shell form (backlog-dir.sh `backlog_run_state`). */
export function printRunState(s: RunState): string
{
	return [
		`BT_RUN_COMMITTED=${s.committed ? 1 : 0}`,
		`BT_RUN_RUNS=${s.runs}`,
		`BT_RUN_ENDED=${s.ended}`,
		`BT_RUN_JOURNAL=${s.journal ?? ""}`,
		`BT_RUN_ID=${s.runId ?? ""}`,
		`BT_RUN_FOLDER=${s.folder}`,
		`BT_RUN_CLAIMS=${s.claims}`,
		`BT_RUN_REPORTS=${s.reports}`,
		`BT_RUN_NEEDS_INPUT=${s.needsInput}`,
	].join("\n");
}

/**
 * The backlog repository's clone URL: `BT_BACKLOG_REMOTE` when set (tests point it at a local bare repository), else
 * the product checkout's `origin` with `-backlog` added to its name (`…/baseball-theater` →
 * `…/baseball-theater-backlog`), so no repository name is hard-coded.
 */
export function backlogRemote(root: string, env: Record<string, string | undefined> = process.env): string
{
	if (env.BT_BACKLOG_REMOTE)
	{
		return env.BT_BACKLOG_REMOTE;
	}
	const origin = gitOut(root, ["remote", "get-url", "origin"]);
	if (!origin)
	{
		throw new Error("the product checkout has no origin remote, so the backlog repository's URL is unknown (set BT_BACKLOG_REMOTE)");
	}
	return origin.replace(/(\.git)?\/?$/, "-backlog$1");
}

/**
 * `pnpm backlog:clone`: clones the backlog repository into `<main checkout>/.backlog` through a temporary folder
 * beside it, which becomes `.backlog` only when its `main` holds AUDIT.md. Before S294's cut it holds only a README,
 * so the clone refuses and leaves nothing behind (a `.backlog` without AUDIT.md would only be passed over).
 */
export function cloneBacklog(root: string, env: Record<string, string | undefined> = process.env): string
{
	const target = join(mainCheckout(root), ".backlog");
	if (existsSync(target))
	{
		throw new Error(`${target} already exists (pnpm backlog:pull updates it)`);
	}
	const url = backlogRemote(root, env);
	const tmp = `${target}.clone-${process.pid}`;
	// Git's hook variables dropped (git-env.ts): a clone run under a hook would otherwise write into the product's repository.
	const cloned = spawnSync("git", ["clone", "--quiet", "--branch", "main", url, tmp], {
		encoding: "utf8",
		env: withoutHookGit(process.env) as NodeJS.ProcessEnv,
	});
	try
	{
		if (cloned.status !== 0)
		{
			throw new Error(`git clone ${url} failed: ${cloned.stderr.trim()}`);
		}
		if (!existsSync(join(tmp, "AUDIT.md")))
		{
			throw new Error(`${url}'s main holds no AUDIT.md yet (the records move there in S294's cut), so nothing was cloned`);
		}
		renameSync(tmp, target);
		return `backlog: cloned ${url} into ${target}`;
	}
	finally
	{
		rmSync(tmp, {
			recursive: true,
			force: true,
		});
	}
}

/**
 * `pnpm backlog:pull`: `git -C <backlog> pull --rebase`, then `pnpm backlog:build`. The checkout pulled is the
 * separate layout's, or else an early `<main checkout>/.backlog` (cloned by hand before S294's cut, so passed over),
 * which is pulled so it picks up the cut; it is built only once it holds AUDIT.md.
 */
export function pullBacklog(root: string, env: Record<string, string | undefined> = process.env): string
{
	// Git's hook variables dropped (git-env.ts): `git -C <backlog>` under a hook would otherwise pull into the product's repository.
	const run = (cmd: string, args: string[]) =>
	{
		const r = spawnSync(cmd, args, {
			cwd: root,
			stdio: "inherit",
			env: withoutHookGit(env) as NodeJS.ProcessEnv,
		});
		if (r.status !== 0)
		{
			throw new Error(`${cmd} ${args.join(" ")} failed`);
		}
	};
	let paths = resolveBacklog(root, env);
	if (paths.layout === "separate")
	{
		run("git", ["-C", paths.git!, "pull", "--rebase", "--quiet"]);
	}
	else
	{
		const early = join(mainCheckout(root), ".backlog");
		if (!existsSync(join(early, ".git")))
		{
			throw new Error(paths.layout === "none" ? NO_BACKLOG_MESSAGE : "the records are in the product tree (today's layout): there is no backlog checkout to pull");
		}
		run("git", ["-C", early, "pull", "--rebase", "--quiet"]);
		paths = resolveBacklog(root, env);
		if (paths.layout !== "separate")
		{
			return `backlog: pulled ${early}; its main still holds no AUDIT.md (before S294's cut), so it is still passed over`;
		}
	}
	// The product checkout's own build (its cli.ts reads its own tree), else this file's beside it.
	const own = join(productTop(root), "scripts/backlog-vault/cli.ts");
	run("node", [existsSync(own) ? own : join(import.meta.dirname, "cli.ts"), "build", "--quiet"]);
	return `backlog: pulled ${paths.git} and rebuilt the index`;
}

/**
 * The CLI (the commands in this module's header), from `root` with `env`: returns what to print; throws on a refusal
 * (exit 1). `print`'s warnings go to `warn`. Exported so its tests run in process.
 */
export function main(argv: string[], root: string, env: Record<string, string | undefined> = process.env, warn: (m: string) => void = (m) => console.error(m)): string
{
	const [command, arg] = argv;
	switch (command)
	{
		case "print":
		{
			const p = resolveBacklog(root, env);
			p.warnings.forEach(warn);
			return printPaths(p);
		}
		case "anchor":
		{
			// The product commit migration/anchors.tsv names for a key (scripts/lib/reverify.sh shipping_commit), or nothing.
			const p = resolveBacklog(root, env);
			return (p.layout === "separate" ? readAnchors(p.dir!).get(arg ?? "") : undefined) ?? "";
		}
		case "run-state":
		{
			const flags = parseArgs({
				args: argv.slice(1),
				options: {
					runs: {
						type: "string",
					},
					pending: {
						type: "string",
					},
					committed: {
						type: "string",
					},
				},
			}).values;
			const s = flags.runs === undefined ? runState(root, env) : runStateIn(resolve(root, flags.runs), resolve(root, flags.pending ?? ""), flags.committed === "1");
			oldStateWarnings(root, s, env).forEach(warn);
			return printRunState(s);
		}
		case "clone":
			return cloneBacklog(root, env);
		case "pull":
			return pullBacklog(root, env);
		default:
			throw new UsageError("usage: backlog-dir.ts print|anchor <key>|run-state [--runs <dir> --pending <dir> --committed 0|1]|clone|pull");
	}
}

/** A usage error: exit 2. */
export class UsageError extends Error
{
	override name = "UsageError";
}

if (isRunDirectly(import.meta.url))
{
	try
	{
		const out = main(process.argv.slice(2), process.cwd());
		if (out !== "")
		{
			console.log(out);
		}
	}
	catch (error)
	{
		console.error(`backlog: ${(error as Error).message}`);
		process.exitCode = error instanceof UsageError ? 2 : 1;
	}
}
