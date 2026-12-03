#!/usr/bin/env bash
# Grader for story S285 — the footer is one line of links in the menu's foot, the menu gains a More list, and the
# version line opens the changelog (shell-scoreboard A20, ratified 2026-12-01). A commit-time proof of this story
# (S84). Contract: frame note 00, "Verify-script contract" (docs/v3/backlog/frame/).
# No network. No writes outside /tmp. Does its own checking (never `pnpm verify`); runs only the story-scoped Vitest
# files named below, plus `pnpm size`, `pnpm dup:check` and `comments:stale` as AC 6 and AC 8 name them.

set -uo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=lib/checks.sh
source "$(dirname "$0")/lib/checks.sh"

check 1 "AC 1: no page ends in a footer: SiteFooter and its two test files are gone, AppShellLayout draws no <footer> and no column, heading or credit line, the Live strip (footer-live-strip with LiveMarker) is the shell's after <main>; LiveIndicator's code (comments aside) and its tests untouched; tests 'S285 AC 1' pass in AppShellLayout.test.tsx"
check 2 "AC 2: the menu's foot is the version link, copyrightYear's line and Attributions | Privacy | Terms of Use (pipes aria-hidden), and phone and tablet game pages show the app's top bar above the game's, never aimed at by the after-update pointer, where the menu button ends A17's notice and opens the change log in its modal (owner: \"Notice ends, changelog opens in modal\") with the drawer open behind it, the version link not highlighted and one Escape closing the modal alone (owner: \"Open both\"), desktop unchanged (A20 answer (b)); tests 'S285 AC 2' pass in NavRail.test.tsx and AppShellLayout.test.tsx, 'S285 AC 2 game pointer' among them"
check 3 "AC 3: More is a button with aria-expanded and aria-controls over About, Support & Community, Changelog and Your Data, Your Data left out signed out, collapsed on every load and drawer opening, its state in component state alone (no storage, store or URL); tests 'S285 AC 3' pass in NavRail.test.tsx"
check 4 "AC 4: the version line is a link to CHANGELOG_PATH named from VERSION_LINE, current on /changelog, highlighted for the pointer; ChangelogLink and the changelog-link test id are gone; tests 'S285 AC 4' pass in NavRail.test.tsx and afterUpdate.test.tsx"
check 5 "AC 5: the credit goes with the footer: attributions.md equals the approved block after S284's '**Approved (Attributions page, with the credit):**' marker, or, with no marker recorded (answer (c), 'Leave the page as it is'), S285's own diff leaves attributions.md unchanged; LegalPage.test.tsx's 'S253 AC 4' tests pass"
check 6 "AC 6: one way per link: NavRail takes /changelog from CHANGELOG_PATH and the sections from NAV, the Support & Community address is defined in one non-test file under web/src, and pnpm dup:check passes"
check 7 "AC 7: e2e/flows/footer-and-more.spec.ts holds 'S285 AC 7 more starts collapsed and opens' and 'S285 AC 7 no footer and the menu foot links', and no .skip( or .fixme( anywhere in it; mini-player.spec.ts and plays-innings.spec.ts name no site-footer, and mini-player.spec.ts still measures footer-live-strip"
check 8 "AC 8: the entry chunk, built fresh, is within .size-limit.json's budget; NavRail's, AppShellLayout's, VERSION_LINE's, AfterUpdatePointer's and LEGAL_TEXT's comments say what changed (S285, the owner's words, no footer links); comments:stale against the base lists no symbol in a changed file outside COMMENTS_STILL_TRUE; web's coverage floors never lowered and at their measured values rounded down (rule 21)"
check 9 "AC 9: e2e/design/S285.spec.ts exists and each of A20's 30 frames has a capture under docs/v3/design-checks/S285/ at its pairing's width (390, 768, 1200)"
check 10 "AC 10: S285's Status is done: its snapshot records done"
check 11 "S285 changed no file outside its fence (plus creating scripts/verify-S285.sh and its own records), nothing else under scripts/ or test/"

