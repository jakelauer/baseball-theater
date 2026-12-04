import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { AtBatAction } from "@bt/domain/plays";
import type { LiveGamePlay, LiveGamePlayEvent } from "@bt/mlb-api";
import { parseGameContentResponse, parseLiveFeedResponse } from "@bt/mlb-api";
import {
	describe, expect, it,
} from "vitest";
import { mapContentHighlights, mapRecap } from "./content.js";
import {
	LIVE_FEED_FIELDS, mapAtBat, mapBoxscore, mapBoxscoreBatting, mapBoxscorePitching, mapLive, mapLiveFeed, mapPitchEvent, mapPlays,
} from "./live.js";

const rawDir = fileURLToPath(new URL("../../../fixtures/raw/", import.meta.url));

function readRaw(name: string): unknown
{
	return JSON.parse(readFileSync(rawDir + name, "utf8"));
}

const FETCHED_AT = "2026-09-06T00:00:00.000Z";

function snapshot()
{
	return mapLiveFeed(parseLiveFeedResponse(readRaw("live-823823.json")), FETCHED_AT);
}

describe("mapLiveFeed", () =>
{
	it("maps the recorded live feed onto a GameSnapshot", () =>
	{
		const game = snapshot();

		expect(game.gamePk).toBe(823823);
		expect(game.officialDate).toBe("2026-09-05");
		expect(game.teams.away.abbreviation).toBe("CHC");
		expect(game.teams.home.abbreviation).toBe("MIA");
		expect(game.venue?.name).toBe("loanDepot park");
		expect(game.status.detailedState).toBe("Final");
		expect(game.linescore?.teams.home.runs).toBeGreaterThanOrEqual(0);
		expect(game.fetchedAt).toBe(FETCHED_AT);
	});

	it("carries plays with Statcast pitch coordinates", () =>
	{
		const game = snapshot();
		expect(game.plays).toHaveLength(85);

		const pitched = game.plays.flatMap((play) => play.pitches);
		const located = pitched.filter((pitch) => pitch.pitchData !== null);
		expect(located.length).toBeGreaterThan(0);

		const first = located[0];
		expect(typeof first?.pitchData?.coordinates.pX).toBe("number");
		expect(typeof first?.pitchData?.coordinates.pZ).toBe("number");
		expect(first?.pitchData?.strikeZoneTop).toBeGreaterThan(0);
	});

	it("maps at-bat metadata the UI binds to", () =>
	{
		const [play] = snapshot().plays;
		expect(play?.about.inning).toBe(1);
		expect(play?.about.halfInning).toBe("top");
		expect(play?.matchup.batter.fullName).toBeTruthy();
		expect(play?.result.event).toBeTruthy();
	});
});

