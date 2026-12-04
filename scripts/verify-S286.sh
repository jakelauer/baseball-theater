#!/usr/bin/env bash
# Grader for story S286: a design story for signing in with Discord and for Settings' list of a fan's sign-in
# methods, with linking and unlinking Discord. It first asks the owner three questions (AC 1: (a) where a fan
# picks Discord, (b) the words for a refused Discord sign-in, (c) whether a matching verified email joins the
# account at once), then draws a standings-search-settings amendment headed "(S286)" with the Account
# section's Sign-in methods block in each state at mobile and desktop (AC 2), and a shell-scoreboard
# amendment headed "(S286)" with the refused sign-in at /sign-in/callback (and, if (a) chose BT's side, the
# sign-in choice) at mobile, medium and desktop; the block as one Figma component set (AC 3), each amendment
# ratified in the owner's words (AC 4), with FEATURES' Discord row naming the amendments and quoting the
# answers (AC 5). A design story writes no code.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`).
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an
# early-exiting grep -q gives the writer SIGPIPE, so a present match could report as missing.
# Readings (the grader's, before the owner answers; rule 7 lets it change before the shipping commit):
# - AC 1's answers are `**Owner answer:** (a) …`, `(b) …`, `(c) …`, each naming the question ("asked") and
#   quoting the owner (*"…"*), so AC 5 can find the quotes. (a) chose BT's side when its line says "BT's side".
# - The refused sign-in at /sign-in/callback is a shell page (no surface draws it yet), so it is drawn in the
#   shell-scoreboard amendment at the shell's three widths, whichever way (a) is answered.
# - The recent-sign-in state is drawn unless the amendment's "Recent sign-in" rule says it is not needed.
# Frame names: settings-signin-<state>-<mobile|desktop>.png for the Sign-in methods block's states: unlinked
# (Link Discord), waiting (Discord answering), linked (the Discord name and Unlink), unlink-confirm, taken
# (that Discord account signs in to another BT account), failed (with a way to try again) and reauth (a
# recent sign-in first); signin-refused-<mobile|medium|desktop>.png and, for BT's side,
# signin-choice-<mobile|medium|desktop>.png.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S286's text carries an **Owner answer:** line for each of (a) where a fan picks Discord (Logto's page or BT's side), (b) the words for a refused Discord sign-in at /sign-in/callback, and (c) whether a matching verified email joins the account at once or asks first, each naming its question and quoting the owner"
check 2 "AC 2: a standings-search-settings amendment headed '(S286)' draws settings-signin-<state>-<mobile|desktop> for every state (unlinked, waiting, linked, unlink-confirm, taken, failed, and reauth unless its Recent sign-in rule says none is needed), each exported and listed with its width, has **Adds:**/**Overrides:** lines, ## Rules for the email (no unlink) and each state (Failed with a way to try again; Unlink confirm saying Discord sign-in re-links it if (c) chose joining at once) with what a screen reader reads, ## Interpretation labelling the agent's readings"
check 3 "AC 2: a shell-scoreboard amendment headed '(S286)' draws signin-refused-<mobile|medium|desktop> (and signin-choice-<w> when (a) chose BT's side), listed with widths, with **Overrides:**, a Refused rule at /sign-in/callback, a Screen reader rule and ## Interpretation"
check 4 "AC 3: the standings-search-settings amendment's ## Components names the Sign-in methods block as one component set whose variants cover the states, placed as instances; both amendments name BT's Figma file, link a node, and say the live file is never evidence of what is ratified"
check 5 "AC 4: each S286 amendment is ratified (Ratified by, a dated Date, a quoted Go-ahead in ## Ratification), no longer calls itself a draft, answers every open question in quotes, its ## Manifest hashes exactly its own PNGs, and S286's text carries a **Ratified:** line quoting each go-ahead"
check 6 "AC 5: FEATURES' Discord row names each S286 amendment and quotes every owner quote of AC 1 (a)-(c)"
check 7 "AC 6: S286's snapshot records Status done (story_snapshot_status)"
check 8 "no sealed standings-search-settings or shell-scoreboard file changed: RATIFIED.md, DESIGN.md and their PNGs, the other amendments and the PNGs their manifests seal"
check 9 "S286 changed no file outside its fence (the two surfaces' amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S286.sh) and nothing else under scripts/ or test/"

