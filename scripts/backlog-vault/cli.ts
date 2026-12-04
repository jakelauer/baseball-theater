/**
 * The backlog's frame notes (docs/v3/VAULT-MIGRATION.md, V3) and, since S164, the story text records
 * (text-records.ts): the stories and bugs themselves are GitHub issues (github.ts), with no notes.
 *
 *   pnpm backlog:build    rewrite the frame notes canonically and write docs/v3/INDEX.md (its open
 *                         table from the issue cache, when there is one) and audit.jsonl (docs/v3/audit.jsonl
 *                         today; inside the backlog checkout in the separate layout)
 *   pnpm backlog:check --live   law L9's live parts instead (S165; live-check.ts): reads the issue
 *                         cache `pnpm backlog:sync` wrote and GitHub's comments, so it runs in CI and
 *                         the coordinator's session, never in pnpm verify; exit 1 on a failure, 2 with no cache
 *   pnpm backlog:check    exit 1 if build would change a note, or a finished story's records are
 *                         missing (records.ts), or the story text records are inconsistent (law L9's
 *                         tree-reproducible part, S164: text-records.ts); builds INDEX.md in memory,
 *                         never reads it from disk, the issue cache or GitHub, so its verdict at a
 *                         commit is the same wherever and whenever it runs
 *   pnpm backlog:check --backlog-only   only what the records themselves must hold (S293 AC 9): fragments parse,
 *                         the frozen AUDIT.md's SHA-256, the text records' chain, one recorded item per ID and
 *                         their fields blocks; seconds, no pnpm verify, no husky (commit.ts runs it before a push)
 *   cli.ts pre-commit     (the Husky hook) canonicalize the staged frame notes and re-stage them
 *   cli.ts ledger-base backlog|parity   the commit the debt checks measure drift from (ledger.ts); in the separate
 *                                       layout the product commit the newest review read (ledgerBases)
 *   cli.ts ledger-bases backlog|parity  `<records' commit>\t<product commit>` (S293 AC 7): the two histories the debt
 *                                       scripts read; one commit twice in today's layout
 *   cli.ts review-base backlog|parity   the commit that logged the newest review itself, past later skips and
 *                                       answers: the base a review's seed measures from (S163; search.ts); in the
 *                                       separate layout `<product commit>+<records' commit>`
 *   cli.ts done-since backlog|parity    stories completed since the newest review of that kind
 *   cli.ts review-blocked backlog|parity  prints `blocked` when that review waits for the owner, else `clear`
 *   cli.ts in-flight [--in-flight S1,S2]  the items in flight in a parallel run, comma-separated (in-flight.ts)
 *
 * INDEX.md (the docs index agents start reading from, with the generated As of, Next and
 * review-debt lines; doc-index.ts) and audit.jsonl (the ledger's index) are built and git-ignored,
 * never committed (S156; owner, 2026-11-20: "Stop committing them (Recommended)"), and the
 * generated docs/v3/BACKLOG.md is retired (owner, same day: "Retire it (Recommended)"): tools
 * read the frame notes, the text records and the issue cache themselves.
 *
 * `--dir <notes dir>` (the folder holding `frame/`), `--docs <docs dir>` (FEATURES.md, INTENT.md, the other docs
 * and INDEX.md), `--audit <file>` (the frozen ledger) and `--index <file>` (audit.jsonl) let graders and hooks work
 * on copies. Their defaults come from the resolver (backlog-dir.ts, S293): in today's layout docs/v3/backlog,
 * docs/v3, docs/v3/AUDIT.md and docs/v3/audit.jsonl, as before; in the separate layout the notes, ledger and
 * audit.jsonl are the backlog checkout's while the docs stay docs/v3, so changelog.d/, FEATURES.md and INTENT.md
 * are always read from the product checkout, and INDEX.md stays at docs/v3/INDEX.md, linking into the backlog
 * checkout. With no records found, build writes an INDEX that lists only the docs and says so. Everything is
 * computed in memory first, so a note that fails to parse changes nothing on disk.
 */

