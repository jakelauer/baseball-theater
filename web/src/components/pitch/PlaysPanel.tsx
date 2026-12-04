import type { AtBat } from "@bt/domain/plays";
import type { TimelineRow } from "@bt/domain/plays-room";
import { highlightTitle } from "@bt/domain/highlights";
import {
	halfInningLabel, halfInningTeamLabel, ordinal,
} from "@bt/domain/inning";
import { linescoreCells } from "@bt/domain/linescore";
import {
	defaultPlaysInning, inningHalves, playRows, rowScore, runsOnRow, scoreAfterLabel, scoringRowsByHalfInning,
} from "@bt/domain/plays-room";
import { atBatOfPlay, videosByAtBat } from "@bt/domain/video-play-links";
import {
	Accordion, ActionIcon, Box, Group, Stack, Text, Tooltip, UnstyledButton,
} from "@mantine/core";
import { useReducedMotion } from "@mantine/hooks";
import { IconPlayerPlayFilled } from "@tabler/icons-react";
import {
	Fragment, useEffect, useRef, useState,
} from "react";
import { flushSync } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import type { GamePayload } from "../../api/game.js";
import { bottomBar } from "../../layout/bottomBar.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { useScoresHidden } from "../../settings/useScoresHidden.js";
import { HiddenValue } from "../HiddenValue.js";
import { Linescore } from "../game/Linescore.js";
import { useOpenClip } from "../videos/openClip.js";
import { PlayerHost } from "../videos/PlayerHost.js";
import type { Video } from "../videos/VideoCard.js";
import { videoPlayLink } from "../videos/playLink.js";
import { AtBatViewer } from "./AtBatViewer.js";
import { SectionHeading } from "../SectionHeading.js";

/** `1 pitch` / `4 pitches`, `1 out` / `0 outs`, `1 run` / `3 runs`: a count and its noun, singular at one. */
function counted(n: number, one: string, many: string): string
{
	return `${n} ${n === 1 ? one : many}`;
}

/**
 * A row's accordion value, unique in the room so each row opens on its own: an at-bat's is its
 * `atBatIndex` (what a play link, S97, opens), an action's names its at-bat and its own index, so an
 * action row never shares its at-bat's value and the two never open together (S203 AC 4).
 */
function rowValue(row: TimelineRow): string
{
	return row.kind === "action" ? `action-${row.atBat.about.atBatIndex}-${row.action.index}` : String(row.atBat.about.atBatIndex);
}

/** A row's element id: `at-bat-<atBatIndex>` for an at-bat (a play link scrolls to it), `play-action-…` for an action. */
function rowId(row: TimelineRow): string
{
	return row.kind === "action" ? `play-${rowValue(row)}` : `at-bat-${rowValue(row)}`;
}

/** MLB's description of the row's play (an action's own, or the at-bat's result's); empty while an at-bat is in progress. */
function rowDescription(row: TimelineRow): string
{
	return row.kind === "action" ? row.action.description : row.atBat.result.description;
}

/**
 * An at-bat's title while MLB hasn't sent its result (the at-bat in progress): `Otto Lopez batting against
 * Ryan Zeferjahn`, which A9 doesn't draw (owner, 2026-11-30, asked what that row's title should be:
 * "Batter name batting against pitcher name"). A missing name drops its part rather than leave a stray
 * space: the batter's name alone with no pitcher, `Batting against Ryan Zeferjahn` with no batter, and
 * empty with neither (`rowLabel` then names the row by its half alone).
 */
function inProgressTitle(atBat: TimelineRow["atBat"]): string
{
	const { batter, pitcher } = atBat.matchup;
	if (!pitcher.fullName) return batter.fullName;
	return batter.fullName ? `${batter.fullName} batting against ${pitcher.fullName}` : `Batting against ${pitcher.fullName}`;
}

/**
 * The row control's accessible name, whatever the row shows: the half, then the batter and result for an
 * at-bat, or the action and whose at-bat it interrupted. The visible row drops the half's tag (A9 repeals
 * it), so the name keeps it for a screen reader moving through Runs. An at-bat still in progress is named
 * by its visible title (`inProgressTitle`), with no dangling " — " where the result will go.
 */
