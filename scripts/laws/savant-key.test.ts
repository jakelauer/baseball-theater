/**
 * Law L21 (docs/v3/LAWS.md; S297): the Savant key never appears in this public repository or in the built web bundle.
 * Asked for S264 (2026-12-03, through /pending) "Add a law that the Savant key never appears in the public repo or the
 * web bundle?", the owner chose "Yes, add the law (Recommended)". The key is the secret S264 builds a pitch's Savant video
 * address from: a GUID (8-4-4-4-12 hexadecimal digits), kept only in the private package (`@bt/savant`, ADR-031) or a
 * Worker secret, and written nowhere here, this file included. So the law knows the key by its shape, and the real key
 * only at run time, where it is at hand; every key these tests plant is a stand-in made at run time (`randomUUID`).
 *
 * Two halves, one file:
 *
 * - **The structural checks** (S297 AC 2), which need no key: only the adapter ADR-031 rule 2 names imports the private
 *   package (an `import`, `export … from`, `import()`, `require` or import-equals of `@bt/savant` or a subpath of it, as
 *   the TypeScript compiler's own import finder reads them, so a comment or string naming it is no import), only
 *   `functions/package.json` lists it as a dependency (rule 3), and nothing under `web/` names it at all; no GUID-shaped
 *   string literal sits within three lines of `key`, `salt` or `secret` in a non-test source file under `functions/src/` or
 *   `packages/` unless {@link GUID_NEAR_KEY_ALLOWED} says why; and no clip file name of 24 or more base64 characters ending
 *   `.mp4` appears in any file unless it is one of MLB's three shapes ({@link MLB_CLIP_SHAPES}) or {@link CLIP_NAMES_ALLOWED}
 *   names it, since a real `sporty-clips.mlb.com` name can give the key back (S264 AC 6). Which base64 alphabet those
 *   names use was written in S264's research report, which no checkout holds since S295, so the scan takes the URL-safe
 *   and standard alphabets together (`A–Z a–z 0–9 + = - _`), which catches a real name whatever its alphabet.
 * - **The key search** (S297 AC 3): the key, read at run time from the private package's checkout at ADR-031 rule 4's
 *   path (the file its own `package.json` names under `btSavant.keyFile`, read as text, never by importing the package)
 *   or else `BT_SAVANT_KEY`, is looked for in every file git would commit and in the built `web/dist/`, in every form
 *   {@link keyForms} lists. A failure names the file and the form, never the matched text, and nothing here prints the key
 *   or a piece of it. With no key it prints {@link SKIPPED_LINE} (a failure under `BT_SAVANT_REQUIRE_KEY=1`).
 *
 * The planted cases ("S297 AC 2", "S297 AC 3") run on temporary trees in `@bt/laws#test`, like every law test. The checks
 * of this tree ("L21: …") read every file and the built bundle, which `@bt/laws#test`'s narrowed inputs (ADR-030 rule 4,
 * S225) don't declare, so they run only in the law-test unit's own task for them (`BT_SAVANT_LAW_TREE=1`; S297 AC 4), whose
 * inputs name every file and which waits on `@bt/web#build`.
 */
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import {
	existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import {
	basename, dirname, isAbsolute, join, relative, resolve,
} from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { decideSavantLink, mainCheckout } from "../../functions/src/scripts/savant-link.ts";

/** The repository root (this file is scripts/laws/savant-key.test.ts). */
const ROOT = fileURLToPath(new URL("../..", import.meta.url));

/** The private package's name (ADR-031 rule 1). */
export const SAVANT_PACKAGE = "@bt/savant";
/** The one file that may import it (ADR-031 rule 2). */
export const SAVANT_ADAPTER = "functions/src/adapters/savant/savant.ts";
/** The one manifest that may list it as a dependency (ADR-031 rule 3: `"@bt/savant": "link:./.savant"`). */
export const SAVANT_DEPENDENT = "functions/package.json";
/** The one line a run with no key prints (S297 AC 3). */
export const SKIPPED_LINE = "SKIPPED: Savant key search (no key in a package, no BT_SAVANT_KEY)";

/**
 * GUID-shaped string literals beside `key`, `salt` or `secret` that are not a key, by `<file>:<line>`, each with why.
 * Empty at S297's start: the one GUID literal in a non-test source file then (`repository-contract.ts`' `actionPlayId`, a
 * made-up play ID) has none of those words within three lines.
 */
export const GUID_NEAR_KEY_ALLOWED: Record<string, string> = {};

/**
 * Clip file names (the path segment before `.mp4`, written here without it so this file never holds one) in none of MLB's
 * three shapes that are not a real clip's, each by the one file that may hold it and why.
 */
export const CLIP_NAMES_ALLOWED: { file: string;
	name: string;
	why: string }[] = [
	{
		file: "packages/domain/src/video-quality.ts",
		name: "asset_1280x720_59_16000K",
		why: "a comment showing the tail every MLB MP4 name ends with, cut after its hexadecimal prefix, so it names no clip",
	},
	{
		file: "web/src/components/videos/VideoPlayer.test.tsx",
		name: "clip-asset_1280x720_59_4000K",
		why: "a made-up clip address the player's quality test plays; no MLB clip has this name",
	},
];

/** MLB's own clip file names, each matched whole: a GUID, and the two `csvm-diamondgcp-asset` encodings. */
export const MLB_CLIP_SHAPES: RegExp[] = [
	/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,
	/^[0-9a-f]{8}-[0-9a-f]{8}-[0-9a-f]{8}-csvm-diamondgcp-asset_\d+x\d+_\d+_\d+K$/i,
	/^[0-9a-f]{8}-[0-9a-f]{8}-[0-9a-f]{8}-csvm-diamondgcp-asset-\d+K$/i,
];

const GUID = /(?<![0-9a-f])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![0-9a-f])/i;
const GUID_EXACT = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const CODE = /\.[cm]?[jt]sx?$/;
const MP4 = ".mp4";
const MIN_CLIP_NAME = 24;
/** The characters a clip name may hold: URL-safe and standard base64 together (see the module comment). */
const CLIP_CHARS = new Uint8Array(256);
for (const c of "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+=-_") CLIP_CHARS[c.charCodeAt(0)] = 1;

