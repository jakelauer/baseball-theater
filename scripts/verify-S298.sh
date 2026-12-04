#!/usr/bin/env bash
# Grader for story S298 — a snapshot of BT's Patreon campaign members, read once with the creator's token before the
# owner retires the tiers, so S259 can read a linking former backer's old tier: the owner's answers (AC 1), the API
# re-read (AC 2), the read port and its adapters (AC 3), the snapshot repository (AC 4), the bounded cron job (AC 5),
# its age-out (AC 6), ADR-028 (AC 7), the two secrets (AC 8), nothing else reading it (AC 9), comments and coverage
# (AC 10) and Status (AC 11). A commit-time proof of this story (S84). Contract: frame note 00, "Verify-script
# contract". No network. No writes outside /tmp. Does its own checking (never `pnpm verify`); runs only the
# story-scoped Vitest tests tagged "S298 AC <n>".
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an early-exiting
# grep -q gives the writer SIGPIPE, so a present match could report as missing.
# AC 1's answers are recorded one per decision as `**Owner answer:** (a) …` and `(b) …`, each naming the question it
# answers ("asked") and quoting the owner (*"…"*). The owner answered on 2026-12-03 (through /pending, in the run's
# owner-answers-20261203b.md): (a) *"One year (Recommended)"*, (b) *"Only those who paid (Recommended)"*; check 1 pins
# those words and what they make the code say (365 days; members who ever paid only).

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S298's text carries **Owner answer:** (a) the set time and (b) which members, each naming its question and quoting the owner ((a) 'One year (Recommended)', (b) 'Only those who paid (Recommended)'); PATREON_SNAPSHOT_RETENTION_DAYS = 365 is defined once in packages/domain; the members-who-paid rule is one domain function; tests 'S298 AC 1' pass"
check 2 "AC 2: S298's text carries a **Patreon API check (members):** line naming the campaign members endpoint, its paging cursor, include=currently_entitled_tiers,user, patron_status, campaign_lifetime_support_cents, pledge_relationship_start, a tier's title and amount_cents, a docs.patreon.com URL and the date read"
check 3 "AC 3: packages/ports declares PatreonCampaignMembers, with an HTTP adapter and a fixture double; the story's own added lines of the Postgres schema and migration add no email, name, address or note column; tests 'S298 AC 3' pass (the request asks for no other field)"
check 4 "AC 4: packages/ports declares PatreonSnapshotRepository (find, take); Postgres (one new migration) and in-memory classes; take reads and deletes in one statement; the contract 'S298 AC 4' passes on both"
check 5 "AC 5: worker.ts runs a cron scope with job \"patreon-snapshot\"; PATREON_SNAPSHOT_PAGES_PER_TICK is one named constant whose comment names the subrequest limit and the nine other cron scopes; the adapter's file is in law L19's NOT_MLB list with www.patreon.com; tests 'S298 AC 5' pass"
check 6 "AC 6: one domain function decides when a row has aged out (from PATREON_SNAPSHOT_RETENTION_DAYS); the migration indexes the members table's read time; tests 'S298 AC 6' pass"
check 7 "AC 7: the manifest labels the new tables and adapters (members table personal, deleted by the registered 'BT database: Patreon members snapshot' store); the members table has no COPY_RULES entry and is in baseball-copy.test.ts's PERSONAL_TABLES list, the state table is neverCopied and named in NEVER_COPIED_WHY; ADR-028's inventory has the row and a dated line quoting 'Yes, snapshot first (Recommended)'; tests 'S298 AC 7' pass (download, deletion, copy)"
check 8 "AC 8: the story's own added names in WorkerEnv and wrangler.jsonc are only PATREON_CREATOR_TOKEN and PATREON_CAMPAIGN_ID"
check 9 "AC 9: ApiRoutes is unchanged, and no non-test file outside the repository, the job, the stores and the manifest names the new tables (patreon_members, patreon_snapshot, patreonMembers, patreonSnapshot) or, outside those and the files that compose it, the snapshot repository (PatreonSnapshotRepository and its adapters) in the story's own added lines"
check 10 "AC 10: the port, adapter, repository, job and domain function carry comments naming why (the owner's answer or S258's check); no coverage floor the story touches is lowered, and packages/domain's floors sit at its measured coverage rounded down"
check 11 "AC 11: S298's snapshot records Status done (story_snapshot_status)"
check 12 "S298 changed no file outside its fence (packages/domain/, packages/ports/, functions/src/, functions/vitest.config.ts, wrangler.jsonc, docs/v3/ARCHITECTURE.md, changelog.d/S298.md, plus creating scripts/verify-S298.sh) and nothing else under scripts/ or test/"