function rowLabel(row: TimelineRow): string
{
	const tag = halfInningLabel(row.atBat.about);
	const batter = row.atBat.matchup.batter.fullName;
	if (row.kind === "action") return `${tag} · ${row.action.event} during ${batter}'s at-bat`;
	if (row.atBat.result.event) return `${tag} · ${batter} — ${row.atBat.result.event}`;
	const title = inProgressTitle(row.atBat);
	return title ? `${tag} · ${title}` : tag;
}

/**
 * The play row (game-rooms A9, ## Rules, **The play row**; S203), one for the inning view and Runs,
 * closed or open, at-bat or action: MLB's event as the title (`Home Run`, `Wild Pitch`) and MLB's
 * description in full under it, shown before the row is opened (owner, 2026-11-23: "it says like double
 * as the title, and then Ryan McMahon doubles 12 on a sharp line drive to right fielder Dominic
 * Canzone."). On its right, before the chevron (owner, 2026-11-29: "Right side of the row
 * (Recommended)"): the pitcher in full, then the pitch count and outs (an action has no pitch count of
 * its own, and no outs when MLB sent none), then the score after it, with the runs it scored before the
 * score when it scored any (`3 runs · NYY 5–3`; "Show it (Recommended)"). With Hide Scores on, the runs
 * and the score are one "–" (A9 ## Rules, **Hide Scores**); the description stays. Names are never
 * shortened in code: the pitcher's truncates with CSS when the row is out of room ("the names being
 * shortened on these plays should only happen if if there's not enough room"). The open at-bat's cards
 * name the batter and pitcher, so the open row is this same row (A9's `play-row` `State=Expanded`).
 */
function PlayRow({
	row, runs, scoresHidden, away, home, descriptionId,
}: { row: TimelineRow;
	/**
	 * The description line's id, which the row's control names in `aria-describedby`: `description-<row id>`,
	 * so it never starts `at-bat-`, the prefix the room's tests and specs find rows by.
	 */
	descriptionId: string;
	/** The row's `runsOnRow` in the game's timeline. */
	runs: number | null;
	scoresHidden: boolean;
	away: string;
	home: string; })
{
	const { atBat } = row;
	const action = row.kind === "action" ? row.action : null;
	const outs = action ? action.outs : atBat.count.outs;
	const counts = [action ? null : counted(atBat.pitches.length, "pitch", "pitches"), outs === null ? null : counted(outs, "out", "outs")].filter((part) => part !== null).join(" · ");
	const score = [runs !== null && runs > 0 ? counted(runs, "run", "runs") : null, scoreAfterLabel(rowScore(row), away, home)].filter((part) => part !== null).join(" · ");
	return (
		<Group gap={12} wrap="nowrap" align="flex-start" justify="space-between">
			<Stack gap={2} style={{
				flex: 1,
				minWidth: 0,
			}}>
				{/* An at-bat still in progress has no event yet (MLB sends it with the result): `inProgressTitle` stands in. */}
				<Text fz={15} fw={600}>{action ? action.event : atBat.result.event || inProgressTitle(atBat)}</Text>
				{/* None yet while an at-bat is in progress: no empty line is drawn. */}
				{rowDescription(row) ? <Text fz={13} id={descriptionId}>{rowDescription(row)}</Text> : null}
			</Stack>
			<Stack gap={0} align="flex-end" ta="right" data-testid="play-row-details" style={{
				flexShrink: 0,
				maxWidth: "40%",
			}}>
				<Text fz={12} c="var(--bt-accent)" truncate="end" maw="100%">{atBat.matchup.pitcher.fullName}</Text>
				{counts ? <Text fz={12} c="var(--bt-accent)">{counts}</Text> : null}
				{scoresHidden ? (
					<Text fz={12} fw={700}><HiddenValue kind="score" /></Text>
				) : score ? <Text fz={12} fw={700}>{score}</Text> : null}
			</Stack>
		</Group>
	);
}

/**
 * One labeled run of rows in the accordion: an inning's half under its uppercase header (`TOP 5TH ·
 * NYY`), or a Runs half-inning under its team header (`Top 3 · New York Yankees`, A9).
 */
type Section = {
	label: string;
	kind: "half" | "team";
	rows: TimelineRow[];
};

/** Which view the picker has chosen: an inning, or every scoring play. */
type View = number | "runs";

