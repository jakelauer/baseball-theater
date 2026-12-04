/**
 * The Plays room (S41) on `fixtures/game-823823.json` + `fixtures/plays-823823.json`
 * (CHC @ MIA, 2026-09-05, Final 6–5): the boxed linescore, the inning picker, the
 * latest inning by default, its two halves, Runs, and an open at-bat built from Live's
 * cards, zone and pitch sequence. Then the accordion's open choreography and the open
 * at-bat's replay, on the first three at-bats.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AtBat } from "@bt/domain/plays";
import { pitcherLine } from "@bt/domain/live";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import userEvent from "@testing-library/user-event";
import {
	act, cleanup, fireEvent, render, screen, waitFor, within,
} from "@testing-library/react";
import type { ReactNode } from "react";
import {
	MemoryRouter, Route, Routes,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { GamePayload } from "../../api/game.js";
import { createQueryClient } from "../../api/queryClient.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { GamePage } from "../../pages/GamePage.js";
import { hydrateSettings, resetSettings } from "../../settings/store.js";
import { BODY_FONT_PX, mantineFontPx } from "../../test/fontSize.js";
import { jsonResponse } from "../../test/jsonResponse.js";
import { SCORING_ACTION_AT_BAT, withScoringAction } from "../../test/scoring-action.js";
import { shortPlayerName } from "../game/format.js";
import { AtBatViewer } from "./AtBatViewer.js";
import { PlaysPanel } from "./PlaysPanel.js";
import { PlayerProvider } from "../videos/PlayerProvider.js";
import { expectInCorner, markPlaying } from "../../test/renderWithPlayer.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");
const PLAYS: AtBat[] = JSON.parse(readFileSync(join(FIXTURES, "plays-823823.json"), "utf8"));

function game(plays: AtBat[] = PLAYS): GamePayload
{
	return {
		...JSON.parse(readFileSync(join(FIXTURES, "game-823823.json"), "utf8")),
		plays,
		fetchedAt: "2026-09-05T23:00:00.000Z",
		windowMode: "cache",
		version: 1,
		lastChangedAt: "2026-09-05T23:00:00.000Z",
	} as GamePayload;
}

function wrap(node: ReactNode)
{
	// The room reads `?play=` (S97), so it renders inside a router as the app does.
	return render(<MantineProvider><MemoryRouter><PlayerProvider>{node}</PlayerProvider></MemoryRouter></MantineProvider>);
}

/** Renders `/game/823823/plays` at `variant` and returns the Plays tab panel. */
async function playsPanel(variant: LayoutVariant = "mobile"): Promise<HTMLElement>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(game()))));
	render(
		<MantineProvider>
			<QueryClientProvider client={createQueryClient()}>
				<MemoryRouter initialEntries={["/game/823823/plays"]}><PlayerProvider>
					<Routes>
						<Route path="/game/:gamePk/:tab" element={<GamePage variant={variant} />} />
					</Routes>
				</PlayerProvider></MemoryRouter>
			</QueryClientProvider>
		</MantineProvider>,
	);
	await screen.findByRole("navigation", {
		name: "Inning picker",
	});
	return screen.getByRole("tabpanel");
}

/** The accordion item of one at-bat. */
function item(atBat: AtBat): HTMLElement
{
	return document.getElementById(`at-bat-${atBat.about.atBatIndex}`)!;
}

/** The control that opens or closes one at-bat. */
function control(panel: HTMLElement, atBat: AtBat): HTMLElement
{
	return within(panel).getByRole("button", {
		name: new RegExp(`${atBat.matchup.batter.fullName} —`),
	});
}

afterEach(() =>
{
	cleanup();
	vi.unstubAllGlobals();
	vi.useRealTimers();
	vi.restoreAllMocks();
});

describe("the Plays room on 823823 (S41)", () =>
{
	it("picker: the boxed linescore, and every inning 1–9 in order then Runs", async () =>
	{
		const panel = await playsPanel();
		expect(within(panel).getByRole("table", {
			name: "Linescore",
		})).toBeInTheDocument();
		const nav = within(panel).getByRole("navigation", {
			name: "Inning picker",
		});
		expect(within(nav).getAllByRole("button").map((b) => b.textContent)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "Runs"]);
	});

	it("halves: the 9th by default, top and bottom; choosing 8 shows the 8th", async () =>
	{
		const panel = await playsPanel();
		const nav = within(panel).getByRole("navigation", {
			name: "Inning picker",
		});
		expect(within(nav).getByRole("button", {
			name: "9",
		})).toHaveAttribute("aria-current", "true");
		expect(within(panel).getByText("Top 9th · CHC")).toBeInTheDocument();
		expect(within(panel).getByText("Bottom 9th · MIA")).toBeInTheDocument();
		const ninth = PLAYS.filter((play) => play.about.inning === 9);
		expect(within(panel).getAllByRole("button", {
			name: /^(Top|Bot) 9 · /,
		})).toHaveLength(ninth.length);
		// A row leads with its result, then MLB's description (S203).
		const first = ninth[0]!;
		expect(control(panel, first)).toHaveTextContent(`${first.result.event}${first.result.description}`);

		fireEvent.click(within(nav).getByRole("button", {
			name: "8",
		}));
		expect(within(panel).getByText("Top 8th · CHC")).toBeInTheDocument();
		expect(within(panel).getByText("Bottom 8th · MIA")).toBeInTheDocument();
		expect(within(panel).queryByText("Top 9th · CHC")).toBeNull();
		expect(within(panel).getAllByRole("button", {
			name: /^(Top|Bot) 8 · /,
		})).toHaveLength(PLAYS.filter((play) => play.about.inning === 8).length);
	});

	it("default: no at-bat is open (owner, 2026-11-12: \"the plays view shouldn't expand any plays by default\")", async () =>
	{
		const panel = await playsPanel();
		expect(within(panel).queryByTestId("catcher-view")).toBeNull();
		for (const play of PLAYS.filter((p) => p.about.inning === 9)) expect(control(panel, play)).toHaveAttribute("aria-expanded", "false");
	});

	it("open: the 9th's last at-bat shows the zone and its pitches newest first", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		const panel = await playsPanel();
		const last = PLAYS.filter((play) => play.about.inning === 9).at(-1)!;
		fireEvent.click(control(panel, last));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		const open = item(last);
		expect(within(open).getByTestId("catcher-view")).toBeInTheDocument();
		const rows = within(open).getAllByTestId("pitch-row");
		expect(rows).toHaveLength(last.pitches.length);
		// Every pitch starts closed (#522).
		expect(rows[0]).toHaveAttribute("data-expanded", "false");
		expect(within(panel).getAllByTestId("catcher-view")).toHaveLength(1);
	});

	it("expand: opening an at-bat shows its zone and one pitch row per pitch", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		const panel = await playsPanel();
		const atBat = PLAYS.filter((play) => play.about.inning === 9)[0]!;
		fireEvent.click(control(panel, atBat));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(within(item(atBat)).getAllByTestId("pitch-row")).toHaveLength(atBat.pitches.length);
	});

	it("cards: an early at-bat's cards total through that at-bat, not the game", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		const panel = await playsPanel();
		fireEvent.click(within(panel).getByRole("button", {
			name: "1",
		}));
		const atBat = PLAYS.filter((play) => play.about.inning === 1).at(-1)!;
		fireEvent.click(control(panel, atBat));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		const through = pitcherLine(PLAYS, atBat.matchup.pitcher.id, atBat.about.atBatIndex);
		const whole = pitcherLine(PLAYS, atBat.matchup.pitcher.id, Number.MAX_SAFE_INTEGER);
		expect(through.pitches).toBeLessThan(whole.pitches);
		const card = within(item(atBat)).getByTestId("card-pitcher");
		expect(card).toHaveTextContent(`${through.pitches} P (${through.strikes} S / ${through.balls} B)`);
		expect(within(item(atBat)).getByTestId("card-batter")).toHaveTextContent(atBat.matchup.batter.fullName);
	});

	it("runs: the nine scoring plays in game order with the score after each, Conforto first and Stowers last; they open the same way", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		const panel = await playsPanel();
		fireEvent.click(within(panel).getByRole("button", {
			name: "Runs",
		}));
		expect(within(panel).getByText("Scoring plays")).toBeInTheDocument();
		const rows = within(panel).getAllByRole("button", {
			name: /^(Top|Bot) \d+ · .* — /,
		});
		expect(rows).toHaveLength(9);
		expect(rows[0]).toHaveAccessibleName("Top 3 · Michael Conforto — Home Run");
		expect(rows[0]).toHaveTextContent("1 run · CHC 1–0");
		expect(rows.at(-1)).toHaveAccessibleName("Bot 7 · Kyle Stowers — Home Run");
		expect(rows.at(-1)).toHaveTextContent("1 run · CHC 6–5");
		// Runs opens on nothing; a row opens like an inning's.
		expect(within(panel).queryByTestId("catcher-view")).toBeNull();
		const stowers = PLAYS.filter((play) => play.about.isScoringPlay).at(-1)!;
		fireEvent.click(rows.at(-1)!);
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(item(stowers)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(within(item(stowers)).getByTestId("matchup-cards")).toBeInTheDocument();
	});

	it("says so when a game has no plays yet, or no runs yet", () =>
	{
		wrap(<PlaysPanel game={game([])} variant="mobile" />);
		expect(screen.getByText("No pitch-level play data for this game yet.")).toBeInTheDocument();
		cleanup();
		wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		fireEvent.click(screen.getByRole("button", {
			name: "Runs",
		}));
		expect(screen.getByText("No scoring plays yet.")).toBeInTheDocument();
	});
});

