#!/usr/bin/env bash
# Is a backlog review (or design intake review) due? (CLAUDE.md "Agent / loop rules";
# .claude/skills/backlog-review, .claude/skills/design-intake-review)
#
#   pnpm review:debt          # prints why or why not; exit 1 when due, 0 when not
#   pnpm review:debt --in-flight S160,S161   # the items in flight in a parallel run
#   scripts/review-debt.sh --json   # one JSON object: { due, base, done, inFlight, events } (S163)
#   scripts/review-debt.sh --json --since <sha>   # the same, measured from <sha> instead of the ledger's base
#
# `--json` prints the same detection as data, each event a `{ kind, id?, path?, adrs?, hits? }` (`count`
# carries `done` instead; `turn-cap` carries `hits`, its unlisted hits' times), so `pnpm backlog:search
# seed backlog|intake` (scripts/backlog-vault/search.ts) starts a review from what changed. It exits 0
# whenever it printed the report (`due` says whether one is due); without it the text and exit codes are
# exactly as before. With `--since` (JSON only) the events and `due` are measured from that commit: the
# seed passes the newest review itself (`cli.ts review-base backlog`), past any later skip or answers
# entry, so a change a skip passed over is still seeded; `done` still counts from the newest review.
# `--since` never moves a `turn-cap` event: a hit is due until a backlog review lists it, whatever the
# base. An `adr-changed` event's `adrs` names each ADR a changed line names and each ADR whose
# `### ADR-NNN` section holds a changed line.
#
# Always prints the `done` count since the last review and the in-flight count (S156): the items
# workers have claimed (`--in-flight`, else the current run folder's claims/<ID>.json files). A review that
# falls due starts beside them in its own subagent, never pausing them (owner, 2026-11-20: "Run
# them in parallel (Recommended)"), so the count says how many will land past it.
#
# The sibling of scripts/parity-debt.sh. Drift events are measured from the commit that
# logged the newest "backlog review" entry, the owner's answers to one, or the owner's
# skip of one, in docs/v3/AUDIT.md (a design intake logs as a backlog review, so it
# moves the same base). The stories-done count resets only on a review itself, never on
# answers or a skip (owner, 2026-11-03: "Skip notes should not reset the counter"), as
# the generated review-debt line in docs/v3/INDEX.md counts (scripts/backlog-vault/assemble.ts).
#
# Detects the drift events that leave a trace in committed history:
#   - a surface ratified or a ratified amendment landed     → design intake review
#     (an amendment still marked as a draft never counts; see is_draft below)
#     (nor does an amendment edit that only changes the URL on its Source: line; see source_only)
#   - ARCHITECTURE.md changed (an ADR accepted or changed)  → design intake if the diff
#     names a frontend ADR (003, 008, 014, 016, 020–026), else backlog review
#   - a new workspace package appeared
#   - a story created (a `create` text record) or closed not_planned (removed, read from the
#     issue cache when there is one; with none it says "no cache: removed events not counted"),
#     or a story's priority changed (inserted, removed or re-prioritized outside a review)
#   - a story's acceptance criteria rewritten
#   - the `verify` script in package.json changed (the gate moved)
#   - 6 stories went `done` (doubled from 3 by the owner, 2026-10-21)
#   - a turn cap hit (S158 AC 7; owner, 2026-11-21: "Yes, add it to S158 (Recommended)"): each `turn-cap`
#     event in a run entry, in the open run's journal or in an ended run's (runs/ended/*.json; runs whose
#     entry may not be recorded yet), until a backlog review entry lists that exact
#     (ID, time) in its `Turn-cap hits read` row (`audit.sh review --debt-json`). No time cutoff, and a
#     skip or answers entry never clears one (scripts/backlog-vault/runs.ts turn-caps)
# Not detectable here, so still the agent's to notice: a scope fence widened, and a turn cap hit
# logged in no journal (one outside a /run-backlog run).
#
# Inside an open /run-backlog run (a run.json in the runs folder: the backlog checkout's runs/<run id>/ since S295,
# found through the resolver, scripts/lib/backlog-dir.sh backlog_run_state) the backlog review is not due by
# these events or the 6-story count: the review tracker's newest score and the hard ceiling decide
# (run-backlog step 2, "Reviews inside a run"; owner, 2026-11-24: "rather than scheduling them by event or
# item count, a super light agent simply tracks how important each review type is over the lifetime of the
# run"; then "Yes, with a ceiling (Recommended)"). The script then prints that state (scripts/lib/story-notes.sh
# in_run_state, runs.ts review-state) and lists the events above as what the tracker weighs; it exits 1 only when
# the tracker or the ceiling says due, or a design intake is due (the tracker scores only the backlog and parity
# reviews, so an intake stays due as above). `--json`'s `due` follows the same rule; its events are unchanged.
#
# Two histories (S293; scripts/lib/backlog-dir.sh): in the separate layout the records (text records, notes) sit in
# the backlog checkout, so record drift is read there from the commit that added the newest review entry, and
# product drift (ADRs, docs, amendments, packages, rule files, the gate) in the product repository from that entry's
# `| Product commit |` row, or its migration/anchors.tsv anchor for one written before the cut (`cli.ts ledger-bases`).
# In today's layout both are the product repository and one commit, as before. `--since` takes `<product>+<records>`
# (what `cli.ts review-base` prints in the separate layout) or a product commit alone, which moves only that side.
#
# Reads committed history (HEAD; uncommitted edits are not counted; inside a run the ceiling reads only what has landed,
# origin/stage's commit, never HEAD, and fails naming a missing origin/stage ref: S308 AC 2,
# scripts/lib/story-notes.sh in_run_state) and, for the `removed` event,
# the issue cache when there is one (scripts/lib/story-notes.sh cache_removed). Turn-cap hits are the
# exception: they are read from the working tree's ledger (AUDIT.md and its fragments, committed or
# not) and the run journals in the runs folder (the open run's and runs/ended/*.json).

