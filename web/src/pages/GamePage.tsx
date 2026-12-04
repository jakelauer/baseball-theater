import {
	Box, Stack, Tabs,
} from "@mantine/core";
import { useQueryClient } from "@tanstack/react-query";
import type { CSSProperties, ReactNode } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useCachedGame, useGame } from "../api/game.js";
import { findScheduledGame } from "../api/schedule.js";
import { useLiveGame } from "../api/live.js";
import { BoxRoom } from "../components/game/BoxRoom.js";
import { GameTopBar } from "../components/game/GameTopBar.js";
import type { GameTopBarGame } from "../components/game/GameTopBar.js";
import { LiveRoom } from "../components/game/LiveRoom.js";
import { RecapRoom } from "../components/game/RecapRoom.js";
import { PlaysPanel } from "../components/pitch/PlaysPanel.js";
import { VideosRoom } from "../components/videos/VideosRoom.js";
import { ViewState } from "../components/ViewState.js";
import type { SkeletonShape } from "../components/ViewState.js";
import { queryScreen } from "../components/queryScreen.js";
import type { SetFooterMode } from "../layout/footerMode.js";
import { useFooterMode } from "../layout/footerMode.js";
import type { LayoutVariant } from "../layout/variant.js";
import { NoticeSlot } from "../layout/NoticeSlot.js";
import { useOfflineNotice, useSavedCopy } from "../pwa/offline.js";
import type { Room } from "@bt/domain/game-phase";
import {
	gamePhase, openingRoom, ROOMS, roomsForPhase,
} from "@bt/domain/game-phase";
import { roomLabel } from "../components/game/format.js";
import { useSettings } from "../settings/store.js";

/** The widest a room tab grows, in px: wide enough for "Videos" with room to spare, narrow enough that five tabs sit centered on desktop. */
const TAB_MAX_WIDTH = 160;

/**
 * The room tabs' `Tabs` — the open room's URL is its value, and choosing a tab moves to that room's
 * URL — around the whole game view (`children`): the top bar, which draws the tab list in its own
 * row (B528), and the open room's panel.
 */
function RoomTabs({
	gamePk, active, children,
}: { gamePk: number;
	/** The open room, or `null` for none yet (kept controlled: Mantine reads `undefined` as uncontrolled). */
	active: string | null;
	children?: ReactNode; })
{
	const navigate = useNavigate();
	return (
		<Tabs
			keepMounted={false}
			value={active}
			onChange={(value) =>
			{
				if (value)
				{
					void navigate(`/game/${gamePk}/${value}`);
				}
			}}
		>
			{children}
		</Tabs>
	);
}

/** The room tab list — equal widths up to `TAB_MAX_WIDTH`, centered (owner, 2026-11-12) — for the top bar's row. */
function RoomTabList({ rooms }: { rooms: readonly Room[] })
{
	return (
		// Equal-width tabs, each at most TAB_MAX_WIDTH, centered as a group (owner, 2026-11-12: "tab menu
		// on games should have a max width per tab and the tabs should be centered, and equal width to each other").
		<Tabs.List
			grow
			justify="center"
			style={{
				flexWrap: "nowrap",
				overflowX: "auto",
				// No line of its own: the top bar's bottom border is the tabs' line, edge to edge (B585).
				// The active tab keeps its own underline, which sits on that border.
				"--tabs-list-border-size": "0",
			} as CSSProperties}
		>
			{rooms.map((room) => (
				<Tabs.Tab
					key={room}
					value={room}
					style={{
						flex: "1 1 0",
						maxWidth: TAB_MAX_WIDTH,
					}}
				>
					{roomLabel(room)}
				</Tabs.Tab>
			))}
		</Tabs.List>
	);
}

/** The top bar's game as a cached day lists it (`findScheduledGame`): offline, and before the game answers. */
function listedTopBar(listed: NonNullable<ReturnType<typeof findScheduledGame>>): GameTopBarGame
{
	return {
		away: listed.teams.away.abbreviation ?? "",
		home: listed.teams.home.abbreviation ?? "",
		officialDate: listed.officialDate,
		status: listed.status,
	};
}

/**
 * What a room's loading skeleton stands for (B584, #584): the Videos room's highlight grid, the Box
 * room's tables, the Recap's prose, and rows for the Plays and Live rooms' lists.
 */
