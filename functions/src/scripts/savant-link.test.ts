/**
 * S296 AC 5 (ADR-031 rules 3 and 4): the install's link script points `functions/.savant` at the private Savant package
 * when a checkout of it is found outside the repository (beside the main checkout, or at `BT_SAVANT_DIR`), else at the
 * stub, and writes the ref the cache and the deploy read. Driven on temporary folders, never the real checkout.
 */
import { execFileSync } from "node:child_process";
import {
	mkdirSync, mkdtempSync, readFileSync, readlinkSync, realpathSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import {
	applySavantLink, decideSavantLink, holdsSavantPackage, packageRef,
} from "./savant-link.js";

let root: string | undefined;

afterEach(() =>
{
	if (root) rmSync(root, {
		recursive: true,
		force: true,
	});
	root = undefined;
});

/** A temporary folder holding a public checkout (`repo/functions`, not a git repository) and where a package beside it would go. */
function layout(): { functions: string;
	beside: string; }
{
	root = realpathSync(mkdtempSync(path.join(tmpdir(), "bt-savant-link-")));
	const functions = path.join(root, "repo", "functions");
	mkdirSync(path.join(functions, "src/adapters/savant/stub"), {
		recursive: true,
	});
	return {
		functions,
		beside: path.join(root, "baseball-theater-savant"),
	};
}

/** Writes a package named `name` at `dir`, installed (a git-ignored `node_modules`) unless `installed` is false. */
function packageAt(dir: string, name = "@bt/savant", installed = true): void
{
	mkdirSync(dir, {
		recursive: true,
	});
	writeFileSync(path.join(dir, "package.json"), JSON.stringify({
		name,
	}));
	if (!installed) return;
	writeFileSync(path.join(dir, ".gitignore"), "node_modules/\n");
	mkdirSync(path.join(dir, "node_modules"));
}

/** Commits everything in `dir` as a new git repository, returning the commit. */
function commitAll(dir: string): string
{
	const git = (...args: string[]) => execFileSync("git", ["-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false", ...args], {
		cwd: dir,
		encoding: "utf8",
	}).trim();
	git("init", "-q");
	git("add", "-A");
	git("commit", "-q", "-m", "package");
	return git("rev-parse", "HEAD");
}

describe("the Savant link script (S296 AC 5)", () =>
{
	it("S296 AC 5: with no package beside the checkout, it links the stub, writes stub, and says so in one line", () =>
	{
		const { functions } = layout();
		const link = decideSavantLink(functions, {});
		expect(link.ref).toBe("stub");
		expect(link.target).toBe(path.join(functions, "src/adapters/savant/stub"));
		expect(link.line).toMatch(/^savant-link: no private Savant package at .*; linked the stub/);
		applySavantLink(functions, link);
		expect(readlinkSync(path.join(functions, ".savant"))).toBe(path.join("src", "adapters", "savant", "stub"));
		expect(readFileSync(path.join(functions, ".savant-ref"), "utf8")).toBe("stub\n");
	});

	it("S296 AC 5: a package named @bt/savant beside the checkout is linked by its absolute path, with its commit as the ref, dirty when edited", () =>
	{
		const { functions, beside } = layout();
		packageAt(beside);
		const commit = commitAll(beside);
		const link = decideSavantLink(functions, {});
		expect(link).toEqual({
			target: beside,
			ref: commit,
			line: `savant-link: linked the private Savant package at ${beside} (${commit})`,
		});
		applySavantLink(functions, link);
		expect(readlinkSync(path.join(functions, ".savant"))).toBe(beside);
		expect(readFileSync(path.join(functions, ".savant-ref"), "utf8")).toBe(`${commit}\n`);
		writeFileSync(path.join(beside, "edit.ts"), "export {};\n");
		expect(packageRef(beside)).toMatch(new RegExp(`^${commit}-dirty-[0-9a-f]{12}$`));
	});

	it("S296 AC 5: a package checkout whose dependencies were never installed is still linked, and its line says to install them", () =>
	{
		const { functions, beside } = layout();
		packageAt(beside, "@bt/savant", false);
		const commit = commitAll(beside);
		const link = decideSavantLink(functions, {});
		expect(link.target).toBe(beside);
		expect(link.ref).toBe(commit);
		expect(link.line).toBe(`savant-link: linked the private Savant package at ${beside} (${commit}); its dependencies are not installed, so its imports (zod among them) won't resolve: run pnpm install in ${beside}`);
		expect(link.line.split("\n")).toHaveLength(1);
	});

	it("S296 AC 5: BT_SAVANT_DIR names the checkout; one holding no @bt/savant (missing, empty or another package) counts as none", () =>
	{
		const { functions } = layout();
		const elsewhere = path.join(root!, "elsewhere");
		packageAt(elsewhere);
		expect(decideSavantLink(functions, {
			BT_SAVANT_DIR: elsewhere,
		}).target).toBe(elsewhere);
		const other = path.join(root!, "other");
		packageAt(other, "@bt/other");
		expect(holdsSavantPackage(other)).toBe(false);
		for (const dir of [other, path.join(root!, "missing")])
		{
			expect(decideSavantLink(functions, {
				BT_SAVANT_DIR: dir,
			}).ref).toBe("stub");
		}
	});

	it("S296 AC 5: a package inside the repository's own tree is never linked", () =>
	{
		const { functions } = layout();
		const inside = path.join(root!, "repo", "vendor", "savant");
		packageAt(inside);
		const link = decideSavantLink(functions, {
			BT_SAVANT_DIR: inside,
		});
		expect(link.ref).toBe("stub");
		expect(link.line).toMatch(/lies inside this repository/);
	});

	it("S296 AC 5: relinking replaces the old link, never the folder it pointed at", () =>
	{
		const { functions, beside } = layout();
		packageAt(beside);
		applySavantLink(functions, decideSavantLink(functions, {}));
		applySavantLink(functions, decideSavantLink(functions, {
			BT_SAVANT_DIR: path.join(root!, "missing"),
		}));
		expect(readlinkSync(path.join(functions, ".savant"))).toBe(path.join("src", "adapters", "savant", "stub"));
		expect(holdsSavantPackage(beside)).toBe(true);
	});
});
