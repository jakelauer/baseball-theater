#!/usr/bin/env bash
# Grader for story S297 — the Savant key never appears in this public repository or in the built web bundle, as a law
# checked on every commit: docs/v3/LAWS.md gains row L21; one law test, scripts/laws/savant-key.test.ts, holds the
# structural checks (only the adapter ADR-031 names imports @bt/savant, no GUID literal beside a key, salt or secret in
# source, no clip file name outside MLB's three shapes) and the key search (the key, read at run time from the private
# package's checkout or BT_SAVANT_KEY, in none of its forms in any tracked file or web/dist/), run by a task of its own
# in the law-test unit with an edge to @bt/web#build. A commit-time proof of this story (S84). Contract: frame note 00,
# "Verify-script contract" (docs/v3/backlog/frame/).
#
# The key is never written here: every key this grader uses is a stand-in it makes at run time (uuidgen), handed to the
# law's task in its environment, never on a command line; nothing it prints holds the stand-in or a piece of it.
# No network. No writes outside /tmp (a temporary worktree there, removed at exit). Does its own checking (never
# `pnpm verify`); runs the law test's tagged cases ("S297 AC <n>"), the law's own task, laws.test.ts and
# build-graph.test.ts.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: docs/v3/LAWS.md gains exactly one row, L21, right after L20 (nothing else in the file changes), saying the Savant key (a GUID, 8-4-4-4-12) never appears in a file of this repository or the built web bundle (web/dist) in any of AC 3's forms, and only functions/src/adapters/savant/savant.ts imports @bt/savant; its Source quotes the owner's answer (S297), its Enforced-by names scripts/laws/savant-key.test.ts, its Step names @bt/laws#build, its Status enforced; the row quotes no GUID or 12-hex run; laws.test.ts passes with a passing L21 test"
check 2 "AC 2: the law test's 'S297 AC 2' planted cases pass (imports from web/src/ and a second functions/src/ file, a subpath import, a package.json dependency, a made-up GUID beside const SALT = failing and passing as a test's playId, a 24-character .mp4 name failing and MLB's three shapes passing); its text holds no GUID; in a temporary worktree the law's task fails on each plant (naming the file) and passes without them"
check 3 "AC 3: the 'S297 AC 3' planted cases pass; the test reads btSavant.keyFile and BT_SAVANT_KEY and honours BT_SAVANT_REQUIRE_KEY; with no key the law's task prints exactly 'SKIPPED: Savant key search (no key in a package, no BT_SAVANT_KEY)' and passes, and fails under BT_SAVANT_REQUIRE_KEY=1; with a stand-in key it passes on the clean tree and fails naming the file and form on the stand-in planted in the tree and in web/dist/, printing no piece of it"
check 4 "AC 4: turbo.json's @bt/laws#build runs the law (scripts/laws/package.json's build script names savant-key.test.ts), its inputs cover every tracked file, it depends on @bt/web#build, it is never replayed from the cache (cache false) and no env list names BT_SAVANT_KEY (passed through only); @bt/laws#test's inputs are unchanged; the dry run holds @bt/laws#build -> @bt/web#build; build-graph.test.ts (L15, L16, L17) passes; the story's commit body has its Reuse check and names @bt/laws#build"
check 5 "AC 5: the law holds today: the law's task passes on this tree, with the private package at ADR-031's path when one is there, and (check 2) in a public checkout without it"
check 6 "AC 6: S297's Status is done: its snapshot records done"
check 7 "S297 changed no file outside its fence (scripts/laws/, turbo.json, docs/v3/LAWS.md, changelog.d/S297.md, scripts/verify-S297.sh), and under scripts/ only created files"

# The commit S297's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=5d9e0e9bfc4a511ddc0cea2bcc00077e1ab06cd8

LAWS=docs/v3/LAWS.md
LAW_TEST=scripts/laws/savant-key.test.ts
LAW_PKG=scripts/laws/package.json
TASK="@bt/laws#build"
SKIPPED_LINE="SKIPPED: Savant key search (no key in a package, no BT_SAVANT_KEY)"

