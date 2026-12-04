import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	act, cleanup, render, screen, waitFor, within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
	MemoryRouter, Route, Routes,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { GamePayload } from "../api/game.js";
import { gameKey } from "../api/game.js";
import type { ScheduleDayPayload } from "../api/schedule.js";
import { writeScheduleDay } from "../api/schedule.js";
import type { LayoutVariant } from "../layout/variant.js";
import { createQueryClient } from "../api/queryClient.js";
import { jsonResponse } from "../test/jsonResponse.js";
import { GamePage } from "./GamePage.js";
import type { OpensFirst } from "@bt/domain/settings";
import { hydrateSettings, resetSettings } from "../settings/store.js";
import { resetVersionNotice } from "../api/versionNotice.js";
import { findLoadedTopBar } from "../test/gameTopBar.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../fixtures");

/** A committed fixture snapshot, shaped as the API serves it. */
function fixture(gamePk: number): GamePayload
{
	const snapshot = JSON.parse(readFileSync(join(FIXTURES, `game-${gamePk}.json`), "utf8")) as Omit<GamePayload, "fetchedAt" | "windowMode">;
	return {
		...snapshot,
		fetchedAt: "2024-07-04T18:00:00.000Z",
		windowMode: "cache",
	} as GamePayload;
}

function renderGame(path: string, variant: LayoutVariant = "mobile", client = createQueryClient())
{
	return render(
		<MantineProvider>
			<QueryClientProvider client={client}>
				<MemoryRouter initialEntries={[path]}>
					<Routes>
						<Route path="/game/:gamePk" element={<GamePage variant={variant} />} />
						<Route path="/game/:gamePk/:tab" element={<GamePage variant={variant} />} />
					</Routes>
				</MemoryRouter>
			</QueryClientProvider>
		</MantineProvider>,
	);
}

function serve(game: GamePayload)
{
	const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(game)));
	vi.stubGlobal("fetch", fetchMock);
	return fetchMock;
}

async function tabNames(): Promise<string[]>
{
	await findLoadedTopBar();
	// The first tablist is the room tabs; a room (Plays) may hold tabs of its own.
	const rooms = screen.getAllByRole("tablist")[0]!;
	return within(rooms).getAllByRole("tab").map((t) => t.textContent ?? "");
}

afterEach(() =>
{
	cleanup();
	vi.unstubAllGlobals();
	resetSettings();
	resetVersionNotice();
});

/** Hydrates the settings store as a signed-in account whose Opens First is `room`. */
async function opensFirst(room: OpensFirst): Promise<void>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
		favoriteTeamIds: [],
		opensFirst: room,
		version: 1,
	}))));
	await hydrateSettings("test-user");
}

describe("GamePage Opens First (S6)", () =>
{
	it("Opens First: a live game opens on the chosen room when its phase offers it", async () =>
	{
		await opensFirst("live");
		serve(fixture(745001));
		renderGame("/game/745001");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Live",
		})).toHaveAttribute("aria-selected", "true");
	});

	it("Opens First: a final game has no Live, so it falls back to resolveRoom's default (Videos)", async () =>
	{
		await opensFirst("live");
		serve(fixture(744834));
		renderGame("/game/744834");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Videos",
		})).toHaveAttribute("aria-selected", "true");
	});

	it("Opens First: Box opens Box on a final game, and a room in the URL still wins", async () =>
	{
		await opensFirst("box");
		serve(fixture(744834));
		const { unmount } = renderGame("/game/744834");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Box",
		})).toHaveAttribute("aria-selected", "true");
		unmount();

		renderGame("/game/744834/plays");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Plays",
		})).toHaveAttribute("aria-selected", "true");
	});

	it("Opens First: signed out (house defaults), games open on Videos", async () =>
	{
		serve(fixture(745001));
		renderGame("/game/745001");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Videos",
		})).toHaveAttribute("aria-selected", "true");
	});
});