/** A hairline: the picker's edges, its divider before **Runs**, and the line between its column and the plays. */
const HAIRLINE = "1px solid var(--bt-hairline)";

/**
 * The inning picker (game-rooms A9, `inning-picker`; S202): every inning in order, extras included,
 * then **Runs** after a hairline; the chosen one fills Primary and carries `aria-current` and
 * `data-selected`, the attribute the line score's chosen column carries. It is docked, never floating (A9 repealed the sidebar at the right edge;
 * owner, 2026-11-23: "I also don't want the sidebar floating thing to be there"):
 *
 * - **medium and desktop** (`Layout=Column`): a column on the left of the plays, sticky so it stays in
 *   view as they scroll (owner, 2026-11-29, A9-Q6: "Stay in view (Recommended)"); the room draws the
 *   hairline beside it.
 * - **mobile** (`Layout=Strip`): a strip across the screen's bottom, `position: sticky; bottom: 0` as the
 *   room's last child, so it stays at the screen's bottom while the plays scroll and comes to rest at the
 *   room's end, above whatever ends the page (the footer then; since S285 the Live strip or nothing), with no
 *   script (owner, 2026-11-29: "The mobile inning picker can be fixed at the bottom but it should stick above
 *   the footer."). It bleeds past `<main>`'s 16px gutters
 *   to the screen's edges, as drawn, keeps clear of the installed app's home bar
 *   (`env(safe-area-inset-bottom)`, ADR-023), and scrolls sideways for extra innings, scrolling itself
 *   (never the page) to the chosen item when it is chosen (an 11th inning off its right end). Its `bottomBar`
 *   ref lifts the update notice and the corner player above it (A9-Q7: "Above the strip
 *   (Recommended)"). Its z-index (100) is above the plays and below those floating boxes (150).
 */
function InningPicker({
	innings, view, onChoose, variant,
}: { innings: readonly number[];
	view: View;
	onChoose: (view: View) => void;
	variant: LayoutVariant; })
{
	const strip = variant === "mobile";
	const row = useRef<HTMLDivElement>(null);
	useEffect(() =>
	{
		// The strip alone, by its own `scrollLeft`: never `scrollIntoView`, which would also move the page
		// (the page's scroll padding covers the strip, so it reads its items as hidden), and never the column.
		const scroller = row.current;
		const chosen = strip ? scroller?.querySelector("[data-selected]") : null;
		if (!scroller || !chosen) return;
		const outer = scroller.getBoundingClientRect();
		const inner = chosen.getBoundingClientRect();
		if (inner.right > outer.right) scroller.scrollLeft += inner.right - outer.right;
		else if (inner.left < outer.left) scroller.scrollLeft -= outer.left - inner.left;
	}, [view, strip]);
	const item = (value: View, label: string) => (
		<UnstyledButton
			key={label}
			aria-current={view === value ? "true" : undefined}
			data-selected={view === value ? "true" : undefined}
			onClick={() => onChoose(value)}
			className={view === value ? undefined : "bt-hover"}
			// On the strip, nine innings, the divider and Runs fit a 390px screen as drawn (9 × 30 + 40 + gaps
			// + 32px inset = 383px), and the innings shrink to 22px so they still fit down to a 320px phone
			// (9 × 22 + 81 = 279px of its 288px); past that (extra innings) the strip scrolls sideways.
			w={strip ? (value === "runs" ? 40 : 30) : 36}
			h={strip ? 34 : 30}
			fz={value === "runs" ? 11 : 14}
			ta="center"
			style={{
				flexShrink: strip && value !== "runs" ? 1 : 0,
				minWidth: strip && value !== "runs" ? 22 : undefined,
				borderRadius: 6,
				background: view === value ? "var(--bt-primary)" : undefined,
				color: "var(--bt-light)",
			}}
		>
			{label}
		</UnstyledButton>
	);
	if (strip)
	{
		return (
			<Box
				component="nav"
				aria-label="Inning picker"
				data-testid="inning-strip"
				ref={bottomBar}
				mx={-16}
				style={{
					position: "sticky",
					bottom: 0,
					zIndex: 100,
					background: "var(--bt-raised)",
					borderTop: HAIRLINE,
					borderBottom: HAIRLINE,
					paddingBottom: "max(0px, env(safe-area-inset-bottom, 0px))",
				}}
			>
				<Group ref={row} gap={4} wrap="nowrap" justify="space-between" px={16} py={8} style={{
					overflowX: "auto",
				}}>
					{innings.map((inning) => item(inning, String(inning)))}
					<Box aria-hidden style={{
						flexShrink: 0,
						alignSelf: "stretch",
						borderLeft: HAIRLINE,
					}} />
					{item("runs", "Runs")}
				</Group>
			</Box>
		);
	}
	return (
		<Box
			component="nav"
			aria-label="Inning picker"
			p={6}
			style={{
				position: "sticky",
				top: 16,
				borderRadius: 12,
				border: HAIRLINE,
				background: "var(--bt-raised)",
			}}
		>
			<Stack gap={2}>
				{innings.map((inning) => item(inning, String(inning)))}
				<Box my={4} style={{
					borderTop: HAIRLINE,
				}} />
				{item("runs", "Runs")}
			</Stack>
		</Box>
	);
}