import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import {
	readdir, readFile, writeFile,
} from "node:fs/promises";
import {
	dirname, join, relative, resolve,
} from "node:path";
import { parseArgs } from "node:util";
import type { BuiltBacklog } from "./assemble.ts";
import { buildFromNotes } from "./assemble.ts";
import { changelogFragmentFor } from "./changelog.ts";
import {
	ledgerPathFor, NO_BACKLOG_MESSAGE, realLedgerPath, recordsRepoOf, resolveForLedger,
} from "./backlog-dir.ts";
import type {
	IndexedDoc, LedgerState, RecordLinks,
} from "./doc-index.ts";
import {
	docIndexFor, isIndexedDoc, liveBacklog,
} from "./doc-index.ts";
import { NoCacheError } from "./github.ts";
import { inFlightIds } from "./in-flight.ts";
import type {
	LedgerBases, LedgerEntry, ReviewKind,
} from "./ledger.ts";
import {
	fragmentsDirFor, ledgerBases, parseLedger, readLedger, renderLedgerIndex, reviewBlocked, shippedInOf, storiesDoneSince,
} from "./ledger.ts";
import {
	misplacedNotes, readNotes, writeNotes,
} from "./notes-dir.ts";
import { formatLiveReport, runLiveCheck } from "./live-check.ts";
import { designMatchProblems, parseBacklog } from "./parse.ts";
import { runPrecommit } from "./precommit.ts";
import type { ChangelogState } from "./records.ts";
import { frozenCompletions, recordProblems } from "./records.ts";
import type { SourceDocs } from "./source.ts";
import { sourceProblems } from "./source.ts";
import type { TextRecord } from "./text-records.ts";
import {
	BODY_KINDS, chains, newestSnapshots, parseFields, readRecords, recordsOnlyProblems, textRecordProblems,
} from "./text-records.ts";

const repoRoot = resolve(import.meta.dirname, "../..");
/** Where the records are (backlog-dir.ts): the defaults below come from it. */
const layout = resolveForLedger(repoRoot);

const { values, positionals } = parseArgs({
	allowPositionals: true,
	options: {
		dir: {
			type: "string",
		},
		docs: {
			type: "string",
		},
		audit: {
			type: "string",
		},
		index: {
			type: "string",
		},
		"backlog-only": {
			type: "boolean",
			default: false,
		},
		"in-flight": {
			type: "string",
		},
		quiet: {
			type: "boolean",
			default: false,
		},
		live: {
			type: "boolean",
			default: false,
		},
	},
});

const dir = resolve(values.dir ?? resolve(repoRoot, layout.notes ?? "docs/v3/backlog"));
/**
 * docs/v3: FEATURES.md, INTENT.md, the other docs and INDEX.md, always in the product checkout. Before S293 it was the
 * notes dir's parent; a `--dir` given without `--docs` keeps that, so a copy of the notes keeps its own docs.
 */
const docsDir = resolve(values.docs ?? (values.dir === undefined ? join(repoRoot, "docs/v3") : dirname(dir)));
/**
 * The ledger: `--audit`, else the reader's (`BT_AUDIT_LEDGER`, else the resolver's), with its folder by its real path
 * (backlog-dir.ts realLedgerPath, S293).
 */
const auditPath = realLedgerPath(resolve(values.audit ?? resolve(repoRoot, ledgerPathFor(repoRoot))));
/** The resolver's own ledger (its folder by its real path), or undefined with no records found. */
const resolverLedger = layout.ledger === undefined ? undefined : realLedgerPath(resolve(repoRoot, layout.ledger));
/**
 * audit.jsonl, or undefined when this run must build none:
 * - `--index` when given;
 * - else, when BT_AUDIT_LEDGER supplies the ledger (no `--audit`) and that ledger's folder is not the resolver's
 *   records folder (a copy's ledger elsewhere), beside it, so the copy keeps its own index;
 * - else, when BT_AUDIT_LEDGER names a ledger other than the resolver's in the records folder itself (a V item's
 *   VAULT-MIGRATION-AUDIT.md beside AUDIT.md), none: the index there is AUDIT.md's, and this run must never rebuild it
 *   from another ledger;
 * - else the resolver's, as before S293 (an explicit `--audit` without `--index` included).
 */