describe("mapPitchEvent — sparse input", () =>
{
	it("defaults every optional field when the upstream event carries almost nothing", () =>
	{
		const bare: LiveGamePlayEvent = {
			index: 3,
			isPitch: true,
		};
		const mapped = mapPitchEvent(bare);

		expect(mapped.pitchNumber).toBe(3);
		expect(mapped.playId).toBe("");
		expect(mapped.startTime).toBe("");
		expect(mapped.details).toEqual({
			call: null,
			callDescription: null,
			type: null,
			typeDescription: null,
			isBall: false,
			isStrike: false,
			isInPlay: false,
			ballColor: null,
		});
		expect(mapped.count).toEqual({
			balls: 0,
			strikes: 0,
			outs: 0,
		});
		expect(mapped.pitchData).toBeNull();
		expect(mapped.hitData).toBeNull();
	});

	it("returns null pitchData when coordinates are present but incomplete", () =>
	{
		const mapped = mapPitchEvent({
			index: 0,
			isPitch: true,
			pitchData: {
				coordinates: {
					pX: 0.5,
				},
			},
		});
		expect(mapped.pitchData).toBeNull();
	});

	it("fills pitchData defaults and nulls breaks when only coordinates are given", () =>
	{
		const mapped = mapPitchEvent({
			index: 0,
			isPitch: true,
			pitchData: {
				coordinates: {
					pX: 0.1,
					pZ: 2.5,
				},
			},
		});
		expect(mapped.pitchData?.startSpeed).toBe(0);
		expect(mapped.pitchData?.breaks).toBeNull();
		expect(mapped.pitchData?.coordinates.vx0).toBe(0);
	});

	it("maps breaks and hitData when both are present", () =>
	{
		const mapped = mapPitchEvent({
			index: 0,
			isPitch: true,
			pitchData: {
				coordinates: {
					pX: 0,
					pZ: 0,
				},
				breaks: {
					breakAngle: 12,
					breakLength: 6,
					spinRate: 2200,
				},
			},
			hitData: {
				launchSpeed: 95,
				launchAngle: 20,
				totalDistance: 350,
				trajectory: "fly_ball",
				coordinates: {
					coordX: 1,
					coordY: 2,
				},
			},
		});
		expect(mapped.pitchData?.breaks).toEqual({
			breakAngle: 12,
			breakLength: 6,
			spinRate: 2200,
			breakHorizontal: null,
			breakVertical: null,
		});
		expect(mapped.hitData).toEqual({
			launchSpeed: 95,
			launchAngle: 20,
			totalDistance: 350,
			trajectory: "fly_ball",
			coordinates: {
				coordX: 1,
				coordY: 2,
			},
		});
	});
});

describe("mapAtBat — sparse input", () =>
{
	it("defaults matchup, count and result when the upstream play carries almost nothing", () =>
	{
		const bare: LiveGamePlay = {
			result: {},
			about: {
				atBatIndex: 2,
				halfInning: "top",
				isTopInning: true,
				inning: 4,
			},
			playEvents: [],
		};
		const mapped = mapAtBat(bare, {
			away: 0,
			home: 0,
		});

		expect(mapped.about).toEqual({
			atBatIndex: 2,
			halfInning: "top",
			inning: 4,
			isComplete: false,
			isScoringPlay: false,
		});
		expect(mapped.result).toEqual({
			event: "",
			description: "",
			eventType: "",
			isOut: false,
			rbi: 0,
			awayScore: null,
			homeScore: null,
		});
		expect(mapped.matchup).toEqual({
			batter: {
				id: 0,
				fullName: "",
			},
			pitcher: {
				id: 0,
				fullName: "",
			},
			batSide: null,
			pitchHand: null,
		});
		expect(mapped.count).toEqual({
			balls: 0,
			strikes: 0,
			outs: 0,
		});
		expect(mapped.pitches).toEqual([]);
	});

	it("maps bottom-half innings and filters non-pitch events", () =>
	{
		const events: LiveGamePlayEvent[] = [
			{
				index: 0,
				isPitch: false,
			},
			{
				index: 1,
				isPitch: true,
			},
		];
		const mapped = mapAtBat({
			result: {},
			about: {
				atBatIndex: 0,
				halfInning: "bottom",
				isTopInning: false,
				inning: 1,
			},
			playEvents: events,
		}, {
			away: 0,
			home: 0,
		});
		expect(mapped.about.halfInning).toBe("bottom");
		expect(mapped.pitches).toHaveLength(1);
	});
});

/** A pitch, which `actions` never keeps. */
function pitch(index: number): LiveGamePlayEvent
{
	return {
		index,
		isPitch: true,
		playId: `pitch-${index}`,
	};
}

/** A non-pitch play event (an action) with the given details, ids and outs (`outs` null: MLB sent no count). */
function action(index: number, details: NonNullable<LiveGamePlayEvent["details"]>, ids: Pick<LiveGamePlayEvent, "actionPlayId" | "playId"> = {
	actionPlayId: `action-${index}`,
}, outs: number | null = 1): LiveGamePlayEvent
{
	return {
		index,
		isPitch: false,
		type: "action",
		...ids,
		...outs !== null && {
			count: {
				balls: 1,
				strikes: 1,
				outs,
			},
		},
		details,
	};
}

