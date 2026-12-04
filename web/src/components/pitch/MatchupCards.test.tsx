/**
 * S267: the pitcher and batter cards as game-rooms A9's `matchup-cards` draws them: the PITCHER / BATTER
 * band, the name on its own line, the count as "94 P (61 S / 33 B)" from `pitcherLine`, and the Live
 * room's headshots (off by default and in Plays), which never show broken.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AtBat } from "@bt/domain/plays";
import { pitcherLine } from "@bt/domain/live";
import { MantineProvider } from "@mantine/core";
import {
	cleanup, fireEvent, render, screen, within,
} from "@testing-library/react";
import type { ReactNode } from "react";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { AtBatViewer } from "./AtBatViewer.js";
import { MatchupCards } from "./MatchupCards.js";

const PLAYS: AtBat[] = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures/plays-823823.json"), "utf8"));

const NBSP = "\u00a0";

function wrap(node: ReactNode)
{
	return render(<MantineProvider>{node}</MantineProvider>);
}

afterEach(() =>
{
	cleanup();
	vi.restoreAllMocks();
});

/** A constructed at-bat by one pitcher (id 4242), each pitch a ball, a strike or in play. */
function atBat(index: number, kinds: ("ball" | "strike" | "inPlay")[], pitcherId = 4242): AtBat
{
	const base = PLAYS[0]!;
	return {
		...base,
		about: {
			...base.about,
			atBatIndex: index,
		},
		matchup: {
			...base.matchup,
			pitchHand: "R",
			pitcher: {
				id: pitcherId,
				fullName: "Test Pitcher",
			},
		},
		pitches: kinds.map((kind) => ({
			...base.pitches[0]!,
			details: {
				...base.pitches[0]!.details,
				isStrike: kind === "strike",
				isInPlay: kind === "inPlay",
			},
		})),
	};
}

const detail = (role: "pitcher" | "batter") => within(screen.getByTestId(`card-${role}`)).getByTestId("card-detail");

