/**
 * S204 AC 4: game-rooms A9's pitch view, its structure at each pairing. `Layout=Stacked` at mobile: cards, zone,
 * links, the side-and-top view, then the pitch list, with no label. `Layout=Split` at medium and desktop: the
 * cards, zone, links and side-and-top view in a left column 326px wide, and the list on the right under
 * `PITCHES · newest first`. jsdom does no layout, so the widths and heights the browser lays out are measured by
 * `e2e/flows/pitch-view.spec.ts`; this reads the order and the columns. Then S268 AC 1: the split's two slots for
 * Live's cards, the win-probability chart first in the left column and the status card first in the right (the
 * one-height measurement is `e2e/flows/live-cards.spec.ts`'s). Then Plays' host of it, `AtBatViewer`, on an at-bat
 * with nothing to replay, which passes neither slot.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AtBat } from "@bt/domain/plays";
import { MantineProvider } from "@mantine/core";
import type { ReactNode } from "react";
import {
	cleanup, fireEvent, render, screen, within,
} from "@testing-library/react";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { AtBatViewer } from "./AtBatViewer.js";
import { PitchView } from "./PitchView.js";

const PLAYS: AtBat[] = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures/plays-823823.json"), "utf8"));
const AT_BAT = PLAYS.find((play) => play.pitches.filter((pitch) => pitch.pitchData).length >= 3)!;

afterEach(cleanup);

/** The pitch view at `variant`, no pitch chosen, its side-and-top view opened. */
function opened(variant: "mobile" | "medium" | "desktop"): HTMLElement
{
	render(<MantineProvider><PitchView plays={PLAYS} atBat={AT_BAT} variant={variant} chosen={null} onChoose={() => undefined} /></MantineProvider>);
	fireEvent.click(screen.getByRole("button", {
		name: "Show side and top views",
	}));
	return screen.getByTestId("pitch-view");
}

/** The pieces of the pitch view found inside `root`, in document order, each named by what it is. */
function order(root: HTMLElement): string[]
{
	const found: [string, Element | null][] = [
		["cards", within(root).queryByTestId("matchup-cards")],
		["zone", within(root).queryByTestId("catcher-view")],
		["links", within(root).queryByRole("button", {
			name: "Animate pitch",
		})],
		["views", within(root).queryByRole("img", {
			name: /^Side view/,
		})],
		["list", within(root).queryByRole("list", {
			name: "Pitch sequence",
		})],
	];
	const pieces = found.filter((piece): piece is [string, Element] => piece[1] !== null);
	return pieces.sort(([, a], [, b]) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1)).map(([name]) => name);
}

describe("S204: the pitch view's layout (game-rooms A9)", () =>
{
	it("S204 AC 4 stacked: at mobile, cards, zone, links, the side-and-top view, then the list, in one column with no label", () =>
	{
		const root = opened("mobile");
		expect(root).toHaveAttribute("data-layout", "stacked");
		expect(order(root)).toEqual(["cards", "zone", "links", "views", "list"]);
		expect(within(root).queryByTestId("pitch-view-left")).toBeNull();
		expect(root).not.toHaveTextContent(/PITCHES/);
	});

	for (const variant of ["medium", "desktop"] as const)
	{
		it(`S204 AC 4 split ${variant}: the cards, zone, links and side-and-top view in a 326px left column; the list on the right under PITCHES · newest first`, () =>
		{
			const root = opened(variant);
			expect(root).toHaveAttribute("data-layout", "split");
			const left = within(root).getByTestId("pitch-view-left");
			const right = within(root).getByTestId("pitch-view-right");
			expect(left.style.width).toBe("326px");
			expect(root.style.gridTemplateColumns).toBe("326px minmax(0, 1fr)");
			expect([...root.children]).toEqual([left, right]);
			expect(order(left)).toEqual(["cards", "zone", "links", "views"]);
			expect(order(right)).toEqual(["list"]);
			// The list's label, then the list, in the column's one box (S268: a slot above it shares the first row).
			expect(right.firstElementChild!.firstElementChild).toHaveTextContent(/^PITCHES · newest first$/);
		});
	}
});

