import type { AtBat } from "@bt/domain/plays";
import { Box } from "@mantine/core";
import { useState } from "react";
import type { LayoutVariant } from "../../layout/variant.js";
import { PitchView } from "./PitchView.js";

type Props = {
	/** The game's at-bats, so the cards total each player through this one. */
	plays: readonly AtBat[];
	atBat: AtBat;
	/** The layout host's pairing: the pitch view stacks at mobile and splits at medium and desktop. */
	variant: LayoutVariant;
	/** Changes each time the at-bat is opened and scrolled into place: replay every pitch then. */
	autoplay?: number;
	/** Hide Scores for this game, for the pitch calls (S75). */
	scoresHidden?: boolean;
};

/**
 * An open at-bat in Plays (S41): game-rooms A9's pitch view (`PitchView`, S204), the same one Live places, with
 * its cards' headshots off (A9's `Headshots` property, off in Plays). Opening it replays every pitch into the
 * zone and ends with no pitch chosen (owner, 2026-11-29: "Keep it, end unchosen (Recommended)"): the list with
 * none expanded, every pitch at full strength, Animate pitch off. Choosing one dims the rest; choosing it again
 * closes it. At medium and desktop the pitch view splits, the list on the right of a 326px column, and the at-bat
 * takes the room's width (A9 supersedes game-rooms DESIGN's "the at-bat contents keep their mobile width").
 * `data-replayed` turns true once the opening replay has ended (or a pitch was chosen first, or the at-bat has no
 * tracked pitch to replay), for the browser specs, which wait for it before measuring or photographing
 * (`openLastAtBat` in `e2e/design/`).
 */
export function AtBatViewer({
	plays, atBat, variant, autoplay = 0, scoresHidden = false,
}: Props)
{
	// The chosen pitch: none until the viewer chooses one, and none again once they close it (#522; A9).
	const [chosen, setChosen] = useState<number | null>(null);
	// Opening the at-bat replays every pitch in the zone, overlapping (owner, 2026-10-29:
	// "Opening an at bat should animate each pitch in quick succession, starting after the
	// top of screen animation is completed"; "should overlap a bit"). It chooses no pitch, nor closes one: its
	// token lands up to `OPEN_MS + 400` ms after this mounts, and a pitch the viewer chose before then stays
	// chosen (Claude's review of #567). A reopened at-bat mounts afresh (Plays mounts only the open one), so
	// starts with none chosen.
	const [replaying, setReplaying] = useState(false);
	const [replayed, setReplayed] = useState(false);
	const [seenAutoplay, setSeenAutoplay] = useState(autoplay);
	if (autoplay !== seenAutoplay)
	{
		setSeenAutoplay(autoplay);
		if (atBat.pitches.some((p) => p.pitchData))
		{
			setReplaying(true);
		}
		else
		{
			// No tracked pitch, so nothing to replay: the at-bat is settled as it opens.
			setReplayed(true);
		}
	}
	const endReplay = () =>
	{
		setReplaying(false);
		setReplayed(true);
	};
	// Choosing a pitch by hand, or closing the chosen one, stops a replay in progress.
	const choose = (pitchNumber: number | null) =>
	{
		endReplay();
		setChosen(pitchNumber);
	};

	return (
		<Box data-testid="at-bat-viewer" data-replayed={replayed}>
			<PitchView
				plays={plays}
				atBat={atBat}
				variant={variant}
				chosen={chosen}
				onChoose={choose}
				replayingAll={replaying}
				onReplayAllEnd={endReplay}
				scoresHidden={scoresHidden}
			/>
		</Box>
	);
}
