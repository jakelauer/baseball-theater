import type { AtBat } from "@bt/domain/plays";
import {
	Anchor, Group, Stack,
} from "@mantine/core";
import { useState } from "react";
import { PitchTrajectoryView } from "./PitchTrajectoryView.js";
import { StrikeZoneChart } from "./StrikeZoneChart.js";

/**
 * The catcher's view of an at-bat, with quiet links under it: one replays the chosen pitch in the zone (off
 * until a pitch is chosen), one shows or hides the side and top flight charts together (game-rooms A9's one
 * `side-top-view`, S204; owner, 2026-11-23: "the side view and the top view should just be one thing that you
 * can open up together"), hidden by default (owner, 2026-10-29: "only show the catcher's view. For now, put
 * some subtle links to the top and side views that toggle them (hidden by default)"); the link reads `Show side
 * and top views` while they're closed and `Hide side and top views` while open (A9; the closed label is the
 * agent's, settled at ratification). The charts draw the chosen pitch's flight alone, or every pitch's with
 * none chosen (A9: "Every pitch's flight"). Placed by `PitchView`, in Live and in an open at-bat in Plays.
 */
export function PitchTheater({
	atBat, selected, onSelectPitch, arrivals = 0, replayingAll = false, onReplayAllEnd, scoresHidden = false,
}: { atBat: AtBat;
	/** The chosen pitch, or `null` with none chosen. */
	selected: number | null;
	onSelectPitch: (pitchNumber: number) => void;
	/** Counts pitches that arrived while watching; each one replays in the zone. */
	arrivals?: number;
	/** Every pitch of the at-bat replaying in turn (an at-bat just opened in Plays). */
	replayingAll?: boolean;
	onReplayAllEnd?: () => void;
	/** Hide Scores for this game, for the zone's call labels (S75). */
	scoresHidden?: boolean; })
{
	const [views, setViews] = useState(false);
	// Replays the selected pitch in the zone, at the speed it looks from behind the plate. Closing the chosen pitch
	// stops it: with no pitch the replay has nothing to run out on, so it would otherwise stay on and replay the
	// next pitch chosen unasked (S204's review). An arrival, which chooses its pitch in the same render, still
	// replays it: that check runs second.
	const [playing, setPlaying] = useState(false);
	const [seenSelected, setSeenSelected] = useState(selected);
	if (selected !== seenSelected)
	{
		setSeenSelected(selected);
		if (selected === null) setPlaying(false);
	}
	const [seenArrivals, setSeenArrivals] = useState(arrivals);
	if (arrivals !== seenArrivals)
	{
		setSeenArrivals(arrivals);
		setPlaying(true);
	}
	const chosen = atBat.pitches.find((pitch) => pitch.pitchNumber === selected) ?? null;
	return (
		<Stack gap={8} data-testid="live-zone">
			<StrikeZoneChart
				pitches={atBat.pitches}
				selectedPitchNumber={selected}
				onSelectPitch={onSelectPitch}
				batSide={atBat.matchup.batSide}
				pitchHand={atBat.matchup.pitchHand}
				playing={playing}
				onPlaybackEnd={() => setPlaying(false)}
				replayingAll={replayingAll}
				onReplayAllEnd={onReplayAllEnd}
				scoresHidden={scoresHidden}
			/>
			<Group gap={12} justify="center">
				<Anchor
					component="button"
					type="button"
					fz={12}
					c="var(--bt-muted)"
					disabled={selected === null}
					onClick={() =>
					{
						onReplayAllEnd?.();
						setPlaying(true);
					}}
				>
					Animate pitch
				</Anchor>
				<Anchor
					component="button"
					type="button"
					fz={12}
					c="var(--bt-muted)"
					aria-expanded={views}
					onClick={() => setViews(!views)}
				>
					{views ? "Hide side and top views" : "Show side and top views"}
				</Anchor>
			</Group>
			{views ? (
				<PitchTrajectoryView
					pitches={atBat.pitches}
					chosen={chosen}
					batSide={atBat.matchup.batSide}
					pitchHand={atBat.matchup.pitchHand}
				/>
			) : null}
		</Stack>
	);
}
