/**
 * The migrated-PGlite snapshot the functions tests copy per file (pglite-snapshot.ts): each copy is
 * isolated and fully migrated, a stale snapshot still ends migrated, and the key changes with the
 * migrations and the time zone.
 */
import {
	existsSync, mkdtempSync, readFileSync, rmSync, statSync, utimesSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { PGlite } from "@electric-sql/pglite";
import { sql } from "drizzle-orm";
import type { SQL } from "drizzle-orm";
import {
	afterAll, afterEach, beforeAll, describe, expect, inject, it, vi,
} from "vitest";
import {
	appliedMigrations, committedMigrations, migratedPglite, PGLITE_SNAPSHOT_ENV,
} from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import { FIRST_WHEN, migrationsWith } from "./migrations-folder.js";
import setup, { snapshotKey, writeSnapshot } from "./pglite-snapshot.js";

let dir = "";
const runSnapshot = process.env[PGLITE_SNAPSHOT_ENV];

/** The migrations `db` has recorded, as `appliedMigrations` reads them. */
async function applied(db: PostgresDb)
{
	return appliedMigrations(async <T extends Record<string, unknown>>(query: SQL) => (await db.execute(query) as unknown as { rows: T[] }).rows);
}

const committed = committedMigrations().map(({ createdAt, hash }) => ({
	createdAt,
	hash,
}));

beforeAll(() =>
{
	dir = mkdtempSync(join(tmpdir(), "bt-pglite-snapshot-"));
});

afterEach(() =>
{
	if (runSnapshot === undefined) delete process.env[PGLITE_SNAPSHOT_ENV];
	else process.env[PGLITE_SNAPSHOT_ENV] = runSnapshot;
});

afterAll(() =>
{
	rmSync(dir, {
		recursive: true,
		force: true,
	});
});

describe("the migrated PGlite snapshot", () =>
{
	it("is what this worker's migratedPglite loads (use-pglite-snapshot.ts)", () =>
	{
		expect(runSnapshot).toBe(inject("pgliteSnapshot"));
		expect(runSnapshot).toContain(`bt-pglite-${snapshotKey()}`);
	});

	it("gives every load its own fully migrated database", async () =>
	{
		const path = join(dir, "snapshot.tar");
		await writeSnapshot(path);
		process.env[PGLITE_SNAPSHOT_ENV] = path;
		const a = await migratedPglite();
		const b = await migratedPglite();
		expect(await applied(a.db)).toEqual(committed);
		expect(await applied(b.db)).toEqual(committed);
		await a.db.execute(sql`CREATE TABLE only_in_a (x int)`);
		const [row] = (await b.db.execute(sql`SELECT to_regclass('only_in_a') IS NULL AS absent`) as unknown as { rows: { absent: boolean }[] }).rows;
		expect(row?.absent).toBe(true);
		await a.pglite.close();
		await b.pglite.close();
	});

	it("loads the snapshot, and still ends fully migrated from a stale one", async () =>
	{
		// An initialised database with no migrations, only a marker table: dumpDataDir never settles before
		// the database is ready.
		const empty = new PGlite();
		await empty.waitReady;
		await empty.exec("CREATE TABLE snapshot_marker (x int)");
		const path = join(dir, "empty.tar");
		writeFileSync(path, Buffer.from(await (await empty.dumpDataDir("none")).arrayBuffer()));
		await empty.close();
		process.env[PGLITE_SNAPSHOT_ENV] = path;
		const stale = await migratedPglite();
		const [marker] = (await stale.db.execute(sql`SELECT to_regclass('snapshot_marker') IS NOT NULL AS present`) as unknown as { rows: { present: boolean }[] }).rows;
		expect(marker?.present).toBe(true);
		expect(await applied(stale.db)).toEqual(committed);
		await stale.pglite.close();
	});

	it("migrates a fresh database when no snapshot is set", async () =>
	{
		delete process.env[PGLITE_SNAPSHOT_ENV];
		const fresh = await migratedPglite();
		expect(await applied(fresh.db)).toEqual(committed);
		await fresh.pglite.close();
	});

	it("names the snapshot file when it can't be loaded", async () =>
	{
		const path = join(dir, "corrupt.tar");
		writeFileSync(path, "not a data directory");
		process.env[PGLITE_SNAPSHOT_ENV] = path;
		await expect(migratedPglite()).rejects.toThrow(path);
	});

	it("is keyed by the migrations, so a changed folder builds a new one", () =>
	{
		const folder = migrationsWith([{
			tag: "9999_extra",
			sql: "CREATE TABLE extra (x int);",
			when: FIRST_WHEN + 1,
		}]);
		expect(snapshotKey(folder)).not.toBe(snapshotKey());
		expect(snapshotKey()).toBe(snapshotKey());
		rmSync(folder, {
			recursive: true,
			force: true,
		});
	});

	// PGlite's initdb writes the process's time zone into the data directory (`TimeZone`, `log_timezone`), so a snapshot
	// built in one zone loaded by a run in another gave every database that zone, unlike a new PGlite (#942).
	it("is keyed by the time zone, so a run in another zone builds its own (#942)", () =>
	{
		const zone = process.env.TZ;
		try
		{
			process.env.TZ = "America/Los_Angeles";
			const pacific = snapshotKey();
			process.env.TZ = "UTC";
			const utc = snapshotKey();
			expect(utc).not.toBe(pacific);
			expect(snapshotKey()).toBe(utc);
			// The same UTC offsets on 1 January and 1 July as Los Angeles, yet a new PGlite gives it `Etc/GMT+7`, not
			// `Etc/GMT+8`: initdb probes the zone's history, so the offsets alone don't name the zone PGlite picks.
			process.env.TZ = "America/Vancouver";
			expect(snapshotKey()).not.toBe(pacific);
		}
		finally
		{
			if (zone === undefined) delete process.env.TZ;
			else process.env.TZ = zone;
		}
	});

	it("hands the existing snapshot's path to the workers without rebuilding it", async () =>
	{
		const provide = vi.fn();
		const onTestsRerun = vi.fn();
		await setup({
			provide,
			onTestsRerun,
		} as unknown as Parameters<typeof setup>[0]);
		expect(provide).toHaveBeenCalledWith("pgliteSnapshot", runSnapshot);
		expect(onTestsRerun).toHaveBeenCalledOnce();
	});

	// Every migration, package upgrade or time-zone change keys a new ~40 MB snapshot, and nothing removed the old
	// ones: the owner's temp folder held about 30 (#951). Run in a private folder with a stand-in for the run's own
	// snapshot, so ageing it never lets another worktree's run delete the real one.
	it("removes other keys' snapshots unused for a day, keeping its own and younger ones (#951)", async () =>
	{
		const folder = mkdtempSync(join(dir, "clean-up-"));
		const own = join(folder, `bt-pglite-${snapshotKey()}.tar`);
		const stale = join(folder, "bt-pglite-stale.tar");
		const young = join(folder, "bt-pglite-young.tar");
		const hoursAgo = (hours: number) => new Date(Date.now() - hours * 3_600_000);
		// Its own key two days unused: only the name check keeps it (a removed one would be rebuilt, a real snapshot).
		writeFileSync(own, "this run's snapshot");
		utimesSync(own, hoursAgo(48), hoursAgo(48));
		// Just past and just short of a day, so only a limit between 23 and 25 hours passes.
		writeFileSync(stale, "an old key's snapshot");
		utimesSync(stale, hoursAgo(25), hoursAgo(25));
		writeFileSync(young, "another worktree's snapshot");
		utimesSync(young, hoursAgo(23), hoursAgo(23));
		await setup({
			provide: vi.fn(),
			onTestsRerun: vi.fn(),
		} as unknown as Parameters<typeof setup>[0], folder);
		expect({
			stale: existsSync(stale),
			young: existsSync(young),
			// A boolean, not the contents: a rebuilt snapshot is ~40 MB, too big for a failure's diff.
			ownKept: readFileSync(own, "utf8") === "this run's snapshot",
		}).toEqual({
			stale: false,
			young: true,
			ownKept: true,
		});
		expect(Date.now() - statSync(own).mtimeMs).toBeLessThan(60_000);
	});

	// Global setup runs once, but `pnpm --filter functions exec vitest` (watch mode) reruns for as long as it is open: a
	// session left over a day had its snapshot removed by another worktree's run, and every PGlite test then failed.
	it("marks its snapshot used again before each watch rerun, and rebuilds it if it is gone", async () =>
	{
		const folder = mkdtempSync(join(dir, "rerun-"));
		const own = join(folder, `bt-pglite-${snapshotKey()}.tar`);
		writeFileSync(own, "this run's snapshot");
		let rerun: (() => Promise<void> | void) | undefined;
		await setup({
			provide: vi.fn(),
			onTestsRerun: (handler: () => Promise<void> | void) =>
			{
				rerun = handler;
			},
		} as unknown as Parameters<typeof setup>[0], folder);
		expect(rerun).toBeTypeOf("function");
		const twoDaysAgo = new Date(Date.now() - 2 * 86_400_000);
		utimesSync(own, twoDaysAgo, twoDaysAgo);
		await rerun?.();
		expect(Date.now() - statSync(own).mtimeMs).toBeLessThan(60_000);
		rmSync(own);
		await rerun?.();
		process.env[PGLITE_SNAPSHOT_ENV] = own;
		const rebuilt = await migratedPglite();
		expect(await applied(rebuilt.db)).toEqual(committed);
		await rebuilt.pglite.close();
	});
});
