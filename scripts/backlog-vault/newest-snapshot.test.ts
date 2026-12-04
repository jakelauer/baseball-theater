/**
 * One "newest snapshot" rule (S308 AC 6, #920 from B917): text-records.ts newestSnapshots and checks.sh
 * story_snapshot_file, given the same fragments, pick the same file for each story. A stamp is fixed-width UTC
 * (ledger.ts FRAGMENT_NAME), so no two stamps sort differently as names and as times; what can disagree is a date
 * folder and its stamp (before B948 a folder took the local date), and two fragments sharing a name in two folders,
 * both of which the fragments below hold.
 */
import { spawnSync } from "node:child_process";
import {
	mkdirSync, mkdtempSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
	describe, expect, it,
} from "vitest";
import { SCRIPTS } from "./backlog-layout-fixture.ts";
import {
	newestSnapshots, readRecords, renderRecord,
} from "./text-records.ts";

describe("one newest-snapshot rule (S308 AC 6)", () =>
{
	it("S308 AC 6: newestSnapshots and story_snapshot_file pick the same snapshot for each story", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s308-snapshots-"));
		try
		{
			const snapshot = (folder: string, stamp: string, id: string, body: string) =>
			{
				mkdirSync(join(dir, "audit", folder), {
					recursive: true,
				});
				writeFileSync(join(dir, "audit", folder, `${stamp}-${id}-snapshot.md`), renderRecord({
					kind: "snapshot",
					id,
					date: folder,
					stamp,
					head: "abc",
					body,
					status: "done",
				}));
			};
			// S1: three in one folder, a fix round's newer snapshot last.
			snapshot("2026-11-21", "20261121T000001Z", "S1", "first");
			snapshot("2026-11-21", "20261121T000003Z", "S1", "third");
			snapshot("2026-11-21", "20261121T000002Z", "S1", "second");
			// S2: the folders disagree with the stamps (a local evening folder before B948): the stamp decides, not the path.
			snapshot("2026-12-04", "20261203T230000Z", "S2", "older, in the later folder");
			snapshot("2026-12-03", "20261204T010000Z", "S2", "newer, in the earlier folder");
			// S3: one name in two folders: the whole path breaks the tie.
			snapshot("2026-11-22", "20261122T000000Z", "S3", "in the earlier folder");
			snapshot("2026-11-23", "20261122T000000Z", "S3", "in the later folder");
			// S4: one snapshot.
			snapshot("2026-11-24", "20261124T000000Z", "S4", "only");
			writeFileSync(join(dir, "AUDIT.md"), "# Ledger\n");

			const records = readRecords(join(dir, "audit"));
			const ts = newestSnapshots(records);
			// The order the records come in doesn't move the pick.
			const files = (m: ReturnType<typeof newestSnapshots>) => Object.fromEntries([...m].map(([id, r]) => [id, r.file]));
			expect(files(newestSnapshots([...records].reverse()))).toEqual(files(ts));
			expect(Object.fromEntries([...ts].map(([id, r]) => [id, r.body]))).toEqual({
				S1: "third",
				S2: "newer, in the earlier folder",
				S3: "in the later folder",
				S4: "only",
			});
			for (const id of ["S1", "S2", "S3", "S4"])
			{
				const sh = spawnSync("bash", ["-c", `. "${join(SCRIPTS, "lib/checks.sh")}"; story_snapshot_file ${id}`], {
					cwd: dir,
					encoding: "utf8",
					env: {
						...process.env,
						BT_AUDIT_LEDGER: join(dir, "AUDIT.md"),
					},
				});
				expect(sh.stdout.trim(), `${id}: ${sh.stderr}`).toBe(join(dir, "audit", ts.get(id)!.file));
			}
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
