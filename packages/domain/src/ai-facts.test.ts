import {
	describe, expect, it,
} from "vitest";
import type { AiFactPack } from "./ai-facts.js";
import { checkFactsByRule } from "./ai-facts.js";

/** An invented game: the Yankees beat the Orioles 5-3 in nine, Judge 2 hits and 3 RBI. */
const FACTS: AiFactPack = {
	teams: [{
		name: "Yankees",
		fullName: "New York Yankees",
		abbreviation: "NYY",
	}, {
		name: "Orioles",
		fullName: "Baltimore Orioles",
		abbreviation: "BAL",
	}],
	players: [{
		name: "Aaron Judge",
		team: "Yankees",
	}, {
		name: "Gunnar Henderson",
		team: "Orioles",
	}],
	stats: [{
		player: "Aaron Judge",
		label: "RBI",
		value: 3,
	}, {
		player: "Aaron Judge",
		label: "hits",
		value: 2,
	}],
	scores: ["1-0", "3-3", "5-3"],
	innings: [1, 2, 3, 4, 5, 6, 7, 8, 9],
	counts: ["3-2", "0-2"],
	names: ["Yankee Stadium"],
	attendance: 41000,
};

describe("S176 AC 6 checkFactsByRule", () =>
{
	it("S176 AC 6 finds no error in a clean draft", () =>
	{
		expect(checkFactsByRule(
			"Aaron Judge had 2 hits and 3 RBI as the Yankees beat the Orioles 5-3 at Yankee Stadium. In the seventh, Judge homered on a 3-2 pitch. Gunnar Henderson struck out on a 0-2 count in the top of the 9th. A crowd of 41000 saw it. The New York Yankees won.",
			FACTS,
		)).toEqual([]);
	});

	it("S176 AC 6 names a wrong score", () =>
	{
		expect(checkFactsByRule("The Yankees won 6-3.", FACTS)).toEqual(["Says 6-3; the facts give no 6-3 score"]);
	});

	it("S176 AC 6 names a wrong stat for the player the sentence names", () =>
	{
		expect(checkFactsByRule("Judge drove in 4 RBI.", FACTS)).toEqual(["Says 4 RBI; the facts give 3 for Judge"]);
		expect(checkFactsByRule("Judge had four hits.", FACTS)).toEqual(["Says 4 hits; the facts give 2 for Judge"]);
	});

	it("S176 AC 6 names a number the facts don't hold, digits or spelled out", () =>
	{
		expect(checkFactsByRule("It took 17 pitches.", FACTS)).toEqual(["Says 17 pitches; the facts hold no 17"]);
		expect(checkFactsByRule("Nineteen fans cheered.", FACTS)).toEqual(["Says 19 fans; the facts hold no 19"]);
		expect(checkFactsByRule("It ended 12.", FACTS)).toEqual(["Says 12; the facts hold no 12"]);
	});

	it("S176 AC 6 names a player not in the facts", () =>
	{
		expect(checkFactsByRule("Then Shohei Ohtani's homer tied it.", FACTS)).toEqual(["Names Shohei Ohtani; the facts hold no such player or team"]);
	});

	it("S176 AC 6 names a team not in the game", () =>
	{
		expect(checkFactsByRule("The Red Sox fell behind.", FACTS)).toEqual(["Names the Red Sox; the facts' teams are the Yankees and the Orioles"]);
		expect(checkFactsByRule("The Boston Red Sox fell behind.", FACTS)).toEqual(["Names the Red Sox; the facts' teams are the Yankees and the Orioles"]);
	});

	it("S176 AC 6 names a misnumbered inning in each form", () =>
	{
		const facts = {
			...FACTS,
			innings: [1, 2, 3, 4, 5, 6],
		};
		expect(checkFactsByRule("In the 7th inning it rained.", facts)).toEqual(["Says the 7th inning; the facts reach no inning 7"]);
		expect(checkFactsByRule("It rained in the seventh.", facts)).toEqual(["Says the seventh inning; the facts reach no inning 7"]);
		expect(checkFactsByRule("Judge walked in the top of the 7th, then scored.", facts)).toEqual(["Says the 7th inning; the facts reach no inning 7"]);
	});

	it("S176 AC 6 names a count that never happened", () =>
	{
		expect(checkFactsByRule("Judge homered on a 2-1 pitch.", FACTS)).toEqual(["Says a 2-1 count; the facts have no 2-1 count"]);
		expect(checkFactsByRule("He fell behind in a 1-1 count.", FACTS)).toEqual(["Says a 1-1 count; the facts have no 1-1 count"]);
	});

	it("S176 AC 6 lists each error once, in the order found", () =>
	{
		expect(checkFactsByRule("The Yankees won 6-3. The Yankees won 6-3 in the 12th inning.", FACTS)).toEqual([
			"Says 6-3; the facts give no 6-3 score",
			"Says the 12th inning; the facts reach no inning 12",
		]);
	});

	it("S176 AC 6 reads a pack with only teams and players", () =>
	{
		expect(checkFactsByRule("Judge had 2 hits.", {
			teams: [{
				name: "Yankees",
			}],
			players: [{
				name: "Aaron Judge",
			}],
		})).toEqual(["Says 2 hits; the facts hold no 2"]);
	});
});
