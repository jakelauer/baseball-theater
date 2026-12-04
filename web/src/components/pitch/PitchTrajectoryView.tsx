import type { TrajectoryPoint } from "@bt/domain/coordinates";
import type { FieldView } from "@bt/domain/field-chart";
import type { PitchEvent } from "@bt/domain/plays";
import {
	battedBallChartRangeFt, pathUpTo, pitchFlight,
} from "@bt/domain/coordinates";
import {
	fieldChart, fieldChartPoint, fieldLandmarks, pitcherFigure,
} from "@bt/domain/field-chart";
import {
	Box, Button, Group, Stack, Text,
} from "@mantine/core";
import { useEffect, useState } from "react";
import { usePitchReplay } from "./usePitchReplay.js";
import {
	pitchDotColor, speedLabel, svgPoints,
} from "./utils.js";

type Props = {
	/**
	 * Every pitch of the at-bat: while none is chosen each one's flight is drawn in its outcome color (game-rooms
	 * A9, S204: "Every pitch's flight"). Pitches with no tracking data are left out.
	 */
	pitches: readonly PitchEvent[];
	/**
	 * The chosen pitch, drawn alone with its header, Animate button and batted ball, or `null` with none chosen.
	 * Passed on its own, never read off the list, so an at-bat with one tracked pitch still draws "Every pitch · 1"
	 * until that pitch is chosen (S204's review).
	 */
	chosen: PitchEvent | null;
	/** The batter's side, "R" or "L", so the top view labels the right box. */
	batSide?: string | null;
	/** The pitcher's throwing hand, "R" or "L", named on the charts. */
	pitchHand?: string | null;
};

type ViewBox = { minX: number;
	maxX: number;
	minY: number;
	maxY: number };

/** Height of the batted-ball side chart, in feet. */
const HIT_CHART_MAX_HEIGHT_FT = 120;

/**
 * One point in chart units → SVG pixels (y up), for a `width`×`height` panel. The one
 * place this view scales (S64): paths, the ball and the hit dot all go through it.
 */
function toViewBox(x: number, y: number, vb: ViewBox, width: number, height: number): { cx: number;
	cy: number }
{
	return {
		cx: ((x - vb.minX) / (vb.maxX - vb.minX)) * width,
		cy: height - ((y - vb.minY) / (vb.maxY - vb.minY)) * height,
	};
}

function mapPath(
	points: TrajectoryPoint[],
	map: (p: TrajectoryPoint) => { x: number;
		y: number },
	vb: ViewBox,
	width: number,
	height: number,
): string
{
	return points
		.map((p, i) =>
		{
			const { x, y } = map(p);
			const { cx, cy } = toViewBox(x, y, vb, width, height);
			return `${i === 0 ? "M" : "L"} ${cx.toFixed(2)} ${cy.toFixed(2)}`;
		})
		.join(" ");
}

/** Drawing width of each field chart; the height follows from its one scale. */
const FIELD_W = 670;
/** Feet each chart shows over and under its baseline: room for a release point and the labels. */
const FIELD_RANGE: Record<FieldView, { above: number;
	below: number }> = {
	side: {
		above: 8,
		below: 1.6,
	},
	top: {
		above: 6.5,
		below: 6.5,
	},
};

/** One flight a field chart draws: its points (feet) and its outcome color. */
type Flight = { key: string;
	points: TrajectoryPoint[];
	color: string };

/**
 * One to-scale field chart of the pitches' flights (S64; several since S204): from the side or from above,
 * pitcher on the left and catcher on the right, the same feet per unit both ways, with
 * the mound, rubber, plate, boxes or strike zone and who stands where. Every point —
 * flight and landmarks — is placed by `@bt/domain`'s field-chart functions; this only
 * draws them. The pitcher figure throws from the last flight's release point.
 */
