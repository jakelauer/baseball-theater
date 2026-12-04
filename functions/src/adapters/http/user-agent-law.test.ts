/**
 * Law L19 (docs/v3/LAWS.md; S262; owner, 2026-11-28: "Yes, make it a law (Recommended)"): every request BT sends to an
 * MLB or Baseball Savant host goes through `withBtUserAgent`, so it says `BT_USER_AGENT`, and a refusal (401, 403, 451:
 * `REFUSAL_STATUSES`) is never retried or rerouted. S254 built both; its grader proves them only at S254's commit, so
 * this test holds every later commit to them, in two halves:
 *
 * - **No direct fetch outside the wrapper** (S262 AC 2): every non-test `.ts` file under `functions/src/` (where every MLB
 *   and Savant request is made: CLAUDE.md keeps `packages/*` free of I/O, and law P3 keeps the web app off MLB) is read
 *   as a syntax tree, and every use of the global `fetch` (a call, a use as a value, a shorthand `{ fetch }`, or `fetch`
 *   read off `globalThis`, `self`, `window` or a variable bound to one, by a dot, a bracket, `Reflect.get` or
 *   destructuring) must be the argument of `withBtUserAgent(` in the same expression, or sit in a file {@link NOT_MLB}
 *   names with the hosts it calls (which may not name an MLB host or import the MLB client's URL builders). Another way
 *   to the network (Node's `http`, `https`, `http2`, `undici`, `XMLHttpRequest`, `WebSocket`) is allowed only in a file
 *   {@link OTHER_TRANSPORTS} names. The syntax tree, not a regular expression, decides what is
 *   code: a comment or a string is recognised where it starts, so the `//` in `"https://statsapi.mlb.com/"` can't hide a
 *   call later on its line, and an apostrophe in a comment can't open a string.
 * - **No retry or reroute of a refusal** (S262 AC 3): `PoliteFetch` (as the backfill builds it, inside the client),
 *   `HttpMlbStatsClient` through S254's per-method table (`test/mlb-request-table.ts`) and the recorder's two fetches
 *   are each answered every refusal status, and send no URL twice, no more requests than a plain 404 makes them and no
 *   URL a 404 doesn't (no reroute).
 *
 * A new sender of MLB or Savant requests (a new client, a job such as S264's Savant check, a script) is added to the
 * refusal drive below when it is built, as its own `it.each(refusals)` row, so the second half covers it too.
 * A new file that calls `fetch` directly must be placed, wrapped or listed with why, as S254's method table makes a new
 * client method be placed.
 */