/** Whether `spec` names the private package or a subpath of it. */
const namesPackage = (spec: string): boolean => spec === SAVANT_PACKAGE || spec.startsWith(`${SAVANT_PACKAGE}/`);

/** Whether a path is a test file, whose GUIDs (play IDs) are no key. */
const isTestFile = (file: string): boolean => /\.(test|spec)\.[cm]?[jt]sx?$/.test(file);

/** Whether `path` lies inside `root` (or is it). */
const inside = (root: string, path: string): boolean =>
{
	const rel = relative(root, path);
	return rel === "" || (!rel.startsWith("..") && !isAbsolute(rel));
};

/** Every file of the tree at `root` that git would commit (tracked, and new ones not ignored), as root-relative paths. */
export function treeFiles(root: string): string[]
{
	const out = execFileSync("git", ["-c", "core.quotePath=false", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], {
		cwd: root,
		encoding: "utf8",
		maxBuffer: 256 * 1024 * 1024,
	});
	return [...new Set(out.split("\0").filter((p) => p !== ""))].filter((p) =>
	{
		try { return statSync(join(root, p)).isFile(); }
		catch { return false; }
	}).sort();
}

/** Every file under `<root>/web/dist/` (the built web bundle, git-ignored), as root-relative paths; none when unbuilt. */
export function bundleFiles(root: string): string[]
{
	const dist = join(root, "web/dist");
	if (!existsSync(dist)) return [];
	return readdirSync(dist, {
		recursive: true,
		withFileTypes: true,
	}).filter((e) => e.isFile()).map((e) => relative(root, join(e.parentPath, e.name)).split("\\").join("/")).sort();
}

/** The module names a source file imports, as the TypeScript compiler's own import finder reads them (`require` included). */
export function importsOf(text: string): string[]
{
	return ts.preProcessFile(text, true, true).importedFiles.map((f) => f.fileName);
}

/** The 1-based lines of GUID-shaped string literals with `key`, `salt` or `secret` (any case) within three lines. */
export function guidsNearKey(file: string, text: string): number[]
{
	const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, /\.[jt]sx$/.test(file) ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
	const lines = text.split("\n");
	const hits: number[] = [];
	const literal = (node: ts.Node): node is ts.StringLiteralLike | ts.TemplateLiteralLikeNode =>
		ts.isStringLiteralLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node);
	const visit = (node: ts.Node): void =>
	{
		if (literal(node) && GUID.test(node.text))
		{
			const first = source.getLineAndCharacterOfPosition(node.getStart(source)).line;
			const last = source.getLineAndCharacterOfPosition(node.getEnd()).line;
			if (/key|salt|secret/i.test(lines.slice(Math.max(0, first - 3), last + 4).join("\n"))) hits.push(first + 1);
		}
		ts.forEachChild(node, visit);
	};
	visit(source);
	return hits;
}

/** Each clip file name (the run of clip characters before `.mp4`, at least 24 long) in `bytes`, with its byte offset. */
export function clipNames(bytes: Buffer): { name: string;
	offset: number }[]
{
	const found: { name: string;
		offset: number }[] = [];
	for (let at = bytes.indexOf(MP4); at >= 0; at = bytes.indexOf(MP4, at + MP4.length))
	{
		let start = at;
		while (start > 0 && CLIP_CHARS[bytes[start - 1]!]) start--;
		if (at - start >= MIN_CLIP_NAME) found.push({
			name: bytes.toString("latin1", start, at),
			offset: start,
		});
	}
	return found;
}

/** The 1-based line of byte `offset` in `bytes`. */
function lineAt(bytes: Buffer, offset: number): number
{
	let line = 1;
	for (let i = bytes.indexOf(10); i >= 0 && i < offset; i = bytes.indexOf(10, i + 1)) line++;
	return line;
}

/**
 * The structural problems in `files` (root-relative) of the tree at `root`, one line each, naming the file and never a
 * clip name or a GUID it found. The allow lists are parameters so the planted cases can drive them.
 */