describe("an inning view and an opened play (owner's design waivers, 2026-11-25)", () =>
{
	// The ratified `plays-mobile` frame draws `9TH INNING` over `TOP 9TH · NYY`; the owner waived
	// it: "the inning view shows only \"Top 9th · CHC\" / \"Bottom 9th · MIA\"" (#526).
	it("an inning chosen in the picker shows its half-inning headers but no inning header (#526)", async () =>
	{
		const panel = await playsPanel();
		expect(within(panel).getByText("Top 9th · CHC")).toBeInTheDocument();
		expect(within(panel).queryByText("9th inning")).toBeNull();
	});

	// The ratified `plays-mobile` frame and game-rooms DESIGN ("the pitch accordion newest-first with
	// the last pitch open") draw the newest pitch expanded; the owner waived it: "an opened play shows
	// every pitch closed, its pitches still replay in the zone, and the zone shows the last pitch until
	// you open one" (#522).
	it("opening a play shows all of its pitches collapsed (#522)", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		const panel = await playsPanel();
		const last = PLAYS.filter((play) => play.about.inning === 9).at(-1)!;
		fireEvent.click(control(panel, last));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(item(last)).getAllByTestId("pitch-row").map((row) => row.dataset.expanded)).toEqual(last.pitches.map(() => "false"));
	});
});

describe("Plays headers are never smaller than body text (#527)", () =>
{
	it("each half's header, and the Runs view's heading, draw at body size or larger", async () =>
	{
		const panel = await playsPanel();
		for (const header of ["Top 9th · CHC", "Bottom 9th · MIA"])
		{
			expect(mantineFontPx(within(panel).getByText(header)), header).toBeGreaterThanOrEqual(BODY_FONT_PX);
		}
		fireEvent.click(within(panel).getByRole("button", {
			name: "Runs",
		}));
		expect(mantineFontPx(within(panel).getByText("Scoring plays"))).toBeGreaterThanOrEqual(BODY_FONT_PX);
	});
});