TMP="$(mktemp -d /tmp/verify-S297.XXXXXX)"
WT="$TMP/wt"
cleanup() {
	if [ -d "$WT" ]; then git worktree remove --force "$WT" >/dev/null 2>&1; fi
	git worktree prune >/dev/null 2>&1
	rm -rf "$TMP"
}
trap cleanup EXIT

story_own_changed_files S297 "$BASE" . >"$TMP/changed"

# run_tagged <check> <tag> <min tests> — runs the law test from scripts/laws/ filtered to the tests carrying <tag>,
# and wants at least <min> of them passing and none failing.
run_tagged() {
	local id="$1" tag="$2" min="$3" total
	if [ ! -f "$LAW_TEST" ]; then
		bad "$id" "$LAW_TEST is missing"
		return
	fi
	if ! (cd scripts/laws && pnpm exec vitest run savant-key.test.ts -t "$tag" --reporter=json --outputFile="$TMP/r$id.json" >"$TMP/r$id.log" 2>&1); then
		bad "$id" "'$tag' failed:"; tail -15 "$TMP/r$id.log" | sed 's/^/        /'
		return
	fi
	total="$(node -e 'const r = require(process.argv[1]); process.stdout.write(String(r.numFailedTests === 0 ? r.numPassedTests : -1000))' "$TMP/r$id.json")"
	[ "$total" -ge "$min" ] || bad "$id" "'$tag' ran $total passing tests (want at least $min, none failing)"
}

# leaks <file> <key> — prints "leak" when <file> holds the key, its dash-less form or any 12-character piece of either
# (case-insensitively), without printing any of them.
leaks() {
	node -e '
		const text = require("node:fs").readFileSync(process.argv[1], "utf8").toLowerCase();
		const key = process.env.S297_STANDIN.toLowerCase();
		const pieces = [key, key.replaceAll("-", "")].flatMap((k) => Array.from({ length: k.length - 11 }, (_, i) => k.slice(i, i + 12)));
		if (pieces.some((p) => text.includes(p))) console.log("leak");
	' "$1"
}

# --- Check 1: AC 1: the law is written down ---
story_own_diff S297 "$BASE" -U0 -- "$LAWS" >"$TMP/laws.diff"
TIP="$(story_tip S297)"
if [ -n "$TIP" ]; then git show "$TIP:$LAWS" >"$TMP/laws.md"; else cp "$LAWS" "$TMP/laws.md"; fi
added="$(grep -E '^\+' "$TMP/laws.diff" | grep -v '^+++')"
removed="$(grep -E '^-' "$TMP/laws.diff" | grep -v '^---')"
row="$(grep -E '^\| L21 \|' "$TMP/laws.md")"
if [ -z "$row" ]; then
	bad 1 "$LAWS has no L21 row"