describe("MatchupCards (S267)", () =>
{
	it("S267 AC 1: the card reads balls from pitcherLine: 3 balls thrown show as 3 B", () =>
	{
		const plays = [atBat(0, ["ball", "strike", "ball"]), atBat(1, ["inPlay", "ball"])];
		expect(pitcherLine(plays, 4242, 1).balls).toBe(3);
		wrap(<MatchupCards plays={plays} atBat={plays[1]!} />);
		expect(detail("pitcher").textContent).toContain(`2${NBSP}S${NBSP}/${NBSP}3${NBSP}B`);
	});

	it("S267 AC 2: the pitcher's detail reads '<hand> · <pitches> P (<strikes> S / <balls> B)', no ordinary space inside the parenthesis; the batter's as before", () =>
	{
		const plays = [atBat(0, ["ball", "strike", "inPlay"]), atBat(1, ["strike", "ball"])];
		wrap(<MatchupCards plays={plays} atBat={plays[1]!} />);
		const text = detail("pitcher").textContent!;
		expect(text).toBe(`RHP · 5${NBSP}P (3${NBSP}S${NBSP}/${NBSP}2${NBSP}B)`);
		expect(text.slice(text.indexOf("("))).not.toMatch(/ /);
		expect(text.replace(/\u00a0/g, " ")).toBe("RHP · 5 P (3 S / 2 B)");
		const b = PLAYS[0]!.matchup;
		expect(detail("batter").textContent).toBe(`${b.batSide}HB · 0-0`);
	});

	it("S267 AC 2: the real game's count: Gusto through Bregman's at-bat", () =>
	{
		const live: AtBat[] = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures/game-823823-live.json"), "utf8")).plays;
		wrap(<MatchupCards plays={live} atBat={live.at(-1)!} />);
		expect(detail("pitcher").textContent!.replace(/\u00a0/g, " ")).toBe("RHP · 55 P (35 S / 20 B)");
	});

	it("S267 AC 3: each card opens with its band, PITCHER or BATTER on Raised current, then the full name, then the detail", () =>
	{
		const plays = [PLAYS[0]!];
		wrap(<MatchupCards plays={plays} atBat={plays[0]!} />);
		for (const [role, label, name] of [["pitcher", "PITCHER", plays[0]!.matchup.pitcher.fullName], ["batter", "BATTER", plays[0]!.matchup.batter.fullName]] as const)
		{
			const card = screen.getByTestId(`card-${role}`);
			const band = card.firstElementChild as HTMLElement;
			expect(band).toHaveAttribute("data-testid", "card-band");
			expect(band.textContent).toBe(label);
			expect(band.style.background).toBe("var(--bt-raised-current)");
			const nameEl = within(card).getByTestId("card-name");
			expect(nameEl.textContent).toBe(name);
			const order = (a: Node, b: Node) => a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING;
			expect(order(band, nameEl)).toBeTruthy();
			expect(order(nameEl, within(card).getByTestId("card-detail"))).toBeTruthy();
			expect(band.contains(nameEl)).toBe(false);
		}
	});

	it("S267 AC 3: the name and the detail line wrap rather than clip: the detail shrinks beside the headshot, both may break anywhere as a last resort", () =>
	{
		wrap(<MatchupCards plays={[PLAYS[0]!]} atBat={PLAYS[0]!} headshots />);
		for (const role of ["pitcher", "batter"] as const)
		{
			const card = screen.getByTestId(`card-${role}`);
			const line = within(card).getByTestId("card-detail");
			expect(line.style.minWidth).toMatch(/^0(px)?$/);
			expect(line.style.overflowWrap).toBe("anywhere");
			expect(within(card).getByTestId("card-name").style.overflowWrap).toBe("anywhere");
		}
	});

	it("S267 AC 5: headshots are off by default: no image, no headshot slot", () =>
	{
		wrap(<MatchupCards plays={[PLAYS[0]!]} atBat={PLAYS[0]!} />);
		expect(screen.queryByRole("img")).toBeNull();
		expect(screen.queryByTestId("headshot")).toBeNull();
	});

	it("S267 AC 5: the Plays room's at-bat leaves headshots off", () =>
	{
		wrap(<AtBatViewer plays={PLAYS} atBat={PLAYS[0]!} variant="mobile" />);
		const cards = screen.getByTestId("matchup-cards");
		expect(within(cards).queryByRole("img")).toBeNull();
		expect(within(cards).queryByTestId("headshot")).toBeNull();
	});

	it("S267 AC 5: on, each card shows the player's headshot with the name as its alt text", () =>
	{
		const play = PLAYS[0]!;
		wrap(<MatchupCards plays={[play]} atBat={play} headshots />);
		const img = within(screen.getByTestId("card-pitcher")).getByRole("img");
		expect(img).toHaveAttribute("alt", play.matchup.pitcher.fullName);
		expect(img).toHaveAttribute("src", expect.stringContaining(`/people/${play.matchup.pitcher.id}/headshot/`));
		expect(within(screen.getByTestId("card-batter")).getByRole("img")).toHaveAttribute("alt", play.matchup.batter.fullName);
	});

	it("S267 AC 5: a card with player id 0 (MLB left the player out) draws no img, and keeps its slot", () =>
	{
		const play = PLAYS[0]!;
		const missing: AtBat = {
			...play,
			matchup: {
				...play.matchup,
				pitcher: {
					id: 0,
					fullName: "",
				},
			},
		};
		wrap(<MatchupCards plays={[missing]} atBat={missing} headshots />);
		const pitcher = screen.getByTestId("card-pitcher");
		expect(within(pitcher).queryByRole("img")).toBeNull();
		expect(pitcher.querySelector("img")).toBeNull();
		expect(within(pitcher).getByTestId("headshot").style.height).toBe("40px");
		expect(within(screen.getByTestId("card-batter")).getByRole("img")).toBeInTheDocument();
	});

	it("S267 AC 5: an image that fails to load (an error event) is removed, no broken icon, the slot kept", () =>
	{
		const play = PLAYS[0]!;
		wrap(<MatchupCards plays={[play]} atBat={play} headshots />);
		const pitcher = screen.getByTestId("card-pitcher");
		fireEvent.error(within(pitcher).getByRole("img"));
		expect(pitcher.querySelector("img")).toBeNull();
		expect(within(pitcher).getByTestId("headshot").style.width).toBe("40px");
		expect(within(screen.getByTestId("card-batter")).getByRole("img")).toBeInTheDocument();
	});

	it("S267 AC 5: offline, no card draws an image, and it comes back online", () =>
	{
		const onLine = vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
		const play = PLAYS[0]!;
		wrap(<MatchupCards plays={[play]} atBat={play} headshots />);
		expect(document.querySelector("img")).toBeNull();
		expect(screen.getAllByTestId("headshot")).toHaveLength(2);
		onLine.mockReturnValue(true);
		fireEvent(window, new Event("online"));
		expect(screen.getAllByRole("img")).toHaveLength(2);
	});
});
