import type { WinProbabilitySeries } from "@bt/domain/win-probability";
import {
	Box, Group, Paper, Text,
} from "@mantine/core";
import { HiddenValue } from "../HiddenValue.js";
import { WinProbabilityLine, winProbabilityX } from "./WinProbabilityLine.js";

/** The line's drawing box, in percent of the plot each way: the SVG stretches it to the plot (`fill`). */
const SPAN = 100;

/**
 * Where an inning label sits on its x (percent across): pulled inward within 3% of either edge so the card doesn't
 * cut it (left-aligned below 3%, right-aligned above 97%), centred on its x otherwise.
 */
// eslint-disable-next-line react-refresh/only-export-components -- exported only for its unit test; Fast Refresh just reloads this module
export function labelShift(percent: number): string
{
	return percent < 3 ? "0" : percent > 97 ? "-100%" : "-50%";
}

/**
 * The Live room's Win probability card (S106; game-rooms A9's chart slot, S268): the home team's chance of
 * winning after each at-bat (`series`, `winProbabilitySeries` of S93's play metrics, which the Live room computes
 * once to decide whether to place the card at all; `home` is the home team's abbreviation), drawn through `WinProbabilityLine`, the
 * line the scoreboard's Win Probability slot shares (S108) — the line with the area under it and a dashed 50%
 * line, the current value at the top right and the innings along the bottom. The pitch view places it at the top
 * of its left column at medium and desktop (`PitchView`'s `winProbability` slot), beside the status card, at the
 * status card's height (owner, 2026-11-29: "Cards at diamond height"): the card sets no size of its own and takes
 * its slot's, its column's width and its grid row's height. Its title, value and inning labels give it its
 * natural height; the plot takes what the row leaves and adds none (its box has no basis or minimum height), so
 * the status card, which is taller, sets the row. The line stretches to the plot's full width and height
 * (`WinProbabilityLine`'s `fill`), and the inning labels are drawn under it inside the card, each under its first
 * at-bat, as HTML so they don't stretch with it. With Hide Scores on it keeps its title and height and reads "–"
 * and "Hidden with scores" (A5's hidden card; owner, 2026-11-29, A9-Q12: “"–" and the note (Recommended)”): the
 * line would give the score away. A game with no play metrics has no card (`null`); the Live room then leaves the
 * slot empty (A9-Q13).
 */
export function WinProbabilityCard({
	series, home, scoresHidden,
}: { series: WinProbabilitySeries;
	home: string;
	scoresHidden: boolean; })
{
	if (series.currentPercent == null) return null;
	const count = series.points.length;
	// Each inning's label sits under its first at-bat.
	const innings = series.points.flatMap((p, i) => i === 0 || series.points[i - 1]!.inning !== p.inning ? [{
		inning: p.inning,
		percent: winProbabilityX(i, count, SPAN),
	}] : []);

	return (
		<Paper
			role="figure"
			aria-label="Win probability"
			data-testid="win-probability"
			radius="md"
			px={12}
			py={10}
			style={{
				border: "1px solid var(--bt-light)",
				display: "flex",
				flexDirection: "column",
				gap: 4,
			}}
		>
			<Group justify="space-between" wrap="nowrap" gap={8}>
				<Text fz={11} fw={700} tt="uppercase">Win probability ({home})</Text>
				<Text fz={12} fw={700} c="var(--bt-accent)" data-testid="win-probability-value">
					{scoresHidden ? <HiddenValue kind="score" /> : `${series.currentPercent}%`}
				</Text>
			</Group>
			{scoresHidden ? (
				<Box data-testid="win-probability-plot" style={{
					flex: "1 1 0",
					minHeight: 0,
					overflow: "hidden",
					display: "flex",
					alignItems: "center",
					justifyContent: "center",
				}}
				>
					<Text fz={12} c="var(--bt-muted)">Hidden with scores</Text>
				</Box>
			) : (
				<>
					<Box data-testid="win-probability-plot" style={{
						flex: "1 1 0",
						minHeight: 0,
						position: "relative",
					}}
					>
						<Box style={{
							position: "absolute",
							inset: 0,
						}}
						>
							<WinProbabilityLine
								values={series.points.map((p) => p.home)}
								width={SPAN}
								height={SPAN}
								fill
								label={`Home win probability by at-bat, now ${series.currentPercent}%`}
								testId="win-probability"
							/>
						</Box>
					</Box>
					<Box h={12} style={{
						position: "relative",
					}}
					>
						{innings.map((label) => (
							<Text
								key={label.inning}
								span
								fz={10}
								lh="12px"
								c="var(--bt-muted)"
								data-testid="win-probability-inning"
								style={{
									position: "absolute",
									left: `${label.percent}%`,
									transform: `translateX(${labelShift(label.percent)})`,
								}}
							>
								{label.inning}
							</Text>
						))}
					</Box>
				</>
			)}
		</Paper>
	);
}
