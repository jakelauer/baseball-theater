#!/usr/bin/env bash
# Write an entry to the verification ledger: one new file per entry, a ledger fragment,
# audit/<YYYY-MM-DD>/<stamp>-<ID>-<kind>.md in the backlog checkout (S156; the backlog repository since S294's cut,
# docs/v3/audit/ in a tree from before it). Its AUDIT.md is frozen.
#
# Story entries record exactly what a story's grader checked and the commit the
# story shipped in. Review entries record every backlog review pass; parity
# entries record every doc parity review pass (backlog rule 19).
#
#   scripts/audit.sh story S13                    # completion: grader + pnpm verify
#   scripts/audit.sh story S13 --reverify         # later re-run of a shipped story
#   scripts/audit.sh story S11 --backfill --commit c375ad5 --no-verify
#   scripts/audit.sh story S79 --design-match -    # UI story: owner's verdict on stdin
#   scripts/audit.sh design S60 --design-match -   # a verdict on its own, no grader run
#   scripts/audit.sh review --trigger "3 done since last review" \
#                    --since "S23, S21, S13" --verdict amended --findings "..."
#   scripts/audit.sh review --verdict continue --trigger manual --findings - --in-flight S9,S12
#   scripts/audit.sh parity --trigger "S40 inserted" --verdict amended --findings -
#   scripts/audit.sh answers backlog --review 2026-10-09 --commit 6a46b62 --answers -
#   scripts/audit.sh skip backlog --commit 5470524 --answers -   # owner: no review needed
#   scripts/audit.sh create S170 --title "…" --body-file f --reason "…"   # a new story's text (S164)
#   scripts/audit.sh create B140 --issue 140 --body-file f          # an accepted bug's fields block
#   scripts/audit.sh edit S158 --body-file f --reason "…"           # a story's new text, chained
#   scripts/audit.sh edit S158 --adopt --reason "<owner's words>"   # S165: record the owner's GitHub edit, post its Applied comment
#   (create|edit … --review: a review's record; refused, exit 1, for an item claimed in the run folder's claims/)
#   scripts/audit.sh migration S12 --issue 40 --base <sha> --body-file f [--rewrite-file d]
#   scripts/audit.sh apply                                          # send merged records to GitHub
#   scripts/audit.sh landed S293 --pr 912   # S293: the story's shipped commit reached stage through that PR
#   scripts/audit.sh run [--abandoned]   # S158: the open run's journal (runs/<run id>/run.json) as a run entry
#   scripts/audit.sh run --journal <backlog>/runs/ended/<id>.json   # re-record an ended run
#
# A run entry (S158) records a /run-backlog run: runs.ts summarizes the open run's journal, found through the resolver
# (scripts/lib/backlog-dir.sh backlog_run_state: the backlog checkout's runs/<run id>/run.json since S295, so it works
# the same from a worktree), its findings per pull request
# from the journal's `findings` events (each item's pre-PR review findings; owner, 2026-11-26: "Count
# pre-PR findings (Recommended)"; read from the journal, not GitHub), and the entry is read back through ledger.ts to set the next run's concurrency
# (`runs.ts concurrency`). The journal then moves to runs/ended/<run id>.json (`claims.ts run end`,
# under the claims lock), kept so review-debt.sh still sees its turn-cap hits, and the run's reports/ are deleted
# (owner, 2026-12-02: "Commit, prune at end (Recommended)"): in the backlog repository both are committed with the
# run entry, in one commit, whose parent still holds the reports (S295 AC 4). It refuses (exit 1, nothing written; `runs.ts check-end`) a run already recorded, a run with
# an item still in flight, and, so no run is judged without the one before it, any run while an ended
# run's entry is missing from the ledger. Before it writes, check-end also reads stage's CI runs since the
# run started through `gh api` (S281) and may wait about 30 minutes for them to settle, so the caller
# gives it a time limit above that (run-backlog step 6). --abandoned records a run the owner chose not to finish: its
# entry never counts, so it skips the in-flight and missing-entry checks. --journal re-records an ended
# run whose entry was never recorded, from its journal, which stays in runs/ended/; it
# refuses only while a run that started earlier lacks its entry, and is judged only against those (an
# abandoned run's journal is marked so there, and stays abandoned when re-recorded). A backlog
# review's --debt-json <file> (its saved `review-debt.sh --json`) lists the turn-cap hits it read, the
# only way such a hit stops making a review due (S158 AC 7).
#
# Story text (S164): GitHub owns each item's state; the repository records only its text, one-way.
# create, edit and migration write a text record (scripts/backlog-vault/text-records.ts renders it)
# without touching GitHub; `apply`, run on an up-to-date backlog checkout (pnpm backlog:pull) once the writer has
# pushed them, sends them (github.ts); in a tree from before S294's cut it ran on an up-to-date stage once the
# records' ledger pull request merged. `story` writes a snapshot (the newest text and `done`) before it runs
# the grader. No record path takes a status, label or milestone.
#
# An answers entry records the owner's answers to a review's questions and what
# was applied from them. Applying them is part of finishing that review, not new
# drift: the debt checks measure their drift events from the answers entry.
# A skip entry records the owner declining a review for a drift event (an
# owner-directed change, say): that event no longer makes the review due. Neither
# entry resets the count of stories done since the last review — only a review
# does (owner, 2026-11-03: "Skip notes should not reset the counter, they should
# just avoid incrementing it"), so a count already at the backstop stays due.
#
# Flags: --commit <sha> names the shipping commit; --no-verify skips the repo-wide
# pnpm verify for entries covered by another run; --findings - reads stdin, and for
# review/parity must hold the review's `query:` lines (pnpm backlog:search, S163);
# --in-flight <IDs> (review/parity; comma-separated, `S9,S12`) names the items being built
# while the review ran, whose notes it may not edit (S156 AC 13).
# --design-match <verdict|-> (rule 22, S81) pairs each capture in
# docs/v3/design-checks/<ID>/ with the ratified frame (or written amendment) under docs/v3/visual/ that governs it,
# or with each ratified frame its entry in that folder's frames.json names (owner, 2026-11-24: "Change the tool (Recommended)"),
# recording both SHA-256s and the owner's verdict, quoted. A story whose note has a
# `design:` list cannot be recorded as completed without it (backlog rule 22).
# `design <ID>` records such a verdict on its own, without running the grader (S84).
# --reverify runs today's grader in a temporary worktree at the story's shipping commit
# (scripts/lib/reverify.sh): a grader proves its own story, not the repo at HEAD (S84).
#
# Why fragments (S156; owner, 2026-11-20: "The goal is to enable agents to work in tandem on
# backlog items in a way that they don't conflict"): appending to one file made every two
# branches' entries conflict. Each entry is now a new file, so entries from any number of
# branches merge in any order. The fragment holds exactly the Markdown the entry would have
# appended (from its `## <date> — …` heading down); scripts/backlog-vault/ledger.ts, the one
# parser, reads AUDIT.md and then the fragments in stamp order. The stamp in the name is the
# entry's `Captured (UTC)` time without separators, so names sort in stamp order.
#
# Unlike a grader this DOES write to the working tree — that is its whole job.
# It never fabricates results: every check line in a story entry comes from a
# real grader run captured here. A story is not done until its completion entry is pushed to the backlog
# repository after the code commit, and its landed entry names the merged pull request (owner, 2026-12-02: "Yes,
# both (Recommended)").
#
# Prints a commit-message summary block to stdout on completion.
#
# Where the records go (S293; scripts/lib/backlog-dir.sh): since S294's cut the backlog checkout's (the separate
# layout below); in a tree from before it ("today's layout" in S293's words) docs/v3/AUDIT.md and docs/v3/audit/ in
# the product tree, and the entry shipped in the product commit with the code. In the separate
# layout the backlog checkout's AUDIT.md and audit/, and every writer ends by committing its entry there with
# `pnpm backlog:commit` (scripts/backlog-vault/commit.ts), which pushes to the backlog repository's origin/main.
# There, before writing, a writer refuses when the backlog tools differ from origin/stage's (commit.ts guard), and:
#   - `story` refuses a dirty product tree (the code is committed first), and its completion entry names the product
#     commit it shipped in (`| Shipped in |`, the full sha), its branch and `| Product repo |` (read from the product
#     checkout's origin, never hard-coded), since the backlog commit that adds it is not a product commit; a fix
#     round's newer entry names its new commit, and the newest entry wins;
#   - review, parity, answers and skip entries carry `| Product commit |`, the product HEAD they read, which the debt
#     scripts measure product drift from (S293 AC 7);
#   - a failed completion or backfill run (grader or pnpm verify) commits nothing to the backlog: its entry is moved
#     out to $TMPDIR and the path printed, so a failed entry never counts as done there;
#   - answers and skip `--commit <sha>` must name a product commit in HEAD (the entry's Product commit is the HEAD it
#     read), or a records-only commit in the backlog checkout;
#   - `landed S<N> --pr <n>` proves the shipped commit reached origin/stage through that merged pull request, whose
#     merge commit contains it (the owner's done proof, 2026-12-02: "Yes, both (Recommended)": a completion entry plus
#     a landed entry naming the merged pull request), read through github.ts (REST); a bug (B<N>) has no completion
#     entry, so it is refused;
#   - `apply` runs on an up-to-date backlog checkout (its origin/main, after pnpm backlog:pull; records there have no
#     pull request), sending what it holds.
# A BT_AUDIT_LEDGER outside the backlog checkout's top folder (beside AUDIT.md; a test's or a copy's ledger elsewhere)
# is written as in today's layout, even with a backlog checkout present (backlog_for_ledger), so it never reaches the
# real backlog. Graders run without the resolver's answers in their environment (backlog_grader_env), so their tests'
# fixtures can't inherit them.
# With no records found at all, every writer refuses (pnpm backlog:clone makes the checkout).

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/backlog-dir.sh
source scripts/lib/backlog-dir.sh
backlog_resolve
# Overridable for a separate backlog + ledger (scripts/lib/backlog-dir.sh); the resolver sets it in the separate layout.
LEDGER="${BT_AUDIT_LEDGER:-docs/v3/AUDIT.md}"
# A ledger outside the backlog checkout's top folder is read as today's layout reads it (backlog_for_ledger).
backlog_for_ledger "$LEDGER"
# In the separate layout, by its real path (a symlinked .backlog, say), as the resolver names the checkout, so each
# entry's path is one commit.ts can name relative to it.
if [ "$BT_BACKLOG_LAYOUT" = separate ]; then
  LEDGER="$(cd "$(dirname "$LEDGER")" && pwd -P)/$(basename "$LEDGER")"
