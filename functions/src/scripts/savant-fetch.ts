/**
 * The private Savant package in CI and the deploy (ADR-031 rule 7, S296): `fetch` clones the pinned commit of
 * `jakelauer/baseball-theater-savant` (`btSavant.commit` in `functions/package.json`) into `$RUNNER_TEMP` before BT's
 * `pnpm install --frozen-lockfile`, installs it and exports `BT_SAVANT_DIR`, so the install's link script
 * (`savant-link.ts`) composes it; `check` runs after the install and says which package was composed.
 *
 * Read access is one secret the owner adds, `SAVANT_DEPLOY_KEY`: the private half of a read-only deploy key on the
 * private repository, given in the environment. It is written to a file only the runner's user can read, used for the
 * one `git fetch`, and removed as soon as that fetch ends, before anything else runs (the workflow removes it again in a
 * later step); it is never printed. No command this runs gets the key in its environment, and the package's install runs
 * no dependency script (`--ignore-scripts`), so third-party code never runs beside the key. With `--require` (a push
 * to `stage` or `main`, and every staging and production deploy) a missing key, a failed clone or a composed ref that
 * isn't the pin fails the job, before anything deploys (the owner: *"Fail the deploy (Recommended)"*, extended to
 * staging and CI with ADR-031's acceptance). With `--optional` (a pull request) a missing key, as a fork's pull request
 * has, runs the public path (the stub) and says so in the job summary.
 *
 * Node runs it as it is (type stripping), before anything is installed, so it imports only `node:` modules.
 */
