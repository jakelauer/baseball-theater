#!/usr/bin/env bash
# Grader for story S228 — domain by subpath: measure first (in a copy) how far one subpath export per domain module
# narrows the tests a domain change reaches through Vitest's import graph, convert only if the copy's median reach is
# at most half the original tree's (or the owner says to anyway), then export each module as `@bt/domain/<module>`,
# make every consumer import what it uses, lint a bare import away, take the barrel off the hot-file lists and
# measure again. A commit-time proof of this story (S84).
# Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/). No network. Writes only under /tmp,
# except AC 4's lint fixture, which the AC places inside functions/src/ (a folder the config lints and a tsconfig
# includes) and the trap removes on any exit. Does its own checking (never `pnpm verify`); runs ESLint on that one
# fixture and the 'S228 AC 5' test in scripts/backlog-vault/claims.test.ts. Never pipes into `grep -q` (pipefail,
# LOOP §7 checklist item 38): a text is captured first.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: the story's **Measured:** note lists every non-test domain module (never index.ts) the sampled commits changed, each with its functions and web counts in the original tree and the copy, both medians (which match the rows), and the 30 commits sampled, exactly the last 30 non-merge commits on origin/stage (at BASE) touching packages/domain/src/; the measuring script under scripts/backlog-vault/ exists"
check 2 "AC 2: the copy's median reach is at most half the original tree's, or a **Decision:** line quotes the owner choosing to convert"
check 3 "AC 3: packages/domain/package.json exports every non-test module of packages/domain/src/ as @bt/domain/<module>, types and import pointing at its source; packages/domain/src/index.ts is removed (or kept with the commit body naming why and its header naming the consumer, baseball-theater-savant)"
check 4 "AC 4: no source file (*.ts, *.tsx, *.js, *.mjs) outside packages/domain/ imports, mocks or loads bare @bt/domain or the kept barrel (@bt/domain/index); ESLint reports no-restricted-imports on each in a fixture inside functions/src/; and data-classification.test.ts, which reads packages/domain/src/types.ts from disk, value-imports @bt/domain/types, so a types.ts change selects it"
check 5 "AC 5: HOT_FILES in claims.ts and run-backlog's step 3.2 no longer name packages/domain/src/index.ts and step 3.2 says what replaced it (S228); claims.test.ts follows (its 'S228 AC 5' test passes)"
check 6 "AC 6: the **Measured:** note holds each module's after counts, each no higher than the copy predicted"
check 7 "AC 7: CLAUDE.md's Code style section says to import domain by subpath and why (a change reaches only the tests that import what changed)"
check 8 "AC 8: the ESLint rule's message says to import the module's subpath and why; the measuring script's header says what it rewrites and that it writes only into the copy"
check 9 "AC 9: S228 changed no file outside its fence and created scripts/verify-S228.sh"
check 10 "AC 9: S228's Status is done: its snapshot records done"

# The commit S228's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=115b96238b94becf922955fd0e26dbd65cec8622

TMP="$(mktemp -d /tmp/verify-S228.XXXXXX)"
FIXTURE=functions/src/verify-s228-bare-domain-import.ts
trap 'rm -rf "$TMP"; rm -f "$FIXTURE"' EXIT
VAULT=scripts/backlog-vault
REACH=$VAULT/domain-reach.ts
PKG=packages/domain/package.json
SRC=packages/domain/src
RUN_SKILL=.claude/skills/run-backlog/SKILL.md

story_own_changed_files S228 "$BASE" . >"$TMP/changed"
node scripts/backlog-vault/text-records.ts newest S228 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S228"

