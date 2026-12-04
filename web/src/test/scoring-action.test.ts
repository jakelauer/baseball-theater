/**
 * S203 AC 5: the constructed game moves one run of Ian Happ's two-run single onto a wild pitch during
 * it, and changes nothing else.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AtBat } from "@bt/domain/plays";
import { playRows, runsOnRow } from "@bt/domain/plays-room";
import {
	describe, expect, it,
} from "vitest";
import { SCORING_ACTION_AT_BAT, withScoringAction } from "./scoring-action.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../fixtures");
const PLAYS: AtBat[] = JSON.parse(readFileSync(join(FIXTURES, "plays-823823.json"), "utf8"));

describe("the constructed scoring action (S203 AC 5)", () =>
{
	it("S203 AC 5: a wild pitch scores one run before the at-bat's result; the action row reads 1 and the at-bat k − 1; nothing else changes", () =>
	{
		const copy = structuredClone(PLAYS);
		const plays = withScoringAction(PLAYS);
		// The input is untouched.
		expect(PLAYS).toEqual(copy);
		const at = PLAYS.findIndex((play) => play.about.atBatIndex === SCORING_ACTION_AT_BAT);
		const original = PLAYS[at]!;
		const changed = plays[at]!;
		const before = PLAYS[at - 1]!.result;
		// k: what the at-bat raised the batting (away) side's score by.
		const k = original.result.awayScore! - before.awayScore!;
		expect(original.about.halfInning).toBe("top");
		expect(k).toBe(2);
		expect(changed.actions).toHaveLength(1);
		const action = changed.actions![0]!;
		expect(action).toMatchObject({
			event: "Wild Pitch",
			awayScore: before.awayScore! + 1,
			homeScore: before.homeScore,
		});
		expect(action.index).toBeLessThan(original.pitches.length);
		// The result and every other at-bat are as recorded.
		expect({
			...changed,
			actions: undefined,
		}).toEqual({
			...original,
			actions: undefined,
		});
		expect(plays.filter((_, i) => i !== at)).toEqual(PLAYS.filter((_, i) => i !== at));
		const rows = playRows(plays);
		const actionRow = rows.find((row) => row.kind === "action")!;
		const atBatRow = rows.find((row) => row.kind === "atBat" && row.atBat.about.atBatIndex === SCORING_ACTION_AT_BAT)!;
		expect(runsOnRow(rows, actionRow)).toBe(1);
		expect(runsOnRow(rows, atBatRow)).toBe(k - 1);
	});
});