import {
	mkdtemp, readdir, readFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { PoliteFetch } from "../../services/polite-fetch.js";
import type { Clock } from "../../services/polite-fetch.js";
import { recordEndpoints, recordSearch } from "../../services/recorder.js";
import {
	REQUEST_METHODS, sendRow, sentBy,
} from "../../test/mlb-request-table.js";
import type { SentRequest } from "../../test/mlb-request-table.js";
import {
	graphContentRequest, HttpMlbStatsClient, seasonsUrl,
} from "./mlb.js";
import { BT_USER_AGENT, REFUSAL_STATUSES } from "./user-agent.js";

/** `functions/src/`, whose files the law reads. */
const SRC = fileURLToPath(new URL("../..", import.meta.url));

/**
 * The files under `functions/src/` (paths from there) that use the global `fetch` directly and make no MLB or Savant
 * request with it, each with the hosts it calls and why. A file here that names an MLB or Savant host in a string fails
 * the law, so a listed file can't start calling MLB.
 */
export const NOT_MLB: Record<string, { hosts: string;
	why: string }> = {
	"services/polite-fetch.ts": {
		hosts: "MLB's, only through HttpMlbStatsClient",
		why: "the backfill hands its paced fetch to HttpMlbStatsClient as fetchImpl, which wraps it in withBtUserAgent (S254), so every request it sends already names BT",
	},
	"scripts/backfill.ts": {
		hosts: "Neon's API (console.neon.tech); MLB's only through HttpMlbStatsClient",
		why: "its global fetch goes to the backfill target check's Neon lookup; MLB is reached through PoliteFetch inside HttpMlbStatsClient, which wraps it",
	},
	"adapters/ai/anthropic.ts": {
		hosts: "api.anthropic.com",
		why: "an AI provider's API (S176 AC 2), not MLB; the request carries BT's own facts, never a fan's data",
	},
	"adapters/ai/openai.ts": {
		hosts: "api.openai.com",
		why: "an AI provider's API (S176 AC 2), not MLB; the request carries BT's own facts, never a fan's data",
	},
	"adapters/ai/gemini.ts": {
		hosts: "generativelanguage.googleapis.com",
		why: "an AI provider's API (S176 AC 2), not MLB; the request carries BT's own facts, never a fan's data",
	},
	"adapters/ai/workers-ai.ts": {
		hosts: "api.cloudflare.com (Workers AI)",
		why: "an AI provider's API (S176 AC 2), not MLB; the request carries BT's own facts, never a fan's data",
	},
	"scripts/ai-record-fixtures.ts": {
		hosts: "the four AI providers' APIs, through their adapters",
		why: "records each AI provider's answers once with the owner's key in the shell (S176 AC 2, BT_USE_LIVE_AI=1); never MLB",
	},
	"adapters/logto/admin.ts": {
		hosts: "Logto (the identity provider's token and management API)",
		why: "BT's own identity tenant, not MLB",
	},
	"adapters/logto/identity.ts": {
		hosts: "Logto (the identity provider's JWKS)",
		why: "BT's own identity tenant, not MLB",
	},
	"adapters/http/chadwick-register.ts": {
		hosts: "GitHub (the Chadwick Bureau register)",
		why: "the player ID register is published on GitHub, not by MLB",
	},
	"adapters/patreon/campaign-members.ts": {
		hosts: "Patreon's API (www.patreon.com)",
		why: "reads BT's own Patreon campaign members with the creator's token (S298), not MLB",
	},
	"adapters/cloudflare/edge-cache-purger.ts": {
		hosts: "Cloudflare's API (api.cloudflare.com)",
		why: "purges BT's own edge cache",
	},
	"handlers/account-harness.ts": {
		hosts: "BT's own API, on localhost in tests",
		why: "a test harness asking the account routes it serves itself",
	},
	"scripts/deploy-cleanup-previews.ts": {
		hosts: "GitHub's API (api.github.com)",
		why: "reads a pull request's state to clean up its preview deployment",
	},
	"scripts/db-copy-baseball.ts": {
		hosts: "Neon's API (console.neon.tech)",
		why: "copies baseball data between BT's own database branches",
	},
	"scripts/deploy-apis.ts": {
		hosts: "Cloudflare's API and Neon's API",
		why: "hands the global fetch on, as a shorthand { fetch }, to the deploy bootstrap's Cloudflare and Neon clients",
	},
};

/**
 * The files under `functions/src/` (paths from there) that reach the network some other way than `fetch` (Node's `http`,
 * `https`, `http2` or `undici`, `XMLHttpRequest`, `WebSocket`), each with why no MLB or Savant request goes that way. A
 * file using one of those and not listed here breaks the law, so a request can't leave around `fetch` and the wrapper.
 */
export const OTHER_TRANSPORTS: Record<string, string> = {
	"local-server.ts": "node:http's createServer: the local Node server serves BT's API; it sends no request",
	"adapters/node/http.ts": "node:http's request and response types: the local server's adapter; it sends no request",
	"handlers/account-harness.ts": "node:http's createServer: a test harness serving the account routes on localhost",
};

/** Where an MLB or Savant host shows in a string: MLB's own domain, its API and image hosts, and Baseball Savant. */
const MLB_HOST = /mlb\.com|mlbinfra\.com|mlbstatic\.com|baseballsavant/;

/** The global objects `fetch` can be read off: `globalThis` everywhere, `self` in Workers, `window` in a browser. */
const GLOBAL_OBJECTS = new Set(["globalThis", "self", "window"]);

/** Modules that send requests without `fetch`. */
const TRANSPORT_MODULES = /^(node:)?(http|https|http2)$|^undici$/;

/** Globals that open a connection without `fetch`. */
const TRANSPORT_GLOBALS = new Set(["XMLHttpRequest", "WebSocket"]);

/** What a NOT_MLB file may import from the MLB client's module: the client (which wraps its own fetch) and its options. */
const MLB_CLIENT_NAMES = new Set(["HttpMlbStatsClient", "HttpMlbStatsClientOptions"]);

/** One use found in a file: its line, its code and, for a `fetch`, whether `withBtUserAgent` wraps it. */
export type FetchUse = { line: number;
	code: string;
	wrapped: boolean };

/** Everything law L19 reads in one file, from one walk of its syntax tree. */
export type FileScan = {
	/** Each use of the global `fetch`. */
	fetches: FetchUse[];
	/** Each use of another way to the network (`TRANSPORT_MODULES`, `TRANSPORT_GLOBALS`). */
	transports: FetchUse[];
	/** Each string or template text naming an MLB or Savant host (comments are not literals). */
	hosts: string[];
	/** Each name imported from the MLB client's module (`adapters/http/mlb.js`) other than the client itself. */
	mlbImports: string[];
};

/** Whether `node` lies inside a type (`typeof fetch`, `Parameters<typeof fetch>`), which names fetch but sends nothing. */
function inType(node: ts.Node): boolean
{
	for (let at: ts.Node | undefined = node.parent; at; at = at.parent)
	{
		if (at.kind >= ts.SyntaxKind.FirstTypeNode && at.kind <= ts.SyntaxKind.LastTypeNode) return true;
	}
	return false;
}

/**
 * Whether an identifier refers to a global of its name: not a name being declared (a `fetch(request)` handler, a `fetch:`
 * property, a parameter, a variable) or read off another object (`this.fetch`, `options.fetch`), and not inside a type.
 * A shorthand property `{ fetch }` is a use: it hands the global on.
 */
function isGlobalReference(node: ts.Identifier): boolean
{
	const parent = node.parent;
	if (ts.isShorthandPropertyAssignment(parent)) return true;
	if ("name" in parent && parent.name === node) return false;
	if ("propertyName" in parent && parent.propertyName === node) return false;
	// `typeof fetch === "function"` asks whether the global exists; it sends nothing.
	if (ts.isTypeOfExpression(parent) || ts.isQualifiedName(parent) || ts.isLabeledStatement(parent) || ts.isBreakOrContinueStatement(parent)) return false;
	return !inType(node);
}

/** `expr` without the parentheses, casts, non-null and `satisfies` around it, which change no value. */
function unwrap(expr: ts.Expression): ts.Expression
{
	let at = expr;
	while (ts.isParenthesizedExpression(at) || ts.isAsExpression(at) || ts.isTypeAssertionExpression(at) || ts.isNonNullExpression(at)
		|| ts.isSatisfiesExpression(at)) at = at.expression;
	return at;
}

/** Whether a key reads `fetch` or might: the literal name, or any key that isn't a literal (a variable, a call). */
function mayBeFetchKey(key: ts.Expression): boolean
{
	const bare = unwrap(key);
	if (ts.isStringLiteralLike(bare)) return bare.text === "fetch";
	return !ts.isNumericLiteral(bare);
}

/** The line and code of a node, for a break's message. */
function located(file: ts.SourceFile, node: ts.Node, wrapped: boolean): FetchUse
{
	return {
		line: file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1,
		code: node.getText(file),
		wrapped,
	};
}

/**
 * Whether `use` is (inside) an argument of a `withBtUserAgent(…)` call in the same expression: walking up from it reaches
 * that call through its argument before any block, so `withBtUserAgent((input, init) => fetch(input, init))` is wrapped
 * and a `fetch` in a function body (`{ return fetch(…); }`) or another statement is not.
 */
function isWrapped(use: ts.Node): boolean
{
	let child = use;
	for (let at: ts.Node | undefined = use.parent; at && !ts.isBlock(at) && !ts.isSourceFile(at); at = at.parent)
	{
		if (ts.isCallExpression(at) && ts.isIdentifier(at.expression) && at.expression.text === "withBtUserAgent" && at.arguments.some((a) => a === child)) return true;
		child = at;
	}
	return false;
}

/** Parses a file's text as TypeScript (`fileName` only picks TSX for a `.tsx`). */
function parse(fileName: string, text: string): ts.SourceFile
{
	return ts.createSourceFile(fileName, text, ts.ScriptTarget.Latest, true, fileName.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
}

/** Whether a module specifier in `fileName` (a path from `functions/src/`) names the MLB client's module. */
function isMlbClientModule(fileName: string, specifier: string): boolean
{
	if (!specifier.startsWith(".")) return false;
	return path.posix.join(path.posix.dirname(fileName), specifier) === "adapters/http/mlb.js";
}

/**
 * Reads one file for law L19 in one in-order walk of its syntax tree. A `fetch` use is the global `fetch` as a name (a
 * call, a value, `{ fetch }`), or read off a global object (`globalThis`, `self`, `window`, or a variable bound to one,
 * through casts and parentheses) by a dot, a bracket whose key is `"fetch"` or not a literal, `Reflect.get`, or
 * destructuring (`const { fetch: f } = globalThis`). Aliases are learnt in source order, so `const g = globalThis` counts
 * from its declaration on.
 */
export function scanFile(fileName: string, text: string): FileScan
{
	const file = parse(fileName, text);
	const aliases = new Set<string>();
	const scan: FileScan = {
		fetches: [],
		transports: [],
		hosts: [],
		mlbImports: [],
	};
	const isGlobalObject = (expr: ts.Expression): boolean =>
	{
		const bare = unwrap(expr);
		return ts.isIdentifier(bare) && (GLOBAL_OBJECTS.has(bare.text) || aliases.has(bare.text));
	};
	const isGlobalFetchRead = (node: ts.Node): boolean =>
	{
		if (ts.isPropertyAccessExpression(node)) return node.name.text === "fetch" && isGlobalObject(node.expression);
		if (ts.isElementAccessExpression(node)) return isGlobalObject(node.expression) && mayBeFetchKey(node.argumentExpression);
		if (ts.isCallExpression(node))
		{
			const callee = unwrap(node.expression);
			const [target, key] = node.arguments;
			return ts.isPropertyAccessExpression(callee) && ts.isIdentifier(callee.expression) && callee.expression.text === "Reflect"
				&& target !== undefined && key !== undefined && isGlobalObject(target) && mayBeFetchKey(key);
		}
		return false;
	};
	const visit = (node: ts.Node): void =>
	{
		// Bindings off a global object: `const`/`let`, a parameter's default (`({ fetch } = globalThis) =>`), and an
		// assignment (`({ fetch: f } = globalThis)`, `g = globalThis`).
		const isKeyFetch = (key: ts.Node): boolean => ((ts.isIdentifier(key) || ts.isStringLiteral(key)) && key.text === "fetch")
			|| (ts.isComputedPropertyName(key) && mayBeFetchKey(key.expression));
		if ((ts.isVariableDeclaration(node) || ts.isParameter(node)) && node.initializer && isGlobalObject(node.initializer))
		{
			if (ts.isIdentifier(node.name)) aliases.add(node.name.text);
			else if (ts.isObjectBindingPattern(node.name))
			{
				for (const element of node.name.elements)
				{
					if (element.dotDotDotToken !== undefined || isKeyFetch(element.propertyName ?? element.name)) scan.fetches.push(located(file, element, false));
				}
			}
		}
		if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken && isGlobalObject(node.right))
		{
			const target = unwrap(node.left);
			if (ts.isIdentifier(target)) aliases.add(target.text);
			else if (ts.isObjectLiteralExpression(target))
			{
				for (const property of target.properties)
				{
					const readsFetch = ts.isSpreadAssignment(property)
						|| ((ts.isPropertyAssignment(property) || ts.isShorthandPropertyAssignment(property)) && isKeyFetch(property.name));
					if (readsFetch) scan.fetches.push(located(file, property, false));
				}
			}
		}
		if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier))
		{
			const specifier = node.moduleSpecifier.text;
			if (TRANSPORT_MODULES.test(specifier)) scan.transports.push(located(file, node, false));
			if (isMlbClientModule(fileName, specifier))
			{
				const bindings = ts.isImportDeclaration(node) ? node.importClause?.namedBindings : node.exportClause;
				if (bindings && (ts.isNamedImports(bindings) || ts.isNamedExports(bindings)))
				{
					for (const element of bindings.elements)
					{
						const name = (element.propertyName ?? element.name).text;
						if (!MLB_CLIENT_NAMES.has(name)) scan.mlbImports.push(name);
					}
				}
				else scan.mlbImports.push(node.getText(file));
			}
		}
		if (ts.isCallExpression(node) && node.arguments.length > 0 && (node.expression.kind === ts.SyntaxKind.ImportKeyword || (ts.isIdentifier(node.expression) && node.expression.text === "require")))
		{
			const [specifier] = node.arguments;
			if (specifier && ts.isStringLiteralLike(specifier))
			{
				if (TRANSPORT_MODULES.test(specifier.text)) scan.transports.push(located(file, node, false));
				if (isMlbClientModule(fileName, specifier.text)) scan.mlbImports.push(node.getText(file));
			}
		}
		if (ts.isIdentifier(node) && TRANSPORT_GLOBALS.has(node.text) && isGlobalReference(node)) scan.transports.push(located(file, node, false));
		if (ts.isStringLiteralLike(node) || ts.isTemplateLiteralToken(node))
		{
			if (MLB_HOST.test(node.text)) scan.hosts.push(node.text);
		}
		if (isGlobalFetchRead(node) || (ts.isIdentifier(node) && node.text === "fetch" && isGlobalReference(node)))
		{
			scan.fetches.push(located(file, node, isWrapped(node)));
			return;
		}
		ts.forEachChild(node, visit);
	};
	visit(file);
	return scan;
}