fi
# Where new entries go: beside the ledger, in the folder named for it in lower case
# (ledger.ts fragmentsDirFor and reverify.sh shipping_commit derive it the same way).
FRAGMENTS="$(dirname "$LEDGER")/$(basename "$LEDGER" .md | tr '[:upper:]' '[:lower:]')"
# Rule 22 inputs, overridable for tests (scripts/backlog-vault/audit-design-match.test.ts).
STORIES_DIR="${BT_AUDIT_STORIES:-docs/v3/backlog/stories}"
CHECKS_DIR="${BT_AUDIT_DESIGN_CHECKS:-docs/v3/design-checks}"
VISUAL_DIR="${BT_AUDIT_VISUAL:-docs/v3/visual}"
GRADERS_DIR="${BT_AUDIT_GRADERS:-scripts}"
# Every ledger date is the UTC date (B948, #948; owner, 2026-12-03: "use UTC always"): an entry's heading, its
# audit/<date>/ folder and its `Captured (UTC)` stamp. new_fragment resets TODAY to its stamp's date, so an entry
# whose run crosses UTC midnight (a story's grader and pnpm verify) still carries one date.
TODAY="$(date -u +"%Y-%m-%d")"
HEAD_SHA="$(git rev-parse --short HEAD)"

if [ -n "$(git status --porcelain)" ]; then
  TREE="dirty"
else
  TREE="clean"
fi

usage() {
  sed -n '2,66p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

if [ "$BT_BACKLOG_LAYOUT" = none ] && [ -z "${BT_AUDIT_LEDGER:-}" ]; then
  echo "audit: no backlog records found (no BT_BACKLOG_DIR or .backlog holding AUDIT.md, and no docs/v3/AUDIT.md), so nothing is written: run pnpm backlog:clone" >&2
  exit 2
fi
if [ ! -f "$LEDGER" ]; then
  echo "audit: $LEDGER missing — the frozen ledger its fragments continue" >&2
  exit 2
fi

# Everything below the marker is entries, newest last; a ledger without it isn't one audit.sh wrote.
MARKER="<!-- entries below; newest last; appended by scripts/audit.sh -->"
grep -qF "$MARKER" "$LEDGER" || {
  echo "audit: $LEDGER has no entries marker" >&2
  exit 2
}

# new_fragment <ID> <kind> — set FRAG to the path of a new ledger fragment for an entry
# captured now, STAMP to its capture time (the entry's `Captured (UTC)` row, so the name and the
# row agree), TODAY to the stamp's date (the entry's heading, so heading and folder agree), and FRAG_TMP to the file the entry is written to first: `.<name>.<pid>.tmp` beside
# it, a dot name ledger.ts never reads. finish_fragment then links it into place, so an
# interrupted run never leaves a half-written or empty fragment (ledger.ts would refuse it and
# every reader of the ledger would fail), only a dot file. If the name is taken (two entries for
# one ID and kind within one second) it waits for the next second rather than overwrite one.
FRAG_TMP=""
# PENDING_RECORDS: in the separate layout, the entries a story run has written into the shared backlog checkout, kept
# until the commit helper has run (its snapshot, then its completion entry). An interrupted run (Ctrl-C during the
# grader or pnpm verify) removes them, so no other worktree reads an uncommitted `done`; a path already in the backlog's
# HEAD (committed, only the push failed) is never removed. Once the commit helper has run, its messages say where each
# entry stands: one it could not commit stays, named, until pnpm backlog:commit takes it or the next run of the story
# removes it (story mode, before it writes). INT and TERM exit through the EXIT trap, which also removes the run's
# grader and verify logs.
PENDING_RECORDS=()
audit_cleanup() {
  local p
  rm -f "${FRAG_TMP:-}" "${FRAG_TMP:+${FRAG_TMP%.tmp}.new.tmp}" "${ADOPT_TMP:-}" "${grader_log:-}" "${verify_log:-}" "${snap_body:-}"
  for p in ${PENDING_RECORDS[@]+"${PENDING_RECORDS[@]}"}; do
    backlog_in_head "$p" || rm -f "$p"
  done
}
trap audit_cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# backlog_in_head <path> — whether a record path is in the records' repository's HEAD (committed there).
backlog_in_head() { git -C "$BT_BACKLOG_GIT" cat-file -e "HEAD:$(backlog_rel "$1")" 2>/dev/null; }
new_fragment() {
  FRAG_ID="$1"
  FRAG_KIND="$2"
  while :; do
    STAMP="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
    FRAG="${FRAGMENTS}/${STAMP%%T*}/${STAMP//[-:]/}-${FRAG_ID}-${FRAG_KIND}.md"
    [ -e "$FRAG" ] || break
    sleep 1
  done
  TODAY="${STAMP%%T*}"
  mkdir -p "$(dirname "$FRAG")" || return 1
  FRAG_TMP="$(dirname "$FRAG")/.$(basename "$FRAG").$$.tmp"
  : >"$FRAG_TMP" || return 1
}

# finish_fragment — put the written entry in place: a hard link to FRAG, which fails rather than
# overwrite when another run took that name since new_fragment, then the temp file goes. On a
# taken name it moves to the next second's stamp, rewriting the entry's `Captured (UTC)` row to
# match, and tries again.
finish_fragment() {
  local old
  until ln "$FRAG_TMP" "$FRAG" 2>/dev/null; do
    if [ ! -e "$FRAG" ]; then
      echo "audit: could not write ${FRAG}" >&2
      return 1
    fi
    old="$STAMP"
    sleep 1
    STAMP="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
    FRAG="${FRAGMENTS}/${STAMP%%T*}/${STAMP//[-:]/}-${FRAG_ID}-${FRAG_KIND}.md"
    mkdir -p "$(dirname "$FRAG")" || return 1
    sed "s/| Captured (UTC) | \`${old}\` |/| Captured (UTC) | \`${STAMP}\` |/" "$FRAG_TMP" >"${FRAG_TMP%.tmp}.new.tmp" &&
      mv "${FRAG_TMP%.tmp}.new.tmp" "$FRAG_TMP" || return 1
  done
  rm -f "$FRAG_TMP"
  FRAG_TMP=""
}

# review_exists <heading regex> — whether any ledger entry (AUDIT.md or a fragment) has that heading.
review_exists() {
  grep -qE "$1" "$LEDGER" && return 0
  [ -d "$FRAGMENTS" ] && grep -rqE --exclude='.*' "$1" "$FRAGMENTS"
}

read_arg() { # read_arg <value> — "-" means stdin
  if [ "$1" = "-" ]; then cat; else printf '%s' "$1"; fi
}

# shellcheck source=lib/reverify.sh
source "$(dirname "$0")/lib/reverify.sh"

# design_match_rows <ID> — one table row per (capture, reference) pair in CHECKS_DIR/<ID>/, each
# capture paired with the ratified reference that governs its name under VISUAL_DIR; exits 2 if
# any pairing fails. The reference comes from scripts/backlog-vault/design-reference.ts, the same
# code `pnpm design:review` (e2e/design-review.ts) uses, so the pair is the one the owner judged: an
# amendment frame wins over the original, and a written amendment that overrides the frame wins over
# both, in which case the row names the amendment file and its hash, never the frame it supersedes.
# A capture named in CHECKS_DIR/<ID>/frames.json is paired with every ratified frame its entry lists
# instead, one row each (owner, 2026-11-24: "Change the tool (Recommended)"); an unmapped name must
# resolve to exactly one reference.
design_match_rows() {
  local id="$1" captures cap name refs ref fsum csum
  captures="$(ls "${CHECKS_DIR}/${id}"/*.png 2>/dev/null || true)"
  if [ -z "$captures" ]; then
    echo "audit: no captures in ${CHECKS_DIR}/${id}/ (run pnpm design:capture ${id})" >&2
    exit 2
  fi
  for cap in $captures; do
    name="$(basename "$cap")"
    refs="$(node scripts/backlog-vault/design-reference.ts "$VISUAL_DIR" "$name" "${CHECKS_DIR}/${id}")" || exit 2
    csum="$(shasum -a 256 "$cap" | cut -d' ' -f1)"
    while IFS= read -r ref; do
      fsum="$(shasum -a 256 "$ref" | cut -d' ' -f1)"
      printf '| `%s` | `%s` | `%s` | `%s` |\n' "$ref" "$fsum" "$cap" "$csum"
    done <<<"$refs"
  done
}

# design_match_section <rows> <verdict> — the ledger section both modes write.
design_match_section() {
  echo
  echo "**Design match (rule 22)** — the owner compared each capture with the ratified frame or written amendment that governs it"
  echo
  echo "| Ratified frame or amendment | SHA-256 | Capture | SHA-256 |"
  echo "|---|---|---|---|"
  printf '%s' "$1"
  echo
  echo "Owner: \"$(printf '%s' "$2" | tr '\n' ' ' | sed 's/[[:space:]]*$//')\""
}

MODE="${1:-}"
shift || usage

case "$MODE" in
  story) ;;
  design) ;;
  review) ;;
  parity) ;;
  answers) ;;
  skip) ;;
  create) ;;
  edit) ;;
  migration) ;;
  apply) ;;
  run) ;;
  landed) ;;
  *) usage ;;