describe("S268: the split's slots for Live's cards (game-rooms A9)", () =>
{
	const chart = <div data-testid="slot-chart">chart</div>;
	const status = <div data-testid="slot-status">status</div>;

	for (const variant of ["medium", "desktop"] as const)
	{
		it(`S268 AC 1 split ${variant}: the chart heads the left column, above the cards; the status card heads the right, above the list; the two columns share one row (subgrids)`, () =>
		{
			render(
				<MantineProvider>
					<PitchView plays={PLAYS} atBat={AT_BAT} variant={variant} chosen={null} onChoose={() => undefined} winProbability={chart} liveStatus={status} />
				</MantineProvider>,
			);
			const root = screen.getByTestId("pitch-view");
			const left = within(root).getByTestId("pitch-view-left");
			const right = within(root).getByTestId("pitch-view-right");
			expect(screen.getByTestId("slot-chart").parentElement).toBe(left);
			expect(left.firstElementChild).toBe(screen.getByTestId("slot-chart"));
			expect(screen.getByTestId("slot-chart").compareDocumentPosition(within(left).getByTestId("matchup-cards")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
			expect(screen.getByTestId("slot-status").parentElement).toBe(right);
			expect(right.firstElementChild).toBe(screen.getByTestId("slot-status"));
			expect(screen.getByTestId("slot-status").compareDocumentPosition(within(right).getByRole("list", {
				name: "Pitch sequence",
			})) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
			for (const column of [left, right])
			{
				expect(column.style.gridRow).toBe("1 / span 2");
				expect(column.style.gridTemplateRows).toBe("subgrid");
			}
		});
	}

	it("S268 AC 1 stacked: at mobile the slots are not drawn", () =>
	{
		render(<MantineProvider><PitchView plays={PLAYS} atBat={AT_BAT} variant="mobile" chosen={null} onChoose={() => undefined} winProbability={chart} liveStatus={status} /></MantineProvider>);
		expect(screen.queryByTestId("slot-chart")).toBeNull();
		expect(screen.queryByTestId("slot-status")).toBeNull();
	});

	it("S268 AC 1 one slot: the status card alone heads the right column, and the left column, a plain stack, starts with the cards", () =>
	{
		render(<MantineProvider><PitchView plays={PLAYS} atBat={AT_BAT} variant="medium" chosen={null} onChoose={() => undefined} liveStatus={status} /></MantineProvider>);
		const left = screen.getByTestId("pitch-view-left");
		const right = screen.getByTestId("pitch-view-right");
		expect(right.firstElementChild).toBe(screen.getByTestId("slot-status"));
		expect(within(left.firstElementChild as HTMLElement).getByTestId("matchup-cards")).toBe(left.querySelector("[data-testid=matchup-cards]"));
		expect(order(left)[0]).toBe("cards");
		for (const column of [left, right]) expect(column.style.gridTemplateRows).toBe("");
	});
});

describe("S268: a chart that comes mid-game", () =>
{
	it("S268 AC 1 slot filled later: the columns become subgrids and the cards, zone and list stay mounted", () =>
	{
		const view = (chart?: ReactNode) => (
			<MantineProvider>
				<PitchView plays={PLAYS} atBat={AT_BAT} variant="medium" chosen={null} onChoose={() => undefined} winProbability={chart} liveStatus={<div data-testid="slot-status" />} />
			</MantineProvider>
		);
		const { rerender } = render(view());
		const cards = screen.getByTestId("matchup-cards");
		const list = screen.getByRole("list", {
			name: "Pitch sequence",
		});
		rerender(view(<div data-testid="slot-chart" />));
		expect(screen.getByTestId("pitch-view-left").firstElementChild).toBe(screen.getByTestId("slot-chart"));
		expect(screen.getByTestId("pitch-view-left").style.gridTemplateRows).toBe("subgrid");
		expect(screen.getByTestId("matchup-cards")).toBe(cards);
		expect(screen.getByRole("list", {
			name: "Pitch sequence",
		})).toBe(list);
	});
});

describe("the pitch view's zone dots (S204)", () =>
{
	it("a dot toggles its pitch as a row does: tapping the chosen pitch's dot closes it, another's chooses that one", () =>
	{
		const [first, second] = AT_BAT.pitches.filter((pitch) => pitch.pitchData);
		const onChoose = vi.fn();
		render(<MantineProvider><PitchView plays={PLAYS} atBat={AT_BAT} variant="mobile" chosen={first!.pitchNumber} onChoose={onChoose} /></MantineProvider>);
		fireEvent.click(screen.getByRole("button", {
			name: `Pitch ${first!.pitchNumber}`,
		}));
		expect(onChoose).toHaveBeenLastCalledWith(null);
		fireEvent.click(screen.getByRole("button", {
			name: `Pitch ${second!.pitchNumber}`,
		}));
		expect(onChoose).toHaveBeenLastCalledWith(second!.pitchNumber);
	});
});

describe("AtBatViewer (S204)", () =>
{
	it("an at-bat with no tracked pitch is settled as soon as it opens: with nothing to replay, data-replayed turns true", () =>
	{
		const untracked: AtBat = {
			...AT_BAT,
			pitches: AT_BAT.pitches.map((pitch) => ({
				...pitch,
				pitchData: null,
				hitData: null,
			})),
		};
		const viewer = (autoplay: number) => <MantineProvider><AtBatViewer plays={PLAYS} atBat={untracked} variant="mobile" autoplay={autoplay} /></MantineProvider>;
		const { rerender } = render(viewer(0));
		expect(screen.getByTestId("at-bat-viewer")).toHaveAttribute("data-replayed", "false");
		rerender(viewer(1));
		expect(screen.getByTestId("at-bat-viewer")).toHaveAttribute("data-replayed", "true");
	});

	it("S268 AC 1 Plays: at medium and desktop Plays' pitch view holds neither of Live's cards", () =>
	{
		for (const variant of ["medium", "desktop"] as const)
		{
			render(<MantineProvider><AtBatViewer plays={PLAYS} atBat={AT_BAT} variant={variant} autoplay={0} /></MantineProvider>);
			const root = screen.getByTestId("pitch-view");
			expect(root).toHaveAttribute("data-layout", "split");
			expect(within(root).queryByTestId("win-probability")).toBeNull();
			expect(within(root).queryByTestId("live-status")).toBeNull();
			expect(screen.getByTestId("pitch-view-left").firstElementChild).toBe(within(root).getByTestId("matchup-cards").parentElement);
			expect(screen.getByTestId("pitch-view-right").style.gridTemplateRows).toBe("");
			cleanup();
		}
	});
});
