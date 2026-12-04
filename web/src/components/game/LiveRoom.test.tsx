/**
 * The Live pitch theater (S64) on `fixtures/game-823823-live.json`, the mid-game moment
 * S63 folded from MLB's recording: top 3rd, two out, bases loaded, Bregman batting
 * against Gusto with five pitches thrown. Rendered through the game page, so every
 * assertion is made inside the Live tab panel.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	act, cleanup, fireEvent, render, screen, waitFor, within,
} from "@testing-library/react";
import {
	MemoryRouter, Route, Routes,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { GamePlayMetrics } from "@bt/domain/types";
import { inningLabel } from "@bt/domain/inning";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import type { GamePayload } from "../../api/game.js";
import { writeGame } from "../../api/game.js";
import { createQueryClient } from "../../api/queryClient.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { GamePage } from "../../pages/GamePage.js";
import { hydrateSettings, resetSettings } from "../../settings/store.js";
import { jsonResponse } from "../../test/jsonResponse.js";
import { createRenderCounter } from "../../test/renderCount.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");

/** S93's play metrics for the at-bats the live moment has played: the win-probability chart's line (S268's tests). */
function withMetrics(game: GamePayload): GamePayload
{
	const metrics: GamePlayMetrics = JSON.parse(readFileSync(join(FIXTURES, "game-823823.json"), "utf8")).playMetrics;
	return {
		...game,
		playMetrics: {
			atBats: metrics.atBats.filter((m) => m.atBatIndex < game.plays.length),
		},
	};
}

function fixture(): GamePayload
{
	return {
		...JSON.parse(readFileSync(join(FIXTURES, "game-823823-live.json"), "utf8")),
		fetchedAt: "2026-09-05T20:57:20.000Z",
		windowMode: "active",
		version: 1,
		lastChangedAt: "2026-09-05T20:57:20.000Z",
	} as GamePayload;
}

/** Renders `/game/823823/live` at a pairing and returns the Live tab panel. */
async function livePanel(variant: LayoutVariant = "mobile", client = createQueryClient(), game = fixture()): Promise<HTMLElement>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(game))));
	render(
		<MantineProvider>
			<QueryClientProvider client={client}>
				<MemoryRouter initialEntries={["/game/823823/live"]}>
					<Routes>
						<Route path="/game/:gamePk/:tab" element={<GamePage variant={variant} />} />
					</Routes>
				</MemoryRouter>
			</QueryClientProvider>
		</MantineProvider>,
	);
	await screen.findByTestId("matchup-cards");
	return screen.getByRole("tabpanel");
}

/** The pitch-sequence rows, top to bottom. */
function rows(panel: HTMLElement): HTMLElement[]
{
	return within(panel).getAllByTestId("pitch-row");
}

/** A sixth pitch to Bregman arrives live, as a cache update of the game (version 2). */
async function throwPitch(client: ReturnType<typeof createQueryClient>): Promise<void>
{
	const game = fixture();
	const last = game.plays.at(-1)!;
	const thrown = last.pitches.at(-1)!;
	await act(async () =>
	{
		writeGame(client, {
			...game,
			version: 2,
			plays: [...game.plays.slice(0, -1), {
				...last,
				pitches: [...last.pitches, {
					...thrown,
					pitchNumber: thrown.pitchNumber + 1,
					playId: "new-pitch",
				}],
			}],
		});
	});
}

/**
 * Each replay's first frame lands ten seconds in, so an arrival's replay ends at once and its dot is drawn.
 * After `hold()` frames wait instead, until `release()` runs them, so a test can see the ball in the air:
 * it is there only until the first frame, and a frame on a timer could run before the test looks under load
 * (#941, #892).
 */