set -uo pipefail
cd "$(dirname "$0")/.."

in_flight_flag=()
json=""
since=""
while [ $# -gt 0 ]; do
  case "$1" in
    --in-flight)
      # A missing value is an error, not a loop: `shift 2` fails under `set -u` without `-e` and shifts nothing.
      [ $# -ge 2 ] || { echo "usage: $0 [--in-flight S1,S2]" >&2; exit 2; }
      in_flight_flag=(--in-flight "$2"); shift 2 ;;
    --in-flight=*) in_flight_flag=(--in-flight "${1#--in-flight=}"); shift ;;
    --json) json=1; shift ;;
    --since)
      # A value, not the next flag: `--since --json` is a usage error, never a base named "--json".
      { [ $# -ge 2 ] && [ "${2#--}" = "$2" ] && [ -n "$2" ]; } || { echo "usage: $0 [--in-flight S1,S2] [--json [--since <sha>]]" >&2; exit 2; }
      since="$2"; shift 2 ;;
    *) echo "usage: $0 [--in-flight S1,S2] [--json [--since <sha>]]" >&2; exit 2 ;;
  esac
done
# --since only re-bases the JSON report (a review's seed); the text and exit codes keep the ledger's base.
[ -n "$since" ] && [ -z "$json" ] && { echo "usage: $0 [--in-flight S1,S2] [--json [--since <sha>]] — --since needs --json" >&2; exit 2; }
# shellcheck source=lib/story-notes.sh
. scripts/lib/story-notes.sh

# --json: each event the text below reports, as a JSON object (json_event), and the report (json_report).
events=()
# shellcheck disable=SC2329
json_event() { events+=("$(event_json "$@")"); }

LEDGER="${BT_AUDIT_LEDGER:-docs/v3/AUDIT.md}"
# A ledger outside the backlog checkout's top folder (beside AUDIT.md; a test's or a copy's ledger elsewhere) is read
# as today's layout reads it, both histories being the product's (scripts/lib/backlog-dir.sh backlog_for_ledger), so
# no question about it reaches the real backlog.
backlog_for_ledger "$LEDGER"
# The retired story notes' folder (S164), as the records' repository names it.
STORIES="$(backlog_rel "${BT_BACKLOG_NOTES:-docs/v3/backlog}")/stories"
BACKSTOP=6

# The ledger is read through scripts/backlog-vault/ledger.ts, its one parser: the base is the newest
# commit that logged a backlog review, its answers or a skip of one.
LEDGER_CLI=(node scripts/backlog-vault/cli.ts --audit "$LEDGER")
# Two histories (S293 AC 7): `base` is the product commit product drift is measured from, `rbase` the records'
# repository's commit record drift is measured from (scripts/lib/story-notes.sh). In today's layout they are one
# commit, as before; in the separate layout the records' base is the backlog commit that added the newest entry,
# and the product base is that entry's `| Product commit |` row, or its anchor for an entry written before the cut.
if [ "$BT_BACKLOG_LAYOUT" = separate ]; then
  bases="$("${LEDGER_CLI[@]}" ledger-bases backlog)" || { echo "review: could not read ${LEDGER}" >&2; exit 2; }
  IFS=$'\t' read -r rbase base <<<"$bases"
else
  base="$("${LEDGER_CLI[@]}" ledger-base backlog)" || { echo "review: could not read ${LEDGER}" >&2; exit 2; }
  rbase="$base"
fi
# `--json --since <sha>`: measure from that commit instead (S163: the seed passes the newest review itself,
# `cli.ts review-base`, so a change a skip or answers entry passed over is still reported).
# In the separate layout `cli.ts review-base` prints `<product>+<records>` and both move; a product commit alone moves
# only the product side.
if [ -n "$since" ]; then
  base="$(git rev-parse --short "${since%%+*}^{commit}" 2>/dev/null)" || { echo "review: --since ${since} is not a commit" >&2; exit 2; }
  if [ "$BT_BACKLOG_LAYOUT" != separate ]; then
    rbase="$base"
  elif [ "${since#*+}" != "$since" ]; then
    rbase="$(rgit rev-parse --short "${since#*+}^{commit}" 2>/dev/null)" || { echo "review: --since ${since} names no records commit" >&2; exit 2; }
  fi
fi
if [ -z "$base" ]; then
  [ -n "$json" ] && { json_report true "" "" ""; exit 0; }
  echo "review: no backlog review logged in ${LEDGER} yet — one is due."
  exit 1
fi

reasons=()
intake=()

# A draft amendment never makes an intake due (owner, 2026-11-10: "So I would just avoid doing
# any design reviews on draft designs"): the work a draft implies changes when the design does.
# A draft is an amendment whose committed text still has a draft marker (`**Draft`, or "not
# ratified" / "not yet ratified", anywhere in the file, any case: the marker test the S123 and
# S129 graders use; S133's grader reads only the header and ## Ratification) and has no line
# starting "Ratified by:" with a name after it (every ratified amendment carries one, in its
# ## Ratification). A phrase like "as ratified by A6" in a sentence is not that line. Ratifying
# a draft rewrites the file, so it stops matching and the intake is due then. When the two marks
# disagree it counts as ratified, so a doubt runs the intake rather than skipping it.
# A deleted amendment is judged by its text at the base: deleting a draft makes nothing due,
# deleting a ratified amendment still counts.
is_draft()
{
  local text
  text="$(git show "HEAD:$1" 2>/dev/null || git show "$base:$1" 2>/dev/null)" || return 1
  grep -qiE '\*\*Draft|not (yet )?ratified' <<<"$text" && ! grep -qE '^Ratified by:[[:space:]]*[^[:space:]]' <<<"$text"
}

# An edit to a ratified amendment that changes only the URL on its `Source:` line changes no
# frame, decision or requirement, so it never makes an intake due (owner, 2026-11-16, asked
# whether review-debt.sh should ignore edits that only change an amendment's Source: link: "Yes").
# The whole file is compared at the base and at HEAD with each `Source:` line's URLs masked, so
# other text on that line (some name their frames there) and every other line still count, as
# does a file added or deleted since the base. Only amendments: a re-sealed DESIGN.md, REVISIONS.md
# or RATIFIED.md still makes an intake due.
mask_source_links() { sed -E '/^Source:/s#https?://[^[:space:])]+#<link>#g' <<<"$1"; }
source_only()
{
  local before after
  before="$(git show "$base:$1" 2>/dev/null)" && after="$(git show "HEAD:$1" 2>/dev/null)" || return 1
  [ "$before" != "$after" ] && [ "$(mask_source_links "$before")" = "$(mask_source_links "$after")" ]
}

while IFS= read -r path; do
  [ -z "$path" ] && continue
  case "$path" in
    */amendments/*) is_draft "$path" && continue; source_only "$path" && continue ;;
  esac
  intake+=("${path} added or changed")
  case "$path" in
    */amendments/*) json_event amendment path "$path" ;;
    *) json_event surface-ratified path "$path" ;;
  esac
done < <(git diff --name-only "$base" HEAD -- 'docs/v3/visual/*/RATIFIED.md' 'docs/v3/visual/*/amendments/*.md')

# Each line of ARCHITECTURE.md at <rev>, prefixed with the ADR whose `### ADR-NNN` section holds it (empty
# outside one; any other `##`/`###` heading ends a section, a `####` inside one doesn't).
adr_lines() {
  git show "$1:docs/v3/ARCHITECTURE.md" 2>/dev/null |
    awk '/^### ADR-[0-9][0-9][0-9]/ { id = $2; sub(/[^A-Z0-9-].*$/, "", id) } /^##? / || (/^### / && !/^### ADR-[0-9][0-9][0-9]/) { id = "" } { print id "\t" $0 }'
}
# The ADRs a change to ARCHITECTURE.md touched (--json only): those a changed line names, and those whose
# section holds a changed line (a body edit names no number of its own). One per line, sorted.
changed_adrs() {
  {
    git diff "$base" HEAD -- docs/v3/ARCHITECTURE.md | grep -E '^[+-]' | grep -oE 'ADR-[0-9]{3}'
    diff <(adr_lines "$base") <(adr_lines HEAD) | grep -E '^[<>] ADR-' | sed -E 's/^[<>] (ADR-[0-9]{3}).*/\1/'
  } | sort -u
}