const ROOM_SKELETONS: Readonly<Record<Room, SkeletonShape>> = {
	videos: "videos",
	live: "rows",
	plays: "rows",
	box: "table",
	recap: "text",
};

/**
 * One game: the game top bar (under the app header at mobile and medium since S285, A20 answer (b); in its
 * place at desktop, S60) with the room tabs in its row (B528) —
 * equal widths up to `TAB_MAX_WIDTH`, centered (owner, 2026-11-12) — and the room.
 * `variant` comes from the layout host; rooms take their tablet and desktop
 * layouts from it as they're built (S63/S64 and on). While the game's live socket is open the
 * shell draws the Live strip after every room (A13 Which pages; no footer under it since S285), told
 * through `setFooter` (S142).
 *
 * Offline (S74; game-rooms A1) the offline marker sits under the top bar: "This game as of …" over
 * the game as last stored, Hide Scores applying as online; a failed refetch or poll keeps the game
 * shown (`queryScreen`). A game never opened while online has no copy: the page then shows only
 * "You're offline." over an empty room, no error and no explanation (owner, 2026-10-21), with the
 * top bar and tabs when a day in the cache lists the game (`findScheduledGame`).
 *
 * Before the game answers, the top bar and room tabs are already there (B584, #584; owner, 2026-11-25:
 * "A game detail is the weirdest one, because the entire navigation chrome goes away"), and only the
 * room is a skeleton shaped like it (`ROOM_SKELETONS`). The bar shows what is known: a cached day's
 * listing of the game (its teams, day and status, and so its phase's rooms), else skeletons for the
 * date and matchup over the rooms every game has (`roomsForPhase("pregame", false)`). A room the URL
 * names (one of `ROOMS`) is the open one and gets its tab if those rooms lack it, so a `/live` link
 * doesn't open on Videos and then jump; a `/live` link to a game that turns out to have ended shows
 * Live until the game answers, then moves to the game's real room (an accepted trade-off). With no room
 * in the URL and no phase known, Opens First is chosen only if every game has it; otherwise no tab is
 * chosen yet, over a plain row skeleton. A game that never loaded keeps that same bar and tabs over
 * the room's error and Retry (B584).
 */