function fastReplays()
{
	let holding = false;
	let ids = 0;
	const held = new Map<number, FrameRequestCallback>();
	const timers = new Map<number, ReturnType<typeof setTimeout>>();
	vi.stubGlobal("requestAnimationFrame", (tick: FrameRequestCallback) =>
	{
		const id = ++ids;
		if (holding) held.set(id, tick);
		else timers.set(id, setTimeout(() =>
		{
			timers.delete(id);
			tick(performance.now() + 10_000);
		}, 0));
		return id;
	});
	vi.stubGlobal("cancelAnimationFrame", (id: number) =>
	{
		held.delete(id);
		clearTimeout(timers.get(id));
		timers.delete(id);
	});
	return {
		hold()
		{
			holding = true;
		},
		/** Stops holding and runs every held frame, ten seconds in. */
		async release()
		{
			holding = false;
			const ticks = [...held.values()];
			held.clear();
			await act(async () =>
			{
				for (const tick of ticks) tick(performance.now() + 10_000);
			});
		},
	};
}

afterEach(() =>
{
	cleanup();
	vi.unstubAllGlobals();
});

describe("the Live pitch theater (S64)", () =>
{
	it("diamond: bases loaded marks first, second and third, and names them", async () =>
	{
		const panel = await livePanel();
		const diamond = within(panel).getByRole("img", {
			name: "Runners on second, third, first",
		});
		for (const base of ["first", "second", "third"]) expect(within(diamond as unknown as HTMLElement).getByTestId(`base-${base}`)).toHaveAttribute("data-occupied", "true");
	});

	it("diamond: a base with no runner is empty", async () =>
	{
		const game = fixture();
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...game,
			live: {
				...game.live!,
				runners: {
					first: 608324,
					second: null,
					third: null,
				},
			},
		}))));
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		const diamond = await screen.findByTestId("base-diamond");
		expect(diamond).toHaveAccessibleName("Runners on first");
		expect(within(diamond as unknown as HTMLElement).getByTestId("base-second")).toHaveAttribute("data-occupied", "false");
	});

	it("cards: Gusto's hand and pitches through this at-bat, Bregman's hand and line before it ends", async () =>
	{
		const panel = await livePanel();
		expect(within(panel).getByTestId("card-pitcher")).toHaveTextContent("Ryan Gusto");
		expect(within(panel).getByTestId("card-pitcher")).toHaveTextContent("RHP · 55 P (35 S / 20 B)");
		expect(within(panel).getByTestId("card-batter")).toHaveTextContent("Alex Bregman");
		expect(within(panel).getByTestId("card-batter")).toHaveTextContent("RHB · 0-1");
	});

	it("S267 AC 5: the Live room turns the cards' headshots on, each the player's photo named by its alt text", async () =>
	{
		for (const variant of ["mobile", "medium"] as const)
		{
			const panel = await livePanel(variant);
			const pitcher = within(panel).getByTestId("card-pitcher");
			const batter = within(panel).getByTestId("card-batter");
			expect(within(pitcher).getByRole("img", {
				name: "Ryan Gusto",
			})).toHaveAttribute("src", expect.stringContaining("/people/687473/headshot/"));
			expect(within(batter).getByRole("img", {
				name: "Alex Bregman",
			})).toHaveAttribute("src", expect.stringContaining("/people/608324/headshot/"));
			cleanup();
		}
	});

	it("sequence: newest first, the newest expanded with spin, break, release, zone and result; the rest collapsed", async () =>
	{
		const panel = await livePanel();
		const list = rows(panel);
		expect(list).toHaveLength(5);
		expect(list.map((row) => row.textContent)).toEqual([
			expect.stringMatching(/^5 · Four-Seam Fastball/),
			expect.stringMatching(/^4 · Four-Seam Fastball/),
			expect.stringMatching(/^3 · Sweeper/),
			expect.stringMatching(/^2 · Cutter/),
			expect.stringMatching(/^1 · Four-Seam Fastball/),
		]);
		expect(list.map((row) => row.dataset.expanded)).toEqual(["true", "false", "false", "false", "false"]);
		const detail = within(list[0]!).getByTestId("pitch-detail");
		for (const text of ["2,329 RPM", "6.4 in (H) · 15.6 in (V)", "6.4 ft", "Outside, Up-Left", "Hit By Pitch"]) expect(detail).toHaveTextContent(text);
		expect(list[0]).toHaveTextContent("96.0 MPH");
	});

	// S64's grid test and its "status sits beside the zone" (the `live-top` row that held the cards, zone, status
	// and chart), rewritten for game-rooms A9 (S204, then S268): the detail is label and value rows at every pairing,
	// and the status card heads the split pitch view's right column.
	it("sequence: at medium and desktop the detail is label and value rows, not a grid, and the status heads the split pitch view's right column (variant)", async () =>
	{
		for (const variant of ["medium", "desktop"] as const)
		{
			const panel = await livePanel(variant);
			const detail = within(panel).getByTestId("pitch-detail");
			expect(detail).toHaveTextContent(/^Spin rate.*Break.*Release point.*Zone.*Result detail/);
			const view = within(panel).getByTestId("pitch-view");
			expect(view).toHaveAttribute("data-layout", "split");
			expect(within(panel).queryByTestId("live-top")).toBeNull();
			expect(within(view).getByTestId("pitch-view-right").firstElementChild).toBe(within(panel).getByTestId("live-status"));
			expect(within(view).getByTestId("live-zone")).toBeInTheDocument();
			cleanup();
		}
	});

	it("select: a row or a zone dot selects that pitch; Up and Down move the selection", async () =>
	{
		const panel = await livePanel();
		fireEvent.click(within(rows(panel)[3]!).getByRole("button"));
		expect(rows(panel)[3]).toHaveAttribute("data-expanded", "true");
		expect(rows(panel)[0]).toHaveAttribute("data-expanded", "false");

		fireEvent.click(within(panel).getByRole("button", {
			name: "Pitch 3",
		}));
		expect(rows(panel)[2]).toHaveAttribute("data-expanded", "true");

		const third = within(rows(panel)[2]!).getByRole("button");
		fireEvent.keyDown(third, {
			key: "ArrowDown",
		});
		expect(rows(panel)[3]).toHaveAttribute("data-expanded", "true");
		expect(document.activeElement).toBe(within(rows(panel)[3]!).getByRole("button"));
		fireEvent.keyDown(document.activeElement!, {
			key: "ArrowUp",
		});
		expect(rows(panel)[2]).toHaveAttribute("data-expanded", "true");
	});

	it("zone: the catcher's view alone, a dot per pitch, the batter on their side; one link shows the side and top charts together (A9, S204)", async () =>
	{
		const panel = await livePanel();
		const scene = within(panel).getByTestId("catcher-view");
		expect(within(scene).getAllByRole("button")).toHaveLength(5);
		expect(within(scene).getByRole("img", {
			name: "Right-handed batter",
		})).toBeInTheDocument();
		expect(within(panel).queryByText(/Side view \(/)).toBeNull();
		expect(within(panel).queryByText(/Top-down/)).toBeNull();

		fireEvent.click(within(panel).getByRole("button", {
			name: "Show side and top views",
		}));
		expect(within(panel).getByText(/Side view \(/)).toBeInTheDocument();
		expect(within(panel).getByText(/Top-down/)).toBeInTheDocument();
		fireEvent.click(within(panel).getByRole("button", {
			name: "Hide side and top views",
		}));
		expect(within(panel).queryByText(/Side view \(/)).toBeNull();
		expect(within(panel).queryByText(/Top-down/)).toBeNull();
	});

	it("live: a new pitch arriving jumps to it and replays it in the zone; the pitch there on opening doesn't (#892)", async () =>
	{
		// Frames held from the start, so a replay on opening would keep its ball in the air, and the arrival's stays
		// there until the test has looked (#892: with real frames it lands within its flight, under a second, and a
		// busy machine could take longer than that to look).
		const frames = fastReplays();
		frames.hold();
		const client = createQueryClient();
		const panel = await livePanel("mobile", client);
		expect(within(panel).queryByTestId("zone-ball")).toBeNull();
		// The previous arrival, open, gives way to the new pitch (#522).
		await throwPitch(client);
		await waitFor(() => expect(rows(panel)[0]).toHaveTextContent(/^6 · /));
		expect(rows(panel).map((row) => row.dataset.expanded)).toEqual(["true", "false", "false", "false", "false", "false"]);
		// A busy machine: time passes between the arrival and the look, longer than the pitch's flight (#892).
		await act(() => new Promise((resolve) => setTimeout(resolve, 1_000)));
		// It replays in the zone: its ball is in the air, then lands.
		expect(within(panel).getByTestId("zone-ball")).toBeInTheDocument();
		await frames.release();
		await waitFor(() => expect(within(panel).queryByTestId("zone-ball")).toBeNull());
	});

	it("an open pitch closes when its header is tapped, leaving none open (#522)", async () =>
	{
		const panel = await livePanel();
		expect(rows(panel)[0]).toHaveAttribute("data-expanded", "true");
		const header = within(rows(panel)[0]!).getByRole("button");
		expect(header).toHaveAttribute("aria-expanded", "true");
		fireEvent.click(header);
		expect(rows(panel).map((row) => row.dataset.expanded)).toEqual(["false", "false", "false", "false", "false"]);
		expect(within(panel).queryByTestId("pitch-detail")).toBeNull();
		// Tapped again, it opens again.
		fireEvent.click(within(rows(panel)[0]!).getByRole("button"));
		expect(rows(panel)[0]).toHaveAttribute("data-expanded", "true");
	});


	it("no win probability renders", async () =>
	{
		const panel = await livePanel("desktop");
		expect(panel).not.toHaveTextContent(/win probability/i);
	});

	it("an at-bat with no pitch yet selects none; a finished at-bat shows its result; no plays shows the status alone", async () =>
	{
		const game = fixture();
		const last = game.plays.at(-1)!;
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...game,
			plays: [...game.plays.slice(0, -1), {
				...last,
				pitches: [],
			}],
		}))));
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		await screen.findByTestId("matchup-cards");
		expect(screen.queryAllByTestId("pitch-row")).toHaveLength(0);
		expect(within(within(screen.getByRole("tabpanel")).getByTestId("catcher-view")).queryAllByRole("button")).toHaveLength(0);
		fireEvent.click(within(screen.getByRole("tabpanel")).getByRole("button", {
			name: "Show side and top views",
		}));
		expect(within(screen.getByRole("tabpanel")).getByText("Select a pitch to see trajectory.")).toBeInTheDocument();
		cleanup();

		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...game,
			plays: game.plays.slice(0, -1),
		}))));
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		expect(await screen.findByTestId("matchup-line")).toHaveTextContent(/^Gusto vs Busch.*Result: /);
		cleanup();

		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...game,
			plays: [],
		}))));
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		expect(await screen.findByTestId("live-status")).toBeInTheDocument();
		expect(screen.queryByTestId("matchup-cards")).toBeNull();
	});

	it("render count: one cache update of the game commits the Live panel twice (baseline)", async () =>
	{
		const client = createQueryClient();
		const counter = createRenderCounter("live");
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(fixture()))));
		render(
			<MantineProvider>
				<QueryClientProvider client={client}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<counter.Counted>
							<Routes>
								<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
							</Routes>
						</counter.Counted>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		await screen.findByTestId("matchup-cards");
		counter.reset();
		const game = fixture();
		await act(async () =>
		{
			writeGame(client, {
				...game,
				version: 2,
			});
		});
		// Baseline (S64, ADR-026), measured 2026-10-29: one cache update commits the
		// Live panel twice. A regression that multiplies it shows here. The cache
		// notifies its readers on the next tick.
		await waitFor(() => expect(counter.count()).toBeGreaterThan(0));
		await act(async () => new Promise((resolve) => setTimeout(resolve, 50)));
		expect(counter.count()).toBe(2);
	});
});