/** An at-bat ending in `event` with the score after it (`score` null: MLB sent none). */
function play(atBatIndex: number, playEvents: LiveGamePlayEvent[], event: string, score: [number, number] | null): LiveGamePlay
{
	return {
		result: {
			event,
			...score && {
				awayScore: score[0],
				homeScore: score[1],
			},
		},
		about: {
			atBatIndex,
			halfInning: "bottom",
			isTopInning: false,
			inning: 3,
		},
		playEvents,
	};
}

const WILD_PITCH = "Wild Pitch";
/** The at-bat before every case's last one: the score is 2–1 when the case's at-bat starts. */
const BEFORE = play(0, [pitch(0)], "Groundout", [2, 1]);

/**
 * S266 AC 2: which non-pitch events `mapPlays` keeps as `actions` on the last at-bat of each case, given the at-bats
 * before it (the running score carried from them). `want` undefined: `actions` is absent. Every row is built inline:
 * no recorded feed holds a scoring action (the design intake of 2026-11-29 scanned every `fixtures/raw/live-*.json`),
 * so the names, descriptions and ids are made up; the one recording with action events, `fixtures/raw/live-12048.json`,
 * has its own case below.
 */
const ACTION_CASES: { name: string;
	plays: LiveGamePlay[];
	want: AtBatAction[] | undefined }[] = [
	{
		name: "a wild pitch that scores one run mid at-bat: one action, one run above the score before the at-bat",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "With Jarren Duran batting, wild pitch by Carlos Rodón. Ceddanne Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), pitch(2)], "Strikeout", [2, 2])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "With Jarren Duran batting, wild pitch by Carlos Rodón. Ceddanne Rafaela scores.",
			awayScore: 2,
			homeScore: 2,
			outs: 1,
		}],
	},
	{
		name: "a steal of home: one action",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: "Stolen Base Home",
			eventType: "stolen_base_home",
			description: "Ceddanne Rafaela steals (1) home.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), pitch(2)], "Flyout", [2, 2])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: "Stolen Base Home",
			eventType: "stolen_base_home",
			description: "Ceddanne Rafaela steals (1) home.",
			awayScore: 2,
			homeScore: 2,
			outs: 1,
		}],
	},
	{
		name: "two scoring actions in one at-bat: two actions, in order, the second measured from the first",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), pitch(2), action(3, {
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball. Duran scores.",
			awayScore: 2,
			homeScore: 3,
		}, {
			actionPlayId: "action-3",
		}, 2), action(4, {
			event: "Pitching Substitution",
			eventType: "pitching_substitution",
			description: "Pitching change.",
			awayScore: 2,
			homeScore: 3,
		}), pitch(5)], "Strikeout", [2, 3])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			awayScore: 2,
			homeScore: 2,
			outs: 1,
		}, {
			index: 3,
			actionPlayId: "action-3",
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball. Duran scores.",
			awayScore: 2,
			homeScore: 3,
			outs: 2,
		}],
	},
	{
		name: "one action that scores two runs: one action",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: "Balk",
			eventType: "balk",
			description: "Balk. Two runners score.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 3,
		}), pitch(2)], "Lineout", [2, 3])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: "Balk",
			eventType: "balk",
			description: "Balk. Two runners score.",
			awayScore: 2,
			homeScore: 3,
			outs: 1,
		}],
	},
	{
		name: "an action with no scores: not kept",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
		}), pitch(2)], "Strikeout", [2, 2])],
		want: undefined,
	},
	{
		name: "a walk-off wild pitch, the at-bat's last event and its result: not kept",
		plays: [BEFORE, play(1, [pitch(0), pitch(1), action(2, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		})], WILD_PITCH, [2, 2])],
		want: undefined,
	},
	{
		name: "a walk-off wild pitch followed by a trailing non-pitch event: not kept (#794)",
		plays: [BEFORE, play(1, [pitch(0), pitch(1), action(2, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), action(3, {
			event: "Pitching Substitution",
			eventType: "pitching_substitution",
			description: "Pitching change.",
			awayScore: 2,
			homeScore: 2,
		})], WILD_PITCH, [2, 2])],
		want: undefined,
	},
	{
		name: "a scoring wild pitch mid at-bat, then a non-scoring wild pitch that ends it: the scoring one is kept (#794)",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), pitch(2), action(3, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Duran to 3rd.",
			isScoringPlay: false,
			awayScore: 2,
			homeScore: 2,
		})], WILD_PITCH, [2, 2])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			awayScore: 2,
			homeScore: 2,
			outs: 1,
		}],
	},
	{
		name: "an action carrying only actionPlayId keeps it as given",
		plays: [BEFORE, play(1, [action(0, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			isScoringPlay: true,
			awayScore: 3,
			homeScore: 1,
		}, {
			actionPlayId: "00120486-0926-0043-000c-f08cd117d70a",
		}), pitch(1)], "Single", [3, 1])],
		want: [{
			index: 0,
			actionPlayId: "00120486-0926-0043-000c-f08cd117d70a",
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			awayScore: 3,
			homeScore: 1,
			outs: 1,
		}],
	},
	{
		name: "an action carrying no id: actionPlayId null, and outs null with no count",
		plays: [BEFORE, play(1, [action(0, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			isScoringPlay: true,
			awayScore: 3,
			homeScore: 1,
		}, {}, null), pitch(1)], "Single", [3, 1])],
		want: [{
			index: 0,
			actionPlayId: null,
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			awayScore: 3,
			homeScore: 1,
			outs: null,
		}],
	},
	{
		name: "an action carrying only a playId falls back to it",
		plays: [BEFORE, play(1, [action(0, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			isScoringPlay: true,
			awayScore: 3,
			homeScore: 1,
		}, {
			playId: "play-0",
		}), pitch(1)], "Single", [3, 1])],
		want: [{
			index: 0,
			actionPlayId: "play-0",
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch.",
			awayScore: 3,
			homeScore: 1,
			outs: 1,
		}],
	},
	{
		name: "an at-bat whose result has no scores, then a non-scoring passed ball at the game's real score: measured from the at-bat before, not kept",
		plays: [BEFORE, play(1, [pitch(0)], "Groundout", null), play(2, [pitch(0), action(1, {
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball. Rafaela to 3rd.",
			isScoringPlay: false,
			awayScore: 2,
			homeScore: 1,
		}), pitch(2)], "Strikeout", [2, 1])],
		want: undefined,
	},
	{
		name: "a score-raising action MLB doesn't mark isScoringPlay is still kept",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball. Rafaela scores.",
			isScoringPlay: false,
			awayScore: 3,
			homeScore: 1,
		}), pitch(2)], "Strikeout", [3, 1])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball. Rafaela scores.",
			awayScore: 3,
			homeScore: 1,
			outs: 1,
		}],
	},
	{
		name: "a play with no non-pitch events: actions absent",
		plays: [BEFORE, play(1, [pitch(0), pitch(1)], "Home Run", [2, 2])],
		want: undefined,
	},
	{
		name: "an action MLB marks isScoringPlay at the score before it is kept",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: "Stolen Base Home",
			eventType: "stolen_base_home",
			description: "Rafaela steals home; the run is credited on the play.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 1,
		}), pitch(2)], "Strikeout", [2, 1])],
		want: [{
			index: 1,
			actionPlayId: "action-1",
			event: "Stolen Base Home",
			eventType: "stolen_base_home",
			description: "Rafaela steals home; the run is credited on the play.",
			awayScore: 2,
			homeScore: 1,
			outs: 1,
		}],
	},
	{
		name: "an action with no isScoringPlay at the score before it is not kept",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: "Pickoff Attempt 1B",
			eventType: "pickoff_attempt_1b",
			description: "Pickoff attempt at 1st base.",
			awayScore: 2,
			homeScore: 1,
		}), pitch(2)], "Strikeout", [2, 1])],
		want: undefined,
	},
	{
		name: "a pitch whose details carry a scoring run is never an action (the at-bat's own row shows it)",
		plays: [BEFORE, play(1, [pitch(0), {
			index: 1,
			isPitch: true,
			playId: "pitch-1",
			details: {
				event: "Single",
				eventType: "single",
				isScoringPlay: true,
				awayScore: 2,
				homeScore: 2,
			},
		}, pitch(2)], "Single", [2, 2])],
		want: undefined,
	},
	{
		name: "a scoring action named like the result, then a pitch: the at-bat's last scoring action, not kept (#794)",
		plays: [BEFORE, play(1, [pitch(0), action(1, {
			event: WILD_PITCH,
			eventType: "wild_pitch",
			description: "Wild pitch. Rafaela scores.",
			isScoringPlay: true,
			awayScore: 2,
			homeScore: 2,
		}), pitch(2)], WILD_PITCH, [2, 2])],
		want: undefined,
	},
];