/**
 * The Plays room (S41; game-rooms `plays-mobile` / `-medium` / `-desktop` /
 * `plays-scoring-mobile`, and A9's `plays-innings-*` and `plays-scoring-grouped-*`, S202 and S203): the boxed-inning linescore (S2's `Linescore`), then one
 * inning at a time — its top and bottom halves as play rows (`PlayRow`, S203: each at-bat, and each run
 * scored during one as its own row) — with the docked inning picker
 * (`InningPicker`, S202, game-rooms A9) or a column of the line score to choose another inning,
 * or **Runs**, every row that scored, under a header naming its half-inning and the batting team
 * (`scoringRowsByHalfInning`, S203) (owner, 2026-10-14: "Plays is basically like browsing a list of the
 * individual batters in Live … you need to be able to select the inning you're looking
 * at. By default, it should show the most recent inning that has any actual information
 * to show"). Every at-bat starts closed (owner, 2026-11-12: "the plays view shouldn't expand
 * any plays by default"), except the one a video's play link arrives on (S97). An open
 * at-bat is the pitch view Live places too (`AtBatViewer`, `PitchView`; S204, game-rooms A9). An at-bat with a clip has a
 * play button on its row that plays the clip in `PlayerHost` without opening the at-bat (#422); the
 * button is a link to this room with the clip open (`useOpenClip`), so a middle-click opens it in a
 * new tab (#424).
 * With Hide Scores on (S75; game-rooms A4 `plays-hidden-nonotice-mobile`,
 * `plays-scoring-hidden-nonotice-mobile`; A9) the linescore masks every inning and R·H·E, every
 * row masks the runs it scored and the score after it as one "–", and an in-play pitch reads "IN
 * PLAY"; the descriptions stay, since someone browsing plays wants the plays.
 */
