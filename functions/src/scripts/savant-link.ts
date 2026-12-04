/**
 * `functions`' `postinstall` (and `pnpm --filter @bt/functions savant:link`): points `functions/.savant`, the folder
 * `functions/package.json`'s `"@bt/savant": "link:./.savant"` names, at the private Savant package when a checkout of
 * it is found, else at the stub (ADR-031 rules 3 and 4, S296). The lockfile records only `link:./.savant`, the same
 * either way, so `pnpm install --frozen-lockfile` succeeds in a public checkout with no access to the private repository.
 *
 * Where the checkout is found: the directory `BT_SAVANT_DIR` names, else `baseball-theater-savant` beside the main
 * checkout (the parent of `git rev-parse --git-common-dir`'s checkout, so every worktree finds the same clone), and only
 * outside this repository's tree. A directory that holds no package named `@bt/savant` counts as none.
 *
 * It also writes `functions/.savant-ref` (git-ignored): `stub`, or the package's commit, with `-dirty-<hash>` for
 * uncommitted changes. Turborepo hashes it (`turbo.json`), so a task run with one never replays for the other; CI and
 * the deploy compare it with the pin, `btSavant.commit` in `functions/package.json` (rule 7). It prints one line saying
 * which it linked. Node runs it as it is (type stripping), so it imports only `node:` modules.
 */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
	existsSync, readFileSync, rmSync, symlinkSync, writeFileSync,
} from "node:fs";
import {
	dirname, isAbsolute, join, relative, resolve,
} from "node:path";
import { fileURLToPath } from "node:url";

/** The package name the private checkout and the stub share. */
export const SAVANT_PACKAGE_NAME = "@bt/savant";

/** What the link script decided: the folder linked, and the ref written. */
export interface SavantLink
{
	/** The folder `functions/.savant` points at. */
	target: string;
	/** `stub`, or the private package's commit (`-dirty-<hash>` when its checkout has uncommitted changes). */
	ref: string;
	/** The one line it prints. */
	line: string;
}

/** Runs git with `args` in `cwd`, or undefined when git fails (no git, not a repository). */
function git(cwd: string, args: string[]): string | undefined
{
	try
	{
		return execFileSync("git", args, {
			cwd,
			encoding: "utf8",
			stdio: ["ignore", "pipe", "ignore"],
			maxBuffer: 64 * 1024 * 1024,
		});
	}
	catch
	{
		return undefined;
	}
}

/** The main checkout of the repository holding `functionsDir` (every worktree's shares one), else the repository folder itself. */
export function mainCheckout(functionsDir: string): string
{
	const common = git(functionsDir, ["rev-parse", "--path-format=absolute", "--git-common-dir"])?.trim();
	return common ? dirname(common) : resolve(functionsDir, "..");
}

/** Whether `dir` lies inside `root` (or is it). */
function inside(root: string, dir: string): boolean
{
	const rel = relative(root, dir);
	return rel === "" || (!rel.startsWith("..") && !isAbsolute(rel));
}

/** Whether `dir` holds a package named `@bt/savant`. */
export function holdsSavantPackage(dir: string): boolean
{
	try
	{
		return (JSON.parse(readFileSync(join(dir, "package.json"), "utf8")) as { name?: unknown }).name === SAVANT_PACKAGE_NAME;
	}
	catch
	{
		return false;
	}
}

/**
 * The private checkout's ref: its HEAD commit, with `-dirty-<hash>` when it has uncommitted changes (the hash of its
 * diff from HEAD and its untracked files), so an edit in progress never shares a cache entry with the commit; a folder
 * git can't read gets `unversioned-<time>`, which never matches a pin or a cache entry.
 */
export function packageRef(dir: string): string
{
	const head = git(dir, ["rev-parse", "HEAD"])?.trim();
	if (!head) return `unversioned-${Date.now()}`;
	const status = git(dir, ["status", "--porcelain", "--untracked-files=all"]) ?? "";
	if (status.trim() === "") return head;
	const hash = createHash("sha256");
	hash.update(git(dir, ["diff", "HEAD", "--binary"]) ?? "");
	for (const file of (git(dir, ["ls-files", "--others", "--exclude-standard", "-z"]) ?? "").split("\0").filter(Boolean).sort())
	{
		hash.update(file);
		hash.update(existsSync(join(dir, file)) ? readFileSync(join(dir, file)) : "");
	}
	return `${head}-dirty-${hash.digest("hex").slice(0, 12)}`;
}

/**
 * Decides what `functions/.savant` points at for `functionsDir` and `env` (ADR-031 rule 4): the private checkout when
 * one holding `@bt/savant` is found outside the repository's tree, else the stub. Pure apart from reading the folders
 * and git, so the tests drive it with temporary folders.
 */
export function decideSavantLink(functionsDir: string, env: NodeJS.ProcessEnv): SavantLink
{
	const main = mainCheckout(functionsDir);
	const repo = resolve(functionsDir, "..");
	const candidate = resolve(env.BT_SAVANT_DIR || join(dirname(main), "baseball-theater-savant"));
	const stub = join(functionsDir, "src/adapters/savant/stub");
	if (inside(main, candidate) || inside(repo, candidate))
	{
		return {
			target: stub,
			ref: "stub",
			line: `savant-link: ${candidate} lies inside this repository, never a place for the private package; linked the stub (ADR-031)`,
		};
	}
	if (!holdsSavantPackage(candidate))
	{
		return {
			target: stub,
			ref: "stub",
			line: `savant-link: no private Savant package at ${candidate}; linked the stub, so Savant is asked nothing (ADR-031)`,
		};
	}
	const ref = packageRef(candidate);
	// Linked either way (it is the package), but a checkout never installed can't resolve its own imports, so say why.
	const uninstalled = existsSync(join(candidate, "node_modules"))
		? ""
		: `; its dependencies are not installed, so its imports (zod among them) won't resolve: run pnpm install in ${candidate}`;
	return {
		target: candidate,
		ref,
		line: `savant-link: linked the private Savant package at ${candidate} (${ref})${uninstalled}`,
	};
}

/** Makes `functions/.savant` point at `link.target` (relative for the stub, absolute for the package) and writes `.savant-ref`. */
export function applySavantLink(functionsDir: string, link: SavantLink): void
{
	const at = join(functionsDir, ".savant");
	// rm never follows a symbolic link: an old link is removed, never the folder it pointed at.
	rmSync(at, {
		recursive: true,
		force: true,
	});
	symlinkSync(inside(functionsDir, link.target) ? relative(functionsDir, link.target) : link.target, at, "dir");
	writeFileSync(join(functionsDir, ".savant-ref"), `${link.ref}\n`);
}

/*
 * Node's own main-module check, as build-inputs.ts's (#937), not a path comparison: `import.meta.url` is the file's real
 * path while `process.argv[1]` stays as typed, so comparing them never ran the command from a symlinked folder.
 */
/* v8 ignore start -- the command line itself; decideSavantLink and applySavantLink are what the tests drive */
if (import.meta.main)
{
	const functionsDir = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
	const link = decideSavantLink(functionsDir, process.env);
	applySavantLink(functionsDir, link);
	console.log(link.line);
}
/* v8 ignore stop */