function FieldPanel({
	view, title, flights, ball, zone, batSide, pitchHand,
}: {
	view: FieldView;
	title: string;
	flights: Flight[];
	ball: TrajectoryPoint | null;
	zone: { top: number;
		bottom: number };
	batSide: string | null | undefined;
	pitchHand: string | null | undefined;
})
{
	const chart = fieldChart(view, FIELD_W, FIELD_RANGE[view].above, FIELD_RANGE[view].below);
	const marks = fieldLandmarks(chart, zone, batSide, pitchHand);
	// The pitcher throwing from the (last) pitch's release point: the arm shows which hand.
	const release = flights.at(-1)?.points[0];
	const figure = release ? pitcherFigure(release) : null;
	const dot = ball ? fieldChartPoint(ball, chart) : null;
	return (
		<Box>
			<Text size="sm" c="dimmed" mb={4}>
				{title}
			</Text>
			<svg
				role="img"
				aria-label={title}
				viewBox={`0 0 ${FIELD_W} ${chart.height.toFixed(1)}`}
				width="100%"
				style={{
					display: "block",
					borderRadius: 8,
					background: "var(--bt-dark)",
				}}
			>
				{marks.ground.map((points, i) => (
					<polyline key={`g${i}`} points={svgPoints(points)} fill="none" stroke="var(--bt-hairline)" strokeWidth={1.5} />
				))}
				{marks.marks.map((points, i) => (
					<polyline key={`m${i}`} points={svgPoints(points)} fill="none" stroke="var(--bt-muted)" strokeWidth={1.5} />
				))}
				{marks.zone ? <polyline points={svgPoints(marks.zone)} stroke="var(--bt-muted)" strokeWidth={4} strokeLinecap="round" /> : null}
				{marks.labels.map((l) => (
					<text key={l.text} x={l.x} y={l.y} textAnchor="middle" dominantBaseline="central" fontSize={11} fill="var(--bt-muted)">
						{l.text}
					</text>
				))}
				{figure ? (
					<g data-testid="pitcher-figure" stroke="var(--bt-muted)" strokeWidth={1.5} strokeLinecap="round">
						{figure.lines.map(([a, b], i) => <polyline key={i} points={svgPoints([fieldChartPoint(a, chart), fieldChartPoint(b, chart)])} />)}
					</g>
				) : null}
				{flights.map((flight) => (
					<polyline key={flight.key} data-testid="flight" points={svgPoints(flight.points.map((p) => fieldChartPoint(p, chart)))} fill="none" stroke={flight.color} strokeWidth={2} />
				))}
				{dot ? <circle data-testid="ball" cx={dot.x} cy={dot.y} r={7} fill="white" stroke="var(--bt-dark)" strokeWidth={1.5} /> : null}
			</svg>
		</Box>
	);
}

/**
 * The side and top views (S64; game-rooms A9's `side-top-view`, S204): with a pitch chosen, its flight, a header
 * naming it, its own Animate button (owner, 2026-10-29) and, put in play, the batted ball's arc; with none chosen,
 * every pitch's flight in its outcome color, the header counting them and Animate off, so the view keeps its
 * height whichever it draws (A9: choosing a pitch doesn't change the at-bat's height). A chosen pitch MLB didn't
 * track keeps its header over charts with no flight; an at-bat with no tracked pitch at all has no charts to
 * draw (no strike zone to place), so it says so instead.
 */