esac

# --- the separate layout (S293) -----------------------------------------------------
SEPARATE=""
[ "$BT_BACKLOG_LAYOUT" = separate ] && SEPARATE=1
# The product HEAD in full, for the rows that name it there.
HEAD_FULL="$(git rev-parse HEAD)"
# product_repo — `<owner>/<repo>` from the product checkout's origin (never hard-coded), through the one URL
# normaliser (backlog-dir.sh _bt_origin, its host dropped), so an SSH origin with a port reads as an HTTPS one does.
product_repo() { _bt_origin . | sed 's#^[^/]*/##'; }
# backlog_commit <message> <path>… — in the separate layout, commit and push the written entries to the backlog
# repository (pnpm backlog:commit); in today's layout nothing, since they ship in the product commit with the code.
# When it fails, each path says what state it was left in (commit.ts printed why): set aside (gone from the
# checkout), committed but not pushed (in its HEAD), or not committed at all.
backlog_commit() {
  [ -n "$SEPARATE" ] || return 0
  local msg="$1" p
  shift
  node scripts/backlog-vault/commit.ts --message "$msg" -- "$@" && return 0
  for p in "$@"; do
    if [ ! -e "$p" ]; then
      echo "audit: ${p} was set aside on a set-aside/ branch: bring it back as the message above says, or fix the cause and run audit.sh again" >&2
    elif backlog_in_head "$p"; then
      echo "audit: ${p} is committed in the backlog checkout but not pushed: commit.ts's message above says what blocks the push; once that is fixed," \
        "pnpm backlog:commit pushes it (don't run audit.sh again, which would write a second entry)" >&2
    else
      if [ "$MODE" = story ] && [ "${LABEL:-}" = completion ]; then
        # A completion run removes an earlier run's uncommitted snapshot and completion entry before it writes (COR-N3),
        # so a rerun is safe; --reverify and --backfill entries are not removed, so for them a rerun writes a second.
        echo "audit: wrote ${p} but could not commit it to the backlog checkout: pnpm backlog:commit --message … -- ${p}," \
          "or run audit.sh story again, which removes it first" >&2
      else
        echo "audit: wrote ${p} but could not commit it to the backlog checkout: pnpm backlog:commit --message … -- ${p}" \
          "(don't run audit.sh again, which would write a second entry)" >&2
      fi
    fi
  done
  return 1
}
# applied_in <sha> — the `Applied in` / `Change` row's value for answers and skip `--commit`. In the separate layout the
# entry's Product commit is the HEAD it reads, so a product commit must be in HEAD (S293); a commit found only in the
# backlog checkout (a records-only change, an audit.sh edit's commit) is named from there; one in neither is refused.
applied_in() {
  local c="$1"
  if [ -z "$SEPARATE" ]; then
    printf '`%s` — %s' "$(git rev-parse --short "$c")" "$(git log -1 --format=%s "$c")"
    return 0
  fi
  if git rev-parse --verify --quiet "${c}^{commit}" >/dev/null; then
    git merge-base --is-ancestor "$c" HEAD ||
      { echo "audit: ${c} is not in this checkout's HEAD; run audit.sh from a checkout that has the change (its Product commit is the HEAD it reads)" >&2; return 2; }
    printf '`%s` — %s' "$(git rev-parse --short "$c")" "$(git log -1 --format=%s "$c")"
  elif git -C "$BT_BACKLOG_GIT" rev-parse --verify --quiet "${c}^{commit}" >/dev/null; then
    printf '`%s` — %s' "$(git -C "$BT_BACKLOG_GIT" rev-parse --short "$c")" "$(git -C "$BT_BACKLOG_GIT" log -1 --format=%s "$c")"
  else
    echo "audit: ${c} is in neither the product checkout nor the backlog checkout (git fetch origin, or pnpm backlog:pull)" >&2
    return 2
  fi
}
# shown_path <path> — a record path as an entry names it: relative to the backlog checkout in the separate layout,
# product-relative today, as before.
shown_path() { if [ -n "$SEPARATE" ]; then printf '%s' "${1#"${BT_BACKLOG_ROOT}/"}"; else printf '%s' "$1"; fi; }
# Writers refuse a backlog tool version other than origin/stage's (commit.ts guard; S293 AC 8).
if [ -n "$SEPARATE" ] && [ "$MODE" != apply ]; then
  node scripts/backlog-vault/commit.ts guard || exit 2
fi

RECORDS=scripts/backlog-vault/text-records.ts

# write_record <kind> <ID> <render flags…> — one text record, rendered by text-records.ts from the
# flags (its body from --body-file), written through new_fragment/finish_fragment like every entry.
write_record() {
  local kind="$1" id="$2"
  shift 2
  new_fragment "$id" "$kind" || return 1
  node "$RECORDS" render "$kind" "$id" --stamp "$STAMP" --date "$TODAY" --head "${HEAD_SHA} (tree ${TREE})" "$@" >"$FRAG_TMP" || return 1
  finish_fragment || return 1
}

