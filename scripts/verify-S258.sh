#!/usr/bin/env bash
# Grader for story S258: a design story for a former Patreon backer linking Patreon once in Settings and
# seeing what BT found and the thanks or benefit BT gives. It first checks what Patreon's API v2 shows about
# a former backer (AC 1), then asks the owner what the benefit is and whether a claim outlives the account
# (AC 2), then draws a standings-search-settings amendment headed "(S258)" with the Account section's Patreon
# block in each state at mobile and desktop (AC 3), the block as one Figma component set (AC 4), ratified in
# the owner's words (AC 5), with FEATURES' Patreon connection row quoting the answers (AC 6). A design story
# writes no code.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own
# checking (never `pnpm verify`).
# Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an
# early-exiting grep -q gives the writer SIGPIPE, so a present match could report as missing.
# AC 2's answers are recorded one per decision as `**Owner answer:** (a) …`, `(b) …` and `(c) …` (the grader's
# reading of "one question per decision"; (a) may take more than one line, one per part of its decision),
# each naming the question it answers ("asked") and quoting the owner (*"…"*), so AC 6 can find the quotes.
# (c) is asked because AC 1 found that a former backer's tier can't be read once the tiers are retired
# (`currently_entitled_tiers` names only what a member is entitled to now). Once the owner answers, check 2
# pins the literal words, and once the owner ratifies, check 5 pins the go-ahead (rule 7: the grader may
# change before the shipping commit).
# The owner answered on 2026-12-03 (through /pending; each answer is the label of the option chosen):
# Benefit *"Membership by what they gave (Recommended)"*, Superfan *"No, membership only (Recommended)"*,
# Unlink *"Both go (Recommended)"* (the three (a) lines), Claim once *"Yes, kept for good (Recommended)"*
# ((b)) and Snapshot *"Yes, snapshot first (Recommended)"* ((c)). Check 2 pins those words; check 3 pins
# what they make the frames say: the Found state's words from the chosen option ("Thanks for backing
# Baseball Theater on Patreon" and "Your membership is on us until"), its old tier beside the total (the
# Snapshot option: "the Found state shows the old tier as well as the total"), and A3's "Manage on Patreon"
# and "Unlink Patreon" repealed and its linked and not-linked frames overridden (the Unlink option: "A11
# overrides A3's linked and not-linked frames").
# Frame names: settings-patreon-<state>-<mobile|desktop>.png, one per AC 3 state: offer (signed in, not yet
# linked), looking (back from Patreon while BT looks), found (a former or current backer found), none (no
# pledge found), failed (refused or failed, with a retry) and claimed (already claimed).

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S258's text carries a **Patreon API check:** line naming the identity and identity.memberships scopes, patron_status, currently_entitled_tiers, lifetime support (campaign_lifetime_support_cents), pledge_relationship_start, the creator's /api/oauth2/v2/members/{id}, whether a former backer's membership is listed, and a docs.patreon.com URL with the date read"
check 2 "AC 2: S258's text carries an **Owner answer:** line for each of (a) the benefit, its words and A3's Unlink / Manage on Patreon, (b) whether a claim outlives a deleted account (ADR-028), and (c) whether BT snapshots BT's campaign members before the tiers retire, each naming its question and quoting the owner, with the owner's 2026-12-03 words: (a) 'Membership by what they gave (Recommended)', 'No, membership only (Recommended)', 'Both go (Recommended)'; (b) 'Yes, kept for good (Recommended)'; (c) 'Yes, snapshot first (Recommended)'"
check 3 "AC 3: a standings-search-settings amendment headed '(S258)' draws settings-patreon-<state>-<mobile|desktop> for every state (offer, looking, found, none, failed, claimed), each exported and listed with its width (and every own frame listed), says what of A3 it overrides or repeals (A3's linked and not-linked frames overridden, 'Manage on Patreon' and 'Unlink Patreon' repealed), and its ## Rules give each state (Failed with a way to try again; Found saying 'Thanks for backing Baseball Theater on Patreon' and 'Your membership is on us until', with the old tier and the total) and what a screen reader reads for each"
check 4 "AC 4: the amendment's ## Components name the Patreon block as one component set whose variants cover the states, placed as instances; it names BT's Figma file, links its section's node, and says the live file is never evidence of what is ratified"
check 5 "AC 5: the amendment is ratified (Ratified by, a dated Date, a quoted Go-ahead in ## Ratification), no longer calls itself a draft, answers every open question in quotes, its ## Manifest hashes exactly its own PNGs, and S258's text carries a **Ratified:** line quoting the same go-ahead; both quote the owner's 2026-12-03 words 'It's fine for now. I'll change the design a bit later' and 'Yes, ratify now' (the Go-ahead)"
check 6 "AC 6: FEATURES' Patreon connection row quotes every owner quote of AC 2 (a)-(c)"
check 7 "AC 7: S258's snapshot records Status done (story_snapshot_status)"
check 8 "no sealed standings-search-settings file changed: RATIFIED.md, DESIGN.md and their PNGs, the other amendments and the PNGs their manifests seal"
check 9 "S258 changed no file outside its fence (standings-search-settings amendments, docs/v3/VISUAL-DESIGN.md, docs/v3/FEATURES.md, docs/v3/backlog/, docs/v3/audit/, changelog.d/, plus creating scripts/verify-S258.sh) and nothing else under scripts/ or test/"