# The commit S286 started from (origin/stage when its grader was written).
BASE=5d9e0e9b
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

# Fails <check> unless <dir>/<name>-<w>.png exists and is listed at <w> in <amendment>'s ## Frames.
need_frame() {
	local c="$1" amd="$2" dir="$3" name="$4" w="$5" f="$4-$5.png"
	[ -f "$dir/$f" ] || bad "$c" "frame $f is missing"
	grep -qxF "$f" <<<"$(frames_at "$amd" "$w")" || bad "$c" "## Frames has no \`$f\` row paired with $w"
}

SV="docs/v3/visual/standings-search-settings"
SD="$SV/amendments"
HV="docs/v3/visual/shell-scoreboard"
HD="$HV/amendments"
SA=$(grep -lE '^# A[0-9]+ .*\(S286\)$' "$SD"/A[0-9]*.md 2>/dev/null | head -1)
HA=$(grep -lE '^# A[0-9]+ .*\(S286\)$' "$HD"/A[0-9]*.md 2>/dev/null | head -1)

node scripts/backlog-vault/text-records.ts newest S286 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S286"

# --- Check 1: the owner's answers ---------------------------------------------------------------------
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b c; do
	lines=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt")
	if [ -z "$lines" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	while IFS= read -r line; do
		grep -qiF 'asked' <<<"$line" || bad 1 "a ($p) answer does not name the question it answers"
		grep -qE '\*"[^"]+"\*' <<<"$line" || bad 1 "a ($p) answer quotes no owner words (*\"…\"*)"
	done <<<"$lines"
done
ansa=$(grep -E '^\*\*Owner answer:\*\* \(a\) ' "$TMP/answers.txt")
ansb=$(grep -E '^\*\*Owner answer:\*\* \(b\) ' "$TMP/answers.txt")
ansc=$(grep -E '^\*\*Owner answer:\*\* \(c\) ' "$TMP/answers.txt")
[ -n "$ansa" ] && { grep -qiE "Logto's (own )?(sign-in )?page|BT's side" <<<"$ansa" || bad 1 "the (a) answer does not say whether Discord is picked on Logto's page or BT's side"; }
[ -n "$ansb" ] && { grep -qF '/sign-in/callback' <<<"$ansb" || bad 1 "the (b) answer does not name /sign-in/callback"; }
[ -n "$ansc" ] && { grep -qiE 'at once|asks? (the fan )?first' <<<"$ansc" || bad 1 "the (c) answer does not settle joining at once or asking first"; }
bt_side=0
grep -qF "BT's side" <<<"$ansa" && bt_side=1
join_now=0
grep -qiE 'at once' <<<"$ansc" && join_now=1

# --- Check 2: the Settings amendment ------------------------------------------------------------------
if [ -z "$SA" ]; then
	bad 2 "no amendment in $SD headed '(S286)'"
else
	for l in Adds Overrides; do
		grep -qE "^\*\*$l:\*\*" "$SA" || bad 2 "$SA has no **$l:** line"
	done
	for h in Frames Rules Interpretation Components "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$SA" || bad 2 "$SA has no ## $h"
	done
	states="unlinked waiting linked unlink-confirm taken failed"
	recent=$(rule "$SA" "Recent sign-in")
	[ -n "$recent" ] || bad 2 "## Rules has no '- **Recent sign-in:**' bullet"
	grep -qiE 'not needed|needs none|no recent sign-in' <<<"$recent" || states="$states reauth"
	for s in $states; do
		for w in mobile desktop; do
			need_frame 2 "$SA" "$SD" "settings-signin-$s" "$w"
		done
	done
	for f in $(own_frames "$SD" "$SA"); do
		grep -qF "\`$f\`" <<<"$(section "$SA" Frames)" || bad 2 "$f is not listed in ## Frames"
	done
	for l in Email "Not linked" Waiting Linked "Unlink confirm" "Already linked elsewhere" Failed "Screen reader"; do
		[ -n "$(rule "$SA" "$l")" ] || bad 2 "## Rules has no '- **$l:**' bullet"
	done
	grep -qiE 'no unlink|cannot be unlinked|can.t be unlinked' <<<"$(rule "$SA" Email)" || bad 2 "Email: does not say the email has no unlink"
	grep -qiE 'try again' <<<"$(rule "$SA" Failed)" || bad 2 "Failed: gives no way to try again"
	if [ "$join_now" = 1 ]; then
		grep -qiE 're-?link' <<<"$(rule "$SA" "Unlink confirm")" || bad 2 "Unlink confirm: does not say signing in with Discord again re-links it"
	fi
	sr=$(rule "$SA" "Screen reader")
	for l in "Not linked" Waiting Linked "Unlink confirm" "Already linked elsewhere" Failed; do
		grep -qF "$l" <<<"$sr" || bad 2 "Screen reader: does not say what is read for $l"
	done
	grep -qiE 'Agent' <<<"$(section "$SA" Interpretation)" || bad 2 "## Interpretation labels no agent reading"
fi

# --- Check 3: the shell amendment ---------------------------------------------------------------------
if [ -z "$HA" ]; then
	bad 3 "no amendment in $HD headed '(S286)'"
else
	grep -qE '^\*\*Overrides:\*\*' "$HA" || bad 3 "$HA has no **Overrides:** line"
	for h in Frames Rules Interpretation "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$HA" || bad 3 "$HA has no ## $h"
	done
	names="signin-refused"
	[ "$bt_side" = 1 ] && names="$names signin-choice"
	for n in $names; do
		for w in mobile medium desktop; do
			need_frame 3 "$HA" "$HD" "$n" "$w"
		done
	done
	for f in $(own_frames "$HD" "$HA"); do
		grep -qF "\`$f\`" <<<"$(section "$HA" Frames)" || bad 3 "$f is not listed in ## Frames"
	done
	grep -qF '/sign-in/callback' <<<"$(rule "$HA" Refused)" || bad 3 "## Rules has no Refused bullet naming /sign-in/callback"
	[ -n "$(rule "$HA" "Screen reader")" ] || bad 3 "## Rules has no '- **Screen reader:**' bullet"
	grep -qiE 'Agent' <<<"$(section "$HA" Interpretation)" || bad 3 "## Interpretation labels no agent reading"
fi

# --- Check 4: components ------------------------------------------------------------------------------
if [ -z "$SA" ] || [ -z "$HA" ]; then
	bad 4 "an amendment is missing, so no components"
else
	cs=$(section "$SA" Components)
	grep -qiE 'sign-in methods' <<<"$cs" || bad 4 "## Components does not name the Sign-in methods block"
	grep -qiE 'component set' <<<"$cs" && grep -qiE 'variant' <<<"$cs" || bad 4 "## Components does not name the block's component set and its variants"
	grep -qiE 'instance' <<<"$cs" || bad 4 "## Components does not say it is placed as instances"
	for a in "$SA" "$HA"; do
		grep -qE 'wqGKEFlvyxq0ObWZhRJdPF\?node-id=[0-9]+-[0-9]+' "$a" || bad 4 "$a does not link a node in BT's Figma file"
		grep -qiE 'live (Figma )?file is (never|not) evidence' "$a" || bad 4 "$a does not say the live file is never evidence of what is ratified"
	done
fi

# --- Check 5: ratified, quoted, manifest --------------------------------------------------------------
ratl=$(grep -E '^\*\*Ratified:\*\*' "$TMP/story.md" | head -1)
[ -n "$ratl" ] || bad 5 "no '**Ratified:**' line in S286's text"
for pair in "$SA:$SD" "$HA:$HD"; do
	A="${pair%%:*}"
	D="${pair#*:}"
	if [ -z "$A" ]; then
		bad 5 "an amendment in $D is missing, so no ratification"
		continue
	fi
	rat=$(section "$A" Ratification)
	grep -qE '^Ratified by:[[:space:]]*[^[:space:]]' <<<"$rat" || bad 5 "$A: no 'Ratified by:' line"
	grep -qE '^Date:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]]*$' <<<"$rat" || bad 5 "$A: no 'Date: YYYY-MM-DD' line"
	go=$(grep -E '^Go-ahead:[[:space:]]*".+"' <<<"$rat" | head -1 | sed -E 's/^Go-ahead:[[:space:]]*"//; s/"[[:space:]]*$//')
	[ -n "$go" ] || bad 5 "$A: no quoted 'Go-ahead: \"…\"' line in ## Ratification"
	[ -n "$go" ] && [ -n "$ratl" ] && { grep -qF "*\"$go\"*" <<<"$ratl" || bad 5 "the **Ratified:** line does not quote $A's go-ahead *\"$go\"*"; }
	grep -qiE 'Draft, not ratified|awaiting ratification|\*\*Draft' "$A" && bad 5 "$A still calls itself a draft"
	oq=$(section "$A" "Open questions" | sed '/^[[:space:]]*$/d')
	if [ -n "$oq" ] && [ "$oq" != "None." ]; then
		while IFS= read -r q; do
			[ -z "$q" ] && continue
			grep -qE '\*\*Answered [0-9]{4}-[0-9]{2}-[0-9]{2}:\*\* \*".+"\*' <<<"$q" ||
				bad 5 "$A: unanswered or unquoted: $(cut -c1-60 <<<"$q")…"
		done <<<"$(grep -E '^[0-9]+\. ' <<<"$oq")"
	fi
	manifest=$(section "$A" Manifest | grep -E '^[0-9a-f]{64}  ')
	want=$(own_frames "$D" "$A" | sort)
	got=$(sed -E 's/^[0-9a-f]{64}  //' <<<"$manifest" | sed '/^$/d' | sort)
	[ -n "$want" ] && [ "$want" = "$got" ] || bad 5 "$A: ## Manifest does not list every frame of this amendment exactly once"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] || {
			bad 5 "$A: manifest names missing $f"
			continue
		}
		[ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" = "$sum" ] || bad 5 "SHA-256 mismatch: $f"
	done <<<"$manifest"
done

# --- Check 6: FEATURES names the amendments and quotes the answers ------------------------------------
row=$(grep -F '| **Discord** |' docs/v3/FEATURES.md)
[ -n "$row" ] || bad 6 "FEATURES has no '**Discord**' row"
[ -n "$SA" ] && { grep -qF "standings-search-settings $(basename "$SA" .md)" <<<"$row" || bad 6 "FEATURES' Discord row does not name standings-search-settings $(basename "$SA" .md)"; }
[ -n "$HA" ] && { grep -qF "shell-scoreboard $(basename "$HA" .md)" <<<"$row" || bad 6 "FEATURES' Discord row does not name shell-scoreboard $(basename "$HA" .md)"; }
[ -z "$SA" ] && bad 6 "no Settings amendment to name in FEATURES"
n=0
for p in a b c; do
	while IFS= read -r q; do
		[ -z "$q" ] && continue
		n=$((n + 1))
		grep -qF "*\"$q\"*" <<<"$row" || bad 6 "FEATURES' row does not quote the ($p) answer's *\"$q\"*"
	done <<<"$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt" | grep -oE '\*"[^"]+"\*' | sed -E 's/^\*"//; s/"\*$//')"