# --- create / edit / migration (S164) ---------------------------------------------
if [ "$MODE" = "create" ] || [ "$MODE" = "edit" ] || [ "$MODE" = "migration" ]; then
  ID="${1:-}"
  [[ "$ID" =~ ^[SB][1-9][0-9]*$ ]] || { echo "audit: ${MODE} needs a story or bug ID (S170, B140; no leading zero)" >&2; exit 2; }
  shift
  BODY_FILE="" REASON="" TITLE_ARG="" ISSUE="" BASE_ARG="" REWRITE="" STAGE="" ADOPT="" BY_REVIEW=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --body-file) BODY_FILE="${2:-}"; shift 2 || usage ;;
      --adopt) ADOPT=1; shift ;;
      --review) BY_REVIEW=1; shift ;;
      --reason) REASON="$(read_arg "${2:-}")"; shift 2 || usage ;;
      --title) TITLE_ARG="${2:-}"; shift 2 || usage ;;
      --issue) ISSUE="${2:-}"; shift 2 || usage ;;
      --base) BASE_ARG="${2:-}"; shift 2 || usage ;;
      --stage) STAGE="${2:-}"; shift 2 || usage ;;
      --rewrite-file) REWRITE="${2:-}"; shift 2 || usage ;;
      --status | --label | --milestone) echo "audit: GitHub owns state; change it with github.ts status|label|milestone, never a record (S164)" >&2; exit 2 ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  # S165: a review running beside in-flight items never records text for one of them; its finding goes
  # to the overseer instead. The claims live in the current run folder's claims/ (claims.ts; backlog_run_state).
  if [ -n "$BY_REVIEW" ]; then
    backlog_run_state || { echo "audit: could not read the run state" >&2; exit 2; }
    if [ -f "${BT_RUN_CLAIMS}/${ID}.json" ]; then
      echo "audit: ${ID} is in flight (claimed in ${BT_RUN_CLAIMS}/): a review never records its text; pass the finding to the overseer" >&2
      exit 1
    fi
  fi
  # S165: --adopt records the live body (a bug's live fields block) GitHub holds now, an edit the owner
  # made there, as an edit chained from the newest record; its Applied comment is posted after. That
  # comment is the one GitHub write recording ever makes, so run an adopt on its own branch and open its
  # record as a docs-only pull request at once: other pull requests' live checks clear once it merges.
  if [ -n "$ADOPT" ]; then
    [ "$MODE" = "edit" ] || { echo "audit: --adopt is an edit's (audit.sh edit <ID> --adopt --reason <the owner's words>)" >&2; exit 2; }
    [ -z "$BODY_FILE" ] || { echo "audit: --adopt takes the body from GitHub, not --body-file" >&2; exit 2; }
    [ -n "$REASON" ] || { echo "audit: edit --adopt needs --reason quoting the owner" >&2; exit 2; }
    BODY_FILE="$(mktemp "${TMPDIR:-/tmp}/audit-${ID}-adopt.XXXXXX")"
    ADOPT_TMP="$BODY_FILE" # removed by the EXIT trap
    ISSUE="$(node scripts/backlog-vault/github.ts adopt-body "$ID" --out "$BODY_FILE")" || exit 2
  fi
  [ -f "$BODY_FILE" ] || { echo "audit: ${MODE} needs --body-file <file> holding the text" >&2; exit 2; }
  [ -z "$ISSUE" ] || [[ "$ISSUE" =~ ^[0-9]+$ ]] || { echo "audit: --issue takes an issue number" >&2; exit 2; }
  flags=(--body-file "$BODY_FILE")
  [ -n "$ISSUE" ] && flags+=(--issue "$ISSUE")
  [ -n "$REASON" ] && flags+=(--reason "$REASON")
  [ -n "$TITLE_ARG" ] && flags+=(--title "$TITLE_ARG")
  [ -n "$BASE_ARG" ] && flags+=(--base "$(git rev-parse --short "$BASE_ARG")")
  [ -n "$STAGE" ] && flags+=(--base "$(git rev-parse --short "$STAGE")" --base-label stage)
  [ -n "$REWRITE" ] && flags+=(--rewrite-file "$REWRITE")
  existing="$(node "$RECORDS" newest "$ID" --field file 2>/dev/null || true)"
  # A bug's record holds its fields block alone (create and edit alike): the symptoms are its issue's,
  # written by whoever filed it, and never recorded.
  if [[ "$ID" == B* ]] && [ "$MODE" != "migration" ]; then
    fields_only="$(mktemp "${TMPDIR:-/tmp}/audit-${ID}-fields.XXXXXX")"
    node "$RECORDS" fields "$BODY_FILE" "$ID" >"$fields_only" || exit 2
    [ -s "$fields_only" ] || { echo "audit: ${BODY_FILE} holds no ### Backlog fields section" >&2; exit 2; }
    flags[1]="$fields_only"
  fi
  case "$MODE" in
    create)
      [ -z "$existing" ] || { echo "audit: ${ID} is already recorded (${existing}); change its text with audit.sh edit" >&2; exit 2; }
      if [[ "$ID" == B* ]]; then
        [ -n "$ISSUE" ] || { echo "audit: create ${ID} records an accepted bug's fields block: --issue <n> is required" >&2; exit 2; }
      else
        [ -n "$TITLE_ARG" ] || { echo "audit: create ${ID} needs --title (its issue is titled '${ID}: <title>')" >&2; exit 2; }
        [ -n "$REASON" ] || { echo "audit: create needs --reason" >&2; exit 2; }
        # A new story's ID must be free: no trusted issue (the cache), no record here, no fragment on stage.
        # (A copy of audit.sh without github.ts beside it, as L13's merge-safety test makes, checks the records alone.)
        if [ -f scripts/backlog-vault/github.ts ]; then
          node scripts/backlog-vault/github.ts taken "$ID" ${ISSUE:+--issue "$ISSUE"} >/dev/null || exit 2
        fi
      fi
      ;;
    edit)
      [ -n "$existing" ] || { echo "audit: ${ID} has no text record to edit (audit.sh create, or pnpm backlog:migrate)" >&2; exit 2; }
      [ -n "$REASON" ] || { echo "audit: edit needs --reason" >&2; exit 2; }
      problems="$(node "$RECORDS" newest "$ID" --field problems)"
      [ -z "$problems" ] || { echo "audit: ${ID}'s records are inconsistent; fix them first:" >&2; echo "$problems" >&2; exit 2; }
      from="$(node "$RECORDS" newest "$ID" --field hash)"
      [ "$(shasum -a 256 <"${flags[1]}" | cut -d' ' -f1)" != "$from" ] || { echo "audit: ${BODY_FILE} is ${ID}'s text already; nothing to record" >&2; exit 2; }
      flags+=(--from "$from")
      [ -n "$ISSUE" ] || { ISSUE="$(node "$RECORDS" newest "$ID" --field issue)"; [ -n "$ISSUE" ] && flags+=(--issue "$ISSUE"); }
      ;;
    migration)
      [ -n "$ISSUE" ] || { echo "audit: migration needs --issue <n>" >&2; exit 2; }
      [ -n "$BASE_ARG" ] || [ -n "$STAGE" ] || { echo "audit: migration needs --base <the commit the notes were read from>" >&2; exit 2; }
      ;;
  esac
  # A story's text must carry a fields block that parses (an accepted bug's is the block itself).
  node "$RECORDS" fields "${flags[1]}" "$ID" >/dev/null || { echo "audit: ${ID}'s text has no parsable ### Backlog fields block" >&2; exit 2; }
  write_record "$MODE" "$ID" "${flags[@]}" || exit 2
  echo "audit ${ID}: recorded its ${MODE} in ${FRAG}"
  if ! backlog_commit "${ID}: ${MODE}" "$FRAG"; then
    # The adopted edit is recorded; its Applied comment is posted once the record is committed and pushed.
    # Set aside (no longer in the checkout), the edit is redone by a rerun of the adopt, which posts its comment itself.
    if [ -n "$ADOPT" ]; then
      if [ ! -e "$FRAG" ]; then
        echo "audit: once it is pushed, post its Applied comment: node scripts/backlog-vault/github.ts applied ${ID} ${FRAG}" \
          "(a rerun of audit.sh edit --adopt posts it itself)" >&2
      else
        echo "audit: once it is pushed, post its Applied comment: node scripts/backlog-vault/github.ts applied ${ID} ${FRAG}" >&2
      fi
    fi
    exit 2
  fi
  if [ -n "$ADOPT" ]; then
    node scripts/backlog-vault/github.ts applied "$ID" "$FRAG" || {
      echo "audit: ${FRAG} is recorded, but its Applied comment wasn't posted: node scripts/backlog-vault/github.ts applied ${ID} ${FRAG}" >&2
      exit 2
    }
  fi
  exit 0
fi

# --- apply (S164) ------------------------------------------------------------------
# Sends each recorded create and edit GitHub doesn't have yet (github.ts apply), on an up-to-date
# stage: the records are applied only once their ledger pull request merged. In the separate layout
# (S293) on an up-to-date backlog checkout (its origin/main), whose records have no pull request.
if [ "$MODE" = "apply" ]; then
  # The records sent are the ones in this tree, so they must be exactly what merged: no changed or
  # untracked fragment under the records folder (a change elsewhere sends nothing, so it doesn't block). Asked of the
  # records' repository (S293): docs/v3/audit on origin/stage today, the backlog checkout's audit/ on origin/main.
  RECORDS_REL="$(backlog_rel "$BT_BACKLOG_RECORDS")"
  if [ -n "$(git -C "$BT_BACKLOG_GIT" status --porcelain -- "$RECORDS_REL")" ]; then
    echo "audit: apply needs a clean tree under ${RECORDS_REL} (commit or discard the record changes first)" >&2
    exit 2
  fi
  if [ -z "${BT_APPLY_ANY_HEAD:-}" ]; then
    git -C "$BT_BACKLOG_GIT" fetch -q origin || { echo "audit: apply could not fetch origin, so it can't tell whether ${BT_BACKLOG_MAIN_REF#origin/} is up to date" >&2; exit 2; }
    if [ "$(git -C "$BT_BACKLOG_GIT" rev-parse HEAD)" != "$(git -C "$BT_BACKLOG_GIT" rev-parse "$BT_BACKLOG_MAIN_REF" 2>/dev/null)" ]; then
      if [ -n "$SEPARATE" ]; then
        echo "audit: apply runs on an up-to-date backlog checkout (pnpm backlog:pull, then push any waiting records with pnpm backlog:commit)" >&2
      else
        echo "audit: apply runs on an up-to-date stage (git switch stage && git merge --ff-only origin/stage)" >&2
      fi
      exit 2
    fi
  fi
  node scripts/backlog-vault/github.ts apply
  exit $?
fi

