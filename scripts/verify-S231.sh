#!/usr/bin/env bash
# Grader for story S231: a design story for where a pitch type's season results (S230's data) show in the game rooms,
# and when, so a callout is not repeated for every batter (owner, 2026-11-28: "as long as it's not repetitive for every
# single batter"). It asks the owner one question before drawing (AC 1: surfaces, triggers, repeat limit, sample floor,
# the earlier-season notice's words and place, and Hide Scores for an earlier season's totals), then draws a game-rooms
# amendment headed "(S231)" (AC 2) whose callout is one Figma component placed on A9's and A10's components (AC 3),
# ratified in the owner's words (AC 4). A design story writes no code.
# Frame names are the grader's reading (AC 2 names none): `<room>-callout-<state>-<width>.png`, <room> live or plays,
# <state> `shown` (a callout fires), `none` (the same moment, none fires), `hidden` (Hide Scores on) and `earlier` (an
# earlier season's game under the notice, Plays only), plus `live-callout-streak`, `live-callout-history` and
# `plays-callout-split` at mobile; the first draft's `<room>-pitchtype-<state>` names are superseded (see below).
# The owner answered AC 1 on 2026-12-03 (S231's **Owner answer:** lines (a)-(c)): his words by feel ("I don't want the
# same message every time"), "Rules first, LLM later (Recommended)" (a notability score with a rising bar, varied
# wording never repeated in a game, no fixed timing) and "Show them" (an earlier season's callouts under Hide Scores).
# So, updated before the shipping commit (CLAUDE.md, rule 7), check 1 pins those words, check 2 pins the rooms (Live
# and Plays, no Box), the score, bar and wording rules, the 25 PA floor, the notice's words and Hide Scores' answer, and
# check 3 proves a shared component's reach by S231's own before/after exports, as reworded AC 3 says (LOOP §7
# checklist item 41), not by a 0-pixel match with a sealed PNG. The go-ahead's literal words (AC 4) are pinned once the
# owner ratifies. S231's pre-PR review then found check 3 passed with one '<node> <sha>' line, so (shown red first on a
# copy of A12 cut from 49 proof lines to 12, which the earlier check passed) it now recomputes each page's digest and
# frame count from the listed lines. Its change review then passed a self-consistent cut (15 lines, the table edited to
# match), so (shown red first on that cut, in a throwaway worktree) check 3 also ties the lines to the reach
# paragraph's frame count and to sealed A11's reach table; the deferred nit then made A11's three away-only frames
# required lines and the only exempt names (an invented fourth away-only line, made self-consistent, passed the glob).
# The owner answered A12's open question 1 (2026-12-03): "Plays only (Recommended)", so check 2 asks the earlier-season
# frame of Plays alone. Then, shown the first draft on real games, the owner redirected it (answers (f)-(i): "once or
# twice per inning", an LLM at triggers making "a mapping of the facts to situations", "Haiku 5.5 (Recommended)", "Yes,
# broaden the kinds (Recommended)"), and S231's ACs were rewritten (rule 7): check 1 pins answers (a)-(i), check 2 asks
# the frames `<room>-callout-<state>-<width>.png` (<state> shown, none, hidden, earlier (Plays only), and a frame per new
# kind: live-callout-streak, live-callout-history, plays-callout-split) and the LLM design's rules (triggers, the call,
# the mapping, situations, budget, order, variety, wording, determinism, fallback, cost, kinds), and check 3 a variant
# per kind; shown red against the first draft before redrawing. Nothing the earlier checks asked is dropped but the
# rules the owner superseded (the notability score and the bar, answer (b)).
# The owner ratified A12 on 2026-12-03 through the question dialog, choosing "Ratify" on a question that said its open
# questions "(who writes the words, BvP depth, caps, older games) stay open either way". So, updated before the shipping
# commit (shown red first on the unratified amendment), check 4 pins the go-ahead 'Go-ahead: "Ratify"' and passes an open
# question either answered in quotes or marked '**Open at ratification YYYY-MM-DD:**' quoting "stay open either way";
# AC 4 asks the go-ahead pinned and asks nothing of the open questions, so no AC loses a check.
# Contract: frame note 00, "Verify-script contract". No network. No writes outside /tmp. Does its own checking (never
# `pnpm verify`). Every match reads a here-string or a file (`grep -q … <<<"$x"`), never `… | grep -q`: under pipefail an
# early-exiting grep -q gives the writer SIGPIPE, so a present match could report as missing.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: S231's text carries **Owner answer:** lines (a)-(i) quoting the owner's 2026-12-03 words (*\"…\"*), (a)-(c) and (f)-(g) each with its question: (a) his answer by feel, (b) \"Rules first, LLM later (Recommended)\", (c) \"Show them\", (d) \"Plays only (Recommended)\", (e) the real-data ask, (f) once or twice per inning, (g) the triggers and mapping, (h) \"Haiku 5.5 (Recommended)\", (i) \"Yes, broaden the kinds (Recommended)\""
check 2 "AC 2: a game-rooms amendment A<N>.md headed '(S231)', N above every amendment number at S231's base, draws Live and Plays (no Box) as <room>-callout-shown and -none at mobile, medium and desktop, <room>-callout-hidden at mobile, plays-callout-earlier at mobile (Plays only, answer (d)) and a frame per new kind (live-callout-streak, live-callout-history, plays-callout-split at mobile), each exported and listed with its width (and every own frame listed); its ## Rules give the triggers (the owner's words), the call (the context, the players in scope, the candidate facts, the situation vocabulary, the budget), the mapping (factId, situation, priority, sentence; schema-checked), situations that read no score, the budget (the owner's \"once or twice per inning\", one per plate appearance, never the same fact twice), the order, variety across kinds, the wording (BT fills numbers; a template set; never the same phrasing twice in a game), the same answer everywhere (a pure function; Plays once per finished game), the rules-only fallback, the cost (Claude Haiku 5.5, calls and tokens a game, per game and per season), the kinds (streak, batter-vs-pitcher, situational split from later stories), the 25 PA floor, the S230 fields, how numbers are written (.211, 24%), before-game numbers, the earlier-season notice in its words (full-season, Plays only) and Hide Scores (A3; *\"Show them\"*)"
check 3 "AC 3: ## Components names the callout as one component (or a component set whose variants cover its kinds) placed as instances with a variant per kind (Put-away, Versus type, Streak, Batter vs pitcher, Situational split, Season notice), the frames drawn on A9's play-row, pitch-view and pitch-accordion-row with A10's 'Savant video' property, BT's Figma file and its section's node, says the live file is never evidence of what is ratified, and, if it edits a shared component, lists every frame placing it (A10's twelve plays-savant-* frames among them) and proves the reach by the same frames' exports before and after its own edit, byte-identical: a '<node id> <SHA-256>  <frame>  <page>' line each, and per page a digest row (before equal to after) whose frame count and digest the lines reproduce"
check 4 "AC 4: the amendment's ## Ratification has 'Ratified by:', 'Date: YYYY-MM-DD' and the owner's literal go-ahead 'Go-ahead: \"Ratify\"', it no longer calls itself a draft, every open question is answered in quotes or marked open at ratification quoting the ratification question's \"stay open either way\", and its ## Manifest hashes exactly its own PNGs"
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