# The **Measured:** note, read by one parser: its rows, its stated medians and its sampled commits, as JSON.
# A row is "| `<module>.ts` | <f> + <w> = <n> | <f> + <w> = <n> | <f> + <w> = <n> or — |" (original, copy, after).
node -e '
	const text = require("fs").readFileSync(process.argv[1], "utf8");
	const at = text.search(/^\*\*Measured:\*\*/m);
	if (at < 0) { console.log(JSON.stringify({ found: false })); process.exit(0); }
	const note = text.slice(at).split(/\n(?=\*\*[A-Z][^*\n]*:\*\*)/)[0];
	const cell = "\\s*(\\d+) \\+ (\\d+) = (\\d+)\\s*";
	const rowRe = new RegExp("^\\| `([^`]+)` \\|" + cell + "\\|" + cell + "\\|(?:" + cell + "\\||\\s*—\\s*\\|)\\s*$", "gm");
	const rows = [...note.matchAll(rowRe)].map((m) => ({
		module: m[1],
		original: [+m[2], +m[3], +m[4]],
		copy: [+m[5], +m[6], +m[7]],
		after: m[8] === undefined ? null : [+m[8], +m[9], +m[10]],
	}));
	const num = (re) => { const m = note.match(re); return m ? Number(m[1]) : null; };
	const commits = (note.match(/Commits sampled[^:]*:([^\n]*)/) ?? ["", ""])[1].match(/[0-9a-f]{7,40}/g) ?? [];
	console.log(JSON.stringify({
		found: true, rows, commits,
		medianOriginal: num(/Median reach: original ([\d.]+)/),
		medianCopy: num(/Median reach:[^\n]*copy ([\d.]+)/),
		medianAfter: num(/Median reach:[^\n]*after ([\d.]+)/),
	}));
' "$TMP/story.md" >"$TMP/note.json" 2>/dev/null || echo '{"found":false}' >"$TMP/note.json"
# note <js expression over n> — evaluates against the parsed note.
note() {
	node -e 'const n = require(process.argv[1]); const median = (xs) => { const s = [...xs].sort((a, b) => a - b); const h = s.length >> 1; return s.length === 0 ? null : s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; }; console.log(eval(process.argv[2]));' "$TMP/note.json" "$1"
}

# --- Check 1: AC 1: the measurement, recorded ---
[ -f "$REACH" ] || bad 1 "$REACH (the measuring script) missing"
if [ "$(note 'n.found')" != "true" ]; then
	bad 1 "the story has no **Measured:** note"
else
	[ "$(note 'n.rows.length')" -gt 0 ] || bad 1 "the **Measured:** note lists no module rows"
	[ "$(note 'n.rows.some((r) => /(^|\/)index\.ts$/.test(r.module))')" = "false" ] || bad 1 "the **Measured:** note lists index.ts"
	[ "$(note 'n.rows.every((r) => r.original[0] + r.original[1] === r.original[2] && r.copy[0] + r.copy[1] === r.copy[2])')" = "true" ] || bad 1 "a row's functions + web counts do not sum to its reach"
	[ "$(note 'n.medianOriginal !== null && n.medianCopy !== null')" = "true" ] || bad 1 "the note does not state both medians (Median reach: original <n>, copy <n>)"
	[ "$(note 'n.medianOriginal === median(n.rows.map((r) => r.original[2])) && n.medianCopy === median(n.rows.map((r) => r.copy[2]))')" = "true" ] || bad 1 "the stated medians do not match the rows"
	note 'n.commits.join("\n")' >"$TMP/commits"
	[ "$(grep -c . "$TMP/commits")" -eq 30 ] || bad 1 "the note does not name 30 sampled commits ($(grep -c . "$TMP/commits"))"
	: >"$TMP/sampled"
	while IFS= read -r c; do
		[ -n "$c" ] || continue
		if ! git cat-file -e "$c^{commit}" 2>/dev/null; then
			bad 1 "sampled commit $c is not in this repository"
			continue
		fi
		git diff-tree --no-commit-id --name-only -r "$c" -- "$SRC/" >>"$TMP/sampled"
	done <"$TMP/commits"
	grep -E '\.ts$' "$TMP/sampled" | grep -vE '\.test\.ts$|/index\.ts$' | sort -u >"$TMP/modules"
	note 'n.rows.map((r) => r.module).join("\n")' | sort -u >"$TMP/listed"
	while IFS= read -r m; do
		[ -n "$m" ] || continue
		[ -f "$m" ] || continue # a module a later commit deleted can't be measured in either tree
		grep -qxF "$(basename "$m")" "$TMP/listed" || bad 1 "sampled module $(basename "$m") is not in the **Measured:** note"
	done <"$TMP/modules"
	# The sample is the one the story names, not any 30 commits: the last 30 non-merge commits touching the domain
	# source on origin/stage as it was at BASE (sampleModules' own query in domain-reach.ts), each listed once.
	git log "$BASE" --no-merges -n 30 --format=%H -- "$SRC/" >"$TMP/expected-commits"
	while IFS= read -r c; do
		[ -n "$c" ] || continue
		grep -q "^$c" "$TMP/expected-commits" || bad 1 "sampled commit $c is not one of the last 30 non-merge commits on $BASE touching $SRC/"
	done <"$TMP/commits"
	while IFS= read -r e; do
		listed=""
		while IFS= read -r c; do
			[ -n "$c" ] && [ "${e#"$c"}" != "$e" ] && listed=1
		done <"$TMP/commits"
		[ -n "$listed" ] || bad 1 "commit ${e:0:12}, one of the last 30 non-merge commits on $BASE touching $SRC/, is not in the note's sample"
	done <"$TMP/expected-commits"