done
[ "$n" -gt 0 ] || bad 6 "no quoted owner answer to (a)-(c) to find in FEATURES"

# --- Check 7: Status done -----------------------------------------------------------------------------
[ "$(story_snapshot_status S286)" = "done" ] || bad 7 "S286's snapshot does not record Status done"

# --- Check 8: sealed files untouched ------------------------------------------------------------------
story_own_changed_files S286 "$BASE" . >"$TMP/changed.txt"
for pair in "$SV:$SA" "$HV:$HA"; do
	V="${pair%%:*}"
	mine="${pair#*:}"
	for s in RATIFIED.md DESIGN.md; do
		grep -qxF "$V/$s" "$TMP/changed.txt" && bad 8 "S286 changed $V/$s"
	done
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 8 "sealed $V/$f changed"
	done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
	for a in "$V"/amendments/A[0-9]*.md; do
		[ -n "$mine" ] && [ "$a" = "$mine" ] && continue
		grep -qxF "$a" "$TMP/changed.txt" && bad 8 "S286 changed another amendment, $a"
		while IFS= read -r line; do
			[ -z "$line" ] && continue
			sum=${line%%  *}
			f=${line#*  }
			[ -f "$V/amendments/$f" ] && [ "$(shasum -a 256 "$V/amendments/$f" | cut -d' ' -f1)" != "$sum" ] &&
				bad 8 "$f sealed by $(basename "$a") changed"
		done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
	done
done

# --- Check 9: fence -----------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/standings-search-settings/amendments/|docs/v3/visual/shell-scoreboard/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S286\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 9 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S286\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 9 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S286.sh" 2>/dev/null && bad 9 "scripts/verify-S286.sh existed before S286 (it may only be created)"

report "verify-S286"
exit $?
