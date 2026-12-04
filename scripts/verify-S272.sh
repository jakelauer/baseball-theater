#!/usr/bin/env bash
# Grader for story S272: a design story for a finished game's pre-built highlight playlists (the owner,
# 2026-11-30: "I also want a feature to have some pre-built playlists for the game highlights") and the
# player playing several clips as one reel. It asks the owner three player questions before drawing the
# player (AC 1), then draws one game-shell amendment headed "(S272)": the Videos room's Playlists category
# (AC 2), its Hide Scores state (AC 3) and the player in reel mode (AC 4), with shared pieces as Figma
# components and their reach proved (AC 5), ratified in the owner's words (AC 6), and FEATURES' Videos row
# saying what was ratified (AC 7). A design story writes no code.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`).
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an
# early-exiting grep -q gives the writer SIGPIPE, so a present match could report as missing.
# AC 1's answers are recorded one per decision as `**Owner answer:** (a) …` to `(c) …` (the grader's reading
# of "one question per decision", as S263's grader reads it). Until the owner answers, check 1 asks only that
# each line exists and quotes the owner; once answered, the literal words are pinned here before the shipping
# commit (rule 7), as check 6's Go-ahead and Bar words are.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S272's text carries an **Owner answer:** line for each of (a) the reel's controls, (b) full screen on an iPhone and (c) the corner player, each quoting the owner"
check 2 "AC 2: a game-shell amendment (A10 or later) headed '(S272)' draws videos-playlists-<mobile|medium|desktop>, -few-mobile, -byteam-mobile and -live-mobile, each exported and listed with its width (every own frame listed); its ## Rules give the 3+ rule and the after-the-game rule in the owner's words, each playlist's membership, and the filters; its ## Interpretation labels the agent's readings; it says it is a draft until ratified or is ratified"
check 3 "AC 3: the amendment draws videos-playlists-hidden-<mobile|desktop>, -unhidden-mobile and -unhidden-none-mobile, its ## Rules quote the owner's Hide Scores answer and say the button shows on every final game, and its ## Interpretation says how long the choice lasts"
check 4 "AC 4: the amendment draws player-reel-dialog-<mobile|medium|desktop>, player-reel-stage-desktop, player-reel-skipped-mobile, player-reel-end-mobile and player-reel-failed-mobile (with A8's Failed property), and its ## Accessibility states Space, the arrows, Page Up / Page Down, Home / End, the slider's reading and the polite cut announcement"
check 5 "AC 5: ## Components makes the playlist card a variant or property of the video card component (video-meta) and the reel a variant or property of video-player (448:4176), placed as instances, names BT's Figma file and links its section's node, lists every frame placing video-player (the video-player-savant-* frames among them) and proves the reach with 0 differing pixels"
check 6 "AC 6: the amendment's ## Ratification has a quoted Go-ahead: \"…\" line and a quoted Bar: \"…\" line, and its ## Manifest hashes exactly its own PNGs"
check 7 "AC 7: FEATURES' Game → Videos / highlights row no longer says 'design pending, S272', names the amendment and quotes the owner's Bar words"
check 8 "AC 8: S272's snapshot records Status done (story_snapshot_status)"
check 9 "no sealed game-shell file changed: RATIFIED.md, DESIGN.md and their PNGs, the other amendments and the PNGs their manifests seal"
check 10 "S272 changed no file outside its fence (docs/v3/visual/game-shell/amendments/, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S272.sh) and nothing else under scripts/ or test/"

# The commit S272 started from (origin/stage when its grader was written).
BASE=55546a4e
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

# PNGs in an amendments folder that no other amendment's manifest there seals.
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

# A frame <file> at <width> must be exported and listed: reports against check <id>.
frame() {
	local id="$1" f="$2" w="$3"
	[ -f "$SD/$f" ] || bad "$id" "frame $f is missing"
	grep -qxF "$f" <<<"$(frames_at "$AS" "$w")" || bad "$id" "## Frames has no \`$f\` row paired with $w"
}

