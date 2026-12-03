#!/usr/bin/env bash
# Grader for story S231: a design story for where a pitch type's season results (S230's data) show in the game rooms,
# and when, so a callout is not repeated for every batter (owner, 2026-11-28: "as long as it's not repetitive for every
# single batter"). It asks the owner one question before drawing (AC 1: surfaces, triggers, repeat limit, sample floor,
# the earlier-season notice's words and place, and Hide Scores for an earlier season's totals), then draws a game-rooms
# amendment headed "(S231)" (AC 2) whose callout is one Figma component placed on A9's and A10's components (AC 3),
# ratified in the owner's words (AC 4). A design story writes no code.
# Frame names are the grader's reading (AC 2 names none): `<room>-pitchtype-<state>-<width>.png`, <room> one of
# live, plays, box (the surfaces AC 1 may choose), <state> `callout` (a trigger fires), `none` (the same moment, no
# trigger), `hidden` (Hide Scores on) and `earlier` (an earlier season's game, under the notice). The rooms drawn are
# read from the amendment's frames until the owner answers; then this grader is updated before the shipping commit
# (CLAUDE.md, rule 7) to pin the chosen rooms, the owner's literal answer, the notice's words and the Hide Scores rule
# for an earlier season's totals (AC 2), and the go-ahead's literal words (AC 4).
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own checking (never
# `pnpm verify`). Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an
# early-exiting grep -q gives the writer SIGPIPE, so a present match could report as missing.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S231's text carries an **Owner answer:** line that quotes the question asked and the owner's words (*\"…\"*), and settles the surfaces (Live, Plays, Box or a player view), the triggers, the repeat limit, the sample floor (PA), the earlier-season notice and Hide Scores"
check 2 "AC 2: a game-rooms amendment A<N>.md headed '(S231)', N above every amendment number at S231's base, draws for each chosen room <room>-pitchtype-callout and -none at mobile, medium and desktop and -hidden and -earlier at mobile at least, each exported and listed with its width (and every own frame listed); its ## Rules give the triggers, the repeat limit, the sample floor, the S230 fields each callout shows, how each number is written (.211, 24%), the current season's numbers from before the game, the earlier-season notice (full-season only) and Hide Scores (A3, and A8 for the Box room); a Box room drawing is S207's build as its base (A8, the pitching table)"
check 3 "AC 3: ## Components names the callout as one component (or a component set whose variants cover its kinds) placed as instances, the frames drawn on A9's play-row, pitch-view and pitch-accordion-row with A10's 'Savant video' property, BT's Figma file and its section's node, says the live file is never evidence of what is ratified, and, if it edits a shared component, lists every frame placing it (A10's twelve plays-savant-* frames among them) with the 0-pixel re-export proof"
check 4 "AC 4: the amendment's ## Ratification has 'Ratified by:', 'Date: YYYY-MM-DD' and a quoted 'Go-ahead: \"…\"' line, it no longer calls itself a draft, every open question is answered in quotes, and its ## Manifest hashes exactly its own PNGs"
check 5 "AC 5: S231's snapshot records Status done (story_snapshot_status)"
check 6 "no sealed game-rooms file changed: RATIFIED.md, DESIGN.md and the PNGs RATIFIED.md seals, the other amendments and the PNGs their manifests seal"
check 7 "S231 changed no file outside its fence (docs/v3/visual/game-rooms/amendments/, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S231.sh) and nothing else under scripts/ or test/"

# The commit S231 started from (origin/stage when its grader was written).
BASE=02fa6c7b
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Lines of section "## <name>" in a file.
section() {
	awk -v h="## $2" '$0==h{f=1;next} /^## /{f=0} f' "$1"
}

# The body of the bullet "- **<label>:** …" in a file's ## Rules (empty when absent).
rule() {
	section "$1" Rules | awk -v l="- **$2:**" 'index($0, l)==1{print substr($0, length(l)+1)}' | sed 's/^[[:space:]]*//'
}

# PNGs in the amendments folder that no other amendment's manifest there seals.
own_frames() {
	local dir="$1" mine="$2" f a other
	for f in $(cd "$dir" && ls ./*.png 2>/dev/null | sed 's|^\./||'); do
		other=0
		for a in "$dir"/A[0-9]*.md; do
			[ "$a" = "$mine" ] && continue
			grep -qE "^[0-9a-f]{64}  $f\$" <<<"$(section "$a" Manifest)" && other=1
		done
		[ "$other" = 0 ] && echo "$f"
	done
}

# Every frame in a ## Frames table row at <width>: prints the export names paired with it.
frames_at() {
	section "$1" Frames | awk -F'|' -v w=" $2 " '$3==w{print $2}' | sed -E 's/^[[:space:]]*`?//; s/`?[[:space:]]*$//'
}

RD="docs/v3/visual/game-rooms/amendments"
# The amendment in $RD headed "(S231)", or nothing.
AR=$(grep -lE '^# A[0-9]+ .*\(S231\)$' "$RD"/A[0-9]*.md 2>/dev/null | head -1)

# --- Check 1: AC 1's owner answer --------------------------------------------------------------------
node scripts/backlog-vault/text-records.ts newest S231 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S231"
ans=$(grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md")
if [ -z "$ans" ]; then
	bad 1 "no '**Owner answer:**' line in S231's text"
else
	grep -qE '\*"[^"]+"\*' <<<"$ans" || bad 1 "the Owner answer quotes no owner words (*\"…\"*)"
	grep -qiE 'asked' <<<"$ans" && grep -qE '\?' <<<"$ans" || bad 1 "the Owner answer does not quote the question asked"
	grep -qiE 'Live|Plays|Box|player view' <<<"$ans" || bad 1 "the Owner answer does not name a surface (Live, Plays, Box or a player view)"
	grep -qiE 'trigger|put-?away|strikeout|first time|best|worst' <<<"$ans" || bad 1 "the Owner answer does not settle what makes a callout appear"
	grep -qiE 'once|repeat|per batter|per game|per pitch type' <<<"$ans" || bad 1 "the Owner answer does not settle how often a callout may repeat"
	grep -qE '[0-9]+ ?PA|plate appearances' <<<"$ans" || bad 1 "the Owner answer does not settle the sample floor (PA)"
	grep -qiE 'notice|iffy' <<<"$ans" || bad 1 "the Owner answer does not settle the earlier-season notice"
	grep -qiE 'Hide Scores' <<<"$ans" || bad 1 "the Owner answer does not settle what Hide Scores does to an earlier season's totals"
fi

# --- Check 2: the amendment, its frames and rules ------------------------------------------------------
ROOMS=""
if [ -z "$AR" ]; then
	bad 2 "no amendment in $RD headed '(S231)'"
else
	n=$(basename "$AR" .md | tr -d A)
	maxbase=0
	for m in $(git ls-tree --name-only "$BASE" "$RD/" 2>/dev/null | grep -oE '/A[0-9]+\.md$' | grep -oE '[0-9]+'); do
		[ "$m" -gt "$maxbase" ] && maxbase=$m
	done
	[ "$n" -gt "$maxbase" ] || bad 2 "$AR is numbered A$n, not above A$maxbase, the highest at S231's base"
	for l in Adds Overrides; do
		grep -qE "^\*\*$l:\*\*" "$AR" || bad 2 "$AR has no **$l:** line"
	done
	for h in Frames Rules Components Interpretation "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$AR" || bad 2 "$AR has no ## $h"
	done
	fr=$(section "$AR" Frames)
	for r in live plays box; do
		grep -qF "\`$r-pitchtype-" <<<"$fr" && ROOMS="$ROOMS $r"
	done
	[ -n "$ROOMS" ] || bad 2 "## Frames draws no room (no <live|plays|box>-pitchtype-* frame)"
	for r in $ROOMS; do
		for s in callout none; do
			for w in mobile medium desktop; do
				f="$r-pitchtype-$s-$w.png"
				[ -f "$RD/$f" ] || bad 2 "frame $f is missing"
				grep -qxF "$f" <<<"$(frames_at "$AR" "$w")" || bad 2 "## Frames has no \`$f\` row paired with $w"
			done
		done
		for s in hidden earlier; do
			f="$r-pitchtype-$s-mobile.png"
			[ -f "$RD/$f" ] || bad 2 "frame $f is missing"
			grep -qxF "$f" <<<"$(frames_at "$AR" mobile)" || bad 2 "## Frames has no \`$f\` row paired with mobile"
		done
	done
	for f in $(own_frames "$RD" "$AR"); do
		grep -qF "\`$f\`" <<<"$fr" || bad 2 "$f is not listed in ## Frames"
	done
	for l in Triggers Repeat "Sample floor" Fields Numbers "Before the game" "Earlier seasons" "Hide Scores"; do
		[ -n "$(rule "$AR" "$l")" ] || bad 2 "## Rules has no '- **$l:**' bullet"
	done
	grep -qiE 'once|per batter|per game|per pitch type' <<<"$(rule "$AR" Repeat)" || bad 2 "Repeat: does not give a repeat limit a test can check"
	grep -qE '[0-9]+ ?PA' <<<"$(rule "$AR" "Sample floor")" || bad 2 "Sample floor: does not give a floor in PA"
	fd=$(rule "$AR" Fields)
	grep -qE 'battingAverage|slugging|whiffRate|strikeoutRate|putAwayRate|hardHitRate|usage' <<<"$fd" || bad 2 "Fields: names none of S230's rates (PitchTypeRates)"
	grep -qE 'plateAppearances' <<<"$fd" || bad 2 "Fields: does not name the count the floor reads (plateAppearances)"
	nb=$(rule "$AR" Numbers)
	grep -qE '`\.[0-9]{3}`' <<<"$nb" && grep -qE '`[0-9]+%`' <<<"$nb" || bad 2 "Numbers: does not show how an average (e.g. \`.211\`) and a rate (e.g. \`24%\`) are written"
	bg=$(rule "$AR" "Before the game")
	grep -qF 'before-game' <<<"$bg" && grep -qiE 'none of|never' <<<"$bg" || bad 2 "Before the game: does not say a current-season callout's numbers (before-game) include none of the game's result"
	es=$(rule "$AR" "Earlier seasons")
	grep -qF 'full-season' <<<"$es" && grep -qiE 'notice' <<<"$es" && grep -qiE 'only' <<<"$es" || bad 2 "Earlier seasons: does not say the notice shows for full-season answers only"
	hs=$(rule "$AR" "Hide Scores")
	grep -qF 'A3' <<<"$hs" || bad 2 "Hide Scores: does not say how game-rooms A3's Hide Scores applies"
	grep -qiE 'put-?away|strikeout' <<<"$hs" || bad 2 "Hide Scores: does not say what happens to a callout that reveals a result (a strikeout's put-away pitch)"
	grep -qiE 'full-season|earlier season' <<<"$hs" || bad 2 "Hide Scores: does not say what happens to an earlier season's full totals"
	if [[ " $ROOMS " == *" box "* ]]; then
		grep -qF 'A8' <<<"$hs" || bad 2 "Hide Scores: draws the Box room but does not say how A8 applies"
		bx=$(rule "$AR" "Box room")
		[ -n "$bx" ] || bad 2 "## Rules has no '- **Box room:**' bullet though it draws the Box room"
		grep -qF 'S207' <<<"$bx" && grep -qF 'A8' <<<"$bx" && grep -qiE 'pitching table' <<<"$bx" ||
			bad 2 "Box room: does not draw S207's build (the pitching table) as its base, A8 recording no ratified frame of it"
	fi
fi

# --- Check 3: components ---------------------------------------------------------------------------------
if [ -z "$AR" ]; then
	bad 3 "no amendment, so no components"
else
	cs=$(section "$AR" Components)
	grep -qiE 'callout' <<<"$cs" && grep -qiE 'component' <<<"$cs" || bad 3 "## Components does not name the callout's component"
	grep -qiE 'instance' <<<"$cs" || bad 3 "## Components does not say the callout is placed as instances"
	for c in play-row pitch-view pitch-accordion-row; do
		grep -qF "$c" <<<"$cs" || bad 3 "## Components does not name A9's $c"
	done
	grep -qF 'Savant video' <<<"$cs" || bad 3 "## Components does not say how A10's 'Savant video' property is set"
	grep -qF 'wqGKEFlvyxq0ObWZhRJdPF' "$AR" || bad 3 "$AR does not name BT's Figma file"
	grep -qE 'wqGKEFlvyxq0ObWZhRJdPF\?node-id=[0-9]+-[0-9]+' "$AR" || bad 3 "$AR does not link its section's node"
	grep -qiE 'live (Figma )?file is (never|not) evidence' "$AR" || bad 3 "$AR does not say the live file is never evidence of what is ratified"
	# A shared component edited: "**Edits:** none" says it edits none; anything else names what it edits.
	ed=$(grep -E '^\*\*Edits:\*\*' <<<"$cs" | head -1)
	[ -n "$ed" ] || bad 3 "## Components has no '**Edits:**' line (the shared components it edits, or 'none')"
	if [ -n "$ed" ] && ! grep -qiE '^\*\*Edits:\*\*[[:space:]]*none\.?[[:space:]]*$' <<<"$ed"; then
		for s in pitch linkout notyet hidden; do
			for w in mobile medium desktop; do
				grep -qF "plays-savant-$s-$w" <<<"$cs" || bad 3 "## Components edits a shared component but does not list A10's plays-savant-$s-$w"
			done
		done
		grep -qiE '0 pixels' <<<"$cs" || bad 3 "## Components edits a shared component but gives no 0-pixel re-export proof of its reach"
	fi
fi

# --- Check 4: ratified, quoted, manifest ---------------------------------------------------------------
if [ -z "$AR" ]; then
	bad 4 "no amendment, so no ratification"
else
	rat=$(section "$AR" Ratification)
	grep -qE '^Ratified by:[[:space:]]*[^[:space:]]' <<<"$rat" || bad 4 "no 'Ratified by:' line in ## Ratification"
	grep -qE '^Date:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]]*$' <<<"$rat" || bad 4 "no 'Date: YYYY-MM-DD' line in ## Ratification"
	grep -qE '^Go-ahead:[[:space:]]*".+"' <<<"$rat" || bad 4 "no quoted 'Go-ahead: \"…\"' line in ## Ratification"
	grep -qiE 'Draft, not ratified|awaiting ratification|\*\*Draft' "$AR" && bad 4 "$AR still calls itself a draft"
	oq=$(section "$AR" "Open questions" | sed '/^[[:space:]]*$/d')
	if [ -n "$oq" ] && [ "$oq" != "None." ]; then
		while IFS= read -r q; do
			[ -z "$q" ] && continue
			grep -qE '\*\*Answered [0-9]{4}-[0-9]{2}-[0-9]{2}:\*\* \*".+"\*' <<<"$q" || bad 4 "unanswered or unquoted: $(cut -c1-60 <<<"$q")…"
		done <<<"$(grep -E '^[0-9]+\. ' <<<"$oq")"
	fi
	manifest=$(section "$AR" Manifest | grep -E '^[0-9a-f]{64}  ')
	want=$(own_frames "$RD" "$AR" | sort)
	got=$(sed -E 's/^[0-9a-f]{64}  //' <<<"$manifest" | sed '/^$/d' | sort)
	[ -n "$want" ] && [ "$want" = "$got" ] || bad 4 "## Manifest does not list every frame of this amendment exactly once"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$RD/$f" ] || {
			bad 4 "manifest names missing $f"
			continue
		}
		[ "$(shasum -a 256 "$RD/$f" | cut -d' ' -f1)" = "$sum" ] || bad 4 "SHA-256 mismatch: $f"
	done <<<"$manifest"
fi

# --- Check 5: Status done ----------------------------------------------------------------------------
[ "$(story_snapshot_status S231)" = "done" ] || bad 5 "S231's snapshot does not record Status done"

# --- Check 6: sealed files untouched -----------------------------------------------------------------
story_own_changed_files S231 "$BASE" . >"$TMP/changed.txt"
V=docs/v3/visual/game-rooms
for s in RATIFIED.md DESIGN.md; do
	grep -qxF "$V/$s" "$TMP/changed.txt" && bad 6 "S231 changed $V/$s"
done
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 6 "sealed $V/$f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$RD"/A[0-9]*.md; do
	[ -n "$AR" ] && [ "$a" = "$AR" ] && continue
	grep -qxF "$a" "$TMP/changed.txt" && bad 6 "S231 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$RD/$f" ] && [ "$(shasum -a 256 "$RD/$f" | cut -d' ' -f1)" != "$sum" ] && bad 6 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 7: fence ----------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/game-rooms/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S231\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 7 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S231\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 7 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S231.sh" 2>/dev/null && bad 7 "scripts/verify-S231.sh existed before S231 (it may only be created)"

report "verify-S231"
exit $?
