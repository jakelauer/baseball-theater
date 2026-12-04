#!/usr/bin/env bash
# Grader for story S277: a design story that redraws the game header (`game-topbar`, game-shell's S32
# component) as the one row the site ships (`GameTopBar`, B528 and B530): ← back · the date · the room
# tabs · `AWY @ HOM` · the game status marker. It draws a draft game-shell amendment, A12 or later, with
# four frames (AC 1), edits the one `game-topbar` component and swaps any copies for instances (AC 2),
# names every sealed frame whose two-row header it supersedes (AC 3), and is ratified in the owner's
# words (AC 4). A design story writes no code.
# Until the owner speaks, check 4 compares the amendment's Go-ahead with the newest `**Owner answer:**`
# go-ahead line in S277's ship-time snapshot (story_snapshot), so a Go-ahead the agent writes alone
# fails; once the owner answers, this grader is updated before the shipping commit to pin the words
# (rule 7, red first), as scripts/verify-S127.sh does.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`). Under `set -o pipefail` it never pipes into `grep -q` (a pipe closed
# early fails the pipeline at random): text is matched with here-strings or `>/dev/null`.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: a new game-shell amendment A<N>.md (N >= 12, new in S277's own commits) with the four frames beside it at their widths (game-topbar-one-row-live-mobile 390, -medium 768, -desktop 1200, game-topbar-one-row-delayed-mobile 390), listed in its ## Frames, an ## Open questions asking whether the phone's own line of tabs stands, and, until ratified, the draft sentence in its opening lines"
check 2 "AC 2: its ## Component section names game-topbar with its Figma node id and BT's Figma file link, lists the frames found as copies (or says none) and names the surfaces the edit reaches"
check 3 "AC 3: its ## Supersedes names sealed paths under docs/v3/visual/ (each existing and listed in its surface's RATIFIED.md or a ratified amendment's ## Manifest), among them game-shell/game-phase-live-mobile.png, a game-rooms frame and shell-scoreboard/amendments/game-header-always-mobile.png, and says only the header is superseded"
check 4 "AC 4: its ## Ratification has a 'Go-ahead: \"…\"' line whose words equal the newest **Owner answer:** go-ahead line in S277's recorded text (its snapshot)"
check 5 "AC 5: S277 changed no file outside its fence (game-shell amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S277.sh), no sealed file changed, and its snapshot records Status done"

V="docs/v3/visual"
DIR="$V/game-shell/amendments"
# The commit S277 started from (origin/stage when its grader was written).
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

# A PNG's width in pixels, from its IHDR chunk.
png_width() {
	node -e 'const b=require("fs").readFileSync(process.argv[1]);process.stdout.write(String(b.readUInt32BE(16)))' "$1"
}

# True when an amendment file carries the owner's go-ahead (a ratified amendment).
ratified() {
	hasre "$(section "$1" Ratification)" '^Go-ahead: ".+"'
}