function indexFor(): string | undefined
{
	if (values.index !== undefined)
	{
		return resolve(values.index);
	}
	const resolverIndex = resolve(repoRoot, layout.index ?? "docs/v3/audit.jsonl");
	if (values.audit !== undefined || process.env.BT_AUDIT_LEDGER === undefined)
	{
		return resolverIndex;
	}
	if (resolverLedger === undefined || dirname(auditPath) !== dirname(resolverLedger))
	{
		return join(dirname(auditPath), "audit.jsonl");
	}
	return auditPath === resolverLedger ? resolverIndex : undefined;
}
const indexPath = indexFor();

async function readAudit(): Promise<string | undefined>
{
	return readFile(auditPath, "utf8").catch(() => undefined);
}

/**
 * Every ledger entry, in ledger order: the frozen AUDIT.md's, then its fragments' in stamp order
 * (ledger.ts readLedger, from the audit/ folder beside it: docs/v3/audit/ today, the backlog checkout's audit/ when
 * separate). The one place this tool reads the whole ledger. No AUDIT.md (a copy of the notes alone) is an empty
 * ledger.
 */
async function ledgerEntries(): Promise<LedgerEntry[]>
{
	return existsSync(auditPath) ? readLedger(auditPath) : [];
}

/** The frozen ledger's entries alone: AUDIT.md, which draws the pre-S156 line for records.ts. */
async function frozenEntries(): Promise<LedgerEntry[]>
{
	const audit = await readAudit();
	return audit === undefined ? [] : parseLedger(audit);
}

/** A story's changelog fragment as records.ts needs it (changelog.ts reads and parses it). */
function changelogState(id: string): ChangelogState
{
	try
	{
		return changelogFragmentFor(notesRoot(), id) === undefined ? "missing" : "present";
	}
	catch (error)
	{
		return {
			malformed: (error as Error).message,
		};
	}
}

/**
 * {@link changelogState} as this product tree should be asked it (records.ts's header): in the separate layout a done
 * story whose newest completion names a shipped commit (a `Shipped in` row or an anchor: ledger.ts shippedInOf) that
 * this checkout's HEAD doesn't contain answers `not-in-this-tree` (the coordinator's decision, S293 change review 1);
 * with neither it is checked strictly, as in today's layout, where the snapshot and the fragment ship in one tree.
 */
function changelogHere(): (id: string) => ChangelogState
{
	if (!existsSync(auditPath) || !recordsRepoOf(auditPath, repoRoot).separate)
	{
		return changelogState;
	}
	const entries = readLedger(auditPath);
	return (id) =>
	{
		const shipped = shippedInOf(auditPath, entries, id);
		if (shipped === undefined)
		{
			return changelogState(id);
		}
		try
		{
			execFileSync("git", ["merge-base", "--is-ancestor", shipped, "HEAD"], {
				cwd: repoRoot,
				stdio: "ignore",
			});
			return changelogState(id);
		}
		catch
		{
			// Not an ancestor, or a well-formed sha not in this checkout at all: this tree doesn't hold the story's commit
			// (the coordinator's decision, S293 change review 2: in CI a story branch's commit isn't fetched until it
			// merges, which is the case to skip). Only a story with no Shipped in row and no anchor is checked strictly.
			return "not-in-this-tree";
		}
	};
}

/** The product checkout the docs dir sits in (docs/v3 → two levels up), for changelog.d/ (S293: never the backlog checkout). */
const notesRoot = () => resolve(docsDir, "../..");

/** HEAD's short sha, for the As of line; "unknown" outside a git checkout. */
function head(): string
{
	try
	{
		return execFileSync("git", ["rev-parse", "--short", "HEAD"], {
			cwd: notesRoot(),
			encoding: "utf8",
			stdio: ["ignore", "pipe", "ignore"],
		}).trim();
	}
	catch
	{
		return "unknown";
	}
}