/**
 * S268: at medium and desktop the Live room passes its win-probability chart and status card into the pitch view's
 * two slots (game-rooms A9, ## Rules, **The Live room**): the chart first in the left column, above the cards, and
 * the status card first in the right, above the pitch list. jsdom does no layout, so the one height and the
 * columns' widths are measured by `e2e/flows/live-cards.spec.ts`; this reads where each card sits and that
 * neither card sets a size of its own.
 */
describe("S268: Live's cards in the pitch view (game-rooms A9)", () =>
{
	it("S268 AC 1 Live: at medium and desktop the chart heads the left column and the status card the right; mobile keeps its status row and no chart", async () =>
	{
		for (const variant of ["medium", "desktop"] as const)
		{
			const panel = await livePanel(variant, createQueryClient(), withMetrics(fixture()));
			const left = within(panel).getByTestId("pitch-view-left");
			const right = within(panel).getByTestId("pitch-view-right");
			const chart = within(panel).getByTestId("win-probability");
			const status = within(panel).getByTestId("live-status");
			expect(chart.parentElement).toBe(left);
			expect(left.firstElementChild).toBe(chart);
			expect(chart.compareDocumentPosition(within(left).getByTestId("matchup-cards")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
			expect(status.parentElement).toBe(right);
			expect(right.firstElementChild).toBe(status);
			expect(status.compareDocumentPosition(within(right).getByRole("list", {
				name: "Pitch sequence",
			})) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
			cleanup();
		}
		const mobile = await livePanel("mobile", createQueryClient(), withMetrics(fixture()));
		expect(within(mobile).queryByTestId("win-probability")).toBeNull();
		expect(within(mobile).getByTestId("pitch-view").contains(within(mobile).getByTestId("live-status"))).toBe(false);
	});

	it("S268 AC 2: the status card sets no height or width of its own, nor does the chart card: the row and the column size them", async () =>
	{
		for (const variant of ["medium", "desktop"] as const)
		{
			const panel = await livePanel(variant, createQueryClient(), withMetrics(fixture()));
			for (const card of [within(panel).getByTestId("live-status"), within(panel).getByTestId("win-probability")])
			{
				for (const property of ["height", "min-height", "max-height", "width"]) expect(card.style.getPropertyValue(property), `${card.dataset.testid}'s ${property}`).toBe("");
				expect(card.getAttribute("style") ?? "").not.toMatch(/(^|[;\s])(height|width)\s*:/);
			}
			cleanup();
		}
	});

	it("S268 AC 4: with no play metrics there is no chart: the left column starts with the pitcher and batter cards, and the status card still heads the right", async () =>
	{
		for (const variant of ["medium", "desktop"] as const)
		{
			const panel = await livePanel(variant);
			expect(within(panel).queryByTestId("win-probability")).toBeNull();
			const left = within(panel).getByTestId("pitch-view-left");
			const first = left.firstElementChild as HTMLElement;
			expect(first.firstElementChild).toBe(within(left).getByTestId("matchup-cards"));
			expect(within(panel).getByTestId("pitch-view-right").firstElementChild).toBe(within(panel).getByTestId("live-status"));
			cleanup();
		}
	});
});

/**
 * game-rooms A5 (S109): the inning, count and outs show in one place. The status row and
 * card read the inning alone, beside the score, base diamond and B / S / O pips, and the
 * mobile matchup line has no `Count: … · … Out` text (owner, 2026-10-31).
 */
describe("one status row (S109):", () =>
{
	/** Renders `/game/823823/live` at a pairing with `game` served, and returns the Live tab panel. */
	async function panelFor(variant: LayoutVariant, game: GamePayload): Promise<HTMLElement>
	{
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(game))));
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant={variant} />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		await screen.findByTestId("live-status");
		return screen.getByRole("tabpanel");
	}

	/** The status reads the score, the diamond, three pip groups and the inning alone, last. */
	function expectOneRow(panel: HTMLElement, variant: LayoutVariant): void
	{
		const status = within(panel).getByTestId("live-status");
		expect(status).toHaveAttribute("data-variant", variant);
		expect(status).toHaveTextContent("CHC 1 · MIA 0");
		expect(within(status).getByTestId("base-diamond")).toBeInTheDocument();
		expect(within(status).getAllByRole("img", {
			name: /^(Balls|Strikes|Outs):/,
		})).toHaveLength(3);
		const inning = inningLabel(fixture().linescore);
		expect(inning).toBe("Top 3rd");
		expect(status.textContent).toMatch(new RegExp(`${inning}$`));
		expect(status).not.toHaveTextContent(/\bOuts?\b/);
		expect(panel).not.toHaveTextContent(/Count:/);
	}

	afterEach(() => resetSettings());

	for (const variant of ["mobile", "medium", "desktop"] as const)
	{
		it(`${variant}: the status reads the inning alone beside the score, diamond and pips`, async () =>
		{
			expectOneRow(await panelFor(variant, fixture()), variant);
		});
	}

	it("matchup line: the matchup title with no count or outs; a finished at-bat keeps its result line", async () =>
	{
		const game = fixture();
		const line = within(await panelFor("mobile", game)).getByTestId("matchup-line");
		expect(line).toHaveTextContent(/^Gusto vs Bregman$/);
		expect(line).not.toHaveTextContent(/Count:|\bOuts?\b/);
		cleanup();

		const finished = within(await panelFor("mobile", {
			...game,
			plays: game.plays.slice(0, -1),
		})).getByTestId("matchup-line");
		expect(finished).toHaveTextContent(/^Gusto vs Busch\s*Result: /);
		expect(finished).not.toHaveTextContent(/Count:|\bOuts?\b/);
	});

	it("hidden: with Hide Scores on, the status still reads the inning alone and the matchup line has no count or outs", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
			...DEFAULT_SETTINGS,
			hideScores: true,
			version: 1,
		}))));
		await hydrateSettings("test-user");
		for (const variant of ["mobile", "medium"] as const)
		{
			const panel = await panelFor(variant, fixture());
			const status = within(panel).getByTestId("live-status");
			expect(status.textContent).toMatch(/Top 3rd$/);
			expect(status).not.toHaveTextContent(/\bOuts?\b/);
			expect(panel).not.toHaveTextContent(/Count:/);
			cleanup();
		}
	});
});

