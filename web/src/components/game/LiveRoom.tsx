import type { AtBat } from "@bt/domain/plays";
import { winProbabilitySeries } from "@bt/domain/win-probability";
import {
	Box, Group, Stack, Text,
} from "@mantine/core";
import { useState } from "react";
import type { GamePayload } from "../../api/game.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { PitchView } from "../pitch/PitchView.js";
import { useScoresHidden } from "../../settings/useScoresHidden.js";
import { LiveStatus } from "./LiveStatus.js";
import { WinProbabilityCard } from "./WinProbabilityCard.js";

/** The pitcher's and batter's surnames: "Gusto vs Bregman". */
function matchupTitle(atBat: AtBat): string
{
	const last = (name: string) => name.slice(name.lastIndexOf(" ") + 1);
	return `${last(atBat.matchup.pitcher.fullName)} vs ${last(atBat.matchup.batter.fullName)}`;
}

/**
 * Which pitch Live keeps open (game-rooms A9, ## Rules, **The Live room**; S204), from the owner's answers of
 * 2026-11-29: "Live keeps the newest open unless the user opens a different one. If the user opens the most
 * recent one again, or a new batter starts, or the user navigates away from the view of that batter, it goes back
 * to the default behavior"; "Stay on theirs (Recommended)"; A9-Q11, "Keep it closed, don’t open new pitches
 * either"; A9-Q14, "Only leaving the room (Recommended)".
 * - `newest` (the default): the newest pitch is open, and a pitch that arrives opens.
 * - `older`: the reader opened an older pitch of at-bat `atBat`; arrivals join closed and dimmed. A new batter
 *   (another at-bat) reads as `newest` again.
 * - `closed`: the reader closed the open pitch; none is open, and arrivals open nothing, across new batters too.
 * Leaving the room unmounts it, so coming back starts at `newest`, and `GamePage` keys the room on its game, so a
 * move to another game starts there too. UI state (ADR-024): it stays here.
 */
type LiveChoice = { kind: "newest" } | { kind: "closed" } | { kind: "older";
	atBat: number;
	pitch: number };

/**
 * The Live room (S3 status, S64 pitch theater; game-rooms `live-mobile` / `-medium` / `-desktop`, and A9's
 * `live-newpitch-*`): the status, then game-rooms A9's pitch view for the at-bat in progress (the last play):
 * the cards with their headshots, the zone, the one side-and-top view (closed until opened) and the pitch list,
 * stacked at mobile and split at medium and desktop as in Plays (owner, 2026-11-29: "Same layout as Plays
 * (Recommended)"). The newest pitch stays open, the others dimmed, by `LiveChoice`'s rules. Mobile puts the
 * status row and the matchup line above the pitch view, and no heading over the list (A9's
 * `live-newpitch-mobile`). Medium and desktop pass the Win probability card (S106; owner, 2026-10-30: "Bring back
 * win probability charts"; none at mobile, as the frame draws none) and the status card into the pitch view's two
 * slots, the chart atop the left column and the status card atop the right, one height (A9's `live-newpitch-medium`
 * and `-desktop`; S268). A game with no play metrics has no chart, so the slot is left empty and the left column
 * starts with the cards (owner, 2026-11-29, A9-Q13: "Cards move up (Recommended)"). A game with no plays yet shows
 * the status alone, at mobile its row and at medium and desktop its card at the room's right, 320px, where the
 * right column would start. With Hide Scores on the status masks the score, the chart reads "–", and an in-play
 * pitch reads "IN PLAY"; the result line and the batter's line stay (S75).
 */
export function LiveRoom({ game, variant }: { game: GamePayload;
	variant: LayoutVariant; })
{
	const scoresHidden = useScoresHidden(game);
	const atBat = game.plays.at(-1);
	const newest = atBat?.pitches.at(-1)?.pitchNumber ?? null;
	const [choice, setChoice] = useState<LiveChoice>({
		kind: "newest",
	});
	// An older pitch chosen in an earlier at-bat: a new batter brings back the default. So does a chosen pitch
	// a later update no longer holds, rather than leave every row dimmed with none open.
	const mode = choice.kind === "older" && (choice.atBat !== atBat?.about.atBatIndex || !atBat.pitches.some((p) => p.pitchNumber === choice.pitch))
		? "newest"
		: choice.kind;
	const open = mode === "newest" ? newest : mode === "older" && choice.kind === "older" ? choice.pitch : null;
	// A pitch arriving while the newest is open opens and replays in the zone (owner, 2026-10-29: "when a new
	// pitch is added during real time data it should animate"); with an older pitch open or every pitch closed it
	// arrives closed and the zone stays as it is. The pitch already there when the room opens doesn't replay.
	const latest = atBat && newest !== null ? `${atBat.about.atBatIndex}:${newest}` : null;
	const [seenLatest, setSeenLatest] = useState(latest);
	const [arrivals, setArrivals] = useState(0);
	if (latest !== seenLatest)
	{
		setSeenLatest(latest);
		if (latest !== null && mode === "newest") setArrivals(arrivals + 1);
	}
	const status = <LiveStatus game={game} variant={variant} />;
	if (!atBat)
	{
		return variant === "mobile" ? status : (
			<Group justify="flex-end">
				<Box w={320}>{status}</Box>
			</Group>
		);
	}

	// Closing the open pitch closes them all; opening the newest is the default again; any other is the reader's.
	const choose = (pitch: number | null) => setChoice(pitch === null
		? {
			kind: "closed",
		}
		: pitch === newest
			? {
				kind: "newest",
			}
			: {
				kind: "older",
				atBat: atBat.about.atBatIndex,
				pitch,
			});
	const split = variant !== "mobile";
	const series = winProbabilitySeries(game);
	const chart = split && series.currentPercent != null ? <WinProbabilityCard series={series} home={game.teams.home.abbreviation} scoresHidden={scoresHidden} /> : undefined;
	const view = (
		<PitchView
			plays={game.plays}
			atBat={atBat}
			variant={variant}
			chosen={open}
			onChoose={choose}
			headshots
			arrivals={arrivals}
			scoresHidden={scoresHidden}
			winProbability={chart}
			liveStatus={split ? status : undefined}
		/>
	);

	if (split) return view;
	return (
		<Stack gap={16}>
			{status}
			<Box data-testid="matchup-line">
				<Text fz={15} fw={700}>{matchupTitle(atBat)}</Text>
				{atBat.result.description ? <Text fz={13}>Result: {atBat.result.description}</Text> : null}
			</Box>
			{view}
		</Stack>
	);
}
