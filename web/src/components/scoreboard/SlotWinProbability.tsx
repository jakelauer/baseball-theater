import { gamePhase } from "@bt/domain/game-phase";
import { slotWinProbability } from "@bt/domain/win-probability";
import {
	Box, Stack, Text,
} from "@mantine/core";
import type { ReactNode } from "react";
import { WinProbabilityLine } from "../game/WinProbabilityLine.js";
import { HiddenValue } from "../HiddenValue.js";
import type { ScoreboardGame } from "./ScoreboardModule.js";

/** A7's team label in the Win Probability occupant: muted, both teams alike (neither bold nor gold). */
function TeamLabel({ children, testId }: { children: ReactNode;
	testId: string; })
{
	return <Text fz={9} fw={600} c="var(--bt-muted)" ta="right" lh={1.3} style={{
		whiteSpace: "nowrap",
	}} data-testid={testId}
	>{children}</Text>;
}

/** The line's drawing box in the slot; the SVG scales it to the slot's inner width. */
const LINE_W = 84;
const LINE_H = 32;

/**
 * Win Probability (S108; A7, `slot-win-probability` `State=Final|Live` × `Scores=Shown|Hidden`):
 * the away team at the top right, the home team at the bottom right, and between them the
 * away team's line (`slotWinProbability`), so it rises toward the away team. A live row puts
 * each team's chance beside its name (`LAD 78%`); a final row shows the names only, since its
 * chance would read 100% or 0%. With Hide Scores on the names stay, a live chance reads `–`,
 * and "Hidden with scores" stands where the line was, as the Live room's card does. The caller
 * picks this occupant only when the game has a line (`slotOccupant`), and loads it lazily
 * (`GameRowSlot`) to keep it out of the entry bundle (ADR-026).
 */
export function SlotWinProbability({ game, hidden }: { game: ScoreboardGame;
	hidden: boolean; })
{
	const line = slotWinProbability(game.winProbability);
	if (line === null) return null;
	const live = gamePhase(game.status.codedGameState) === "live";
	const chance = (percent: number) => live ? <> {hidden ? <HiddenValue kind="score" /> : `${percent}%`}</> : null;
	return (
		<Stack gap={2} data-testid="slot-win-probability">
			<TeamLabel testId="slot-win-probability-away">{game.teams.away.abbreviation}{chance(line.away)}</TeamLabel>
			{hidden ? (
				// The line's height, so the box keeps its size with scores hidden (as the Live room's card does).
				<Box h={LINE_H} style={{
					display: "flex",
					alignItems: "center",
					justifyContent: "center",
				}}
				>
					<Text fz={10} c="var(--bt-muted)" ta="center" lh={1.2}>Hidden with scores</Text>
				</Box>
			) : (
				<WinProbabilityLine
					values={line.points}
					width={LINE_W}
					height={LINE_H}
					label={`${game.teams.away.abbreviation} win probability by at-bat`}
					testId="slot-win-probability"
				/>
			)}
			<TeamLabel testId="slot-win-probability-home">{game.teams.home.abbreviation}{chance(line.home)}</TeamLabel>
		</Stack>
	);
}
