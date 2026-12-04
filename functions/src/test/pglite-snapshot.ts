/**
 * Global setup for the functions Node tests: migrates one PGlite per run and saves its data directory
 * (`dumpDataDir`), so each test file's `migratedPglite` loads its own copy of that instead of running
 * every migration again (owner, 2026-11-23, asked to add it to the verify-lock tooling pull request:
 * "yes, add those two to the same tooling pull request"). Loading took ~0.2 s against ~0.9–1.6 s for a
 * migration on a loaded machine.
 *
 * The file is keyed by a hash of the migrations folder, the installed PGlite and drizzle-orm and the
 * time zone (`snapshotKey`), so a changed migration, an upgrade or a run in another zone builds a new
 * one, and lives in the temp folder, shared by every worktree with the same migrations. It is written
 * to a temporary name and renamed, so a run in another worktree never reads half of it.
 * `migratedPglite` still runs the migrator after loading, so even a stale snapshot ends fully
 * migrated. The workerd tests' server (`pglite-server.ts`) is unaffected: its process never sets the
 * variable.
 */
import { createHash } from "node:crypto";
import {
	existsSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync,
} from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import {
	dirname, join, relative,
} from "node:path";
import type { TestProject } from "vitest/node";
import { MIGRATIONS_FOLDER, migratedPglite } from "../adapters/postgres/migrate.js";

declare module "vitest"
{
	interface ProvidedContext
	{
		/** The snapshot file {@link setup} wrote, read by `use-pglite-snapshot.ts` in each worker. */
		pgliteSnapshot: string;
	}
}

/**
 * The installed version of `name`, so a worktree that hasn't installed an upgrade yet never shares a newer one's
 * snapshot: the nearest package.json named `name` above its entry point (neither package exports its package.json).
 */
function installed(name: string): string
{
	let dir = dirname(createRequire(import.meta.url).resolve(name));
	for (;;)
	{
		const file = join(dir, "package.json");
		if (existsSync(file))
		{
			const pkg = JSON.parse(readFileSync(file, "utf8")) as { name?: string;
				version: string; };
			if (pkg.name === name) return pkg.version;
		}
		if (dirname(dir) === dir) throw new Error(`no package.json for ${name} above its entry point`);
		dir = dirname(dir);
	}
}

/**
 * The hash naming the snapshot: every file under `folder` (path and bytes, in a fixed order), the installed PGlite
 * (which writes the data directory) and drizzle-orm (whose migrator records what ran), and the process's time zone.
 * PGlite's initdb writes a zone into the data directory (`TimeZone`, `log_timezone`), picked by probing the process's
 * clock across many dates, so a snapshot built in one zone gave a run in another (`TZ=UTC` on a Mac set to Pacific
 * time) databases unlike a new PGlite (#942). The key hashes the IANA zone the process resolves, since zones with this
 * year's offsets in common can still differ in that probe (Los Angeles is `Etc/GMT+8` to PGlite, Vancouver
 * `Etc/GMT+7`), and this year's offsets on 1 January and 1 July, which change with the year or the time zone data.
 */
export function snapshotKey(folder: string = MIGRATIONS_FOLDER): string
{
	const hash = createHash("sha256");
	hash.update(`pglite ${installed("@electric-sql/pglite")}\ndrizzle-orm ${installed("drizzle-orm")}\n`);
	const year = new Date().getFullYear();
	hash.update(`zone ${Intl.DateTimeFormat().resolvedOptions().timeZone}\n`);
	hash.update(`utc offsets ${new Date(year, 0, 1).getTimezoneOffset()} ${new Date(year, 6, 1).getTimezoneOffset()}\n`);
	const files = (readdirSync(folder, {
		recursive: true,
		withFileTypes: true,
	}))
		.filter((entry) => entry.isFile())
		.map((entry) => join(entry.parentPath, entry.name))
		.sort();
	for (const file of files)
	{
		hash.update(`${relative(folder, file)}\n`);
		hash.update(readFileSync(file));
	}
	return hash.digest("hex").slice(0, 16);
}

/** Migrates a fresh PGlite and writes its data directory to `path`, atomically (a temporary name, then a rename). */
export async function writeSnapshot(path: string): Promise<void>
{
	const { pglite } = await migratedPglite();
	const dump = await pglite.dumpDataDir("none");
	await pglite.close();
	const partial = `${path}.${process.pid}.partial`;
	writeFileSync(partial, Buffer.from(await dump.arrayBuffer()));
	renameSync(partial, path);
}

/**
 * Marks the snapshot at `path` used (its modified time, which another worktree's clean-up in {@link setup} reads), or
 * builds it when it is missing, so a run about to load it never finds it gone or a day old.
 */
export async function markSnapshotUsed(path: string): Promise<void>
{
	try
	{
		const now = new Date();
		utimesSync(path, now, now);
	}
	catch
	{
		// Missing (or not ours to mark): build it. writeSnapshot renames over it, so another run's copy is never half-read.
		if (!existsSync(path)) await writeSnapshot(path);
	}
}

/**
 * Vitest's global setup: builds the snapshot when no run has yet, and hands its path to the workers. A leftover
 * `.partial` over an hour old (a run killed while writing) is removed first, and so is another key's snapshot unused
 * for a day (#951): each migration, upgrade or time-zone change keys a new ~40 MB one, and nothing else removes the
 * old. A run marks its own snapshot used as it starts, and again before each rerun of the CLI's watch mode (global
 * setup doesn't run again then, so a watch session left open over a day would otherwise lose it to another worktree's
 * clean-up), so one a run is still loading is never a day old. The hook covers the CLI's watch reruns only: Vitest's
 * programmatic `runTestSpecifications`, which some editor extensions call, fires no rerun event. `dir` is the temp
 * folder unless a test passes its own (Vitest passes the project only). `migratedPglite` names the file if one fails
 * to load.
 */
export default async function setup(project: TestProject, dir: string = tmpdir()): Promise<void>
{
	const name = `bt-pglite-${snapshotKey()}.tar`;
	const path = join(dir, name);
	for (const other of readdirSync(dir).filter((file) => file.startsWith("bt-pglite-") && file !== name))
	{
		// A `.partial` only once an hour old: a younger one may be another worktree's run still writing.
		const maxAge = other.endsWith(".partial") ? 3_600_000 : other.endsWith(".tar") ? 86_400_000 : undefined;
		if (maxAge === undefined) continue;
		// Another worktree may delete it first, or it may be another user's: a failed clean-up never fails the run.
		try
		{
			const file = join(dir, other);
			// Not atomic: another run can mark this file in the microseconds between the stat and the removal, after it
			// went a day unused. Its load then fails with ENOENT naming the file (`readFileSync` in `migratedPglite`), and
			// its next run or watch rerun builds it again. Claiming the file by a rename first would open a longer window.
			if (Date.now() - statSync(file).mtimeMs > maxAge) rmSync(file, {
				force: true,
			});
		}
		catch
		{
			continue;
		}
	}
	await markSnapshotUsed(path);
	project.onTestsRerun(() => markSnapshotUsed(path));
	project.provide("pgliteSnapshot", path);
}