describe("GamePage top bar (S40)", () =>
{
	it("shows back to that day's scoreboard, the matchup, and the date", async () =>
	{
		serve(fixture(744834));
		renderGame("/game/744834");

		const bar = within(await findLoadedTopBar());
		expect(bar.getByRole("link", {
			name: "Back to scoreboard",
		})).toHaveAttribute("href", "/games/2024-07-04");
		expect(bar.getByText("NYM @ WSH")).toBeInTheDocument();
		expect(bar.getByText("Jul 4, 2024")).toBeInTheDocument();
	});

	it("B528: the room tabs share the top bar's row with the back button and date (#528)", async () =>
	{
		// Owner, 2026-11-24: "Game pages have the tabs as one row, and the date/back button as a row above that. I'd prefer that to be all one row."
		// Design waived by the owner, 2026-11-25 ("Build it without a design").
		serve(fixture(744834));
		renderGame("/game/744834", "desktop");

		const bar = await findLoadedTopBar();
		const rooms = screen.getAllByRole("tablist")[0]!;
		expect(bar.contains(rooms)).toBe(true);
	});

	it("B528 phone: the tabs stay in the bar, on a full-width line of their own after the matchup (#528)", async () =>
	{
		serve(fixture(744834));
		renderGame("/game/744834", "mobile");

		const bar = await findLoadedTopBar();
		const rooms = screen.getAllByRole("tablist")[0]!;
		expect(bar.contains(rooms)).toBe(true);
		const line = bar.lastElementChild as HTMLElement;
		expect(line.contains(rooms)).toBe(true);
		expect(line.style.flexBasis).toBe("100%");
		// Every room is still reachable from the bar.
		expect(within(rooms).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Videos", "Plays", "Box"]);
	});

	it("never shows the score, the venue, or the status", async () =>
	{
		serve(fixture(744834));
		renderGame("/game/744834");

		const barEl = await findLoadedTopBar();
		const text = barEl.textContent ?? "";
		expect(text).not.toMatch(/0\s*[–-]\s*1/);
		expect(text).not.toContain("0 – 1");
		expect(text).not.toContain("0-1");
		expect(text).not.toContain("Nationals Park");
		expect(text).not.toContain("Final");
		// Nowhere on the page either — the header module is gone, not moved.
		expect(screen.queryByText(/0\s*[–-]\s*1/)).toBeNull();
		expect(screen.queryByText(/Nationals Park/)).toBeNull();
	});
});

describe("GamePage phase-aware tabs (S40)", () =>
{
	it("final 744834 (no recap yet): Videos, Plays, Box — no Live, no Recap (S10)", async () =>
	{
		serve(fixture(744834));
		renderGame("/game/744834");

		expect(await tabNames()).toEqual(["Videos", "Plays", "Box"]);
		expect(screen.queryByRole("tab", {
			name: "Live",
		})).toBeNull();
		expect(within(screen.getByTestId("game-topbar")).queryByText("LIVE")).toBeNull();
	});

	it("in-progress 745001: Videos, Live, Plays, Box — no Recap — and the LIVE indicator", async () =>
	{
		serve(fixture(745001));
		renderGame("/game/745001");

		expect(await tabNames()).toEqual(["Videos", "Live", "Plays", "Box"]);
		expect(screen.queryByRole("tab", {
			name: "Recap",
		})).toBeNull();
		expect(within(screen.getByTestId("game-topbar")).getByText("LIVE")).toBeInTheDocument();
	});

	it("pre-game copy: exactly Videos, Plays, Box and no live indicator", async () =>
	{
		const base = fixture(744834);
		serve({
			...base,
			status: {
				...base.status,
				abstractGameState: "Preview",
				codedGameState: "S",
				detailedState: "Scheduled",
			},
		});
		renderGame("/game/744834");

		expect(await tabNames()).toEqual(["Videos", "Plays", "Box"]);
		expect(screen.queryByText("LIVE")).toBeNull();
	});

	it("a room the phase hides falls back to Videos", async () =>
	{
		serve(fixture(744834));
		renderGame("/game/744834/live");

		await findLoadedTopBar();
		expect(screen.getByRole("tab", {
			name: "Videos",
		})).toHaveAttribute("aria-selected", "true");
		expect(screen.queryByText(/Live feed projection/)).toBeNull();
		expect(screen.queryByText(/outs$/)).toBeNull();
	});
});

describe("GamePage room states (S40)", () =>
{
	it("shows a loader while the game request is pending", () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		renderGame("/game/744834");

		expect(screen.getByLabelText("Loading")).toBeInTheDocument();
	});

	/*
	 * B584 (#584; owner, 2026-11-25: "A game detail is the weirdest one, because the entire navigation chrome goes
	 * away"): the top bar and the room tabs render from what is already known before the game answers, and only the
	 * room is a skeleton (Carbon's loading pattern: non-data content shows in the first batch, skeletons stand in for
	 * the data-based parts). Nothing in the bar or the tabs changes when the game lands.
	 */
	it("before the game answers, nothing cached: the top bar with Back and the room tabs every game has, over a skeleton of the room (#584)", () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		renderGame("/game/744834");
		const bar = screen.getByTestId("game-topbar");
		expect(within(bar).getByRole("link", {
			name: "Back to scoreboard",
		})).toBeInTheDocument();
		expect(within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Videos", "Plays", "Box"]);
		expect(screen.getByLabelText("Loading")).toHaveAttribute("data-skeleton", "videos");
	});

	it("before the game answers, its day cached: the bar shows the scoreboard's matchup and date, and neither it nor the tabs change when the game lands (#584)", async () =>
	{
		const client = createQueryClient();
		writeScheduleDay(client, JSON.parse(readFileSync(join(FIXTURES, "schedule-2024-07-04.json"), "utf8")) as ScheduleDayPayload);
		// One answer for the game, made before the page asks, so it can be given whenever the request goes out.
		let answer: (response: Response) => void = () => undefined;
		const gameAnswer = new Promise<Response>((resolve) =>
		{
			answer = resolve;
		});
		vi.stubGlobal("fetch", vi.fn((request: Request) => new URL(request.url).pathname.startsWith("/api/v1/games/") ? gameAnswer : new Promise<Response>(() => undefined)));
		renderGame("/game/744834/box", "desktop", client);
		const bar = () => screen.getByTestId("game-topbar");
		const tabs = () => within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").map((t) => `${t.textContent}:${t.getAttribute("aria-selected")}`);
		expect(bar()).toHaveTextContent("NYM @ WSH");
		const before = {
			bar: bar().textContent,
			tabs: tabs(),
		};
		expect(screen.getByLabelText("Loading")).toHaveAttribute("data-skeleton", "table");
		await act(async () => answer(jsonResponse(fixture(744834))));
		await waitFor(() => expect(screen.queryByLabelText("Loading")).toBeNull());
		expect(bar().textContent).toBe(before.bar);
		expect(tabs()).toEqual(before.tabs);
	});

	it("before the game answers, the room's skeleton matches the room: play rows for Plays (#584)", () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		renderGame("/game/744834/plays");
		expect(screen.getByLabelText("Loading")).toHaveAttribute("data-skeleton", "rows");
	});

	it("before the game answers, a room named in the URL stays chosen, its tab added, and stays chosen once the game lands (#584)", async () =>
	{
		let answer: (response: Response) => void = () => undefined;
		const gameAnswer = new Promise<Response>((resolve) =>
		{
			answer = resolve;
		});
		vi.stubGlobal("fetch", vi.fn((request: Request) => new URL(request.url).pathname.startsWith("/api/v1/games/") ? gameAnswer : new Promise<Response>(() => undefined)));
		renderGame("/game/745001/live");
		const selected = () => within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").filter((t) => t.getAttribute("aria-selected") === "true").map((t) => t.textContent);
		expect(selected()).toEqual(["Live"]);
		await act(async () => answer(jsonResponse(fixture(745001))));
		await findLoadedTopBar();
		expect(selected()).toEqual(["Live"]);
	});

	it("before the game answers, a URL segment that names no room adds no tab (#584)", () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		renderGame("/game/744834/foo");
		expect(within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Videos", "Plays", "Box"]);
	});

	it("before the game answers, with no room in the URL and Opens First a room the phase may not offer, no tab is chosen yet (#584)", async () =>
	{
		await opensFirst("live");
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		renderGame("/game/745001");
		expect(within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").filter((t) => t.getAttribute("aria-selected") === "true")).toHaveLength(0);
		expect(screen.getByLabelText("Loading")).toHaveAttribute("data-skeleton", "rows");
	});

	it("loading: the top bar's skeletons are hidden from screen readers; a failed game with nothing cached draws no placeholder there (#584)", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
		const { unmount } = renderGame("/game/744834");
		const bones = screen.getByTestId("game-topbar").querySelectorAll(".mantine-Skeleton-root");
		expect(bones.length).toBeGreaterThan(0);
		for (const bone of bones) expect(bone).toHaveAttribute("aria-hidden", "true");
		unmount();
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({}, 503))));
		renderGame("/game/744834");
		await screen.findByRole("alert");
		expect(screen.getByTestId("game-topbar").querySelectorAll(".mantine-Skeleton-root")).toHaveLength(0);
	});

	it("a game that fails to load keeps the top bar with Back and the room tabs over the error, as loading does (#584)", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({}, 503))));
		renderGame("/game/744834/box");
		const alert = await screen.findByRole("alert");
		expect(within(alert).getByText("Couldn't load this room")).toBeInTheDocument();
		expect(within(screen.getByTestId("game-topbar")).getByRole("link", {
			name: "Back to scoreboard",
		})).toBeInTheDocument();
		expect(within(screen.getAllByRole("tablist")[0]!).getAllByRole("tab").map((t) => `${t.textContent}:${t.getAttribute("aria-selected")}`)).toEqual(["Videos:false", "Plays:false", "Box:true"]);
	});

	it("shows the error with Retry, and Retry asks again", async () =>
	{
		const fetchMock = vi.fn(() => Promise.resolve(jsonResponse({}, 503)));
		vi.stubGlobal("fetch", fetchMock);
		renderGame("/game/744834");

		const alert = within(await screen.findByRole("alert"));
		expect(alert.getByText("Couldn't load this room")).toBeInTheDocument();
		expect(fetchMock).toHaveBeenCalledTimes(1);

		await userEvent.click(alert.getByRole("button", {
			name: "Retry",
		}));
		expect(fetchMock).toHaveBeenCalledTimes(2);
	});

	it("readable: a failed refetch (a retired version's 426) keeps the room on screen, not the error (S28's one rule)", async () =>
	{
		const fetchMock = serve(fixture(744834));
		const client = createQueryClient();
		renderGame("/game/744834/box", "mobile", client);
		await tabNames();
		const before = screen.getAllByRole("tablist")[0]!.textContent;
		fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({
			error: "version_unsupported",
		}, 426)));
		await act(() => client.refetchQueries({
			queryKey: gameKey(744834),
		}));
		expect(client.getQueryState(gameKey(744834))?.status).toBe("error");
		// The query tells the page on its next tick; let that render land before looking.
		await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
		expect(screen.getAllByRole("tablist")[0]!.textContent).toBe(before);
		expect(screen.getByTestId("game-topbar")).toBeInTheDocument();
		expect(screen.queryByRole("alert")).toBeNull();
	});
});

