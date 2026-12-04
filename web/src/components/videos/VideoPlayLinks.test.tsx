/**
 * S97 on 823823: a video's play link on its card and in the player (game-shell A5), no play
 * icon on any thumbnail, and the Plays room opened on the play with a `Video:` line above every
 * at-bat that has a clip (game-rooms A6). Rendered through the game page and its routes.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AtBat } from "@bt/domain/plays";
import type { AccountSettings } from "@bt/domain/settings";
import { highlightTitle } from "@bt/domain/highlights";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	cleanup, fireEvent, render, screen, waitFor, within,
} from "@testing-library/react";
import {
	MemoryRouter, Route, Routes, useLocation,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { GamePayload } from "../../api/game.js";
import { createQueryClient } from "../../api/queryClient.js";
import { GamePage } from "../../pages/GamePage.js";
import { hydrateSettings, resetSettings } from "../../settings/store.js";
import { jsonResponse } from "../../test/jsonResponse.js";
import { PlayerDialog } from "./PlayerDialog.js";
import { playInningLink } from "./playLink.js";
import { PlayerProvider } from "./PlayerProvider.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");
const read = (file: string) => JSON.parse(readFileSync(join(FIXTURES, file), "utf8"));
const PLAYS: AtBat[] = read("plays-823823.json");
const GAME: GamePayload = {
	...read("game-823823.json"),
	plays: PLAYS,
	fetchedAt: "2026-09-05T23:00:00.000Z",
	windowMode: "cache",
	version: 1,
	lastChangedAt: "2026-09-05T23:00:00.000Z",
} as GamePayload;

/** The at-bat a pitch id is in, found independently of the code under test. */
const atBatOf = (playId: string) => PLAYS.find((a) => a.pitches.some((p) => p.playId === playId))!;
const linked = GAME.highlights.filter((h) => h.playId && atBatOf(h.playId));
const CONINE = GAME.highlights.find((h) => h.title === "Griffin Conine's two-run home run (15)")!;
const conineAtBat = atBatOf(CONINE.playId!);
/** A top-of-the-6th clip on 823823 (Michael Busch's RBI single). */
const BUSCH = GAME.highlights.find((h) => h.title === "Michael Busch's RBI single")!;
// S145 (game-shell A6): the inning pill's words, the half-inning as a number and an arrow.
const conineLabel = `${conineAtBat.about.halfInning === "top" ? "Top" : "Bot"} ${conineAtBat.about.inning} →`;

function Where()
{
	const location = useLocation();
	return <div data-testid="where">{location.pathname + location.search}</div>;
}

async function hideScores(on: boolean, more: Partial<AccountSettings> = {}): Promise<void>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
		...DEFAULT_SETTINGS,
		hideScores: on,
		...more,
		version: 1,
	}))));
	await hydrateSettings("test-user");
}

/** Renders the game page at `path` and resolves once `ready` (a test id, or the Plays room's inning picker) shows. */
async function open(path: string, ready: string, game: GamePayload = GAME): Promise<void>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(game))));
	render(
		<MantineProvider>
			<QueryClientProvider client={createQueryClient()}>
				<MemoryRouter initialEntries={[path]}><PlayerProvider>
					<Routes>
						<Route path="/game/:gamePk/:tab" element={<><GamePage variant="mobile" /><Where /></>} />
					</Routes>
				</PlayerProvider></MemoryRouter>
			</QueryClientProvider>
		</MantineProvider>,
	);
	if (ready === "inning-picker") await screen.findByRole("navigation", {
		name: "Inning picker",
	});
	else await screen.findAllByTestId(ready);
}

afterEach(async () =>
{
	cleanup();
	vi.unstubAllGlobals();
	// A failed test's `getBoundingClientRect` spy mustn't leak into the next.
	vi.restoreAllMocks();
	await resetSettings();
});