fi

# --- Check 2: AC 2: the decision ---
if [ "$(note 'n.found && n.medianOriginal !== null && n.medianCopy !== null')" != "true" ]; then
	bad 2 "no measured medians to decide on"
elif [ "$(note 'n.medianCopy <= n.medianOriginal / 2')" != "true" ]; then
	decision="$(grep -E '^\*\*Decision:\*\*' "$TMP/story.md" | grep -i 'convert')"
	grep -qE '["“_*].+["”_*]' <<<"$decision" ||
		bad 2 "the copy's median ($(note 'n.medianCopy')) is above half the original's ($(note 'n.medianOriginal')) and no **Decision:** line quotes the owner choosing to convert"
fi

# --- Check 3: AC 3: subpath exports ---
# Each non-test module must resolve, through the exports map (an exact "./<m>" key or a "./*" pattern), to its own
# source for both the types and import conditions.
ls "$SRC" | grep -E '\.tsx?$' | grep -vE '\.test\.tsx?$|^index\.ts$' | sed -E 's/\.tsx?$//' >"$TMP/all-modules"
node -e '
	const fs = require("fs");
	const pkg = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
	const mods = fs.readFileSync(process.argv[2], "utf8").split("\n").filter(Boolean);
	const exp = pkg.exports ?? {};
	const resolve = (key) => {
		if (exp[key]) return exp[key];
		for (const [k, v] of Object.entries(exp)) {
			if (!k.includes("*")) continue;
			const [pre, post] = k.split("*");
			if (key.startsWith(pre) && key.endsWith(post) && key.length >= pre.length + post.length) {
				const star = key.slice(pre.length, key.length - post.length);
				return JSON.parse(JSON.stringify(v).split("*").join(star));
			}
		}
		return null;
	};
	const bad = mods.filter((m) => {
		const t = resolve("./" + m);
		const src = fs.existsSync(`packages/domain/src/${m}.ts`) ? `./src/${m}.ts` : `./src/${m}.tsx`;
		return !t || t.types !== src || t.import !== src;
	});
	if (bad.length) { console.log(bad.join(" ")); process.exit(1); }
