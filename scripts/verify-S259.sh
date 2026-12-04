#!/usr/bin/env bash
# Grader for story S259 — a former Patreon backer links Patreon once, BT reads the level they had and thanks them with
# membership (standings-search-settings A11 and A12): the lookup and the old tier (AC 1), the one-time link (AC 2), what
# BT keeps (AC 3), the benefit and its one end-day predicate (AC 4), the owner's answers (AC 4a), the Settings block
# (AC 5), no ongoing link (AC 6), the ADR-019 amendment (AC 6a), the captures (AC 7), the routes in the spec (AC 8),
# Status (AC 9) and the fence. A commit-time proof of this story (S84). Contract: frame note 00, "Verify-script
# contract". No network. No writes outside /tmp. Does its own checking (never `pnpm verify`); runs only the
# story-scoped Vitest tests tagged "S259 AC <n>".
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an early-exiting
# grep -q gives the writer SIGPIPE, so a present match could report as missing.
# Names the reuse check fixed (the ACs allow "or the name the reuse check prefers"): the domain module
# packages/domain/src/patreon-thanks.ts (patreonBackingOutcome, patreonTierShown, patreonThanksMonths,
# patreonThanksEndsOn, patreonThanksRunsAt), the money formatter web/src/format/money.ts (formatDollars) and the
# Account section's shared links web/src/pages/settings/accountLinks.tsx.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: packages/domain/src/patreon-thanks.ts exports patreonBackingOutcome and patreonTierShown, which the link service calls beside the snapshot's take; Patreon's user reads (/identity, /members/{id}) live only in functions/src/adapters/patreon/; no added non-test line asks for the identity.memberships scope; the 429 header fallback calls retryAfterMs; the snapshot job skips a claimed Patreon user id; tests 'S259 AC 1' pass"
check 2 "AC 2: PATREON_STATE_TTL_MS is defined once; the story's own added lines in the Postgres schema and migrations name no access_token or refresh_token; its added WorkerEnv and wrangler.jsonc names are only PATREON_CLIENT_ID, PATREON_CLIENT_SECRET, PATREON_REDIRECT_URI, PATREON_CREATOR_TOKEN and PATREON_CLAIM_KEY, none set as a var; packages/ports declares PatreonBackingLookup with an HTTP adapter and a fixture double; tests 'S259 AC 2' pass (functions and web)"
check 3 "AC 3: packages/ports declares PatreonClaimRepository, with Postgres and in-memory classes; S259 adds one migration, which makes users.patreon_user_id unique; the manifest labels the claim stores personal; ADR-028's inventory no longer keeps an encrypted refresh token or says BT revokes Patreon access, and its What can only age out bullet keeps the owner's words without 'revokes its access'; tests 'S259 AC 3' pass (with the repository contract)"
check 4 "AC 4: patreon-thanks.ts exports patreonThanksMonths, patreonThanksEndsOn and patreonThanksRunsAt; no added non-test line outside packages/domain/ compares a moment with endsOn or ends_on (the pattern's own self-test passes); ADR-028 names the claim's keyed hash and its decision quotes 'Yes, kept for good (Recommended)' with a date; tests 'S259 AC 4' pass"
check 5 "AC 4a: S259's text carries **Owner answer (a)** to **(d)**, each quoting the owner ('Nearest' and 'At least 1, halves up', 'Draw an \"Ended\" state (Recommended)', 'Site's format (Recommended)', 'After S259 (Recommended)')"
check 6 "AC 5: web/src/format/money.ts exports formatDollars, defined once; accountLinks.tsx exports ActionLink and SupportEmailLink, which AccountData.tsx imports rather than defines; SettingsPage renders the Patreon block before <AccountData>; the block does not use ErrorLines; S259's web tests set America/Los_Angeles; tests 'S259 AC 5' pass"
check 7 "AC 6: the story's own added lines in ApiRoutes name no webhook, and its added lines in worker.ts and the snapshot job name no Patreon user lookup"
check 8 "AC 6a: ADR-019 carries a proposed amendment dated and citing S259 and the owner's *\"Not yet\"*, and S259's text carries an **Owner answer (6a)** line naming the question and quoting the owner"
check 9 "AC 7: e2e/design/S259.spec.ts asserts each state before capturing, and docs/v3/design-checks/S259/ holds the 14 captures of A11's and A12's frames, mobile at 390px and desktop at 1200px"
check 10 "AC 8: ApiRoutes declares the link's start, return and read routes; the spec has them with endsOn as format date; the committed spec is current, web/src/api/generated/ equals a fresh codegen, pnpm api:breaking exits 0; tests 'S259 AC 8' pass (no-store, the server decides Found or Ended at a fixed clock)"
check 11 "AC 9: S259's snapshot records Status done (story_snapshot_status)"
check 12 "S259 changed no file outside its fence (packages/domain/, packages/ports/, functions/src/, functions/vitest.config.ts, wrangler.jsonc, openapi/, web/src/, web/vitest.config.ts, e2e/design/, docs/v3/design-checks/S259/, docs/v3/ARCHITECTURE.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/S259.md, plus creating scripts/verify-S259.sh) and nothing else under scripts/ or test/"