SD="docs/v3/visual/game-shell/amendments"
AS=$(grep -lE '^# A[0-9]+ .*\(S272\)$' "$SD"/A[0-9]*.md 2>/dev/null | head -1)

# --- Check 1: AC 1's owner answers -----------------------------------------------------------------
node scripts/backlog-vault/text-records.ts newest S272 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S272"
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b c; do
	line=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt" | head -1)
	if [ -z "$line" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	grep -qE '\*"[^"]+"\*' <<<"$line" || bad 1 "the ($p) answer quotes no owner words (*\"…\"*)"
done
grep -qiE 'control' <<<"$(grep -E '^\*\*Owner answer:\*\* \(a\) ' "$TMP/answers.txt")" || bad 1 "the (a) answer does not name the reel's controls"
grep -qiE 'iPhone|full screen' <<<"$(grep -E '^\*\*Owner answer:\*\* \(b\) ' "$TMP/answers.txt")" || bad 1 "the (b) answer does not name full screen on an iPhone"
grep -qiE 'corner' <<<"$(grep -E '^\*\*Owner answer:\*\* \(c\) ' "$TMP/answers.txt")" || bad 1 "the (c) answer does not name the corner player"

# --- Check 2: the Playlists category -----------------------------------------------------------------
if [ -z "$AS" ]; then
	bad 2 "no amendment in $SD headed '(S272)'"
else
	n=$(sed -E 's|.*/A([0-9]+)\.md$|\1|' <<<"$AS")
	[ "$n" -ge 10 ] || bad 2 "$AS is numbered below A10 (S263 holds A8, S282 A9)"
	for h in Frames Rules Components Interpretation Accessibility Ratification Manifest; do
		grep -qx "## $h" "$AS" || bad 2 "$AS has no ## $h"
	done
	for w in mobile medium desktop; do
		frame 2 "videos-playlists-$w.png" "$w"
	done
	for s in few byteam live; do
		frame 2 "videos-playlists-$s-mobile.png" mobile
	done
	for f in $(own_frames "$SD" "$AS"); do
		grep -qF "\`$f\`" <<<"$(section "$AS" Frames)" || bad 2 "$f is not listed in ## Frames"
	done
	grep -qF '3+ videos' <<<"$(rule "$AS" "Three or more")" || bad 2 "## Rules has no '- **Three or more:**' bullet quoting the owner's \"3+ videos\""
	grep -qiF 'after the game ends' <<<"$(rule "$AS" "After the game")" || bad 2 "## Rules has no '- **After the game:**' bullet in the owner's words (after the game ends)"
	grep -qF 'top category' <<<"$(section "$AS" Rules)" || bad 2 "## Rules does not quote the owner's \"top category\""
	for l in "Each team" "Home runs" "Replays and challenges" "Defense" "Highest impact" "Filters"; do
		[ -n "$(rule "$AS" "$l")" ] || bad 2 "## Rules has no '- **$l:**' bullet"
	done
	grep -qF 'home_run' <<<"$(rule "$AS" "Home runs")" || bad 2 "Home runs: does not say a clip is one when its at-bat ended in a home run (home_run)"
	rc=$(rule "$AS" "Replays and challenges")
	for t in abs challenge replay 'playLink'; do
		grep -qF "$t" <<<"$rc" || bad 2 "Replays and challenges: does not name '$t'"
	done
	grep -qF 'defense' <<<"$(rule "$AS" Defense)" || bad 2 "Defense: does not say it reads MLB's defense tag"
	hi=$(rule "$AS" "Highest impact")
	grep -qE '10 percentage points' <<<"$hi" && grep -qF 'rankHighlightGroupsByImpact' <<<"$hi" || bad 2 "Highest impact: does not give the 10-point bar from rankHighlightGroupsByImpact"
	grep -qF 'highlights' <<<"$(rule "$AS" "Each team")" || bad 2 "Each team: does not say it takes the Game highlights group (highlights)"
	it=$(section "$AS" Interpretation)
	for t in 'game order' 'no stored play' 'Game highlights' 'one clip per home run' 'abs' 'defense' '10' 'MP4' 'gamePhase' 'Home runs' 'Highest impact' 'every final game' 'filter' 'two players'; do
		grep -qiF "$t" <<<"$it" || bad 2 "## Interpretation does not cover '$t'"
	done
	grep -qiE 'for the owner.s ratification|for ratification' <<<"$it" || bad 2 "## Interpretation does not mark its readings for the owner's ratification"
	grep -qiE 'link' <<<"$(section "$AS" Rules)" && grep -qF 'B424' "$AS" || bad 2 "the amendment does not say a playlist is a link (B424)"
	grep -qiE '\*\*Draft|draft until|Ratified' <<<"$(sed -n '1,5p' "$AS")" || bad 2 "the amendment's head does not say it is a draft until ratified"
fi

# --- Check 3: Hide Scores ----------------------------------------------------------------------------
if [ -n "$AS" ]; then
	frame 3 videos-playlists-hidden-mobile.png mobile
	frame 3 videos-playlists-hidden-desktop.png desktop
	frame 3 videos-playlists-unhidden-mobile.png mobile
	frame 3 videos-playlists-unhidden-none-mobile.png mobile
	hs=$(rule "$AS" "Hide Scores")
	grep -qF 'Hide revealing ones with a button to unhide them and a note about why' <<<"$hs" || bad 3 "Hide Scores: does not quote the owner's answer"
	grep -qiF 'every final game' <<<"$hs" || bad 3 "Hide Scores: does not say the button shows on every final game"
	grep -qiE 'visit|this game' <<<"$(section "$AS" Interpretation)" || bad 3 "## Interpretation does not say how long the choice lasts"
	grep -qF 'highlightTitle' "$AS" || bad 3 "the amendment does not say titles follow highlightTitle"
else
	bad 3 "no amendment headed '(S272)'"
fi

# --- Check 4: the reel player ------------------------------------------------------------------------
if [ -n "$AS" ]; then
	for w in mobile medium desktop; do
		frame 4 "player-reel-dialog-$w.png" "$w"
	done
	frame 4 player-reel-stage-desktop.png desktop
	for s in skipped end failed; do
		frame 4 "player-reel-$s-mobile.png" mobile
	done
	grep -qF 'Failed' <<<"$(rule "$AS" "Reel failed")" && grep -qF 'A8' <<<"$(rule "$AS" "Reel failed")" || bad 4 "## Rules has no '- **Reel failed:**' bullet drawn with A8's Failed property"
	ac=$(section "$AS" Accessibility)
	for t in Space '←' '→' 'Page Up' 'Page Down' Home End slider 'Clip 2 of 5' polite 'focus'; do
		grep -qF "$t" <<<"$ac" || bad 4 "## Accessibility does not cover '$t'"
	done
else
	bad 4 "no amendment headed '(S272)'"
fi

# --- Check 5: components and reach -------------------------------------------------------------------
if [ -n "$AS" ]; then
	cs=$(section "$AS" Components)
	grep -qF 'video-meta' <<<"$cs" || bad 5 "## Components does not name the video card component's video-meta part"
	grep -qF '448:4176' <<<"$cs" || bad 5 "## Components does not edit video-player (448:4176)"
	grep -qiE 'variant|property' <<<"$cs" || bad 5 "## Components does not make the card and reel a variant or property"
	grep -qiE 'instance' <<<"$cs" || bad 5 "## Components does not say it is placed as instances"
	grep -qF 'video-player-savant-' <<<"$cs" || bad 5 "## Components does not list the video-player-savant-* frames video-player reaches"
	grep -qiE '0 (differing )?pixels' <<<"$cs" || bad 5 "## Components does not prove the reach with 0 differing pixels"
	grep -qF 'wqGKEFlvyxq0ObWZhRJdPF' "$AS" || bad 5 "the amendment does not name BT's Figma file"
	grep -qE 'wqGKEFlvyxq0ObWZhRJdPF\?node-id=[0-9]+-[0-9]+' "$AS" || bad 5 "the amendment does not link its section's node"
	grep -qiE 'live (Figma )?file is (never|not) evidence' "$AS" || bad 5 "the amendment does not say the live file is never evidence of what is ratified"
else
	bad 5 "no amendment headed '(S272)'"
fi

# --- Check 6: ratification and manifest --------------------------------------------------------------
if [ -n "$AS" ]; then
	rat=$(section "$AS" Ratification)
	grep -qE '^Go-ahead:[[:space:]]*".+"' <<<"$rat" || bad 6 "no quoted 'Go-ahead: \"…\"' line in ## Ratification"
	grep -qE '^Bar:[[:space:]]*".+"' <<<"$rat" || bad 6 "no quoted 'Bar: \"…\"' line in ## Ratification"
	manifest=$(section "$AS" Manifest | grep -E '^[0-9a-f]{64}  ')
	want=$(own_frames "$SD" "$AS" | sort)
	got=$(sed -E 's/^[0-9a-f]{64}  //' <<<"$manifest" | sed '/^$/d' | sort)
	[ -n "$want" ] && [ "$want" = "$got" ] || bad 6 "## Manifest does not list every frame of this amendment exactly once"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$SD/$f" ] || {
			bad 6 "manifest names missing $f"
			continue
		}
		[ "$(shasum -a 256 "$SD/$f" | cut -d' ' -f1)" = "$sum" ] || bad 6 "SHA-256 mismatch: $f"
	done <<<"$manifest"