# --- Check 1: AC 1's owner answers ------------------------------------------------------------------
node scripts/backlog-vault/text-records.ts newest S231 >"$TMP/story.md" 2>/dev/null || bad 1 "no text record for S231"
grep -E '^\*\*Owner answer:\*\*' "$TMP/story.md" >"$TMP/answers.txt"
for p in a b c d e f g h i; do
	line=$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt" | head -1)
	if [ -z "$line" ]; then
		bad 1 "no '**Owner answer:** ($p) …' line"
		continue
	fi
	grep -qE '\*"[^"]+"\*' <<<"$line" || bad 1 "the ($p) answer quotes no owner words (*\"…\"*)"
done
for p in a b c f g; do
	grep -qE 'sked "[^"]+\?"' <<<"$(grep -E "^\*\*Owner answer:\*\* \($p\) " "$TMP/answers.txt")" || bad 1 "the ($p) answer does not quote the question asked"
done
# The owner's literal words (2026-12-03), each on its own decision's line.
pin() {
	grep -qF "*\"$2\"*" <<<"$(grep -E "^\*\*Owner answer:\*\* \($1\) " "$TMP/answers.txt")" || bad 1 "the ($1) answer does not quote the owner's \"$2\""
}
pin a "I'm not sure… it's hard to give you specific guidelines about what I want because it's by feel. I don't want the same message every time. I don't want it to feel spammy and verbose, like if there's a fancy note every single play it'll never be interesting. If it's always the same note it'll feel repetitive. But if it's randomly delayed so it happens every X plays regardless of what happens in the play, it'll feel contrived. Honestly if it requires an LLM to decided what's worth showing and when, I would save to know the probable cost"
pin b "Rules first, LLM later (Recommended)"
pin c "Show them"
pin d "Plays only (Recommended)"
pin e "I want to see how this would work in practice - is it possible to apply this to real data as an example?"
pin f "I think I would be interested to see something called out once or twice per inning as long as there’s decent variety in the types of callouts. But I would rather ensure the callouts are genuinely interesting over making them common, and I expect that will require an LLM"
pin g "I think the LLM system could be optimized by having it run at specific triggers (game start, new player enters the game, every 3rd inning, or similar) and it creates a mapping of the facts to situations which would make them interesting. That way LLM doesn’t have to constantly run."
pin h "Haiku 5.5 (Recommended)"
pin i "Yes, broaden the kinds (Recommended)"
q() {
	grep -qF "$2" <<<"$(grep -E "^\*\*Owner answer:\*\* \($1\) " "$TMP/answers.txt")" || bad 1 "the ($1) answer does not quote its question word for word"
}
q a "Where should a pitch type's season results show, and what makes one appear?"
q b "how should BT decide what's worth showing and when?"
q c "With Hide Scores on, should a game from an earlier season show these callouts?"
q f "do you ratify game-rooms amendment A12 as drawn?"
q g "should S231 redesign A12 around an LLM now?"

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
		grep -qF "\`$r-callout-" <<<"$fr" && ROOMS="$ROOMS $r"
	done
	# The rooms AC 1 settled: Live's matchup and an opened play in Plays, no Box room (2026-12-03).
	[ "$ROOMS" = " live plays" ] || bad 2 "## Frames draws rooms '${ROOMS# }', not Live and Plays only"
	need() {
		[ -f "$RD/$1" ] || bad 2 "frame $1 is missing"
		grep -qxF "$1" <<<"$(frames_at "$AR" "$2")" || bad 2 "## Frames has no \`$1\` row paired with $2"
	}
	for r in live plays; do
		for s in shown none; do
			for w in mobile medium desktop; do need "$r-callout-$s-$w.png" "$w"; done
		done
		need "$r-callout-hidden-mobile.png" mobile
	done
	# The earlier-season frame is Plays' only (owner, A12's open question 1, 2026-12-03: "Plays only (Recommended)").
	need plays-callout-earlier-mobile.png mobile
	grep -qE '`live-callout-earlier-' <<<"$fr" && bad 2 "## Frames draws a Live earlier-season frame, which answer (d) rules out"
	# A frame per new kind (answer (i)): a streak and a batter-vs-pitcher history in Live, a situational split in Plays.
	for f in live-callout-streak-mobile.png live-callout-history-mobile.png plays-callout-split-mobile.png; do need "$f" mobile; done
	for f in $(own_frames "$RD" "$AR"); do
		grep -qF "\`$f\`" <<<"$fr" || bad 2 "$f is not listed in ## Frames"
	done
	for l in Triggers "The call" "The mapping" Situations Budget Order Variety Wording "Same answer everywhere" Fallback Cost Kinds "Sample floor" Fields Numbers "Before the game" "Earlier seasons" "Hide Scores"; do
		[ -n "$(rule "$AR" "$l")" ] || bad 2 "## Rules has no '- **$l:**' bullet"
	done
	tr=$(rule "$AR" Triggers)
	grep -qF '*"I think the LLM system could be optimized by having it run at specific triggers (game start, new player enters the game, every 3rd inning, or similar)' <<<"$tr" || bad 2 "Triggers: does not quote the owner's triggers (answer (g))"
	grep -qiE 'game start' <<<"$tr" && grep -qiE 'enters' <<<"$tr" && grep -qiE '(3rd|third) inning' <<<"$tr" && grep -qiE 'once per finished game' <<<"$tr" || bad 2 "Triggers: does not give Live's game start, a player entering and every third inning, and Plays' once per finished game"
	tc=$(rule "$AR" "The call")
	grep -qiE 'context' <<<"$tc" && grep -qiE 'candidate facts' <<<"$tc" && grep -qiE 'budget' <<<"$tc" && grep -qiE 'already (mapped|shown)' <<<"$tc" || bad 2 "The call: does not say it receives the context, the candidate facts, what is already mapped or shown and the budget"
	# AC 2 names these too (S231's fix round 1, pre-PR item 9): "the players in scope" and "the situation vocabulary".
	grep -qiE 'players in scope' <<<"$tc" || bad 2 "The call: does not say it receives the players in scope"
	grep -qiE 'vocabulary' <<<"$tc" || bad 2 "The call: does not say it receives the situation vocabulary"
	tm=$(rule "$AR" "The mapping")
	for k in factId situation priority sentence; do grep -qF "\`$k\`" <<<"$tm" || bad 2 "The mapping: does not name the field \`$k\`"; done
	grep -qiE 'schema' <<<"$tm" || bad 2 "The mapping: does not say the output is schema-checked"
	grep -qiE 'no situation reads the score|never reads? the score|reads no score' <<<"$(rule "$AR" Situations)" || bad 2 "Situations: does not say no situation reads the score"
	bu=$(rule "$AR" Budget)
	grep -qF '*"once or twice per inning' <<<"$bu" || bad 2 "Budget: does not quote the owner's \"once or twice per inning\""
	grep -qiE 'one per plate appearance' <<<"$bu" && grep -qiE 'never the same fact twice in a game' <<<"$bu" || bad 2 "Budget: does not give at most one per plate appearance and never the same fact twice in a game"
	grep -qiE 'priority' <<<"$(rule "$AR" Order)" || bad 2 "Order: does not order candidates by priority"
	grep -qiE 'kind' <<<"$(rule "$AR" Variety)" && grep -qiE 'in a row' <<<"$(rule "$AR" Variety)" || bad 2 "Variety: does not limit the same kind in a row"
	wd=$(rule "$AR" Wording)
	grep -qiE 'template' <<<"$wd" && grep -qiE 'never the same phrasing twice in a game' <<<"$wd" || bad 2 "Wording: does not give a template set, never the same phrasing twice in a game"
	grep -qiE 'BT fills|filled by BT|fills? (in )?the numbers' <<<"$wd" && grep -qiE 'digit' <<<"$wd" || bad 2 "Wording: does not say BT fills the numbers and a sentence with a digit of its own is refused"
	sa=$(rule "$AR" "Same answer everywhere")
	grep -qiE 'pure function' <<<"$sa" && grep -qiE 'every device' <<<"$sa" || bad 2 "Same answer everywhere: does not make Live a pure function, the same on every device"
	fb=$(rule "$AR" Fallback)
	grep -qiE 'rules-only' <<<"$fb" && grep -qiE 'fail' <<<"$fb" && grep -qiE 'slow|time' <<<"$fb" || bad 2 "Fallback: does not give the rules-only mapping for a failed or slow call"
	co=$(rule "$AR" Cost)
	grep -qF 'Claude Haiku 5.5' <<<"$co" && grep -qF 'claude-haiku-5-5' <<<"$co" || bad 2 "Cost: does not name the model, Claude Haiku 5.5 (claude-haiku-5-5)"
	grep -qE '\$[0-9.]+[^.]* a game' <<<"$co" && grep -qE '\$[0-9,.]+[^.]* (a|per) season' <<<"$co" || bad 2 "Cost: does not give the cost a game and a season"
	# AC 2: "calls and tokens per game" (S231's fix round 1, pre-PR item 9).
	grep -qiE '[0-9]+ (to [0-9]+ )?calls a game' <<<"$co" || bad 2 "Cost: does not give the calls a game"
	grep -qiE 'tokens' <<<"$co" || bad 2 "Cost: does not give the tokens a game"
	ki=$(rule "$AR" Kinds)
	for k in "streak" "batter-vs-pitcher" "situational split" "later stor"; do grep -qiF "$k" <<<"$ki" || bad 2 "Kinds: does not name '$k'"; done
	grep -qE '\b25 PA\b' <<<"$(rule "$AR" "Sample floor")" || bad 2 "Sample floor: does not set 25 PA"
	fd=$(rule "$AR" Fields)
	grep -qE 'battingAverage|slugging|whiffRate|strikeoutRate|putAwayRate|hardHitRate|usage' <<<"$fd" || bad 2 "Fields: names none of S230's rates (PitchTypeRates)"
	grep -qE 'plateAppearances' <<<"$fd" || bad 2 "Fields: does not name the count the floor reads (plateAppearances)"
	nb=$(rule "$AR" Numbers)
	grep -qE '`\.[0-9]{3}`' <<<"$nb" && grep -qE '`[0-9]+%`' <<<"$nb" || bad 2 "Numbers: does not show how an average (e.g. \`.211\`) and a rate (e.g. \`24%\`) are written"
	bg=$(rule "$AR" "Before the game")
	grep -qF 'before-game' <<<"$bg" && grep -qiE 'none of|never' <<<"$bg" || bad 2 "Before the game: does not say a current-season callout's numbers (before-game) include none of the game's result"
	es=$(rule "$AR" "Earlier seasons")
	grep -qF 'full-season' <<<"$es" && grep -qiE 'notice' <<<"$es" && grep -qiE 'only' <<<"$es" || bad 2 "Earlier seasons: does not say the notice shows for full-season answers only"
	grep -qiE 'Plays only|Plays room only|only in Plays' <<<"$es" || bad 2 "Earlier seasons: does not say the notice is Plays only (answer (d))"
	grep -qF '"{season} stats are full-season totals, so certain stats may be iffy."' <<<"$es" || bad 2 "Earlier seasons: does not give the notice's words, \"{season} stats are full-season totals, so certain stats may be iffy.\""
	hs=$(rule "$AR" "Hide Scores")
	grep -qF 'A3' <<<"$hs" || bad 2 "Hide Scores: does not say how game-rooms A3's Hide Scores applies"
	grep -qiE 'put-?away|strikeout' <<<"$hs" || bad 2 "Hide Scores: does not say what happens to a callout that reveals a result (a strikeout's put-away pitch)"
	grep -qiE 'full-season|earlier season' <<<"$hs" && grep -qF '*"Show them"*' <<<"$hs" || bad 2 "Hide Scores: does not say an earlier season's callouts still show, quoting the owner's *\"Show them\"*"