' "$PKG" "$TMP/all-modules" >"$TMP/unexported" || bad 3 "$PKG does not export as @bt/domain/<module> (types and import at its source): $(head -c 400 "$TMP/unexported")"
if [ -f "$SRC/index.ts" ]; then
	bodies="$(git log --first-parent --no-merges --format=%B "$BASE..HEAD")"
	grep -q 'keeps packages/domain/src/index.ts' <<<"$bodies" ||
		bad 3 "$SRC/index.ts is still there and no S228 commit body says why it is kept (keeps packages/domain/src/index.ts …)"
	awk 'NR==1 && !/^\/\*\*/{exit} {print} /\*\//{exit}' "$SRC/index.ts" >"$TMP/barrel-header"
	grep -q 'baseball-theater-savant' "$TMP/barrel-header" ||
		bad 3 "$SRC/index.ts is kept but its header comment does not name the consumer that needs it (baseball-theater-savant)"
fi

# --- Check 4: AC 4: every consumer imports what it uses ---
# Any keyword or call naming the bare package or the kept barrel counts: an import, a dynamic import, a require, and
# Vitest's vi.mock / vi.doMock / vi.importActual / vi.importMock, each of which loads the module it names.
git grep -nE '(from|import[A-Za-z]*|require|[mM]ock)[[:space:]]*\(?[[:space:]]*["'"'"']@bt/domain(/index)?["'"'"']' -- '*.ts' '*.tsx' '*.js' '*.mjs' ':!packages/domain/' >"$TMP/bare" 2>/dev/null
[ -s "$TMP/bare" ] && bad 4 "bare @bt/domain (or @bt/domain/index) imports outside the package: $(head -5 "$TMP/bare" | tr '\n' ' ')"
printf '// S228 AC 4 grader fixture: a bare domain import and a barrel import the lint rule must report; removed on exit.\nimport { PERSON_ID_MAX } from "@bt/domain";\nimport { PERSON_ID_MAX as viaBarrel } from "@bt/domain/index";\n\nexport const fixture = [PERSON_ID_MAX, viaBarrel];\n' >"$FIXTURE"
pnpm exec eslint --no-warn-ignored "$FIXTURE" >"$TMP/eslint.log" 2>&1
grep -qE '^[[:space:]]+2:[0-9]+[[:space:]].*no-restricted-imports' "$TMP/eslint.log" || bad 4 "ESLint does not report no-restricted-imports on a bare @bt/domain import ($(tail -2 "$TMP/eslint.log" | tr '\n' ' '))"
grep -qE '^[[:space:]]+3:[0-9]+[[:space:]].*no-restricted-imports' "$TMP/eslint.log" || bad 4 "ESLint does not report no-restricted-imports on an @bt/domain/index import ($(tail -2 "$TMP/eslint.log" | tr '\n' ' '))"
rm -f "$FIXTURE"
# A test that reads a domain module from disk is in Vitest's graph only through a run-time import of it (a type import
# is erased), so without one a change to that module never selects it (pre-PR review R2).
CLASSIFICATION=functions/src/services/data-classification.test.ts
node -e '
	const text = require("fs").readFileSync(process.argv[1], "utf8");
	process.exit(/^import (?!type\b)[^;]*?\bfrom "@bt\/domain\/types";/m.test(text) ? 0 : 1);
' "$CLASSIFICATION" || bad 4 "$CLASSIFICATION reads packages/domain/src/types.ts from disk but imports no value from @bt/domain/types"

# --- Check 5: AC 5: the barrel stops being a hot file ---
hot="$(grep -E '^export const HOT_FILES' "$VAULT/claims.ts")"
grep -q 'packages/domain/src/index.ts' <<<"$hot" && bad 5 "HOT_FILES still names packages/domain/src/index.ts"
grep -E '^2\. \*\*Coarse fence filter\.\*\*' "$RUN_SKILL" >"$TMP/step32"
[ -s "$TMP/step32" ] || bad 5 "run-backlog's step 3.2 (Coarse fence filter) not found"
grep -q 'packages/domain/src/index.ts' "$TMP/step32" && bad 5 "run-backlog's step 3.2 still names packages/domain/src/index.ts"
grep -q 'S228' "$TMP/step32" || bad 5 "run-backlog's step 3.2 does not say what replaced the domain barrel (S228)"
if (cd "$VAULT" && pnpm exec vitest run claims.test.ts -t "S228 AC 5" --reporter=json --outputFile="$TMP/claims.json" >"$TMP/claims.log" 2>&1); then
	node -e '
		const r = require(process.argv[1]);
		const hit = r.testResults.flatMap((t) => t.assertionResults).filter((a) => a.fullName.includes("S228 AC 5"));
		process.exit(hit.length > 0 && hit.every((a) => a.status === "passed") ? 0 : 1);
	' "$TMP/claims.json" || bad 5 "no passing 'S228 AC 5' test in claims.test.ts"