else
	[ "$(grep -cE '^\| L21 \|' "$TMP/laws.md")" = "1" ] || bad 1 "$LAWS has more than one L21 row"
	# Net of a later commit rewording the row (-old +new after the first +old), exactly the one current L21 row is
	# added, and every line removed is one the story itself added earlier.
	net="$(node -e '
		const [added, removed] = [process.argv[1], process.argv[2]].map((t) => t.split("\n").filter(Boolean).map((l) => l.slice(1)));
		const left = [...added];
		for (const line of removed)
		{
			const at = left.indexOf(line);
			if (at < 0) { console.log("REMOVED " + line); continue; }
			left.splice(at, 1);
		}
		for (const line of left) console.log("ADDED " + line);
	' "$added" "$removed")"
	[ "$(grep -c '^ADDED ' <<<"$net")" = "1" ] && [ "$(grep '^ADDED ' <<<"$net")" = "ADDED $row" ] || bad 1 "the story's own diff of $LAWS adds more than the one L21 row"
	grep -q '^REMOVED ' <<<"$net" && bad 1 "the story's own diff of $LAWS removes or changes a line"
	prev="$(grep -B1 -E '^\| L21 \|' "$TMP/laws.md" | head -1)"
	grep -qE '^\| L20 \|' <<<"$prev" || bad 1 "L21 does not come right after L20"
	IFS='|' read -r _ id law source enforced step status _ <<<"$row"
	for w in Savant GUID 8-4-4-4-12 web/dist @bt/savant functions/src/adapters/savant/savant.ts base64 reversed hex .mp4; do
		grep -qF -- "$w" <<<"$law" || bad 1 "L21's law does not say '$w'"
	done
	grep -qF 'Yes, add the law (Recommended)' <<<"$source" || bad 1 "L21's Source does not quote the owner's answer"
	grep -qF 'Add a law that the Savant key never appears in the public repo or the web bundle?' <<<"$source" || bad 1 "L21's Source does not quote the owner's question"
	grep -qF '2026-12-03' <<<"$source" && grep -qF 'S297' <<<"$source" || bad 1 "L21's Source is not dated 2026-12-03 and attributed to S297"
	[ "$(grep -oE '`[^`]+`' <<<"$enforced" | head -1)" = "\`$LAW_TEST\`" ] || bad 1 "L21's Enforced-by does not name \`$LAW_TEST\` first"
	grep -qF "\`$TASK\`" <<<"$step" || bad 1 "L21's Step does not name \`$TASK\`"
	[ "$(xargs <<<"$status")" = "enforced" ] || bad 1 "L21's Status is not enforced"
	grep -qE '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[0-9a-fA-F]{12}' <<<"$row" && bad 1 "L21's row holds a GUID or a 12-character hex run"
fi
if ! (cd scripts/laws && pnpm exec vitest run laws.test.ts --reporter=json --outputFile="$TMP/laws.json" >"$TMP/laws.log" 2>&1); then
	bad 1 "scripts/laws/laws.test.ts failed:"; tail -10 "$TMP/laws.log" | sed 's/^/        /'
else
	node -e 'const r = require(process.argv[1]); const t = r.testResults.flatMap((f) => f.assertionResults); process.exit(t.some((a) => a.title.startsWith("L21:") && a.status === "passed") ? 0 : 1)' "$TMP/laws.json" || bad 1 "laws.test.ts ran no passing L21 test"
fi

# --- Check 2: AC 2: the structural checks ---
run_tagged 2 "S297 AC 2" 12
if [ -f "$LAW_TEST" ]; then
	# The planted cases AC 2 names, each present in the test's own text (its string escapes undone: lint writes "\"").
	sed -e 's/\\"/"/g' "$LAW_TEST" >"$TMP/law-text"
	for planted in '"@bt/savant/address"' 'const SALT =' 'playId' 'abcdefghijklmnopqrstuvwx' 'csvm-diamondgcp-asset_' 'csvm-diamondgcp-asset-' 'web/src/' 'randomUUID' 'require(' 'import(' 'export {' 'peerDependencies'; do
		grep -qF -- "$planted" "$TMP/law-text" || bad 2 "the law test has no planted case '$planted'"
	done
	grep -qE '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}' "$LAW_TEST" && bad 2 "the law test's text holds a GUID (its GUIDs are made at run time)"