describe("video play links (S97)", () =>
{
	it("S97 AC 1: every video with a play gets its inning pill on its meta line, in grid and list; the rest get none", async () =>
	{
		await open("/game/823823/videos", "video-card");
		expect(linked).toHaveLength(20);
		for (const mode of ["Grid", "List"])
		{
			if (mode === "List") fireEvent.click(screen.getByRole("radio", {
				name: "List",
			}));
			const links = screen.getAllByTestId("play-link");
			expect(links).toHaveLength(20);
			const conine = screen.getByRole("link", {
				name: `Play ${CONINE.title}`,
			});
			// S145: the pill on the meta line, the card button's next sibling, not inside it.
			expect(conine.contains(links[0]!)).toBe(false);
			expect(conine.nextElementSibling?.textContent).toBe(conineLabel);
			const recap = GAME.highlights.find((h) => !h.playId)!;
			expect(screen.getAllByRole("link", {
				name: `Play ${recap.title}`,
			})[0]!.nextElementSibling?.getAttribute("data-testid")).not.toBe("play-link");
		}
	});

	it("S97 AC 1: choosing the link opens the play without opening the player", async () =>
	{
		await open("/game/823823/videos", "video-card");
		fireEvent.click(screen.getByRole("link", {
			name: `Play ${CONINE.title}`,
		}).nextElementSibling!);
		await waitFor(() => expect(screen.getByTestId("where").textContent).toBe(`/game/823823/plays?play=${encodeURIComponent(CONINE.playId!)}`));
		expect(screen.queryByRole("dialog")).toBeNull();
	});

	it("S97 AC 2: the floating player shows the play link top left; choosing it closes the player and opens the play", async () =>
	{
		await open("/game/823823/videos", "video-card");
		fireEvent.click(screen.getByRole("link", {
			name: `Play ${CONINE.title}`,
		}));
		const dialog = await screen.findByRole("dialog");
		const link = await within(dialog).findByTestId("player-play-link");
		expect(link.textContent).toBe(conineLabel);
		expect(within(dialog).queryByTestId("player-game-link")).toBeNull();
		fireEvent.click(link);
		await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		expect(screen.getByTestId("where").textContent).toBe(`/game/823823/plays?play=${encodeURIComponent(CONINE.playId!)}`);
	});

	it.each([false, true])("S97 AC 3: no thumbnail has a play icon and each keeps its duration, grid and list (Hide Scores %s)", async (hidden) =>
	{
		if (hidden) await hideScores(true);
		await open("/game/823823/videos", "video-card");
		for (const mode of ["Grid", "List"])
		{
			if (mode === "List") fireEvent.click(screen.getByRole("radio", {
				name: "List",
			}));
			const cards = screen.getAllByTestId("video-card");
			expect(cards.length).toBe(GAME.highlights.length);
			for (const card of cards) expect(card.querySelector(".tabler-icon-player-play, .tabler-icon")).toBeNull();
			expect(screen.getAllByTestId("video-duration").length).toBe(GAME.highlights.filter((h) => h.duration).length);
		}
	});

	it("S97 AC 4: ?play= chooses the play's inning, opens and marks its at-bat, and scrolls it into view", async () =>
	{
		const scrolled = vi.fn();
		Element.prototype.scrollIntoView = scrolled;
		await open(`/game/823823/plays?play=${encodeURIComponent(CONINE.playId!)}`, "inning-picker");
		const nav = screen.getByRole("navigation", {
			name: "Inning picker",
		});
		expect(within(nav).getByRole("button", {
			name: String(conineAtBat.about.inning),
		})).toHaveAttribute("aria-current", "true");
		const item = document.getElementById(`at-bat-${conineAtBat.about.atBatIndex}`)!;
		expect(item).toHaveAttribute("data-marked", "true");
		expect(item.getAttribute("style") ?? "").toMatch(/border-left: 3px solid/);
		// Its own accordion control (the first button in it) is the expanded one.
		expect(within(item).getAllByRole("button")[0]).toHaveAttribute("aria-expanded", "true");
		expect(document.querySelectorAll("[data-marked]")).toHaveLength(1);
		await waitFor(() => expect(scrolled).toHaveBeenCalled());
		expect(scrolled.mock.contexts[0]).toBe(item);
	});

	it("S97 AC 4: an unknown play opens the room as usual", async () =>
	{
		await open("/game/823823/plays?play=not-a-pitch", "inning-picker");
		const nav = screen.getByRole("navigation", {
			name: "Inning picker",
		});
		expect(within(nav).getByRole("button", {
			name: "9",
		})).toHaveAttribute("aria-current", "true");
		expect(document.querySelectorAll("[data-marked]")).toHaveLength(0);
	});

	it("S97 AC 5, as B422 changed it: a play button named for the clip on every at-bat with a clip, one per at-bat, with or without ?play=", async () =>
	{
		const byAtBat = new Map<number, string>();
		for (const h of linked)
		{
			const index = atBatOf(h.playId!).about.atBatIndex;
			if (!byAtBat.has(index)) byAtBat.set(index, h.title);
		}
		await open("/game/823823/plays", "inning-picker");
		const nav = screen.getByRole("navigation", {
			name: "Inning picker",
		});
		let total = 0;
		for (const inning of new Set(PLAYS.map((a) => a.about.inning)))
		{
			fireEvent.click(within(nav).getByRole("button", {
				name: String(inning),
			}));
			const buttons = screen.queryAllByTestId("play-video");
			// In game order, as the room lists its at-bats.
			const want = [...byAtBat].filter(([index]) => PLAYS.find((a) => a.about.atBatIndex === index)!.about.inning === inning).sort(([a], [b]) => a - b);
			expect(buttons.map((b) => b.getAttribute("aria-label")), `inning ${inning}`).toEqual(want.map(([, title]) => title));
			for (const [index] of want)
			{
				// The button sits in its own at-bat's row.
				expect(buttons.find((b) => b.closest(`[id="at-bat-${index}"]`))).toBeTruthy();
			}
			total += buttons.length;
		}
		expect(screen.queryByText(/^Video:/)).toBeNull();
		expect(total).toBe(byAtBat.size);
		expect(total).toBeGreaterThan(0);
		expect(total).toBeLessThanOrEqual(20);
	});
});

