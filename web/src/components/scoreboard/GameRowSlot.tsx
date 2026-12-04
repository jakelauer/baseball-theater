import {
	Anchor, Box, Group, Stack, Text,
} from "@mantine/core";
import type { ComponentType, ReactNode } from "react";
import {
	Component, lazy, Suspense, useState,
} from "react";
import { Link } from "react-router-dom";
import { gamePhase, roomsForPhase } from "@bt/domain/game-phase";
import { countShorthand, slotOccupant } from "@bt/domain/slot-occupant";
import type { GameRowSlot as GameRowSlotSetting } from "@bt/domain/settings";
import { BaseDiamond } from "../game/BaseDiamond.js";
import { roomLabel, shortPlayerName } from "../game/format.js";
import { HiddenValue } from "../HiddenValue.js";
import type { ScoreboardGame } from "./ScoreboardModule.js";

/** A muted, one-line slot row (`W: C. Rodón`, `AB: M. Machado`), cut with an ellipsis when long. */
function Line({ children }: { children: ReactNode })
{
	return <Text fz={11} fw={700} c="var(--bt-muted)" lh={1.4} truncate>{children}</Text>;
}

/** Final: the pitchers of record, W / L / S, each only when MLB named one; masked with scores hidden (A3). */
function PitchersOfRecord({ game, hidden }: { game: ScoreboardGame;
	hidden: boolean; })
{
	const decisions = game.decisions;
	const rows = [
		["W", decisions?.winner],
		["L", decisions?.loser],
		["S", decisions?.save],
	] as const;
	return (
		<Stack gap={2} data-testid="slot-pitchers">
			{rows.map(([letter, player]) => (player ? <Line key={letter}>{letter}: {hidden ? <HiddenValue kind="name" /> : shortPlayerName(player.fullName)}</Line> : null))}
		</Stack>
	);
}

/** Live: the bases beside the count as shorthand text (`0-2, 2 out`, no pips), then who is batting and pitching. */
function Count({ game }: { game: ScoreboardGame })
{
	const live = game.live ?? null;
	const count = live ? countShorthand(live) : null;
	return (
		<Stack gap={4} data-testid="slot-count">
			<Group gap={6} wrap="nowrap">
				<BaseDiamond live={live} />
				{count ? <Text fz={11} fw={700} style={{
					whiteSpace: "nowrap",
				}}
				>{count}</Text> : null}
			</Group>
			{live?.batterName ? <Line>AB: {shortPlayerName(live.batterName)}</Line> : null}
			{live?.pitcherName ? <Line>P: {shortPlayerName(live.pitcherName)}</Line> : null}
		</Stack>
	);
}

/**
 * Room menu: a link per room the game offers in its phase (R14a). The scoreboard
 * doesn't know whether MLB has published a recap, so a final lists Recap; without
 * one the game page opens its default room instead (`resolveRoom`). Each link sits above
 * the module's card-wide game link (`.bt-above-card-link`), so it still opens its own room.
 * Four rooms (a live or final game) fit A19's 126px card on a 20px pitch: each link's 16px
 * line and the 4px gap (S269).
 */
function RoomMenu({ game }: { game: ScoreboardGame })
{
	const rooms = roomsForPhase(gamePhase(game.status.codedGameState), true);
	return (
		<Stack gap={4} component="nav" aria-label="Rooms" data-testid="slot-room-menu">
			{rooms.map((room) => (
				// 16px is A19's drawn line (`scoreboard-slot-room-menu-mobile.png`), so four rooms fit its 126px card.
				<Anchor key={room} component={Link} to={`/game/${game.gamePk}/${room}`} fz={12} lh="16px" c="inherit" underline="always" className="bt-above-card-link">
					{roomLabel(room)}
				</Anchor>
			))}
		</Stack>
	);
}

type OccupantProps = { game: ScoreboardGame;
	hidden: boolean; };

/** Set when a load of the occupant's module fails, so the next row to mount takes a fresh `lazy`. */
let occupantLoadFailed = false;

/**
 * The Win Probability occupant (`SlotWinProbability.tsx`), loaded only when a row first shows
 * it: it and the shared line it draws stay out of the entry bundle every visitor loads, so the
 * scoreboard keeps within ADR-026's entry-JavaScript budget. A `lazy` whose load failed keeps the
 * failure, so this makes a new one; the load failure is marked here, not in the boundary, so an
 * occupant that throws on one row's data never makes the other rows load again.
 */