# --- landed (S293) ---------------------------------------------------------------
# Proof a story reached stage: its shipped commit (shipping_commit: the completion entry's `Shipped in`, or the
# commit that added it in today's layout) is an ancestor of origin/stage in the product checkout, and the pull
# request named is merged (github.ts merged-pr, REST through gh) with a merge commit that contains
# it. The owner's done proof, 2026-12-02: "Yes, both (Recommended)", a completion entry plus a
# landed entry naming the merged pull request. A landed entry is no completion: it moves no review
# count, As of line or run summary (ledger.ts). A bug has no completion entry, so
# `landed B<N>` is refused; its issue closes when its fix merges, as before.
if [ "$MODE" = "landed" ]; then
  ID="${1:-}"
  shift || usage
  [[ "$ID" =~ ^B[0-9]+$ ]] && { echo "audit: ${ID} is a bug: a bug has no completion entry, so it records no landed entry (its fix's merge closes its issue)" >&2; exit 2; }
  [[ "$ID" =~ ^S[1-9][0-9]*$ ]] || { echo "audit: landed needs a story ID (S293)" >&2; exit 2; }
  PR=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --pr) PR="${2:-}"; shift 2 || usage ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  [[ "$PR" =~ ^[0-9]+$ ]] || { echo "audit: landed needs --pr <the pull request's number>" >&2; exit 2; }
  SHIP="$(shipping_commit "$LEDGER" "$ID")" || exit 2
  [ -n "$SHIP" ] || { echo "audit: ${ID} has no completion entry in ${LEDGER}, so no shipped commit to prove landed" >&2; exit 2; }
  SHIP_FULL="$(git rev-parse "${SHIP}^{commit}" 2>/dev/null)" || { echo "audit: ${ID}'s shipped commit ${SHIP} is not in this checkout (git fetch origin)" >&2; exit 2; }
  STAGE_REF="${BT_STAGE_REF:-origin/stage}"
  if [ -z "${BT_STAGE_REF:-}" ]; then
    git fetch -q --no-tags origin +refs/heads/stage:refs/remotes/origin/stage 2>/dev/null ||
      echo "audit: could not fetch origin/stage, so the last fetch is read (it may be stale)" >&2
  fi
  git merge-base --is-ancestor "$SHIP_FULL" "$STAGE_REF" 2>/dev/null ||
    { echo "audit: ${ID}'s shipped commit ${SHIP} is not on ${STAGE_REF}: it hasn't landed (merge its pull request first)" >&2; exit 1; }
  MERGE="$(node scripts/backlog-vault/github.ts merged-pr "$PR")" || exit 1
  # The pull request named must be the one that carried it: its merge commit contains the shipped commit.
  git cat-file -e "${MERGE}^{commit}" 2>/dev/null ||
    { echo "audit: #${PR}'s merge commit ${MERGE} is not in this checkout (git fetch origin)" >&2; exit 2; }
  git merge-base --is-ancestor "$SHIP_FULL" "$MERGE" ||
    { echo "audit: #${PR}'s merge commit ${MERGE} doesn't contain ${ID}'s shipped commit ${SHIP}: name the pull request that merged it" >&2; exit 1; }
  new_fragment "$ID" landed || exit 2
  {
    echo "## ${TODAY} — ${ID} landed"
    echo
    echo "| | |"
    echo "|---|---|"
    echo "| Entry | the shipped commit reached stage through a merged pull request (S293) — not a completion |"
    echo "| Captured (UTC) | \`${STAMP}\` |"
    echo "| Shipped in | \`${SHIP_FULL}\` |"
    echo "| Pull request | #${PR} |"
    echo "| Merge commit | \`${MERGE}\` |"
    echo "| Product repo | $(product_repo) |"
    echo "| HEAD at capture | \`${HEAD_SHA}\` (tree ${TREE}) |"
  } >"$FRAG_TMP"
  finish_fragment || exit 2
  echo "audit ${ID}: landed through #${PR} (${MERGE}), written to ${FRAG}"
  backlog_commit "${ID}: landed (#${PR})" "$FRAG" || exit 2
  exit 0
fi

# --- design --------------------------------------------------------------------
# A design-match verdict on its own (S84): no grader run, and not a completion — the
# heading "— <ID> design match" is not one the debt counters read as "completed".
if [ "$MODE" = "design" ]; then
  ID="${1:-}"
  [ -n "$ID" ] || usage
  shift
  DESIGN_MATCH=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --design-match) DESIGN_MATCH="$(read_arg "${2:-}")"; shift 2 || usage ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  [ -n "$DESIGN_MATCH" ] || { echo "audit: design needs --design-match <verdict|->" >&2; exit 2; }
  rows="$(design_match_rows "$ID")" || exit 2
  new_fragment "$ID" design || exit 2
  {
    echo "## ${TODAY} — ${ID} design match"
    echo
    echo "| | |"
    echo "|---|---|"
    echo "| Entry | design match only — no grader run; not a completion |"
    echo "| Captured (UTC) | \`${STAMP}\` |"
    echo "| HEAD at capture | \`${HEAD_SHA}\` (tree ${TREE}) |"
    design_match_section "$rows" "$DESIGN_MATCH"
  } >"$FRAG_TMP"
  finish_fragment || exit 2
  echo "audit ${ID}: design match written to ${FRAG}"
  backlog_commit "${ID}: design match" "$FRAG" || exit 2
  exit 0
fi