/** FEATURES.md and INTENT.md beside the backlog, which every story's **Source:** line is checked against (rule 19). */
async function readSourceDocs(): Promise<SourceDocs>
{
	return {
		features: await readFile(join(docsDir, "FEATURES.md"), "utf8"),
		intent: await readFile(join(docsDir, "INTENT.md"), "utf8"),
	};
}

/** docs/v3's own Markdown docs, for the docs index. */
async function readIndexedDocs(): Promise<IndexedDoc[]>
{
	const names = (await readdir(docsDir).catch(() => [] as string[])).filter(isIndexedDoc).sort();
	return Promise.all(names.map(async (path) => ({
		path,
		text: await readFile(join(docsDir, path), "utf8"),
	})));
}

/** Where the docs index lives: docs/v3/INDEX.md. */
const docIndexPath = () => join(docsDir, "INDEX.md");

function log(message: string)
{
	if (!values.quiet)
	{
		console.log(`backlog: ${message}`);
	}
}

/**
 * INDEX.md's text for a build, from the frame notes, the text records, the docs and the ledger. `live`
 * reads the issue cache (build only): `pnpm backlog:check` builds it with none, so it never reads the
 * cache and its verdict is the same at any commit (S164 AC 2).
 */
async function docIndex(built: BuiltBacklog, entries: LedgerEntry[], live = false): Promise<string>
{
	const ledger: LedgerState = {
		entries,
		head: head(),
	};
	const records = existsSync(auditPath) ? readRecords(fragmentsDirFor(auditPath)) : [];
	const backlog = live ? liveBacklog(notesRoot(), records) : undefined;
	if (live && backlog === undefined)
	{
		// To stderr, so the hooks (which silence stdout) still say it; the build itself succeeds.
		console.error("backlog: no issue cache, so INDEX.md lists only the recorded items: run pnpm backlog:sync");
	}
	for (const p of backlog?.problems ?? [])
	{
		console.error(`backlog: skipped issue #${p.issue}${p.id ? ` (${p.id})` : ""}: ${p.message}`);
	}
	return docIndexFor(built.notes, records, await readIndexedDocs(), ledger, backlog, recordLinks(), noRecords());
}

/**
 * Where INDEX.md's links go (S293 AC 2): the notes and the ledger relative to the docs dir, so today's layout gives
 * `backlog/frame/…` and `AUDIT.md` as before, and the separate one `../../.backlog/frame/…`; a note read from the
 * product tree's own notes dir (frame note 00's rules) keeps its product link.
 */
function recordLinks(): RecordLinks
{
	const frameOf = new Map<string, string>();
	for (const [key, from] of noteOrigin)
	{
		frameOf.set(key, relative(docsDir, from));
	}
	return {
		frame: relative(docsDir, dir),
		records: relative(docsDir, dirname(auditPath)),
		frameOf,
	};
}

/** Why the index lists only the docs (S293 AC 10): no records were found and no --audit names any. */
function noRecords(): string | undefined
{
	return existsSync(auditPath) ? undefined : `none found (${NO_BACKLOG_MESSAGE})`;
}

/**
 * The notes dirs read, in order (S293): the given `--dir` alone; else, in the separate layout, the product tree's own
 * docs/v3/backlog (frame note 00's rules stay with the code) and then the backlog checkout; else the resolver's one.
 * A key in more than one is the later dir's.
 */
const noteDirs = values.dir === undefined && layout.layout === "separate" && resolve(repoRoot, "docs/v3/backlog") !== dir
	? [resolve(repoRoot, "docs/v3/backlog"), dir]
	: [dir];
/** Each note read from a dir other than `dir`, by key: where build writes it back and where INDEX.md links it. */
const noteOrigin = new Map<string, string>();