# The commit S285's own changes start from: `git merge-base origin/stage HEAD` when this grader was written.
BASE=28c2a00a5618a31ddb494ae52f4bbc5e208d2e21

# Symbols comments:stale may flag in a file S285 changed, each "<file>:<symbol> <why its comment still holds>".
COMMENTS_STILL_TRUE=(
	"web/src/api/live-day.ts:LiveDayState only its open field's own comment changed (the Live strip's marker, no footer), and the type's comment, the live stream's state, still holds"
	"web/src/pages/StandingsPage.tsx:StandingsPage only an inline comment in its body changed (the shell's page end held back, not a footer), and its doc comment, the page and its states, still holds"
)

TMP="$(mktemp -d /tmp/verify-S285.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
L=web/src/layout
SF=$L/SiteFooter.tsx
AS=$L/AppShellLayout.tsx
NR=$L/NavRail.tsx
VS=$L/version.ts
AU=web/src/pwa/afterUpdate.tsx
LT=web/src/pages/legal/legalText.ts
AT=web/src/pages/legal/attributions.md
FLOW=e2e/flows/footer-and-more.spec.ts
CREDIT="Video is from MLBAM and data is sourced from MLB and others."
SUPPORT_URL="https://www.reddit.com/r/BaseballTheater/"

story_own_changed_files S285 "$BASE" . >"$TMP/changed"

# has <file> <fixed string> — true when <file> holds the string (no pipe, so no SIGPIPE under pipefail).
has() { grep -F -- "$2" "$1" >/dev/null 2>&1; }

# run_tagged <check> <dir> <file> <tag> <min> — runs <file> in <dir> filtered to tests naming <tag>; wants at least
# <min> passing and none failing.
run_tagged() {
	local id="$1" dir="$2" file="$3" tag="$4" min="$5" got
	if [ ! -f "$dir/$file" ]; then
		bad "$id" "$dir/$file missing"
		return
	fi
	rm -f "$TMP/r.json"
	if ! (cd "$dir" && pnpm exec vitest run "$file" -t "$tag" --coverage.enabled=false --reporter=json --outputFile="$TMP/r.json" >"$TMP/r.log" 2>&1); then
		bad "$id" "$dir/$file '$tag' failed:"; tail -15 "$TMP/r.log" | sed 's/^/        /'
		return
	fi
	got="$(node -e 'const r = require(process.argv[1]); process.stdout.write(String(r.numFailedTests === 0 ? r.numPassedTests : -1))' "$TMP/r.json")"
	[ "$got" -ge "$min" ] || bad "$id" "$dir/$file ran $got passing '$tag' tests (want at least $min, none failing)"
}

# code_only <file> — the file with its comments removed (block comments, and line comments not inside a URL).
code_only() {
	node -e '
		const s = require("node:fs").readFileSync(process.argv[1], "utf8");
		process.stdout.write(s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1"));
	' "$1" 2>/dev/null
}

# doc_before <file> <regex> — the comment lines right above the first line matching <regex>.
doc_before() {
	node -e '
		const lines = require("node:fs").readFileSync(process.argv[1], "utf8").split("\n");
		const re = new RegExp(process.argv[2]);
		const at = lines.findIndex((l) => re.test(l));
		if (at < 0) process.exit(0);
		const out = [];
		for (let i = at - 1; i >= 0; i--)
		{
			const t = lines[i].trim();
			if (/^(\/\*\*|\*|\*\/|\/\/)/.test(t)) out.unshift(lines[i]);
			else break;
		}
		console.log(out.join("\n"));
	' "$1" "$2" 2>/dev/null
}

# web_src_files <test|code> — tracked and untracked .ts/.tsx under web/src, tests or the rest.
web_src_files() {
	git ls-files -co --exclude-standard -- 'web/src/*.ts' 'web/src/*.tsx' | sort -u | while IFS= read -r f; do
		[ -f "$f" ] || continue
		case "$f" in
			*.test.ts | *.test.tsx) [ "$1" = test ] && echo "$f" ;;
			*) [ "$1" = code ] && echo "$f" ;;
		esac
	done
}
web_src_files code >"$TMP/code.list"