describe("S266 AC 2: mapPlays keeps the runs scored during an at-bat as actions", () =>
{
	it.each(ACTION_CASES)("S266 AC 2: $name", ({ plays, want }) =>
	{
		const mapped = mapPlays(plays).at(-1)!;
		if (want === undefined)
		{
			expect("actions" in mapped).toBe(false);
		}
		else
		{
			expect(mapped.actions).toEqual(want);
		}
	});

	it("S266 AC 2: mapAtBat measures from the score its caller gives", () =>
	{
		const passedBall = play(0, [pitch(0), action(1, {
			event: "Passed Ball",
			eventType: "passed_ball",
			description: "Passed ball.",
			isScoringPlay: false,
			awayScore: 0,
			homeScore: 1,
		}), pitch(2)], "Single", [0, 1]);
		expect(mapAtBat(passedBall, {
			away: 0,
			home: 0,
		}).actions).toHaveLength(1);
		expect("actions" in mapAtBat(passedBall, {
			away: 0,
			home: 1,
		})).toBe(false);
	});

	it("S266 AC 2: fixtures/raw/live-12048.json's balk, passed ball and wild pitch, each with the real score before its at-bat, are not kept", () =>
	{
		const feed = parseLiveFeedResponse(readRaw("live-12048.json"));
		const found = feed.liveData.plays.allPlays.flatMap((p) => p.playEvents
			.filter((event) => !event.isPitch && ["balk", "passed_ball", "wild_pitch"].includes(event.details?.eventType ?? ""))
			.map((event) => ({
				atBatIndex: p.about.atBatIndex,
				eventType: event.details?.eventType,
				homeScore: event.details?.homeScore,
				isScoringPlay: event.details?.isScoringPlay,
			})));
		expect(found).toEqual([
			{
				atBatIndex: 12,
				eventType: "balk",
				homeScore: 0,
				isScoringPlay: false,
			},
			{
				atBatIndex: 26,
				eventType: "passed_ball",
				homeScore: 4,
				isScoringPlay: false,
			},
			{
				atBatIndex: 91,
				eventType: "wild_pitch",
				homeScore: 7,
				isScoringPlay: false,
			},
		]);
		const game = mapLiveFeed(feed, FETCHED_AT);
		for (const atBat of game.plays) expect("actions" in atBat, `at-bat ${atBat.about.atBatIndex}`).toBe(false);
	});
});

