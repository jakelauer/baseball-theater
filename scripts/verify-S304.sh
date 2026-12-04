#!/usr/bin/env bash
# Grader for story S304: a design story that draws the Patreon block in Settings once the membership BT gave a
# former backer has ended (the "Ended" state), which S258's ratified standings-search-settings A11 leaves undrawn
# (Found stays only "while the membership BT gave runs", A11 line 34). The owner chose (2026-12-03, through
# /pending) "Draw an "Ended" state (Recommended)", and the end date in "Site's format (Recommended)" ("Dec 2,
# 2027", web/src/format/datetime.ts). It draws a draft amendment headed "(S304)", the next free number, with
# settings-patreon-ended-mobile.png and settings-patreon-ended-desktop.png (AC 1), the state as a new variant of
# A11's settings-patreon-block component set (856:17839) with its reach proved as S282's AC 3 does, by 1×
# exports before and after the edit that are byte-identical (AC 2), ratified in the owner's words (AC 3), with
# FEATURES' Patreon connection row saying what was ratified (AC 4). A design story writes no code.
# Until the owner ratifies, check 4 asks only that a 'Go-ahead: "…"' line exists with words in it; once the owner
# answers, check 4 is updated before the shipping commit to pin the literal words (rule 7: the grader may change
# before the shipping commit).
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own checking
# (never `pnpm verify`). Under `set -o pipefail` it never pipes into `grep -q` (a pipe closed early fails the
# pipeline at random): text is matched with here-strings or `>/dev/null`.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: a standings-search-settings amendment A<N>.md headed '(S304)', the next free number, quotes \"Draw an \"Ended\" state (Recommended)\" and \"Site's format (Recommended)\", has an **Overrides:** line, its ## Rules have an '- **Ended:**' bullet naming when the block is Ended (on and after the membership's end day) with the end date in the site's format (\"Dec 2, 2027\"), and a '- **Screen reader:**' bullet for Ended in A11 line 38's form (the group \"Patreon\", the h3 title, a polite status, the date read in full); its ## Interpretation labels the agent's proposals (*Agent:*) for the title, the sentence, the tier line and the action; it says it is a draft until ratified (checked while no Go-ahead)"
check 2 "AC 1: its ## Frames lists settings-patreon-ended-mobile.png paired with mobile and settings-patreon-ended-desktop.png paired with desktop, both present, and every PNG it adds"
check 3 "AC 2: its ## Components names the settings-patreon-block component set (856:17839) and its new State=Ended variant, placed as instances, links a node in BT's Figma file, lists every frame outside its own that places the set and proves the reach by 1× exports before and after the edit that are byte-identical, each as a '<node id> <SHA-256>' row, every page digest rebuilt from those rows matching its page row, and says the live file is never evidence of what is ratified"
check 4 "AC 3: its ## Ratification has a 'Go-ahead: \"…\"' line with the owner's words in it (pinned to the literal words once the owner answers), it no longer calls itself a draft, and its ## Manifest hashes exactly its own PNGs"
check 5 "AC 4: FEATURES' Patreon connection row says what the block shows once the membership has ended, quotes *\"Draw an \"Ended\" state (Recommended)\"* (2026-12-03), names the amendment and quotes its Go-ahead words, dated"
check 6 "AC 5: S304's snapshot records Status done (story_snapshot_status)"
check 7 "no sealed standings-search-settings file changed: RATIFIED.md, DESIGN.md and their PNGs, the other amendments and the PNGs their manifests seal"
check 8 "S304 changed no file outside its fence (standings-search-settings amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S304.sh) and nothing else under scripts/ or test/"

V="docs/v3/visual/standings-search-settings"
D="$V/amendments"
# The commit S304 started from (origin/stage when its grader was written).
BASE=492b2259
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