# --- Check 1: AC 1: no footer, the strip stays ---
for f in "$SF" "$L/SiteFooter.test.tsx" "$L/SiteFooter.shell.test.tsx"; do
	[ -f "$f" ] && bad 1 "$f still exists (the footer goes, with its tests)"
done
code_only "$AS" >"$TMP/as.code"
grep -E '<footer\b|component="footer"|SiteFooter' "$TMP/as.code" >/dev/null && bad 1 "$AS still draws a footer (<footer>, component=\"footer\" or SiteFooter)"
has "$TMP/as.code" 'data-testid="footer-live-strip"' || bad 1 "$AS does not draw the Live strip (data-testid=\"footer-live-strip\")"
has "$TMP/as.code" '<LiveMarker' || bad 1 "$AS's strip does not hold LiveMarker"
has "$TMP/as.code" 'useFooterMode' && bad 1 "$AS calls useFooterMode itself (the pages tell the shell through it)"
has "$TMP/as.code" 'setFooter' || bad 1 "$AS no longer hands pages setFooter (useFooterMode's channel)"
while IFS= read -r f; do
	code_only "$f" >"$TMP/one.code"
	has "$TMP/one.code" "$CREDIT" && bad 1 "$f still draws the credit line outside the Attributions page"
	grep -E '>\s*(Baseball Theater|Legal)\s*</Heading>' "$TMP/one.code" >/dev/null && bad 1 "$f still draws a footer column heading"
done <"$TMP/code.list"
# The scoreboard row's status and its tests stay as they were: no own change to the test file at all, and in
# LiveIndicator.tsx only comment lines may change (its comment named the footer; ADR-025 keeps it true).
grep -xF -- web/src/components/game/LiveIndicator.test.tsx "$TMP/changed" >/dev/null && bad 1 "S285 changed web/src/components/game/LiveIndicator.test.tsx (the status's tests stay unchanged)"
story_own_diff S285 "$BASE" --unified=0 -- web/src/components/game/LiveIndicator.tsx | grep -E '^[-+]' | grep -vE '^(\+\+\+|---) ' \
	| grep -vE '^[-+][[:space:]]*(/\*\*?|\*|\*/|//)' >"$TMP/li.code" || true
[ -s "$TMP/li.code" ] && bad 1 "S285 changed code in web/src/components/game/LiveIndicator.tsx (only its comment may change): $(head -1 "$TMP/li.code")"
run_tagged 1 web "src/layout/AppShellLayout.test.tsx" "S285 AC 1" 5

# --- Check 2: AC 2: the menu's foot, and the top bar on game pages ---
code_only "$NR" >"$TMP/nr.code"
has "$TMP/nr.code" 'copyrightYear(' || bad 2 "$NR does not take the year from copyrightYear"
has "$TMP/nr.code" 'Baseball Theater' || bad 2 "$NR draws no '© {year} Baseball Theater' line"
for to in /attributions /privacy /terms; do
	has "$TMP/nr.code" "to=\"$to\"" || has "$TMP/nr.code" "to: \"$to\"" || bad 2 "$NR has no link to $to"
done
has "$TMP/nr.code" 'aria-hidden' || bad 2 "$NR's pipes are not hidden from screen readers"
run_tagged 2 web "src/layout/NavRail.test.tsx" "S285 AC 2" 4
run_tagged 2 web "src/layout/AppShellLayout.test.tsx" "S285 AC 2" 5
# A20 answer (b) and the owner's answer for the menu button there ("Notice ends, changelog opens in modal").
run_tagged 2 web "src/layout/AppShellLayout.test.tsx" "S285 AC 2 game pointer" 4
run_tagged 2 web "src/pwa/UpdatedNotice.test.tsx" "S285 AC 2 game pointer" 2