# The commit S259's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=5d9e0e9bfc4a511ddc0cea2bcc00077e1ab06cd8

TMP="$(mktemp -d /tmp/verify-S259.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
MIG=functions/src/adapters/postgres/migrations
SCHEMA=functions/src/adapters/postgres/schema.ts
DOMAIN_FILE=packages/domain/src/patreon-thanks.ts
PORT_FILE=packages/ports/src/patreon.ts
REPOS=functions/src/adapters/postgres/repos.ts
MEM=functions/src/adapters/memory/repos.ts
SVC=functions/src/services/patreon-link.ts
JOB=functions/src/services/patreon-snapshot.ts
PATREON_DIR=functions/src/adapters/patreon
MEMBERS_ADAPTER=$PATREON_DIR/campaign-members.ts
ROUTES=packages/domain/src/api-routes.ts
SPEC=openapi/bt-api.v1.json
GEN=web/src/api/generated/bt-api.v1.ts
MONEY=web/src/format/money.ts
LINKS=web/src/pages/settings/accountLinks.tsx
ACCOUNT=web/src/pages/settings/AccountData.tsx
SETTINGS=web/src/pages/SettingsPage.tsx
ARCH=docs/v3/ARCHITECTURE.md

node scripts/backlog-vault/text-records.ts newest S259 >"$TMP/story.md" 2>"$TMP/story.err" || true