# Rebuild each page's digest from the per-frame rows of ## Components ($1 file, $2 its Components text): the first 16
# hex digits of the SHA-256 of the page's sorted lines "<node id> <SHA-256>", each followed by "|" (S282's form),
# must equal both digests on that page's row, and the page's frame count its row's count.
page_digests() {
	local a="$1" cs="$2" pages=0 page n d1 d2 lines got count
	while IFS='|' read -r _ page n d1 d2 _; do
		page=$(sed -E 's/^ +| +$//g' <<<"$page")
		n=$(tr -d ' ' <<<"$n")
		d1=$(tr -d ' `' <<<"$d1")
		d2=$(tr -d ' `' <<<"$d2")
		pages=$((pages + 1))
		lines=$(grep -E '^\| `[0-9]+:[0-9]+` \| `[^`]+` \| [^|]+ \| `[0-9a-f]{64}` \|$' <<<"$cs" |
			awk -F'|' -v p="$page" '{g=$4; gsub(/^ +| +$/, "", g); if (g == p) {id=$2; h=$5; gsub(/[ `]/, "", id); gsub(/[ `]/, "", h); print id " " h}}' |
			LC_ALL=C sort)
		count=$(grep -c . <<<"$lines")
		got=$(printf '%s|' $(sed 's/ /\x1f/' <<<"$lines") | tr '\037' ' ' | shasum -a 256 | cut -c1-16)
		[ "$count" = "$n" ] || bad 3 "$a: page '$page' lists $n frames on its digest row but $count per-frame rows"
		[ "$got" = "$d1" ] && [ "$got" = "$d2" ] ||
			bad 3 "$a: page '$page' digest rebuilt from its per-frame rows is $got, not its row's $d1 / $d2"
	done < <(grep -E '^\| [^|`]+ \| [0-9]+ \| `[0-9a-f]{16}` \| `[0-9a-f]{16}` \|$' <<<"$cs")
	[ "$pages" -gt 0 ] || bad 3 "$a's ## Components has no page digest row"
}

A=$(grep -lE '^# A[0-9]+ .*\(S304\)$' "$D"/A[0-9]*.md 2>/dev/null | head -1)
GO=""

if [ -z "$A" ]; then
	for c in 1 2 3 4 5; do bad "$c" "no amendment in $D headed '(S304)'"; done