# The commit S258 started from (origin/stage when its grader was written).
BASE=d1d31963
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

V="docs/v3/visual/standings-search-settings"
D="$V/amendments"
A=$(grep -lE '^# A[0-9]+ .*\(S258\)$' "$D"/A[0-9]*.md 2>/dev/null | head -1)
STATES="offer looking found none failed claimed"

node scripts/backlog-vault/text-records.ts newest S258 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S258"

# --- Check 1: what Patreon shows, checked first ------------------------------------------------------
api=$(grep -E '^\*\*Patreon API check:\*\*' "$TMP/story.md" | head -1)
if [ -z "$api" ]; then
	bad 1 "no '**Patreon API check:**' line in S258's text"
else
	for t in '`identity`' '`identity.memberships`' patron_status currently_entitled_tiers campaign_lifetime_support_cents pledge_relationship_start '/api/oauth2/v2/members/{id}'; do
		grep -qF "$t" <<<"$api" || bad 1 "the Patreon API check does not name $t"
	done
	grep -qiE 'former' <<<"$api" || bad 1 "the Patreon API check does not say whether a former backer's membership is listed"
	grep -qE 'https://docs\.patreon\.com' <<<"$api" || bad 1 "the Patreon API check cites no docs.patreon.com URL"
	grep -qE '20[0-9]{2}-[0-9]{2}-[0-9]{2}' <<<"$api" || bad 1 "the Patreon API check gives no date read"
fi

# --- Check 2: the owner's answers ---------------------------------------------------------------------
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b c; do
	lines=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt")
	if [ -z "$lines" ]; then
		bad 2 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	while IFS= read -r line; do
		grep -qiF 'asked' <<<"$line" || bad 2 "a ($p) answer does not name the question it answers"
		grep -qE '\*"[^"]+"\*' <<<"$line" || bad 2 "a ($p) answer quotes no owner words (*\"…\"*)"
	done <<<"$lines"
done
grep -qiE 'Unlink' <<<"$(grep -E '^\*\*Owner answer:\*\* \(a\) ' "$TMP/answers.txt")" || bad 2 "the (a) answers do not settle whether A3's Unlink Patreon and Manage on Patreon go"
grep -qF 'ADR-028' <<<"$(grep -E '^\*\*Owner answer:\*\* \(b\) ' "$TMP/answers.txt")" || bad 2 "the (b) answer does not name ADR-028's deletion rule"
grep -qiE 'snapshot' <<<"$(grep -E '^\*\*Owner answer:\*\* \(c\) ' "$TMP/answers.txt")" || bad 2 "the (c) answer does not settle the snapshot"
# The owner's literal words (2026-12-03), each the label of the option chosen, on its own decision's lines.
pin() {
	grep -qF "*\"$2\"*" <<<"$(grep -E "^\*\*Owner answer:\*\* \($1\) " "$TMP/answers.txt")" || bad 2 "the ($1) answers do not quote the owner's *\"$2\"*"
}
pin a "Membership by what they gave (Recommended)"
pin a "No, membership only (Recommended)"
pin a "Both go (Recommended)"
pin b "Yes, kept for good (Recommended)"
pin c "Yes, snapshot first (Recommended)"

# --- Check 3: the amendment ---------------------------------------------------------------------------
if [ -z "$A" ]; then
	bad 3 "no amendment in $D headed '(S258)'"