fi

# --- Check 3: components ---------------------------------------------------------------------------------
if [ -z "$AR" ]; then
	bad 3 "no amendment, so no components"
else
	cs=$(section "$AR" Components)
	grep -qiE 'callout' <<<"$cs" && grep -qiE 'component' <<<"$cs" || bad 3 "## Components does not name the callout's component"
	grep -qiE 'instance' <<<"$cs" || bad 3 "## Components does not say the callout is placed as instances"
	for k in "Put-away" "Versus type" "Streak" "Batter vs pitcher" "Situational split" "Season notice"; do
		grep -qF "Kind=$k" <<<"$cs" || bad 3 "## Components does not name the callout's Kind=$k variant"
	done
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
		# Reach by S231's own before/after exports (AC 3 as reworded; LOOP §7 checklist item 41), never a sealed-PNG match.
		grep -qiE 'before' <<<"$cs" && grep -qiE 'after' <<<"$cs" && grep -qiE 'byte-identical' <<<"$cs" ||
			bad 3 "## Components edits a shared component but gives no before/after byte-identical proof of its reach"
		# The whole proof, not one line of it (S231's pre-PR review: a single '<node> <sha>' line passed): each reached
		# frame's line '<node id> <SHA-256>  <frame>  <page>'; a digest table row '| <page> | <frames> | `<before>` |
		# `<after>` |' per page, before equal to after, its frame count equal to that page's lines, and its digest
		# recomputed from those lines in A10's form (the first 16 hex digits of the SHA-256 of the page's '<node> <sha>'
		# lines, sorted bytewise and each followed by '|'); every line's page has a row; A10's twelve frames have lines.
		grep -E '^[0-9]+:[0-9]+ [0-9a-f]{64}  [^ ]+  .+$' <<<"$cs" >"$TMP/proof.txt"
		[ -s "$TMP/proof.txt" ] || bad 3 "## Components gives no '<node id> <SHA-256>  <frame>  <page>' line for the frames it proves"
		for s in pitch linkout notyet hidden away-only; do
			for w in mobile medium desktop; do
				grep -qE "^[0-9]+:[0-9]+ [0-9a-f]{64}  plays-savant-$s-$w  " "$TMP/proof.txt" ||
					bad 3 "## Components edits a shared component but has no proof line for plays-savant-$s-$w"
			done
		done
		rows=$(grep -E '^\| [^|]+ \| [0-9]+ \| `[0-9a-f]{16}` \| `[0-9a-f]{16}` \|$' <<<"$cs")
		[ -n "$rows" ] || bad 3 "## Components has no digest table row '| <page> | <frames> | \`<before>\` | \`<after>\` |'"
		counted=0
		while IFS='|' read -r _ pg cnt before after _; do
			[ -z "$pg" ] && continue
			pg=$(sed 's/^ *//; s/ *$//' <<<"$pg")
			cnt=$(tr -d ' ' <<<"$cnt")
			before=$(tr -d ' `' <<<"$before")
			after=$(tr -d ' `' <<<"$after")
			[ "$before" = "$after" ] || bad 3 "$pg: the digest before the edit ($before) differs from the one after it ($after)"
			awk -F'  ' -v p="$pg" '$3==p{print $1}' "$TMP/proof.txt" | LC_ALL=C sort >"$TMP/page.txt"
			n=$(grep -c . "$TMP/page.txt")
			[ "$n" = "$cnt" ] || bad 3 "$pg: the digest table counts $cnt frames but $n proof lines name that page"
			d=$(awk '{printf "%s|", $0}' "$TMP/page.txt" | shasum -a 256 | cut -c1-16)
			[ "$d" = "$before" ] || bad 3 "$pg: the digest recomputed from its proof lines is $d, not the table's $before"
			counted=$((counted + n))
		done <<<"$rows"
		total=$(grep -c . "$TMP/proof.txt")
		[ "$counted" = "$total" ] || bad 3 "## Components has $total proof lines but its digest table's pages hold $counted of them"
		# The proof pinned to the prose and to sealed A11 (S231's change review: a self-consistent cut to 15 lines, its
		# table rows edited to match, passed the checks above): the reach paragraph's frame count equals the proof's
		# lines; every frame in A11's reach table but A9's live-newpitch-* (they place the pitch row, not play-row) has
		# its A11 line here, the same node and hash; and a proof line not in A11's table is one of A11's own
		# plays-savant-away-only-* frames, drawn after A11 measured its reach.
		rn=$(grep -E '^\*\*The reach:\*\*' <<<"$cs" | grep -oE '[0-9]+ frames; no other page' | grep -oE '^[0-9]+')
		[ -n "$rn" ] && [ "$rn" = "$total" ] || bad 3 "## Components' reach paragraph counts ${rn:-no} frames, not the proof's $total lines"
		grep -E '^\| `[0-9]+:[0-9]+` \| `[^`]+` \| [^|]+ \| `[0-9a-f]{64}` \|$' "$RD/A11.md" |
			sed -E 's/^\| `([0-9:]+)` \| `([^`]+)` \| [^|]+ \| `([0-9a-f]+)` \|$/\1 \3 \2/' >"$TMP/a11.txt"
		[ -s "$TMP/a11.txt" ] || bad 3 "A11's reach table could not be read"
		while read -r node sha name; do
			case "$name" in live-newpitch-*) continue ;; esac
			grep -qE "^$node $sha  " "$TMP/proof.txt" || bad 3 "A11's $name ($node) has no proof line with A11's hash"
		done <"$TMP/a11.txt"
		while IFS= read -r line; do
			node=${line%% *}
			rest=${line#* }
			sha=${rest%%  *}
			name=$(awk -F'  ' '{print $2}' <<<"$line")
			grep -qE "^$node $sha " "$TMP/a11.txt" && continue
			case "$name" in
				plays-savant-away-only-mobile | plays-savant-away-only-medium | plays-savant-away-only-desktop) ;;
				*) bad 3 "the proof line for $name ($node) is neither in A11's reach table nor one of A11's own frames" ;;
			esac
		done <"$TMP/proof.txt"
	fi