describe("opening an at-bat (S64 choreography, kept in S41)", () =>
{
	it("the open one snaps shut, the tapped one scrolls to the top, then opens and replays each pitch in turn", () =>
	{
		vi.useFakeTimers();
		let now = 0;
		// One frame every 16 ms of timer time, each a tenth of a second of the replay.
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() =>
		{
			now += 100;
			tick(now);
		}, 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		vi.spyOn(performance, "now").mockImplementation(() => now);
		const scrollBy = vi.fn();
		vi.stubGlobal("scrollBy", scrollBy);
		// The tapped at-bat sits 300px down the screen until it's scrolled to.
		let atTop = false;
		const scrolled: Element[] = [];
		vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(function (this: Element)
		{
			scrolled.push(this);
			atTop = true;
		});
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({
			top: atTop ? 0 : 300,
		}) as DOMRect);
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		// Nothing starts open: open the last at-bat first, then tap the second.
		const first = item(PLAYS[2]!);
		expect(within(first).queryByTestId("catcher-view")).toBeNull();
		fireEvent.click(control(container, PLAYS[2]!));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(first).getByTestId("catcher-view")).toBeInTheDocument();
		scrolled.length = 0;
		scrollBy.mockClear();
		atTop = false;
		const second = PLAYS[1]!;
		const tapped = item(second);
		const button = control(container, second);
		fireEvent.click(button);
		// 1. The open one has shut, the tapped one held in place; 2. it scrolls up, not yet open.
		expect(within(first).queryByTestId("catcher-view")).toBeNull();
		expect(scrollBy).toHaveBeenCalledWith(0, 0);
		expect(scrolled).toEqual([tapped]);
		expect(within(tapped).queryByTestId("catcher-view")).toBeNull();
		// 3. The scroll ends: it opens, and once open its first pitch is thrown.
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(tapped).getByTestId("catcher-view")).toBeInTheDocument();
		act(() =>
		{
			for (const panel of tapped.querySelectorAll(".mantine-Accordion-panel"))
			{
				for (const el of [panel, panel.parentElement!])
				{
					const event = new Event("transitionend", {
						bubbles: true,
					});
					Object.defineProperty(event, "propertyName", {
						value: "height",
					});
					el.dispatchEvent(event);
				}
			}
		});
		act(() =>
		{
			vi.advanceTimersByTime(16);
		});
		expect(within(tapped).getByTestId("zone-ball")).toBeInTheDocument();
		// No pitch wears the "current pitch" ring while the at-bat replays.
		expect(tapped.querySelector('circle[r="10"]')).toBeNull();
		const located = second.pitches.filter((p) => p.pitchData);
		// The replay opens no pitch in the sequence (#522) and chooses none in the zone (game-rooms A9, S204).
		const lastPitch = located.at(-1)!;
		expect(within(tapped).getAllByTestId("pitch-row").map((row) => row.dataset.expanded)).toEqual(second.pitches.map(() => "false"));
		// ...and the rest follow, overlapping in the air, until the last has landed
		// (each step's effects run between acts).
		let most = 0;
		for (let step = 0; step < 40; step++)
		{
			act(() =>
			{
				vi.advanceTimersByTime(16);
			});
			most = Math.max(most, within(tapped).queryAllByTestId("zone-ball").length);
		}
		expect(most).toBeGreaterThan(1);
		const last = within(tapped).getByRole("button", {
			name: `Pitch ${lastPitch.pitchNumber}`,
		});
		// Once it's over no pitch is chosen, so none wears the ring (owner, 2026-11-29: "Keep it, end unchosen").
		expect(last).toHaveAttribute("aria-pressed", "false");
		expect(tapped.querySelector('circle[r="10"]')).toBeNull();

		// Closing it scrolls nothing.
		fireEvent.click(button);
		act(() =>
		{
			vi.runAllTimers();
		});
		expect(scrolled).toHaveLength(1);
		expect(within(tapped).queryByTestId("catcher-view")).toBeNull();
	});

	it("an at-bat already at the top opens straight away, its row stays the same row with the matchup in the cards, and it replays with no open animation to end", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		const scrolled = vi.spyOn(Element.prototype, "scrollIntoView");
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[0]!;
		fireEvent.click(control(container, atBat));
		expect(scrolled).not.toHaveBeenCalled();
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		// One row closed or open (A9's play-row, S203): the open row keeps its title and description; the cards name the matchup.
		expect(control(container, atBat)).toHaveTextContent(`${atBat.result.event}${atBat.result.description}`);
		expect(within(item(atBat)).getByTestId("card-batter")).toHaveTextContent(atBat.matchup.batter.fullName);
		expect(within(item(atBat)).getByTestId("card-pitcher")).toHaveTextContent(atBat.matchup.pitcher.fullName);
		expect(within(item(atBat)).getAllByText(atBat.result.description)).toHaveLength(1);
		act(() =>
		{
			vi.advanceTimersByTime(600);
		});
		expect(within(item(atBat)).getByTestId("zone-ball")).toBeInTheDocument();
	});

	it("a second tap before the scroll ends wins; opening again replays again", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		let atTop = false;
		vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() =>
		{
			atTop = true;
		});
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({
			top: atTop ? 0 : 300,
		}) as DOMRect);
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const [first, second] = [PLAYS[0]!, PLAYS[1]!];
		fireEvent.click(control(container, second));
		atTop = false;
		fireEvent.click(control(container, first));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(item(second)).queryByTestId("catcher-view")).toBeNull();
		expect(within(item(first)).getByTestId("catcher-view")).toBeInTheDocument();
		act(() =>
		{
			vi.advanceTimersByTime(600);
		});
		expect(within(item(first)).getByTestId("zone-ball")).toBeInTheDocument();
	});

	it("an at-bat opens once its scroll settles, or when it can't scroll, without waiting a second for a scrollend that never comes (#420)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() => tick(performance.now()), 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		vi.stubGlobal("scrollBy", vi.fn());
		// The page can't scroll the tapped at-bat any higher (the last rows of a short page),
		// so the browser fires no `scrollend`.
		vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({
			top: 300,
		}) as DOMRect);
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[2]!;
		fireEvent.click(control(container, atBat));
		// Nothing moves, so it waits out the frames a late-starting scroll gets (ten), not a second.
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		expect(within(item(atBat)).queryByTestId("catcher-view")).toBeNull();
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
	});

	it("an at-bat waits for a smooth scroll that starts late, then opens once it stops (#420)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() => tick(performance.now()), 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		vi.stubGlobal("scrollBy", vi.fn());
		vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
		// The scroll sits still on screen for its first frames, then moves partway and stops
		// short of the top (the last rows of a short page).
		let moved = false;
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({
			top: moved ? 200 : 300,
		}) as DOMRect);
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[2]!;
		fireEvent.click(control(container, atBat));
		act(() =>
		{
			vi.advanceTimersByTime(90);
		});
		expect(within(item(atBat)).queryByTestId("catcher-view")).toBeNull();
		moved = true;
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
	});

	it("closing an at-bat doesn't start its replay again while it collapses (#420)", () =>
	{
		vi.useFakeTimers();
		let now = 0;
		// One frame every 16 ms of timer time, each a tenth of a second of the replay.
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() =>
		{
			now += 100;
			tick(now);
		}, 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		vi.spyOn(performance, "now").mockImplementation(() => now);
		vi.stubGlobal("scrollBy", vi.fn());
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[0]!;
		const located = atBat.pitches.filter((p) => p.pitchData).length;
		// Every pitch's dot back in the zone, the replay over: a replay that started again would hide the
		// pitches not yet thrown. (`hidden`: a collapsing panel is aria-hidden, but its contents are still there.)
		const settled = () => item(atBat).querySelector("[data-testid=at-bat-viewer]")?.getAttribute("data-replayed") === "true" &&
			within(item(atBat)).getAllByRole("button", {
				name: /^Pitch \d+$/,
				hidden: true,
			}).length === located;
		// Counted, not matched: the test runner can't print a stray SVG ball in a failure.
		const balls = () => within(item(atBat)).queryAllByTestId("zone-ball").length;
		// Already at the top, it opens at once; its replay starts and plays out in full.
		fireEvent.click(control(container, atBat));
		act(() =>
		{
			vi.advanceTimersByTime(600);
		});
		expect(within(item(atBat)).getByTestId("zone-ball")).toBeInTheDocument();
		for (let step = 0; step < 60; step++)
		{
			act(() =>
			{
				vi.advanceTimersByTime(16);
			});
		}
		expect(settled()).toBe(true);
		// Closing keeps the finished at-bat as it was through the collapse: no replay.
		fireEvent.click(control(container, atBat));
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(balls()).toBe(0);
		expect(settled()).toBe(true);
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		expect(balls()).toBe(0);
		expect(settled()).toBe(true);
	});

	it("closing an at-bat keeps its contents in the panel until the collapse ends, so the page doesn't jump (#420)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[0]!;
		fireEvent.click(control(container, atBat));
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		fireEvent.click(control(container, atBat));
		expect(control(container, atBat)).toHaveAttribute("aria-expanded", "false");
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		act(() =>
		{
			vi.advanceTimersByTime(1000);
		});
		expect(within(item(atBat)).queryByTestId("catcher-view")).toBeNull();
	});

	it("switching from one open play to another opens the new one instantly, as the old one closes, so the page doesn't jump (#521)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const [first, second] = [PLAYS[0]!, PLAYS[1]!];
		const panel = (atBat: AtBat) => item(atBat).querySelector<HTMLElement>(".mantine-Accordion-panel");
		// The first play opens from nothing, with the open animation.
		fireEvent.click(control(container, first));
		expect(panel(first)?.style.transition).toContain("200ms");
		// Already at the top (jsdom's rects are all 0), the second opens at once: with no animation.
		fireEvent.click(control(container, second));
		expect(within(item(second)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(panel(second)?.style.transition ?? "").toBe("");
		// Its pitches replay straight away, with no open animation to wait out.
		act(() =>
		{
			vi.advanceTimersByTime(20);
		});
		expect(within(item(second)).getByTestId("zone-ball")).toBeInTheDocument();
	});

	it("a second tap while a switch is still scrolling opens instantly too (#521)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		let top = 0;
		vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({
			top,
		}) as DOMRect);
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const [first, second, third] = [PLAYS[0]!, PLAYS[1]!, PLAYS[2]!];
		// The first opens at once (at the top); the second, 300px down, closes it and starts scrolling.
		fireEvent.click(control(container, first));
		top = 300;
		fireEvent.click(control(container, second));
		// Before that scroll ends, the third is tapped; its scroll ends and it opens with no animation.
		fireEvent.click(control(container, third));
		act(() =>
		{
			window.dispatchEvent(new Event("scrollend"));
		});
		expect(within(item(third)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(item(third).querySelector<HTMLElement>(".mantine-Accordion-panel")?.style.transition ?? "").toBe("");
	});

	it("closing again after a quick reopen keeps the contents through the whole second collapse (#420)", () =>
	{
		vi.useFakeTimers();
		vi.stubGlobal("scrollBy", vi.fn());
		const { container } = wrap(<PlaysPanel game={game(PLAYS.slice(0, 3))} variant="mobile" />);
		const atBat = PLAYS[0]!;
		const button = control(container, atBat);
		// Open (at the top, so at once), close, reopen 100 ms in, close again 100 ms later.
		fireEvent.click(button);
		fireEvent.click(button);
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		fireEvent.click(button);
		act(() =>
		{
			vi.advanceTimersByTime(100);
		});
		fireEvent.click(button);
		// The first close's wait would have ended here; the second collapse is still running.
		act(() =>
		{
			vi.advanceTimersByTime(150);
		});
		expect(within(item(atBat)).getByTestId("catcher-view")).toBeInTheDocument();
		act(() =>
		{
			vi.advanceTimersByTime(200);
		});
		expect(within(item(atBat)).queryByTestId("catcher-view")).toBeNull();
	});
});