if ! git diff --quiet "$base" HEAD -- docs/v3/ARCHITECTURE.md; then
  json_event adr-changed path docs/v3/ARCHITECTURE.md adrs "$(changed_adrs | paste -sd, -)"
  if git diff "$base" HEAD -- docs/v3/ARCHITECTURE.md | grep -E '^[+-]' | grep -qE 'ADR-0(03|08|14|16|2[0-6])\b'; then
    intake+=("ARCHITECTURE.md changed a frontend ADR")
  else
    reasons+=("ARCHITECTURE.md changed (ADR accepted or changed)")
  fi
fi

while IFS= read -r path; do
  [ -n "$path" ] && reasons+=("new workspace package: $(dirname "$path")") && json_event package-added path "$(dirname "$path")"
done < <(git diff --name-only --diff-filter=A "$base" HEAD -- 'packages/*/package.json')

# scripts/lib/story-notes.sh verify_changed: a part of the gate changed; the event names the first.
if gate="$(verify_changed "$base")"; then
  reasons+=("pnpm verify itself changed")
  json_event verify-changed path "$(head -n 1 <<<"$gate")"
fi

# Notes are matched by story ID, not path (scripts/lib/story-notes.sh): a note moving to its new
# status folder is neither an insertion nor a removal, and an edit made with a move still counts.
# The numbered list (and its nested bullets) under **Acceptance criteria**.
acs() { rgit show "$1:$2" 2>/dev/null | awk '/^\*\*Acceptance criteria\*\*/ { on = 1; next } on && /^\*\*/ { on = 0 } on && NF { print }'; }
prio() { rgit show "$1:$2" 2>/dev/null | grep -m1 '^priority:'; }
while IFS=$'\t' read -r change id before after; do
  [ -z "$id" ] && continue
  case "$change" in
    A) reasons+=("${id} inserted outside a review"); json_event inserted id "$id" ;;
    D) reasons+=("${id} removed outside a review"); json_event removed id "$id" ;;
    M)
      [ "$(prio "$rbase" "$before")" != "$(prio HEAD "$after")" ] && reasons+=("${id} re-prioritized outside a review") && json_event reprioritized id "$id"
      [ "$(acs "$rbase" "$before")" != "$(acs HEAD "$after")" ] && reasons+=("${id}'s acceptance criteria rewritten") && json_event ac-rewritten id "$id"
      ;;
  esac