# True when $1 (a path under docs/v3/visual/) is sealed: in its surface's RATIFIED.md manifest, or in the
# ## Manifest of a ratified amendment in the same folder.
sealed() {
	local p="$1" rel surface dir f a
	rel=${p#"$V/"}
	surface=${rel%%/*}
	f=$(basename "$p")
	dir=$(dirname "$p")
	if [ "$dir" = "$V/$surface" ]; then
		hasre "$(section "$V/$surface/RATIFIED.md" Manifest 2>/dev/null)" "^[0-9a-f]{64}  $f\$"
		return
	fi
	for a in "$dir"/A[0-9]*.md; do
		[ -f "$a" ] || continue
		ratified "$a" || continue
		hasre "$(section "$a" Manifest)" "^[0-9a-f]{64}  $f\$" && return 0
	done
	return 1
}

story_own_changed_files S277 "$BASE" . >"$TMP/changed.txt"

# --- Check 1: the amendment and its frames ------------------------------------------------------------
A=$(grep -E "^$DIR/A[0-9]+\.md\$" "$TMP/changed.txt" | head -1)
if [ -z "$A" ] || [ ! -f "$A" ]; then
	for c in 1 2 3 4; do bad "$c" "no game-shell amendment among S277's own changed files"; done
else
	body=$(cat "$A")
	n=$(basename "$A" .md)
	n=${n#A}
	[ "$n" -ge 12 ] || bad 1 "$A is numbered below A12 (A10 and A11 are S272's and S273's)"
	git cat-file -e "$BASE:$A" 2>/dev/null && bad 1 "$A existed before S277"
	frames=$(section "$A" Frames)
	for fw in game-topbar-one-row-live-mobile:390 game-topbar-one-row-live-medium:768 \
		game-topbar-one-row-live-desktop:1200 game-topbar-one-row-delayed-mobile:390; do
		f="${fw%%:*}.png"
		w="${fw##*:}"
		has "$frames" "\`$f\`" || bad 1 "## Frames does not list $f"
		if [ -f "$DIR/$f" ]; then
			[ "$(png_width "$DIR/$f")" = "$w" ] || bad 1 "$f is $(png_width "$DIR/$f")px wide, want $w"
		else
			bad 1 "frame $DIR/$f is missing"
		fi
	done
	oq=$(section "$A" "Open questions")
	hasre "$oq" '[Pp]hone' && hasre "$oq" '[Tt]abs' && hasre "$oq" '\?' ||
		bad 1 "## Open questions does not ask whether the phone's own line of tabs stands"
	if ! ratified "$A"; then
		hasre "$(head -5 "$A")" '[Tt]his amendment is a draft' || bad 1 "$A is not ratified and its opening lines do not say 'This amendment is a draft'"
	fi

	# --- Check 2: the component -----------------------------------------------------------------------
	cs=$(section "$A" Component)
	[ -n "$cs" ] || bad 2 "$A has no ## Component section"
	has "$cs" 'game-topbar' || bad 2 "## Component does not name game-topbar"
	hasre "$cs" 'game-topbar[^.]*[0-9]+:[0-9]+' || bad 2 "## Component does not give game-topbar's Figma node id"
	has "$cs" 'https://www.figma.com/design/wqGKEFlvyxq0ObWZhRJdPF' || bad 2 "## Component does not link BT's Figma file"
	hasre "$cs" '[Cc]op(y|ies)' || bad 2 "## Component does not list the frames found as copies (or say none)"
	hasre "$cs" '[Rr]each' || bad 2 "## Component does not name the surfaces the edit reaches"
	for s in game-shell game-rooms shell-scoreboard; do
		has "$cs" "$s" || bad 2 "## Component does not say whether the edit reaches $s's frames"
	done

	# --- Check 3: Supersedes --------------------------------------------------------------------------
	sup=$(section "$A" Supersedes)
	[ -n "$sup" ] || bad 3 "$A has no ## Supersedes section"
	hasre "$sup" '[Oo]nly the (game )?header' || bad 3 "## Supersedes does not say only the header is superseded"
	grep -oE "$V/[A-Za-z0-9_./-]+\.png" <<<"$sup" | sort -u >"$TMP/sup.txt"
	[ -s "$TMP/sup.txt" ] || bad 3 "## Supersedes names no path under $V/"
	while IFS= read -r p; do
		[ -z "$p" ] && continue
		[ -f "$p" ] || {
			bad 3 "## Supersedes names $p, which does not exist"
			continue
		}
		sealed "$p" || bad 3 "## Supersedes names $p, which is not sealed"
	done <"$TMP/sup.txt"
	grep -xF "$V/game-shell/game-phase-live-mobile.png" "$TMP/sup.txt" >/dev/null || bad 3 "## Supersedes does not name game-shell/game-phase-live-mobile.png"
	grep -E "^$V/game-rooms/" "$TMP/sup.txt" >/dev/null || bad 3 "## Supersedes names no game-rooms frame"
	grep -xF "$V/shell-scoreboard/amendments/game-header-always-mobile.png" "$TMP/sup.txt" >/dev/null ||
		bad 3 "## Supersedes does not name shell-scoreboard/amendments/game-header-always-mobile.png"

	# --- Check 4: ratified in the owner's words -------------------------------------------------------
	goahead=$(section "$A" Ratification | grep -E '^Go-ahead: ".+"$' | head -1 | sed -E 's/^Go-ahead: "(.*)"$/\1/')
	if [ -z "$goahead" ]; then
		bad 4 "## Ratification has no 'Go-ahead: \"…\"' line (the owner has not ratified A$n)"
	else
		if story_snapshot S277 >"$TMP/snap.md"; then
			ans=$(grep -E '^\*\*Owner answer:\*\*.*[Gg]o-ahead' "$TMP/snap.md" | tail -1)
			[ -n "$ans" ] || bad 4 "S277's snapshot has no **Owner answer:** go-ahead line"
			has "$ans" "\"$goahead\"" || has "$ans" "*\"$goahead\"*" ||
				bad 4 "the Go-ahead \"$goahead\" is not the owner's words on S277's newest **Owner answer:** go-ahead line"
		else
			bad 4 "S277 has no snapshot to compare the Go-ahead with"
		fi
	fi
fi

# --- Check 5: fence, sealed files, Status -------------------------------------------------------------
grep -vE '^(docs/v3/visual/game-shell/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S277\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 5 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S277\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 5 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S277.sh" 2>/dev/null && bad 5 "scripts/verify-S277.sh existed before S277 (it may only be created)"
for a in "$DIR"/A[0-9]*.md; do
	[ -n "${A:-}" ] && [ "$a" = "$A" ] && continue
	grep -xF "$a" "$TMP/changed.txt" >/dev/null && bad 5 "S277 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$DIR/$f" ] && [ "$(shasum -a 256 "$DIR/$f" | cut -d' ' -f1)" != "$sum" ] &&
			bad 5 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done
[ "$(story_snapshot_status S277)" = "done" ] || bad 5 "S277's snapshot does not record Status done"

report "verify-S277"
exit $?