fi
# The planted runs: a temporary worktree at HEAD carrying the story's working-tree files, node_modules linked in, the
# law's task run there on the public path (no package, no key).
# run_task <log> <key|nokey> [NAME=value…]: the law's own task in the worktree, its exit status. `key` hands it the
# stand-in as BT_SAVANT_KEY through the subshell's environment (a builtin export, so no command line ever holds it).
run_task() {
	local log="$1" key="$2"
	shift 2
	(
		unset BT_SAVANT_KEY BT_SAVANT_REQUIRE_KEY
		export BT_SAVANT_DIR="$TMP/no-package"
		[ "$key" = key ] && export BT_SAVANT_KEY="$S297_STANDIN"
		for kv in "$@"; do export "${kv?}"; done
		cd "$WT/scripts/laws" && pnpm run build >"$TMP/$log.log" 2>&1
	)
}
if [ -f "$LAW_TEST" ] && node -e 'process.exit(require(process.argv[1]).scripts?.build ? 0 : 1)' "$PWD/$LAW_PKG" && git worktree add --detach "$WT" HEAD >"$TMP/wt.log" 2>&1; then
	while IFS= read -r f; do
		[ -z "$f" ] && continue
		if [ -e "$f" ]; then mkdir -p "$WT/$(dirname "$f")" && cp "$f" "$WT/$f"; else rm -f "$WT/$f"; fi
	done <"$TMP/changed"
	ln -s "$PWD/node_modules" "$WT/node_modules"
	[ -d scripts/laws/node_modules ] && ln -s "$PWD/scripts/laws/node_modules" "$WT/scripts/laws/node_modules"
	[ -d scripts/backlog-vault/node_modules ] && ln -s "$PWD/scripts/backlog-vault/node_modules" "$WT/scripts/backlog-vault/node_modules"
	# plant <name> <path> <content>: the task must fail and name <path>; then the plant is removed.
	plant() {
		mkdir -p "$WT/$(dirname "$2")"
		printf '%s\n' "$3" >"$WT/$2"
		if run_task "$1" nokey; then
			bad 2 "the law's task passed with $2 planted ($1)"
		else
			grep -qF "$2" "$TMP/$1.log" || bad 2 "the law's task failed without naming $2 ($1): $(tail -5 "$TMP/$1.log" | tr '\n' ' ')"
		fi
		rm -f "$WT/$2"
	}
	guid="$(uuidgen | tr 'A-Z' 'a-z')"
	plant web-import web/src/planted-savant.ts 'import { readGameFeed } from "@bt/savant";'
	plant functions-import functions/src/services/planted-savant.ts 'export async function f() { return import("@bt/savant"); }'
	plant subpath-import functions/src/services/planted-address.ts 'export { videoAddress } from "@bt/savant/address";'
	plant dependency tools/planted/package.json '{ "name": "planted", "devDependencies": { "@bt/savant": "link:../x" } }'
	plant salt functions/src/services/planted-salt.ts "const SALT = \"$guid\"; export const s = SALT;"
	plant clip-name fixtures/planted-clip.json "{ \"url\": \"https://sporty-clips.mlb.com/$(printf 'q%.0s' {1..30}).mp4\" }"
	if ! run_task clean nokey; then
		bad 2 "the law's task failed in the temporary worktree without a plant: $(tail -8 "$TMP/clean.log" | tr '\n' ' ')"
	fi
else
	bad 2 "could not run the planted checks (no law test, no build script in $LAW_PKG, or no temporary worktree: $(tail -1 "$TMP/wt.log" 2>/dev/null))"
fi

# --- Check 3: AC 3: the key search ---
run_tagged 3 "S297 AC 3" 10
if [ -f "$LAW_TEST" ]; then
	for w in btSavant keyFile BT_SAVANT_KEY BT_SAVANT_REQUIRE_KEY "$SKIPPED_LINE" randomUUID; do
		grep -qF -- "$w" "$LAW_TEST" || bad 3 "the law test does not name '$w'"
	done