# --- Check 3: AC 3: More always starts collapsed ---
has "$TMP/nr.code" 'aria-expanded' || bad 3 "$NR's More has no aria-expanded"
has "$TMP/nr.code" 'aria-controls' || bad 3 "$NR's More has no aria-controls"
grep -E 'localStorage|sessionStorage|useSettings|useSearchParams|setSearchParams' "$TMP/nr.code" >/dev/null && bad 3 "$NR keeps More's state outside component state"
run_tagged 3 web "src/layout/NavRail.test.tsx" "S285 AC 3" 5
run_tagged 3 web "src/layout/NavRail.test.tsx" "S285 AC 3 signed out" 1

# --- Check 4: AC 4: the version link, and no Changelog link ---
has "$TMP/nr.code" 'CHANGELOG_PATH' || bad 4 "$NR's version link does not go to CHANGELOG_PATH"
has "$TMP/nr.code" 'VERSION_LINE' || bad 4 "$NR's version link does not read VERSION_LINE"
has "$TMP/nr.code" 'isChangelog(' || bad 4 "$NR does not mark the version link current through isChangelog"
while IFS= read -r f; do
	code_only "$f" >"$TMP/one.code"
	grep -E '\bChangelogLink\b|"changelog-link"' "$TMP/one.code" >/dev/null && bad 4 "$f still draws ChangelogLink or the changelog-link test id"
done <"$TMP/code.list"
run_tagged 4 web "src/layout/NavRail.test.tsx" "S285 AC 4" 4
run_tagged 4 web "src/pwa/afterUpdate.test.tsx" "S285 AC 4" 2

# --- Check 5: AC 5: the credit on the Attributions page ---
node scripts/backlog-vault/text-records.ts newest S284 >"$TMP/s284.md" 2>"$TMP/s284.err" || true
[ -s "$TMP/s284.md" ] || bad 5 "no newest text record for S284: $(head -2 "$TMP/s284.err" | tr '\n' ' ')"
MARKER='**Approved (Attributions page, with the credit):**'
if grep -E '^\*\*Approved \(Attributions page, with the credit\):\*\*' "$TMP/s284.md" >/dev/null; then
	node -e '
		const t = require("node:fs").readFileSync(process.argv[1], "utf8");
		const lines = t.split("\n");
		const at = lines.findIndex((l) => l.startsWith(process.argv[2]));
		const open = lines.findIndex((l, i) => i > at && /^```/.test(l));
		if (open < 0) { console.error("no fenced block after the marker"); process.exit(1); }
		const close = lines.findIndex((l, i) => i > open && /^```\s*$/.test(l));
		if (close < 0) { console.error("the fenced block is not closed"); process.exit(1); }
		const block = lines.slice(open + 1, close).join("\n");
		if (block.trim() === "") { console.error("the approved block is empty"); process.exit(1); }
		if (!block.includes(process.argv[3])) { console.error("the approved block lacks the credit sentence"); process.exit(1); }
		process.stdout.write(block);
	' "$TMP/s284.md" "$MARKER" "$CREDIT" >"$TMP/approved.md" 2>"$TMP/approved.err" || bad 5 "S284's approved page: $(cat "$TMP/approved.err")"
	if [ -s "$TMP/approved.md" ]; then
		node -e '
			const fs = require("node:fs");
			const want = fs.readFileSync(process.argv[1], "utf8");
			const got = fs.readFileSync(process.argv[2], "utf8").replace(/\n$/, "");
			process.exit(got === want ? 0 : 1);
		' "$TMP/approved.md" "$AT" || bad 5 "$AT differs from the approved block in S284's newest text record"
	fi
else
	grep -xF -- "$AT" "$TMP/changed" >/dev/null && bad 5 "no approved-page marker in S284's record, yet S285 changed $AT"
fi
run_tagged 5 web "src/pages/LegalPage.test.tsx" "S253 AC 4" 1

