import {
	Box, Paper, UnstyledButton, VisuallyHidden,
} from "@mantine/core";
import type { CSSProperties } from "react";
import { useEffect, useRef } from "react";
import { linescoreCells } from "@bt/domain/linescore";
import type { GamePayload } from "../../api/game.js";
import { HiddenValue } from "../HiddenValue.js";

const HEAD: CSSProperties = {
	color: "var(--bt-muted)",
	fontSize: 11,
	fontWeight: 400,
	textAlign: "center",
	padding: "0 0 4px",
};

const TEAM: CSSProperties = {
	fontSize: 13,
	fontWeight: 700,
	textAlign: "left",
	paddingRight: 8,
	paddingTop: 4,
};

const TOTAL: CSSProperties = {
	fontSize: 13,
	fontWeight: 700,
	textAlign: "center",
	paddingTop: 4,
};

/** The team column's width, in px (game-rooms A9, ## Rules, **The line score**). */
const TEAM_PX = 56;

/**
 * One inning or R · H · E column: a twelfth of what the team column leaves of the line score's
 * width (A9: innings 1–9 and R · H · E "share what is left after the team column (56px) equally";
 * owner, 2026-11-29: "The RHE part of the line score are too wide compared to the innings columns.").
 * `cqw` is the scrolling box's own content width (`containerType` below), so the rule is the same for
 * every column of every game: in extra innings each column keeps a nine-inning game's width and the
 * table grows past the box, which scrolls sideways (owner, 2026-11-29, A9-Q5: "Keep width, scroll (Recommended)").
 */
const COLUMN = `calc((100cqw - ${TEAM_PX}px) / 12)`;

/**
 * The full linescore with each inning in its own box (S2; game-rooms Box and Plays
 * frames — owner, 2026-10-14: "Plays and Box Score should have a full line score with
 * boxes for the innings"). One component for both rooms: Plays (S41) reuses it.
 * The cells and run totals come from `linescoreCells` in `packages/domain`
 * (ADR-025); this only draws them. Unplayed innings are empty boxes.
 * It fills the width it is given, innings and R · H · E in equal columns (S202, game-rooms A9,
 * which superseded the owner's 2026-10-29 "only take up the amount of width it requires and
 * center it"), 4px between the boxes, each 26px tall. It scrolls sideways rather than overflow
 * when extra innings outgrow the room (`COLUMN`).
 * The team column's header is visually hidden but still names the column for screen
 * readers (B433, #433; owner, 2026-11-23: "should not have the word team on it, that's
 * unnecessary"; A9 draws `TEAM` there, but the owner kept it removed, 2026-11-29, A9-Q2).
 * `hidden` masks every inning cell and R·H·E with `HiddenValue` (S75; game-rooms A4
 * `plays-hidden-nonotice-mobile`): Plays passes its Hide Scores answer; Box passes none,
 * since someone opening the box score wants the numbers (A4 `box-hidden-nonotice-mobile`).
 * `onChoose` makes each inning's column a target (S202, A9; owner, 2026-11-23: "I want to be able
 * to like click on the sixth inning as a whole column"): its header is the one control, a button
 * named `Inning N`, and a click on either team's box chooses it too, so the whole column answers the
 * pointer while the keyboard and screen readers meet one control per inning. `chosen` marks that
 * inning's column: its header and both boxes carry `data-selected`, the attribute the Plays room's
 * inning picker marks its chosen item with too, and the header's button alone carries `aria-current`,
 * so a screen reader hears "current" once per column; its number is in Primary, bold, and both boxes
 * Raised current with a Primary border. Plays passes both (null while Runs is chosen, which marks
 * nothing); Box passes neither, so it has no targets or mark. When the chosen column is scrolled out
 * of the box (extra innings on a phone), the box scrolls sideways to it, by its own `scrollLeft` only,
 * never the page's.
 */