# The commit S298's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=63d5735646d6badeb1d2531ee283bffe6063174a

TMP="$(mktemp -d /tmp/verify-S298.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
MIG=functions/src/adapters/postgres/migrations
SCHEMA=functions/src/adapters/postgres/schema.ts
DOMAIN=packages/domain/src
PORTS=packages/ports/src
REPOS=functions/src/adapters/postgres/repos.ts
MEM=functions/src/adapters/memory/repos.ts
SVC=functions/src/services/patreon-snapshot.ts
ADAPTER=functions/src/adapters/patreon/campaign-members.ts
FIXTURE=functions/src/adapters/patreon/fixture-campaign-members.ts
DOMAIN_FILE=$DOMAIN/patreon-snapshot.ts
PORT_FILE=$PORTS/patreon.ts
STORE_NAME="BT database: Patreon members snapshot"

node scripts/backlog-vault/text-records.ts newest S298 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S298"

# Each unit's S298 tests run once (every test file under <unit>/src naming "S298 AC", no workerd files, plus the
# repository contract's runners, whose cases live in repository-contract.ts); run_tagged then reads that run's results.
run_unit() {
	local dir="$1" files out
	shift
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	files="$(cd "$dir" && { grep -rlF --include='*.test.ts' -- "S298 AC" src 2>/dev/null | grep -v '\.workerd\.test\.ts$'; printf '%s\n' "$@"; } | sort -u | grep -v '^$')"
	[ -z "$files" ] && return
	# shellcheck disable=SC2086
	(cd "$dir" && pnpm exec vitest run $files -t "S298 AC" --coverage.enabled=false --reporter=json --outputFile="$out.json" >"$out.log" 2>&1) || true
}

