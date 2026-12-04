/**
 * The Live room's Win probability card (S106) on 823823: the mid-game moment S63 folded
 * (top 3rd, Bregman batting against Gusto) with S93's play metrics for the at-bats played by
 * then, rendered through the game page at each pairing; since S268 at its slot's size, atop the pitch view's left
 * column (the one height and widths the browser lays out: `e2e/flows/live-cards.spec.ts`). And the scoreboard
 * slot's line, which shares `WinProbabilityLine`, kept at its own drawing box.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { GamePlayMetrics } from "@bt/domain/types";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import { MantineProvider } from "@mantine/core";
import type { QueryClient } from "@tanstack/react-query";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	act, cleanup, render, screen, waitFor, within,
} from "@testing-library/react";
import {
	MemoryRouter, Route, Routes,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import type { GamePayload } from "../../api/game.js";
import { writeGame } from "../../api/game.js";
import { createQueryClient } from "../../api/queryClient.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { GamePage } from "../../pages/GamePage.js";
import { hydrateSettings, resetSettings } from "../../settings/store.js";
import { labelShift } from "./WinProbabilityCard.js";
import { WinProbabilityLine } from "./WinProbabilityLine.js";
import { jsonResponse } from "../../test/jsonResponse.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");
const read = (file: string) => JSON.parse(readFileSync(join(FIXTURES, file), "utf8"));
const METRICS: GamePlayMetrics = read("game-823823.json").playMetrics;

/** The live moment with the metrics of its first `measured` at-bats (all it has played, by default). */
function liveGame(measured?: number, version = 1, metrics = true): GamePayload
{
	const live = read("game-823823-live.json");
	const played = measured ?? live.plays.length;
	return {
		...live,
		...metrics && {
			playMetrics: {
				atBats: METRICS.atBats.filter((m) => m.atBatIndex < played),
			},
		},
		fetchedAt: "2026-09-05T20:57:20.000Z",
		windowMode: "active",
		version,
		lastChangedAt: "2026-09-05T20:57:20.000Z",
	} as GamePayload;
}

async function hideScores(on: boolean): Promise<void>
{
	vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(jsonResponse({
		...DEFAULT_SETTINGS,
		hideScores: on,
		version: 1,
	}))));
	await hydrateSettings("test-user");
}

/** Renders `/game/823823/live` at a pairing and returns the Live tab panel. */
async function livePanel(game: GamePayload, variant: LayoutVariant, client: QueryClient = createQueryClient()): Promise<HTMLElement>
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

afterEach(async () =>
{
	cleanup();
	vi.unstubAllGlobals();
	await resetSettings();
});