# --- story ---------------------------------------------------------------------
if [ "$MODE" = "story" ]; then
  ID="${1:-}"
  [ -n "$ID" ] || usage
  shift

  LABEL="completion"
  COMMIT=""
  RUN_VERIFY=1
  DESIGN_MATCH=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --design-match) DESIGN_MATCH="$(read_arg "${2:-}")"; shift 2 || usage ;;
      --reverify) LABEL="reverify"; shift ;;
      --backfill) LABEL="backfill"; shift ;;
      --no-verify) RUN_VERIFY=0; shift ;;
      --commit) COMMIT="${2:-}"; shift 2 || usage ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done

  if [ "$LABEL" = "reverify" ] && [ -n "$DESIGN_MATCH" ]; then
    echo "audit: record a design verdict with 'audit.sh design ${ID} --design-match', not with --reverify (S84)" >&2
    exit 2
  fi

  # S293 AC 4: in the separate layout the entry names the product commit it shipped in, so the code is committed first.
  if [ -n "$SEPARATE" ] && [ "$LABEL" = "completion" ] && [ "$TREE" = dirty ]; then
    echo "audit: the product tree is dirty: commit ${ID}'s code first, then run audit.sh story ${ID} (its entry names the product commit it shipped in)" >&2
    exit 2
  fi

  GRADER="${GRADERS_DIR}/verify-${ID}.sh"
  if [ ! -x "$GRADER" ]; then
    echo "audit: $GRADER missing or not executable" >&2
    exit 2
  fi

  # Rule 22: a UI story (a `design:` list in its note) is done only on the owner's
  # verdict on its captures. A story whose match AC says "none" is exempt.
  # The note sits in its status folder (`stories/<status>/S<N>.md`, scripts/backlog-vault/vault.ts
  # storyNotePath), which moves as the story is finished, so it is found by name; a flat
  # `stories/S<N>.md` (the layout before 2026-11-17, and the tests' BT_AUDIT_STORIES) is found too.
  NOTE="$(find "$STORIES_DIR" -maxdepth 2 -type f -name "${ID}.md" 2>/dev/null | sort | head -n 1)"
  needs_match=0
  # Since S164 the story's text is its newest text record: a `design` list in its fields block.
  if [ ! -f "$NOTE" ] && [ -n "$(node "$RECORDS" newest "$ID" --field design 2>/dev/null)" ] &&
    ! node "$RECORDS" newest "$ID" 2>/dev/null | grep -qF 'Design match (rule 22): none'; then
    needs_match=1
  fi
  if [ -f "$NOTE" ] && awk '/^---$/{n++;next} n==1' "$NOTE" | grep -qE '^design:$' &&
    ! grep -qF 'Design match (rule 22): none' "$NOTE"; then
    needs_match=1
  fi
  if [ "$LABEL" = "completion" ] && [ "$needs_match" -eq 1 ] && [ -z "$DESIGN_MATCH" ]; then
    echo "audit: ${ID} builds a ratified design; record the owner's verdict with --design-match (backlog rule 22)" >&2
    exit 2
  fi

  # Pair each capture with the one ratified frame of the same name.
  match_rows=""
  if [ -n "$DESIGN_MATCH" ]; then
    match_rows="$(design_match_rows "$ID")" || exit 2
  fi

  # The story's title: its note's frontmatter `title` (the notes are the backlog since S156
  # retired the generated backlog view).
  TITLE=""
  if [ -f "$NOTE" ]; then
    TITLE="$(awk '/^---$/{n++;next} n==1 && /^title: /{sub(/^title: /,""); print; exit}' "$NOTE" |
      sed -E 's/^"(.*)"$/\1/; s/^'"'"'(.*)'"'"'$/\1/; s/[[:space:]]*$//')"
  fi
  [ -n "$TITLE" ] || TITLE="$(node "$RECORDS" newest "$ID" --field title 2>/dev/null || true)"
  [ -n "$TITLE" ] || TITLE="(title not found in ${ID}'s note or text records)"

  grader_log="$(mktemp "${TMPDIR:-/tmp}/audit-${ID}-grader.XXXXXX")"
  verify_log="$(mktemp "${TMPDIR:-/tmp}/audit-${ID}-verify.XXXXXX")"

  if [ "$LABEL" = "reverify" ]; then
    SHIP="$(shipping_commit "$LEDGER" "$ID")"
    if [ -z "$SHIP" ]; then
      echo "audit: ${ID} has no completion entry in ${LEDGER}, so no shipping commit to re-verify at" >&2
      exit 2
    fi
    echo "audit ${ID}: running ${GRADER} at its shipping commit ${SHIP}…"
    reverify_at "$SHIP" "$GRADER" "$grader_log"
    grader_exit=$?
  else
    if [ "$LABEL" = "completion" ]; then
      # S164 AC 5: the ship-time snapshot, written before the grader runs, so the grader reads the
      # story's text and status from it (checks.sh story_snapshot / story_snapshot_status).
      # A story with no text record yet (its note is still its text, before the migration) has no
      # snapshot; once migrated, every story has one, and new graders require it (story_snapshot_status).
      # A chain with a fork or gap has no one text to ship: fix the records first (audit.sh edit refuses it too).
      # In the separate layout an earlier run's entries that never reached the backlog's HEAD (one killed outright, past
      # any trap, or one whose commit failed) are removed first, so this run's are the story's only ones.
      if [ -n "$SEPARATE" ] && [ -d "$FRAGMENTS" ]; then
        while IFS= read -r left; do
          [ -n "$left" ] || continue
          backlog_in_head "$left" && continue
          rm -f "$left"
          echo "audit ${ID}: removed ${left}, an earlier run's uncommitted entry"
        done < <(find "$FRAGMENTS" -type f \( -name "*-${ID}-snapshot.md" -o -name "*-${ID}-completed.md" \) 2>/dev/null)
      fi
      problems="$(node "$RECORDS" newest "$ID" --field problems 2>/dev/null || true)"
      if [ -n "$problems" ]; then
        echo "audit: ${ID}'s text records are inconsistent; fix them first:" >&2
        echo "$problems" >&2
        exit 2
      fi
      snap_body="$(mktemp "${TMPDIR:-/tmp}/audit-${ID}-snapshot.XXXXXX")"
      if node "$RECORDS" newest "$ID" >"$snap_body" 2>/dev/null; then
        snap_flags=(--body-file "$snap_body" --status done --record "$(node "$RECORDS" newest "$ID" --field file)")
        ISSUE="$(node "$RECORDS" newest "$ID" --field issue)"
        [ -n "$ISSUE" ] && snap_flags+=(--issue "$ISSUE")
        new_fragment "$ID" snapshot || exit 2
        node "$RECORDS" render snapshot "$ID" --stamp "$STAMP" --date "$TODAY" --head "${HEAD_SHA} (tree ${TREE})" "${snap_flags[@]}" >"$FRAG_TMP" || exit 2
        finish_fragment || exit 2
        SNAPSHOT="$FRAG"
        [ -n "$SEPARATE" ] && PENDING_RECORDS+=("$SNAPSHOT")
      else
        echo "audit ${ID}: no text record, so no snapshot (its grader reads its note)"
      fi
      rm -f "$snap_body"
    fi
    echo "audit ${ID}: running ${GRADER}…"
    # Without the resolver's answers in its environment (backlog_grader_env): its tests' fixtures copy it.
    backlog_grader_env "$GRADER" >"$grader_log" 2>&1
    grader_exit=$?
  fi

  # ADR-030 rules 7–9 (S168): the finishing gate runs every task with the local cache (`pnpm verify
  # --all`; owner, 2026-11-26: "Full suite, cached"); --reverify runs every task fresh, reading no
  # cache (BT_VERIFY_FULL=1), since it judges the repository as a whole. Turborepo's run summary
  # (--summarize, .turbo/runs/*.json) gives the entry the tasks that ran, were replayed from the cache
  # and were not affected (scripts/backlog-vault/verify-record.ts), so a replay is never recorded as a fresh run.
  gate_rows=""
  if [ "$RUN_VERIFY" -eq 1 ]; then
    gate_since="$(node -e 'console.log(Date.now())')"
    if [ "$LABEL" = "reverify" ]; then gate=(env BT_VERIFY_FULL=1 BT_VERIFY_SUMMARIZE=1 pnpm verify); else gate=(env BT_VERIFY_SUMMARIZE=1 pnpm verify --all); fi
    echo "audit ${ID}: running ${gate[*]:1}…"
    "${gate[@]}" >"$verify_log" 2>&1
    verify_exit=$?
    gate_rows="$(node scripts/backlog-vault/verify-record.ts --since "$gate_since" 2>/dev/null || echo "| Gate: tasks that ran, replayed, not affected | not recorded (scripts/backlog-vault/verify-record.ts read no .turbo/runs/*.json summary) |")"
    # S226 AC 4: one `Shadow gate` row per result the worktree's shadow log holds for this story (its failed gates'
    # first), so a failed gate's precise-and-full result outlives the fix that follows it; the gate's own exit
    # above is still the only verdict (the shadow run beside it, scripts/backlog-vault/verify-shadow.ts).
    shadow_rows=""
    if [ "$LABEL" = "completion" ]; then
      shadow_rows="$(node scripts/backlog-vault/verify-shadow.ts rows "$ID" 2>/dev/null || true)"
    fi
  else
    verify_exit="skipped"
  fi

  # A failed run ships nothing, so the snapshot this run wrote goes (only this run's: never under
  # --reverify or --backfill, which write none), before the completion fragment, which then has no row for it.
  if [ -n "${SNAPSHOT:-}" ] && { [ "$grader_exit" -ne 0 ] || { [ "$verify_exit" != "skipped" ] && [ "$verify_exit" -ne 0 ]; }; }; then
    rm -f "$SNAPSHOT"
    echo "audit ${ID}: the run failed, so its snapshot ${SNAPSHOT} was removed"
    SNAPSHOT=""
  fi

  check_lines="$(grep -E '^check [0-9]+ (PASS|FAIL):' "$grader_log" || true)"
  # checks.sh labels the tally with the grader's own id ("verify-S11"), not "S11".
  tally="$(grep -E "^--- (verify-)?${ID}: [0-9]+/[0-9]+ checks passed ---$" "$grader_log" |
    sed -E 's/^--- [^:]+: (.*) ---$/\1/' || true)"

  if [ -n "$COMMIT" ]; then
    SHIPPED="\`$(git rev-parse --short "$COMMIT")\` — $(git log -1 --format=%s "$COMMIT")"
  elif [ "$LABEL" = "reverify" ]; then
    SHIPPED="(see this story's completion entry)"
  elif [ -n "$SEPARATE" ]; then
    # The backlog commit that adds this entry is no product commit: name the product HEAD (committed, checked above).
    SHIPPED="\`${HEAD_FULL}\`"
  else
    SHIPPED="the commit that adds this entry"
  fi

  case "$LABEL" in
    reverify) new_fragment "$ID" reverified || exit 2 ;;
    backfill) new_fragment "$ID" backfill || exit 2 ;;
    *)        new_fragment "$ID" completed || exit 2 ;;
  esac
  {
    case "$LABEL" in
      reverify) echo "## ${TODAY} — ${ID} re-verified at \`${SHIP}\`" ;;
      backfill) echo "## ${TODAY} — ${ID} verified (backfill)" ;;
      *)        echo "## ${TODAY} — ${ID} completed" ;;
    esac
    echo
    echo "**${TITLE}**"
    echo
    echo "| | |"
    echo "|---|---|"
    case "$LABEL" in
      reverify) echo "| Entry | story re-verification — today's grader run in a worktree at the shipping commit \`${SHIP}\` (S84); **not** a capture of the original completion run |" ;;
      backfill) echo "| Entry | **backfill** — this story shipped before the ledger existed. The grader run below is real and happened today, at the HEAD below, not at the shipping commit |" ;;
      *)        echo "| Entry | story completion |" ;;
    esac
    echo "| Captured (UTC) | \`${STAMP}\` |"
    echo "| Shipped in | ${SHIPPED} |"
    if [ -n "$SEPARATE" ] && [ "$LABEL" = "completion" ]; then
      echo "| Branch | \`$(git rev-parse --abbrev-ref HEAD)\` |"
      echo "| Product repo | $(product_repo) |"
    fi
    echo "| HEAD at capture | \`${HEAD_SHA}\` (tree ${TREE}) |"
    echo "| Grader | \`${GRADER}\` — exit \`${grader_exit}\` |"
    if [ -n "${SNAPSHOT:-}" ]; then
      # Named as the backlog checkout names it in the separate layout; the product-relative path today, as before.
      echo "| Snapshot | \`$(shown_path "$SNAPSHOT")\` — SHA-256 \`$(shasum -a 256 "$SNAPSHOT" | cut -d' ' -f1)\` |"
    elif [ "$LABEL" = "reverify" ]; then
      snap="$(find "$FRAGMENTS" -type f -name "*-${ID}-snapshot.md" 2>/dev/null | awk -F/ '{ print $NF "\t" $0 }' | LC_ALL=C sort | tail -1 | cut -f2)"
      if [ -n "$snap" ]; then
        echo "| Snapshot | \`$(shown_path "$snap")\` — SHA-256 \`$(shasum -a 256 "$snap" | cut -d' ' -f1)\` (the text and status its grader read) |"
      else
        echo "| Snapshot | none — shipped before S164, so its grader read its note at the shipping commit |"
      fi
    fi
    if [ "$RUN_VERIFY" -eq 1 ]; then
      echo "| \`pnpm verify\` | exit \`${verify_exit}\` (\`${gate[*]:1}\`) |"
      [ -n "$gate_rows" ] && echo "$gate_rows"
      [ -n "${shadow_rows:-}" ] && echo "$shadow_rows"
    else
      echo "| \`pnpm verify\` | not re-run for this entry — one repo-wide run covers the tree, recorded in the newest completion entry |"
    fi
    echo
    echo "**What was tested and verified**"
    echo
    [ -n "${ISSUE:-}" ] && { echo; echo "Issue: #${ISSUE}"; echo; }
    if [ -n "$check_lines" ]; then
      echo '```'
      echo "$check_lines"
      echo '```'
      [ -n "$tally" ] && { echo; echo "**${tally}**"; }
    else
      echo "_This grader predates the per-check reporting contract"
      echo "(\`scripts/lib/checks.sh\`) and emitted no per-check lines. Only its"
      echo "exit code is recorded above._"
    fi
    if [ -n "$DESIGN_MATCH" ]; then
      design_match_section "$match_rows" "$DESIGN_MATCH"
    fi
    echo
    echo "<details><summary>Grader output</summary>"
    echo
    echo '```'
    cat "$grader_log"
    echo '```'
    echo
    echo "</details>"
    echo
    if [ "$RUN_VERIFY" -eq 1 ]; then
      echo "<details><summary><code>pnpm verify</code> (tail)</summary>"
      echo
      echo '```'
      tail -30 "$verify_log"
      echo '```'
      echo
      echo "</details>"
    fi
  } >"$FRAG_TMP"
  finish_fragment || exit 2
  [ -n "$SEPARATE" ] && PENDING_RECORDS+=("$FRAG")

  rm -f "$grader_log" "$verify_log"
  # In the separate layout a failed completion or backfill run commits nothing: a committed entry would count as done
  # (and give story_tip a shipped commit) for every worktree at once. Its entry moves out of the backlog checkout, kept
  # for reading; today's layout leaves it in the tree, as before. A failed --reverify is a real record and is committed.
  run_failed=""
  { [ "$grader_exit" -ne 0 ] || { [ "$verify_exit" != "skipped" ] && [ "$verify_exit" -ne 0 ]; }; } && run_failed=1
  if [ -n "$SEPARATE" ] && [ -n "$run_failed" ] && [ "$LABEL" != reverify ]; then
    kept="${TMPDIR:-/tmp}/audit-${ID}-failed-${STAMP//[-:]/}.md"
    mv "$FRAG" "$kept" || exit 2
    PENDING_RECORDS=()
    FRAG="$kept"
    echo "audit ${ID}: the run failed, so nothing was committed to the backlog; its entry is kept at ${FRAG}"
    LEDGER_LINE="not committed (the run failed); entry kept at ${FRAG}"
  else
    # Once the commit helper has run, its messages say where each entry stands (committed, set aside, or not), so
    # the cleanup leaves them be.
    backlog_commit "${ID}: ${LABEL} entry" ${SNAPSHOT:+"$SNAPSHOT"} "$FRAG"
    committed=$?
    PENDING_RECORDS=()
    [ "$committed" -eq 0 ] || exit 2
    LEDGER_LINE="$FRAG"
  fi

  echo
  echo "audit ${ID}: wrote ${FRAG}"
  echo
  echo "--- commit message summary (paste into the commit body) ---"
  echo "Verification (${GRADER}, exit ${grader_exit}; pnpm verify, ${verify_exit}):"
  if [ -n "$check_lines" ]; then
    echo "$check_lines" | sed 's/^/  /'
  fi
  echo "Ledger: ${LEDGER_LINE}"
  echo "---"

  if [ "$grader_exit" -ne 0 ]; then exit 1; fi
  if [ "$RUN_VERIFY" -eq 1 ] && [ "$verify_exit" -ne 0 ]; then exit 1; fi
  exit 0
fi

# --- answers -------------------------------------------------------------------
if [ "$MODE" = "answers" ]; then
  case "${1:-}" in
    backlog) KIND="backlog review"; RID=backlog ;;
    parity) KIND="doc parity review"; RID=parity ;;
    *) echo "audit: answers needs 'backlog' or 'parity' (which review was answered)" >&2; exit 2 ;;
  esac
  shift
  REVIEW_DATE=""
  ANSWERS=""
  APPLIED_IN="the commit that adds this entry"
  while [ $# -gt 0 ]; do
    case "$1" in
      --review) REVIEW_DATE="${2:-}"; shift 2 || usage ;;
      --answers) ANSWERS="$(read_arg "${2:-}")"; shift 2 || usage ;;
      --commit) [ -n "${2:-}" ] || usage; APPLIED_IN="$(applied_in "$2")" || exit 2; shift 2 ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  [ -n "$REVIEW_DATE" ] || { echo "audit: --review <date of the review answered> is required" >&2; exit 2; }
  review_exists "^## ${REVIEW_DATE} — ${KIND} \(" || {
    echo "audit: no ${KIND} entry dated ${REVIEW_DATE} in ${LEDGER} or ${FRAGMENTS}/" >&2
    exit 2
  }
  [ -n "$ANSWERS" ] || { echo "audit: --answers is required (quote the owner, then what was applied)" >&2; exit 2; }
  new_fragment "$RID" answers || exit 2
  {
    echo "## ${TODAY} — ${KIND} answers (${REVIEW_DATE})"
    echo
    echo "| | |"
    echo "|---|---|"
    echo "| Entry | owner's answers to the ${REVIEW_DATE} ${KIND} — part of finishing that review, not new drift |"
    echo "| Captured (UTC) | \`${STAMP}\` |"
    echo "| HEAD at capture | \`${HEAD_SHA}\` (tree ${TREE}) |"
    echo "| Applied in | ${APPLIED_IN} |"
    [ -n "$SEPARATE" ] && echo "| Product commit | \`${HEAD_FULL}\` |"
    echo
    echo "**Answers and what was applied**"
    echo
    echo "$ANSWERS"
  } >"$FRAG_TMP"
  finish_fragment || exit 2
  echo "audit answers: wrote the owner's answers to the ${REVIEW_DATE} ${KIND} to ${FRAG}"
  backlog_commit "${RID}: answers (${REVIEW_DATE})" "$FRAG" || exit 2
  exit 0
fi

# --- run -----------------------------------------------------------------------
# A /run-backlog run's entry (S158 AC 4), from the main checkout's journal; see the header.
if [ "$MODE" = "run" ]; then
  ABANDONED=()
  REJOURNAL=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --abandoned) ABANDONED=(--abandoned); shift ;;
      --journal) REJOURNAL="${2:-}"; shift 2 || usage ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  main_checkout="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
  backlog_run_state || { echo "audit: could not read the run state" >&2; exit 2; }
  if [ -n "$REJOURNAL" ]; then
    JOURNAL="$REJOURNAL"
    MODE_FLAGS=(--rerecord)
  else
    JOURNAL="$BT_RUN_JOURNAL"
    MODE_FLAGS=()
  fi
  [ -n "$JOURNAL" ] || { echo "audit: no run is open (no run.json in ${BT_RUN_RUNS})" >&2; exit 2; }
  [ -f "$JOURNAL" ] || { echo "audit: no run is open (${JOURNAL} is missing)" >&2; exit 2; }
  RUNS=(node scripts/backlog-vault/runs.ts --audit "$LEDGER")
  RUN_ID="$("${RUNS[@]}" id --journal "$JOURNAL")" || exit 2
  # What would make the entry untrue refuses before anything is written (runs.ts check-end prints each reason).
  "${RUNS[@]}" check-end --journal "$JOURNAL" --run-dir "$BT_RUN_RUNS" ${ABANDONED[@]+"${ABANDONED[@]}"} ${MODE_FLAGS[@]+"${MODE_FLAGS[@]}"}
  case $? in
    0) ;;
    1) echo "audit: run ${RUN_ID} not recorded" >&2; exit 1 ;;
    *) exit 2 ;;
  esac
  new_fragment "$RUN_ID" run || exit 2
  # Findings per pull request come from the journal's `findings` events (runs.ts prePrFindingsByPr): the real
  # findings each item's pre-PR review found (owner, 2026-11-26, asked what should replace the retired Claude
  # review's findings: "Count pre-PR findings (Recommended)").
  "${RUNS[@]}" fragment --journal "$JOURNAL" --date "$TODAY" --stamp "$STAMP" \
    --head "\`${HEAD_SHA}\` (tree ${TREE})" ${ABANDONED[@]+"${ABANDONED[@]}"} >"$FRAG_TMP" || exit 2
  finish_fragment || exit 2
  if [ -n "$REJOURNAL" ]; then
    backlog_commit "run ${RUN_ID}" "$FRAG" || exit 2
    echo "audit run: re-recorded run ${RUN_ID}'s entry in ${FRAG} from ${JOURNAL}"
    exit 0
  fi
  # The run ends before the entry is committed: `run end --no-commit` moves the journal to runs/ended/, deletes the
  # run's reports/ and prints what it changed, so the entry and the end are one commit (S295 AC 4; owner, 2026-12-02:
  # "Commit, prune at end (Recommended)"). With no backlog checkout nothing is committed, as before.
  ENDED_PATHS=()
  if ! ended="$(node scripts/backlog-vault/claims.ts run end "$RUN_ID" --root "$main_checkout" --no-commit ${ABANDONED[@]+"${ABANDONED[@]}"})"; then
    if [ -f "$JOURNAL" ]; then
      # Nothing was moved (run end refuses before it moves anything, e.g. while a report is uncommitted): the entry is
      # removed, uncommitted, so running audit.sh run again writes it afresh with the end, in one commit (AC 4).
      rm -f "$FRAG"
      echo "audit: run ${RUN_ID} was not ended (claims.ts's message above says why), so its entry was not kept; once that is fixed, run scripts/audit.sh run${ABANDONED[@]+ ${ABANDONED[*]}} again," \
        "which ends it with node scripts/backlog-vault/claims.ts run end ${RUN_ID} --root ${main_checkout} --no-commit${ABANDONED[@]+ ${ABANDONED[*]}} and commits both together" >&2
      exit 2
    fi
    # The follow-up keeps AC 4's single commit: run end --no-commit prints the paths it changed, committed with the entry.
    echo "audit: wrote ${FRAG}, but could not end the run: run node scripts/backlog-vault/claims.ts run end ${RUN_ID} --root ${main_checkout} --no-commit${ABANDONED[@]+ ${ABANDONED[*]}}," \
      "then pnpm backlog:commit --message \"run ${RUN_ID}\" -- ${FRAG} <each path it prints> (the run's folder ${BT_RUN_FOLDER}, ${BT_RUN_ENDED}/${RUN_ID}.json and, when they exist, ${BT_RUN_RUNS}/between and the pending folder)" >&2
    exit 2
  fi
  while IFS= read -r p; do [ -n "$p" ] && ENDED_PATHS+=("$p"); done <<<"$ended"
  backlog_commit "run ${RUN_ID}" "$FRAG" ${ENDED_PATHS[@]+"${ENDED_PATHS[@]}"} || exit 2
  echo "audit run: wrote run ${RUN_ID}'s entry to ${FRAG}; its journal is now ${BT_RUN_ENDED}/${RUN_ID}.json"
  exit 0
fi

# --- skip ----------------------------------------------------------------------
# The owner declined a review for a drift event. The heading "— <kind> skipped" moves
# the debt scripts' drift base (it starts "— <kind>") but is not a review heading
# ("— <kind> (`verdict`)"), so the stories-done count runs on through it.
if [ "$MODE" = "skip" ]; then
  case "${1:-}" in
    backlog) KIND="backlog review"; RID=backlog ;;
    parity) KIND="doc parity review"; RID=parity ;;
    *) echo "audit: skip needs 'backlog' or 'parity' (which review was declined)" >&2; exit 2 ;;
  esac
  shift
  ANSWERS=""
  APPLIED_IN="the commit that adds this entry"
  while [ $# -gt 0 ]; do
    case "$1" in
      --answers) ANSWERS="$(read_arg "${2:-}")"; shift 2 || usage ;;
      --commit) [ -n "${2:-}" ] || usage; APPLIED_IN="$(applied_in "$2")" || exit 2; shift 2 ;;
      *) echo "audit: unknown option $1" >&2; usage ;;
    esac
  done
  [ -n "$ANSWERS" ] || { echo "audit: --answers is required (what changed, then the owner's \"no\", quoted)" >&2; exit 2; }
  new_fragment "$RID" skip || exit 2
  {
    echo "## ${TODAY} — ${KIND} skipped"
    echo
    echo "| | |"
    echo "|---|---|"
    echo "| Entry | the owner declined a ${KIND} for this change — its drift no longer makes one due; the stories-done count is unchanged |"
    echo "| Captured (UTC) | \`${STAMP}\` |"
    echo "| HEAD at capture | \`${HEAD_SHA}\` (tree ${TREE}) |"
    echo "| Change | ${APPLIED_IN} |"
    [ -n "$SEPARATE" ] && echo "| Product commit | \`${HEAD_FULL}\` |"
    echo
    echo "**What changed, and the owner's answer**"
    echo
    echo "$ANSWERS"
  } >"$FRAG_TMP"
  finish_fragment || exit 2
  echo "audit skip: wrote the owner's skip of a ${KIND} to ${FRAG}"
  backlog_commit "${RID}: skip" "$FRAG" || exit 2
  exit 0
fi

# --- review / parity -----------------------------------------------------------
if [ "$MODE" = "parity" ]; then
  KIND="doc parity review"
  RID=parity
else
  KIND="backlog review"
  RID=backlog
fi

TRIGGER=""
SINCE=""
VERDICT=""
FINDINGS=""
IN_FLIGHT=""
DEBT_JSON=""
DATE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --trigger) TRIGGER="$(read_arg "${2:-}")"; shift 2 || usage ;;
    --since) SINCE="$(read_arg "${2:-}")"; shift 2 || usage ;;
    --verdict) VERDICT="${2:-}"; shift 2 || usage ;;
    --findings) FINDINGS="$(read_arg "${2:-}")"; shift 2 || usage ;;
    --in-flight) IN_FLIGHT="${2:-}"; shift 2 || usage ;;
    --debt-json) DEBT_JSON="${2:-}"; shift 2 || usage ;;
    --date) DATE="${2:-}"; shift 2 || usage ;;
    --commit) HEAD_SHA="$(git rev-parse --short "${2:-}")"; HEAD_FULL="$(git rev-parse "${2:-}")"; shift 2 || usage ;;
    *) echo "audit: unknown option $1" >&2; usage ;;
  esac
done

case "$VERDICT" in
  continue|amended|blocked) ;;
  *) echo "audit: --verdict must be continue, amended or blocked" >&2; exit 2 ;;
esac
[ -n "$TRIGGER" ] || { echo "audit: --trigger is required" >&2; exit 2; }
[ -n "$FINDINGS" ] || { echo "audit: --findings is required (a verdict with no cited evidence does not count as a review)" >&2; exit 2; }
# A review starts from a seed and searches what changed (S163; `pnpm backlog:search`), so its findings carry
# the `query:` lines it ran: the record of what it read. Answers and skip entries don't search, so don't need one.
grep -q '^query:' <<<"$FINDINGS" ||
  { echo "audit: the findings name no query: line — a ${KIND} records the pnpm backlog:search queries it ran (S163 AC 8: a review reads what its seed and searches reach, and says so)" >&2; exit 1; }
# The in-flight items (S156 AC 13): comma-separated IDs, recorded as "S9, S12" ("none" when none).
if [ -n "$IN_FLIGHT" ]; then
  # in-flight.ts holds the one item-ID pattern (S, B, F or V and digits); comma-separated, no spaces.
  node scripts/backlog-vault/in-flight.ts check "$IN_FLIGHT" ||
    { echo "audit: --in-flight takes comma-separated item IDs (S9,S12,B87,F1), not '${IN_FLIGHT}'" >&2; exit 2; }
  IN_FLIGHT_ROW="${IN_FLIGHT//,/, }"
else
  IN_FLIGHT_ROW="none"
fi

# The turn-cap hits the review read (S158 AC 7): copied from its saved `review-debt.sh --json`; none without one.
HITS_READ="none"
if [ -n "$DEBT_JSON" ]; then
  HITS_READ="$(node scripts/backlog-vault/runs.ts debt-hits --debt-json "$DEBT_JSON")" ||
    { echo "audit: --debt-json ${DEBT_JSON} is not a review-debt.sh --json report" >&2; exit 2; }
fi

new_fragment "$RID" review || exit 2
{
  echo "## ${DATE:-$TODAY} — ${KIND} (\`${VERDICT}\`)"
  echo
  echo "| | |"
  echo "|---|---|"
  echo "| Entry | ${KIND} pass |"
  echo "| Captured (UTC) | \`${STAMP}\` |"
  echo "| HEAD at review | \`${HEAD_SHA}\` (tree ${TREE}) |"
  [ -n "$SEPARATE" ] && echo "| Product commit | \`${HEAD_FULL}\` |"
  echo "| Trigger | ${TRIGGER} |"
  echo "| Stories \`done\` since last review | ${SINCE:-—} |"
  echo "| In flight | ${IN_FLIGHT_ROW} |"
  echo "| Turn-cap hits read | ${HITS_READ} |"
  echo "| Verdict | \`${VERDICT}\` |"
  echo
  echo "**Findings / amendments**"
  echo
  echo "$FINDINGS"
} >"$FRAG_TMP"
finish_fragment || exit 2

echo "audit ${MODE}: wrote a \`${VERDICT}\` ${KIND} entry to ${FRAG}"
backlog_commit "${RID}: ${VERDICT} review" "$FRAG" || exit 2
if [ "$VERDICT" = "blocked" ]; then
  echo "audit ${MODE}: verdict is 'blocked' — stop and ask the user. Do not start a story." >&2
  exit 1
fi
