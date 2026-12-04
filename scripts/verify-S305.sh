#!/usr/bin/env bash
# Grader for story S305: the design for buying and managing BT's one membership on Polar, from the offer to its
# end. S256 settled one membership (monthly or yearly) sold through Polar, and its ADR-019 amendment was accepted on
# 2026-12-03; no design drew where a fan is offered it, leaving for Polar's checkout and coming back, being a member,
# a failed renewal, a cancellation running to its end, or the end. Before drawing, the story asks the owner six
# decisions (AC 1: (a) the price, (b) what the offer promises, (c) who is offered it, (d) managing and cancelling,
# (e) deleting a BT account while a membership runs, (f) whether S306 waits for Polar's written answers) and records
# each as an `**Owner answer:** (<letter>) …` line in its own text. Then a draft standings-search-settings amendment
# headed "(S305)" draws the membership block in Settings' Account section at mobile and desktop (AC 2), as one Figma
# component set placed as instances beside A11's settings-patreon-block (AC 3), ratified in the owner's words
# (AC 4), with FEATURES' Modern membership and Payments / pledges rows quoting the answers (AC 5).
# Amendment numbering: standings-search-settings A13 is planned by S286 (parked, not drawn), so S305 takes A14; the
# next-free-number check skips A13 while S286 has not shipped one.
# Until the owner answers, checks 1 and 5 ask only that each answer line exists and quotes the owner; until the owner
# ratifies, check 4 asks only that a 'Go-ahead: "…"' line exists with words in it. Both are pinned to the literal
# words before the shipping commit (AC 4; rule 7: the grader may change before the shipping commit).
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own checking
# (never `pnpm verify`). Under `set -o pipefail` it never pipes into `grep -q`: text is matched with here-strings.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S305's text carries an '**Owner answer:** (<letter>) …' line for each of (a) the price (a dollar amount, monthly and yearly), (b) what the offer promises, (c) who is offered it (a signed-out visitor, a former backer while their free membership runs, and after it has Ended), (d) managing and cancelling (Polar's customer portal or a cancel step of BT's), (e) deleting a BT account while a membership runs, and (f) whether S306 waits for Polar's written answers, each quoting the owner"
check 2 "AC 2: a standings-search-settings amendment A<N>.md headed '(S305)', the next free number (A13 left to S286), with an **Overrides:** line, ## Frames pairing settings-membership-<state>-mobile.png and -desktop.png for each state (offer, waiting, bought, checkout-cancelled, checkout-failed, member, renewal-failed, cancelled, ended), ## Rules naming when each state shows, its screen-reader names, how it shows beside A11's Found and A12's Ended, and a date in the site's format; ## Interpretation labels the agent's readings (*Agent:*) and leaves room for S289's superfan tier; it says Polar's own pages are never drawn, and that it is a draft until ratified (while no Go-ahead)"
check 3 "AC 3: its ## Components names the settings-membership-block component set by node id with a State=<state> variant for each state, placed as instances, A11's settings-patreon-block (856:17839) placed as an instance beside it, each linked to a node in BT's Figma file, and says the live file is never evidence of what is ratified"
check 4 "AC 4: its ## Ratification has a 'Go-ahead: \"…\"' line with the owner's words (pinned once the owner answers), S305's text carries a **Ratified:** line quoting the same words, the amendment no longer calls itself a draft, and its ## Manifest hashes exactly its own PNGs"
check 5 "AC 5: FEATURES' **Modern membership** row names the amendment, quotes every owner quote on S305's Owner answer lines and the Go-ahead, dated; its **Payments / pledges** row quotes the (a) answer's price"
check 6 "AC 6: S305's snapshot records Status done (story_snapshot_status)"
check 7 "no sealed standings-search-settings file changed: RATIFIED.md, DESIGN.md and their PNGs, the other amendments (A11 and A12 among them) and the PNGs their manifests seal"
check 8 "S305 changed no file outside its fence (standings-search-settings amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S305.sh) and nothing else under scripts/ or test/"