describe("the Live room's Win probability card (S106)", () =>
{
	// Rewritten for game-rooms A9 (S204, then S268): the card heads the pitch view's left column, above the cards,
	// beside the status card at the top of the right column (where each sits: LiveRoom.test.tsx's S268 AC 1 Live).
	it.each(["medium", "desktop"] as const)("S106 AC 2: at %s, atop the pitch view's left column: title, current percent, line and area, dashed 50% line, innings", async (variant) =>
	{
		const game = liveGame();
		const panel = await livePanel(game, variant);
		const card = within(panel).getByTestId("win-probability");
		expect(within(panel).getByTestId("pitch-view-left").firstElementChild).toBe(card);

		expect(within(card).getByText(/^Win probability \(MIA\)$/i)).toBeTruthy();
		const last = game.playMetrics!.atBats.at(-1)!.homeWinProbability!;
		expect(within(card).getByTestId("win-probability-value").textContent).toBe(`${Math.round(last)}%`);
		expect(within(card).getByTestId("win-probability-line").getAttribute("data-points")).toBe(String(game.playMetrics!.atBats.length));
		expect(within(card).getByTestId("win-probability-area")).toBeTruthy();
		expect(within(card).getByTestId("win-probability-midline").getAttribute("stroke-dasharray")).toBeTruthy();
		const innings = within(card).getAllByTestId("win-probability-inning").map((t) => t.textContent);
		expect(innings).toEqual(["1", "2", "3"]);
	});

	it("S106 AC 2: at mobile there is no card", async () =>
	{
		const panel = await livePanel(liveGame(), "mobile");
		expect(within(panel).queryByTestId("win-probability")).toBeNull();
	});

	it("S106 AC 3: with Hide Scores on the card keeps its title and size and reads – and Hidden with scores, with no line or value", async () =>
	{
		await hideScores(true);
		const panel = await livePanel(liveGame(), "medium");
		const card = await within(panel).findByTestId("win-probability");
		await waitFor(() => expect(within(card).queryByText("Hidden with scores")).toBeTruthy());
		expect(within(card).getByText(/^Win probability \(MIA\)$/i)).toBeTruthy();
		expect(within(card).getByTestId("win-probability-value").textContent).toBe("–");
		expect(within(card).queryByTestId("win-probability-chart")).toBeNull();
		expect(within(card).queryByText(/%$/)).toBeNull();
	});

	it("S106 AC 4: with no play metrics the card is left out and the room lays out as before", async () =>
	{
		const panel = await livePanel(liveGame(undefined, 1, false), "medium");
		expect(within(panel).queryByTestId("win-probability")).toBeNull();
		// The status card still heads the right column (where the cards go: LiveRoom.test.tsx's S268 AC 4).
		expect(within(panel).getByTestId("pitch-view-right").firstElementChild).toBe(within(panel).getByTestId("live-status"));
	});

	it.each(["medium", "desktop"] as const)("S268 AC 3: at %s the chart takes its slot's size: its SVG has no fixed 300 x 150 size and stretches to the plot, the line one stroke wide at any size, the innings inside the card under it", async (variant) =>
	{
		const panel = await livePanel(liveGame(), variant);
		const card = within(panel).getByTestId("win-probability");
		const svg = within(card).getByTestId("win-probability-chart");
		expect(svg.getAttribute("width")).toBe("100%");
		expect(svg.getAttribute("height")).toBe("100%");
		expect(svg.getAttribute("preserveAspectRatio")).toBe("none");
		expect(svg.getAttribute("viewBox")).not.toBe("0 0 300 150");
		for (const attribute of ["width", "height"]) expect(svg.getAttribute(attribute)).not.toMatch(/^(300|150)(px)?$/);
		for (const part of ["win-probability-line", "win-probability-midline"]) expect(within(card).getByTestId(part).getAttribute("vector-effect")).toBe("non-scaling-stroke");
		// The plot adds no height of its own, so the status card's sets the row (one height: e2e/flows/live-cards.spec.ts).
		const plot = within(card).getByTestId("win-probability-plot");
		expect(plot.style.flex).toMatch(/^1 1 0(px)?$/);
		expect(plot.style.minHeight).toMatch(/^0(px)?$/);
		// The innings are HTML under the plot, inside the card, so the stretched drawing doesn't stretch them: the
		// first at the left edge, the others where their first at-bat's point falls.
		const innings = within(card).getAllByTestId("win-probability-inning");
		expect(innings.every((label) => card.contains(label) && !svg.contains(label))).toBe(true);
		expect(innings[0]!.style.left).toBe("0%");
		expect(innings[0]!.style.transform).toBe("translateX(0)");
		expect(innings.slice(1).every((label) => label.style.transform === "translateX(-50%)")).toBe(true);
	});

	it("S268 AC 3: an inning whose first at-bat is the newest point sits at the card's right edge, pulled inward", async () =>
	{
		// The first 16 at-bats' metrics: the 16th (index 15) is the top of the 3rd, the line's last point.
		const panel = await livePanel(liveGame(16), "medium");
		const innings = within(within(panel).getByTestId("win-probability")).getAllByTestId("win-probability-inning");
		expect(innings.map((label) => label.textContent)).toEqual(["1", "2", "3"]);
		expect(innings[2]!.style.left).toBe("100%");
		expect(innings[2]!.style.transform).toBe("translateX(-100%)");
	});

	it("S268 AC 3: an inning label within 3% of either edge is pulled inward; at 3% and 97% it is centred", () =>
	{
		expect(labelShift(0)).toBe("0");
		expect(labelShift(2.99)).toBe("0");
		expect(labelShift(3)).toBe("-50%");
		expect(labelShift(50)).toBe("-50%");
		expect(labelShift(97)).toBe("-50%");
		expect(labelShift(97.01)).toBe("-100%");
		expect(labelShift(100)).toBe("-100%");
	});

	it("S268 AC 3: a single-point series draws its one point and its inning label in the middle", async () =>
	{
		const panel = await livePanel(liveGame(1), "medium");
		const card = within(panel).getByTestId("win-probability");
		expect(within(card).getByTestId("win-probability-line").getAttribute("data-points")).toBe("1");
		const [only, ...rest] = within(card).getAllByTestId("win-probability-inning");
		expect(rest).toHaveLength(0);
		expect(only!.style.left).toBe("50%");
		expect(only!.style.transform).toBe("translateX(-50%)");
	});

	it("S268 AC 3: the scoreboard slot's line keeps its own drawing box: no fill, its shape kept", () =>
	{
		render(<WinProbabilityLine values={[50, 60]} width={84} height={32} label="line" testId="slot" />);
		const svg = screen.getByTestId("slot-chart");
		expect(svg.getAttribute("viewBox")).toBe("0 0 84 32");
		expect(svg.getAttribute("height")).toBeNull();
		expect(svg.getAttribute("preserveAspectRatio")).toBeNull();
		expect(screen.getByTestId("slot-line").getAttribute("vector-effect")).toBeNull();
	});

	it.each(["medium", "desktop"] as const)("S268 AC 5: at %s with Hide Scores on the chart card reads – and Hidden with scores, in the plot's place, with no line or innings", async (variant) =>
	{
		await hideScores(true);
		const panel = await livePanel(liveGame(), variant);
		const card = await within(panel).findByTestId("win-probability");
		await waitFor(() => expect(within(card).queryByText("Hidden with scores")).toBeTruthy());
		expect(within(panel).getByTestId("pitch-view-left").firstElementChild).toBe(card);
		expect(within(card).getByTestId("win-probability-value").textContent).toBe("–");
		expect(within(card).getByTestId("win-probability-plot")).toHaveTextContent("Hidden with scores");
		expect(within(card).queryByTestId("win-probability-chart")).toBeNull();
		expect(within(card).queryAllByTestId("win-probability-inning")).toHaveLength(0);
		expect(card.style.height).toBe("");
	});

	it("S106 AC 5: a newer game in the cache with another at-bat's metrics adds that point without a reload", async () =>
	{
		const client = createQueryClient();
		const first = liveGame(20);
		const panel = await livePanel(first, "medium", client);
		const line = () => within(panel).getByTestId("win-probability-line").getAttribute("data-points");
		expect(line()).toBe(String(first.playMetrics!.atBats.length));
		const fetches = vi.mocked(fetch).mock.calls.length;
		act(() => writeGame(client, liveGame(21, 2)));
		await waitFor(() => expect(line()).toBe(String(first.playMetrics!.atBats.length + 1)));
		expect(vi.mocked(fetch).mock.calls.length).toBe(fetches);
	});
});