# Each unit's S259 tests run once (every test file under <unit>/src naming "S259 AC", no workerd files, plus the
# repository contract's runners, whose cases live in repository-contract.ts); run_tagged then reads that run's results.
run_unit() {
	local dir="$1" files out
	shift
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && { grep -rlF --include='*.test.ts' --include='*.test.tsx' -- "S259 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$'; printf '%s\n' "$@"; } | sort -u | grep -v '^$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S259 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S259 test"
		return
	fi
	node -e '
		const r = require(process.argv[1]);
		const tag = process.argv[2];
		const tests = r.testResults.flatMap((f) => f.assertionResults).filter((t) => (t.ancestorTitles.join(" ") + " " + t.title).includes(tag));
		const failed = tests.filter((t) => t.status !== "passed");
		if (tests.length === 0) { console.log("no test names \"" + tag + "\""); process.exit(1); }
		if (failed.length) { console.log(failed.map((t) => t.title + ": " + t.status).join("; ")); process.exit(1); }
	' "$out.json" "$tag" >"$TMP/tag.log" 2>&1 || bad "$id" "$dir '$tag': $(cat "$TMP/tag.log")"
}

run_unit packages/domain &
run_unit functions src/adapters/memory/repos.contract.test.ts src/adapters/postgres/repos.contract.test.ts &
run_unit web &
wait

# defs <name> — the non-test definitions of <name> under packages/, functions/src/ and web/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src web/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

# The story's own added lines in a path (captured first, then tested).
added() { story_own_diff S259 "$BASE" -- "$@" 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ '; }
# The story's own added lines, each prefixed with its file, in the given paths.
added_by_file() {
	story_own_diff S259 "$BASE" -- "$@" 2>/dev/null | awk '/^\+\+\+ b\// {file=substr($0,7); next} /^\+[^+]/ {print file "\t" substr($0,2)}'
}

# The story's new migration(s) and their SQL.
new_migs="$(story_own_diff S259 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql)"
new_migs="$(sort -u <<<"$new_migs" | grep -v '^$')"
# shellcheck disable=SC2086
m="$([ -n "$new_migs" ] && cat $new_migs 2>/dev/null </dev/null)"

# --- Check 1: AC 1: what Patreon shows, and the old tier from S298's snapshot ---
for f in patreonBackingOutcome patreonTierShown; do
	grep -qE "export function $f\(" "$DOMAIN_FILE" 2>/dev/null || bad 1 "$DOMAIN_FILE does not export $f"
	grep -qE "\b$f\(" "$SVC" 2>/dev/null || bad 1 "the link service ($SVC) does not call $f"
done
grep -qE '\.take\(' "$SVC" 2>/dev/null || bad 1 "the link service ($SVC) does not take the member's snapshot row"
# Patreon's user reads go through the adapter's directory, not a second client elsewhere.
readers="$(grep -rlE 'oauth2/v2/identity|oauth2/v2/members/|/api/oauth2/token' functions/src packages web/src --include='*.ts' --include='*.tsx' 2>/dev/null | grep -vE '\.test\.tsx?$|/node_modules/|/dist/')"
[ -n "$(grep -E "^$PATREON_DIR/" <<<"$readers")" ] || bad 1 "nothing in $PATREON_DIR/ reads Patreon's /identity or /members/{id}"
outside="$(grep -vE "^$PATREON_DIR/" <<<"$readers" | grep -v '^$')"
[ -n "$outside" ] && bad 1 "Patreon's user endpoints are read outside $PATREON_DIR/: $(tr '\n' ' ' <<<"$outside")"
# A comment may name the scope (to say why it is not asked for); code may not.
scope_lines="$(added_by_file functions/src packages web/src | grep -vE '^[^	]*\.test\.tsx?	' | grep -vE '	[[:space:]]*(//|/?\*)' | grep -F 'identity.memberships')"
[ -n "$scope_lines" ] && bad 1 "an added non-test line asks for the identity.memberships scope: $(cut -f1 <<<"$scope_lines" | sort -u | tr '\n' ' ')"
rf="$(awk '/function retryAfterSeconds\(/,/^\}/' "$MEMBERS_ADAPTER" 2>/dev/null)"
grep -qE '\bretryAfterMs\(' <<<"$rf" || bad 1 "retryAfterSeconds in $MEMBERS_ADAPTER does not read the Retry-After header through retryAfterMs"
grep -qiE 'claim' <<<"$(added "$JOB")" || bad 1 "the snapshot job ($JOB) gains no skip of a claimed Patreon user id"
run_tagged 1 packages/domain "S259 AC 1"
run_tagged 1 functions "S259 AC 1"

# --- Check 2: AC 2: link once, read once, keep no access ---
d="$(defs PATREON_STATE_TTL_MS)"
[ "$(grep -c . <<<"$d")" = "1" ] || bad 2 "PATREON_STATE_TTL_MS has $(grep -c . <<<"$d") definitions (want 1)"
tok="$( (added "$SCHEMA"; added "$MIG") | grep -iE 'access_token|refresh_token')"
[ -n "$tok" ] && bad 2 "the story's own schema or migration lines name a user token: $(head -2 <<<"$tok" | tr '\n' ' ')"
ALLOWED='PATREON_CLIENT_ID|PATREON_CLIENT_SECRET|PATREON_REDIRECT_URI|PATREON_CREATOR_TOKEN|PATREON_CLAIM_KEY'
env_added="$(added functions/src/worker-app.ts | grep -oE '^\+[[:space:]]+[A-Z][A-Z0-9_]+\??:' | sed -E 's/^\+[[:space:]]+//; s/\??:$//' | sort -u)"
extra="$(grep -vxE "$ALLOWED" <<<"$env_added" | grep -v '^$')"
[ -n "$extra" ] && bad 2 "WorkerEnv's added names go beyond the OAuth client, creator token and claim key: $(tr '\n' ' ' <<<"$extra")"
wr_added="$(added wrangler.jsonc | grep -oE '\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b' | sort -u)"
extra="$(grep -vxE "$ALLOWED" <<<"$wr_added" | grep -v '^$')"
[ -n "$extra" ] && bad 2 "wrangler.jsonc's added lines name other settings: $(tr '\n' ' ' <<<"$extra")"
grep -qE '"PATREON_(CLIENT_SECRET|CREATOR_TOKEN|CLAIM_KEY)"[[:space:]]*:' <<<"$(added wrangler.jsonc)" && bad 2 "wrangler.jsonc sets a Patreon secret as a var"
grep -qE 'export interface PatreonBackingLookup\b' "$PORT_FILE" 2>/dev/null || bad 2 "$PORT_FILE declares no PatreonBackingLookup"
grep -rqE 'class HttpPatreonBackingLookup implements PatreonBackingLookup' "$PATREON_DIR" 2>/dev/null || bad 2 "no HttpPatreonBackingLookup in $PATREON_DIR/"
grep -rqE 'class FixturePatreonBackingLookup implements PatreonBackingLookup' "$PATREON_DIR" 2>/dev/null || bad 2 "no FixturePatreonBackingLookup in $PATREON_DIR/"
run_tagged 2 functions "S259 AC 2"
run_tagged 2 web "S259 AC 2"

# --- Check 3: AC 3: what BT keeps, and only that ---
grep -qE 'export interface PatreonClaimRepository\b' packages/ports/src/*.ts 2>/dev/null || bad 3 "packages/ports declares no PatreonClaimRepository"
grep -qE 'class InMemoryPatreonClaimRepository implements PatreonClaimRepository' "$MEM" || bad 3 "no InMemoryPatreonClaimRepository in $MEM"
grep -qE 'class PostgresPatreonClaimRepository implements PatreonClaimRepository' "$REPOS" || bad 3 "no PostgresPatreonClaimRepository in $REPOS"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 3 "S259 adds $(grep -c . <<<"$new_migs") migrations (want one): $(tr '\n' ' ' <<<"$new_migs")"
grep -qiE 'UNIQUE[^;]*"?patreon_user_id"?|CREATE UNIQUE INDEX[^;]*ON "?users"?[^;]*patreon_user_id' <<<"$m" || bad 3 "the migration does not make users.patreon_user_id unique"
CLS=functions/src/services/data-classification.ts
for k in InMemoryPatreonClaimRepository PostgresPatreonClaimRepository; do
	l="$(awk -v k="$k" '$0 ~ "^[[:space:]]*" k ": [{]" {f=1} f && /kind:/ {print} f && /^[[:space:]]*\},?$/ {exit}' "$CLS")"
	grep -qF 'kind: "personal"' <<<"$l" || bad 3 "$CLS does not label $k personal"
done
adr28="$(awk '/^### ADR-028 /{f=1; print; next} /^### ADR-/{f=0} f' "$ARCH")"
grep -qF '| BT database: Patreon link (later) | encrypted refresh token' <<<"$adr28" && bad 3 "ADR-028's inventory still keeps an encrypted Patreon refresh token"
grep -qE '^\| Patreon \|.*revokes access' <<<"$adr28" && bad 3 "ADR-028's Patreon row still says BT revokes access"
ageout="$(grep -F '**What can only age out**' <<<"$adr28")"
grep -qF 'revokes its access' <<<"$ageout" && bad 3 "What can only age out still says BT revokes its Patreon access"
grep -qF '*"If that'"'"'s legal, then yes"*' <<<"$ageout" || bad 3 "What can only age out lost the owner's quoted words"
run_tagged 3 functions "S259 AC 3"

# --- Check 4: AC 4: the benefit, and one end-day predicate ---
for f in patreonThanksMonths patreonThanksEndsOn patreonThanksRunsAt; do
	grep -qE "export function $f\(" "$DOMAIN_FILE" 2>/dev/null || bad 4 "$DOMAIN_FILE does not export $f"
done
# A comparison with the end day as one side of <, >, <= or >= (any case; a SQL `ends_on > now()` too). An arrow's `>`
# (`=>`, `->`) is no comparison, and a type argument (`Promise<{ endsOn: string }>`, `Pick<Row, "endsOn">`) is none.
CMP='(^|[^=-])(<=|>=|<|>)[[:space:]]*([A-Za-z_]+\.)*(endsOn|ends_on)\b|\b(endsOn|ends_on)[[:space:]]*(<=|>=|<|>)'
selftest_ok=1
for s in 'if (now >= row.endsOn) {' 'WHERE ends_on > now()' 'return at < claim.endsOn;' 'endsOn <= today' 'now() < ends_on' 'ENDS_ON>NOW()'; do
	grep -qiE "$CMP" <<<"$s" || { selftest_ok=0; bad 4 "the comparison pattern misses '$s'"; }
done
for s in 'Promise<{ endsOn: string }>' '(endsOn) => endsOn' 'Pick<Row, "endsOn">' 'const endsOn = patreonThanksEndsOn(at, months);' '<Found endsOn={claim.endsOn} />' 'Array<PatreonEndsOn>'; do
	grep -qiE "$CMP" <<<"$s" && { selftest_ok=0; bad 4 "the comparison pattern wrongly matches '$s'"; }
done
if [ "$selftest_ok" = 1 ]; then
	cmp_lines="$(added_by_file . | grep -vE '^packages/domain/' | grep -vE '^[^	]*\.test\.tsx?	|^scripts/verify-S259\.sh	' | cut -f2- | grep -iE "$CMP")"
	[ -n "$cmp_lines" ] && bad 4 "added lines outside packages/domain/ compare a moment with the end day: $(head -3 <<<"$cmp_lines" | sed -E 's/^[[:space:]]+//' | tr '\n' ' ')"
fi
decision28="$(awk '/^\*\*Decision:\*\*/{f=1} /^\*\*Inventory\*\*/{f=0} f' <<<"$adr28")"
grep -qE '2026-12-0[0-9].*\*"Yes, kept for good \(Recommended\)"\*' <<<"$decision28" || bad 4 "ADR-028's decision has no dated line quoting the owner's *\"Yes, kept for good (Recommended)\"*"
grep -qiE '^\|[^|]*Patreon claim[^|]*\|.*(keyed hash|HMAC)' <<<"$adr28" || bad 4 "ADR-028's inventory has no Patreon claim row naming its keyed hash"
run_tagged 4 packages/domain "S259 AC 4"
run_tagged 4 functions "S259 AC 4"

# --- Check 5: AC 4a: the owner's answers ---
answer() { grep -E "\*\*Owner answer \($1\)" "$TMP/story.md"; }
while IFS='|' read -r p phrase; do
	l="$(answer "$p")"
	if [ -z "$l" ]; then
		bad 5 "no '**Owner answer ($p)' line in S259's text"
		continue
	fi
	grep -qiF 'asked' <<<"$l" || bad 5 "the ($p) answer does not name the question it answers"
	grep -qF -- "$phrase" <<<"$l" || bad 5 "the ($p) answer does not quote the owner's '$phrase'"
done <<'EOF'
a|*"Nearest"*
a|At least 1, halves up
b|Draw an "Ended" state (Recommended)
c|Site's format (Recommended)
d|*"After S259 (Recommended)"*
EOF

# --- Check 6: AC 5: shown as drawn ---
fd="$(defs formatDollars)"
[ "$(grep -c . <<<"$fd")" = "1" ] && grep -qE "^$MONEY:" <<<"$fd" || bad 6 "formatDollars is not defined once, in $MONEY ($(grep -c . <<<"$fd") definitions)"
for c in ActionLink SupportEmailLink; do
	grep -qE "export function $c\b" "$LINKS" 2>/dev/null || bad 6 "$LINKS does not export $c"
	grep -qE "^(export )?function $c\b" "$ACCOUNT" && bad 6 "$ACCOUNT still defines its own $c"
done
grep -qE 'from "\./accountLinks\.js"' "$ACCOUNT" || bad 6 "$ACCOUNT does not import the shared links from ./accountLinks.js"
pb="$(grep -nE '<PatreonBlock\b' "$SETTINGS" | head -1 | cut -d: -f1)"
ad="$(grep -nE '<AccountData\b' "$SETTINGS" | head -1 | cut -d: -f1)"
so="$(grep -nE 'Sign out' "$SETTINGS" | head -1 | cut -d: -f1)"
if [ -z "$pb" ] || [ -z "$ad" ] || [ -z "$so" ]; then
	bad 6 "$SETTINGS does not render <PatreonBlock> between Sign out and <AccountData>"
elif [ "$pb" -ge "$ad" ] || [ "$pb" -le "$so" ]; then
	bad 6 "$SETTINGS renders <PatreonBlock> (line $pb) outside Sign out (line $so) and <AccountData> (line $ad)"
fi
block="$(grep -rlE 'export function PatreonBlock\b' web/src 2>/dev/null | grep -v '\.test\.' | head -1)"
if [ -z "$block" ]; then
	bad 6 "no PatreonBlock component under web/src"
else
	grep -qE '\bErrorLines\b' "$block" && bad 6 "$block uses ErrorLines (it paints both lines red; Failed's sentence is not red)"
	grep -qE '\bformatDollars\(' "$block" || bad 6 "$block writes the total without formatDollars"
	grep -qE '\bformatDate\(' "$block" && grep -qE '\bformatLongDate\(' "$block" || bad 6 "$block does not write the end day through formatDate and formatLongDate"
fi
tz="$(grep -rlF -- "S259 AC 5" web/src --include='*.test.tsx' 2>/dev/null | xargs grep -lF 'America/Los_Angeles' 2>/dev/null)"
[ -n "$tz" ] || bad 6 "no S259 AC 5 web test sets the zone to America/Los_Angeles"
run_tagged 6 web "S259 AC 5"

# --- Check 7: AC 6: no ongoing link ---
grep -qiE 'webhook' <<<"$(added "$ROUTES")" && bad 7 "the story's own ApiRoutes lines name a webhook"
grep -qE 'PatreonBackingLookup|oauth2/v2/identity|/api/oauth2/token|patreonLink|PatreonLink' <<<"$(added functions/src/worker.ts "$JOB")" && bad 7 "the story's own lines in worker.ts or the snapshot job call the Patreon user lookup"

# --- Check 8: AC 6a: the architecture says what the link is ---
adr19="$(awk '/^### ADR-019 /{f=1; print; next} /^### ADR-/{f=0} f' "$ARCH")"
am="$(awk '/^#### .*[Aa]mendment to ADR-019 .*S259/{f=1; print; next} /^#### /{f=0} f' <<<"$adr19")"
if [ -z "$am" ]; then
	bad 8 "ADR-019 carries no amendment heading citing S259"
else
	grep -qE '^#### .*20[0-9]{2}-[0-9]{2}-[0-9]{2}' <<<"$am" || bad 8 "the amendment's heading is not dated"
	grep -qF '*"Not yet"*' <<<"$am" || bad 8 "the amendment does not quote the owner's *\"Not yet\"*"
	grep -qiE 'proposed|accepted' <<<"$am" || bad 8 "the amendment says neither proposed nor accepted"
fi
l="$(answer 6a)"
if [ -z "$l" ]; then
	bad 8 "no '**Owner answer (6a)' line in S259's text"
else
	grep -qiF 'asked' <<<"$l" || bad 8 "the (6a) answer does not name the question it answers"
	grep -qE '\*"[^"]+"\*' <<<"$l" || bad 8 "the (6a) answer quotes no owner words (*\"…\"*)"
fi

# --- Check 9: AC 7: design match captures ---
SPECF=e2e/design/S259.spec.ts
if [ ! -f "$SPECF" ]; then
	bad 9 "$SPECF is missing"
else
	grep -qE 'expect\(' "$SPECF" || bad 9 "$SPECF asserts no state before capturing"
fi
png_width() { node -e 'const b=require("fs").readFileSync(process.argv[1]);process.stdout.write(String(b.readUInt32BE(16)))' "$1"; }
for s in offer looking found none failed claimed ended; do
	for w in mobile:390 desktop:1200; do
		png="docs/v3/design-checks/S259/settings-patreon-$s-${w%%:*}.png"
		if [ ! -f "$png" ]; then
			bad 9 "$png is missing"
		else
			[ "$(png_width "$png")" = "${w##*:}" ] || bad 9 "$png is $(png_width "$png")px wide, want ${w##*:}"
		fi
	done
done

# --- Check 10: AC 8: served in the spec ---
proutes="$(grep -oE '"/api/v1/[^"]*patreon[^"]*"' "$ROUTES" | sort -u)"
[ "$(grep -c . <<<"$proutes")" -ge 3 ] || bad 10 "ApiRoutes declares $(grep -c . <<<"$proutes") Patreon routes (want the start, the return and the read)"
node -e '
	const s = require(process.argv[1]);
	const paths = Object.keys(s.paths ?? {}).filter((p) => /patreon/i.test(p));
	if (paths.length < 3) { console.log("the spec has " + paths.length + " Patreon paths (want 3)"); process.exit(1); }
	const text = JSON.stringify(s.components?.schemas ?? {});
	if (!/"endsOn":\{[^}]*"format":"date"/.test(text)) { console.log("no schema gives endsOn format date"); process.exit(1); }
' "./$SPEC" >"$TMP/spec.log" 2>&1 || bad 10 "$(cat "$TMP/spec.log")"
(pnpm -s api:spec --check >"$TMP/s.log" 2>&1) || bad 10 "the committed spec is stale (pnpm api:spec --check): $(tail -3 "$TMP/s.log" | tr '\n' ' ')"
if (cd web && node src/api/codegen.ts "$TMP/gen" >"$TMP/g.log" 2>&1); then
	cmp -s "$TMP/gen/$(basename "$GEN")" "$GEN" || bad 10 "$GEN differs from a fresh codegen (pnpm api:types)"
else
	bad 10 "codegen failed: $(tail -3 "$TMP/g.log" | tr '\n' ' ')"
fi
(pnpm -s api:breaking >"$TMP/b.log" 2>&1) || bad 10 "pnpm api:breaking failed: $(tail -3 "$TMP/b.log" | tr '\n' ' ')"
run_tagged 10 functions "S259 AC 8"

# --- Check 11: AC 9: Status done ---
[ "$(story_snapshot_status S259)" = "done" ] || bad 11 "S259's snapshot does not record Status done"

# --- Check 12: fence ---
fence='^(packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|wrangler\.jsonc$|openapi/|web/src/|web/vitest\.config\.ts$|e2e/design/|docs/v3/design-checks/S259/|docs/v3/ARCHITECTURE\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S259\.md$|scripts/verify-S259\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 12 "outside the fence: $f"
done < <(story_own_changed_files S259 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S259.sh" 2>/dev/null && bad 12 "scripts/verify-S259.sh existed before S259 (it may only be created)"

report "verify-S259"
exit $?
