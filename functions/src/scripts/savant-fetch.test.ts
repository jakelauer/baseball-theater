/**
 * S296 (ADR-031 rule 7): how CI and the deploy get the private Savant package. `fetch` clones the pin with the deploy
 * key from the environment, never printing it and removing its file; without a key a required job fails and an optional
 * one runs the public path. `check` holds a required job to the pinned package. Driven with a fake command runner.
 */
import {
	existsSync, mkdtempSync, readFileSync, rmSync, statSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Runner } from "./savant-fetch.js";
import {
	checkComposed, fetchSavant, GITHUB_HOST_KEY, SAVANT_KEY_ENV, SAVANT_REPOSITORY, savantPin,
} from "./savant-fetch.js";

const PIN = "219a5f1382b958842b7b2e72cb705885a28157cb";
/** A stand-in for the deploy key's text: not a key, never a secret. */
const KEY = "-----BEGIN TEST KEY-----\nnot a real key\n-----END TEST KEY-----";

let tmp: string | undefined;

afterEach(() =>
{
	if (tmp) rmSync(tmp, {
		recursive: true,
		force: true,
	});
	tmp = undefined;
});

/** A runner that records each command and answers `rev-parse` with `head`; `fail` names a command that throws. */
function runner(head = PIN, fail?: string): { run: Runner;
	calls: { command: string;
		args: string[];
		env?: NodeJS.ProcessEnv;
		keyMode?: number;
		knownHosts?: string; }[]; }
{
	const calls: { command: string;
		args: string[];
		env?: NodeJS.ProcessEnv;
		keyMode?: number;
		knownHosts?: string; }[] = [];
	return {
		calls,
		run: (command, args, options) =>
		{
			const keyFile = /-i '([^']+)'/.exec(options.env?.GIT_SSH_COMMAND ?? "")?.[1];
			const knownHosts = /UserKnownHostsFile='([^']+)'/.exec(options.env?.GIT_SSH_COMMAND ?? "")?.[1];
			calls.push({
				command,
				args,
				env: options.env,
				keyMode: keyFile && existsSync(keyFile) ? statSync(keyFile).mode & 0o777 : undefined,
				knownHosts: knownHosts && existsSync(knownHosts) ? readFileSync(knownHosts, "utf8") : undefined,
			});
			if (fail && args.includes(fail)) throw new Error(`${fail} failed\nmore detail`);
			return args[0] === "rev-parse" ? `${head}\n` : "";
		},
	};
}

describe("the Savant package in CI and the deploy (S296, ADR-031 rule 7)", () =>
{
	it("S296 AC 5: the pin is functions/package.json's btSavant.commit, a full sha", () =>
	{
		expect(savantPin(JSON.stringify({
			btSavant: {
				commit: PIN,
			},
		}))).toBe(PIN);
		expect(savantPin("{}")).toBeUndefined();
		expect(savantPin(JSON.stringify({
			btSavant: {
				commit: "main",
			},
		}))).toBeUndefined();
		expect(savantPin(readFileSync(new URL("../../package.json", import.meta.url), "utf8"))).toMatch(/^[0-9a-f]{40}$/);
	});

	it("S296 AC 5: with the key, it clones the pinned commit over SSH with a key file only its user reads, installs it, removes the file and exports BT_SAVANT_DIR", () =>
	{
		tmp = mkdtempSync(path.join(tmpdir(), "bt-savant-fetch-"));
		const { run, calls } = runner();
		const result = fetchSavant({
			pin: PIN,
			env: {
				[SAVANT_KEY_ENV]: KEY,
			},
			tmp,
			required: true,
			run,
		});
		expect(result.ok).toBe(true);
		expect(result.exportDir).toBe(path.join(tmp, "baseball-theater-savant"));
		const fetched = calls.find((call) => call.args[0] === "fetch");
		expect(fetched?.args).toEqual(["fetch", "-q", "--depth", "1", SAVANT_REPOSITORY, PIN]);
		expect(fetched?.keyMode).toBe(0o600);
		expect(fetched?.env?.[SAVANT_KEY_ENV]).toBeUndefined();
		// Only github.com's pinned host key is trusted, never one shown for the first time.
		expect(fetched?.env?.GIT_SSH_COMMAND).toContain("-o StrictHostKeyChecking=yes");
		expect(fetched?.knownHosts).toBe(`${GITHUB_HOST_KEY}\n`);
		expect(calls.map((call) => [call.command, call.args[0]])).toEqual([["git", "init"], ["git", "fetch"], ["git", "checkout"], ["git", "rev-parse"], ["pnpm", "install"]]);
		expect(existsSync(path.join(tmp, "savant-deploy-key"))).toBe(false);
		expect(existsSync(path.join(tmp, "savant-known-hosts"))).toBe(false);
		expect(result.lines.join("\n")).not.toContain("not a real key");
	});

	it("S296 AC 5: a failed clone, or one at another commit, fails the job whether or not it was required, and still removes the key file", () =>
	{
		for (const [head, fail] of [[PIN, "fetch"], ["0".repeat(40), undefined]] as const)
		{
			for (const required of [true, false])
			{
				tmp = mkdtempSync(path.join(tmpdir(), "bt-savant-fetch-"));
				const result = fetchSavant({
					pin: PIN,
					env: {
						[SAVANT_KEY_ENV]: KEY,
					},
					tmp,
					required,
					run: runner(head, fail).run,
				});
				expect(result.ok).toBe(false);
				expect(result.lines).toHaveLength(1);
				expect(result.lines[0]).not.toContain("not a real key");
				expect(existsSync(path.join(tmp, "savant-deploy-key"))).toBe(false);
				rmSync(tmp, {
					recursive: true,
					force: true,
				});
			}
		}
	});

	it("S296 AC 5: without the key a required job fails and an optional one runs the public path, asking nothing", () =>
	{
		const { run, calls } = runner();
		const required = fetchSavant({
			pin: PIN,
			env: {},
			tmp: "/nonexistent",
			required: true,
			run,
		});
		expect(required.ok).toBe(false);
		expect(required.lines[0]).toMatch(/no SAVANT_DEPLOY_KEY.*stops here/);
		const optional = fetchSavant({
			pin: PIN,
			env: {},
			tmp: "/nonexistent",
			required: false,
			run,
		});
		expect(optional).toEqual({
			ok: true,
			lines: [expect.stringMatching(/public path/)],
		});
		expect(calls).toEqual([]);
	});

	it("S296 AC 5: check holds a required job to the pinned package; an optional one only says which it composed", () =>
	{
		expect(checkComposed(`${PIN}\n`, PIN, true).ok).toBe(true);
		for (const ref of ["stub\n", `${PIN}-dirty-abcdef012345\n`, undefined]) expect(checkComposed(ref, PIN, true).ok).toBe(false);
		expect(checkComposed("stub\n", PIN, false)).toEqual({
			ok: true,
			lines: ["savant: composed the stub (the public path): Savant is asked nothing"],
		});
	});
});