fi
if [ -d "$WT/scripts/laws" ] && [ -f "$WT/$LAW_TEST" ]; then
	[ -f "$TMP/clean.log" ] && { grep -qxF "$SKIPPED_LINE" <(sed -E 's/^[[:space:]]+//' "$TMP/clean.log") || bad 3 "the key-less run did not print the line '$SKIPPED_LINE'"; }
	if run_task require nokey BT_SAVANT_REQUIRE_KEY=1; then bad 3 "with BT_SAVANT_REQUIRE_KEY=1 and no key the law's task passed"; fi
	# A stand-in key, in the task's environment only.
	S297_STANDIN="$(uuidgen | tr 'A-Z' 'a-z')"
	export S297_STANDIN
	mkdir -p "$WT/web/dist/assets"
	printf '%s\n' 'console.log("a clean bundle");' >"$WT/web/dist/assets/index.js"
	run_task standin-clean key || bad 3 "with a stand-in key the law's task failed on the clean tree: $(tail -5 "$TMP/standin-clean.log" | tr '\n' ' ')"
	grep -qF "$SKIPPED_LINE" "$TMP/standin-clean.log" && bad 3 "with a stand-in key the law's task still printed the SKIPPED line"
	# The stand-in reversed, in a docs file; its base64 at the second alignment, in the bundle.
	node -e 'process.stdout.write([...process.env.S297_STANDIN].reverse().join(""))' >"$WT/docs/planted-reversed.txt"
	node -e 'process.stdout.write("x=\"" + Buffer.concat([Buffer.from("z"), Buffer.from(process.env.S297_STANDIN)]).toString("base64") + "\"")' >"$WT/web/dist/assets/planted.js"
	if run_task standin-planted key; then
		bad 3 "with the stand-in planted (reversed in docs/, base64 in web/dist/) the law's task passed"
	else
		grep -qF "docs/planted-reversed.txt" "$TMP/standin-planted.log" || bad 3 "the failure does not name docs/planted-reversed.txt"
		grep -qF "web/dist/assets/planted.js" "$TMP/standin-planted.log" || bad 3 "the failure does not name web/dist/assets/planted.js"
		grep -qiF "reversed" "$TMP/standin-planted.log" && grep -qiF "base64" "$TMP/standin-planted.log" || bad 3 "the failure does not name the forms (reversed, base64)"
	fi
	for log in standin-clean standin-planted; do
		[ -f "$TMP/$log.log" ] && [ -n "$(leaks "$TMP/$log.log")" ] && bad 3 "the law's task printed the stand-in key or a piece of it ($log)"
	done
	rm -f "$WT/docs/planted-reversed.txt" "$WT/web/dist/assets/planted.js"
	unset S297_STANDIN
else
	bad 3 "could not run the key search checks (no temporary worktree or no law test)"
fi