import { execFileSync } from "node:child_process";
import {
	appendFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

/** The private repository, over SSH (a deploy key reads only over SSH). */
export const SAVANT_REPOSITORY = "git@github.com:jakelauer/baseball-theater-savant.git";

/**
 * GitHub's published SSH host key (docs.github.com, "GitHub's SSH key fingerprints"), pinned so the clone trusts only
 * github.com and never accepts a key it is shown for the first time. A public key, not a secret.
 */
export const GITHUB_HOST_KEY = "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl";

/** The env var holding the deploy key's private half (an Actions secret; never printed). */
export const SAVANT_KEY_ENV = "SAVANT_DEPLOY_KEY";

/**
 * How a command is run: `execFileSync`'s shape, so the tests drive it with a fake. `env` is required, so no command can
 * inherit this process's environment (which holds the key) by leaving it out.
 */
export type Runner = (command: string, args: string[], options: { cwd?: string;
	env: NodeJS.ProcessEnv; }) => string;

/** What one call did: the lines it printed (and wrote to the job summary), and whether the job may go on. */
export type SavantFetchResult = { ok: boolean;
	lines: string[]; };

/**
 * The pin: the package commit `functions/package.json` names (`btSavant.commit`), or undefined when none is named. A
 * value that is there but not a full commit sha (40 lowercase hex) throws, naming it, rather than reading as no pin.
 * `pinnedSavantRef` (`functions/src/deploy/build-inputs.ts`) applies the same rule: both scripts run before the
 * install under Node's type stripping, importing only `node:` modules, so neither can import the other.
 */
export function savantPin(packageJson: string): string | undefined
{
	const commit = (JSON.parse(packageJson) as { btSavant?: { commit?: unknown } }).btSavant?.commit;
	if (commit === undefined) return undefined;
	if (typeof commit === "string" && /^[0-9a-f]{40}$/.test(commit)) return commit;
	throw new Error(`functions/package.json's btSavant.commit, ${JSON.stringify(commit)}, is not a full commit sha (40 lowercase hex)`);
}

/**
 * Where `fetch` works: `$RUNNER_TEMP` in Actions, else a new folder under the system's temp folder, never inside the
 * repository's tree (where a `git add -A` could commit the private package's code).
 */
export function savantFetchTmp(env: NodeJS.ProcessEnv): string
{
	return env.RUNNER_TEMP || mkdtempSync(join(tmpdir(), "bt-savant-fetch-"));
}

/**
 * `fetch`: clones the pinned commit into `<tmp>/baseball-theater-savant` with the key in `env`, installs it, and returns
 * the line for `GITHUB_ENV`. Without a key, or when the clone fails, `required` decides: fail, or run the public path.
 * The key's file lives only for the one `git fetch`; every command runs with `env` less the key.
 */
export function fetchSavant(input: { pin: string | undefined;
	env: NodeJS.ProcessEnv;
	tmp: string;
	required: boolean;
	run: Runner; }): SavantFetchResult & { exportDir?: string }
{
	const {
		pin, env, tmp, required, run,
	} = input;
	const publicPath = (why: string): SavantFetchResult => (required
		? {
			ok: false,
			lines: [`savant: ${why}; this job composes the private Savant package or fails (ADR-031 rule 7), so it stops here`],
		}
		: {
			ok: true,
			lines: [`savant: ${why}; this run builds the public path (the stub, which asks Savant nothing)`],
		});
	if (!pin) return publicPath("functions/package.json names no btSavant.commit pin");
	const key = env[SAVANT_KEY_ENV];
	if (!key) return publicPath(`no ${SAVANT_KEY_ENV} (a fork's pull request, or the secret is not set)`);
	const dir = join(tmp, "baseball-theater-savant");
	const keyFile = join(tmp, "savant-deploy-key");
	const knownHosts = join(tmp, "savant-known-hosts");
	const removeKeyFiles = (): void =>
	{
		for (const file of [keyFile, knownHosts]) rmSync(file, {
			recursive: true,
			force: true,
		});
	};
	// Every command's environment: the caller's, less the key.
	const cleanEnv: NodeJS.ProcessEnv = {
		...env,
	};
	delete cleanEnv[SAVANT_KEY_ENV];
	try
	{
		mkdirSync(tmp, {
			recursive: true,
		});
		rmSync(dir, {
			recursive: true,
			force: true,
		});
		mkdirSync(dir, {
			recursive: true,
		});
		run("git", ["init", "-q"], {
			cwd: dir,
			env: cleanEnv,
		});
		try
		{
			// Written right before the fetch, and inside this try, so the files exist only while it runs and a failed
			// write of either still reaches the `finally` that removes both.
			writeFileSync(keyFile, key.endsWith("\n") ? key : `${key}\n`, {
				mode: 0o600,
			});
			writeFileSync(knownHosts, `${GITHUB_HOST_KEY}\n`);
			// The key reaches git only as the file ssh reads; the fetch's environment doesn't carry it. git runs
			// GIT_SSH_COMMAND through a shell, so the paths are quoted.
			run("git", ["fetch", "-q", "--depth", "1", SAVANT_REPOSITORY, pin], {
				cwd: dir,
				env: {
					...cleanEnv,
					GIT_SSH_COMMAND: `ssh -i '${keyFile}' -o IdentitiesOnly=yes -o UserKnownHostsFile='${knownHosts}' -o StrictHostKeyChecking=yes`,
				},
			});
		}
		finally
		{
			// Gone before anything else runs, the package's install above all.
			removeKeyFiles();
		}
		run("git", ["checkout", "-q", "FETCH_HEAD"], {
			cwd: dir,
			env: cleanEnv,
		});
		const head = run("git", ["rev-parse", "HEAD"], {
			cwd: dir,
			env: cleanEnv,
		}).trim();
		if (head !== pin) throw new Error(`the clone is at ${head}, not the pin ${pin}`);
		// No dependency script runs: BT composes only the package's source and its runtime dependency (zod), and never
		// runs the package's own tests or tools here.
		run("pnpm", ["install", "--frozen-lockfile", "--ignore-scripts"], {
			cwd: dir,
			env: cleanEnv,
		});
	}
	catch (error)
	{
		// A key was given, so the job meant to compose the package: a failure is never quietly the public path.
		return {
			ok: false,
			lines: [`savant: could not fetch the private Savant package at ${pin}: ${error instanceof Error ? error.message.split("\n")[0] : String(error)}`],
		};
	}
	finally
	{
		removeKeyFiles();
	}
	return {
		ok: true,
		lines: [`savant: fetched the private Savant package at ${pin} into ${dir}`],
		exportDir: dir,
	};
}

/**
 * `check`: which package the install composed (`functions/.savant-ref`), and with `required`, that it is the pin. With
 * no ref written (the link script never ran), it says so rather than naming a package.
 */
export function checkComposed(ref: string | undefined, pin: string | undefined, required: boolean): SavantFetchResult
{
	const composed = ref?.trim() || undefined;
	const what = composed ?? "no package (it wrote no functions/.savant-ref)";
	if (required && (!pin || composed !== pin))
	{
		return {
			ok: false,
			lines: [`savant: the install composed ${what}, not the pinned package ${pin ?? "(none named)"}; this job needs the private package (ADR-031 rule 7)`],
		};
	}
	if (composed === undefined)
	{
		return {
			ok: true,
			lines: ["savant: the install wrote no functions/.savant-ref, so which Savant package it composed is unknown"],
		};
	}
	return {
		ok: true,
		lines: [composed === "stub" ? "savant: composed the stub (the public path): Savant is asked nothing" : `savant: composed the private Savant package at ${composed}`],
	};
}

/*
 * Node's own main-module check, as build-inputs.ts's (#937), not a path comparison: `import.meta.url` is the file's real
 * path while `process.argv[1]` stays as typed, so comparing them never ran the command from a symlinked folder.
 */
/* v8 ignore start -- the command line itself; fetchSavant and checkComposed are what the tests drive */
if (import.meta.main)
{
	const [command, mode] = process.argv.slice(2);
	if (!["fetch", "check"].includes(command ?? "") || !["--require", "--optional"].includes(mode ?? ""))
	{
		console.error("usage: savant-fetch.ts fetch|check --require|--optional");
		process.exit(2);
	}
	const root = resolve(import.meta.dirname, "../../..");
	let pin: string | undefined;
	try
	{
		pin = savantPin(readFileSync(join(root, "functions/package.json"), "utf8"));
	}
	catch (error)
	{
		// A malformed pin is a broken commit, in either mode: one line, then the job fails.
		console.log(`savant: ${error instanceof Error ? error.message : String(error)}`);
		process.exit(1);
	}
	const required = mode === "--require";
	let result: SavantFetchResult;
	if (command === "fetch")
	{
		const fetched = fetchSavant({
			pin,
			env: process.env,
			tmp: savantFetchTmp(process.env),
			required,
			run: (file, args, options) => execFileSync(file, args, {
				...options,
				encoding: "utf8",
				stdio: ["ignore", "pipe", "pipe"],
			}),
		});
		if (fetched.exportDir && process.env.GITHUB_ENV) appendFileSync(process.env.GITHUB_ENV, `BT_SAVANT_DIR=${fetched.exportDir}\n`);
		result = fetched;
	}
	else
	{
		let ref: string | undefined;
		try
		{
			ref = readFileSync(join(root, "functions/.savant-ref"), "utf8");
		}
		catch
		{
			ref = undefined;
		}
		result = checkComposed(ref, pin, required);
	}
	for (const line of result.lines)
	{
		console.log(line);
		if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `${line}\n`);
	}
	process.exit(result.ok ? 0 : 1);
}
/* v8 ignore stop */