/** Every use of the global `fetch` in a file's text ({@link scanFile}'s `fetches`). */
export function fetchUses(fileName: string, text: string): FetchUse[]
{
	return scanFile(fileName, text).fetches;
}

/**
 * What breaks law L19's first half in one file (`file` a path from `functions/src/`): in a file `notMlb` doesn't list,
 * each unwrapped use of the global `fetch`; in a listed one, each string naming an MLB or Savant host and each import of
 * the MLB client module's URL builders; and in a file `otherTransports` doesn't list, each other way to the network.
 */
export function lawBreaks(file: string, text: string, notMlb: Record<string, unknown> = NOT_MLB, otherTransports: Record<string, unknown> = OTHER_TRANSPORTS): string[]
{
	const scan = scanFile(file, text);
	const breaks: string[] = [];
	if (file in notMlb)
	{
		breaks.push(...scan.hosts.map((host) => `${file}: listed in NOT_MLB but names an MLB or Savant host, "${host}"`));
		breaks.push(...scan.mlbImports.map((name) => `${file}: listed in NOT_MLB but imports ${name} from the MLB client's module`));
	}
	else
	{
		breaks.push(...scan.fetches.filter((use) => !use.wrapped)
			.map((use) => `${file}:${use.line}: ${use.code} is the global fetch outside withBtUserAgent, in a file NOT_MLB doesn't list`));
	}
	if (!(file in otherTransports))
	{
		breaks.push(...scan.transports.map((use) => `${file}:${use.line}: ${use.code} reaches the network without fetch, in a file OTHER_TRANSPORTS doesn't list`));
	}
	return breaks;
}