else
	bad 6 "no amendment headed '(S272)'"
fi

# --- Check 7: FEATURES -------------------------------------------------------------------------------
row=$(grep -F '| Game → Videos / highlights |' docs/v3/FEATURES.md)
[ -n "$row" ] || bad 7 "FEATURES has no 'Game → Videos / highlights' row"
grep -qF 'design pending, S272' <<<"$row" && bad 7 "FEATURES' row still says 'design pending, S272'"
if [ -n "$AS" ]; then
	an=$(sed -E 's|.*/(A[0-9]+)\.md$|\1|' <<<"$AS")
	grep -qF "$an" <<<"$row" || bad 7 "FEATURES' row does not name $an"
	bar=$(section "$AS" Ratification | sed -nE 's/^Bar:[[:space:]]*"(.+)".*$/\1/p' | head -1)
	[ -n "$bar" ] && grep -qF "$bar" <<<"$row" || bad 7 "FEATURES' row does not quote the owner's Bar words"
else
	bad 7 "no amendment headed '(S272)' to name"
fi

# --- Check 8: Status done ----------------------------------------------------------------------------
[ "$(story_snapshot_status S272)" = "done" ] || bad 8 "S272's snapshot does not record Status done"

# --- Check 9: sealed files untouched -----------------------------------------------------------------
story_own_changed_files S272 "$BASE" . >"$TMP/changed.txt"
V=docs/v3/visual/game-shell
for s in RATIFIED.md DESIGN.md; do
	grep -qxF "$V/$s" "$TMP/changed.txt" && bad 9 "S272 changed $V/$s"
done
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 9 "sealed $V/$f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$V"/amendments/A[0-9]*.md; do
	[ -n "$AS" ] && [ "$a" = "$AS" ] && continue
	grep -qxF "$a" "$TMP/changed.txt" && bad 9 "S272 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$V/amendments/$f" ] && [ "$(shasum -a 256 "$V/amendments/$f" | cut -d' ' -f1)" != "$sum" ] &&
			bad 9 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 10: fence ---------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/game-shell/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S272\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 10 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S272\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 10 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S272.sh" 2>/dev/null && bad 10 "scripts/verify-S272.sh existed before S272 (it may only be created)"

report "verify-S272"
exit $?