done < <(story_changes "$rbase" HEAD "$STORIES" | grep -vFf <(migrated_deletions "$rbase") )

# Since S164 a story's text changes through its text records (scripts/lib/story-notes.sh record_changes).
rprio() { record_fields "$1" | grep -m1 '^priority:'; }
racs() { record_body "$1" | awk '/^\*\*Acceptance criteria\*\*/ { on = 1; next } on && /^\*\*/ { on = 0 } on && NF { print }'; }
while IFS=$'\t' read -r change id before after; do
  [ -z "$id" ] && continue
  case "$change" in
    A) reasons+=("${id} inserted outside a review"); json_event inserted id "$id" ;;
    X) reasons+=("${id}'s acceptance criteria rewritten by the migration"); json_event ac-rewritten id "$id" ;;
    R)
      [ "$(rprio "$before")" != "$(rprio "$after")" ] && reasons+=("${id} re-prioritized outside a review") && json_event reprioritized id "$id"
      [ "$(racs "$before")" != "$(racs "$after")" ] && reasons+=("${id}'s acceptance criteria rewritten") && json_event ac-rewritten id "$id"
      ;;
  esac
done < <(record_changes "$rbase")

# A story closed not_planned since the base: GitHub owns state, so this comes from the issue cache.
while IFS= read -r id; do
  [ -n "$id" ] && reasons+=("${id} removed (closed not_planned) outside a review") && json_event removed id "$id"
done < <(cache_removed "$rbase")