export function PlaysPanel({ game, variant }: { game: GamePayload;
	variant: LayoutVariant; })
{
	const { plays } = game;
	const latest = defaultPlaysInning(plays);
	const [view, setView] = useState<View | null>(null);
	const scoresHidden = useScoresHidden(game);
	// A video's play link opens the room on that play (S97; game-rooms A6): its inning, its
	// at-bat open and marked. An unknown `?play=` opens the room as usual.
	const [params] = useSearchParams();
	const arrival = atBatOfPlay(plays, params.get("play"));
	// A play button on every at-bat with a clip, however the room was reached: one per at-bat,
	// the first clip in the game's order. It replaced A6's `Video: <clip title>` line, which said a
	// clip existed but gave no way to play it (owner, 2026-11-23, #422).
	const clips = new Map([...videosByAtBat(game.highlights, plays)].map(([index, videos]) => [index, videos[0]!]));
	const {
		playing, href, close,
	} = useOpenClip(game.highlights, (video) => video.id);
	const reduceMotion = useReducedMotion();
	// With Video Player set to Stage, the stage plays at the top of the room, which a row far down a
	// long inning has scrolled out of view: bring it into view, or the button seems to do nothing
	// (#422). The dialog sits in a portal, outside `host`, so it finds nothing to scroll to.
	const host = useRef<HTMLDivElement>(null);
	// Counts presses, so choosing the clip already playing (the same URL, which changes nothing)
	// still brings the stage back into view.
	const [presses, setPresses] = useState(0);
	const play = () => setPresses((n) => n + 1);
	useEffect(() =>
	{
		const stage = playing ? host.current?.querySelector("section") : null;
		if (!stage) return;
		const { top } = stage.getBoundingClientRect();
		if (top >= 0 && top < window.innerHeight) return;
		stage.scrollIntoView({
			behavior: reduceMotion ? "auto" : "smooth",
			block: "start",
		});
	}, [presses, playing, reduceMotion]);
	if (latest === null)
	{
		return <Text c="dimmed">No pitch-level play data for this game yet.</Text>;
	}
	const shown = view ?? arrival?.about.inning ?? latest;
	const away = game.teams.away.abbreviation;
	const home = game.teams.home.abbreviation;
	const { innings } = linescoreCells(game.linescore, game.linescore?.scheduledInnings ?? 9);

	// Only Runs has a heading: an inning's two half headers already name it, so its own `9th inning`
	// heading is dropped (owner, 2026-11-25, waiving the `plays-mobile` frame's `9TH INNING`: "the
	// inning view shows only \"Top 9th · CHC\" / \"Bottom 9th · MIA\"", #526).
	let heading: string | null = null;
	let sections: Section[];
	// The game's whole timeline (each at-bat, and each run during one as its own row, S203): every row's
	// runs are measured in it, so an inning's first row measures from the inning before.
	const timeline = playRows(plays);
	if (shown === "runs")
	{
		heading = "Scoring plays";
		sections = scoringRowsByHalfInning(plays).map((group) => ({
			label: halfInningTeamLabel({
				halfInning: group.half,
				inning: group.inning,
			}, game.teams[group.side].name),
			kind: "team",
			rows: group.rows,
		}));
	}
	else
	{
		const halves = inningHalves(timeline, shown);
		sections = [{
			label: `Top ${ordinal(shown)} · ${away}`,
			kind: "half",
			rows: halves.top,
		}, {
			label: `Bottom ${ordinal(shown)} · ${home}`,
			kind: "half",
			rows: halves.bottom,
		}];
	}
	const rows = sections.flatMap((section) => section.rows);
	const list = (
		<Stack gap={8}>
			{heading && <SectionHeading>{heading}</SectionHeading>}
			{/* Runs with none yet says so; an inning with no plays yet (an unplayed column, A9-Q4) keeps its
			    two half headers, then says so. */}
			{rows.length === 0 && shown === "runs" ? <Text c="dimmed">No scoring plays yet.</Text> : (
				<PlaysAccordion
					// A new view starts fresh with every row closed (owner, 2026-11-12: "the plays view shouldn't
					// expand any plays by default", over game-rooms DESIGN's open last at-bat). Only a video's play
					// link opens one: the reader asked for that play (S97).
					key={String(shown)}
					plays={plays}
					variant={variant}
					sections={sections}
					runsOf={(row) => runsOnRow(timeline, row)}
					away={away}
					home={home}
					scoresHidden={scoresHidden}
					defaultOpen={view === null ? (arrival?.about.atBatIndex ?? null) : null}
					marked={arrival?.about.atBatIndex ?? null}
					clips={clips}
					clipHref={href}
					onPlay={play}
				/>
			)}
			{rows.length === 0 && shown !== "runs" ? <Text c="dimmed">No plays yet.</Text> : null}
		</Stack>
	);
	const picker = <InningPicker innings={innings} view={shown} onChoose={setView} variant={variant} />;

	return (
		<Stack gap={16}>
			{/* No waiting first clip (`first`): in Plays the stage shows only once a clip is chosen. */}
			<Box ref={host} style={{
				display: "contents",
			}}>
				<PlayerHost
					video={playing}
					first={undefined}
					onClose={close}
					fromGamePk={game.gamePk}
					scoresHidden={scoresHidden}
					playLink={playing ? videoPlayLink(playing, game) : null}
					stageGame={game}
				/>
			</Box>
			{/* A column of the line score chooses its inning as the picker does (A9); Runs marks none. */}
			<Linescore linescore={game.linescore} away={away} home={home} hidden={scoresHidden} chosen={shown === "runs" ? null : shown} onChoose={setView} />
			{variant === "mobile" ? (
				<>
					{list}
					{picker}
				</>
			) : (
				// The picker's column runs the room's full height, so its sticky picker stays in view to the
				// end, with the hairline between it and the plays (A9).
				<Group align="stretch" gap={0} wrap="nowrap">
					<Box pr={16} style={{
						flexShrink: 0,
						borderRight: HAIRLINE,
					}}>
						{picker}
					</Box>
					<Box pl={16} style={{
						flex: 1,
						minWidth: 0,
					}}>
						{list}
					</Box>
				</Group>
			)}
		</Stack>
	);
}

