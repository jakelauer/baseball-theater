/**
 * `pnpm ai:export-training --from YYYY-MM-DD --to YYYY-MM-DD [--out <file>]` (S176 AC 8): writes every AI item whose
 * verdict fell in the inclusive range of UTC days as JSON lines, for a future fine-tune or evaluation (the owner chose
 * *"No fine-tune (Recommended)"* for now; this log is what keeps one possible): its facts, prompt version, models, every
 * round, verdict, published text and the owner's correction. To `--out` (a path from where the command was typed) or,
 * without it, standard output. It reads the database `BT_DATABASE_URL` names, else the local one `pnpm dev` starts. The
 * items hold game data and the owner's own words, no fan's data.
 */
import { writeFile } from "node:fs/promises";
import path from "node:path";
import type { AiOutputLogItem } from "@bt/domain";
import type { AiOutputRepository } from "@bt/ports";
import { PostgresAiOutputRepository } from "../adapters/postgres/ai-repos.js";
import { parseClipExportArgs } from "./clip-engagement-export.js";
import { runDatabaseExport } from "./database-export.js";

/** Printed with every argument error. */
export const AI_EXPORT_USAGE = "usage: pnpm ai:export-training --from YYYY-MM-DD --to YYYY-MM-DD [--out <file>]";

/** One line of the export: what a training or evaluation run reads of an item. */
export function trainingLine(item: AiOutputLogItem): string
{
	return `${JSON.stringify({
		id: item.id,
		job: item.job,
		subject: item.subject,
		facts: item.facts,
		promptVersion: item.promptVersion,
		models: {
			writer: item.writerModel,
			checker: item.checkerModel,
		},
		rounds: item.rounds,
		verdict: item.verdict,
		published: item.published,
		correction: item.correction,
	})}\n`;
}

/**
 * Runs the export against `outputs` and answers the exit code: 0 once the range's items are written (none is still a
 * success), 2 for arguments it can't read (the same rules as the clip export's), with the reason on `io.error`.
 */
export async function runAiTrainingExport(outputs: AiOutputRepository, argv: readonly string[], io: { cwd: string;
	stdout: (text: string) => void;
	error: (text: string) => void; }): Promise<number>
{
	let args: ReturnType<typeof parseClipExportArgs>;
	try
	{
		args = parseClipExportArgs(argv);
	}
	catch (error)
	{
		io.error(`${(error as Error).message.split("\n")[0]}\n${AI_EXPORT_USAGE}`);
		return 2;
	}
	const lines = (await outputs.list({
		fromDay: args.from,
		toDay: args.to,
	})).map(trainingLine).join("");
	if (args.out === null) io.stdout(lines);
	else await writeFile(path.resolve(io.cwd, args.out), lines);
	return 0;
}

if (import.meta.main)
{
	await runDatabaseExport("ai:export-training", (db, io) => runAiTrainingExport(new PostgresAiOutputRepository(db), process.argv.slice(2), io));
}