V="docs/v3/visual/standings-search-settings"
D="$V/amendments"
# The commit S305 started from (origin/stage when its grader was written).
BASE=5d9e0e9b
STATES="offer waiting bought checkout-cancelled checkout-failed member renewal-failed cancelled ended"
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

# True when the text in $1 contains the fixed string $2 (no pipe into grep -q).
has() {
	grep -F -- "$2" >/dev/null <<<"$1"
}

# True when the text in $1 matches the extended regex $2.
hasre() {
	grep -E -- "$2" >/dev/null <<<"$1"
}

# PNGs in folder $1 that no amendment there but $2 seals in its manifest.
own_frames() {
	local dir="$1" mine="$2" f a other m
	for f in $(cd "$dir" && ls ./*.png 2>/dev/null | sed 's|^\./||'); do
		other=0
		for a in "$dir"/A[0-9]*.md; do
			[ "$a" = "$mine" ] && continue
			m=$(section "$a" Manifest)
			hasre "$m" "^[0-9a-f]{64}  $f\$" && other=1
		done
		[ "$other" = 0 ] && echo "$f"
	done
}

# --- The story's own text (AC 1 and AC 4's Ratified line) ---------------------------------------------------
node scripts/backlog-vault/text-records.ts newest S305 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S305"
grep -E '^\*\*Owner answer:\*\* \([a-f]\) ' "$TMP/story.md" >"$TMP/answers.txt"
answer() {
	grep -E "^\*\*Owner answer:\*\* \($1\) " "$TMP/answers.txt"
}
for p in a b c d e f; do
	line=$(answer "$p")
	if [ -z "$line" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line in S305's text"
		continue
	fi
	hasre "$line" '\*"[^"]+"\*' || bad 1 "the ($p) answer quotes no owner words (*\"…\"*)"
done
a_line=$(answer a)
[ -z "$a_line" ] || {
	hasre "$a_line" '\$[0-9]' || bad 1 "the (a) answer names no dollar price"
	hasre "$a_line" '[Mm]onth' && hasre "$a_line" '[Yy]ear' || bad 1 "the (a) answer does not settle monthly and yearly"
}
c_line=$(answer c)
[ -z "$c_line" ] || {
	hasre "$c_line" '[Ss]igned[- ]out' || bad 1 "the (c) answer does not settle the signed-out visitor"
	hasre "$c_line" '[Ff]ormer backer' || bad 1 "the (c) answer does not settle a former backer"
	has "$c_line" "Ended" || bad 1 "the (c) answer does not settle a former backer whose free membership has Ended (A12)"
}
d_line=$(answer d)
[ -z "$d_line" ] || hasre "$d_line" '[Pp]ortal|[Cc]ancel' || bad 1 "the (d) answer does not settle managing and cancelling"
e_line=$(answer e)
[ -z "$e_line" ] || hasre "$e_line" '[Dd]elet' || bad 1 "the (e) answer does not settle deleting an account while a membership runs"
f_line=$(answer f)
[ -z "$f_line" ] || has "$f_line" "Polar" || bad 1 "the (f) answer does not settle waiting for Polar's written answers"

A=$(grep -lE '^# A[0-9]+ .*\(S305\)$' "$D"/A[0-9]*.md 2>/dev/null | head -1)
GO=""

if [ -z "$A" ]; then
	for c in 2 3 4 5; do bad "$c" "no amendment in $D headed '(S305)'"; done
else
	# --- Check 2: the amendment, its lines and sections -------------------------------------------------
	n=$(basename "$A" .md)
	n=${n#A}
	git cat-file -e "$BASE:$A" 2>/dev/null && bad 2 "$A existed before S305 (A<N> must be the next free number)"
	for ((i = 1; i < n; i++)); do
		[ -f "$D/A$i.md" ] && continue
		# A13 is planned by S286 (parked, not drawn when S305 began); every other number below must be taken.
		[ "$i" = 13 ] && continue
		bad 2 "A$n is not the next free number: A$i.md is free"
	done
	for h in Frames Rules Interpretation Components "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$A" || bad 2 "$A has no ## $h"
	done
	body=$(cat "$A")
	hasre "$body" '^\*\*Overrides:\*\*' || bad 2 "$A has no **Overrides:** line"
	frames=$(section "$A" Frames)
	for s in $STATES; do
		for w in mobile desktop; do
			f="settings-membership-$s-$w.png"
			hasre "$frames" "^\| \`$f\` \| $w \|" || bad 2 "## Frames has no \`$f\` row paired with $w"
			[ -f "$D/$f" ] || bad 2 "frame $D/$f is missing"
		done
	done
	for f in $(own_frames "$D" "$A"); do
		has "$frames" "\`$f\`" || bad 2 "$f is not listed in $A's ## Frames"
	done
	rules=$(section "$A" Rules)
	for label in Offer Waiting Bought "Checkout cancelled" "Checkout failed" Member "Renewal failed" Cancelled Ended; do
		[ -n "$(rule "$A" "$label")" ] || bad 2 "## Rules has no '- **$label:**' bullet saying when it shows"
	done
	sr=$(rule "$A" "Screen reader")
	if [ -z "$sr" ]; then
		bad 2 "## Rules has no '- **Screen reader:**' bullet"
	else
		hasre "$sr" '[Pp]olite status' || bad 2 "Screen reader: does not say which states are read in a polite status"
		has "$sr" "h3" || bad 2 "Screen reader: does not name the block's h3 title"
	fi
	both=$(rule "$A" "Beside the Patreon block")
	[ -n "$both" ] || bad 2 "## Rules has no '- **Beside the Patreon block:**' bullet saying how it shows with A11's Found and A12's Ended"
	has "$both" "Found" && has "$both" "Ended" || bad 2 "Beside the Patreon block: does not name both A11's Found and A12's Ended"
	hasre "$rules" '(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [0-9]{1,2}, [0-9]{4}' || bad 2 "## Rules writes no date in the site's format (\"Dec 2, 2027\")"
	interp=$(section "$A" Interpretation)
	hasre "$interp" '\*Agent:\*' || bad 2 "## Interpretation labels no reading as the agent's (*Agent:*)"
	hasre "$interp" '[Ss]uperfan' && has "$interp" "S289" || bad 2 "## Interpretation does not leave room for S289's superfan tier"
	hasre "$body" "Polar's own pages.*never drawn|never draws? Polar's own pages" || bad 2 "$A does not say Polar's own pages are never drawn"
	if ! hasre "$body" '^Go-ahead:[[:space:]]*".+"'; then
		hasre "$(head -5 "$A")" '[Tt]his amendment is a draft' || bad 2 "$A is not ratified and its opening lines do not say 'This amendment is a draft'"
	fi

	# --- Check 3: the components --------------------------------------------------------------------------
	cs=$(section "$A" Components)
	has "$body" 'https://www.figma.com/design/wqGKEFlvyxq0ObWZhRJdPF?node-id=' || bad 3 "$A does not link a node in BT's Figma file"
	hasre "$cs" 'settings-membership-block[^|]*[0-9]+:[0-9]+|[0-9]+:[0-9]+[^|]*settings-membership-block' || bad 3 "## Components does not name the settings-membership-block component set by node id"
	for s in Offer Waiting Bought "Checkout cancelled" "Checkout failed" Member "Renewal failed" Cancelled Ended; do
		has "$cs" "State=$s" || bad 3 "## Components does not name the State=$s variant"
	done
	hasre "$cs" '[Ii]nstance' || bad 3 "## Components does not say the blocks are placed as instances"
	has "$cs" "settings-patreon-block" && has "$cs" "856:17839" || bad 3 "## Components does not name A11's settings-patreon-block (856:17839)"
	hasre "$body" 'live (Figma )?file is (never|not) evidence' || bad 3 "$A does not say the live file is never evidence of what is ratified"

	# --- Check 4: ratified, manifest ------------------------------------------------------------------------
	rat=$(section "$A" Ratification)
	GO=$(grep -E '^Go-ahead: ".+"$' <<<"$rat" | head -1 | sed -E 's/^Go-ahead: "(.*)"$/\1/')
	[ -n "$GO" ] || bad 4 "## Ratification has no 'Go-ahead: \"…\"' line with the owner's words"
	if [ -n "$GO" ]; then
		hasre "$body" '\*\*Draft|[Tt]his amendment is a draft|[Nn]ot (yet )?ratified' && bad 4 "$A still calls itself a draft"
		ratl=$(grep -E '^\*\*Ratified:\*\*' "$TMP/story.md" | head -1)
		[ -n "$ratl" ] || bad 4 "no '**Ratified:**' line in S305's text"
		[ -z "$ratl" ] || has "$ratl" "*\"$GO\"*" || bad 4 "S305's **Ratified:** line does not quote the go-ahead *\"$GO\"*"
	fi
	manifest=$(section "$A" Manifest | grep -E '^[0-9a-f]{64}  ')
	want=$(own_frames "$D" "$A" | sort)
	got=$(printf '%s\n' "$manifest" | sed -E 's/^[0-9a-f]{64}  //' | sed '/^$/d' | sort)
	[ -n "$want" ] && [ "$want" = "$got" ] || bad 4 "## Manifest does not list every frame of this amendment exactly once"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] || {
			bad 4 "manifest names missing $D/$f"
			continue
		}
		[ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" = "$sum" ] || bad 4 "SHA-256 mismatch: $D/$f"
	done <<<"$manifest"

	# --- Check 5: FEATURES says what was chosen -----------------------------------------------------------
	row=$(grep -F '| **Modern membership** |' docs/v3/FEATURES.md | head -1)
	pay=$(grep -F '| **Payments / pledges** |' docs/v3/FEATURES.md | head -1)
	[ -n "$row" ] || bad 5 "FEATURES has no '**Modern membership**' row"
	[ -n "$pay" ] || bad 5 "FEATURES has no '**Payments / pledges**' row"
	has "$row" "A$n" || bad 5 "FEATURES' Modern membership row does not name A$n"
	while IFS= read -r q; do
		[ -z "$q" ] && continue
		has "$row" "*\"$q\"*" || bad 5 "FEATURES' Modern membership row does not quote the owner's *\"$q\"*"
	done <<<"$(grep -oE '\*"[^"]+"\*' "$TMP/answers.txt" | sed -E 's/^\*"//; s/"\*$//' | sort -u)"
	while IFS= read -r q; do
		[ -z "$q" ] && continue
		has "$pay" "*\"$q\"*" || bad 5 "FEATURES' Payments / pledges row does not quote the (a) answer's *\"$q\"*"
	done <<<"$(answer a | grep -oE '\*"[^"]+"\*' | sed -E 's/^\*"//; s/"\*$//' | sort -u)"
	if [ -n "$GO" ]; then
		has "$row" "*\"$GO\"*" || bad 5 "FEATURES' Modern membership row does not quote the Go-ahead *\"$GO\"*"
		hasre "$row" "$(sed 's/[][\\.*^$()+?{}|]/\\&/g' <<<"$GO")\"\\*[^|]*20[0-9]{2}-[0-9]{2}-[0-9]{2}" || bad 5 "FEATURES' Modern membership row does not date the Go-ahead"
	else
		bad 5 "no Go-ahead words to find in FEATURES' Modern membership row"
	fi
fi

# --- Check 6: Status done -----------------------------------------------------------------------------------
[ "$(story_snapshot_status S305)" = "done" ] || bad 6 "S305's snapshot does not record Status done"

# --- Check 7: sealed files untouched ------------------------------------------------------------------------
story_own_changed_files S305 "$BASE" . >"$TMP/changed.txt"
for s in RATIFIED.md DESIGN.md; do
	grep -xF "$V/$s" "$TMP/changed.txt" >/dev/null && bad 7 "S305 changed $V/$s"
done
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 7 "sealed $V/$f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$D"/A[0-9]*.md; do
	[ -n "$A" ] && [ "$a" = "$A" ] && continue
	grep -xF "$a" "$TMP/changed.txt" >/dev/null && bad 7 "S305 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] && [ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" != "$sum" ] && bad 7 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 8: fence -----------------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/standings-search-settings/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S305\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 8 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S305\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 8 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S305.sh" 2>/dev/null && bad 8 "scripts/verify-S305.sh existed before S305 (it may only be created)"

report "verify-S305"
exit $?