else
	for l in Adds Overrides; do
		grep -qE "^\*\*$l:\*\*" "$A" || bad 3 "$A has no **$l:** line"
	done
	grep -qF 'A3' <<<"$(grep -E '^\*\*(Overrides|Repeals):\*\*' "$A")" || bad 3 "$A does not say which of A3's frames and words it overrides or repeals"
	# The Unlink answer, *"Both go (Recommended)"*: "A11 overrides A3's linked and not-linked frames".
	for f in settings-patreon-linked-mobile settings-patreon-unlinked-mobile; do
		grep -qF "$f" <<<"$(grep -E '^\*\*Overrides:\*\*' "$A")" || bad 3 "**Overrides:** does not name A3's $f"
	done
	for w in "Manage on Patreon" "Unlink Patreon"; do
		grep -qF "$w" <<<"$(grep -E '^\*\*Repeals:\*\*' "$A")" || bad 3 "**Repeals:** does not repeal A3's \"$w\""
	done
	for h in Frames Rules Components Decisions "Open questions" Ratification Manifest; do
		grep -qx "## $h" "$A" || bad 3 "$A has no ## $h"
	done
	for s in $STATES; do
		for w in mobile desktop; do
			f="settings-patreon-$s-$w.png"
			[ -f "$D/$f" ] || bad 3 "frame $f is missing"
			grep -qxF "$f" <<<"$(frames_at "$A" "$w")" || bad 3 "## Frames has no \`$f\` row paired with $w"
		done
	done
	for f in $(own_frames "$D" "$A"); do
		grep -qF "\`$f\`" <<<"$(section "$A" Frames)" || bad 3 "$f is not listed in ## Frames"
	done
	for l in Offer Looking Found "None found" Failed "Already claimed" "Screen reader"; do
		[ -n "$(rule "$A" "$l")" ] || bad 3 "## Rules has no '- **$l:**' bullet"
	done
	grep -qiE 'try again' <<<"$(rule "$A" Failed)" || bad 3 "Failed: gives no way to try again"
	# The Benefit answer's words, and the Snapshot answer's "the old tier as well as the total".
	found=$(rule "$A" Found)
	for w in "Thanks for backing Baseball Theater on Patreon" "Your membership is on us until"; do
		grep -qF "$w" <<<"$found" || bad 3 "Found: does not say \"$w\""
	done
	grep -qiE 'tier' <<<"$found" || bad 3 "Found: does not show the backer's old tier"
	grep -qiE 'in all|lifetime|total' <<<"$found" || bad 3 "Found: does not show the total they gave"
	sr=$(rule "$A" "Screen reader")
	for l in Offer Looking Found "None found" Failed "Already claimed"; do
		grep -qF "$l" <<<"$sr" || bad 3 "Screen reader: does not say what is read for $l"
	done
fi

# --- Check 4: components ------------------------------------------------------------------------------
if [ -z "$A" ]; then
	bad 4 "the amendment is missing, so no components"
else
	cs=$(section "$A" Components)
	grep -qiE 'component set' <<<"$cs" && grep -qiE 'variant' <<<"$cs" || bad 4 "## Components does not name the Patreon block's component set and its variants"
	grep -qiE 'instance' <<<"$cs" || bad 4 "## Components does not say it is placed as instances"
	grep -qF 'wqGKEFlvyxq0ObWZhRJdPF' "$A" || bad 4 "$A does not name BT's Figma file"
	grep -qE 'wqGKEFlvyxq0ObWZhRJdPF\?node-id=[0-9]+-[0-9]+' "$A" || bad 4 "$A does not link its section's node"
	grep -qiE 'live (Figma )?file is (never|not) evidence' "$A" || bad 4 "$A does not say the live file is never evidence of what is ratified"
fi

# --- Check 5: ratified, quoted, manifest --------------------------------------------------------------
if [ -z "$A" ]; then
	bad 5 "the amendment is missing, so no ratification"