fi

# --- Check 4: ratified, quoted, manifest ---------------------------------------------------------------
if [ -z "$AR" ]; then
	bad 4 "no amendment, so no ratification"
else
	rat=$(section "$AR" Ratification)
	grep -qE '^Ratified by:[[:space:]]*[^[:space:]]' <<<"$rat" || bad 4 "no 'Ratified by:' line in ## Ratification"
	grep -qE '^Date:[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2}[[:space:]]*$' <<<"$rat" || bad 4 "no 'Date: YYYY-MM-DD' line in ## Ratification"
	grep -qxF 'Go-ahead: "Ratify"' <<<"$rat" || bad 4 "no 'Go-ahead: \"Ratify\"' line (the owner's literal go-ahead, 2026-12-03) in ## Ratification"
	grep -qiE 'Draft, not ratified|awaiting ratification|\*\*Draft' "$AR" && bad 4 "$AR still calls itself a draft"
	oq=$(section "$AR" "Open questions" | sed '/^[[:space:]]*$/d')
	if [ -n "$oq" ] && [ "$oq" != "None." ]; then
		while IFS= read -r q; do
			[ -z "$q" ] && continue
			grep -qE '\*\*Answered [0-9]{4}-[0-9]{2}-[0-9]{2}:\*\* \*".+"\*' <<<"$q" && continue
			grep -qE '\*\*Open at ratification [0-9]{4}-[0-9]{2}-[0-9]{2}:\*\* .*stay open either way' <<<"$q" && continue
			bad 4 "neither answered in quotes nor marked open at ratification: $(cut -c1-60 <<<"$q")…"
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