export function GamePage({ variant, setFooter }: { variant: LayoutVariant;
	setFooter?: SetFooterMode; })
{
	const { gamePk, tab } = useParams();
	const client = useQueryClient();
	// A game in its window streams (S19); the stream then owns its freshness, so the query stops
	// refetching. The query gets the in-window flag, never `open`: a reconnect wait mustn't start
	// query polling on top of the stream's own fallback (S148).
	const live = useLiveGame(Number(gamePk), useCachedGame(Number(gamePk))?.windowMode === "active");
	const {
		data: game, error, refetch, dataUpdatedAt,
	} = useGame(Number(gamePk), live.inWindow);
	// Signed out, the store holds the house defaults, so games open on the default room.
	const { opensFirst } = useSettings();
	// Offline (S74): the marker names this game's copy, and draws under the top bar (the shell leaves it out here).
	const marker = useOfflineNotice();
	// A stored copy's own time, or when this page last got the game (a fetch, or a pushed update).
	useSavedCopy(game ? {
		kind: "game",
		asOf: game.copyAsOf ?? new Date(dataUpdatedAt).toISOString(),
	} : null);

	// A failed refetch keeps the room already shown (S28's one rule: a retired version's 426
	// raises the update notice over it); the error room is for a game that never loaded.
	const screen = queryScreen({
		data: game,
		error,
	});
	// Before the loading and error returns below, as hooks must be. No strip while the game loads, so
	// it never draws under the spinner and jumps (S142; `FooterMode`). Once loaded, or failed, the strip
	// shows while the socket is open, over the error state too: A13 ties the marker to the open socket,
	// not to what the page draws above it ("any page that has an active websocket").
	useFooterMode(setFooter, screen === "loading" || (screen !== "error" && !game) ? "none" : live.open ? "live" : "plain");
	if (screen === "error" && marker)
	{
		// Never opened while online: the banner over an empty room, no explanation (game-rooms A1).
		const listed = findScheduledGame(client, Number(gamePk));
		if (!listed) return <NoticeSlot notice={marker} flush />;
		const phase = gamePhase(listed.status.codedGameState);
		return (
			// The host pairing rides on a plain wrapper: Mantine's Tabs writes its own `data-variant`.
			<Box data-variant={variant}>
				<RoomTabs gamePk={listed.gamePk} active={openingRoom(tab, opensFirst, phase, false)}>
					<Stack gap="xs">
						<GameTopBar
							// The status as the cached day lists it (S170's marker reads it, as online).
							game={listedTopBar(listed)}
							variant={variant}
							tabs={<RoomTabList rooms={roomsForPhase(phase, false)} />}
						/>
						<NoticeSlot notice={marker} flush />
					</Stack>
				</RoomTabs>
			</Box>
		);
	}
	if (screen === "error" || screen === "loading" || !game)
	{
		// Loading or failed, the top bar and tabs stay (B584, #584): the error room, like the skeleton, is the room's only.
		const failed = screen === "error";
		const listed = findScheduledGame(client, Number(gamePk));
		// The phase the cached day lists; without one, the rooms every game has. No recap is known before the game.
		const phase = listed ? gamePhase(listed.status.codedGameState) : null;
		const known = roomsForPhase(phase ?? "pregame", false);
		const named = ROOMS.find((room) => room === tab);
		const rooms = named && !known.includes(named) ? ROOMS.filter((room) => room === named || known.includes(room)) : known;
		let active: Room | null;
		if (named) active = named;
		else if (phase || tab !== undefined) active = openingRoom(tab, opensFirst, phase ?? "pregame", false);
		else active = known.includes(opensFirst) ? opensFirst : null;
		return (
			<Box data-variant={variant}>
				<RoomTabs gamePk={Number(gamePk)} active={active}>
					<Stack gap="xs">
						<GameTopBar
							game={listed ? listedTopBar(listed) : null}
							busy={!failed}
							variant={variant}
							tabs={<RoomTabList rooms={rooms} />}
						/>
						<NoticeSlot notice={marker} flush />
						{/* A room panel's own top padding, so the room lands where its skeleton was. */}
						<Box pt="md">
							{failed
								? <ViewState kind="error" title="Couldn't load this room" onRetry={() => void refetch()} />
								: <ViewState kind="loading" shape={active ? ROOM_SKELETONS[active] : "rows"} variant={variant} />}
						</Box>
					</Stack>
				</RoomTabs>
			</Box>
		);
	}

	const phase = gamePhase(game.status.codedGameState);
	// Recap only when MLB has published one (S10).
	const hasRecap = game.recap !== undefined;
	const rooms = roomsForPhase(phase, hasRecap);
	// With no room in the URL, the user's Opens First; a room this game hides
	// (Live on a final game, Recap without a recap) opens the default room instead.
	const active = openingRoom(tab, opensFirst, phase, hasRecap);

	return (
		// Only the open room is mounted: a hidden room (Plays opens an at-bat, Live replays pitches) costs nothing.
		// The host pairing rides on a plain wrapper: Mantine's Tabs writes its own `data-variant`.
		<Box data-variant={variant}>
			<RoomTabs gamePk={game.gamePk} active={active}>
				<Stack gap="xs">
					<GameTopBar
						game={{
							away: game.teams.away.abbreviation,
							home: game.teams.home.abbreviation,
							officialDate: game.officialDate,
							status: game.status,
						}}
						variant={variant}
						tabs={<RoomTabList rooms={rooms} />}
					/>

					<NoticeSlot notice={marker} flush />

					<Tabs.Panel value="videos" pt="md">
						<VideosRoom game={game} variant={variant} />
					</Tabs.Panel>

					{rooms.includes("live") ? (
						<Tabs.Panel value="live" pt="md">
							{/* Keyed on the game: each game's Live room starts on its default, even after a move from another game already loaded. */}
							<LiveRoom key={game.gamePk} game={game} variant={variant} />
						</Tabs.Panel>
					) : null}

					<Tabs.Panel value="plays" pt="md">
						<PlaysPanel game={game} variant={variant} />
					</Tabs.Panel>

					<Tabs.Panel value="box" pt="md">
						<BoxRoom game={game} variant={variant} />
					</Tabs.Panel>

					{game.recap && rooms.includes("recap") ? (
						<Tabs.Panel value="recap" pt="md">
							<RecapRoom game={game} recap={game.recap} />
						</Tabs.Panel>
					) : null}
				</Stack>
			</RoomTabs>
		</Box>
	);
}