describe("AtBatViewer", () =>
{
	it("Animate pitch replays the selected pitch in the zone; choosing a pitch stops a replay of the at-bat", () =>
	{
		vi.useFakeTimers();
		const atBat = PLAYS.find((play) => play.pitches.filter((p) => p.pitchData).length >= 3)!;
		const { rerender } = wrap(<AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" />);
		// Off until a pitch is chosen (game-rooms A9, S204): choose the newest, then animate it.
		expect(screen.getByRole("button", {
			name: "Animate pitch",
		})).toBeDisabled();
		fireEvent.click(screen.getAllByTestId("pitch-row")[0]!.querySelector("button")!);
		fireEvent.click(screen.getByRole("button", {
			name: "Animate pitch",
		}));
		act(() =>
		{
			vi.advanceTimersByTime(20);
		});
		expect(screen.getByTestId("zone-ball")).toBeInTheDocument();
		act(() =>
		{
			vi.runAllTimers();
		});
		// Replay the at-bat, then stop it by choosing the first pitch in the sequence.
		rerender(<MantineProvider><AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" autoplay={1} /></MantineProvider>);
		const firstPitch = atBat.pitches[0]!;
		fireEvent.click(screen.getAllByTestId("pitch-row").at(-1)!.querySelector("button")!);
		act(() =>
		{
			vi.runAllTimers();
		});
		expect(screen.queryByTestId("zone-ball")).toBeNull();
		expect(screen.getByRole("button", {
			name: `Pitch ${firstPitch.pitchNumber}`,
		})).toHaveAttribute("aria-pressed", "true");
	});

	it("an open pitch closes when its header is tapped, leaving none open (#522)", () =>
	{
		const atBat = PLAYS.find((play) => play.pitches.length >= 2)!;
		wrap(<AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" />);
		const open = screen.getAllByTestId("pitch-row")[0]!;
		fireEvent.click(within(open).getByRole("button"));
		expect(open).toHaveAttribute("data-expanded", "true");
		fireEvent.click(within(open).getByRole("button"));
		expect(screen.getAllByTestId("pitch-row").map((row) => row.dataset.expanded)).toEqual(atBat.pitches.map(() => "false"));
	});

	// Claude's review of #567: the replay token lands up to `OPEN_MS + 400` ms after the at-bat
	// mounts, and must not close a pitch the viewer opened before it.
	it("a pitch opened before the opening replay starts stays open when it starts (#522)", () =>
	{
		const atBat = PLAYS.find((play) => play.pitches.length >= 2 && play.pitches.some((p) => p.pitchData))!;
		const { rerender } = wrap(<AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" />);
		const second = screen.getAllByTestId("pitch-row").at(-2)!;
		fireEvent.click(within(second).getByRole("button"));
		// The same tree as `wrap`, so the viewer updates rather than remounting.
		rerender(<MantineProvider><MemoryRouter><PlayerProvider><AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" autoplay={1} /></PlayerProvider></MemoryRouter></MantineProvider>);
		expect(screen.getAllByTestId("pitch-row").at(-2)).toHaveAttribute("data-expanded", "true");
	});

	it("an at-bat with no pitches has nothing to animate", () =>
	{
		wrap(<AtBatViewer plays={PLAYS} atBat={{
			...PLAYS[0]!,
			pitches: [],
		}} variant="mobile" autoplay={1} />);
		expect(screen.getByRole("button", {
			name: "Animate pitch",
		})).toBeDisabled();
	});
});

describe("the corner mini-player from a play row (S198)", () =>
{
	it("S198 AC 1: a clip started from a play row's play button keeps playing in the corner after a route change, the same element", async () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		// Frames on real timers, as this file's other tests stub them: the dialog opens a frame after it mounts.
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() => tick(performance.now()), 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		const panel = await playsPanel();
		// A clip whose play is in the game: its row carries the play button (#422).
		const clip = game().highlights.find((h) => h.playId && PLAYS.some((a) => a.pitches.some((p) => p.playId === h.playId)))!;
		const atBat = PLAYS.find((a) => a.pitches.some((p) => p.playId === clip.playId))!;
		fireEvent.click(within(within(panel).getByRole("navigation", {
			name: "Inning picker",
		})).getByRole("button", {
			name: String(atBat.about.inning),
		}));
		fireEvent.click(within(document.getElementById(`at-bat-${atBat.about.atBatIndex}`)!).getByRole("link", {
			name: clip.title,
		}));
		const dialog = await screen.findByRole("dialog");
		const video = within(dialog).getByTestId("video-player").querySelector("video")!;
		markPlaying(video, 9);
		// Off to the Box room: a route change, the Plays room and its dialog unmounted.
		fireEvent.click(screen.getByRole("tab", {
			name: "Box",
		}));
		await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		expectInCorner(video, 9);
	});
});

/** The line score's column of `inning` in `panel`: the header's control and both teams' boxes. */
function column(panel: HTMLElement, inning: number): { table: HTMLElement;
	control: HTMLElement;
	cells: HTMLElement[]; }
{
	const table = within(panel).getByRole("table", {
		name: "Linescore",
	});
	return {
		table,
		control: within(table).getByRole("button", {
			name: `Inning ${inning}`,
		}),
		cells: within(table).getAllByTestId("linescore-row").map((row) => within(row).getAllByTestId("inning-cell")[inning - 1]!),
	};
}

/** The docked inning picker in `panel`. */
function picker(panel: HTMLElement): HTMLElement
{
	return within(panel).getByRole("navigation", {
		name: "Inning picker",
	});
}

/** Expects `inning`'s column marked, and nothing else in the line score: its control and its two boxes. */
function expectMarked(panel: HTMLElement, inning: number): void
{
	const {
		table, control, cells,
	} = column(panel, inning);
	expect(control).toHaveAttribute("aria-current", "true");
	expect(control).toHaveAttribute("data-selected", "true");
	for (const cell of cells) expect(cell).toHaveAttribute("data-selected", "true");
	expect(table.querySelectorAll("[data-selected=\"true\"]")).toHaveLength(3);
	// "current" is announced once a column: on its header's control alone.
	expect(table.querySelectorAll("[aria-current]")).toHaveLength(1);
}

/** The committed final with two extra innings added to its line score (no plays in them). */
function extraInnings(): GamePayload
{
	const base = game();
	const linescore = base.linescore!;
	return {
		...base,
		linescore: {
			...linescore,
			innings: [...(linescore.innings ?? []), ...[10, 11].map((num) => ({
				num,
				away: {
					runs: 0,
				},
				home: {
					runs: 0,
				},
			}))],
		},
	};
}

describe("S202: the line score's columns and the docked inning picker (game-rooms A9)", () =>
{
	afterEach(() => resetSettings());

	it("S202 AC 1 column: every inning is one control; choosing the 6th column shows the 6th inning, the picker's 6 chosen and the column marked", async () =>
	{
		const panel = await playsPanel();
		const { table } = column(panel, 1);
		expect(within(table).getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `Inning ${n}`));
		// The default inning (the 9th) is marked from the start.
		expectMarked(panel, 9);
		fireEvent.click(column(panel, 6).control);
		expect(within(panel).getByText("Top 6th · CHC")).toBeInTheDocument();
		expect(within(picker(panel)).getByRole("button", {
			name: "6",
		})).toHaveAttribute("aria-current", "true");
		expectMarked(panel, 6);
		// A team's box answers the pointer too: the whole column is the target.
		fireEvent.click(column(panel, 3).cells[1]!);
		expect(within(panel).getByText("Bottom 3rd · MIA")).toBeInTheDocument();
		expect(within(picker(panel)).getByRole("button", {
			name: "3",
		})).toHaveAttribute("aria-current", "true");
		expectMarked(panel, 3);
		// And the picker's choice marks the column, the same state.
		fireEvent.click(within(picker(panel)).getByRole("button", {
			name: "7",
		}));
		expectMarked(panel, 7);
	});

	it("S202 AC 1 keyboard: Enter on the focused column chooses it as a click does", async () =>
	{
		const user = userEvent.setup();
		const panel = await playsPanel();
		column(panel, 6).control.focus();
		await user.keyboard("{Enter}");
		expect(within(panel).getByText("Top 6th · CHC")).toBeInTheDocument();
		expect(within(picker(panel)).getByRole("button", {
			name: "6",
		})).toHaveAttribute("aria-current", "true");
		expectMarked(panel, 6);
	});

	it("S202 AC 1 Runs: choosing Runs marks no column, and the picker keeps every inning then Runs", async () =>
	{
		const panel = await playsPanel();
		fireEvent.click(within(picker(panel)).getByRole("button", {
			name: "Runs",
		}));
		expect(within(panel).getByText("Scoring plays")).toBeInTheDocument();
		expect(column(panel, 1).table.querySelectorAll("[aria-current], [data-selected]")).toHaveLength(0);
		expect(within(picker(panel)).getAllByRole("button").map((b) => b.textContent)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "Runs"]);
	});

	for (const variant of ["medium", "desktop"] as const)
	{
		it(`S202 AC 2 ${variant}: the picker is its own sticky column to the left of the plays, never fixed or absolute`, async () =>
		{
			const panel = await playsPanel(variant);
			const nav = picker(panel);
			expect(nav.style.position).toBe("sticky");
			expect(nav.style.top).toBe("16px");
			// Its column and the plays' are siblings in one row, the picker's first.
			const own = nav.parentElement!;
			const plays = own.nextElementSibling as HTMLElement;
			expect(plays.querySelector("[id^=\"at-bat-\"]")).not.toBeNull();
			expect(own.contains(plays)).toBe(false);
			expect(own.style.borderRight).toContain("1px solid");
			for (const element of [nav, own, plays]) expect(["fixed", "absolute"]).not.toContain(element.style.position);
		});
	}

	it("S202 AC 2 mobile: the picker is a strip after the plays, sticky at bottom 0 in the page, scrolling sideways, clear of the home bar", async () =>
	{
		const panel = await playsPanel("mobile");
		const nav = picker(panel);
		expect(nav.style.position).toBe("sticky");
		expect(nav.style.bottom).toBe("0px");
		expect(nav.style.paddingBottom).toContain("env(safe-area-inset-bottom");
		// After the plays: the last at-bat comes before it in the page.
		const rows = panel.querySelectorAll("[id^=\"at-bat-\"]");
		expect(rows[rows.length - 1]!.compareDocumentPosition(nav) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		const items = within(nav).getAllByRole("button");
		expect(items[0]!.parentElement!.style.overflowX).toBe("auto");
		const chosen = within(nav).getByRole("button", {
			name: "9",
		});
		expect(chosen).toHaveAttribute("aria-current", "true");
		// The same selected attribute as the line score's chosen column (AC 1).
		expect(chosen).toHaveAttribute("data-selected", "true");
		for (let element: HTMLElement | null = nav; element && element !== panel; element = element.parentElement)
		{
			expect(["fixed", "absolute"]).not.toContain(element.style.position);
		}
	});

	it("S202 AC 2 mobile 11 innings: the strip lists 1–11 then Runs, its items scrolling sideways", () =>
	{
		wrap(<PlaysPanel game={extraInnings()} variant="mobile" />);
		const nav = screen.getByRole("navigation", {
			name: "Inning picker",
		});
		const items = within(nav).getAllByRole("button");
		expect(items.map((b) => b.textContent)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "Runs"]);
		expect(items[0]!.parentElement!.style.overflowX).toBe("auto");
		// The line score has a column for each extra inning too.
		expect(screen.getByRole("button", {
			name: "Inning 11",
		})).toBeInTheDocument();
	});

	it("S202 AC 2 mobile 11 innings: choosing the 11th brings it into view on the strip and in the line score's box, each by its own scrollLeft, never scrolling the page", () =>
	{
		const into = vi.spyOn(Element.prototype, "scrollIntoView");
		const scrolled = vi.spyOn(Element.prototype, "scrollLeft", "set");
		// Every box is 300px wide on screen; the line score's header cells sit 30px apart after the 56px
		// team column, and the strip's items 40px apart after its 16px inset.
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element)
		{
			const siblings = this.parentElement ? [...this.parentElement.children] : [];
			const header = this.tagName === "TH";
			const item = this.tagName === "BUTTON" && this.closest("nav") !== null;
			const left = header ? 56 + (siblings.indexOf(this) - 1) * 30 : item ? 16 + siblings.indexOf(this) * 40 : 0;
			return {
				left,
				right: header ? left + 30 : item ? left + 36 : 300,
				top: 0,
				bottom: 0,
				width: 0,
				height: 0,
			} as DOMRect;
		});
		wrap(<PlaysPanel game={extraInnings()} variant="mobile" />);
		const box = screen.getByRole("table", {
			name: "Linescore",
		}).parentElement!;
		const row = within(screen.getByRole("navigation", {
			name: "Inning picker",
		})).getByRole("button", {
			name: "11",
		}).parentElement!;
		// Where the default inning already scrolled each.
		const [boxBefore, rowBefore] = [box.scrollLeft, row.scrollLeft];
		scrolled.mockClear();
		fireEvent.click(screen.getByRole("button", {
			name: "Inning 11",
		}));
		// Column 11's header ends at 56 + 11 * 30 = 386px, 86px past the box's 300px edge; the strip's
		// 11 (its 11th child) ends at 16 + 10 * 40 + 36 = 452px, 152px past.
		expect(scrolled.mock.calls.map(([value]) => value)).toEqual(expect.arrayContaining([boxBefore + 86, rowBefore + 152]));
		expect(into).not.toHaveBeenCalled();
	});

	it("S202 AC 2 medium: the picker column never scrolls the page, on mount or on a new inning", () =>
	{
		const into = vi.spyOn(Element.prototype, "scrollIntoView");
		const scrollTo = vi.fn();
		const scrollBy = vi.fn();
		vi.stubGlobal("scrollTo", scrollTo);
		vi.stubGlobal("scrollBy", scrollBy);
		wrap(<PlaysPanel game={extraInnings()} variant="medium" />);
		fireEvent.click(within(screen.getByRole("navigation", {
			name: "Inning picker",
		})).getByRole("button", {
			name: "11",
		}));
		fireEvent.click(screen.getByRole("button", {
			name: "Inning 3",
		}));
		expect(into).not.toHaveBeenCalled();
		expect(scrollTo).not.toHaveBeenCalled();
		expect(scrollBy).not.toHaveBeenCalled();
	});

	it("S202 AC 2 mobile: the strip publishes its reach (--bt-bottom-bar) while mounted, and clears it when it goes", () =>
	{
		vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement)
		{
			const strip = this.getAttribute("data-testid") === "inning-strip";
			return {
				top: strip ? window.innerHeight - 52 : 0,
				bottom: strip ? window.innerHeight : 0,
				height: strip ? 52 : 0,
				left: 0,
				right: 0,
				width: 0,
			} as DOMRect;
		});
		wrap(<PlaysPanel game={game()} variant="mobile" />);
		expect(document.documentElement.style.getPropertyValue("--bt-bottom-bar")).toBe("52px");
		cleanup();
		expect(document.documentElement.style.getPropertyValue("--bt-bottom-bar")).toBe("");
	});

	it("S202 AC 1 column: an unplayed inning's column keeps its two half headers and says \"No plays yet.\"", () =>
	{
		wrap(<PlaysPanel game={extraInnings()} variant="mobile" />);
		fireEvent.click(screen.getByRole("button", {
			name: "Inning 11",
		}));
		expect(screen.getByText("Top 11th · CHC")).toBeInTheDocument();
		expect(screen.getByText("Bottom 11th · MIA")).toBeInTheDocument();
		expect(screen.getByText("No plays yet.")).toBeInTheDocument();
		expect(screen.queryByText("No scoring plays yet.")).toBeNull();
	});

	it("S202 AC 5 Hide Scores: every inning box and R·H·E read \"–\", and the columns still choose their innings", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...DEFAULT_SETTINGS,
			hideScores: true,
			version: 1,
		}))));
		await hydrateSettings("test-user");
		wrap(<PlaysPanel game={game()} variant="mobile" />);
		const panel = document.body;
		const { table } = column(panel, 1);
		for (const row of within(table).getAllByTestId("linescore-row"))
		{
			const boxes = within(row).getAllByTestId("inning-cell");
			expect(boxes.map((c) => c.textContent)).toEqual(Array(9).fill("–"));
			expect([...row.querySelectorAll("td")].slice(-3).map((td) => td.textContent)).toEqual(["–", "–", "–"]);
		}
		fireEvent.click(column(panel, 4).control);
		expect(screen.getByText("Top 4th · CHC")).toBeInTheDocument();
		expectMarked(panel, 4);
	});
});