/** Every non-test `.ts` file under `functions/src/`, as paths from there with `/` separators. */
async function sourceFiles(dir = SRC): Promise<string[]>
{
	const entries = await readdir(dir, {
		withFileTypes: true,
	});
	const nested = await Promise.all(entries.map(async (entry) =>
	{
		const full = path.join(dir, entry.name);
		if (entry.isDirectory()) return sourceFiles(full);
		return entry.name.endsWith(".ts") && !entry.name.endsWith(".test.ts") ? [path.relative(SRC, full).split(path.sep).join("/")] : [];
	}));
	return nested.flat().sort();
}

describe("law L19: no direct fetch to MLB outside withBtUserAgent (S262 AC 2)", () =>
{
	it("S262 AC 2: no non-test file under functions/src/ uses the global fetch outside withBtUserAgent unless NOT_MLB lists it, and no listed file names an MLB or Savant host", async () =>
	{
		const files = await sourceFiles();
		expect(files.length).toBeGreaterThan(100);
		const breaks: string[] = [];
		for (const file of files) breaks.push(...lawBreaks(file, await readFile(path.join(SRC, file), "utf8")));
		expect(breaks).toEqual([]);
	});

	it("S262 AC 2: every NOT_MLB entry is a file that still uses the global fetch, with its hosts and why", async () =>
	{
		for (const [file, entry] of Object.entries(NOT_MLB))
		{
			const uses = fetchUses(file, await readFile(path.join(SRC, file), "utf8"));
			expect(uses.length, file).toBeGreaterThan(0);
			expect(entry.hosts.length, file).toBeGreaterThan(0);
			expect(entry.why.length, file).toBeGreaterThan(0);
		}
	});

	it("S262 AC 2: the files that call MLB wrap every use (HttpMlbStatsClient, the recorder, the User-Agent check)", async () =>
	{
		for (const file of ["adapters/http/mlb.ts", "services/recorder.ts", "scripts/check-user-agent.ts"])
		{
			const uses = fetchUses(file, await readFile(path.join(SRC, file), "utf8"));
			expect(file in NOT_MLB, file).toBe(false);
			expect(uses.length, file).toBeGreaterThan(0);
			expect(uses.every((use) => use.wrapped), file).toBe(true);
		}
	});

	it.each([
		["a call", "fetch(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["a use as a value", "const options: { fetch?: typeof fetch } = {};\n(options.fetch ?? fetch)(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["globalThis.fetch", "globalThis.fetch(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["self.fetch", "self.fetch(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["window.fetch", "window.fetch(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["globalThis[\"fetch\"]", "globalThis[\"fetch\"](\"https://statsapi.mlb.com/api/v1/sports\");"],
		["self[\"fetch\"]", "self[\"fetch\"](\"https://statsapi.mlb.com/api/v1/sports\");"],
		["a shorthand property handed on", "declare function send(o: object): void;\nsend({ fetch });"],
		["a value kept under another name", "const send = fetch;\nsend(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["fetch destructured off globalThis under another name", "const { fetch: f } = globalThis;\nawait f(\"https://statsapi.mlb.com/x\");"],
		["fetch destructured off self", "const { fetch } = self;\nawait fetch(\"https://statsapi.mlb.com/x\");"],
		["fetch from a parameter's default", "export function f({ fetch } = globalThis): Promise<Response>\n{\n\treturn fetch(\"https://statsapi.mlb.com/x\");\n}"],
		["fetch renamed in an arrow's parameter default", "export const f = ({ fetch: send }: typeof globalThis = self) => send(\"https://statsapi.mlb.com/x\");"],
		["fetch by assignment destructuring", "let f: typeof fetch;\n({ fetch: f } = globalThis);\nvoid f(\"https://statsapi.mlb.com/x\");"],
		["a variable assigned globalThis later", "let g: typeof globalThis | undefined;\ng = globalThis;\nvoid g.fetch(\"https://statsapi.mlb.com/x\");"],
		["the rest of globalThis destructured", "const { ...g } = globalThis;\nawait g.fetch(\"https://statsapi.mlb.com/x\");"],
		["a variable bound to globalThis", "declare const url: string;\nconst g = globalThis;\nawait g.fetch(url);"],
		["an alias of an alias, through a cast", "const g = globalThis;\nconst h = (g as typeof globalThis);\nawait h[\"fetch\"](\"https://statsapi.mlb.com/x\");"],
		["Reflect.get off globalThis", "const f = Reflect.get(globalThis, \"fetch\") as typeof fetch;\nawait f(\"https://statsapi.mlb.com/x\");"],
		["a cast globalThis with a literal key", "void (globalThis as any)[\"fetch\"](\"https://statsapi.mlb.com/x\");"],
		["a cast globalThis with a variable key", "const key = \"fe\" + \"tch\";\nvoid (globalThis as any)[key](\"https://statsapi.mlb.com/x\");"],
		["Reflect.get with a variable key", "declare const key: string;\nawait Reflect.get(self, key)(\"https://statsapi.mlb.com/x\");"],
		["node:https", "import { request } from \"node:https\";\nrequest(\"https://statsapi.mlb.com/x\");"],
		["http, required", "const http = require(\"http\");\nhttp.get(\"https://statsapi.mlb.com/x\");"],
		["undici, imported late", "const { request } = await import(\"undici\");\nawait request(\"https://statsapi.mlb.com/x\");"],
		["XMLHttpRequest", "const xhr = new XMLHttpRequest();\nxhr.open(\"GET\", \"https://statsapi.mlb.com/x\");"],
		["WebSocket", "const socket = new WebSocket(\"wss://ws.statsapi.mlb.com/x\");\nvoid socket;"],
		["a call inside a template's expression", 'const s = `${await fetch("https://statsapi.mlb.com/api/v1/sports")}`;'],
		["a string's // on the same line", "const u = \"https://statsapi.mlb.com/api/v1/sports\"; fetch(u)"],
		["a comment's apostrophe before a call", "// don't fetch(x)\nfetch(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["a fetch in a function body passed to the wrapper", "declare function withBtUserAgent(f: typeof fetch): typeof fetch;\nwithBtUserAgent(async (input, init) =>\n{\n\treturn fetch(\"https://statsapi.mlb.com/api/v1/sports\");\n});"],
	])("S262 AC 2: a planted %s in an unlisted file breaks the law", (_case, text) =>
	{
		expect(lawBreaks("services/planted.ts", text)).not.toEqual([]);
	});

	it.each([
		["the request inside the wrapper", "const send = withBtUserAgent((input, init) => fetch(input, init));\nawait send(\"https://statsapi.mlb.com/api/v1/sports\");"],
		["the default the client builds", "this.fetchImpl = withBtUserAgent(options.fetchImpl ?? ((input, init) => fetch(input, init)));"],
		["a Durable Object's handler", "export class Hub\n{\n\tfetch(request: Request): Promise<Response>\n\t{\n\t\treturn Promise.resolve(new Response(request.url));\n\t}\n}"],
		["an option's type", "export type Options = { fetch?: typeof fetch };"],
		["a member read off another object", "declare const options: { fetch: typeof fetch };\noptions.fetch(\"https://statsapi.mlb.com/api/v1/sports\");\nclass A\n{\n\tfetch = options.fetch;\n\tgo(): Promise<Response>\n\t{\n\t\treturn this.fetch(\"https://statsapi.mlb.com/api/v1/sports\");\n\t}\n}"],
		["a commented-out call", "// fetch(\"https://statsapi.mlb.com/\")"],
		["a comment's apostrophe alone", "// don't fetch(x)"],
		["a job name", "const scope = { job: \"fetch\" };"],
		["a template's text", "const id = 1;\nconst label = `fetch ${id}`;"],
		["a runtime typeof check", "export const hasFetch = typeof fetch === \"function\";"],
		["another global destructured in a parameter default and an assignment", "export function f({ crypto } = globalThis): void\n{\n\tvoid crypto;\n}\nlet n: unknown;\n({ navigator: n } = globalThis);\nvoid n;"],
		["another global read off globalThis", "const g = globalThis;\nconst n = g.navigator;\nvoid n;\nconst { crypto } = globalThis;\nvoid crypto;"],
		["a numeric index off a global alias", "const g = globalThis as unknown as string[];\nvoid g[0];"],
		["a WebSocket type only", "export type Socket = WebSocket;\nexport function open(s: WebSocket): void\n{\n\tvoid s;\n}"],
		["fetch in parameter types", "function f(input: Parameters<typeof fetch>[0]): void\n{\n\tvoid input;\n}"],
	])("S262 AC 2: %s in an unlisted file keeps the law", (_case, text) =>
	{
		expect(lawBreaks("services/planted.ts", text)).toEqual([]);
	});

	it("S262 AC 2: a listed file that names an MLB or Savant host breaks the law, and one that doesn't keeps it", () =>
	{
		expect(lawBreaks("services/polite-fetch.ts", "fetch(\"https://baseballsavant.mlb.com/gf?game_pk=1\");")).toEqual([
			"services/polite-fetch.ts: listed in NOT_MLB but names an MLB or Savant host, \"https://baseballsavant.mlb.com/gf?game_pk=1\"",
		]);
		expect(lawBreaks("services/polite-fetch.ts", "const host = `bdfed.stitch.mlbinfra.com/${1}`;")).not.toEqual([]);
		expect(lawBreaks("services/polite-fetch.ts", "fetch(\"https://api.github.com/repos\");\n// statsapi.mlb.com is reached only through the client")).toEqual([]);
	});

	it("S262 AC 2: a listed file may import the MLB client, never its URL builders", () =>
	{
		expect(lawBreaks("scripts/backfill.ts", "import { HttpMlbStatsClient } from \"../adapters/http/mlb.js\";\nimport type { HttpMlbStatsClientOptions } from \"../adapters/http/mlb.js\";")).toEqual([]);
		expect(lawBreaks("scripts/backfill.ts", "import { HttpMlbStatsClient, savantGameFeedUrl } from \"../adapters/http/mlb.js\";")).toEqual([
			"scripts/backfill.ts: listed in NOT_MLB but imports savantGameFeedUrl from the MLB client's module",
		]);
		expect(lawBreaks("adapters/http/chadwick-register.ts", "import { standingsUrl as u } from \"./mlb.js\";")).not.toEqual([]);
		expect(lawBreaks("services/polite-fetch.ts", "import * as mlb from \"../adapters/http/mlb.js\";")).not.toEqual([]);
		expect(lawBreaks("services/polite-fetch.ts", "const mlb = await import(\"../adapters/http/mlb.js\");")).not.toEqual([]);
	});

	it("S262 AC 2: a file OTHER_TRANSPORTS lists may use node:http, and the same use in another file breaks the law", () =>
	{
		expect(lawBreaks("local-server.ts", "import { createServer } from \"node:http\";\ncreateServer();")).toEqual([]);
		expect(lawBreaks("services/planted.ts", "import { createServer } from \"node:http\";\ncreateServer();")).not.toEqual([]);
	});

	it("S262 AC 2: every OTHER_TRANSPORTS entry is a file that still uses another way to the network, with why", async () =>
	{
		for (const [file, why] of Object.entries(OTHER_TRANSPORTS))
		{
			expect(scanFile(file, await readFile(path.join(SRC, file), "utf8")).transports.length, file).toBeGreaterThan(0);
			expect(why.length, file).toBeGreaterThan(0);
		}
	});

	it("S262 AC 2: a break names the file, its line and the code", () =>
	{
		expect(lawBreaks("services/planted.ts", "const a = 1;\nvoid a;\nself[\"fetch\"](\"https://statsapi.mlb.com/api/v1/sports\");")).toEqual([
			"services/planted.ts:3: self[\"fetch\"] is the global fetch outside withBtUserAgent, in a file NOT_MLB doesn't list",
		]);
	});
});

/** A fake fetch answering `statuses` in turn (the last one from then on) and keeping each request, as `sentBy` does. */
function answering(...statuses: number[]): { fetchImpl: typeof fetch;
	sent: SentRequest[] }
{
	const sent: SentRequest[] = [];
	return {
		sent,
		fetchImpl: async (input, init) =>
		{
			sent.push({
				url: String(input),
				headers: new Headers(init?.headers),
			});
			return new Response("{}", {
				status: statuses[Math.min(sent.length, statuses.length) - 1],
			});
		},
	};
}

/**
 * The law's second half for one sender: answered a refusal, it asked no URL twice, no more requests than the same call
 * answered a plain 404 and no URL that call didn't ask (a reroute), every one naming BT. Throws (an `expect` failure)
 * otherwise.
 */
function expectNoRetry(refused: SentRequest[], plain: SentRequest[], label: string): void
{
	const urls = refused.map((request) => request.url);
	expect(urls.length, label).toBeGreaterThan(0);
	expect(new Set(urls).size, `${label}: a URL asked twice`).toBe(urls.length);
	expect(urls.length, `${label}: more requests than a 404 makes`).toBeLessThanOrEqual(plain.length);
	// Rerouted: a URL the same call never asks when answered a plain 404 (another host, path or query).
	const asked = new Set(plain.map((request) => request.url));
	expect(urls.filter((url) => !asked.has(url)), `${label}: a URL a 404 never makes it ask`).toEqual([]);
	for (const request of refused) expect(request.headers.get("user-agent"), label).toBe(BT_USER_AGENT);
}

/** A clock whose sleeps pass at once, so a back-off costs no real time. */
function instantClock(): Clock
{
	let t = 0;
	return {
		now: () => t,
		sleep: async (ms) =>
		{
			t += ms;
		},
	};
}

/** The client as the backfill builds it: `PoliteFetch`'s paced fetch inside `HttpMlbStatsClient`, over `fetchImpl`. */
function politeClient(fetchImpl: typeof fetch): HttpMlbStatsClient
{
	const polite = new PoliteFetch({
		today: "2026-09-05",
		fetchImpl,
		clock: instantClock(),
	});
	return new HttpMlbStatsClient({
		fetchImpl: polite.fetch,
	});
}

/** Each recorder call, sent through `fetchImpl` into a new temporary folder (refused or not, its rejection is expected). */
const RECORDER_CALLS: Record<string, (fetchImpl: typeof fetch) => Promise<unknown>> = {
	recordEndpoints: async (fetchImpl) => recordEndpoints([
		{
			name: "graphql-content-1",
			...graphContentRequest(1),
		},
		{
			name: "seasons-2027",
			url: seasonsUrl(2027),
		},
	], await mkdtemp(path.join(tmpdir(), "bt-l19-")), {
		fetchImpl,
	}),
	recordSearch: async (fetchImpl) => recordSearch("walk-off", await mkdtemp(path.join(tmpdir(), "bt-l19-search-")), {
		fetchImpl,
	}),
};

describe("law L19: a refusal is never retried or rerouted (S262 AC 3)", () =>
{
	afterEach(() =>
	{
		vi.restoreAllMocks();
	});

	const refusals = [...REFUSAL_STATUSES];

	it("S262 AC 3: the refusals are 401, 403 and 451", () =>
	{
		expect(refusals.sort()).toEqual([401, 403, 451]);
	});

	it.each(refusals)("S262 AC 3: PoliteFetch, as the backfill builds it, answers a %i after one request", async (status) =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const plain = answering(404);
		await sendRow(REQUEST_METHODS.fetchSchedule!, politeClient(plain.fetchImpl));
		const refused = answering(status);
		await sendRow(REQUEST_METHODS.fetchSchedule!, politeClient(refused.fetchImpl));
		expect(refused.sent).toHaveLength(1);
		expectNoRetry(refused.sent, plain.sent, `PoliteFetch ${status}`);
	});

	it("S262 AC 3: PoliteFetch's 429 control row does retry, and the check sees it", async () =>
	{
		const plain = answering(404);
		await sendRow(REQUEST_METHODS.fetchSchedule!, politeClient(plain.fetchImpl));
		const throttled = answering(429, 200);
		await sendRow(REQUEST_METHODS.fetchSchedule!, politeClient(throttled.fetchImpl));
		expect(throttled.sent).toHaveLength(2);
		expect(() => expectNoRetry(throttled.sent, plain.sent, "PoliteFetch 429")).toThrow();
	});

	it.each(refusals)("S262 AC 3: every HttpMlbStatsClient method in S254's table, answered a %i, asks no URL twice and nothing a 404 doesn't", async (status) =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		for (const [name, row] of Object.entries(REQUEST_METHODS))
		{
			const plain = sentBy(404);
			await sendRow(row, new HttpMlbStatsClient({
				fetchImpl: plain.fetchImpl,
			}));
			const refused = sentBy(status);
			await sendRow(row, new HttpMlbStatsClient({
				fetchImpl: refused.fetchImpl,
			}));
			expectNoRetry(refused.sent, plain.sent, `${name} ${status}`);
		}
	});

	it.each(refusals)("S262 AC 3: the recorder's two fetches (recordEndpoints, recordSearch), answered a %i, ask once and stop", async (status) =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		for (const [name, call] of Object.entries(RECORDER_CALLS))
		{
			const plain = sentBy(404);
			await call(plain.fetchImpl).catch(() => undefined);
			const refused = sentBy(status);
			await expect(call(refused.fetchImpl), name).rejects.toThrow(String(status));
			expect(refused.sent, name).toHaveLength(1);
			expectNoRetry(refused.sent, plain.sent, `${name} ${status}`);
		}
	});

	it("S262 AC 3: control: the check fails on a fetch that retries a 403 once", async () =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const retrying = (fetchImpl: typeof fetch): typeof fetch => async (input, init) =>
		{
			const response = await fetchImpl(input, init);
			return response.status === 403 ? fetchImpl(input, init) : response;
		};
		const plain = sentBy(404);
		await sendRow(REQUEST_METHODS.fetchSchedule!, new HttpMlbStatsClient({
			fetchImpl: retrying(plain.fetchImpl),
		}));
		const refused = sentBy(403);
		await sendRow(REQUEST_METHODS.fetchSchedule!, new HttpMlbStatsClient({
			fetchImpl: retrying(refused.fetchImpl),
		}));
		expect(refused.sent).toHaveLength(2);
		expect(() => expectNoRetry(refused.sent, plain.sent, "retrying 403")).toThrow();
	});

	it("S262 AC 3: control: the check fails on a fetch that reroutes a 403 to another host", async () =>
	{
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const rerouting = (fetchImpl: typeof fetch): typeof fetch => async (input, init) =>
		{
			const response = await fetchImpl(input, init);
			return response.status === 403 ? fetchImpl(String(input).replace("statsapi.mlb.com", "mirror.example"), init) : response;
		};
		const plain = sentBy(404);
		await sendRow(REQUEST_METHODS.fetchSchedule!, new HttpMlbStatsClient({
			fetchImpl: rerouting(plain.fetchImpl),
		}));
		const refused = sentBy(403);
		await sendRow(REQUEST_METHODS.fetchSchedule!, new HttpMlbStatsClient({
			fetchImpl: rerouting(refused.fetchImpl),
		}));
		expect(refused.sent).toHaveLength(2);
		expect(() => expectNoRetry(refused.sent, plain.sent, "rerouting 403")).toThrow();
		// A reroute alone, with no extra request: the one URL asked is not one the 404 run asked.
		const headers = new Headers({
			"User-Agent": BT_USER_AGENT,
		});
		expect(() => expectNoRetry([{
			url: "https://mirror.example/api/v1/schedule",
			headers,
		}], [{
			url: "https://statsapi.mlb.com/api/v1/schedule",
			headers,
		}], "rerouted")).toThrow("a URL a 404 never makes it ask");
	});
});