/** How long an at-bat takes to open, in ms. */
const OPEN_MS = 200;

/**
 * How many animation frames `item` must sit still, once it has moved, before its scroll
 * counts as over.
 */
const STILL_FRAMES = 3;

/**
 * How many animation frames `item` may sit still before it has moved at all and its
 * scroll still counts as over: a smooth scroll the browser runs off the main thread can
 * take a few frames to start moving the page, and opening before then would open the
 * play mid-scroll. Only a row that can't scroll (one near the bottom of a short page)
 * waits all of them.
 */
const START_FRAMES = 10;

/**
 * Calls `then` once the smooth scroll that brings `item` to the top has finished: on
 * `scrollend`, as soon as `item` reaches the top, once it has moved and then sat still for
 * `STILL_FRAMES` frames, or, if it never moves, after `START_FRAMES` frames. The browser
 * fires no `scrollend` when nothing scrolls (a row near the bottom of a short page can't
 * reach the top) or doesn't support it at all, and waiting out the one-second fallback
 * then made opening a play feel slow (#420). Still frames count as "over" only after a
 * move, because a smooth scroll can start late on screen and the play must not open
 * mid-scroll (owner, 2026-10-29: "The accordion animation is janky because the open one
 * closes while the scrolling animation is happening"). The rules count frames, not time,
 * so a faster screen waits less. The fallback stays only in case frames stop (a hidden
 * tab). Returns a cancel.
 */
function afterScroll(item: Element, then: () => void): () => void
{
	let done = false;
	let frame = 0;
	let last = item.getBoundingClientRect().top;
	let still = 0;
	let moved = false;
	const stop = () =>
	{
		done = true;
		window.clearTimeout(timer);
		window.cancelAnimationFrame(frame);
		window.removeEventListener("scrollend", finish);
	};
	const finish = () =>
	{
		if (done) return;
		stop();
		then();
	};
	const watch = () =>
	{
		const top = item.getBoundingClientRect().top;
		if (top === last) still++;
		else
		{
			still = 0;
			moved = true;
		}
		last = top;
		if (Math.abs(top) < 2 || still >= (moved ? STILL_FRAMES : START_FRAMES)) finish();
		else frame = window.requestAnimationFrame(watch);
	};
	window.addEventListener("scrollend", finish, {
		once: true,
	});
	const timer = window.setTimeout(finish, 1000);
	frame = window.requestAnimationFrame(watch);
	return stop;
}

/**
 * The at-bats as an accordion, one open at a time, in labeled sections. Opening one
 * happens in three steps so nothing moves under the reader at once (owner, 2026-10-29:
 * "Opening an at bat should scroll the accordion item to the top of the screen"; "The
 * accordion animation is janky because the open one closes while the scrolling
 * animation is happening"): the open at-bat closes instantly with the tapped one held
 * where it was on screen, the tapped one scrolls to the top, then it opens — animated when
 * nothing was open, at once when another was, so the close and the open match (#521). Once it's
 * open its pitches replay in turn ("Opening an at bat should animate each pitch in quick
 * succession, starting after the top of screen animation is completed").
 */