# --- Check 4: AC 4: wired into pnpm verify ---
node --input-type=module -e '
	import { readFileSync } from "node:fs";
	import { execFileSync } from "node:child_process";
	import { readTurbo, inputCovers } from "./scripts/backlog-vault/verify-plan.ts";
	const [task, base] = process.argv.slice(1);
	const turbo = readTurbo(".");
	const t = turbo.tasks[task];
	const out = [];
	if (!t) { console.log(`turbo.json has no ${task} task`); process.exit(0); }
	if (!(t.dependsOn ?? []).includes("@bt/web#build")) out.push(`${task} does not depend on @bt/web#build`);
	if (t.cache !== false) out.push(`${task} may be replayed from the cache (cache is not false)`);
	const envLists = [turbo.globalEnv ?? [], ...Object.values(turbo.tasks).map((x) => x.env ?? [])].flat();
	if (envLists.some((e) => /BT_SAVANT_KEY/.test(e))) out.push("an env list names BT_SAVANT_KEY, so its value would enter a hash");
	for (const v of ["BT_SAVANT_KEY", "BT_SAVANT_DIR", "BT_SAVANT_REQUIRE_KEY"]) if (!(t.passThroughEnv ?? []).includes(v)) out.push(`${task} does not pass ${v} through`);
	const files = execFileSync("git", ["ls-files", "-co", "--exclude-standard", "-z"], { encoding: "utf8", maxBuffer: 1 << 28 }).split("\0").filter(Boolean);
	const inputs = (t.inputs ?? []).filter((i) => i.startsWith("$TURBO_ROOT$/"));
	const missed = files.filter((f) => !f.startsWith("scripts/laws/") && !inputs.some((i) => inputCovers(i, f)));
	if (missed.length) out.push(`${task}'"'"'s inputs miss ${missed.length} tracked file(s), e.g. ${missed[0]}`);
	if (!(t.inputs ?? []).includes("$TURBO_DEFAULT$")) out.push(`${task} does not name $TURBO_DEFAULT$`);
	const strip = (text) => JSON.parse(text.split("\n").filter((l) => !/^\s*\/\//.test(l)).join("\n"));
	const old = strip(execFileSync("git", ["show", `${base}:turbo.json`], { encoding: "utf8" })).tasks["@bt/laws#test"].inputs;
	if (JSON.stringify(old) !== JSON.stringify(turbo.tasks["@bt/laws#test"]?.inputs)) out.push("@bt/laws#test'"'"'s inputs changed (the key search must not widen them)");
	const script = JSON.parse(readFileSync("scripts/laws/package.json", "utf8")).scripts?.build ?? "";
	if (!script.includes("savant-key.test.ts")) out.push("scripts/laws/package.json'"'"'s build script does not run savant-key.test.ts");
	for (const o of out) console.log(o);
' "$TASK" "$BASE" >"$TMP/turbo.out" 2>&1 || echo "the turbo.json check could not run: $(tail -3 "$TMP/turbo.out" | tr '\n' ' ')" >>"$TMP/turbo.out"
while IFS= read -r line; do [ -n "$line" ] && bad 4 "$line"; done <"$TMP/turbo.out"
node --input-type=module -e '
	import { dryRun } from "./scripts/backlog-vault/build-graph.ts";
	const t = dryRun(".").find((x) => x.taskId === process.argv[1]);
	if (!t) console.log(`the dry run of the graph pnpm verify runs has no ${process.argv[1]}`);
	else if (!t.dependencies.includes("@bt/web#build")) console.log(`the dry run has no edge ${process.argv[1]} -> @bt/web#build`);
' "$TASK" >"$TMP/dry.out" 2>&1 || echo "the dry run failed: $(tail -3 "$TMP/dry.out" | tr '\n' ' ')" >>"$TMP/dry.out"
while IFS= read -r line; do [ -n "$line" ] && bad 4 "$line"; done <"$TMP/dry.out"
if ! (cd scripts/laws && pnpm exec vitest run build-graph.test.ts --reporter=dot >"$TMP/graph.log" 2>&1); then
	bad 4 "scripts/laws/build-graph.test.ts (L15, L16, L17) failed:"; tail -12 "$TMP/graph.log" | sed 's/^/        /'
fi
if [ -n "$TIP" ]; then
	body="$(git log --format=%B "$BASE..$TIP" --first-parent -- . | cat)"
	grep -qF "Reuse check:" <<<"$body" || bad 4 "the story's commit body has no 'Reuse check:' paragraph"
	grep -qF "$TASK" <<<"$body" || bad 4 "the story's commit body does not say the key search runs as $TASK"
else
	bad 4 "S297 has no commit yet (its body must say which task runs the key search and why)"
fi

# --- Check 5: AC 5: it holds today ---
# Through Turborepo, so the edge to @bt/web#build builds (or replays) web/dist/ first and the pass-through reaches the
# test: with the private package at ADR-031's path when there is one, and BT_SAVANT_KEY when the caller set it.
if [ -f "$LAW_TEST" ]; then
	pnpm exec turbo run build --filter=@bt/laws --output-logs=full >"$TMP/today.log" 2>&1 || {
		bad 5 "the law's task failed on this tree:"; grep -E 'FAIL|✗|×|AssertionError|Error' "$TMP/today.log" | head -8 | sed 's/^/        /'
	}
else
	bad 5 "$LAW_TEST is missing"
fi

# --- Check 6: AC 6: Status done ---
[ "$(story_snapshot_status S297)" = "done" ] || bad 6 "S297's snapshot does not record Status done"

# --- Check 7: fence ---
fence='^(scripts/laws/|turbo\.json$|docs/v3/LAWS\.md$|changelog\.d/S297\.md$|scripts/verify-S297\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 7 "outside the fence: $f"
done <"$TMP/changed"
# Under scripts/ only created files: each must be new in the story's own diff, or untracked.
while IFS= read -r f; do
	[ -z "$f" ] && continue
	created="$(story_own_diff S297 "$BASE" --name-status --diff-filter=A -- "$f")"
	[ -n "$created" ] || [ -n "$(git ls-files --others --exclude-standard -- "$f")" ] || bad 7 "S297 changed a file under scripts/ it did not create: $f"
done < <(grep -E '^(scripts|test)/' "$TMP/changed")

report "verify-S297"
exit $?