export function PitchTrajectoryView({
	pitches, chosen, batSide, pitchHand,
}: Props)
{
	const tracked = pitches.filter((p) => p.pitchData);
	const pitch = chosen;
	// The charts' own replay, started by the Animate button under them (owner, 2026-10-29).
	const [playing, setPlaying] = useState(false);
	const {
		flight: pitchPath, hit: hitPath, replay,
	} = usePitchReplay(pitch, playing, () => setPlaying(false), true);

	useEffect(() =>
	{
		setPlaying(false);
	}, [pitch?.playId]);

	// The batter's zone, from the chosen pitch or any tracked one: every pitch of the at-bat carries the same.
	const first = pitch?.pitchData ?? tracked[0]?.pitchData;
	if (!first)
	{
		return <Text c="dimmed">{pitch ? "No tracking data for this pitch." : "Select a pitch to see trajectory."}</Text>;
	}

	const hitPoint = playing ? replay.hitBall : null;
	// While playing, each path draws in behind its ball (owner, 2026-10-29): the pitch's
	// up to the ball, then whole once it's hit; the batted ball's from contact.
	const flightDrawn = playing && replay.ball ? pathUpTo(pitchPath, replay.ball) : pitchPath;
	const hitDrawn = !playing ? hitPath : hitPoint ? pathUpTo(hitPath, hitPoint) : [];
	// While playing the ball travels the flight; at rest it sits where it crossed the plate. Several flights have no
	// ball, nor does a chosen pitch with no tracking, whose charts draw no flight at all.
	const ball = !pitch ? null : playing ? replay.ball : (pitchPath.at(-1) ?? null);
	const flights: Flight[] = pitch
		? (pitchPath.length === 0 ? [] : [{
			key: pitch.playId || String(pitch.pitchNumber),
			points: flightDrawn,
			color: pitchDotColor(pitch),
		}])
		: tracked.map((p) => ({
			key: p.playId || String(p.pitchNumber),
			points: pitchFlight(p.pitchData!),
			color: pitchDotColor(p),
		}));
	const zone = {
		top: first.strikeZoneTop,
		bottom: first.strikeZoneBottom,
	};

	const hitVb: ViewBox = {
		minX: 0,
		maxX: battedBallChartRangeFt(pitch?.hitData?.totalDistance),
		minY: 0,
		maxY: HIT_CHART_MAX_HEIGHT_FT,
	};
	const hitSidePath =
		hitDrawn.length > 0
			? mapPath(
				hitDrawn,
				(p) => ({
					x: p.y,
					y: p.z,
				}),
				hitVb,
				280,
				160,
			)
			: "";
	const hitDot = hitPoint ? toViewBox(hitPoint.y, hitPoint.z, hitVb, 280, 160) : null;

	return (
		<Box>
			{/* One line either way, so the view is as tall with one pitch as with every pitch. */}
			<Group justify="space-between" mb="xs" wrap="nowrap" gap={8}>
				<Text fw={600} truncate="end">
					{pitch ? `#${pitch.pitchNumber} ${pitch.details.typeDescription ?? pitch.details.type}` : `Every pitch · ${tracked.length}`}
				</Text>
				{pitch?.pitchData ? (
					<Text size="sm" c="dimmed" truncate="end">
						{speedLabel(pitch.pitchData.startSpeed)} → {speedLabel(pitch.pitchData.endSpeed)}
						{pitch.pitchData.breaks?.spinRate
							? ` · ${pitch.pitchData.breaks.spinRate.toFixed(0)} RPM`
							: ""}
					</Text>
				) : null}
			</Group>
			<Stack gap="md">
				{/* Both charts, opened and closed together (game-rooms A9's one side-and-top view, S204). */}
				<FieldPanel view="side" title="Side view (pitcher → catcher, to scale)" flights={flights} ball={ball} zone={zone} batSide={batSide} pitchHand={pitchHand} />
				<FieldPanel view="top" title="Top-down view (pitcher → catcher, to scale)" flights={flights} ball={ball} zone={zone} batSide={batSide} pitchHand={pitchHand} />
				<Group>
					<Button size="xs" variant="light" disabled={!pitch || pitchPath.length === 0} onClick={() => setPlaying(true)}>
						Animate
					</Button>
				</Group>
			</Stack>
			{pitch?.hitData && pitch.details.isInPlay ? (
				<Box mt="md">
					<Text size="sm" c="dimmed" mb={4}>
						Batted ball · {pitch.hitData.launchSpeed.toFixed(0)} MPH /{" "}
						{pitch.hitData.launchAngle.toFixed(0)}° · {pitch.hitData.trajectory} (
						{pitch.hitData.totalDistance} ft)
					</Text>
					<svg width={280} height={160} style={{
						display: "block",
						borderRadius: 8,
					}}>
						<rect width={280} height={160} fill="var(--mantine-color-dark-7)" rx={8} />
						<path
							d={hitSidePath}
							fill="none"
							stroke={pitchDotColor(pitch)}
							strokeWidth={2.5}
						/>
						{hitDot ? (
							<circle
								cx={hitDot.cx}
								cy={hitDot.cy}
								r={6}
								fill={pitchDotColor(pitch)}
								stroke="#111"
								strokeWidth={1}
							/>
						) : null}
					</svg>
				</Box>
			) : null}
		</Box>
	);
}