else
	# --- Check 1: the amendment, its lines and sections -------------------------------------------------
	n=$(basename "$A" .md)
	n=${n#A}
	git cat-file -e "$BASE:$A" 2>/dev/null && bad 1 "$A existed before S304 (A<N> must be the next free number)"
	for ((i = 1; i < n; i++)); do
		[ -f "$D/A$i.md" ] || bad 1 "A$n is not the next free number: A$i.md is free"
	done
	for h in Frames Rules Interpretation Components "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$A" || bad 1 "$A has no ## $h"
	done
	body=$(cat "$A")
	for q in 'Draw an "Ended" state (Recommended)' "Site's format (Recommended)"; do
		has "$body" "$q" || bad 1 "$A does not quote the owner's \"$q\""
	done
	hasre "$body" '^\*\*Overrides:\*\*' || bad 1 "$A has no **Overrides:** line"
	ended=$(rule "$A" Ended)
	if [ -z "$ended" ]; then
		bad 1 "## Rules has no '- **Ended:**' bullet"
	else
		hasre "$ended" '[Oo]n and after' || bad 1 "Ended: does not say the block is Ended on and after the membership's end day"
		hasre "$ended" 'end (day|date)' || bad 1 "Ended: does not name the membership's end day as the boundary"
		hasre "$ended" '(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [0-9]{1,2}, [0-9]{4}' || bad 1 "Ended: does not write the end date in the site's format (\"Dec 2, 2027\")"
	fi
	sr=$(rule "$A" "Screen reader")
	if [ -z "$sr" ]; then
		bad 1 "## Rules has no '- **Screen reader:**' bullet"
	else
		has "$sr" "Ended" || bad 1 "Screen reader: does not say what is read for Ended"
		has "$sr" '"Patreon"' || bad 1 "Screen reader: does not name the group \"Patreon\""
		has "$sr" "h3" || bad 1 "Screen reader: does not make the title an h3"
		hasre "$sr" '[Pp]olite status' || bad 1 "Screen reader: does not read Ended in a polite status"
		hasre "$sr" '(January|February|March|April|May|June|July|August|September|October|November|December) [0-9]{1,2}, [0-9]{4}' || bad 1 "Screen reader: does not read the date in full (\"December 2, 2027\")"
	fi
	interp=$(section "$A" Interpretation)
	hasre "$interp" '\*Agent:\*' || bad 1 "## Interpretation labels no reading as the agent's (*Agent:*)"
	for w in title sentence tier action; do
		hasre "$interp" "\\*Agent:\\*.*$w" || bad 1 "## Interpretation labels no proposal of the $w as the agent's"
	done
	if ! hasre "$body" '^Go-ahead:[[:space:]]*".+"'; then
		hasre "$(head -5 "$A")" '[Tt]his amendment is a draft' || bad 1 "$A is not ratified and its opening lines do not say 'This amendment is a draft'"
	fi

	# --- Check 2: the frames ------------------------------------------------------------------------------
	frames=$(section "$A" Frames)
	for w in mobile desktop; do
		f="settings-patreon-ended-$w.png"
		hasre "$frames" "^\| \`$f\` \| $w \|" || bad 2 "## Frames has no \`$f\` row paired with $w"
		[ -f "$D/$f" ] || bad 2 "frame $D/$f is missing"
	done
	for f in $(own_frames "$D" "$A"); do
		has "$frames" "\`$f\`" || bad 2 "$f is not listed in $A's ## Frames"
	done

	# --- Check 3: the component and its reach ----------------------------------------------------------
	cs=$(section "$A" Components)
	has "$body" 'https://www.figma.com/design/wqGKEFlvyxq0ObWZhRJdPF?node-id=' || bad 3 "$A does not link a node in BT's Figma file"
	has "$cs" "settings-patreon-block" && has "$cs" "856:17839" || bad 3 "## Components does not name settings-patreon-block (856:17839)"
	has "$cs" "State=Ended" || bad 3 "## Components does not name the new State=Ended variant"
	hasre "$cs" '[Ii]nstance' || bad 3 "## Components does not say the block is placed as instances"
	hasre "$cs" '[Rr]each' || bad 3 "## Components does not name the frames its edit reaches"
	has "$cs" 'byte-identical' || bad 3 "## Components does not prove the reach by exports that are byte-identical before and after the edit"
	hasre "$cs" '^\| `[0-9]+:[0-9]+` \| `[^`]+` \| [^|]+ \| `[0-9a-f]{64}` \|$' || bad 3 "## Components lists no reached frame's '<node id> <SHA-256>' row"
	page_digests "$A" "$cs"
	hasre "$body" 'live (Figma )?file is (never|not) evidence' || bad 3 "$A does not say the live file is never evidence of what is ratified"

	# --- Check 4: ratified, manifest ------------------------------------------------------------------------
	rat=$(section "$A" Ratification)
	GO=$(grep -E '^Go-ahead: ".+"$' <<<"$rat" | head -1 | sed -E 's/^Go-ahead: "(.*)"$/\1/')
	[ -n "$GO" ] || bad 4 "## Ratification has no 'Go-ahead: \"…\"' line with the owner's words"
	# Pinned before the shipping commit (AC 3, rule 7): the owner's literal go-ahead of 2026-12-04, chosen through /pending.
	[ -z "$GO" ] || [ "$GO" = "Ratify" ] || bad 4 "## Ratification's Go-ahead is not the owner's literal words \"Ratify\""
	if [ -n "$GO" ]; then
		hasre "$body" '\*\*Draft|[Tt]his amendment is a draft|[Nn]ot (yet )?ratified' && bad 4 "$A still calls itself a draft"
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

	# --- Check 5: FEATURES says what was ratified ---------------------------------------------------------
	row=$(grep -F '| **Patreon connection** |' docs/v3/FEATURES.md | head -1)
	[ -n "$row" ] || bad 5 "FEATURES has no '**Patreon connection**' row"
	has "$row" '*"Draw an "Ended" state (Recommended)"*' || bad 5 "FEATURES' row does not quote *\"Draw an \"Ended\" state (Recommended)\"*"
	hasre "$row" 'Ended" state \(Recommended\)"\*[^|]*2026-12-03|2026-12-03[^|]*Draw an "Ended" state' || bad 5 "FEATURES' row does not date \"Draw an \"Ended\" state (Recommended)\" 2026-12-03"
	hasre "$row" '[Ee]nded' || bad 5 "FEATURES' row does not say what the block shows once the membership has ended"
	has "$row" "A$n" || bad 5 "FEATURES' row does not name A$n"
	if [ -n "$GO" ]; then
		has "$row" "*\"$GO\"*" || bad 5 "FEATURES' row does not quote the Go-ahead *\"$GO\"*"
		hasre "$row" "$(sed 's/[][\\.*^$()+?{}|]/\\&/g' <<<"$GO")\"\\*[^|]*20[0-9]{2}-[0-9]{2}-[0-9]{2}" || bad 5 "FEATURES' row does not date the Go-ahead"
	else
		bad 5 "no Go-ahead words to find in FEATURES' Patreon connection row"
	fi
fi

# --- Check 6: Status done -----------------------------------------------------------------------------------
[ "$(story_snapshot_status S304)" = "done" ] || bad 6 "S304's snapshot does not record Status done"

# --- Check 7: sealed files untouched ------------------------------------------------------------------------
story_own_changed_files S304 "$BASE" . >"$TMP/changed.txt"
for s in RATIFIED.md DESIGN.md; do
	grep -xF "$V/$s" "$TMP/changed.txt" >/dev/null && bad 7 "S304 changed $V/$s"
done
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 7 "sealed $V/$f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$D"/A[0-9]*.md; do
	[ -n "$A" ] && [ "$a" = "$A" ] && continue
	grep -xF "$a" "$TMP/changed.txt" >/dev/null && bad 7 "S304 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] && [ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" != "$sum" ] && bad 7 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 8: fence -----------------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/standings-search-settings/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S304\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 8 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S304\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 8 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S304.sh" 2>/dev/null && bad 8 "scripts/verify-S304.sh existed before S304 (it may only be created)"

report "verify-S304"
exit $?