else
	rat=$(section "$A" Ratification)
	grep -qE '^Ratified by:[[:space:]]*[^[:space:]]' <<<"$rat" || bad 5 "no 'Ratified by:' line"
	grep -qE '^Date:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]]*$' <<<"$rat" || bad 5 "no 'Date: YYYY-MM-DD' line"
	go=$(grep -E '^Go-ahead:[[:space:]]*".+"' <<<"$rat" | head -1 | sed -E 's/^Go-ahead:[[:space:]]*"//; s/"[[:space:]]*$//')
	[ -n "$go" ] || bad 5 "no quoted 'Go-ahead: \"…\"' line in ## Ratification"
	ratl=$(grep -E '^\*\*Ratified:\*\*' "$TMP/story.md" | head -1)
	[ -n "$ratl" ] || bad 5 "no '**Ratified:**' line in S258's text"
	[ -n "$go" ] && { grep -qF "*\"$go\"*" <<<"$ratl" || bad 5 "the **Ratified:** line does not quote the go-ahead *\"$go\"*"; }
	grep -qiE 'Draft, not ratified|awaiting ratification|\*\*Draft' "$A" && bad 5 "$A still calls itself a draft"
	# The owner's ratification, 2026-12-03 (through the coordinator's question): asked to ratify A11, answered in
	# Other *"It's fine for now. I'll change the design a bit later"*; asked to confirm ratifying A11 as drawn now,
	# with later changes as a new amendment, chose *"Yes, ratify now"*. Both are quoted in ## Ratification and on
	# the **Ratified:** line; the second is the Go-ahead.
	[ "$go" = "Yes, ratify now" ] || bad 5 "the Go-ahead is not the owner's \"Yes, ratify now\""
	for w in "Yes, ratify now" "It's fine for now. I'll change the design a bit later"; do
		grep -qF "\"$w\"" <<<"$rat" || bad 5 "## Ratification does not quote the owner's \"$w\""
		grep -qF "*\"$w\"*" <<<"$ratl" || bad 5 "the **Ratified:** line does not quote the owner's *\"$w\"*"
	done
	oq=$(section "$A" "Open questions" | sed '/^[[:space:]]*$/d')
	if [ -n "$oq" ] && [ "$oq" != "None." ]; then
		while IFS= read -r q; do
			[ -z "$q" ] && continue
			grep -qE '\*\*Answered [0-9]{4}-[0-9]{2}-[0-9]{2}:\*\* \*".+"\*' <<<"$q" ||
				bad 5 "unanswered or unquoted: $(cut -c1-60 <<<"$q")…"
		done <<<"$(grep -E '^[0-9]+\. ' <<<"$oq")"
	fi
	manifest=$(section "$A" Manifest | grep -E '^[0-9a-f]{64}  ')
	want=$(own_frames "$D" "$A" | sort)
	got=$(sed -E 's/^[0-9a-f]{64}  //' <<<"$manifest" | sed '/^$/d' | sort)
	[ -n "$want" ] && [ "$want" = "$got" ] || bad 5 "## Manifest does not list every frame of this amendment exactly once"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] || {
			bad 5 "manifest names missing $f"
			continue
		}
		[ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" = "$sum" ] || bad 5 "SHA-256 mismatch: $f"
	done <<<"$manifest"
fi

# --- Check 6: FEATURES quotes the answers -------------------------------------------------------------
row=$(grep -F '| **Patreon connection** |' docs/v3/FEATURES.md)
[ -n "$row" ] || bad 6 "FEATURES has no '**Patreon connection**' row"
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
[ "$(story_snapshot_status S258)" = "done" ] || bad 7 "S258's snapshot does not record Status done"

# --- Check 8: sealed files untouched ------------------------------------------------------------------
story_own_changed_files S258 "$BASE" . >"$TMP/changed.txt"
for s in RATIFIED.md DESIGN.md; do
	grep -qxF "$V/$s" "$TMP/changed.txt" && bad 8 "S258 changed $V/$s"
done
while IFS= read -r line; do
	[ -z "$line" ] && continue
	sum=${line%%  *}
	f=${line#*  }
	[ -f "$V/$f" ] && [ "$(shasum -a 256 "$V/$f" | cut -d' ' -f1)" != "$sum" ] && bad 8 "sealed $V/$f changed"
done <<<"$(section "$V/RATIFIED.md" Manifest | grep -E '^[0-9a-f]{64}  ')"
for a in "$D"/A[0-9]*.md; do
	[ -n "$A" ] && [ "$a" = "$A" ] && continue
	grep -qxF "$a" "$TMP/changed.txt" && bad 8 "S258 changed another amendment, $a"
	while IFS= read -r line; do
		[ -z "$line" ] && continue
		sum=${line%%  *}
		f=${line#*  }
		[ -f "$D/$f" ] && [ "$(shasum -a 256 "$D/$f" | cut -d' ' -f1)" != "$sum" ] &&
			bad 8 "$f sealed by $(basename "$a") changed"
	done <<<"$(section "$a" Manifest | grep -E '^[0-9a-f]{64}  ')"
done

# --- Check 9: fence -----------------------------------------------------------------------------------
grep -vE '^(docs/v3/visual/standings-search-settings/amendments/|docs/v3/VISUAL-DESIGN\.md$|docs/v3/FEATURES\.md$|docs/v3/backlog/|docs/v3/audit/|changelog\.d/|scripts/verify-S258\.sh$)' "$TMP/changed.txt" >"$TMP/fence.txt"
[ -s "$TMP/fence.txt" ] && bad 9 "outside the fence: $(tr '\n' ' ' <"$TMP/fence.txt")"
grep -E '^(test/|scripts/)' "$TMP/changed.txt" | grep -vE '^scripts/verify-S258\.sh$' >"$TMP/test-dir.txt"
[ -s "$TMP/test-dir.txt" ] && bad 9 "changes under scripts/ or test/: $(tr '\n' ' ' <"$TMP/test-dir.txt")"
git cat-file -e "$BASE:scripts/verify-S258.sh" 2>/dev/null && bad 9 "scripts/verify-S258.sh existed before S258 (it may only be created)"

report "verify-S258"
exit $?