export function Linescore({
	linescore, away, home, hidden = false, chosen = null, onChoose,
}: {
	linescore: GamePayload["linescore"];
	away: string;
	home: string;
	hidden?: boolean;
	/** The inning whose column is marked, or null for none. */
	chosen?: number | null;
	/** Called with an inning when its column is chosen; without it the columns are not targets. */
	onChoose?: (inning: number) => void;
})
{
	const mask = <HiddenValue kind="score" />;
	const cells = linescoreCells(linescore, linescore?.scheduledInnings ?? 9);
	const rows = [
		{
			abbr: away,
			row: cells.away,
			line: linescore?.teams.away,
		},
		{
			abbr: home,
			row: cells.home,
			line: linescore?.teams.home,
		},
	];
	// Every column after the team's: the innings, then R, H and E.
	const columns = cells.innings.length + 3;
	const current = (inning: number) => (onChoose && chosen === inning ? "true" : undefined);
	const scroller = useRef<HTMLDivElement>(null);
	useEffect(() =>
	{
		const box = scroller.current;
		const column = box?.querySelector<HTMLElement>("th [data-selected]")?.parentElement;
		if (!box || !column) return;
		const outer = box.getBoundingClientRect();
		const inner = column.getBoundingClientRect();
		if (inner.right > outer.right) box.scrollLeft += inner.right - outer.right;
		else if (inner.left < outer.left) box.scrollLeft -= outer.left - inner.left;
	}, [chosen]);
	return (
		<Paper
			ref={scroller}
			bg="var(--bt-raised)"
			radius="md"
			p={12}
			w="100%"
			style={{
				border: "1px solid var(--bt-hairline)",
				overflowX: "auto",
				containerType: "inline-size",
			}}
		>
			<Box component="table" aria-label="Linescore" style={{
				tableLayout: "fixed",
				width: `calc(${TEAM_PX}px + ${columns} * ${COLUMN})`,
				borderCollapse: "collapse",
			}}
			>
				<colgroup>
					<col style={{
						width: TEAM_PX,
					}} />
					{Array.from({
						length: columns,
					}, (_, i) => <col key={i} data-testid="linescore-column" style={{
						width: COLUMN,
					}} />)}
				</colgroup>
				<thead>
					<tr>
						<th scope="col" style={{
							...HEAD,
							textAlign: "left",
						}}
						><VisuallyHidden>Team</VisuallyHidden>
						</th>
						{cells.innings.map((num) => (
							<th key={num} scope="col" style={HEAD}>
								{onChoose ? (
									<UnstyledButton
										aria-label={`Inning ${num}`}
										aria-current={current(num)}
										data-selected={current(num)}
										onClick={() => onChoose(num)}
										w="100%"
										fz={11}
										ta="center"
										style={{
											borderRadius: 3,
											color: chosen === num ? "var(--bt-primary)" : "inherit",
											fontWeight: chosen === num ? 700 : 400,
										}}
									>
										{num}
									</UnstyledButton>
								) : num}
							</th>
						))}
						<th scope="col" style={HEAD}>R</th>
						<th scope="col" style={HEAD}>H</th>
						<th scope="col" style={HEAD}>E</th>
					</tr>
				</thead>
				<tbody>
					{rows.map(({
						abbr, row, line,
					}) => (
						<tr key={abbr} data-testid="linescore-row">
							<th scope="row" style={TEAM}>{abbr}</th>
							{row.cells.map((runs, i) =>
							{
								const inning = cells.innings[i]!;
								const marked = current(inning) !== undefined;
								return (
									<td
										key={inning}
										// The pointer's half of the column target; the header's button is the keyboard's.
										onClick={onChoose ? () => onChoose(inning) : undefined}
										style={{
											padding: "4px 2px 0",
											cursor: onChoose ? "pointer" : undefined,
										}}
									>
										<Box
											data-testid="inning-cell"
											data-selected={current(inning)}
											h={26}
											fz={13}
											style={{
												display: "flex",
												alignItems: "center",
												justifyContent: "center",
												border: `1px solid ${marked ? "var(--bt-primary)" : "var(--bt-hairline)"}`,
												borderRadius: 3,
												background: marked ? "var(--bt-raised-current)" : undefined,
											}}
										>
											{hidden ? mask : runs ?? ""}
										</Box>
									</td>
								);
							})}
							<td style={TOTAL}>{hidden ? mask : row.runs}</td>
							<td style={TOTAL}>{hidden ? mask : line?.hits ?? ""}</td>
							<td style={TOTAL}>{hidden ? mask : line?.errors ?? ""}</td>
						</tr>
					))}
				</tbody>
			</Box>
		</Paper>
	);
}