/** S203 AC 5's constructed game: a wild pitch scores a run during Ian Happ's two-run single (top 3rd). */
const SCORED = withScoringAction(PLAYS);
const HAPP = SCORED.find((play) => play.about.atBatIndex === SCORING_ACTION_AT_BAT)!;
const WILD_PITCH = HAPP.actions![0]!;

/** Renders the room on `plays` at `path` (a `?play=` link, S97), mobile. */
function wrapAt(plays: AtBat[], path = "/game/823823/plays")
{
	return render(<MantineProvider><MemoryRouter initialEntries={[path]}><PlayerProvider><PlaysPanel game={game(plays)} variant="mobile" /></PlayerProvider></MemoryRouter></MantineProvider>);
}

/** Chooses `view` (an inning's number, or "Runs") in the inning picker. */
function choose(view: string): void
{
	fireEvent.click(within(screen.getByRole("navigation", {
		name: "Inning picker",
	})).getByRole("button", {
		name: view,
	}));
}

/** The action row's control: named for its event and whose at-bat it interrupted. */
function actionControl(): HTMLElement
{
	return screen.getByRole("button", {
		name: /Wild Pitch during Ian Happ's at-bat/,
	});
}

/** Opens a row by its control, as a tap does, its scroll over. */
function open(button: HTMLElement): void
{
	fireEvent.click(button);
	act(() =>
	{
		window.dispatchEvent(new Event("scrollend"));
	});
}

