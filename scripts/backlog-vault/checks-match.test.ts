/**
 * scripts/lib/checks.sh `has_match` (S308 AC 4; docs/v3/LOOP.md §7 checklist item 38): the one helper for "does this
 * text match" under `set -o pipefail`, where `… | grep -q` fails at random (grep exits at its first match and the writer
 * dies of SIGPIPE). Each half runs 200 times in one bash process, on output far larger than a pipe buffer (64 KiB on
 * macOS and Linux) whose match is its first line, which is when the bare form fails most. Timed alone at 5.8 s (has_match)
 * and 2.0 s (the bare form) on the 2026-12-04 build machine; each carries a 60 s timeout, ten times that, for a loaded
 * parallel run (docs/v3/LOOP.md §7 checklist item 42), and the whole backlog tool suite passed with it running.
 */
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	describe, expect, it,
} from "vitest";

const CHECKS = join(dirname(fileURLToPath(import.meta.url)), "../lib/checks.sh");
const RUNS = 200;

/**
 * Runs `<consumer>` on the big output RUNS times under `set -euo pipefail` and prints how many runs it matched. The
 * writer is a function printing a variable (a builtin write, which SIGPIPE kills when the reader has gone), never
 * `yes | head`, whose own pipe would fail under pipefail.
 */
function passes(consumer: string): number
{
	const script = `set -euo pipefail
source "${CHECKS}"
big="$(printf '%0*d' 524288 0)"
produce() { printf 'S308-MATCH\\n%s\\n' "$big"; }
ok=0
for _ in $(seq ${RUNS}); do
  if produce | ${consumer}; then ok=$((ok + 1)); fi
done
echo "$ok"`;
	const run = spawnSync("bash", ["-c", script], {
		encoding: "utf8",
		maxBuffer: 1 << 20,
	});
	expect(run.status, run.stderr).toBe(0);
	return Number(run.stdout.trim());
}

describe("has_match: grep -q's answer without its SIGPIPE under pipefail (S308 AC 4)", () =>
{
	it("S308 AC 4: has_match passes 200 of 200 runs under set -euo pipefail on output far larger than a pipe buffer", () =>
	{
		expect(passes("has_match -F S308-MATCH")).toBe(RUNS);
		// And it still says no when the text doesn't match.
		const miss = spawnSync("bash", ["-c", `set -euo pipefail; source "${CHECKS}"; if printf 'a\\nb\\n' | has_match -F zzz; then echo yes; else echo no; fi`], {
			encoding: "utf8",
		});
		expect(miss.stdout.trim()).toBe("no");
	}, 60_000);

	it("S308 AC 4: the bare pipe into grep -q fails at least once in 200 runs", (ctx) =>
	{
		const ok = passes("grep -q S308-MATCH");
		if (ok === RUNS)
		{
			// The AC allows it: a machine whose pipes never cut the writer off can't show the failure.
			console.warn(`S308 AC 4: the bare | grep -q form passed ${RUNS} of ${RUNS} runs on this machine, so its failing half is skipped`);
			ctx.skip();
		}
		expect(ok).toBeLessThan(RUNS);
	}, 60_000);

	it("answers as grep -q does on empty stdin, with or without -v (S308 fix round 1)", () =>
	{
		const answer = (args: string, tool: string) => spawnSync("bash", ["-c", `set -euo pipefail; source "${CHECKS}"; if : | ${tool} ${args}; then echo yes; else echo no; fi`], {
			encoding: "utf8",
		}).stdout.trim();
		for (const args of ["-E '^$'", "-v x", "-F x"])
		{
			expect(answer(args, "has_match"), args).toBe(answer(args, "grep -q"));
		}
	});
});
