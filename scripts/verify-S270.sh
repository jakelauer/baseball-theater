#!/usr/bin/env bash
# Grader for story S270: a design story that draws, as a shell-scoreboard amendment headed "(S270)", the
# owner's 2026-11-29 request for the scoreboard's "Best of [date]": on mobile a side-scrolling strip of the
# same video cards, at both widths the owner asked to see (40% and 2/7, the smaller with a smaller font),
# a gradient at the right edge and end padding; Best of hidden at every width until half the day's counted
# games are final; medium and desktop keeping B426's grid. It edits the shared `scoreboard-digest` and video
# card components (never copies), proves the edit's reach, lists what it supersedes, is ratified in the
# owner's words with the width chosen, and FEATURES says which width. A design story writes no code.
# Until the owner answers, check 6 asks only that the Go-ahead and Width lines exist with words in them; once
# the owner answers, this grader is updated before the shipping commit to pin the literal words (AC 6).
# AC 2 and AC 3 name desktop as 1008px (the medium canvas beside the 240px rail, as every sealed shell-scoreboard
# desktop frame is), and AC 4's reach proof is the before/after identity of S270's own edit: both as corrected by
# the coordinator's recorded edit of 2026-12-03 (audit/2026-12-03/20261203T101710Z-S270-edit.md). The later edit
# audit/2026-12-03/20261203T122609Z-S270-edit.md reworded AC 4's proof from "the video card's default variant" to
# the card "in whichever of its variants the owner's answer to the pending question "Video card" keeps" (a frame
# whose card that answer changes on purpose goes to ## Supersedes instead).
# The edits of 2026-12-04 (audit/2026-12-04/20261204T122822Z-S270-edit.md, 20261204T122840Z-S270-edit.md) record the
# owner's choice of width ("40%") and, not ratifying, the owner's "Remove the shadow ace add a subtle scrollbar" (read as
# "Remove the shadow and add a subtle scrollbar"): AC 1 now also asks that the 40% frames draw no gradient and a subtle
# scrollbar under the strip, with a '- **Scrollbar:**' rule naming its colours and size; the gradient rule governs only
# the 2/7 frames, not chosen. Check 1 adds those checks; none is loosened.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`). Under `set -o pipefail` it never pipes into `grep -q` (a pipe closed
# early fails the pipeline at random): text is matched with here-strings or `>/dev/null`.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: a shell-scoreboard amendment A<N>.md headed '(S270)' (A21 or later, the next free number) quotes the owner's request, lists in ## Frames each strip frame (strip-<w>, -end, -320, -loading, -few for w = 40 and 27) with its pairing and width, every PNG it adds listed; its ## Rules give both card widths, the 2/7 card's smaller font from Mantine's type scale, the gradient's colours and width, and the end padding, at least the gradient's width; its ## Interpretation labels leaving the gradient out when every clip fits (quoting \"so it doesn't look like there are more when there aren't\") and the reading of \"half visible\"; it says it is a draft until ratified"
check 2 "AC 2: ## Frames lists scoreboard-bestof-hidden at mobile, medium and desktop (1008px), each row saying it draws no heading and no skeleton, and ## Rules give the half rule in the owner's words with the owner's example (\"With 15 scheduled and 1 postponed, it shows once 7 of the 14 are final.\") and say the page's end follows A20"
check 3 "AC 3: ## Frames lists scoreboard-bestof-grid at medium and desktop, and the amendment says A10's ranked rows are superseded by the grid and the strip, quoting the owner's 2026-11-23 words B426 was built on"
check 4 "AC 4: ## Components names BT's Figma file, scoreboard-digest (762:22777) and the video card component, says they are placed as instances, what the copy audit found and the frames the edit reaches; ## Comparison lists each frame placing the video card, in whichever of its variants the owner's answer to \"Video card\" keeps, with the same Before and After hash and 0 differing pixels between its re-exports from just before and just after S270's edits (AC 4 as corrected by the edits of 2026-12-03)"
check 5 "AC 5: ## Supersedes names A10's digest and lists every sealed PNG AC 5 names, by path"
check 6 "AC 6: ## Ratification has a 'Go-ahead: \"…\"' line and a 'Width: \"…\"' line, each with words in it; the frames of the width not chosen are marked not chosen; the amendment no longer calls itself a draft; its ## Manifest hashes exactly its own PNGs"
check 7 "AC 7: FEATURES' “Best of [date]” / league digest row no longer says '(design pending, S270)' and quotes the owner's Width words"
check 8 "AC 8: S270's snapshot records Status done (story_snapshot_status)"
check 9 "no sealed file changed: shell-scoreboard's RATIFIED.md and its PNGs, the other amendments and the PNGs their manifests seal"
check 10 "S270 changed no file outside its fence (shell-scoreboard amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S270.sh) and nothing else under scripts/ or test/"