# --- Check 6: AC 6: one way per link ---
grep -F '"/changelog"' "$TMP/nr.code" >/dev/null && bad 6 "$NR spells /changelog itself instead of CHANGELOG_PATH"
has "$TMP/nr.code" 'NAV' || bad 6 "$NR does not draw the sections from NAV"
n_support="$(while IFS= read -r f; do has "$f" "$SUPPORT_URL" && echo "$f"; done <"$TMP/code.list" | wc -l | tr -d ' ')"
[ "$n_support" = "1" ] || bad 6 "the Support & Community address is in $n_support non-test files under web/src (want 1)"
(pnpm -s dup:check >"$TMP/dup.log" 2>&1) || { bad 6 "pnpm dup:check fails:"; tail -5 "$TMP/dup.log" | sed 's/^/        /'; }

# --- Check 7: AC 7: browser flows ---
if [ -f "$FLOW" ]; then
	for title in "S285 AC 7 more starts collapsed and opens" "S285 AC 7 no footer and the menu foot links"; do
		grep -E "\btest\(\"$title\"" "$FLOW" >/dev/null || bad 7 "$FLOW has no test(\"$title\""
		grep -F -- "$title" "$FLOW" | grep -E 'test\.(skip|fixme)|\.skip\(|\.fixme\(' >/dev/null && bad 7 "$FLOW skips '$title'"
	done
	grep -E '\.(skip|fixme)\(' "$FLOW" >/dev/null && bad 7 "$FLOW skips or marks fixme a test ($(grep -nE '\.(skip|fixme)\(' "$FLOW" | head -1))"
else
	bad 7 "$FLOW missing"
fi
for f in e2e/flows/mini-player.spec.ts e2e/flows/plays-innings.spec.ts; do
	code_only "$f" >"$TMP/one.code"
	has "$TMP/one.code" 'site-footer' && bad 7 "$f still measures site-footer"
done
code_only e2e/flows/mini-player.spec.ts >"$TMP/mp.code"
has "$TMP/mp.code" 'footer-live-strip' || bad 7 "e2e/flows/mini-player.spec.ts no longer measures footer-live-strip"

# --- Check 8: AC 8: budgets, comments, coverage ---
# The entry chunk built fresh into $TMP (never a stale web/dist), measured against .size-limit.json's first limit.
if (cd web && pnpm exec vite build --outDir "$TMP/web/dist" --emptyOutDir >"$TMP/build.log" 2>&1); then
	node -e '
		const fs = require("fs"), zlib = require("zlib"), path = require("path");
		const entry = require("./.size-limit.json")[0];
		const dir = path.join(process.argv[1], "web/dist/assets");
		const files = fs.readdirSync(dir).filter((f) => /^index-.*\.js$/.test(f));
		if (files.length !== 1) { console.log("entry chunks built: " + files.length); process.exit(1); }
		const size = zlib.gzipSync(fs.readFileSync(path.join(dir, files[0])), { level: 9 }).length;
		const limit = Number(String(entry.limit).replace(/\s*KB$/i, "")) * 1000;
		console.log(size + " bytes gzipped, limit " + limit);
		process.exit(size <= limit ? 0 : 1);
	' "$TMP" >"$TMP/size.log" 2>&1 || bad 8 "the entry chunk is over its budget: $(cat "$TMP/size.log")"
else
	bad 8 "vite build failed: $(tail -3 "$TMP/build.log" | tr '\n' ' ')"