/** Every note in {@link noteDirs}, keyed as readNotes keys them. */
async function readAllNotes(): Promise<Map<string, string>>
{
	const all = new Map<string, string>();
	for (const d of noteDirs)
	{
		for (const [key, text] of await readNotes(d))
		{
			all.set(key, text);
			if (d === dir)
			{
				noteOrigin.delete(key);
			}
			else
			{
				noteOrigin.set(key, d);
			}
		}
	}
	return all;
}

/** Writes each built note back to the dir it was read from (a new one to `dir`), as writeNotes does for one dir. */
async function writeAllNotes(current: Map<string, string>, wanted: Map<string, string>): Promise<void>
{
	for (const d of noteDirs)
	{
		const mine = (key: string) => (noteOrigin.get(key) ?? dir) === d;
		await writeNotes(d, new Map([...current].filter(([k]) => mine(k))), new Map([...wanted].filter(([k]) => mine(k))), log);
	}
}

/** The resolver's warnings (a folder passed over, S293 AC 1), printed once by the readers build and check. */
function printWarnings()
{
	for (const w of layout.warnings)
	{
		console.error(w);
	}
}

async function build()
{
	printWarnings();
	const notes = await readAllNotes();
	const built = buildFromNotes(notes, await readSourceDocs());
	const entries = await ledgerEntries();
	const index = await docIndex(built, entries, true);
	await writeAllNotes(notes, built.notes);
	log(`built ${built.notes.size} notes in ${noteDirs.join(" and ")}`);
	const none = noRecords();
	if (none === undefined && indexPath === undefined)
	{
		// To stderr, as the no-records note below: the hooks silence stdout.
		console.error(`backlog: ${auditPath} sits beside ${resolverLedger}, whose index this run must not rebuild, so no audit.jsonl is built (pass --index for one)`);
	}
	else if (none === undefined)
	{
		await writeFile(indexPath!, renderLedgerIndex(entries));
		log(`built ${indexPath} from the ledger`);
	}
	else
	{
		// A reader warns and goes on (S293 AC 10): to stderr, so the hooks (which silence stdout) still say it.
		console.error(`backlog: ${none}, so INDEX.md lists only the docs and no audit.jsonl is built`);
	}
	await writeFile(docIndexPath(), index);
	log(`built ${docIndexPath()}`);
}

async function check()
{
	printWarnings();
	if (values.live)
	{
		liveCheckCommand();
		return;
	}
	if (values["backlog-only"])
	{
		backlogOnlyCheck();
		return;
	}
	const notes = await readAllNotes();
	const built = buildFromNotes(notes, await readSourceDocs());
	// Built in memory so a broken index fails here; the file on disk is git-ignored and never compared.
	await docIndex(built, await ledgerEntries());
	const stale: string[] = [];
	for (const path of new Set([...notes.keys(), ...built.notes.keys()]))
	{
		if (notes.get(path) !== built.notes.get(path))
		{
			stale.push(join(noteOrigin.get(path) ?? dir, path));
		}
	}
	const problems = [
		...recordProblems(parseBacklog(built.backlog).stories, frozenCompletions(await frozenEntries()), changelogState),
		...(await recordedTextProblems(notes)),
	];
	if (stale.length > 0)
	{
		const misplaced = misplacedNotes(notes, built.notes);
		const moves = misplaced.length === 0 ? "" : `\nNotes in the wrong folder (pnpm backlog:build moves them):\n  ${misplaced.join("\n  ")}`;
		console.error(`backlog: out of date — run pnpm backlog:build. Would change:\n  ${stale.join("\n  ")}${moves}`);
		process.exitCode = 1;
	}
	if (problems.length > 0)
	{
		console.error(`backlog: finished stories with missing records, or inconsistent story text records:\n- ${problems.join("\n- ")}`);
		process.exitCode = 1;
	}
	if (stale.length === 0 && problems.length === 0)
	{
		log("the frame notes and the story text records are consistent");
	}
}