describe("a play's video plays from its row in Plays (#422)", () =>
{
	it("B422: the play button on a play's row, outside its toggle, opens the clip in the player without expanding the play (#422)", async () =>
	{
		await open("/game/823823/plays", "inning-picker");
		fireEvent.click(within(screen.getByRole("navigation", {
			name: "Inning picker",
		})).getByRole("button", {
			name: String(conineAtBat.about.inning),
		}));
		const item = document.getElementById(`at-bat-${conineAtBat.about.atBatIndex}`)!;
		const toggle = within(item).getAllByRole("button")[0]!;
		// A link to the room with the clip open (#424).
		const play = within(item).getByRole("link", {
			name: CONINE.title,
		});
		// In the row, not inside the accordion's own button (a button can't hold another).
		expect(toggle.contains(play)).toBe(false);
		expect(toggle).toHaveAttribute("aria-expanded", "false");
		// The tooltip says the clip's title, since the title often says why there's a video.
		fireEvent.mouseEnter(play);
		expect((await screen.findByRole("tooltip")).textContent).toBe(CONINE.title);
		fireEvent.click(play);
		const dialog = await screen.findByRole("dialog");
		expect(within(dialog).getAllByText(CONINE.title).length).toBeGreaterThan(0);
		expect(toggle).toHaveAttribute("aria-expanded", "false");
	});

	/** Opens Plays on Conine's inning and returns his row's play button. */
	async function conineButton(name: string, game: GamePayload = GAME): Promise<HTMLElement>
	{
		await open("/game/823823/plays", "inning-picker", game);
		fireEvent.click(within(screen.getByRole("navigation", {
			name: "Inning picker",
		})).getByRole("button", {
			name: String(conineAtBat.about.inning),
		}));
		return within(document.getElementById(`at-bat-${conineAtBat.about.atBatIndex}`)!).getByRole("link", {
			name,
		});
	}

	it("B422: in Stage mode a clip chosen far down the list brings the stage at the top of Plays into view (#422)", async () =>
	{
		await hideScores(false, {
			videoPlayer: "stage",
		});
		const scrolled = vi.fn();
		Element.prototype.scrollIntoView = scrolled;
		// The stage sits above the viewport, as it does once a long inning is scrolled down.
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element)
		{
			return DOMRect.fromRect({
				y: this.getAttribute("aria-label") === "Video player" ? -900 : 0,
				height: 200,
			});
		});
		fireEvent.click(await conineButton(CONINE.title));
		const stage = await screen.findByRole("region", {
			name: "Video player",
		});
		await waitFor(() => expect(scrolled.mock.contexts).toContain(stage));
	});

	it("B422: in Stage mode choosing the same clip again, after scrolling away, brings the stage into view again (#422)", async () =>
	{
		await hideScores(false, {
			videoPlayer: "stage",
		});
		const scrolled = vi.fn();
		Element.prototype.scrollIntoView = scrolled;
		vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element)
		{
			return DOMRect.fromRect({
				y: this.getAttribute("aria-label") === "Video player" ? -900 : 0,
				height: 200,
			});
		});
		const play = await conineButton(CONINE.title);
		fireEvent.click(play);
		const stage = await screen.findByRole("region", {
			name: "Video player",
		});
		await waitFor(() => expect(scrolled.mock.contexts).toContain(stage));
		// The reader scrolls back down (the stage is still off-screen) and presses the same button.
		scrolled.mockClear();
		fireEvent.click(play);
		await waitFor(() => expect(scrolled.mock.contexts).toContain(stage));
	});

	it("B422: in Stage mode a stage already in view isn't scrolled to (#422)", async () =>
	{
		await hideScores(false, {
			videoPlayer: "stage",
		});
		const scrolled = vi.fn();
		Element.prototype.scrollIntoView = scrolled;
		fireEvent.click(await conineButton(CONINE.title));
		const stage = await screen.findByRole("region", {
			name: "Video player",
		});
		expect(scrolled.mock.contexts).not.toContain(stage);
	});

	it("B422: with Hide Scores on, the button's name and tooltip use the masked title (#422)", async () =>
	{
		// The game's recap, given Conine's play and listed first, is that at-bat's clip.
		const recap = GAME.highlights.find((h) => h.tags?.includes("game-recap"))!;
		const masked = highlightTitle(recap, true);
		expect(masked).not.toBe(recap.title);
		await hideScores(true);
		const play = await conineButton(masked, {
			...GAME,
			highlights: [{
				...recap,
				playId: CONINE.playId,
			}, ...GAME.highlights.filter((h) => h !== recap)],
		});
		fireEvent.mouseEnter(play);
		expect((await screen.findByRole("tooltip")).textContent).toBe(masked);
		expect(screen.queryByText(recap.title)).toBeNull();
	});
});

