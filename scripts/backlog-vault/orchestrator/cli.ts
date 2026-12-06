import { join } from "node:path";
import { parseArgs } from "node:util";
import {
	claudeAuth, claudeReviewer, claudeWorker,
} from "./claude.ts";
import { drive } from "./controller.ts";
import { Fixture, initialize } from "./fixture.ts";
import { Store } from "./store.ts";
import type { Profile } from "./store.ts";

function integer(value: string, minimum: number, maximum: number): number
{
	const result = Number(value);
	if (!Number.isInteger(result) || result < minimum || result > maximum)
	{
		throw new Error(`expected an integer in ${minimum}–${maximum}`);
	}
	return result;
}

/** Fixture controller CLI. Status and control commands can run in another terminal. */
export async function main(argv: string[]): Promise<void>
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			dir: {
				type: "string",
			},
			limit: {
				type: "string",
				default: "1",
			},
			parallel: {
				type: "string",
				default: "1",
			},
			delay: {
				type: "string",
				default: "0",
			},
			profile: {
				type: "string",
				default: "fixture",
			},
			claude: {
				type: "string",
				default: "claude",
			},
			"confirm-subscription": {
				type: "boolean",
			},
			events: {
				type: "boolean",
			},
		},
	});
	const [command] = positionals;
	if (!command || positionals.length !== 1 || (command !== "doctor" && !values.dir))
	{
		throw new Error("usage: orchestrator/cli.ts <init|start|status|pause|resume|stop|doctor> --dir <disposable-directory>");
	}
	if (command === "init")
	{
		console.log(JSON.stringify({
			directory: initialize(values.dir!),
		}));
		return;
	}
	if (command === "doctor")
	{
		console.log(JSON.stringify(await claudeAuth(values.claude, process.cwd())));
		return;
	}

	const fixture = new Fixture(values.dir!, integer(values.delay, 0, 60_000));
	const store = new Store(join(fixture.root, "run.sqlite"));
	const interrupt = () => store.control("stopped");
	try
	{
		switch (command)
		{
			case "start":
			case "resume":
			{
				const profile = command === "start" ? values.profile : store.read()?.profile ?? "fixture";
				if (profile !== "fixture" && profile !== "claude-review" && profile !== "claude")
				{
					throw new Error("unsupported review profile");
				}
				if (profile !== "fixture")
				{
					if (!values["confirm-subscription"])
					{
						throw new Error("confirm the subscription and that metered extra usage is off before launching");
					}
					if (!(await claudeAuth(values.claude, fixture.repo)).subscription)
					{
						throw new Error("Claude subscription authentication is required");
					}
				}
				process.once("SIGINT", interrupt);
				process.once("SIGTERM", interrupt);
				const limits = command === "start"
					? {
						limit: integer(values.limit, 1, profile === "fixture" ? 5 : 1),
						parallel: integer(values.parallel, 1, profile === "fixture" ? 3 : 1),
						profile: profile as Profile,
					}
					: undefined;
				await drive(fixture, store, limits, undefined, profile !== "fixture" ? claudeReviewer(values.claude) : undefined,
					profile === "claude" ? claudeWorker(values.claude) : undefined);
				break;
			}
			case "pause":
				store.control("paused");
				break;
			case "stop":
				store.control("stopped");
				break;
			case "status":
				break;
			default:
				throw new Error(`unknown controller command ${command}`);
		}
		const run = store.read();
		console.log(JSON.stringify({
			run: run ?? null,
			...(values.events ? {
				events: store.events(),
			} : {}),
		}, null, 2));
	}
	finally
	{
		process.removeListener("SIGINT", interrupt);
		process.removeListener("SIGTERM", interrupt);
		store.close();
	}
}

if (import.meta.main)
{
	try
	{
		await main(process.argv.slice(2));
	}
	catch (error)
	{
		console.error(error instanceof Error ? error.message : error);
		process.exitCode = 1;
	}
}