function PlaysAccordion({
	plays, variant, sections, runsOf, away, home, defaultOpen, scoresHidden, marked = null, clips = new Map<number, Video>(), clipHref, onPlay,
}: { plays: readonly AtBat[];
	/** The layout host's pairing, for an open at-bat's pitch view (stacked at mobile, split above; S204). */
	variant: LayoutVariant;
	sections: Section[];
	/** A row's runs (`runsOnRow` in the game's timeline). */
	runsOf: (row: TimelineRow) => number | null;
	/** The teams' abbreviations, for the score after each row. */
	away: string;
	home: string;
	/** The at-bat a play link opened (S97), by `atBatIndex`: its own row opens, never an action row of it. */
	defaultOpen: number | null;
	scoresHidden: boolean;
	/** The at-bat a video's play link opened (S97): a bar down its left edge, scrolled into view. */
	marked?: number | null;
	/** Each at-bat's clip, by `atBatIndex`, played from the play button on its row (#422). */
	clips?: ReadonlyMap<number, Video>;
	/** This room with a clip open (`useOpenClip`'s `href`, #424): where a row's play button links. */
	clipHref?: (video: Video) => string;
	/** Called on a press of a row's play button, as its link opens the clip. */
	onPlay?: () => void; })
{
	useEffect(() =>
	{
		if (marked !== null) document.getElementById(`at-bat-${marked}`)?.scrollIntoView?.({
			block: "start",
		});
	}, [marked]);
	const [open, setOpen] = useState<string | null>(defaultOpen === null ? null : String(defaultOpen));
	// 0 while the old at-bat snaps shut; the open animation otherwise.
	const [duration, setDuration] = useState(OPEN_MS);
	// The at-bat being opened, until its pitches start replaying.
	const pending = useRef<string | null>(null);
	// Whether the pending open replaces an at-bat that was open, so it opens at once (#521). A ref,
	// not `open`: a tap mid-switch finds `open` already cleared, yet is still a switch.
	const switching = useRef(false);
	// Which at-bat to replay, and a fresh token each time.
	const [autoplay, setAutoplay] = useState<{ value: string;
		token: number } | null>(null);
	// The at-bat collapsing after a tap on its own header: its contents stay mounted until
	// the collapse ends, so the panel shrinks with them instead of the page jumping (#420).
	const [closing, setClosing] = useState<string | null>(null);
	// The one wait that ends a collapse. A new close or a snap clears the old one first, so
	// a play closed, reopened and closed again keeps its contents through the second collapse.
	const closeTimer = useRef<number | undefined>(undefined);

	// Waits still pending (a scroll's end, the open animation's fallback), cancelled on unmount.
	const waits = useRef<(() => void)[]>([]);
	useEffect(() => () =>
	{
		waits.current.forEach((cancel) => cancel());
		window.clearTimeout(closeTimer.current);
	}, []);
	const later = (run: () => void, ms: number) =>
	{
		const timer = window.setTimeout(run, ms);
		waits.current.push(() => window.clearTimeout(timer));
	};

	const replay = (value: string) =>
	{
		if (pending.current !== value) return;
		pending.current = null;
		setAutoplay((last) => ({
			value,
			token: (last?.token ?? 0) + 1,
		}));
	};

	const choose = (value: string | null) =>
	{
		const wasPending = pending.current !== null;
		pending.current = value;
		const row = value === null ? undefined : sections.flatMap((section) => section.rows).find((other) => rowValue(other) === value);
		const item = row ? document.getElementById(rowId(row)) : null;
		if (value === null || !item)
		{
			switching.current = false;
			setDuration(OPEN_MS);
			if (value === null && open !== null)
			{
				// Closing: keep the contents through the collapse, then let them go.
				window.clearTimeout(closeTimer.current);
				setClosing(open);
				closeTimer.current = window.setTimeout(() => setClosing(null), OPEN_MS + 100);
			}
			setOpen(value);
			return;
		}
		// Switching from one open at-bat to another: the new one opens at once too, as the old
		// one closed, since an open animation after an instant close made the page jump (owner,
		// 2026-11-24, #521: "I think we should go with instantly."). A tap while a switch is still
		// scrolling is a switch too. Opening from nothing keeps the animation.
		const instant = open !== null || (wasPending && switching.current);
		switching.current = instant;
		// 1. Close the open at-bat at once, keeping the tapped one where it was on screen
		//    (the closed one above it would otherwise pull it up). One still collapsing
		//    from a close goes at once too, for the same reason.
		const before = item.getBoundingClientRect().top;
		window.clearTimeout(closeTimer.current);
		flushSync(() =>
		{
			setDuration(0);
			setOpen(null);
			setClosing(null);
		});
		window.scrollBy(0, item.getBoundingClientRect().top - before);
		// 2. Scroll it to the top. 3. Then open it; its pitches replay once it's open.
		const opened = () =>
		{
			if (pending.current !== value) return;
			setDuration(instant ? 0 : OPEN_MS);
			setOpen(value);
			// The open animation reports its end (`settled`); this covers reduced motion and an
			// instant open, where there is no animation to end (an instant one replays at once).
			later(() => replay(value), instant ? 0 : OPEN_MS + 400);
		};
		if (Math.abs(item.getBoundingClientRect().top) < 2)
		{
			opened();
			return;
		}
		item.scrollIntoView({
			behavior: "smooth",
			block: "start",
		});
		waits.current.push(afterScroll(item, opened));
	};

	return (
		// Rows divided by a hairline, not boxed apart, and the chevron at the row's top beside the pitcher's
		// name, as A9's `play-row` draws them (S203).
		<Accordion value={open} onChange={choose} variant="default" transitionDuration={duration} styles={{
			chevron: {
				alignSelf: "flex-start",
				marginTop: 2,
			},
		}}>
			{sections.map((section) => (
				<Fragment key={section.label}>
					{section.label && section.kind === "half" ? <SectionHeading mt={8}>{section.label}</SectionHeading> : null}
					{section.label && section.kind === "team" ? <Text fw={700} mt={8}>{section.label}</Text> : null}
					{section.rows.map((row) =>
					{
						const { atBat } = row;
						const value = rowValue(row);
						// The clip's play button and the play link's mark are the at-bat row's (#422, S97), never an action's.
						const own = row.kind === "atBat";
						const clip = own ? clips.get(atBat.about.atBatIndex) : undefined;
						const title = clip ? highlightTitle(clip, scoresHidden) : null;
						const isMarked = own && marked === atBat.about.atBatIndex;
						// Open, or still collapsing from a close (#420).
						const shown = open === value || closing === value;
						return (
							<Fragment key={value}>
								<Accordion.Item
									id={rowId(row)}
									value={value}
									data-marked={isMarked || undefined}
									style={{
										borderBottom: HAIRLINE,
										borderLeft: isMarked ? "3px solid var(--bt-primary-light)" : undefined,
									}}
								>
									{/* The play button sits beside the toggle, not in it: `Accordion.Control` is a button, which
									    can't hold another, and playing the clip mustn't open the play (#422). */}
									<Group gap={0} wrap="nowrap" align="flex-start">
										{/* The label names the row for a screen reader (the half, batter and result); the description,
										    which the label would otherwise replace, is still read through aria-describedby. */}
										<Accordion.Control aria-label={rowLabel(row)} aria-describedby={rowDescription(row) ? `description-${rowId(row)}` : undefined} style={{
											flex: 1,
											minWidth: 0,
											// The open row is raised (A9's `play-row` `State=Expanded`).
											background: open === value ? "var(--bt-raised-current)" : undefined,
										}}>
											<PlayRow row={row} runs={runsOf(row)} scoresHidden={scoresHidden} away={away} home={home} descriptionId={`description-${rowId(row)}`} />
										</Accordion.Control>
										{clip && title && clipHref ? (
											<Tooltip label={title} multiline maw={280}>
												<ActionIcon
													component={Link}
													to={clipHref(clip)}
													replace
													data-testid="play-video"
													aria-label={title}
													variant="subtle"
													color="var(--bt-primary-light)"
													size="lg"
													m={8}
													onClick={() => onPlay?.()}
												>
													<IconPlayerPlayFilled size={18} />
												</ActionIcon>
											</Tooltip>
										) : null}
									</Group>
									<Accordion.Panel onTransitionEnd={() => replay(value)}>
										{/* Only the open at-bat (and one collapsing) is mounted, so a closed one's replay stops with it.
										    `autoplay` is keyed on this row, not on the open one, so its token holds while the row
										    collapses and closing doesn't start the replay again (#420). */}
										{shown ? (
											<AtBatViewer
												plays={plays}
												atBat={atBat}
												variant={variant}
												autoplay={autoplay?.value === value ? autoplay.token : 0}
												scoresHidden={scoresHidden}
											/>
										) : null}
									</Accordion.Panel>
								</Accordion.Item>
							</Fragment>
						);
					})}
				</Fragment>
			))}
		</Accordion>
	);
}