describe("the inning pill in the player and on the game page's cards (S145)", () =>
{
	it("S145 AC 1: on the game page a top-of-the-6th clip's card and player pill are named 'Top 6: open play, top of 6th inning' and read Top 6 →", async () =>
	{
		expect(atBatOf(BUSCH.playId!).about).toMatchObject({
			halfInning: "top",
			inning: 6,
		});
		await open("/game/823823/videos", "video-card");
		const card = screen.getByRole("link", {
			name: `Play ${BUSCH.title}`,
		});
		const pill = within(card.parentElement!).getByRole("link", {
			name: "Top 6: open play, top of 6th inning",
		});
		expect(pill.textContent).toBe("Top 6 →");
		fireEvent.click(card);
		const dialog = await screen.findByRole("dialog");
		expect((await within(dialog).findByRole("link", {
			name: "Top 6: open play, top of 6th inning",
		})).textContent).toBe("Top 6 →");
	});

	it("S145 AC 1: the player's pill for a bottom-of-the-3rd play reads Bot 3 → and is named 'Bot 3: open play, bottom of 3rd inning'", async () =>
	{
		render(
			<MantineProvider>
				<MemoryRouter><PlayerProvider>
					<PlayerDialog video={BUSCH} onClose={() => undefined} fromGamePk={823823} playLink={playInningLink({
						gamePk: 823823,
						playId: "p",
						halfInning: "bottom",
						inning: 3,
					})}
					/>
				</PlayerProvider></MemoryRouter>
			</MantineProvider>,
		);
		// The dialog opens a frame after it mounts, so its transition runs (#423).
		const pill = within(await screen.findByRole("dialog")).getByRole("link", {
			name: "Bot 3: open play, bottom of 3rd inning",
		});
		expect(pill.textContent).toBe("Bot 3 →");
		expect(pill.getAttribute("href")).toBe("/game/823823/plays?play=p");
	});

	it("S145 AC 4: the floating player shows the pill in place of the play link; choosing it closes the player and opens the play", async () =>
	{
		await open("/game/823823/videos", "video-card");
		fireEvent.click(screen.getByRole("link", {
			name: `Play ${CONINE.title}`,
		}));
		const dialog = await screen.findByRole("dialog");
		// Conine's home run came in the bottom of the 5th.
		expect(conineAtBat.about).toMatchObject({
			halfInning: "bottom",
			inning: 5,
		});
		const pill = await within(dialog).findByRole("link", {
			name: "Bot 5: open play, bottom of 5th inning",
		});
		expect(pill.textContent).toBe("Bot 5 →");
		expect(pill.className).toMatch(/\bbt-play-pill\b/);
		expect(pill.getAttribute("href")).toBe(`/game/823823/plays?play=${encodeURIComponent(CONINE.playId!)}`);
		expect(within(dialog).queryByText(/Play ·/)).toBeNull();
		fireEvent.click(pill);
		await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		expect(screen.getByTestId("where").textContent).toBe(`/game/823823/plays?play=${encodeURIComponent(CONINE.playId!)}`);
	});
});