fi
nr="$(doc_before "$NR" '^export function NavRail\(')"
grep -F 'S285' <<<"$nr" >/dev/null || bad 8 "NavRail's comment does not name S285"
grep -F 'Always starts collapsed' <<<"$nr" >/dev/null || bad 8 "NavRail's comment does not quote the owner's 'Always starts collapsed'"
grep -iE 'change ?log link' <<<"$nr" >/dev/null && bad 8 "NavRail's comment still names a change log link at the foot"
as="$(doc_before "$AS" '^export function AppShellLayout\(')"
grep -F 'S285' <<<"$as" >/dev/null || bad 8 "AppShellLayout's comment does not name S285"
grep -F 'as if the footer were still there but 0 height' <<<"$as" >/dev/null || bad 8 "AppShellLayout's comment does not quote the owner's words on the strip"
grep -F 'site footer (S142' <<<"$as" >/dev/null && bad 8 "AppShellLayout's comment still describes the site footer"
vl="$(doc_before "$VS" '^export const VERSION_LINE')$(doc_before "$VS" '^// S131')"
vtop="$(node -e 'const s=require("node:fs").readFileSync(process.argv[1],"utf8"); const m=s.match(/^\/\*\*[\s\S]*?\*\//); process.stdout.write(m?m[0]:"")' "$VS")"
grep -F 'S285' <<<"$vl$vtop" >/dev/null || bad 8 "the version line's comment does not name S285's link"
au="$(doc_before "$AU" '^export function AfterUpdatePointer\(')"
grep -F 'version link' <<<"$au" >/dev/null || bad 8 "AfterUpdatePointer's comment does not name the version link"
grep -F "change log link (rail)" <<<"$au" >/dev/null && bad 8 "AfterUpdatePointer's comment still aims at the menu's change log link"
lx="$(doc_before "$LT" '^export const LEGAL_TEXT = ')"
grep -iF 'footer' <<<"$lx" >/dev/null && bad 8 "LEGAL_TEXT's comment still names the footer's links"
grep -F 'S285' <<<"$lx" >/dev/null || bad 8 "LEGAL_TEXT's comment does not name S285's menu foot"
node tools/comments-stale/comments-stale.js --base "$BASE" >"$TMP/stale.log" 2>&1 || bad 8 "pnpm comments:stale exited nonzero: $(tail -3 "$TMP/stale.log" | tr '\n' ' ')"
while IFS= read -r line; do
	f="${line%%: *}"
	rest="${line#*: }"
	sym="${rest%% —*}"
	grep -xF -- "$f" "$TMP/changed" >/dev/null || continue
	ok=""
	for k in ${COMMENTS_STILL_TRUE[@]+"${COMMENTS_STILL_TRUE[@]}"}; do [ "${k%% *}" = "$f:$sym" ] && ok=1; done
	[ -n "$ok" ] || bad 8 "comments:stale flags $f: $sym (code changed, comment did not) and COMMENTS_STILL_TRUE does not name it"
done < <(grep -E ' — code changed, comment did not' "$TMP/stale.log")
git show "$BASE:web/vitest.config.ts" >"$TMP/vc.base" 2>/dev/null
for k in lines functions branches statements; do
	was="$(grep -E "^\s*$k: [0-9.]+," "$TMP/vc.base" | head -1 | grep -oE '[0-9.]+')"
	now="$(grep -E "^\s*$k: [0-9.]+," web/vitest.config.ts | head -1 | grep -oE '[0-9.]+')"
	node -e 'process.exit(Number(process.argv[2]) >= Number(process.argv[1]) ? 0 : 1)' "$was" "$now" || bad 8 "web's $k floor fell from $was to $now"
done
# Rule 21: the floors sit at the measured values rounded down, measured as web's test task measures them.
if (cd web && pnpm exec vitest run --coverage --coverage.reporter=json-summary --coverage.reportsDirectory="$TMP/cov" >"$TMP/cov.log" 2>&1); then
	node -e '
		const fs = require("fs");
		const total = JSON.parse(fs.readFileSync(process.argv[1] + "/cov/coverage-summary.json", "utf8")).total;
		const src = fs.readFileSync("web/vitest.config.ts", "utf8");
		const errs = [];
		for (const k of ["lines", "branches", "functions", "statements"]) {
			const m = src.match(new RegExp("\\b" + k + ":\\s*([0-9.]+)"));
			const want = Math.floor(total[k].pct);
			if (!m || Number(m[1]) < want) errs.push(k + " floor " + (m ? m[1] : "missing") + " < measured " + total[k].pct);
		}
		if (errs.length) { console.log(errs.join("; ")); process.exit(1); }
	' "$TMP" >"$TMP/floor.log" 2>&1 || bad 8 "web's floors not raised to measured: $(cat "$TMP/floor.log")"