# Stories completed since the newest backlog review (`## … — backlog review (\`verdict\`)`; answers
# and skip entries don't reset it), by ledger order (re-verifications don't count).
done_since="$("${LEDGER_CLI[@]}" done-since backlog)" || { echo "could not read ${LEDGER}" >&2; exit 2; }
done_count=0
[ -n "$done_since" ] && done_count="$(tr ',' '\n' <<<"$done_since" | wc -l | tr -d ' ')"
if [ "$done_count" -ge "$BACKSTOP" ]; then
  reasons+=("${done_count} stories done since (${done_since})")
  json_event count done "$done_since"
fi

# Turn-cap hits no backlog review has listed (S158 AC 7): one reason and one `turn-cap` event per item,
# the event carrying each unlisted hit's time. The runs folder is the resolver's (backlog_run_state: the backlog
# checkout's runs/ since S295, or the container's own with no backlog checkout).
backlog_run_state || { echo "review: could not read the run state" >&2; exit 2; }
caps="$(node scripts/backlog-vault/runs.ts turn-caps --audit "$LEDGER" --run-dir "$BT_RUN_RUNS")" ||
  { echo "review: could not read the turn-cap hits" >&2; exit 2; }
while IFS=$'\t' read -r id event; do
  [ -z "$id" ] && continue
  reasons+=("turn cap hit: ${id}")
  events+=("$event")
done <<<"$caps"

# The counts line, printed whether or not a review is due: stories done since the last review and
# the items in flight (read through cli.ts in-flight, scripts/backlog-vault/in-flight.ts).
in_flight="$(node scripts/backlog-vault/cli.ts in-flight ${in_flight_flag[@]+"${in_flight_flag[@]}"})" || in_flight=""
flight_count=0
[ -n "$in_flight" ] && flight_count="$(tr ',' '\n' <<<"$in_flight" | wc -l | tr -d ' ')"
counts="%s: ${done_count} of ${BACKSTOP} stories done since the last %s; ${flight_count} in flight${in_flight:+ (${in_flight})}."
if [ "$done_count" -eq "$((BACKSTOP - 1))" ]; then
  counts="${counts} A review is due at the next \`done\`; it starts beside the in-flight items, never pausing them."
fi
print_counts() { printf "${counts}\n" "review" "backlog review"; }

# Inside an open run the review tracker and its ceiling decide instead (the header): status 1 due, 0 not, 3 no run.
run_state="$(in_run_state backlog "$base" "$BT_RUN_JOURNAL")"
run_status=$?
[ "$run_status" -eq 2 ] && { echo "review: could not read the run journal ${BT_RUN_JOURNAL}" >&2; exit 2; }
# No origin/stage ref for the ceiling (in_run_state's landed_ref said so on stderr); outside a run it is never read.
[ "$run_status" -eq 4 ] && exit 2

if [ -n "$json" ]; then
  due=false
  if [ "$run_status" -eq 3 ]; then
    [ "${#reasons[@]}" -gt 0 ] || [ "${#intake[@]}" -gt 0 ] && due=true
  else
    [ "$run_status" -eq 1 ] || [ "${#intake[@]}" -gt 0 ] && due=true
  fi
  json_report "$due" "$base" "$done_since" "$in_flight"
  exit 0
fi

if [ "$run_status" -ne 3 ] && [ "${#intake[@]}" -eq 0 ]; then
  echo "$run_state"
  if [ "${#reasons[@]}" -gt 0 ]; then
    echo "review: what the review tracker weighs, since ${base} (none of it makes the review due by itself inside a run):"
    printf '  - %s\n' "${reasons[@]}"
  fi
  print_counts
  exit "$run_status"
fi

if [ "${#reasons[@]}" -eq 0 ] && [ "${#intake[@]}" -eq 0 ]; then
  echo "review: not due — nothing changed since the last backlog review or its answers (logged in ${base}); ${done_count} of ${BACKSTOP} stories done since."
  print_counts
  exit 0
fi
if [ "${#intake[@]}" -gt 0 ]; then
  echo "review: a design intake review is due (since ${base}, which logged the last backlog review or its answers):"
  printf '  - %s\n' "${intake[@]}"
  [ "${#reasons[@]}" -gt 0 ] && printf '  - %s\n' "${reasons[@]}"
  [ "$run_status" -ne 3 ] && echo "$run_state"
else
  echo "review: a backlog review is due (since ${base}, which logged the last backlog review or its answers):"
  printf '  - %s\n' "${reasons[@]}"
fi
print_counts
exit 1