describe("mapContentHighlights", () =>
{
	it("maps highlights from the content endpoint", () =>
	{
		const content = parseGameContentResponse(readRaw("content-823823.json"));
		const highlights = mapContentHighlights(content);

		expect(highlights).toHaveLength(40);
		const first = highlights[0];
		expect(first?.title).toBeTruthy();
		expect(first?.playbackUrl).toMatch(/^https?:\/\//);
		expect(mapRecap(content)?.headline).toMatch(/Zeferjahn/);
	});
});

describe("mapBoxscore — sparse input (S2)", () =>
{
	it("has no box score until MLB sends teams", () =>
	{
		expect(mapBoxscore(undefined)).toBeUndefined();
		expect(mapBoxscore({})).toBeUndefined();
	});

	it("keeps only batters with a batting-order slot, with zeros and nulls for missing stats", () =>
	{
		expect(mapBoxscoreBatting({
			batters: [1, 2, 3],
			players: {
				ID1: {
					battingOrder: "100",
				},
				ID2: {
					person: {
						id: 2,
						fullName: "A Pitcher",
					},
				},
			},
		})).toEqual([{
			id: 1,
			fullName: "",
			position: "",
			battingOrder: "100",
			atBats: 0,
			runs: 0,
			hits: 0,
			rbi: 0,
			baseOnBalls: 0,
			strikeOuts: 0,
			avg: null,
			positions: [],
			note: null,
			isSubstitute: false,
			ops: null,
		}]);
		expect(mapBoxscoreBatting(undefined)).toEqual([]);
		expect(mapBoxscoreBatting({})).toEqual([]);
	});

	it("keeps the date line with an empty value (S207) and maps empty sides to empty tables", () =>
	{
		const empty = {
			batting: [],
			pitching: [],
			details: [],
			notes: [],
		};
		expect(mapBoxscore({
			teams: {},
			info: [{
				label: "Venue",
				value: "loanDepot park.",
			}, {
				label: "September 5, 2026",
			}, {
				value: "no label",
			}],
		})).toEqual({
			teams: {
				away: empty,
				home: empty,
			},
			info: [{
				label: "Venue",
				value: "loanDepot park.",
			}, {
				label: "September 5, 2026",
				value: "",
			}],
		});
		expect(mapBoxscore({
			teams: {},
		})?.info).toEqual([]);
	});
});

describe("mapBoxscore — pitching and details (S207)", () =>
{
	const box = () => snapshot().boxscore!;

	it("S207 AC 1: the away team's pitchers in MLB's order, Javier Assad first with MLB's line and season ERA", () =>
	{
		const { away, home } = box().teams;
		expect(away.pitching?.map((p) => p.lastInitName)).toEqual(["Assad, J", "Thielbar, C", "Thornton, T", "Rolison, R", "Zeferjahn, R"]);
		expect(away.pitching?.[0]).toEqual({
			id: 665871,
			fullName: "Javier Assad",
			lastInitName: "Assad, J",
			inningsPitched: "4.2",
			hits: 3,
			runs: 3,
			earnedRuns: 3,
			baseOnBalls: 5,
			strikeOuts: 3,
			homeRuns: 0,
			battersFaced: 20,
			era: "3.58",
			whip: "1.14",
		});
		expect(home.pitching?.map((p) => p.lastInitName)).toEqual(["Gusto, R", "Vodnik, V", "Faucher, C", "Fulton, D", "Zuber, T"]);
	});

	it("S207 AC 1: a batter carries v2's last name, every position, the substitute marker and season OPS", () =>
	{
		const shaw = box().teams.away.batting.find((b) => b.fullName === "Matt Shaw");
		expect(shaw).toMatchObject({
			lastName: "Shaw",
			positions: ["PH", "DH"],
			note: "a-",
			isSubstitute: true,
			ops: ".781",
		});
		expect(box().teams.away.batting[0]).toMatchObject({
			lastName: "Crow-Armstrong",
			positions: ["CF"],
			note: null,
			isSubstitute: false,
			ops: ".943",
		});
	});

	it("S207 AC 1: a pitcher MLB lists with no pitching line, or with no lastInitName, is handled", () =>
	{
		expect(mapBoxscorePitching({
			pitchers: [1, 2, 3],
			players: {
				ID1: {
					person: {
						id: 1,
						fullName: "No Line",
					},
					stats: {
						pitching: {},
					},
				},
				ID2: {
					person: {
						id: 2,
						fullName: "Only Name",
					},
					stats: {
						pitching: {
							outs: 0,
						},
					},
				},
			},
		})).toEqual([{
			id: 2,
			fullName: "Only Name",
			lastInitName: "Only Name",
			inningsPitched: "0.0",
			hits: 0,
			runs: 0,
			earnedRuns: 0,
			baseOnBalls: 0,
			strikeOuts: 0,
			homeRuns: 0,
			battersFaced: 0,
			era: null,
			whip: null,
		}]);
		expect(mapBoxscorePitching(undefined)).toEqual([]);
	});

	it("S207 AC 2: each team's detail groups as MLB groups them, every line, and its lettered notes", () =>
	{
		const { away, home } = box().teams;
		expect(away.details?.map((g) => g.title)).toEqual(["BATTING", "BASERUNNING", "FIELDING"]);
		expect(away.details?.[0]?.lines.map((l) => l.label)).toEqual(["2B", "HR", "TB", "RBI", "2-out RBI", "Runners left in scoring position, 2 out", "SAC", "GIDP", "Team RISP", "Team LOB"]);
		expect(away.details?.[1]?.lines).toEqual([{
			label: "CS",
			value: "Hoerner (4, 3rd base by Gusto/Mack).",
		}]);
		expect(away.details?.[2]?.lines.map((l) => l.label)).toEqual(["Outfield assists", "DP"]);
		expect(away.notes).toEqual([{
			label: "a",
			value: "Walked for Conforto in the 7th.",
		}]);
		// MLB sent the home team no BASERUNNING group.
		expect(home.details?.map((g) => g.title)).toEqual(["BATTING", "FIELDING"]);
		expect(home.notes?.map((n) => n.label)).toEqual(["a", "b", "c"]);
	});

	it("S207 AC 2: every game line MLB sends, in MLB's order, the date last with no value", () =>
	{
		expect(box().info.map((l) => l.label)).toEqual(["HBP", "Pitch timer violations", "ABS Challenge", "Pitches-strikes", "Groundouts-flyouts", "Batters faced",
			"Inherited runners-scored", "Umpires", "Weather", "Wind", "First pitch", "T", "Att", "Venue", "September 5, 2026"]);
		expect(box().info.at(-1)?.value).toBe("");
	});

	it("S207 AC 2: a group with a title but no lines, or lines with no value, is dropped", () =>
	{
		expect(mapBoxscore({
			teams: {
				away: {
					info: [{
						title: "BASERUNNING",
						fieldList: [],
					}, {
						title: "FIELDING",
						fieldList: [{
							label: "E",
						}],
					}, {
						fieldList: [{
							label: "DP",
							value: "1.",
						}],
					}],
				},
			},
		})?.teams.away.details).toEqual([]);
	});
});

describe("mapLive (S63)", () =>
{
	const live = (codedGameState: string) => ({
		gameData: {
			status: {
				codedGameState,
			},
		},
		liveData: {
			plays: {
				allPlays: [],
			},
		},
	}) as unknown as Parameters<typeof mapLive>[0];

	it("is null unless the game is in progress", () =>
	{
		expect(mapLive(live("F"))).toBeNull();
		expect(mapLive(live("S"))).toBeNull();
	});

	it("in progress with no linescore or current play yet: bases empty, no batter or pitcher", () =>
	{
		expect(mapLive(live("I"))).toEqual({
			runners: {
				first: null,
				second: null,
				third: null,
			},
			batterId: null,
			pitcherId: null,
		});
	});
});

describe("S292 AC 1: mapAtBat keeps the at-bat's automatic balls and strikes", () =>
{
	it("S292 AC 1: 823823's at-bat 2 keeps its AB (index 6, a strike, 2–3) after its four pitches, mapped as before", () =>
	{
		const game = snapshot();
		const atBat = game.plays.find((play) => play.about.atBatIndex === 2)!;
		expect(atBat.automaticCalls).toEqual([{
			index: 6,
			pitchesBefore: 4,
			call: "AB",
			description: "Automatic Strike - Batter Timeout Violation",
			kind: "strike",
			count: {
				balls: 2,
				strikes: 3,
				outs: 0,
			},
		}]);
		const raw = parseLiveFeedResponse(readRaw("live-823823.json")).liveData.plays.allPlays.find((play) => play.atBatIndex === 2)!;
		expect(atBat.pitches).toEqual(raw.playEvents.filter((event) => event.isPitch).map(mapPitchEvent));
		expect(atBat.pitches.map((pitch) => pitch.details.call)).toEqual(["C", "B", "B", "C"]);
		// The game's other at-bats have none, and carry no empty list.
		expect(game.plays.filter((play) => "automaticCalls" in play).map((play) => play.about.atBatIndex)).toEqual([2]);
	});

	it("S292 AC 1: a no_pitch event with neither flag (N, \"No Pitch\", as 189236 has) is not kept", () =>
	{
		const game = mapLiveFeed(parseLiveFeedResponse(readRaw("live-189236.json")), FETCHED_AT);
		const raw = parseLiveFeedResponse(readRaw("live-189236.json")).liveData.plays.allPlays;
		expect(raw.some((play) => play.playEvents.some((event) => event.type === "no_pitch" && event.details?.code === "N"))).toBe(true);
		expect(game.plays.filter((play) => play.automaticCalls !== undefined)).toEqual([]);
	});

	it("S292 AC 1: a hand-written automatic ball (VP) between two pitches maps as a ball, placed after the first", () =>
	{
		const raw = parseLiveFeedResponse(readRaw("live-823823.json")).liveData.plays.allPlays.find((play) => play.atBatIndex === 2)!;
		const [first, second] = raw.playEvents.filter((event) => event.isPitch);
		const vp: LiveGamePlayEvent = {
			index: 1,
			isPitch: false,
			type: "no_pitch",
			details: {
				call: {
					code: "VP",
					description: "Automatic Ball - Pitcher Pitch Timer Violation",
				},
				code: "VP",
				description: "Automatic Ball - Pitcher Pitch Timer Violation",
				isBall: true,
				isStrike: false,
			},
			count: {
				balls: 1,
				strikes: 1,
				outs: 0,
			},
		} as LiveGamePlayEvent;
		const play: LiveGamePlay = {
			...raw,
			playEvents: [first!, vp, second!],
		};
		const atBat = mapAtBat(play, {
			away: 0,
			home: 0,
		});
		expect(atBat.automaticCalls).toEqual([{
			index: 1,
			pitchesBefore: 1,
			call: "VP",
			description: "Automatic Ball - Pitcher Pitch Timer Violation",
			kind: "ball",
			count: {
				balls: 1,
				strikes: 1,
				outs: 0,
			},
		}]);
		expect(atBat.pitches).toHaveLength(2);
	});

	it("S292 AC 1: an automatic call MLB flags both a ball and a strike maps as a strike", () =>
	{
		const raw = parseLiveFeedResponse(readRaw("live-823823.json")).liveData.plays.allPlays.find((play) => play.atBatIndex === 2)!;
		const [first] = raw.playEvents.filter((event) => event.isPitch);
		const both = {
			index: 1,
			isPitch: false,
			type: "no_pitch",
			details: {
				code: "AC",
				description: "Automatic Strike",
				isBall: true,
				isStrike: true,
			},
			count: {
				balls: 0,
				strikes: 2,
				outs: 0,
			},
		} as LiveGamePlayEvent;
		const atBat = mapAtBat({
			...raw,
			playEvents: [first!, both],
		}, {
			away: 0,
			home: 0,
		});
		expect(atBat.automaticCalls?.map((call) => call.kind)).toEqual(["strike"]);
	});
});

describe("S292 AC 5: the fields the backfill's re-map takes from the feed", () =>
{
	it("S292 AC 5: LIVE_FEED_FIELDS is every field mapLiveFeed sets but highlights, fetchedAt and windowMode", () =>
	{
		expect(Object.keys(snapshot()).filter((key) => !["highlights", "fetchedAt", "windowMode"].includes(key)).sort()).toEqual([...LIVE_FEED_FIELDS].sort());
	});
});