else
	bad 8 "web's coverage run failed: $(grep -iE 'threshold|ERROR' "$TMP/cov.log" | head -3 | tr '\n' ' ')"
fi

# --- Check 9: AC 9: design captures ---
[ -f e2e/design/S285.spec.ts ] || bad 9 "e2e/design/S285.spec.ts missing"
D=docs/v3/design-checks/S285
png_dim() { node -e 'const b=require("fs").readFileSync(process.argv[1]);process.stdout.write(String(b.readUInt32BE(16)))' "$1"; }
FRAMES="game-header-always-medium game-header-always-mobile
menu-foot-desktop menu-foot-medium menu-foot-mobile
menu-foot-version-current-desktop menu-foot-version-current-medium menu-foot-version-current-mobile
menu-foot-version-highlighted-desktop menu-foot-version-highlighted-medium menu-foot-version-highlighted-mobile
menu-more-collapsed-desktop menu-more-collapsed-medium menu-more-collapsed-mobile
menu-more-expanded-desktop menu-more-expanded-medium menu-more-expanded-mobile menu-more-expanded-signed-out-mobile
page-no-footer-desktop page-no-footer-medium page-no-footer-mobile
page-no-footer-live-desktop page-no-footer-live-medium page-no-footer-live-mobile
page-no-footer-live-short-desktop page-no-footer-live-short-medium page-no-footer-live-short-mobile
page-no-footer-signed-out-desktop page-no-footer-signed-out-medium page-no-footer-signed-out-mobile"
n=0
for frame in $FRAMES; do
	n=$((n + 1))
	[ -f "docs/v3/visual/shell-scoreboard/amendments/$frame.png" ] || bad 9 "A20 has no frame $frame.png"
	case "$frame" in *-mobile) want=390 ;; *-medium) want=768 ;; *-desktop) want=1200 ;; esac
	f="$D/$frame.png"
	if [ ! -f "$f" ]; then
		bad 9 "$f missing"
		continue
	fi
	[ "$(png_dim "$f")" = "$want" ] || bad 9 "$f is $(png_dim "$f")px wide, not $want"
done
[ "$n" = 30 ] || bad 9 "the grader lists $n frames, not A20's 30"

# --- Check 10: AC 10: Status done ---
[ "$(story_snapshot_status S285)" = "done" ] || bad 10 "S285's snapshot does not record Status done"

# --- Check 11: fence ---
fence='^(web/src/|web/vitest\.config\.ts$|e2e/flows/|e2e/design/|docs/v3/design-checks/|docs/v3/backlog/|docs/v3/audit/|changelog\.d/S285\.md$|scripts/verify-S285\.sh$)'
while IFS= read -r f; do
	[ -z "$f" ] && continue
	grep -E "$fence" <<<"$f" >/dev/null || bad 11 "outside the fence: $f"
done <"$TMP/changed"
own_added="$(story_own_diff S285 "$BASE" --name-status --diff-filter=A -- scripts/verify-S285.sh)"
[ -n "$own_added" ] || [ -n "$(git ls-files --others --exclude-standard -- scripts/verify-S285.sh)" ] || bad 11 "scripts/verify-S285.sh was not created by S285"
grep -E '^(scripts|test)/' "$TMP/changed" | grep -vxF 'scripts/verify-S285.sh' >"$TMP/scripts" || true
[ -s "$TMP/scripts" ] && bad 11 "S285 changed a file under scripts/ or test/: $(head -1 "$TMP/scripts")"

report "verify-S285"
exit $?
