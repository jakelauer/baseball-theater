/**
 * What the database exports share when run as a command (S174's clip counts, S176's AI training export): open the
 * database `BT_DATABASE_URL` names, else the local one `pnpm dev` starts; run the export with the process's output and
 * the directory the command was typed in (`pnpm --filter … exec` runs in functions/, so a relative `--out` is read from
 * `INIT_CWD`); set the exit code; close the database whatever happens. Import-safe: nothing runs at import.
 */
import { openPostgres } from "../adapters/postgres/connect.js";
import { localConnectionString } from "../adapters/postgres/local.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";

/** The output an export writes to and the directory a relative `--out` is read from. */
export type ExportIo = {
	cwd: string;
	stdout: (text: string) => void;
	error: (text: string) => void;
};

/** Runs `run` on the database as the command `name` (its errors prefixed `[name]`), and sets the process's exit code. */
export async function runDatabaseExport(name: string, run: (db: PostgresDb, io: ExportIo) => Promise<number>): Promise<void>
{
	const { db, close } = await openPostgres(process.env.BT_DATABASE_URL ?? localConnectionString());
	try
	{
		process.exitCode = await run(db, {
			cwd: process.env.INIT_CWD ?? process.cwd(),
			stdout: (text) => process.stdout.write(text),
			error: (text) => console.error(`[${name}] ${text}`),
		});
	}
	finally
	{
		await close();
	}
}