/**
 * S204 AC 7: which pitch Live keeps open (game-rooms A9, ## Rules, **The Live room**), from the owner's answers
 * of 2026-11-29: the newest open by default and an arrival opening; an older pitch the reader opened kept, the
 * arrival joining dimmed; every pitch closed kept closed, arrivals opening nothing, across new batters too (A9-Q11,
 * A9-Q14); reopening the newest or leaving the room (unmount and mount) back to the default. The live fixture's
 * at-bat has five pitches; each step serves a newer version of the game through the query cache, as the live
 * socket does.
 */
describe("S204: Live keeps its newest pitch open (game-rooms A9)", () =>
{
	/** The live moment with `extra` more pitches to the current batter, or, with `newBatter`, a new at-bat after his of 1 + `extra` pitches. */
	function moment(version: number, extra: number, newBatter = false): GamePayload
	{
		const game = fixture();
		const last = game.plays.at(-1)!;
		const thrown = last.pitches.at(-1)!;
		const pitches = (index: number, from: number, count: number) => Array.from({
			length: count,
		}, (_, i) => ({
			...thrown,
			pitchNumber: from + i,
			playId: `s204-${index}-${from + i}`,
		}));
		const current = {
			...last,
			pitches: [...last.pitches, ...(newBatter ? [] : pitches(last.about.atBatIndex, last.pitches.length + 1, extra))],
		};
		const next = {
			...last,
			about: {
				...last.about,
				atBatIndex: last.about.atBatIndex + 1,
			},
			pitches: pitches(last.about.atBatIndex + 1, 1, 1 + extra),
		};
		return {
			...game,
			version,
			plays: [...game.plays.slice(0, -1), current, ...(newBatter ? [next] : [])],
		};
	}

	/** Renders the Live room at mobile on `client`, its fetch serving `game`, and returns the tab panel. */
	async function mount(client: ReturnType<typeof createQueryClient>, game: GamePayload): Promise<HTMLElement>
	{
		vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse(game))));
		render(
			<MantineProvider>
				<QueryClientProvider client={client}>
					<MemoryRouter initialEntries={["/game/823823/live"]}>
						<Routes>
							<Route path="/game/:gamePk/:tab" element={<GamePage variant="mobile" />} />
						</Routes>
					</MemoryRouter>
				</QueryClientProvider>
			</MantineProvider>,
		);
		await screen.findByTestId("matchup-cards");
		return screen.getByRole("tabpanel");
	}

	/** A room on the live moment, with `serve` to push a newer game and `remount` to leave the room and come back. */
	async function room()
	{
		const frames = fastReplays();
		const client = createQueryClient();
		let version = 1;
		let current = moment(version, 0);
		let panel = await mount(client, current);
		return {
			panel: () => panel,
			frames,
			async serve(extra: number, newBatter = false)
			{
				version += 1;
				current = moment(version, extra, newBatter);
				const newest = current.plays.at(-1)!.pitches.at(-1)!.pitchNumber;
				await act(async () =>
				{
					writeGame(client, current);
				});
				await waitFor(() => expect(rows(panel)[0]).toHaveTextContent(new RegExp(`^${newest} · `)));
			},
			async remount()
			{
				cleanup();
				panel = await mount(client, current);
			},
		};
	}

	/** Each row, newest first, as its pitch number, then `open`, `dimmed` or `plain`. */
	function list(panel: HTMLElement): string[]
	{
		return rows(panel).map((row) =>
		{
			const n = row.textContent!.split(" ·")[0];
			return `${n} ${row.dataset.expanded === "true" ? "open" : row.dataset.dimmed === "true" ? "dimmed" : "plain"}`;
		});
	}

	/**
	 * Every row in the list, newest first, with `open` (or none) open and the rest dimmed, or plain with none open;
	 * and the zone's chosen dot the same pitch, once a replaying arrival has landed (its dot is drawn when it lands).
	 */
	async function expectOpen(panel: HTMLElement, open: number | null): Promise<void>
	{
		expect(list(panel)).toEqual(rows(panel).map((row) =>
		{
			const n = Number(row.textContent!.split(" ·")[0]);
			return `${n} ${open === null ? "plain" : n === open ? "open" : "dimmed"}`;
		}));
		await waitFor(() =>
		{
			const pressed = within(within(panel).getByTestId("catcher-view")).queryAllByRole("button", {
				pressed: true,
			});
			expect(pressed.map((dot) => dot.getAttribute("aria-label"))).toEqual(open === null ? [] : [`Pitch ${open}`]);
		});
	}

	/** Taps the row of pitch `n`. */
	function tap(panel: HTMLElement, n: number): void
	{
		const row = rows(panel).find((r) => r.textContent!.startsWith(`${n} · `))!;
		fireEvent.click(within(row).getByRole("button"));
	}

	it("S204 AC 7 Default, then an arrival: the new pitch opens, the rest dimmed, and it replays in the zone", async () =>
	{
		const live = await room();
		await expectOpen(live.panel(), 5);
		live.frames.hold();
		await live.serve(1);
		// A busy machine: time passes between the arrival and the look (#941, where a full run's load let the
		// replay land, and its ball go, before the look). Held frames keep the ball in the air however long it is.
		await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
		// It replays in the zone: its ball is in the air.
		expect(within(live.panel()).getByTestId("zone-ball")).toBeInTheDocument();
		await live.frames.release();
		await expectOpen(live.panel(), 6);
	});

	it("S204 AC 7 Older, then an arrival: it joins dimmed, and the zone and the reader's choice stay on theirs", async () =>
	{
		const live = await room();
		tap(live.panel(), 3);
		await expectOpen(live.panel(), 3);
		const replays = vi.spyOn(window, "requestAnimationFrame");
		await live.serve(1);
		await expectOpen(live.panel(), 3);
		// Nothing replayed: the zone stays on theirs.
		expect(replays).not.toHaveBeenCalled();
	});

	it("S204 AC 7 Older, then reopening the newest: back to Default, so the next arrival opens", async () =>
	{
		const live = await room();
		tap(live.panel(), 3);
		tap(live.panel(), 5);
		await expectOpen(live.panel(), 5);
		await live.serve(1);
		await expectOpen(live.panel(), 6);
	});

	it("S204 AC 7 Older, then a new batter: back to Default, his newest pitch open, and his next arrival opens", async () =>
	{
		const live = await room();
		tap(live.panel(), 3);
		await live.serve(0, true);
		await expectOpen(live.panel(), 1);
		await live.serve(1, true);
		await expectOpen(live.panel(), 2);
	});

	it("S204 AC 7 Older, then unmount and mount: back to Default", async () =>
	{
		const live = await room();
		tap(live.panel(), 3);
		await live.serve(1);
		await expectOpen(live.panel(), 3);
		await live.remount();
		await expectOpen(live.panel(), 6);
		await live.serve(2);
		await expectOpen(live.panel(), 7);
	});

	it("S204 AC 7 Default, then closing the open pitch, then two arrivals: none open after each, nothing dimmed", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		await expectOpen(live.panel(), null);
		await live.serve(1);
		await expectOpen(live.panel(), null);
		const replays = vi.spyOn(window, "requestAnimationFrame");
		await live.serve(2);
		await expectOpen(live.panel(), null);
		expect(replays).not.toHaveBeenCalled();
	});

	it("S204 AC 7 Closed, then opening an older pitch, then an arrival: the arrival joins dimmed", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		tap(live.panel(), 3);
		await live.serve(1);
		await expectOpen(live.panel(), 3);
	});

	it("S204 AC 7 Closed, then opening an older pitch, then closing it: Closed, so the next arrival opens nothing", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		tap(live.panel(), 3);
		tap(live.panel(), 3);
		await expectOpen(live.panel(), null);
		await live.serve(1);
		await expectOpen(live.panel(), null);
	});

	it("S204 AC 7 Closed, then a new batter: still none open, and his next arrival opens nothing", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		await live.serve(0, true);
		await expectOpen(live.panel(), null);
		await live.serve(1, true);
		await expectOpen(live.panel(), null);
	});

	it("S204 AC 7 Closed, then opening the newest: Default, so the next arrival opens", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		tap(live.panel(), 5);
		await expectOpen(live.panel(), 5);
		await live.serve(1);
		await expectOpen(live.panel(), 6);
	});

	it("S204 AC 7 Closed, then unmount and mount: Default, the newest open", async () =>
	{
		const live = await room();
		tap(live.panel(), 5);
		await live.serve(1);
		await expectOpen(live.panel(), null);
		await live.remount();
		await expectOpen(live.panel(), 6);
	});

	it("an older pitch a later update no longer holds gives way to the newest, rather than leave every row dimmed", async () =>
	{
		fastReplays();
		const client = createQueryClient();
		const panel = await livePanel("mobile", client);
		tap(panel, 4);
		const game = fixture();
		const last = game.plays.at(-1)!;
		await act(async () =>
		{
			writeGame(client, {
				...game,
				version: 2,
				plays: [...game.plays.slice(0, -1), {
					...last,
					pitches: last.pitches.slice(0, 3),
				}],
			});
		});
		await waitFor(() => expect(rows(panel)).toHaveLength(3));
		await expectOpen(panel, 3);
	});

	it("S204 AC 7 no Pitch sequence heading at mobile: the list follows the pitch view's zone with no heading over it", async () =>
	{
		const panel = await livePanel("mobile");
		expect(within(panel).queryByText("Pitch sequence")).toBeNull();
		expect(within(panel).getByTestId("pitch-view")).toHaveAttribute("data-layout", "stacked");
	});

	it("S204 AC 7 side-and-top view starts closed at every pairing, behind Show side and top views", async () =>
	{
		for (const variant of ["mobile", "medium", "desktop"] as const)
		{
			const panel = await livePanel(variant);
			expect(within(panel).getByRole("button", {
				name: "Show side and top views",
			})).toHaveAttribute("aria-expanded", "false");
			expect(within(panel).queryByText(/Side view \(/)).toBeNull();
			expect(within(panel).queryByText(/Top-down/)).toBeNull();
			cleanup();
		}
	});
});