/**
 * `cli.ts check --backlog-only` (S293 AC 9): only what the records themselves must hold, read from the ledger's folder
 * alone (never the product tree, the issue cache or GitHub), so the commit helper (commit.ts) can run it before every
 * push in seconds, with no pnpm verify and no husky: every fragment parses (ledger.ts readLedger), the frozen AUDIT.md
 * still hashes to {@link FROZEN_AUDIT_SHA256}, and the text records' hashes, chains, one recorded item per ID and
 * fields blocks hold (text-records.ts textRecordProblems). Exit 1 naming each problem.
 */
function backlogOnlyCheck()
{
	// Always the pinned hash (ledger.ts FROZEN_AUDIT_SHA256): no environment variable can repin it (law L13). A test
	// fixture pins its own frozen ledger in its copy of ledger.ts (backlog-layout-fixture.ts copyTools).
	const problems = recordsOnlyProblems(auditPath);
	if (problems.length > 0)
	{
		console.error(`backlog: the records are inconsistent:\n- ${problems.join("\n- ")}`);
		process.exitCode = 1;
		return;
	}
	log("the records are consistent (fragments, AUDIT.md, text records)");
}

/**
 * `pnpm backlog:check --live` (S165): law L9's live parts over the issue cache, the tree's and
 * origin/stage's text records and GitHub's comments (live-check.ts). Only this reads the cache or the
 * network; the check without `--live` never does (S164 AC 2).
 */
function liveCheckCommand()
{
	try
	{
		const report = runLiveCheck(repoRoot);
		console.log(formatLiveReport(report));
		if (report.failures.length > 0)
		{
			process.exitCode = 1;
		}
	}
	catch (error)
	{
		console.error(`backlog: ${(error as Error).message}`);
		process.exitCode = error instanceof NoCacheError ? 2 : 1;
	}
}

/** The story or bug notes still in the notes dir (stories/<status>/S<N>.md, bugs/<status>/B<N>.md). */
function itemNotes(notes: Map<string, string>): string[]
{
	return [...notes.keys()].filter((p) => /^(stories|bugs)\/([^/]+\/)?[SB]\d+\.md$/.test(p)).map((p) => join(dir, p));
}

/**
 * Law L9's tree-reproducible part over the text records (S164 AC 2), read from the ledger's fragments
 * alone (never the cache or GitHub): the chain, hashes and fields blocks (text-records.ts), and, for
 * text recorded since the migration (a `create` or `edit` tip; migrated text already passed these
 * checks as a note at the migration's base), rule 19's Source and L8's design-match criterion. A story's
 * newest snapshot, when it records `done`, needs the story's changelog fragment and its `**Baseline:**` line; in the separate layout
 * the changelog only where this product tree holds the story's shipped commit ({@link changelogHere}).
 */
async function recordedTextProblems(notes: Map<string, string>): Promise<string[]>
{
	const records: TextRecord[] = readRecords(fragmentsDirFor(auditPath));
	const problems = textRecordProblems(records, itemNotes(notes));
	const changed = [...chains(records).values()]
		.map((c) => c.records.at(-1)!)
		.filter((tip) => tip.kind !== "migration" && tip.id.startsWith("S") && BODY_KINDS.includes(tip.kind));
	const stories = changed.flatMap((tip) =>
	{
		try
		{
			const fields = parseFields(tip.body, tip.id);
			return [{
				id: tip.id,
				status: "todo",
				source: /^\*\*Source:\*\*\s*(.+)$/m.exec(tip.body)?.[1]?.trim() ?? null,
				design: fields.design,
				body: tip.body,
			}];
		}
		catch
		{
			return []; // textRecordProblems already names a broken fields block
		}
	});
	problems.push(...sourceProblems(stories, await readSourceDocs()), ...designMatchProblems(stories));
	// Each story's newest snapshot only (text-records.ts newestSnapshots, the one rule, which checks.sh
	// story_snapshot_file shares): a fix round's `audit.sh story` leaves the older one behind (B917).
	const snapshots = [...newestSnapshots(records).values()].filter((r) => r.status === "done");
	problems.push(...recordProblems(snapshots.map((r) => ({
		id: r.id,
		status: "done",
		body: r.body,
	})), frozenCompletions(await frozenEntries()), changelogHere()));
	return problems;
}