V="docs/v3/visual/shell-scoreboard"
DIR="$V/amendments"
# The commit S270 started from (origin/stage when its grader was written).
BASE=67f20c00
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

# PNGs in the amendments folder that no other amendment's manifest seals.
own_frames() {
	local f a other m
	for f in $(cd "$DIR" && ls ./*.png 2>/dev/null | sed 's|^\./||'); do
		other=0
		for a in "$DIR"/A[0-9]*.md; do
			[ "$a" = "$A" ] && continue
			m=$(section "$a" Manifest)
			hasre "$m" "^[0-9a-f]{64}  $f\$" && other=1
		done
		[ "$other" = 0 ] && echo "$f"
	done
}

A=$(grep -lE '^# A[0-9]+ .*\(S270\)$' "$DIR"/A[0-9]*.md 2>/dev/null | head -1)

if [ -z "$A" ]; then
	for c in 1 2 3 4 5 6; do bad "$c" "no amendment in $DIR headed '(S270)'"; done
else
	body=$(cat "$A")
	n=$(basename "$A" .md)
	n=${n#A}
	[ "$n" -ge 21 ] 2>/dev/null || bad 1 "$A is numbered below A21 (A19 is S265's and A20 S284's)"
	git cat-file -e "$BASE:$A" 2>/dev/null && bad 1 "$A existed before S270 (A<N> must be the next free number)"
	for ((i = 1; i < n; i++)); do
		[ -f "$DIR/A$i.md" ] || bad 1 "A$n is not the next free number: A$i.md is free"
	done
	for h in Frames Rules Interpretation Components Comparison Supersedes Ratification; do
		grep -qx "## $h" "$A" || bad 1 "$A has no ## $h"
	done
	ratified=0
	hasre "$(section "$A" Ratification)" '^Go-ahead: ".+"$' && ratified=1
	if [ "$ratified" = 0 ]; then
		hasre "$(head -5 "$A")" '[Tt]his amendment is a draft' || bad 1 "$A is not ratified and its opening lines do not say 'This amendment is a draft'"
	fi

	# --- Check 1: the strip at both widths ---------------------------------------------------------------
	for q in "On mobile, I want the best of for the day to be a side scrolling list." \
		"so the last one is always half visible" "Draw both and use a smaller font for the smaller ones" \
		"so it doesn't look like there are more when there aren't"; do
		has "$body" "$q" || bad 1 "$A does not quote the owner's \"$q\""
	done
	frames=$(section "$A" Frames)
	# A ## Frames row: | `<file>` | <pairing> | <width>px | ...
	need() {
		local c="$1" f="$2.png" p="$3" px="$4"
		hasre "$frames" "^\| \`$f\` \| $p \| ${px}px \|" || bad "$c" "## Frames has no \`$f\` row paired with $p at ${px}px"
		[ -f "$DIR/$f" ] || bad "$c" "frame $f is missing"
	}
	for w in 40 27; do
		need 1 "scoreboard-bestof-strip-$w-mobile" mobile 390
		need 1 "scoreboard-bestof-strip-$w-end-mobile" mobile 390
		need 1 "scoreboard-bestof-strip-$w-320-mobile" mobile 320
		need 1 "scoreboard-bestof-strip-$w-loading-mobile" mobile 390
		need 1 "scoreboard-bestof-strip-$w-few-mobile" mobile 390
	done
	for f in $(own_frames); do
		has "$frames" "\`$f\`" || bad 1 "$f is in $DIR but not listed in ## Frames"
	done
	rules=$(section "$A" Rules)
	hasre "$rules" '40%' || bad 1 "## Rules does not give the 40% card width"
	hasre "$rules" '2/7' || bad 1 "## Rules does not give the 2/7 card width"
	# The smaller font is named from Mantine's type scale (VISUAL-DESIGN "Stay on Mantine's type scale").
	hasre "$rules" '2/7.*`(xs|sm|md)`' || bad 1 "## Rules does not name the 2/7 card's font sizes from the type scale (\`xs\`, \`sm\`, \`md\`)"
	# The gradient and the end padding each have a labelled rule (- **Gradient:** … <N>px wide …; - **End padding:**
	# <N>px …), so their widths can be compared: the padding is at least the gradient's width (AC 1).
	grad=$(grep -E '^- \*\*Gradient:\*\*' <<<"$rules" | head -1)
	pad=$(grep -E '^- \*\*End padding:\*\*' <<<"$rules" | head -1)
	gw=$(grep -oE '[0-9]+px wide' <<<"$grad" | head -1 | grep -oE '^[0-9]+')
	pw=$(grep -oE '[0-9]+px' <<<"$pad" | head -1 | grep -oE '^[0-9]+')
	[ -n "$gw" ] || bad 1 "## Rules has no '- **Gradient:**' rule giving its width ('<N>px wide')"
	hasre "$grad" '(#[0-9A-Fa-f]{6}|--bt-)' || bad 1 "## Rules' Gradient rule does not name its colours"
	[ -n "$pw" ] || bad 1 "## Rules has no '- **End padding:**' rule giving it in px"
	[ -n "$gw" ] && [ -n "$pw" ] && [ "$pw" -lt "$gw" ] && bad 1 "the end padding (${pw}px) is less than the gradient's width (${gw}px)"
	# AC 1 as edited 2026-12-04: the 40% strip has a subtle scrollbar and no gradient.
	sb=$(grep -E '^- \*\*Scrollbar:\*\*' <<<"$rules" | head -1)
	[ -n "$sb" ] || bad 1 "## Rules has no '- **Scrollbar:**' rule (the owner's 2026-12-04 \"add a subtle scrollbar\")"
	hasre "$sb" '(#[0-9A-Fa-f]{6}|--bt-)' || bad 1 "## Rules' Scrollbar rule does not name its colours"
	hasre "$sb" '[0-9]+px' || bad 1 "## Rules' Scrollbar rule does not give its size in px"
	hasre "$sb" '40%' || bad 1 "## Rules' Scrollbar rule does not say it is the 40% strip's"
	hasre "$grad" '2/7.*not chosen' || bad 1 "## Rules' Gradient rule does not say it governs only the 2/7 frames, not chosen (the 40% strip has none since 2026-12-04)"
	hasre "$sb" '[Nn]o (gradient|fade)' || bad 1 "## Rules' Scrollbar rule does not say the 40% strip has no gradient"
	has "$body" "Remove the shadow ace add a subtle scrollbar" || bad 1 "$A does not quote the owner's 2026-12-04 \"Remove the shadow ace add a subtle scrollbar\""
	for f in scoreboard-bestof-strip-40-mobile scoreboard-bestof-strip-40-end-mobile scoreboard-bestof-strip-40-320-mobile scoreboard-bestof-strip-40-loading-mobile; do
		r=$(grep -E "^\| \`$f\.png\` \|" <<<"$frames" | head -1)
		hasre "$r" '[Ss]crollbar' || bad 1 "## Frames' $f row does not name its scrollbar"
		hasre "$r" '[Ff]ade|[Gg]radient' && ! hasre "$r" '[Nn]o (fade|gradient)' && bad 1 "## Frames' $f row still draws a fade"
	done
	r=$(grep -E "^\| \`scoreboard-bestof-strip-40-few-mobile\.png\` \|" <<<"$frames" | head -1)
	hasre "$r" '[Nn]o scrollbar' || bad 1 "## Frames' scoreboard-bestof-strip-40-few-mobile row does not say it draws no scrollbar"
	interp=$(section "$A" Interpretation)
	hasre "$interp" '^- \*\*[^*]*[Gg]radient[^*]*\*\*' || bad 1 "## Interpretation has no labelled reading of leaving the gradient out when every clip fits"
	has "$interp" "so it doesn't look like there are more when there aren't" || bad 1 "## Interpretation does not quote \"so it doesn't look like there are more when there aren't\""
	hasre "$interp" '^- \*\*[^*]*[Hh]alf visible[^*]*\*\*' || bad 1 "## Interpretation has no labelled reading of \"half visible\""

	# --- Check 2: the hidden state at every width ------------------------------------------------------------
	need 2 scoreboard-bestof-hidden-mobile mobile 390
	need 2 scoreboard-bestof-hidden-medium medium 768
	need 2 scoreboard-bestof-hidden-desktop desktop 1008
	# AC 2: no Best of at all in the hidden frames, neither its heading nor its loading skeleton.
	for w in mobile medium desktop; do
		row=$(grep -E "^\| \`scoreboard-bestof-hidden-$w\.png\` \|" <<<"$frames" | head -1)
		hasre "$row" '[Nn]o heading' && hasre "$row" '[Nn]o skeleton' ||
			bad 2 "## Frames' scoreboard-bestof-hidden-$w row does not say it draws no heading and no skeleton"
	done
	has "$rules" "It should be hidden until at least half the games are over." || bad 2 "## Rules does not give the half rule in the owner's words"
	has "$rules" "With 15 scheduled and 1 postponed, it shows once 7 of the 14 are final." || bad 2 "## Rules does not give the owner's example"
	hasre "$rules" '[Pp]ostponed.*[Cc]ancel' || bad 2 "## Rules does not leave postponed and cancelled games out of the count"
	has "$rules" 'A20' || bad 2 "## Rules does not say the page's end follows A20"

	# --- Check 3: medium and desktop keep the grid -------------------------------------------------------------
	need 3 scoreboard-bestof-grid-medium medium 768
	need 3 scoreboard-bestof-grid-desktop desktop 1008
	has "$body" "the best of highlights thing should use the grid style highlight layout and the watch first label should go away we don't need that" ||
		bad 3 "$A does not quote the owner's 2026-11-23 words B426 was built on"
	hasre "$body" 'A10.*(rows|ranked).*superseded|superseded.*A10' || bad 3 "$A does not say A10's ranked rows are superseded"

	# --- Check 4: components, placed as instances, the reach ---------------------------------------------
	cs=$(section "$A" Components)
	has "$body" 'wqGKEFlvyxq0ObWZhRJdPF' || bad 4 "$A does not name BT's Figma file"
	has "$cs" 'scoreboard-digest' && has "$cs" '762:22777' || bad 4 "## Components does not name scoreboard-digest (762:22777)"
	hasre "$cs" '[Vv]ideo card' || bad 4 "## Components does not name the video card component"
	hasre "$cs" '[Ii]nstance' || bad 4 "## Components does not say the pieces are placed as instances"
	hasre "$cs" '[Cc]op(y|ies)' || bad 4 "## Components does not say what the copy audit found"
	hasre "$cs" '[Rr]each' || bad 4 "## Components does not name the frames its edit reaches"
	cmp=$(section "$A" Comparison)
	rows=$(grep -E '^\| `[^`]+\.png` \|' <<<"$cmp")
	[ -n "$rows" ] || bad 4 "## Comparison lists no frame"
	while IFS= read -r r; do
		[ -z "$r" ] && continue
		hasre "$r" '\| 0 \|$' || bad 4 "## Comparison row does not end in 0 differing pixels: $r"
		# | Sealed PNG | Figma frame | Before S270 | After S270 | Differing pixels |: the Before and After cells
		# (fields 4 and 5 split on '|') are each a `<64-bit hash>:<bytes>` and must be the same export.
		before=$(awk -F'|' '{gsub(/[ `]/, "", $4); print $4}' <<<"$r")
		after=$(awk -F'|' '{gsub(/[ `]/, "", $5); print $5}' <<<"$r")
		hasre "$before" '^[0-9a-f]{16}:[0-9]+$' && [ "$before" = "$after" ] ||
			bad 4 "## Comparison row's Before and After hashes are not one and the same export: $r"
	done <<<"$rows"

	# --- Check 5: Supersedes -------------------------------------------------------------------------------
	sup=$(section "$A" Supersedes)
	has "$sup" 'A10' || bad 5 "## Supersedes does not name A10's digest"
	for p in shell-scoreboard/scoreboard-mobile.png shell-scoreboard/amendments/scoreboard-digest-hidden-mobile.png \
		shell-scoreboard/amendments/scoreboard-digest-hidden-nonotice-mobile.png \
		shell-scoreboard/amendments/live-marker-scoreboard-quiet-mobile.png shell-scoreboard/amendments/site-footer-mobile.png \
		shell-scoreboard/amendments/site-footer-medium.png shell-scoreboard/amendments/scoreboard-card-height-mobile.png \
		standings-search-settings/amendments/digest-playing-pills-mobile.png \
		standings-search-settings/amendments/digest-playing-pills-medium.png \
		standings-search-settings/amendments/digest-playing-pills-desktop.png \
		standings-search-settings/amendments/digest-playing-pills-noplay-mobile.png \
		standings-search-settings/amendments/digest-playing-pills-noplay-medium.png \
		standings-search-settings/amendments/digest-playing-pills-noplay-desktop.png; do
		has "$sup" "\`$p\`" || bad 5 "## Supersedes does not list \`$p\`"
	done

	# --- Check 6: ratified in the owner's words, with the width -------------------------------------------
	rat=$(section "$A" Ratification)
	goahead=$(grep -E '^Go-ahead: ".+"$' <<<"$rat" | head -1)
	width=$(grep -E '^Width: ".+"$' <<<"$rat" | head -1)
	[ -n "$goahead" ] || bad 6 "## Ratification has no 'Go-ahead: \"…\"' line with the owner's words"
	[ -n "$width" ] || bad 6 "## Ratification has no 'Width: \"…\"' line with the owner's words"
	if [ "$ratified" = 1 ]; then
		hasre "$frames" '[Nn]ot chosen' || bad 6 "## Frames does not mark the frames of the width not chosen"
		hasre "$body" '\*\*Draft|[Tt]his amendment is a draft|not (yet )?ratified' && bad 6 "$A still calls itself a draft"
		manifest=$(section "$A" Manifest | grep -E '^[0-9a-f]{64}  ')
		want=$(own_frames | sort)
		got=$(printf '%s\n' "$manifest" | sed -E 's/^[0-9a-f]{64}  //' | sed '/^$/d' | sort)
		[ -n "$want" ] && [ "$want" = "$got" ] || bad 6 "## Manifest does not list every frame of this amendment exactly once"
		while IFS= read -r line; do
			[ -z "$line" ] && continue
			sum=${line%%  *}
			f=${line#*  }
			[ -f "$DIR/$f" ] || {
				bad 6 "manifest names missing $f"
				continue
			}
			[ "$(shasum -a 256 "$DIR/$f" | cut -d' ' -f1)" = "$sum" ] || bad 6 "SHA-256 mismatch: $f"
		done <<<"$manifest"
	fi

fi

# --- Check 7: FEATURES says which width ----------------------------------------------------------------
row=$(grep -F '| “Best of [date]” / league digest |' docs/v3/FEATURES.md | head -1)
[ -n "$row" ] || bad 7 "FEATURES has no “Best of [date]” / league digest row"
has "$row" '(design pending, S270)' && bad 7 "FEATURES' Best of row still says (design pending, S270)"
words=$(sed -E 's/^Width: "(.*)"$/\1/' <<<"${width:-}")
[ -n "$words" ] && has "$row" "$words" || bad 7 "FEATURES' Best of row does not quote the owner's Width words (none recorded yet, or not in the row)"

# --- Check 8: Status done -----------------------------------------------------------------------------
[ "$(story_snapshot_status S270)" = "done" ] || bad 8 "S270's snapshot does not record Status done"

# --- Check 9: sealed files untouched ------------------------------------------------------------------
story_own_changed_files S270 "$BASE" . >"$TMP/changed.txt"
grep -xF "$V/RATIFIED.md" "$TMP/changed.txt" >/dev/null && bad 9 "S270 changed $V/RATIFIED.md"
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 9 "sealed $f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$DIR"/A[0-9]*.md; do
	[ -n "${A:-}" ] && [ "$a" = "$A" ] && continue
	grep -xF "$a" "$TMP/changed.txt" >/dev/null && bad 9 "S270 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$DIR/$f" ] && [ "$(shasum -a 256 "$DIR/$f" | cut -d' ' -f1)" != "$sum" ] &&
			bad 9 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 10: fence ----------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/shell-scoreboard/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S270\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 10 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S270\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 10 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S270.sh" 2>/dev/null && bad 10 "scripts/verify-S270.sh existed before S270 (it may only be created)"

report "verify-S270"
exit $?