/** Hide Scores on for the signed-in reader, as S202 AC 5's test sets it. */
async function hideScores(): Promise<void>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
		...DEFAULT_SETTINGS,
		hideScores: true,
		version: 1,
	}))));
	await hydrateSettings("test-user");
}

/** Every Runs header in the document, in order: `Top 3 · Chicago Cubs`. */
function runsHeaders(): string[]
{
	return screen.getAllByText(/^(Top|Bottom) \d+ · [A-Z][a-z]+ [A-Z]/).map((el) => el.textContent!);
}

describe("S203: every play row leads with what happened; Runs grouped by half-inning (game-rooms A9)", () =>
{
	afterEach(() => resetSettings());

	it("S203 AC 2 Runs headers: one per half-inning that scored, the half in full and the batting team's full name, and no inning tag on a row", async () =>
	{
		const panel = await playsPanel();
		fireEvent.click(within(panel).getByRole("button", {
			name: "Runs",
		}));
		expect(runsHeaders()).toEqual([
			"Top 3 · Chicago Cubs", "Top 4 · Chicago Cubs", "Bottom 4 · Miami Marlins", "Top 5 · Chicago Cubs", "Bottom 5 · Miami Marlins", "Top 6 · Chicago Cubs",
			"Bottom 7 · Miami Marlins",
		]);
		const rows = panel.querySelectorAll("[id^=\"at-bat-\"] .mantine-Accordion-control");
		expect(rows).toHaveLength(9);
		for (const row of rows) expect(row.textContent).not.toMatch(/\b(Top|Bot|Bottom) \d+\b/);
	});

	it("S203 AC 3 inning view: a closed row leads with its result, MLB's description in full, the pitcher in full, its pitches and outs, and the score, unopened", () =>
	{
		wrapAt(PLAYS);
		choose("1");
		const first = PLAYS[0]!;
		const row = control(document.body, first);
		expect(row).toHaveAttribute("aria-expanded", "false");
		// "Walk", then "Pete Crow-Armstrong walks.", then on the right Ryan Gusto, 6 pitches · 0 outs, 0–0.
		expect(row.textContent).toBe(`${first.result.event}${first.result.description}${first.matchup.pitcher.fullName}6 pitches · 0 outs0–0`);
	});

	it("S203 AC 3 Runs: the first scoring row is the same, with the runs it scored before the score", () =>
	{
		wrapAt(PLAYS);
		choose("Runs");
		const conforto = PLAYS[15]!;
		const row = control(document.body, conforto);
		expect(row).toHaveAttribute("aria-expanded", "false");
		expect(row.textContent).toBe(`Home Run${conforto.result.description}Ryan Gusto5 pitches · 0 outs1 run · CHC 1–0`);
		// A row that scored two reads "2 runs"; the singular is "1 pitch" / "1 out".
		expect(control(document.body, PLAYS.find((play) => play.about.atBatIndex === 46)!)).toHaveTextContent("2 runs · CHC 5–4");
		expect(control(document.body, PLAYS.find((play) => play.about.atBatIndex === 36)!)).toHaveTextContent("1 pitch · 2 outs");
		expect(control(document.body, PLAYS.find((play) => play.about.atBatIndex === 35)!)).toHaveTextContent("3 pitches · 1 out");
	});

	it("S203 AC 3 no shortened name: no closed row, in any inning or in Runs, names the batter or pitcher by shortPlayerName outside MLB's description", () =>
	{
		wrapAt(PLAYS);
		const check = () =>
		{
			for (const row of document.querySelectorAll("[id^=\"at-bat-\"]"))
			{
				const play = PLAYS.find((p) => `at-bat-${p.about.atBatIndex}` === row.id)!;
				const own = row.querySelector(".mantine-Accordion-control")!.textContent!.replace(play.result.description, "");
				for (const name of [play.matchup.batter.fullName, play.matchup.pitcher.fullName]) expect(own).not.toContain(shortPlayerName(name));
				expect(own).toContain(play.matchup.pitcher.fullName);
			}
		};
		for (const view of ["1", "2", "3", "4", "5", "6", "7", "8", "9", "Runs"])
		{
			choose(view);
			check();
		}
	});

	it("S203 AC 4 inning view: the wild pitch is its own row before its at-bat's; opening it opens its at-bat's pitch view in that row alone", () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		wrapAt(SCORED);
		choose("3");
		const action = actionControl();
		const happ = control(document.body, HAPP);
		expect(action.compareDocumentPosition(happ) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		// Its event, its description, the at-bat's pitcher, the outs and the score with its run; no pitch count.
		expect(action.textContent).toBe(`Wild Pitch${WILD_PITCH.description}Ryan Gusto2 outs1 run · CHC 2–0`);
		// Happ's single now scores one run, not two.
		expect(happ).toHaveTextContent("1 run · CHC 3–0");
		open(action);
		expect(screen.getAllByTestId("catcher-view")).toHaveLength(1);
		const item = action.closest(".mantine-Accordion-item")!;
		expect(within(item as HTMLElement).getByTestId("catcher-view")).toBeInTheDocument();
		expect(within(item as HTMLElement).getByTestId("card-batter")).toHaveTextContent("Ian Happ");
		expect(within(item as HTMLElement).getAllByTestId("pitch-row")).toHaveLength(HAPP.pitches.length);
		expect(happ).toHaveAttribute("aria-expanded", "false");
	});

	it("S203 AC 4 Runs: the wild pitch is listed under Top 3 between Conforto's and Happ's rows; opening it leaves Happ's closed, one pitch view", () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		wrapAt(SCORED);
		choose("Runs");
		const header = screen.getByText("Top 3 · Chicago Cubs");
		const conforto = control(document.body, PLAYS[15]!);
		const action = actionControl();
		const happ = control(document.body, HAPP);
		const order = [header, conforto, action, happ, screen.getByText("Top 4 · Chicago Cubs")];
		for (let i = 1; i < order.length; i++) expect(order[i - 1]!.compareDocumentPosition(order[i]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		expect(action).toHaveTextContent("1 run · CHC 2–0");
		open(action);
		expect(screen.getAllByTestId("catcher-view")).toHaveLength(1);
		expect(within(action.closest(".mantine-Accordion-item") as HTMLElement).getByTestId("catcher-view")).toBeInTheDocument();
		expect(happ).toHaveAttribute("aria-expanded", "false");
		// And Happ's own row opens its own pitch view, closing the action's.
		open(happ);
		expect(screen.getAllByTestId("catcher-view")).toHaveLength(1);
		expect(within(item(HAPP)).getByTestId("catcher-view")).toBeInTheDocument();
	});

	it("S203 AC 6 inning view: a play still opens to its at-bat", () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		wrapAt(SCORED);
		choose("3");
		open(control(document.body, HAPP));
		expect(within(item(HAPP)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(within(item(HAPP)).getAllByTestId("pitch-row")).toHaveLength(HAPP.pitches.length);
		expect(actionControl()).toHaveAttribute("aria-expanded", "false");
	});

	it("S203 AC 6 play link: ?play= opens its inning view on the at-bat's own row, marked, never its action row", () =>
	{
		const playId = HAPP.pitches.at(-1)!.playId!;
		wrapAt(SCORED, `/game/823823/plays?play=${encodeURIComponent(playId)}`);
		expect(screen.getByText("Top 3rd · CHC")).toBeInTheDocument();
		expect(within(item(HAPP)).getByTestId("catcher-view")).toBeInTheDocument();
		expect(item(HAPP)).toHaveAttribute("data-marked", "true");
		expect(screen.getAllByTestId("catcher-view")).toHaveLength(1);
		expect(actionControl()).toHaveAttribute("aria-expanded", "false");
		expect(actionControl().closest("[data-marked]")).toBeNull();
	});

	it("S203 AC 6 Runs: a scoring play opens under its half-inning header", () =>
	{
		vi.stubGlobal("scrollBy", vi.fn());
		wrapAt(PLAYS);
		choose("Runs");
		const conine = PLAYS.find((play) => play.about.atBatIndex === 46)!;
		open(control(document.body, conine));
		const opened = item(conine);
		expect(within(opened).getByTestId("catcher-view")).toBeInTheDocument();
		const header = screen.getByText("Bottom 5 · Miami Marlins");
		expect(header.compareDocumentPosition(opened) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		expect(opened.compareDocumentPosition(screen.getByText("Top 6 · Chicago Cubs")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
	});

	for (const view of ["inning view", "Runs"] as const)
	{
		it(`S203 AC 7 ${view}: with Hide Scores on, every row, the action row included, shows one "–" for its runs and score; the descriptions stay`, async () =>
		{
			await hideScores();
			wrapAt(SCORED);
			choose(view === "Runs" ? "Runs" : "3");
			const details = screen.getAllByTestId("play-row-details");
			expect(details.length).toBeGreaterThan(2);
			for (const box of details)
			{
				expect(within(box).getAllByTestId("hidden-score")).toHaveLength(1);
				expect(box.textContent).not.toMatch(/\d–|–\d|\bruns?\b/);
			}
			expect(screen.getByText(WILD_PITCH.description)).toBeInTheDocument();
			expect(screen.getByText(HAPP.result.description)).toBeInTheDocument();
			expect(within(actionControl()).getByTestId("hidden-score")).toBeInTheDocument();
			// Nor does a row's accessible name or description carry a score: the action row's and every at-bat row's.
			for (const row of document.querySelectorAll<HTMLElement>(".mantine-Accordion-control"))
			{
				expect(row).not.toHaveAccessibleName(/\d–\d|\bruns?\b/);
				expect(row).not.toHaveAccessibleDescription(/\d–\d/);
			}
			expect(actionControl()).toHaveAccessibleName("Top 3 · Wild Pitch during Ian Happ's at-bat");
		});
	}

	it("S203 AC 3 descriptions are announced: each row's control keeps its name and is described by MLB's description, at-bat and action rows alike", () =>
	{
		wrapAt(SCORED);
		choose("3");
		expect(control(document.body, HAPP)).toHaveAccessibleName(`Top 3 · Ian Happ — ${HAPP.result.event}`);
		expect(control(document.body, HAPP)).toHaveAccessibleDescription(HAPP.result.description);
		expect(actionControl()).toHaveAccessibleDescription(WILD_PITCH.description);
	});

	it("S203 AC 8: with the 5th chosen there is no 5th inning heading, only its halves; Runs keeps its heading", () =>
	{
		wrapAt(PLAYS);
		choose("5");
		expect(screen.getByText("Top 5th · CHC")).toBeInTheDocument();
		expect(screen.getByText("Bottom 5th · MIA")).toBeInTheDocument();
		expect(screen.queryByText(/5th inning/i)).toBeNull();
		choose("Runs");
		expect(screen.getByText("Scoring plays")).toBeInTheDocument();
	});
});

describe("an at-bat still in progress (S203)", () =>
{
	/** The game's last at-bat as if MLB hadn't sent its result yet, with `pitcher` and `batter` as its players' names. */
	function inProgress(pitcher?: string, batter?: string): AtBat
	{
		const last = PLAYS.at(-1)!;
		return {
			...last,
			about: {
				...last.about,
				isComplete: false,
			},
			result: {
				...last.result,
				event: "",
				description: "",
			},
			matchup: {
				...last.matchup,
				batter: {
					...last.matchup.batter,
					fullName: batter ?? last.matchup.batter.fullName,
				},
				pitcher: {
					...last.matchup.pitcher,
					fullName: pitcher ?? last.matchup.pitcher.fullName,
				},
			},
		};
	}

	it("with no result yet, its row reads \"<batter> batting against <pitcher>\" (owner, 2026-11-30), named the same after its half, with no description", () =>
	{
		const live = inProgress();
		const title = `${live.matchup.batter.fullName} batting against ${live.matchup.pitcher.fullName}`;
		expect(title).toBe("Otto Lopez batting against Ryan Zeferjahn");
		wrapAt([...PLAYS.slice(0, -1), live]);
		const row = screen.getByRole("button", {
			name: `Bot 9 · ${title}`,
		});
		expect(within(row).getByText(title)).toBeInTheDocument();
		expect(row).toHaveTextContent(`${live.pitches.length} pitches`);
		// No empty description line is drawn, and none describes the control.
		expect([...row.querySelectorAll("p")].filter((line) => line.textContent === "")).toHaveLength(0);
		expect(row).not.toHaveAttribute("aria-describedby");
	});

	it("with no pitcher named either, its row reads the batter's name alone", () =>
	{
		const live = inProgress("");
		wrapAt([...PLAYS.slice(0, -1), live]);
		const row = screen.getByRole("button", {
			name: `Bot 9 · ${live.matchup.batter.fullName}`,
		});
		expect(row.textContent).toMatch(new RegExp(`^${live.matchup.batter.fullName}\\d`));
	});

	it("with no batter named, its row reads \"Batting against <pitcher>\", with no leading space in the title or its name", () =>
	{
		const live = inProgress(undefined, "");
		wrapAt([...PLAYS.slice(0, -1), live]);
		const row = screen.getByRole("button", {
			name: "Bot 9 · Batting against Ryan Zeferjahn",
		});
		expect(row.getAttribute("aria-label") ?? row.textContent).not.toMatch(/ {2}/);
		// The title's own element, matched whole, so a leading space would fail it.
		expect(within(row).getByText("Batting against Ryan Zeferjahn").textContent).toBe("Batting against Ryan Zeferjahn");
	});

	it("with neither player named, its row is named by its half alone, with no dangling separator", () =>
	{
		wrapAt([...PLAYS.slice(0, -1), inProgress("", "")]);
		expect(screen.getByRole("button", {
			name: "Bot 9",
		})).toBeInTheDocument();
	});
});

describe("S204: an opened at-bat's pitch view (game-rooms A9)", () =>
{
	it("S204 AC 1 opening an at-bat replays its pitches and ends with none chosen: no row expanded, no dot chosen, Animate pitch off, the side-and-top view drawing every pitch's flight", () =>
	{
		vi.useFakeTimers();
		let now = 0;
		// One frame every 16 ms of timer time, each a tenth of a second of the replay.
		vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) => setTimeout(() =>
		{
			now += 100;
			tick(now);
		}, 16));
		vi.stubGlobal("cancelAnimationFrame", (id: number) => clearTimeout(id));
		vi.spyOn(performance, "now").mockImplementation(() => now);
		vi.stubGlobal("scrollBy", vi.fn());
		const plays = PLAYS.slice(0, 3);
		const atBat = plays.find((play) => play.pitches.filter((p) => p.pitchData).length >= 2)!;
		const located = atBat.pitches.filter((p) => p.pitchData);
		const { container } = wrap(<PlaysPanel game={game(plays)} variant="mobile" />);
		// The reader taps the row; already at the top, it opens; its panel's open transition ends, which sets the
		// at-bat's autoplay token, and the replay runs to its end.
		fireEvent.click(control(container, atBat));
		const opened = item(atBat);
		act(() =>
		{
			for (const panel of opened.querySelectorAll(".mantine-Accordion-panel"))
			{
				const event = new Event("transitionend", {
					bubbles: true,
				});
				Object.defineProperty(event, "propertyName", {
					value: "height",
				});
				panel.dispatchEvent(event);
			}
		});
		act(() =>
		{
			vi.advanceTimersByTime(16);
		});
		expect(within(opened).getByTestId("zone-ball")).toBeInTheDocument();
		for (let step = 0; step < 60; step++)
		{
			act(() =>
			{
				vi.advanceTimersByTime(16);
			});
		}
		expect(within(opened).queryAllByTestId("zone-ball")).toHaveLength(0);
		expect(within(opened).getByTestId("at-bat-viewer")).toHaveAttribute("data-replayed", "true");
		const rows = within(opened).getAllByTestId("pitch-row");
		expect(rows.map((row) => row.querySelector("button")!.getAttribute("aria-expanded"))).toEqual(atBat.pitches.map(() => "false"));
		expect(rows.map((row) => row.dataset.dimmed)).toEqual(atBat.pitches.map(() => "false"));
		const dots = within(opened).getAllByRole("button", {
			name: /^Pitch \d+$/,
		});
		expect(dots).toHaveLength(located.length);
		expect(dots.map((dot) => dot.getAttribute("aria-pressed"))).toEqual(located.map(() => "false"));
		expect(dots.map((dot) => dot.style.opacity)).toEqual(located.map(() => "1"));
		expect(within(opened).getByRole("button", {
			name: "Animate pitch",
		})).toBeDisabled();
		fireEvent.click(within(opened).getByRole("button", {
			name: "Show side and top views",
		}));
		const charts = within(opened).getAllByRole("img", {
			name: /view \(pitcher → catcher/,
		});
		expect(charts.map((chart) => chart.querySelectorAll("[data-testid=flight]").length)).toEqual([located.length, located.length]);
	});

	it("S204 AC 2 list: choosing a pitch expands its row and dims every other row; choosing it again clears it; choosing another moves it", () =>
	{
		const atBat = PLAYS.find((play) => play.pitches.filter((p) => p.pitchData).length >= 3)!;
		wrap(<AtBatViewer plays={PLAYS} atBat={atBat} variant="mobile" />);
		const rows = () => screen.getAllByTestId("pitch-row");
		const state = () => rows().map((row) => `${row.dataset.expanded}/${row.dataset.dimmed}`);
		const animate = () => screen.getByRole("button", {
			name: "Animate pitch",
		});
		const tap = (index: number) => fireEvent.click(within(rows()[index]!).getByRole("button"));
		const others = (index: number) => rows().map((_, i) => (i === index ? "true/false" : "false/true"));
		tap(1);
		expect(state()).toEqual(others(1));
		expect(rows()[1]!.querySelector("button")).toHaveAttribute("aria-expanded", "true");
		expect(animate()).toBeEnabled();
		tap(1);
		expect(state()).toEqual(rows().map(() => "false/false"));
		expect(animate()).toBeDisabled();
		tap(1);
		tap(2);
		expect(state()).toEqual(others(2));
		expect(animate()).toBeEnabled();
	});
});