function loadSlotWinProbability(): ComponentType<OccupantProps>
{
	return lazy(() => import("./SlotWinProbability.js").then((m) => ({
		default: m.SlotWinProbability,
	}), (error: unknown) =>
	{
		occupantLoadFailed = true;
		throw error;
	}));
}

let occupantComponent = loadSlotWinProbability();

/** The occupant a newly mounted row draws: the loaded one, or a fresh `lazy` once a load has failed. */
function currentOccupant(): ComponentType<OccupantProps>
{
	if (occupantLoadFailed)
	{
		occupantLoadFailed = false;
		occupantComponent = loadSlotWinProbability();
	}
	return occupantComponent;
}

/**
 * Catches a failed load of the occupant (a deploy landing, or the connection dropping, with the
 * scoreboard open; the pre-PR review of S108) or an error drawing one row: without it `lazy`
 * rethrows during render and React unmounts the whole app. It draws nothing, so the slot box
 * stays empty, as it is while loading, until the row mounts again.
 */
class OccupantBoundary extends Component<{ children: ReactNode }, { failed: boolean }>
{
	override state = {
		failed: false,
	};

	static getDerivedStateFromError(): { failed: boolean }
	{
		return {
			failed: true,
		};
	}

	override render(): ReactNode
	{
		return this.state.failed ? null : this.props.children;
	}
}

/**
 * The Win Probability occupant, held per row. The row takes its `lazy` once, when it mounts outside
 * the `Suspense`, so a failed load is retried by the next mount and never in a loop of re-renders.
 * Until the module arrives the box is drawn empty at its size.
 */
function LazyWinProbability({ game, hidden }: OccupantProps)
{
	const [Occupant] = useState(currentOccupant);
	return (
		<OccupantBoundary>
			<Suspense fallback={null}><Occupant game={game} hidden={hidden} /></Suspense>
		</OccupantBoundary>
	);
}

/** The slot box's width; a scheduled row with no box keeps this much space empty (A16). */
export const SLOT_WIDTH = 104;

/**
 * The right-hand slot of a scoreboard module (S67; shell-scoreboard `Modular Block`):
 * an outlined box whose occupant `slotOccupant` picks from the user's Game-Row Slot
 * setting and the game's phase. Status (the default) is pitchers of record on a final
 * and the count on a live game; before first pitch it is no box at all, and this renders
 * nothing (S171; A7, A16), since the row's body carries the probables. Room Menu links
 * into the game's rooms in every phase. Win Probability draws the game's line on a live or
 * final row (S108, A7), falls back to Status for a game with no line, and is no box before
 * first pitch.
 */
export function GameRowSlot({
	game, setting, scoresHidden = false,
}: { game: ScoreboardGame;
	setting: GameRowSlotSetting;
	/** Hide Scores (S68): masks the pitchers of record and the win-probability line and chances; the count and AB / P stay (A3, A7). */
	scoresHidden?: boolean; })
{
	const phase = gamePhase(game.status.codedGameState);
	const occupant = slotOccupant(setting, phase, game.winProbability);
	// A19's `scoreboard-slot-room-menu-mobile.png`: a four-room menu (live, final) runs the card's full height; a three-room one sits centred like every other occupant.
	const stretch = occupant === "roomMenu" && roomsForPhase(phase, true).length > 3;
	if (occupant === null) return null;
	return (
		<Box
			data-testid="game-row-slot"
			data-occupant={occupant}
			w={SLOT_WIDTH}
			p={10}
			style={{
				flexShrink: 0,
				alignSelf: stretch ? "stretch" : "center",
				border: "1px solid var(--bt-light)",
				borderRadius: 8,
				minWidth: 0,
			}}
		>
			{occupant === "pitchersOfRecord" ? <PitchersOfRecord game={game} hidden={scoresHidden} /> : null}
			{occupant === "count" ? <Count game={game} /> : null}
			{occupant === "roomMenu" ? <RoomMenu game={game} /> : null}
			{occupant === "winProbability" ? <LazyWinProbability game={game} hidden={scoresHidden} /> : null}
		</Box>
	);
}