describe("GamePage room tabs (S60, S56 game-rooms A2)", () =>
{
	it("span the full width at medium on Live", async () =>
	{
		serve(fixture(745001));
		const { container } = renderGame("/game/745001/live", "medium");
		await tabNames();
		expect(screen.getByRole("tab", {
			name: "Live",
		})).toHaveAttribute("aria-selected", "true");
		expect(container.querySelector("[data-variant]")).toHaveAttribute("data-variant", "medium");
		// Owner, 2026-11-12: "the tabs should be centered, and equal width to each other", each with a max width.
		const list = screen.getAllByRole("tablist")[0]!;
		expect(list.getAttribute("style")).toMatch(/--tabs-justify:\s*center/);
		expect(list).toHaveAttribute("data-grow");
		for (const tab of within(list).getAllByRole("tab"))
		{
			expect(tab.style.flex).toBe("1 1 0px");
			expect(tab.style.maxWidth).toBe("160px");
		}
	});

	it("S148 AC 1 game, no socket: a game out of its window opens no socket and draws no footer of its own (the shell does, S142): no 'Fetched … ago', no 'baseball.theater', no Live marker", async () =>
	{
		serve(fixture(744834));
		const { container } = renderGame("/game/744834");
		await tabNames();
		expect(screen.queryByRole("contentinfo")).toBeNull();
		expect(screen.queryByTestId("footer-live-strip")).toBeNull();
		expect(container).not.toHaveTextContent(/Fetched|baseball\.theater/);
	});
});