else
	bad 5 "claims.test.ts's 'S228 AC 5' tests fail or are missing"
fi

# --- Check 6: AC 6: measured after ---
if [ "$(note 'n.found && n.rows.length > 0')" != "true" ]; then
	bad 6 "no **Measured:** rows"
else
	[ "$(note 'n.rows.every((r) => r.after !== null && r.after[0] + r.after[1] === r.after[2])')" = "true" ] || bad 6 "a module has no after counts (or they do not sum)"
	[ "$(note 'n.rows.every((r) => r.after === null || r.after[2] <= r.copy[2])')" = "true" ] || bad 6 "a module's after reach is higher than the copy predicted: $(note 'n.rows.filter((r) => r.after && r.after[2] > r.copy[2]).map((r) => r.module).join(" ")')"
	[ "$(note 'n.medianAfter !== null')" = "true" ] || bad 6 "the note does not state the after median"
fi

# --- Check 7: AC 7: the convention, written down ---
awk '/^## Code style/{f=1; next} f && /^## /{exit} f' CLAUDE.md >"$TMP/style"
grep -q '@bt/domain/' "$TMP/style" && grep -qi 'subpath' "$TMP/style" || bad 7 "CLAUDE.md's Code style section does not say to import domain by subpath (@bt/domain/<module>)"
grep -qiE 'only the tests that import' "$TMP/style" || bad 7 "CLAUDE.md's Code style section does not say why (a change reaches only the tests that import what changed)"

# --- Check 8: AC 8: comments are true ---
grep -q 'no-restricted-imports' eslint.config.js || bad 8 "eslint.config.js has no no-restricted-imports rule"
message="$(grep -A20 'no-restricted-imports' eslint.config.js | grep -E 'message' | grep -i 'subpath')"
grep -qiE 'tests? that' <<<"$message" ||
	bad 8 "the no-restricted-imports message does not say to import the module's subpath and why (the tests that import it)"
if [ -f "$REACH" ]; then
	awk 'NR==1 && !/^\/\*\*/{exit} {print} /\*\//{exit}' "$REACH" >"$TMP/header"
	grep -qi 'rewrite' "$TMP/header" || bad 8 "$REACH's header does not say what it rewrites"
	grep -qiE 'only (in)?to the (temporary )?copy|writes only into the (temporary )?copy' "$TMP/header" || bad 8 "$REACH's header does not say it writes only into the copy"
fi

# --- Check 9: AC 9: inside the fence ---
while IFS= read -r f; do
	[ -n "$f" ] || continue
	case "$f" in
		packages/domain/* | packages/ports/src/* | functions/src/* | web/src/* | e2e/select-specs.test.ts | scripts/backlog-vault/* | eslint.config.js | CLAUDE.md | .claude/skills/run-backlog/SKILL.md | docs/v3/backlog/* | docs/v3/audit/* | changelog.d/S228.md | scripts/verify-S228.sh) ;;
		*) bad 9 "changed outside the fence: $f" ;;
	esac
done <"$TMP/changed"
grep -qx 'scripts/verify-S228.sh' "$TMP/changed" || bad 9 "scripts/verify-S228.sh is not among S228's own changes"

# --- Check 10: AC 9: status done ---
[ "$(story_snapshot_status S228)" = "done" ] || bad 10 "S228's snapshot does not record Status done"

report "verify-S228"
exit $?