export function structuralProblems(root: string, files: string[], guidAllowed: Record<string, string> = GUID_NEAR_KEY_ALLOWED,
	clipAllowed: typeof CLIP_NAMES_ALLOWED = CLIP_NAMES_ALLOWED): string[]
{
	const problems: string[] = [];
	for (const file of files)
	{
		const bytes = readFileSync(join(root, file));
		const text = (): string => bytes.toString("utf8");
		if (file.startsWith("web/") && bytes.includes(SAVANT_PACKAGE))
		{
			problems.push(`${file}: names ${SAVANT_PACKAGE}; nothing under web/ may, and no browser bundle holds it (ADR-031 rule 2)`);
		}
		if (CODE.test(file) && file !== SAVANT_ADAPTER && bytes.includes(SAVANT_PACKAGE) && importsOf(text()).some(namesPackage))
		{
			problems.push(`${file}: imports ${SAVANT_PACKAGE}; only ${SAVANT_ADAPTER} may (ADR-031 rule 2)`);
		}
		if (basename(file) === "package.json" && file !== SAVANT_DEPENDENT && bytes.includes(SAVANT_PACKAGE))
		{
			let manifest: Record<string, unknown> = {};
			try { manifest = JSON.parse(text()) as Record<string, unknown>; }
			catch { /* not JSON: pnpm itself refuses it, so it lists nothing */ }
			for (const field of ["dependencies", "devDependencies", "optionalDependencies", "peerDependencies"])
			{
				const deps = manifest[field];
				if (deps && typeof deps === "object" && Object.keys(deps).some(namesPackage))
				{
					problems.push(`${file}: lists ${SAVANT_PACKAGE} under ${field}; only ${SAVANT_DEPENDENT} may (ADR-031 rule 3)`);
				}
			}
		}
		if (/^(functions\/src|packages)\//.test(file) && CODE.test(file) && !isTestFile(file) && GUID.test(text()))
		{
			for (const line of guidsNearKey(file, text()))
			{
				if (guidAllowed[`${file}:${line}`]) continue;
				problems.push(`${file}:${line}: a GUID-shaped string literal within three lines of key, salt or secret (the Savant key's shape); `
					+ "keep keys out of source, or name the line in GUID_NEAR_KEY_ALLOWED with why it is not one");
			}
		}
		for (const clip of clipNames(bytes))
		{
			if (MLB_CLIP_SHAPES.some((shape) => shape.test(clip.name))) continue;
			if (clipAllowed.some((a) => a.file === file && a.name === clip.name)) continue;
			problems.push(`${file}:${lineAt(bytes, clip.offset)}: a clip file name of ${clip.name.length} base64 characters ending ${MP4}, in none of MLB's three shapes `
				+ "(a real clip's name gives the Savant key back, S264 AC 6; the name is not printed)");
		}
	}
	return problems;
}

/** A form of the key to look for: its text, what it is called in a failure, and whether case matters. */
export interface KeyForm
{
	text: string;
	form: string;
	caseless: boolean;
}

/** The 12-character windows of `text` (so a key split into pieces of 12 or more is still found), each tagged `form`. */
function windows(text: string, form: string, caseless: boolean): KeyForm[]
{
	return Array.from({
		length: text.length - 11,
	}, (_, i) => ({
		text: caseless ? text.slice(i, i + 12).toLowerCase() : text.slice(i, i + 12),
		form,
		caseless,
	}));
}

/** The base64 characters of `bytes` placed after `shift` other bytes that depend on none of the neighbouring bytes. */
export function base64Core(bytes: Buffer, shift: number, alphabet: "base64" | "base64url" = "base64"): string
{
	const full = Buffer.concat([Buffer.alloc(shift), bytes]).toString(alphabet).replace(/=+$/, "");
	const first = Math.ceil((8 * shift) / 6);
	const end = Math.floor((8 * (shift + bytes.length)) / 6);
	return full.slice(first, end);
}

/**
 * Every form the key search looks for (S297 AC 3), as 12-character pieces: caselessly the key, its dash-less form, the
 * key reversed and the hex of its bytes (and of the dash-less form's); with case, the key's base64 (lower and upper case,
 * standard and URL-safe alphabets, and of the GUID's 16 bytes) at each of the three byte alignments.
 */
export function keyForms(key: string): KeyForm[]
{
	const lower = key.toLowerCase();
	const dashless = lower.replaceAll("-", "");
	const forms: KeyForm[] = [
		...windows(lower, "the key (or a 12-character piece of it)", true),
		...windows(dashless, "the key without its dashes (or a 12-character piece of it)", true),
		...windows([...lower].reverse().join(""), "the key reversed (or a 12-character piece of it)", true),
		...windows(Buffer.from(lower).toString("hex"), "the hex of the key's bytes (or a 12-character piece of it)", true),
		...windows(Buffer.from(dashless).toString("hex"), "the hex of the dash-less key's bytes (or a 12-character piece of it)", true),
	];
	const sources: [Buffer, string][] = [
		[Buffer.from(lower), "the key's base64"],
		[Buffer.from(lower.toUpperCase()), "the upper-case key's base64"],
		[Buffer.from(dashless), "the dash-less key's base64"],
		[Buffer.from(dashless, "hex"), "the base64 of the key's 16 bytes"],
	];
	for (const [bytes, name] of sources)
	{
		for (const shift of [0, 1, 2])
		{
			for (const alphabet of ["base64", "base64url"] as const)
			{
				forms.push(...windows(base64Core(bytes, shift, alphabet), `${name} (alignment ${shift}, or a 12-character piece of it)`, false));
			}
		}
	}
	return forms;
}

/** ASCII lower-casing, byte for byte. */
const LOWER = new Uint8Array(256).map((_, c) => (c >= 65 && c <= 90 ? c + 32 : c));
const BASE = 257;
let POW = 1;
for (let i = 0; i < 12; i++) POW = Math.imul(POW, BASE);
const FILTER_BITS = 22;

/** The forms indexed by the rolling hash of their 12 bytes, with a bit filter in front of the map. */
interface FormIndex
{
	filter: Uint8Array;
	byHash: Map<number, KeyForm[]>;
}

function hash12(text: string): number
{
	let h = 0;
	for (let i = 0; i < 12; i++) h = (Math.imul(h, BASE) + text.charCodeAt(i)) | 0;
	return h;
}

function indexForms(forms: KeyForm[]): FormIndex
{
	const index: FormIndex = {
		filter: new Uint8Array(1 << FILTER_BITS),
		byHash: new Map(),
	};
	for (const f of forms)
	{
		const h = hash12(f.text);
		index.filter[h & ((1 << FILTER_BITS) - 1)] = 1;
		index.byHash.set(h, [...index.byHash.get(h) ?? [], f]);
	}
	return index;
}

/** The forms of one key, indexed once for every file searched: those whose case matters, and the caseless ones. */
export interface KeyIndex
{
	cased: FormIndex;
	caseless: FormIndex;
}

/** Indexes `forms` for {@link formsIn}. */
export function keyIndex(forms: KeyForm[]): KeyIndex
{
	return {
		cased: indexForms(forms.filter((f) => !f.caseless)),
		caseless: indexForms(forms.filter((f) => f.caseless)),
	};
}

/** The forms found in `bytes`: one pass of two rolling hashes (raw, and lower-cased for the caseless forms). */
export function formsIn(bytes: Buffer, { cased, caseless }: KeyIndex): Set<string>
{
	const mask = (1 << FILTER_BITS) - 1;
	const found = new Set<string>();
	const matches = (at: number, f: KeyForm, lower: boolean): boolean =>
	{
		for (let j = 0; j < 12; j++)
		{
			const b = bytes[at + j]!;
			if ((lower ? LOWER[b]! : b) !== f.text.charCodeAt(j)) return false;
		}
		return true;
	};
	let hc = 0;
	let hl = 0;
	for (let i = 0; i < bytes.length; i++)
	{
		const b = bytes[i]!;
		hc = (Math.imul(hc, BASE) + b) | 0;
		hl = (Math.imul(hl, BASE) + LOWER[b]!) | 0;
		if (i >= 12)
		{
			const out = bytes[i - 12]!;
			hc = (hc - Math.imul(out, POW)) | 0;
			hl = (hl - Math.imul(LOWER[out]!, POW)) | 0;
		}
		if (i < 11) continue;
		const at = i - 11;
		if (cased.filter[hc & mask]) for (const f of cased.byHash.get(hc) ?? []) if (matches(at, f, false)) found.add(f.form);
		if (caseless.filter[hl & mask]) for (const f of caseless.byHash.get(hl) ?? []) if (matches(at, f, true)) found.add(f.form);
	}
	return found;
}

/** The key search's problems: for each of `files` (root-relative) holding a form of `key`, `<file>: <form>`, never the text. */
export function keySearchProblems(root: string, key: string, files: string[]): string[]
{
	const index = keyIndex(keyForms(key));
	return files.flatMap((file) => [...formsIn(readFileSync(join(root, file)), index)].sort().map((form) => `${file}: holds ${form}`));
}

/** Refuses a key that is not one GUID (8-4-4-4-12 hexadecimal digits), without printing what it holds. */
function guidKey(value: string, where: string): string
{
	if (!GUID_EXACT.test(value)) throw new Error(`${where} holds no GUID-shaped Savant key (8-4-4-4-12 hexadecimal digits); its text is not printed`);
	return value;
}

/**
 * The Savant key, read at run time and never printed (S297 AC 3): from the private package's checkout at ADR-031 rule 4's
 * path (`decideSavantLink`, the link script's own decision, so this finds the same checkout the install linked), the file
 * its `package.json` names under `btSavant.keyFile`, read as text and never by importing the package; else
 * `BT_SAVANT_KEY`. Undefined when neither holds one (a public checkout, CI on a pull request, a package naming no key
 * file). A key file inside this repository's tree is refused: the key never lives there, git-ignored or not.
 */
export function findSavantKey(env: NodeJS.ProcessEnv, functionsDir: string = join(ROOT, "functions")): string | undefined
{
	const link = decideSavantLink(functionsDir, env);
	if (link.ref !== "stub")
	{
		const manifest = JSON.parse(readFileSync(join(link.target, "package.json"), "utf8")) as { btSavant?: { keyFile?: unknown } };
		const keyFile = manifest.btSavant?.keyFile;
		if (typeof keyFile === "string" && keyFile !== "")
		{
			const path = resolve(link.target, keyFile);
			if (!existsSync(path)) throw new Error(`the package at ${link.target} names a btSavant.keyFile that does not exist`);
			const real = realpathSync(path);
			const repos = [resolve(functionsDir, ".."), mainCheckout(functionsDir)].map((dir) => realpathSync(dir));
			if (repos.some((repo) => inside(repo, real))) throw new Error(`the package at ${link.target} names a btSavant.keyFile inside this repository's tree, where the key never lives (ADR-031)`);
			return guidKey(readFileSync(real, "utf8").trim(), `the btSavant.keyFile of the package at ${link.target}`);
		}
	}
	const fromEnv = env.BT_SAVANT_KEY?.trim();
	return fromEnv ? guidKey(fromEnv, "BT_SAVANT_KEY") : undefined;
}

/**
 * The key search over `files`, with the key {@link findSavantKey} finds for `env`: its problems, or, with no key, none and
 * {@link SKIPPED_LINE} printed (one problem instead under `BT_SAVANT_REQUIRE_KEY=1`).
 */
export function keySearch(root: string, env: NodeJS.ProcessEnv, files: string[], functionsDir?: string): string[]
{
	const key = findSavantKey(env, functionsDir);
	if (!key)
	{
		if (env.BT_SAVANT_REQUIRE_KEY === "1") return ["no Savant key: no btSavant.keyFile in a package at ADR-031's path and no BT_SAVANT_KEY, under BT_SAVANT_REQUIRE_KEY=1"];
		console.log(SKIPPED_LINE);
		return [];
	}
	return keySearchProblems(root, key, files);
}

// --- The planted cases ---

const temps: string[] = [];
afterEach(() =>
{
	vi.restoreAllMocks();
	for (const dir of temps.splice(0)) rmSync(dir, {
		recursive: true,
		force: true,
	});
});

/** A temporary git work tree holding `files` (path → text), untracked, as a commit-to-be holds them. */
function plantedTree(files: Record<string, string | Buffer>): string
{
	const dir = mkdtempSync(join(tmpdir(), "savant-key-"));
	temps.push(dir);
	execFileSync("git", ["init", "-q"], {
		cwd: dir,
	});
	for (const [path, text] of Object.entries(files))
	{
		mkdirSync(dirname(join(dir, path)), {
			recursive: true,
		});
		writeFileSync(join(dir, path), text);
	}
	return dir;
}

/** The structural problems of a planted tree, every file in it read as the tree's files are. */
const plantedProblems = (files: Record<string, string>, ...allow: [Record<string, string>?, typeof CLIP_NAMES_ALLOWED?]): string[] =>
{
	const tree = plantedTree(files);
	return structuralProblems(tree, treeFiles(tree), ...allow);
};

/** A tree no check objects to: a fixture, an adapter that imports the package, the manifests ADR-031 names. */
const NEUTRAL: Record<string, string> = {
	"fixtures/game.json": "{ \"gamePk\": 1 }\n",
	[SAVANT_ADAPTER]: `import * as savant from "${SAVANT_PACKAGE}";\nexport const reads = savant;\n`,
	[SAVANT_DEPENDENT]: `{ "name": "@bt/functions", "dependencies": { "${SAVANT_PACKAGE}": "link:./.savant" } }\n`,
	"functions/src/adapters/savant/stub/package.json": `{ "name": "${SAVANT_PACKAGE}" }\n`,
	"web/src/app.ts": "export const app = 1;\n",
};

/** Whether `text` holds the key, its dash-less form or any 12-character piece of either, caselessly. */
const leaks = (text: string, key: string): boolean =>
{
	const lower = text.toLowerCase();
	return [key, key.replaceAll("-", "")].some((k) => windows(k, "", true).some((w) => lower.includes(w.text)));
};

describe("law L21: the private package's imports, GUIDs beside keys and clip names (S297 AC 2)", () =>
{
	it("S297 AC 2: the tree without the plants passes", () =>
	{
		expect(plantedProblems(NEUTRAL)).toEqual([]);
	});

	it("S297 AC 2: an import of the package from web/src/ fails", () =>
	{
		const problems = plantedProblems({
			...NEUTRAL,
			"web/src/planted.ts": `import { readGameFeed } from "${SAVANT_PACKAGE}";\nexport const f = readGameFeed;\n`,
		});
		expect(problems.filter((p) => p.startsWith("web/src/planted.ts: imports"))).toHaveLength(1);
	});

	it("S297 AC 2: anything under web/ that names the package fails, even a comment", () =>
	{
		expect(plantedProblems({
			...NEUTRAL,
			"web/src/notes.ts": `// the server reads ${SAVANT_PACKAGE}\nexport const n = 1;\n`,
		})).toEqual([expect.stringMatching(/^web\/src\/notes\.ts: names @bt\/savant/)]);
	});

	it.each([
		["an import from a second file", `import * as s from "${SAVANT_PACKAGE}";\nexport const x = s;\n`],
		["export { … } from", `export { readGameFeed } from "${SAVANT_PACKAGE}";\n`],
		["a dynamic import()", `export async function f() { return import("${SAVANT_PACKAGE}"); }\n`],
		["a require(", `const s = require("${SAVANT_PACKAGE}");\nmodule.exports = s;\n`],
		["an import of the subpath @bt/savant/address", `import { videoAddress } from "${SAVANT_PACKAGE}/address";\nexport const v = videoAddress;\n`],
		["a type-only import", `import type { SavantReads } from "${SAVANT_PACKAGE}";\nexport type R = SavantReads;\n`],
	])("S297 AC 2: %s under functions/src/ fails", (_, source) =>
	{
		expect(plantedProblems({
			...NEUTRAL,
			"functions/src/services/planted.ts": source,
		})).toEqual([`functions/src/services/planted.ts: imports ${SAVANT_PACKAGE}; only ${SAVANT_ADAPTER} may (ADR-031 rule 2)`]);
	});

	it("S297 AC 2: an export { … } from \"@bt/savant/address\" in a second functions/src/ file fails", () =>
	{
		expect(plantedProblems({
			...NEUTRAL,
			"functions/src/services/address.ts": `export { videoAddress } from "${SAVANT_PACKAGE}/address";\n`,
		})).toHaveLength(1);
	});

	it("S297 AC 2: a comment or a string naming the package is no import", () =>
	{
		expect(plantedProblems({
			...NEUTRAL,
			"functions/src/services/named.ts": `/** Reads nothing of ${SAVANT_PACKAGE}. */\nexport const name = "${SAVANT_PACKAGE}";\n`,
			"e2e/select-specs.test.ts": `export const deps = ["@bt/domain", "${SAVANT_PACKAGE}"];\n`,
		})).toEqual([]);
	});

	it.each(["dependencies", "devDependencies", "optionalDependencies", "peerDependencies"])("S297 AC 2: a package.json listing the package under %s fails", (field) =>
	{
		expect(plantedProblems({
			...NEUTRAL,
			"tools/planted/package.json": JSON.stringify({
				name: "planted",
				[field]: {
					[SAVANT_PACKAGE]: "link:../x",
				},
			}),
		})).toEqual([`tools/planted/package.json: lists ${SAVANT_PACKAGE} under ${field}; only ${SAVANT_DEPENDENT} may (ADR-031 rule 3)`]);
	});

	it("S297 AC 2: a made-up GUID beside const SALT = in functions/src/ fails, and the same GUID as a test's playId passes", () =>
	{
		const guid = randomUUID();
		const problems = plantedProblems({
			...NEUTRAL,
			"functions/src/services/salted.ts": `// The address's input.\nconst SALT = "${guid}";\nexport const salt = SALT;\n`,
			"functions/src/services/salted.test.ts": `export const pitch = { playId: "${guid}", salt: 1 };\n`,
			"fixtures/plays-1.json": `{ "playId": "${guid}", "key": 1 }\n`,
		});
		expect(problems).toEqual([expect.stringMatching(/^functions\/src\/services\/salted\.ts:2: a GUID-shaped string literal/)]);
		expect(problems.join("\n")).not.toContain(guid);
	});

	it("S297 AC 2: a GUID within three lines of secret in packages/ fails, one four lines away passes, and the allow list excuses its line", () =>
	{
		const guid = randomUUID().toUpperCase();
		const near = {
			"packages/domain/src/planted.ts": `export const secretName = 1;\n\n\nexport const id = \`${guid}\`;\n`,
		};
		expect(plantedProblems({
			...NEUTRAL,
			...near,
		})).toEqual([expect.stringMatching(/^packages\/domain\/src\/planted\.ts:4: /)]);
		expect(plantedProblems({
			...NEUTRAL,
			"packages/domain/src/planted.ts": `export const secretName = 1;\n\n\n\nexport const id = "${guid}";\n`,
		})).toEqual([]);
		expect(plantedProblems({
			...NEUTRAL,
			...near,
		}, {
			"packages/domain/src/planted.ts:4": "a made-up ID",
		})).toEqual([]);
	});

	it("S297 AC 2: a 24-character .mp4 name fails, with or without sporty-clips.mlb.com/, in a fixture and in source; the name is never printed", () =>
	{
		const name = "abcdefghijklmnopqrstuvwx";
		const problems = plantedProblems({
			...NEUTRAL,
			"fixtures/clip.json": `{ "url": "https://sporty-clips.mlb.com/${name}${MP4}" }\n`,
			"functions/src/services/clip.ts": `export const clip = "${name}${MP4}";\n`,
			"docs/clip.md": `A name: ${name.toUpperCase()}+=_-${MP4}\n`,
		});
		expect(problems.map((p) => p.slice(0, p.indexOf(":")))).toEqual(["docs/clip.md", "fixtures/clip.json", "functions/src/services/clip.ts"]);
		expect(problems.join("\n")).not.toContain(name);
		// 23 characters are not a name the scan judges.
		expect(plantedProblems({
			...NEUTRAL,
			"fixtures/short.json": `"${name.slice(1)}${MP4}"\n`,
		})).toEqual([]);
	});

	it("S297 AC 2: each of MLB's three clip shapes passes, in a fixture and in a source file", () =>
	{
		const hex8 = (): string => randomUUID().slice(0, 8);
		const shapes = [
			`${randomUUID()}${MP4}`,
			`${hex8()}-${hex8()}-${hex8()}-csvm-diamondgcp-asset_1280x720_59_4000K${MP4}`,
			`${hex8()}-${hex8()}-${hex8()}-csvm-diamondgcp-asset-16000K${MP4}`,
		];
		const files = Object.fromEntries(shapes.flatMap((shape, i) => [
			[`fixtures/shape-${i}.json`, `{ "url": "https://sporty-clips.mlb.com/${shape}" }\n`],
			[`packages/domain/src/shape-${i}.ts`, `export const url = "https://mlb-cuts-diamond.mlb.com/FORGE/2026/${shape}";\n`],
		]));
		expect(plantedProblems({
			...NEUTRAL,
			...files,
		})).toEqual([]);
	});

	it("S297 AC 2: a name in the allow list passes only in the file it names", () =>
	{
		const allowed = CLIP_NAMES_ALLOWED[0]!;
		const files = {
			...NEUTRAL,
			[allowed.file]: `// …${allowed.name}${MP4}\n`,
			"fixtures/elsewhere.json": `"${allowed.name}${MP4}"\n`,
		};
		expect(plantedProblems(files)).toEqual([expect.stringMatching(/^fixtures\/elsewhere\.json:1: /)]);
	});
});

describe("law L21: the key search, with stand-in keys made at run time (S297 AC 3)", () =>
{
	const shifted = (key: string, shift: number): string => Buffer.concat([Buffer.from("xyz".slice(0, shift)), Buffer.from(key)]).toString("base64");
	const forms: [string, (key: string) => string, RegExp][] = [
		["the key", (k) => k, /the key \(/],
		["the key in upper case", (k) => k.toUpperCase(), /the key \(/],
		["the dash-less key", (k) => k.replaceAll("-", "").toUpperCase(), /without its dashes/],
		["a 12-character piece of the key", (k) => `x${k.slice(10, 22)}x`, /the key \(/],
		["the key reversed", (k) => [...k].reverse().join(""), /reversed/],
		["the hex of the key's bytes", (k) => Buffer.from(k).toString("hex").toUpperCase(), /hex of the key's bytes/],
		["the key's base64 at alignment 0", (k) => shifted(k, 0), /the key's base64/],
		["the key's base64 at alignment 1", (k) => shifted(k, 1), /the key's base64/],
		["the key's base64 at alignment 2", (k) => shifted(k, 2), /the key's base64/],
		["a 12-character piece of the key's base64", (k) => `"${shifted(k, 1).slice(8, 20)}"`, /the key's base64/],
	];

	it.each(forms)("S297 AC 3: %s is found in the tree and in web/dist/, and the failure names the file and form, never the text", (_, make, form) =>
	{
		const key = randomUUID();
		const tree = plantedTree({
			...NEUTRAL,
			"docs/planted.md": `before ${make(key)} after\n`,
			"web/dist/assets/index-abc.js": `var k="${make(key)}";\n`,
		});
		const problems = keySearchProblems(tree, key, [...treeFiles(tree), ...bundleFiles(tree)]);
		expect(problems.filter((p) => p.startsWith("docs/planted.md: ")).some((p) => form.test(p))).toBe(true);
		expect(problems.filter((p) => p.startsWith("web/dist/assets/index-abc.js: ")).some((p) => form.test(p))).toBe(true);
		expect(problems.every((p) => p.startsWith("docs/planted.md: ") || p.startsWith("web/dist/"))).toBe(true);
		expect(leaks(problems.join("\n"), key)).toBe(false);
	});

	it("S297 AC 3: a key split across two lines in pieces of 12 characters is found", () =>
	{
		const key = randomUUID();
		const tree = plantedTree({
			"src/split.ts": `const a = "${key.slice(0, 18)}";\nconst b = "${key.slice(18)}";\n`,
			"src/pieces.ts": `const a = "${key.slice(0, 12)}" +\n\t"${key.slice(12, 24)}" +\n\t"${key.slice(24)}";\n`,
		});
		const problems = keySearchProblems(tree, key, treeFiles(tree));
		expect(problems).toContainEqual(expect.stringMatching(/^src\/split\.ts: holds the key \(/));
		expect(problems).toContainEqual(expect.stringMatching(/^src\/pieces\.ts: holds the key \(/));
	});

	it("S297 AC 3: the tree without it passes, and the stand-in's base64 alignments are each the bytes no neighbour touches", () =>
	{
		const key = randomUUID();
		const tree = plantedTree({
			...NEUTRAL,
			"docs/other.md": `another GUID: ${randomUUID()}\n`,
		});
		expect(keySearchProblems(tree, key, treeFiles(tree))).toEqual([]);
		for (const shift of [0, 1, 2]) expect(shifted(key, shift)).toContain(base64Core(Buffer.from(key), shift));
		expect(base64Core(Buffer.from("abc"), 0)).toBe("YWJj");
		expect(base64Core(Buffer.from("abc"), 1)).toBe("FiY");
	});

	/** A planted checkout of the private package, outside every repository, whose `index.js` leaves a mark when imported. */
	const plantedPackage = (manifest: Record<string, unknown>, files: Record<string, string> = {}): string =>
	{
		const dir = mkdtempSync(join(tmpdir(), "savant-pkg-"));
		temps.push(dir);
		writeFileSync(join(dir, "package.json"), JSON.stringify({
			name: SAVANT_PACKAGE,
			main: "index.js",
			...manifest,
		}));
		writeFileSync(join(dir, "index.js"), `require("node:fs").writeFileSync(${JSON.stringify(join(dir, "imported"))}, "1");\nthrow new Error("imported");\n`);
		for (const [path, text] of Object.entries(files))
		{
			mkdirSync(dirname(join(dir, path)), {
				recursive: true,
			});
			writeFileSync(join(dir, path), text);
		}
		return dir;
	};

	it("S297 AC 3: a planted checkout whose package.json names a stand-in key file under btSavant.keyFile is read as text, never imported", () =>
	{
		const key = randomUUID();
		const pkg = plantedPackage({
			btSavant: {
				keyFile: "secret/key.txt",
			},
		}, {
			"secret/key.txt": `${key}\n`,
		});
		const env = {
			BT_SAVANT_DIR: pkg,
			BT_SAVANT_KEY: randomUUID(),
		};
		// The package's key file wins over BT_SAVANT_KEY.
		expect(findSavantKey(env) === key).toBe(true);
		expect(existsSync(join(pkg, "imported"))).toBe(false);
		const tree = plantedTree({
			"docs/leak.md": key.replaceAll("-", ""),
		});
		const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
		expect(keySearch(tree, env, treeFiles(tree))).toContainEqual(expect.stringMatching(/^docs\/leak\.md: holds the key without its dashes/));
		expect(log).not.toHaveBeenCalled();
	});

	it("S297 AC 3: a checkout naming no key file holds no key: BT_SAVANT_KEY is read instead, and with neither the search prints the SKIPPED line", () =>
	{
		const pkg = plantedPackage({});
		const tree = plantedTree(NEUTRAL);
		const key = randomUUID();
		expect(findSavantKey({
			BT_SAVANT_DIR: pkg,
			BT_SAVANT_KEY: ` ${key}\n`,
		}) === key).toBe(true);
		const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
		expect(keySearch(tree, {
			BT_SAVANT_DIR: pkg,
		}, treeFiles(tree))).toEqual([]);
		expect(log.mock.calls).toEqual([[SKIPPED_LINE]]);
		expect(existsSync(join(pkg, "imported"))).toBe(false);
	});

	it("S297 AC 3: with BT_SAVANT_REQUIRE_KEY=1 a missing key fails instead", () =>
	{
		const tree = plantedTree(NEUTRAL);
		const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
		expect(keySearch(tree, {
			BT_SAVANT_DIR: join(tree, "no-package"),
			BT_SAVANT_REQUIRE_KEY: "1",
		}, treeFiles(tree))).toEqual([expect.stringMatching(/^no Savant key: /)]);
		expect(log).not.toHaveBeenCalled();
	});

	it("S297 AC 3: a key file inside this repository's tree, or one holding no GUID, is refused without printing it", () =>
	{
		const inRepo = plantedPackage({
			btSavant: {
				keyFile: join(ROOT, "package.json"),
			},
		});
		expect(() => findSavantKey({
			BT_SAVANT_DIR: inRepo,
		})).toThrow(/inside this repository's tree/);
		const notGuid = plantedPackage({
			btSavant: {
				keyFile: "key.txt",
			},
		}, {
			"key.txt": "not-a-key",
		});
		expect(() => findSavantKey({
			BT_SAVANT_DIR: notGuid,
		})).toThrow(/holds no GUID-shaped Savant key/);
		expect(() => findSavantKey({
			BT_SAVANT_DIR: notGuid,
			BT_SAVANT_KEY: "",
		})).not.toThrow(/not-a-key/);
		expect(() => findSavantKey({
			BT_SAVANT_DIR: join(tmpdir(), "no-such-savant-package"),
			BT_SAVANT_KEY: "12345",
		})).toThrow(/^BT_SAVANT_KEY holds no GUID-shaped Savant key/);
	});
});

// --- This tree: in the law-test unit's own task only (S297 AC 4) ---

describe.runIf(process.env.BT_SAVANT_LAW_TREE === "1")("law L21: this tree and its built web bundle (S297 AC 2, AC 3)", () =>
{
	it("L21: only the adapter imports the private package, no GUID sits beside a key in source, and no clip name is outside MLB's shapes", () =>
	{
		expect(structuralProblems(ROOT, [...treeFiles(ROOT), ...bundleFiles(ROOT)])).toEqual([]);
	});

	it("L21: the Savant key is in no file of this tree and not in web/dist/", () =>
	{
		const files = treeFiles(ROOT);
		const bundle = bundleFiles(ROOT);
		const problems = keySearch(ROOT, process.env, [...files, ...bundle]);
		// A key with no bundle to search would pass unread; the task waits on @bt/web#build, so this means a run outside it.
		if (findSavantKey(process.env) && bundle.length === 0) problems.push("web/dist/ is missing: run this through the law-test unit's build task, which builds web first");
		expect(problems).toEqual([]);
	});
});