async function preCommit()
{
	const result = runPrecommit(repoRoot);
	if (!result.ok)
	{
		console.error(`pre-commit: ${result.message}`);
		process.exitCode = 1;
		return;
	}
	if (result.restaged.length > 0)
	{
		log(`rebuilt and re-staged ${result.restaged.join(", ")}`);
	}
}

/** The review kind named after a ledger command (`ledger-base backlog`). */
function reviewKind(): ReviewKind
{
	const kind = positionals[1];
	if (kind !== "backlog" && kind !== "parity")
	{
		throw new Error(`${positionals[0]} needs 'backlog' or 'parity'`);
	}
	return kind;
}

/** Both debt bases of the kind (ledger.ts ledgerBases): the records' commit and the product commit. */
function bases(kinds?: LedgerEntry["kind"][]): LedgerBases
{
	const repo = recordsRepoOf(auditPath, repoRoot);
	return ledgerBases(repoRoot, repo.git, relative(repo.git, auditPath), reviewKind(), repo.separate, kinds);
}

/**
 * Prints the short sha of the commit the debt checks measure from, or nothing when no review is logged: in the
 * separate layout the product commit the newest review read, for the product drift.
 */
async function printLedgerBase()
{
	const base = bases().product;
	if (base)
	{
		console.log(base);
	}
}

/** Prints `<records' commit>\t<product commit>` (S293 AC 7), or nothing when no review is logged. */
async function printLedgerBases()
{
	const b = bases();
	if (b.records)
	{
		console.log(`${b.records}\t${b.product}`);
	}
}

/**
 * Prints the short sha of the commit that logged the newest review itself (no skip or answers entry), or nothing when
 * none is logged; in the separate layout `<product commit>+<records' commit>`, both of which a seed's `--since` needs.
 */
async function printReviewBase()
{
	const repo = recordsRepoOf(auditPath, repoRoot);
	const b = bases(["review"]);
	if (b.records)
	{
		console.log(repo.separate ? `${b.product}+${b.records}` : b.records);
	}
}

/** Prints the stories completed since the newest review of the kind, comma-separated (empty when none). */
async function printDoneSince()
{
	console.log(storiesDoneSince(await ledgerEntries(), reviewKind()).stories.join(", "));
}

/** Prints `blocked` when the review waits for the owner (ledger.ts reviewBlocked), else `clear`; an error prints neither. */
async function printReviewBlocked()
{
	console.log(reviewBlocked(await ledgerEntries(), reviewKind()) ? "blocked" : "clear");
}

/** Prints the items in flight (in-flight.ts): `--in-flight` when given, else the current run folder's claim files (backlog-dir.ts runState). */
async function printInFlight()
{
	console.log(inFlightIds(process.cwd(), values["in-flight"]).join(", "));
}

const commands: Record<string, () => Promise<void>> = {
	build,
	check,
	"pre-commit": preCommit,
	"ledger-base": printLedgerBase,
	"ledger-bases": printLedgerBases,
	"review-base": printReviewBase,
	"done-since": printDoneSince,
	"review-blocked": printReviewBlocked,
	"in-flight": printInFlight,
};

// lint-staged and hooks may append file paths; only the first positional is the command.
const command = commands[positionals[0] ?? ""];
if (!command)
{
	console.error("usage: cli.ts <build|check|pre-commit|ledger-base|ledger-bases|review-base|done-since|review-blocked <kind>|in-flight> [--dir <notes dir>] [--docs <docs dir>] [--audit <file>] [--index <file>] [--in-flight <IDs>] [--quiet] [--live|--backlog-only]");
	process.exitCode = 2;
}
else
{
	try
	{
		await command();
	}
	catch (error)
	{
		console.error(`backlog: ${(error as Error).message}`);
		process.exitCode = 1;
	}
}