# run_tagged <check> <unit dir> <tag> — fails unless that unit's run holds a test named <tag> and every such test passed.
run_tagged() {
	local id="$1" dir="$2" tag="$3" out
	out="$TMP/$(tr '/' '_' <<<"$dir")"
	if [ ! -f "$out.json" ]; then
		bad "$id" "$dir ran no S298 test"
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
wait

# defs <name> — the non-test definitions of <name> under packages/ and functions/src/.
defs() {
	grep -rnE "(const|function) $1\b" packages functions/src --include='*.ts' --include='*.tsx' 2>/dev/null \
		| grep -vE '\.test\.tsx?:|/node_modules/|/dist/|/coverage/'
}

# The story's new migration(s) and their SQL.
new_migs="$(story_own_diff S298 "$BASE" --name-only --diff-filter=A -- "$MIG"/*.sql; git ls-files --others --exclude-standard -- "$MIG"/*.sql)"
new_migs="$(sort -u <<<"$new_migs" | grep -v '^$')"
# shellcheck disable=SC2086
m="$([ -n "$new_migs" ] && cat $new_migs 2>/dev/null </dev/null)"
table() { awk -v t="CREATE TABLE \"$1\"" 'index($0, t) {f=1} f {print} f && /^\);/ {exit}' <<<"$m"; }
# The story's own added lines in a path (captured first, then tested).
added() { story_own_diff S298 "$BASE" -- "$@" 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ '; }

# --- Check 1: AC 1: the owner's answers ---
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b; do
	lines=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt")
	if [ -z "$lines" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	grep -qiF 'asked' <<<"$lines" || bad 1 "the ($p) answer does not name the question it answers"
	grep -qE '\*"[^"]+"\*' <<<"$lines" || bad 1 "the ($p) answer quotes no owner words (*\"…\"*)"
done
grep -qF '*"One year (Recommended)"*' <<<"$(grep -E '^\*\*Owner answer:\*\* \(a\) ' "$TMP/answers.txt")" || bad 1 "the (a) answer does not quote the owner's *\"One year (Recommended)\"*"
grep -qF '*"Only those who paid (Recommended)"*' <<<"$(grep -E '^\*\*Owner answer:\*\* \(b\) ' "$TMP/answers.txt")" || bad 1 "the (b) answer does not quote the owner's *\"Only those who paid (Recommended)\"*"
d="$(defs PATREON_SNAPSHOT_RETENTION_DAYS)"
[ "$(grep -c . <<<"$d")" = "1" ] || bad 1 "PATREON_SNAPSHOT_RETENTION_DAYS has $(grep -c . <<<"$d") definitions (want 1)"
grep -qE "^$DOMAIN/[^:]+:[0-9]+:export const PATREON_SNAPSHOT_RETENTION_DAYS = 365;" <<<"$d" || bad 1 "packages/domain does not export PATREON_SNAPSHOT_RETENTION_DAYS = 365 (one year)"
grep -qE 'export function patreonMemberEverPaid\(' "$DOMAIN_FILE" 2>/dev/null || bad 1 "$DOMAIN_FILE does not export patreonMemberEverPaid (the members-who-paid rule)"
grep -qE '\bpatreonMemberEverPaid\(' "$SVC" 2>/dev/null || bad 1 "the job ($SVC) does not keep members through patreonMemberEverPaid"
run_tagged 1 packages/domain "S298 AC 1"

# --- Check 2: AC 2: the API re-read ---
api=$(grep -E '^\*\*Patreon API check \(members\):\*\*' "$TMP/story.md" | head -1)
if [ -z "$api" ]; then
	bad 2 "no '**Patreon API check (members):**' line in S298's text"
else
	for t in '/api/oauth2/v2/campaigns/{campaign_id}/members' 'page[cursor]' 'include=currently_entitled_tiers,user' patron_status campaign_lifetime_support_cents pledge_relationship_start '`title`' '`amount_cents`'; do
		grep -qF "$t" <<<"$api" || bad 2 "the line does not name $t"
	done
	grep -qE 'https://docs\.patreon\.com' <<<"$api" || bad 2 "the line cites no docs.patreon.com URL"
	grep -qE '20[0-9]{2}-[0-9]{2}-[0-9]{2}' <<<"$api" || bad 2 "the line gives no date read"
fi

# --- Check 3: AC 3: one read, through a port ---
grep -qE 'export interface PatreonCampaignMembers\b' "$PORT_FILE" 2>/dev/null || bad 3 "$PORT_FILE declares no PatreonCampaignMembers"
grep -qE 'export class HttpPatreonCampaignMembers implements PatreonCampaignMembers' "$ADAPTER" 2>/dev/null || bad 3 "no HttpPatreonCampaignMembers in $ADAPTER"
grep -qE 'export class FixturePatreonCampaignMembers implements PatreonCampaignMembers' "$FIXTURE" 2>/dev/null || bad 3 "no FixturePatreonCampaignMembers in $FIXTURE"
cols="$(added "$SCHEMA"; grep -E '^\s' <<<"$m")"
# Any column builder or SQL column type (varchar, timestamp, uuid, … as well as text and integer; the S298 pre-PR review:
# the first version named four types, so `"email" varchar` passed).
grep -qiE '[a-z]+\("[a-z_]*(email|name|address|note)[a-z_]*"|"[a-z_]*(email|name|address|note)[a-z_]*" [a-z]' <<<"$cols" \
	&& bad 3 "the story's schema or migration adds an email, name, address or note column"
run_tagged 3 functions "S298 AC 3"

# --- Check 4: AC 4: kept for S259 to read once ---
pr="$(awk '/^export interface PatreonSnapshotRepository/,/^\}/' "$PORT_FILE" 2>/dev/null)"
[ -n "$pr" ] || bad 4 "$PORT_FILE declares no PatreonSnapshotRepository"
for f in find take; do
	grep -qE "^\s*$f\(patreonUserId: string\)" <<<"$pr" || bad 4 "PatreonSnapshotRepository has no $f(patreonUserId: string)"
done
grep -qE 'class InMemoryPatreonSnapshotRepository implements PatreonSnapshotRepository' "$MEM" || bad 4 "no InMemoryPatreonSnapshotRepository"
pg="$(awk '/^export class PostgresPatreonSnapshotRepository/,/^\}/' "$REPOS")"
[ -n "$pg" ] || bad 4 "no PostgresPatreonSnapshotRepository"
take="$(awk '/^\tasync take\(/,/^\t\}/' <<<"$pg")"
grep -qE 'delete\(patreonMembers\)|DELETE FROM patreon_members' <<<"$take" && grep -qiE 'returning' <<<"$take" || bad 4 "PostgresPatreonSnapshotRepository.take is not one DELETE … RETURNING"
[ "$(grep -c . <<<"$new_migs")" = "1" ] || bad 4 "S298 adds $(grep -c . <<<"$new_migs") migrations (want one): $(tr '\n' ' ' <<<"$new_migs")"
[ -n "$(table patreon_members)" ] || bad 4 "the migration does not create patreon_members"
grep -qE '"patreon_user_id" text PRIMARY KEY' <<<"$(table patreon_members)" || bad 4 "patreon_members is not keyed by patreon_user_id"
run_tagged 4 functions "S298 AC 4"
run_tagged 4 functions "InMemoryPatreonSnapshotRepository"
run_tagged 4 functions "PostgresPatreonSnapshotRepository"

# --- Check 5: AC 5: read once, in bounded steps ---
grep -qE 'job: "patreon-snapshot"' functions/src/worker.ts || bad 5 "worker.ts runs no cron scope with job \"patreon-snapshot\""
pp="$(defs PATREON_SNAPSHOT_PAGES_PER_TICK)"
[ "$(grep -c . <<<"$pp")" = "1" ] || bad 5 "PATREON_SNAPSHOT_PAGES_PER_TICK has $(grep -c . <<<"$pp") definitions (want 1)"
ppf="$(cut -d: -f1 <<<"$pp" | head -1)"
ppc="$([ -n "$ppf" ] && grep -B16 -E 'export const PATREON_SNAPSHOT_PAGES_PER_TICK' "$ppf")"
[ -n "$ppf" ] && { grep -qi 'subrequest' <<<"$ppc" || bad 5 "PATREON_SNAPSHOT_PAGES_PER_TICK's comment does not name the Worker's subrequest limit"; }
# The 2026-12-03 backlog review's AC 5: the room it leaves names the other cron scopes (nine since S237; this the tenth).
[ -n "$ppf" ] && { grep -qiE 'nine|tenth' <<<"$ppc" || bad 5 "PATREON_SNAPSHOT_PAGES_PER_TICK's comment does not name the other cron scopes (nine; this the tenth)"; }
law=functions/src/adapters/http/user-agent-law.test.ts
grep -A3 -F '"adapters/patreon/campaign-members.ts": {' "$law" >"$TMP/law.txt"
grep -qF 'www.patreon.com' "$TMP/law.txt" || bad 5 "law L19's NOT_MLB list does not name adapters/patreon/campaign-members.ts with www.patreon.com"
run_tagged 5 functions "S298 AC 5"

# --- Check 6: AC 6: the rest age out ---
grep -qE 'export function patreonSnapshotAgeOutLine\(' "$DOMAIN_FILE" 2>/dev/null || bad 6 "$DOMAIN_FILE does not export patreonSnapshotAgeOutLine"
grep -qE 'PATREON_SNAPSHOT_RETENTION_DAYS' <<<"$(awk '/^export function patreonSnapshotAgeOutLine\(/,/^\}/' "$DOMAIN_FILE" 2>/dev/null)" || bad 6 "patreonSnapshotAgeOutLine does not count from PATREON_SNAPSHOT_RETENTION_DAYS"
grep -qE '\bpatreonSnapshotAgeOutLine\(' "$SVC" 2>/dev/null || bad 6 "the job does not age rows out through patreonSnapshotAgeOutLine"
grep -qE 'CREATE INDEX "[a-z_]+" ON "patreon_members" USING btree \("read_at"' <<<"$m" || bad 6 "the migration does not index patreon_members.read_at"
run_tagged 6 packages/domain "S298 AC 6"
run_tagged 6 functions "S298 AC 6"

# --- Check 7: AC 7: ADR-028 holds ---
CLS=functions/src/services/data-classification.ts
label_of() { awk -v k="$1" '$0 ~ "^[[:space:]]*" k ": [{]" {f=1} f && /(kind|deletedBy):/ {print} f && /^[[:space:]]*\},?$/ {exit}' "$CLS"; }
for k in InMemoryPatreonSnapshotRepository PostgresPatreonSnapshotRepository patreon_members patreon; do
	l="$(label_of "$k")"
	grep -qF 'kind: "personal"' <<<"$l" && grep -qF 'PATREON_SNAPSHOT_STORE' <<<"$l" || bad 7 "$CLS does not label $k personal, deleted by PATREON_SNAPSHOT_STORE"
done
grep -qE '^\s*patreon_snapshot: \{' "$CLS" || bad 7 "$CLS does not label patreon_snapshot (the completion record)"
grep -qF "export const PATREON_SNAPSHOT_STORE = \"$STORE_NAME\";" functions/src/services/personal-data.ts || bad 7 "personal-data.ts names no PATREON_SNAPSHOT_STORE = \"$STORE_NAME\""
grep -qE 'name: PATREON_SNAPSHOT_STORE,' functions/src/services/personal-data.ts || bad 7 "personalDataStores does not register PATREON_SNAPSHOT_STORE"
COPY=functions/src/services/baseball-copy.ts
# The 2026-12-03 backlog review's AC 7: the members table, labelled personal, gets no COPY_RULES entry and is named in
# baseball-copy.test.ts's exact PERSONAL_TABLES list; the state table (none) gets neverCopied and a NEVER_COPIED_WHY clause.
grep -qE '^\s*patreon_members:' <<<"$(awk '/export const COPY_RULES/,/^\};/' "$COPY")" && bad 7 "COPY_RULES has an entry for patreon_members (a personal table gets none)"
grep -qE 'expect\(PERSONAL_TABLES\.sort\(\)\)\.toEqual\(\[.*"patreon_members"' functions/src/services/baseball-copy.test.ts || bad 7 "baseball-copy.test.ts's exact PERSONAL_TABLES list does not name patreon_members"
grep -qE '^\s*patreon_snapshot: "neverCopied",' "$COPY" || bad 7 "COPY_RULES does not give patreon_snapshot neverCopied"
grep -qF 'patreon_snapshot' <<<"$(awk '/export const NEVER_COPIED_WHY/,/;$/' "$COPY")" || bad 7 "NEVER_COPIED_WHY does not name patreon_snapshot"
grep -qF 'patreon_snapshot' functions/src/services/baseball-copy.test.ts || bad 7 "baseball-copy.test.ts does not name patreon_snapshot"
ARCH=docs/v3/ARCHITECTURE.md
adr="$(awk '/^### ADR-028 /{f=1; print; next} /^### ADR-/{f=0} f' "$ARCH")"
row="$(grep -F "| $STORE_NAME |" <<<"$adr")"
if [ -z "$row" ]; then
	bad 7 "ADR-028's inventory has no '$STORE_NAME' row"
else
	grep -qF 'PATREON_SNAPSHOT_RETENTION_DAYS' <<<"$row" || bad 7 "the inventory row does not name PATREON_SNAPSHOT_RETENTION_DAYS"
	grep -qiF 'Neon restore window' <<<"$row" || bad 7 "the inventory row does not name the Neon restore window"
	grep -qF 'deleteFor' <<<"$row" && grep -qF 'S259' <<<"$row" || bad 7 "the inventory row does not name S259's claim and deleteFor"
fi
grep -qE '2026-12-03.*\*"Yes, snapshot first \(Recommended\)"\*' <<<"$(awk '/^\*\*Decision:\*\*/{f=1} /^\*\*Inventory\*\*/{f=0} f' <<<"$adr")" \
	|| bad 7 "ADR-028's decision has no dated line quoting the owner's *\"Yes, snapshot first (Recommended)\"*"
run_tagged 7 functions "S298 AC 7"

# --- Check 8: AC 8: the secrets are the owner's ---
# Required names too (`X: string;`), not only optional ones (the S298 pre-PR review).
env_added="$(added functions/src/worker-app.ts | grep -oE '^\+[[:space:]]+[A-Z][A-Z0-9_]+\??:' | sed -E 's/^\+[[:space:]]+//; s/\??:$//' | sort -u)"
wr_added="$(added wrangler.jsonc | grep -oE '\b(PATREON|BT|LOGTO)_[A-Z0-9_]+\b' | sort -u)"
[ "$env_added" = "$(printf 'PATREON_CAMPAIGN_ID\nPATREON_CREATOR_TOKEN')" ] || bad 8 "WorkerEnv's added names are not exactly PATREON_CREATOR_TOKEN and PATREON_CAMPAIGN_ID: $(tr '\n' ' ' <<<"$env_added")"
extra="$(grep -vxE 'PATREON_CREATOR_TOKEN|PATREON_CAMPAIGN_ID' <<<"$wr_added" | grep -v '^$')"
[ -n "$extra" ] && bad 8 "wrangler.jsonc's added lines name other settings: $(tr '\n' ' ' <<<"$extra")"
wr_lines="$(added wrangler.jsonc)"
grep -qE '"PATREON_(CREATOR_TOKEN|CAMPAIGN_ID)"[[:space:]]*:' <<<"$wr_lines" && bad 8 "wrangler.jsonc sets a Patreon secret as a var"

# --- Check 9: AC 9: nothing else reads or serves it ---
[ -z "$(story_own_changed_files S298 "$BASE" packages/domain/src/api-routes.ts)" ] || bad 9 "S298 changed ApiRoutes (packages/domain/src/api-routes.ts)"
# The tables (SQL names and Drizzle objects) and the repository's names, each between non-identifier characters (awk
# has no `\b`: the S298 pre-PR review found the first pattern never matched). Each hit is tagged: a table name may
# appear only in the repository, migrations, schema, job, stores, manifest and copy rule; a repository name also in the
# files that compose it (the Worker's, the local server's and test harness's, `db:reapply-deletions`, the dev account
# factory) and the port that declares it, which build and hand it on but read no table (the change review of round 1:
# allowing those files every name let `worker-app.ts` read `patreonMembers`). `patreonSnapshot` is both the progress
# table's Drizzle object and the composition's name for the store (a `PersonalDataDeps` key), so it counts as the
# table only where something is read off it (`patreonSnapshot.…`) or it is handed to a query (`from(`, `insert(`,
# `update(`, `delete(`, `into(`).
NOT_ID='([^A-Za-z0-9_]|$)'
readers="$(story_own_diff S298 "$BASE" -- functions/src packages 2>/dev/null | awk -v e="$NOT_ID" '
	/^\+\+\+ b\// {file=substr($0,7); next}
	/^\+[^+]/ && $0 ~ "(^|[^A-Za-z0-9_])(patreon_members|patreon_snapshot|patreonMembers)" e {print "table\t" file}
	/^\+[^+]/ && $0 ~ "((from|insert|update|delete|into)[(][[:space:]]*patreonSnapshot|(^|[^A-Za-z0-9_])patreonSnapshot[.])" {print "table\t" file}
	/^\+[^+]/ && $0 ~ "(^|[^A-Za-z0-9_])(Postgres|InMemory)?PatreonSnapshotRepository" e {print "repository\t" file}
' | sort -u)"
core='^(functions/src/adapters/postgres/(schema|repos|repos\.contract\.test)\.ts|functions/src/adapters/postgres/migrations/|functions/src/adapters/memory/repos\.ts|functions/src/services/(data-classification|baseball-copy|baseball-copy\.test|personal-data|patreon-snapshot)\.ts|functions/src/adapters/(repository|storage)-contract\.ts)'
composes='^(functions/src/(worker-app|adapters/fixtures/auth|scripts/db-reapply-deletions|handlers/fixture-request|handlers/account-harness)\.ts|packages/ports/src/(patreon|index)\.ts)'
bad_readers="$( {
	awk -F'\t' '$1 == "table" {print $2}' <<<"$readers" | grep -vE "$core"
	awk -F'\t' '$1 == "repository" {print $2}' <<<"$readers" | grep -vE "$core" | grep -vE "$composes"
} | grep -vE '\.test\.ts$|^$' | sort -u)"
[ -n "$bad_readers" ] && bad 9 "files outside the repository, job and stores name the snapshot's tables (or, outside its composition, its repository): $(tr '\n' ' ' <<<"$bad_readers")"

# --- Check 10: AC 10: comments and coverage ---
for f in "$PORT_FILE" "$ADAPTER" "$FIXTURE" "$SVC" "$DOMAIN_FILE"; do
	[ -f "$f" ] || {
		bad 10 "$f is missing"
		continue
	}
	top="$(head -40 "$f")"
	grep -qE '^[[:space:]]*(/\*\*|\*)' <<<"$top" || bad 10 "$f opens with no comment"
	grep -qE 'S298|S258|snapshot first' "$f" || bad 10 "$f's comments name neither the story, the owner's answer nor S258's check"
done
grep -qE 'Yes, snapshot first' "$SVC" 2>/dev/null || bad 10 "the job's comment does not quote the owner's answer"
grep -qE 'Patreon API check' "$ADAPTER" 2>/dev/null || bad 10 "the adapter's comment does not cite S258's or S298's Patreon API check"
for cfg in functions/vitest.config.ts packages/domain/vitest.config.ts packages/ports/vitest.config.ts; do
	diff="$(story_own_diff S298 "$BASE" -U0 -- "$cfg" 2>/dev/null)"
	[ -z "$diff" ] && continue
	for k in lines statements functions branches; do
		old="$(grep -E "^-\s*$k:" <<<"$diff" | grep -oE '[0-9.]+' | head -1)"
		new="$(grep -E "^\+\s*$k:" <<<"$diff" | grep -oE '[0-9.]+' | head -1)"
		[ -n "$old" ] && [ -n "$new" ] && awk -v o="$old" -v n="$new" 'BEGIN{exit !(n < o)}' && bad 10 "$cfg lowers $k from $old to $new"
	done
done
# Raised where they rose (rule 21; the S298 pre-PR review): packages/domain, which holds S298's rules, is measured and
# each of its floors must sit at least at the measured total rounded down. (The functions floors are measured by
# `pnpm verify`'s sharded run, too heavy here; packages/ports has none, being types only.)
DCOV="$TMP/domain-coverage"
(cd packages/domain && pnpm exec vitest run --coverage.enabled --coverage.reporter=json-summary --coverage.reportsDirectory="$DCOV" \
	--coverage.thresholds.lines=0 --coverage.thresholds.functions=0 --coverage.thresholds.branches=0 --coverage.thresholds.statements=0 >"$TMP/domain-coverage.log" 2>&1) || true
if [ ! -f "$DCOV/coverage-summary.json" ]; then
	bad 10 "packages/domain's coverage could not be measured: $(tail -3 "$TMP/domain-coverage.log")"
else
	for k in lines statements functions branches; do
		floor="$(grep -E "^\s*$k:" packages/domain/vitest.config.ts | grep -oE '[0-9.]+' | head -1)"
		measured="$(node -e 'console.log(require(process.argv[1]).total[process.argv[2]].pct)' "$DCOV/coverage-summary.json" "$k")"
		awk -v f="$floor" -v m="$measured" 'BEGIN{exit !(f < int(m))}' && bad 10 "packages/domain's $k floor $floor sits under its measured $measured rounded down (rule 21: raise it)"
	done
fi

# --- Check 11: Status done ---
[ "$(story_snapshot_status S298)" = "done" ] || bad 11 "S298's snapshot does not record Status done"

# --- Check 12: fence ---
fence='^(packages/domain/|packages/ports/|functions/src/|functions/vitest\.config\.ts$|wrangler\.jsonc$|docs/v3/ARCHITECTURE\.md$|changelog\.d/S298\.md$|scripts/verify-S298\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -qE "$fence" <<<"$f" || bad 12 "outside the fence: $f"
done < <(story_own_changed_files S298 "$BASE" .)
git cat-file -e "$BASE:scripts/verify-S298.sh" 2>/dev/null && bad 12 "scripts/verify-S298.sh existed before S298 (it may only be created)"

report "verify-S298"
exit $?
