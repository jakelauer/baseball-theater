import type { AtBat } from "@bt/domain/plays";
import {
	Box, Stack, Text,
} from "@mantine/core";
import type { ReactNode } from "react";
import type { LayoutVariant } from "../../layout/variant.js";
import { MatchupCards } from "./MatchupCards.js";
import { PitchSequence } from "./PitchSequence.js";
import { PitchTheater } from "./PitchTheater.js";

/** The split layout's left column: the zone's width (game-rooms A9: "on the left (326px, the zone's width)"). */
const LEFT_COLUMN_PX = 326;

type Props = {
	/** The game's at-bats, so the cards total each player through this one. */
	plays: readonly AtBat[];
	atBat: AtBat;
	/** Stacked at mobile, split at medium and desktop. */
	variant: LayoutVariant;
	/** The chosen pitch, or `null` with none chosen: the room owns it (Plays starts with none, Live with the newest). */
	chosen: number | null;
	/** A pitch chosen in the list or the zone, or `null` when the chosen one is closed. */
	onChoose: (pitchNumber: number | null) => void;
	/** The cards' headshots: on in Live, off in Plays (A9's `Headshots` property). */
	headshots?: boolean;
	/** Counts live pitches that arrived while watching; each replays in the zone (Live). */
	arrivals?: number;
	/** Every pitch of the at-bat replaying in turn (an at-bat just opened in Plays). */
	replayingAll?: boolean;
	onReplayAllEnd?: () => void;
	/** Hide Scores for this game (S75). */
	scoresHidden?: boolean;
	/** Live's win-probability card, atop the split's left column (A9's `Win probability` property; Plays passes none). */
	winProbability?: ReactNode;
	/** Live's status card, atop the split's right column (A9's `Live status` property; Plays passes none). */
	liveStatus?: ReactNode;
};

/**
 * One at-bat's pitch view, game-rooms A9's `pitch-view` (Figma 788:17889; S204): the pitcher and batter cards
 * (`MatchupCards`), the catcher's view with its links and the one side-and-top view (`PitchTheater`), and the
 * pitch list newest first (`PitchSequence`). Plays places it in an open at-bat (`AtBatViewer`) and Live for the
 * at-bat in progress (`LiveRoom`), each owning which pitch is chosen. With one chosen, the others are dimmed in
 * the list and the zone; with none, nothing is. `Layout=Stacked` at mobile: cards, zone, links, the side-and-top
 * view, then the list. `Layout=Split` at medium and desktop: those on the left in a 326px column and the list on
 * the right under `PITCHES · newest first` (owner, 2026-11-23: "the pitcher and batter boxes the strike zone and
 * the top and side view if they're showing on the left and then the list of pitches on the right"). A dot in
 * the zone toggles its pitch as a row does: tapping the chosen pitch's dot closes it.
 *
 * The two layouts have different roots (a `Stack`, a grid `Box`), so a pairing change across 768px (a window
 * resized, a small tablet turned) mounts the view afresh: the side-and-top view closes, a zone replay stops and
 * the list loses focus. Accepted rather than one root for both (S204's review): the rooms remount it at that
 * width anyway (Plays moves its list into the split's column, S202, so its open at-bat and chosen pitch start
 * over; `LiveRoom` places it at another spot in each layout), so one root here would save nothing. Live's chosen
 * pitch lives in `LiveRoom`, above the remount, and stays. Medium and desktop share the split root.
 *
 * The split's two slots hold Live's cards (A9, ## Rules, **The Live room**; S268): `winProbability` heads the left
 * column, above the cards, and `liveStatus` the right, above the list's label; the stacked layout has none (Live
 * puts its status row above the view at mobile and draws no chart). With both filled, the two columns are
 * subgrids of one two-row grid, so the cards share the first row and its height: the taller one's natural
 * height, which is the status card's, since the chart card's plot adds none of its own (`WinProbabilityCard`;
 * owner, 2026-11-29: "Cards at diamond height"). With one or neither, each column is a plain stack, so a column
 * without its card starts with what follows it (owner, 2026-11-29, A9-Q13: "Cards move up (Recommended)"); a
 * subgrid there would hold an empty first row the other card's height. Each card is its column's own child, as
 * wide as it. A slot keeps its place before the column's own box even when empty, so a chart that comes or goes
 * mid-game (the game's first play metrics) changes only the columns' styles and remounts nothing under it.
 */
export function PitchView({
	plays, atBat, variant, chosen, onChoose, headshots = false, arrivals, replayingAll, onReplayAllEnd, scoresHidden = false, winProbability, liveStatus,
}: Props)
{
	const cards = <MatchupCards plays={plays} atBat={atBat} headshots={headshots} />;
	const zone = (
		<PitchTheater
			atBat={atBat}
			selected={chosen}
			onSelectPitch={(pitchNumber) => onChoose(pitchNumber === chosen ? null : pitchNumber)}
			arrivals={arrivals}
			replayingAll={replayingAll}
			onReplayAllEnd={onReplayAllEnd}
			scoresHidden={scoresHidden}
		/>
	);
	const list = <PitchSequence pitches={atBat.pitches} selectedPitchNumber={chosen} onSelectPitch={onChoose} scoresHidden={scoresHidden} />;

	if (variant === "mobile")
	{
		return (
			<Stack gap={16} data-testid="pitch-view" data-layout="stacked">
				{cards}
				{zone}
				{list}
			</Stack>
		);
	}
	const paired = winProbability != null && liveStatus != null;
	// A column spans both rows of the root and lays its children on them (a subgrid), or stacks them.
	const column = (gridColumn: number) => paired
		? {
			gridColumn,
			gridRow: "1 / span 2",
			display: "grid",
			gridTemplateRows: "subgrid",
		}
		: {
			gridColumn,
			display: "flex",
			flexDirection: "column" as const,
			gap: 16,
		};
	return (
		<Box data-testid="pitch-view" data-layout="split" style={{
			display: "grid",
			gridTemplateColumns: `${LEFT_COLUMN_PX}px minmax(0, 1fr)`,
			gridTemplateRows: paired ? "auto auto" : undefined,
			gap: 16,
			alignItems: "start",
		}}
		>
			<Box data-testid="pitch-view-left" style={{
				...column(1),
				width: LEFT_COLUMN_PX,
			}}
			>
				{winProbability}
				<Stack gap={16}>
					{cards}
					{zone}
				</Stack>
			</Box>
			<Box data-testid="pitch-view-right" style={{
				...column(2),
				minWidth: 0,
			}}
			>
				{liveStatus}
				<Box>
					<Text fz={11} c="var(--bt-muted)" mb={8}>
						<Text span inherit fw={700}>PITCHES</Text> · newest first
					</Text>
					{list}
				</Box>
			</Box>
		</Box>
	);
}
