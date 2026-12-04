#!/usr/bin/env bash
# Grader for story S278: a design story that draws, as a new shell-scoreboard amendment (A22 or later),
# the scoreboard card's Room Menu slot with at most three room links, on the owner's 2026-11-30 answer
# "Limit to 3 links (exclude recap when the game is over and Plays when it is active)": pre-game
# Videos · Plays · Box, in progress Videos · Live · Box, final Videos · Plays · Box. It records the agent's
# tap-size reading (AC 2), edits the shared `Modular Block` `Occupant=Room menu` variants rather than
# copies (AC 3), names the sealed four-link frames it supersedes (AC 4), and is ratified in the owner's
# words (AC 5). A design story writes no code.
# Until the owner speaks, check 5 asks that the amendment's Go-ahead line equal the newest go-ahead
# **Owner answer:** line in S278's recorded snapshot, so a line the agent writes alone fails; once the owner
# answers, this grader is updated before the shipping commit to pin the literal words (as verify-S127.sh).
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`). Under `set -o pipefail` it never pipes into `grep -q` (a pipe closed
# early fails the pipeline at random): text is matched with here-strings or `>/dev/null`.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: a new shell-scoreboard amendment A<N>.md (N >= 22, absent at S278's base) among S278's own changed files, headed '(S278)', quotes the owner's \"Limit to 3 links (exclude recap when the game is over and Plays when it is active)\", names the three link sets (Videos · Plays · Box; Videos · Live · Box; Videos · Plays · Box), says it is a draft until the owner ratifies it (unless ratified), and has scoreboard-room-menu-three-mobile.png (390px), -medium.png (768px) and -desktop.png (1200px) beside it, each listed in ## Frames"
check 2 "AC 2: its ## Tap size section names a link pitch in px, mentions 2.5.8, Box and the card-wide game link, and says it is the agent's reading"
check 3 "AC 3: its ## Component section names the Modular Block Occupant=Room menu variants with their Figma node ids and links (BT's file wqGKEFlvyxq0ObWZhRJdPF), says what the copy audit found (copies listed, or none), and names the surfaces the edit reaches"
check 4 "AC 4: its ## Supersedes section names shell-scoreboard/scoreboard-slot-room-menu-mobile.png, every path it names under docs/v3/visual/ exists and is sealed (a RATIFIED.md or ratified amendment manifest lists it), and it says only the live and final cards' link stacks are superseded"
check 5 "AC 5: its ## Ratification has a 'Go-ahead: \"…\"' line whose words equal the newest go-ahead **Owner answer:** line in S278's recorded snapshot"
check 6 "AC 6: S278 changed no file outside its fence (shell-scoreboard amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S278.sh), no sealed file, and S278's snapshot records Status done"

V="docs/v3/visual"
DIR="$V/shell-scoreboard/amendments"
OWNER='Limit to 3 links (exclude recap when the game is over and Plays when it is active)'
# The commit S278 started from (origin/stage when its grader was written).
BASE=5d9e0e9b
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Lines of section "## <name>" in a file.
section() {
	awk -v h="## $2" '$0==h{f=1;next} /^## /{f=0} f' "$1"
}

# True when the text in $1 contains the fixed string $2 (no pipe into grep -q).
has() {
	grep -F -- "$2" >/dev/null <<<"$1"
}

# True when the text in $1 matches the extended regex $2.
hasre() {
	grep -E -- "$2" >/dev/null <<<"$1"
}

# A PNG's width, read from its IHDR chunk.
png_width() {
	node -e 'const b=require("fs").readFileSync(process.argv[1]);process.stdout.write(String(b.readUInt32BE(16)))' "$1"
}

story_own_changed_files S278 "$BASE" . >"$TMP/changed.txt"

# --- Check 1: the amendment and its frames --------------------------------------------------------------
A=""
for f in $(grep -E "^$DIR/A[0-9]+\.md\$" "$TMP/changed.txt"); do
	[ -f "$f" ] && grep -qE '^# A[0-9]+ .*\(S278\)$' "$f" && A="$f" && break
done

if [ -z "$A" ]; then
	for c in 1 2 3 4 5; do bad "$c" "no amendment among S278's own changed files in $DIR headed '(S278)'"; done
else
	body=$(cat "$A")
	n=$(basename "$A" .md)
	n=${n#A}
	[ "$n" -ge 22 ] || bad 1 "$A is numbered below A22 (A20 is S284's, A21 S270's)"
	git cat-file -e "$BASE:$A" 2>/dev/null && bad 1 "$A existed before S278"
	has "$body" "$OWNER" || bad 1 "$A does not quote the owner's \"$OWNER\""
	has "$body" 'Videos · Live · Box' || bad 1 "$A does not name the in-progress set, Videos · Live · Box"
	has "$body" 'Videos · Plays · Box' || bad 1 "$A does not name the pre-game and final set, Videos · Plays · Box"
	if ! hasre "$body" '^Go-ahead:[[:space:]]*".+"'; then
		hasre "$(head -5 "$A")" '[Tt]his amendment is a draft' || bad 1 "$A is not ratified and its opening lines do not say 'This amendment is a draft'"
	fi
	frames=$(section "$A" Frames)
	for w in mobile:390 medium:768 desktop:1200; do
		p="scoreboard-room-menu-three-${w%%:*}.png"
		has "$frames" "\`$p\`" || bad 1 "## Frames does not list \`$p\`"
		if [ -f "$DIR/$p" ]; then
			got=$(png_width "$DIR/$p")
			[ "$got" = "${w#*:}" ] || bad 1 "$p is ${got}px wide, want ${w#*:}"
		else
			bad 1 "frame $DIR/$p is missing"
		fi
	done

	# --- Check 2: the tap-size reading ----------------------------------------------------------------------
	tap=$(section "$A" "Tap size")
	[ -n "$tap" ] || bad 2 "$A has no ## Tap size section"
	hasre "$tap" '[Pp]itch[^.]*[0-9]+ ?px' || bad 2 "## Tap size does not name a link pitch in px"
	has "$tap" '2.5.8' || bad 2 "## Tap size does not name WCAG 2.5.8"
	has "$tap" 'Box' || bad 2 "## Tap size does not measure the narrowest label, Box"
	hasre "$tap" '[Gg]ame link' || bad 2 "## Tap size does not consider the card-wide game link"
	hasre "$tap" "agent's reading" || bad 2 "## Tap size does not say it is the agent's reading"

	# --- Check 3: the shared component ----------------------------------------------------------------------
	comp=$(section "$A" Component)
	[ -n "$comp" ] || bad 3 "$A has no ## Component section"
	has "$comp" 'Modular Block' || bad 3 "## Component does not name the Modular Block component set"
	has "$comp" 'Occupant=Room menu' || bad 3 "## Component does not name the Occupant=Room menu variants"
	hasre "$comp" '[0-9]+:[0-9]+' || bad 3 "## Component names no Figma node id"
	hasre "$comp" 'https://www\.figma\.com/design/wqGKEFlvyxq0ObWZhRJdPF[^ ]*node-id=[0-9]+-[0-9]+' || bad 3 "## Component has no link to a node in BT's Figma file"
	hasre "$comp" '[Cc]op(y|ies)' || bad 3 "## Component does not say what the copy audit found"
	hasre "$comp" '[Rr]each' && has "$comp" 'shell-scoreboard' || bad 3 "## Component does not name the surfaces the edit reaches"

	# --- Check 4: what it supersedes ------------------------------------------------------------------------
	sup=$(section "$A" Supersedes)
	[ -n "$sup" ] || bad 4 "$A has no ## Supersedes section"
	has "$sup" '`shell-scoreboard/scoreboard-slot-room-menu-mobile.png`' || bad 4 "## Supersedes does not name shell-scoreboard/scoreboard-slot-room-menu-mobile.png"
	hasre "$sup" 'live and final cards' && hasre "$sup" '[Ll]ink stacks?' || bad 4 "## Supersedes does not say only the live and final cards' link stacks are superseded"
	# Every sealed manifest line under docs/v3/visual/, as <surface-relative path>.
	: >"$TMP/sealed.txt"
	for r in "$V"/*/RATIFIED.md; do
		s=$(basename "$(dirname "$r")")
		section "$r" Manifest | grep -oE '^[0-9a-f]{64}  .+$' | sed -E "s|^[0-9a-f]{64}  |$s/|" >>"$TMP/sealed.txt"
	done
	for a in "$V"/*/amendments/A[0-9]*.md; do
		[ "$a" = "$A" ] && continue
		hasre "$(section "$a" Ratification)" '^Go-ahead:[[:space:]]*".+"' || continue
		s=$(basename "$(dirname "$(dirname "$a")")")
		section "$a" Manifest | grep -oE '^[0-9a-f]{64}  .+$' | sed -E "s|^[0-9a-f]{64}  |$s/amendments/|" >>"$TMP/sealed.txt"
	done
	for p in $(grep -oE '`[a-z-]+/[^`]+\.png`' <<<"$sup" | tr -d '`' | sort -u); do
		[ -f "$V/$p" ] || bad 4 "## Supersedes names $p, which is not under $V/"
		grep -xF "$p" "$TMP/sealed.txt" >/dev/null || bad 4 "## Supersedes names $p, which no RATIFIED.md or ratified amendment seals"
	done

	# --- Check 5: ratified in the owner's words ---------------------------------------------------------
	goahead=$(section "$A" Ratification | grep -E '^Go-ahead: ".+"$' | head -1 | sed -E 's/^Go-ahead: "(.*)"$/\1/')
	if [ -z "$goahead" ]; then
		bad 5 "## Ratification has no 'Go-ahead: \"…\"' line (the owner has not ratified A$n)"
	else
		story_snapshot S278 >"$TMP/snap.md" 2>/dev/null || : >"$TMP/snap.md"
		owner=$(grep -E '^\*\*Owner answer:\*\*' "$TMP/snap.md" | grep -i 'go-ahead' | tail -1 | grep -oE '\*"[^"]+"\*' | head -1 | sed -E 's/^\*"(.*)"\*$/\1/')
		[ -n "$owner" ] || bad 5 "S278's snapshot has no go-ahead **Owner answer:** line quoting the owner (*\"…\"*)"
		[ -n "$owner" ] && [ "$goahead" != "$owner" ] && bad 5 "the Go-ahead \"$goahead\" is not the owner's recorded words \"$owner\""
	fi
fi

# --- Check 6: fence, sealed files, status ------------------------------------------------------------------
grep -vE '^(docs/v3/visual/shell-scoreboard/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S278\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 6 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S278\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 6 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S278.sh" 2>/dev/null && bad 6 "scripts/verify-S278.sh existed before S278 (it may only be created)"
for a in "$DIR"/A[0-9]*.md; do
	[ -n "${A:-}" ] && [ "$a" = "$A" ] && continue
	grep -xF "$a" "$TMP/changed.txt" >/dev/null && bad 6 "S278 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$DIR/$f" ] && [ "$(shasum -a 256 "$DIR/$f" | cut -d' ' -f1)" != "$sum" ] && bad 6 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done
[ "$(story_snapshot_status S278)" = "done" ] || bad 6 "S278's snapshot does not record Status done"

report "verify-S278"
exit $?
